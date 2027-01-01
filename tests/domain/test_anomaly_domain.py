"""物理モデル・季節調整・統計分布・SPC 異常検知・イベント集約の Domain 層単体テスト."""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta

import pytest

from src.domain.models import (
    DailyWeatherRecord,
    HourlyRecord,
    PhysicalModelParams,
    SpcParams,
    WeeklyEfficiencyRecord,
)
from src.domain.services.event_aggregator import (
    aggregate_anomaly_events,
    evaluate_health_summary,
)
from src.domain.services.seasonal_adjuster import (
    SeasonallyAdjustedWeek,
    apply_multiplicative_seasonal_adjustment,
    fit_harmonic_seasonal_model,
)
from src.domain.services.spc_detector import (
    detect_sequential_t2,
    detect_sliding_cpd_mean,
    detect_ss_ewma_mean,
    run_spc_detection,
)
from src.domain.services.stat_distributions import (
    f_critical_1_df,
    get_cpd_limits,
    get_ewma_limit,
    norm_ppf,
    student_t_cdf,
    student_t_ppf,
)
from src.domain.services.weather_normalizer import (
    build_weekly_efficiency_series,
    compute_daily_theoretical_kwh,
    compute_extraterrestrial_solar,
)


def _make_hourly_day(day: date, hourly_kwh: float = 0.5) -> list[HourlyRecord]:
    """指定日の完全 24 時間レコードを生成する."""
    return [
        HourlyRecord(
            timestamp=datetime(day.year, day.month, day.day, hour, 0),
            kwh=hourly_kwh,
        )
        for hour in range(24)
    ]


# ---------------------------------------------------------------------------
# 1. 物理モデル境界テスト（weather-normalization-validation-report.md §4）
# ---------------------------------------------------------------------------
def test_physical_model_leap_year_and_sunshine_clamp() -> None:
    """うるう年 2/29 の計算が正常に動作し、N / N_0 > 1.0 が 1.0 でクランプされる."""
    params = PhysicalModelParams()
    h0, n0, _, _ = compute_extraterrestrial_solar(date(2024, 2, 29), params.latitude_deg)
    assert 15.0 < h0 < 42.0
    assert 9.5 < n0 < 14.5

    # N = N_0 と N = N_0 + 2.0（超過）でクランプにより理論発電量が完全一致する
    e_at_n0 = compute_daily_theoretical_kwh(date(2024, 2, 29), 10.0, n0, params)
    e_over = compute_daily_theoretical_kwh(date(2024, 2, 29), 10.0, n0 + 2.0, params)
    assert math.isclose(e_at_n0, e_over, rel_tol=1e-12)


def test_physical_model_zero_sunshine_branch() -> None:
    """無日照日（N = 0）は近藤式 c=0.118 分岐を通り、微少日照（N > 0）より低い理論値になる."""
    params = PhysicalModelParams()
    e_zero = compute_daily_theoretical_kwh(date(2025, 6, 15), 20.0, 0.0, params)
    e_tiny = compute_daily_theoretical_kwh(date(2025, 6, 15), 20.0, 0.01, params)
    assert e_zero > 0.0
    assert e_zero < e_tiny


def test_physical_model_erbs_winter_summer_and_jis_reference_temp() -> None:
    """Erbs 冬側/夏側の両分岐および JIS 基準温度 T_AV = 3.5℃ (K_PT = 1.0) を検証する."""
    params = PhysicalModelParams()
    # 冬至付近（ω_s < 1.4208）と夏至付近（ω_s >= 1.4208）
    _, _, omega_winter, _ = compute_extraterrestrial_solar(date(2025, 12, 21), params.latitude_deg)
    _, _, omega_summer, _ = compute_extraterrestrial_solar(date(2025, 6, 21), params.latitude_deg)
    assert omega_winter < 1.4208
    assert omega_summer >= 1.4208

    # T_AV = 3.5℃ のとき T_cr = 25.0℃ -> K_PT = 1.0
    # T_AV = 28.5℃ のとき T_cr = 50.0℃ -> K_PT = 1.0 - 0.004 * 25 = 0.90
    e_ref = compute_daily_theoretical_kwh(date(2025, 6, 21), 3.5, 8.0, params)
    e_hot = compute_daily_theoretical_kwh(date(2025, 6, 21), 28.5, 8.0, params)
    assert math.isclose(e_hot / e_ref, 0.90, rel_tol=1e-12)


def test_weekly_efficiency_requires_complete_7_days_after_inner_join() -> None:
    """完全週（7 日）判定は発電量×気象の内部結合後に実施され、欠損日を含む週は除外される."""
    # 2025-01-06（月）〜 2025-01-19（日）の 2 週間を用意
    start = date(2025, 1, 6)
    hourly: list[HourlyRecord] = []
    weather: list[DailyWeatherRecord] = []
    for offset in range(14):
        d = start + timedelta(days=offset)
        hourly.extend(_make_hourly_day(d, hourly_kwh=0.5))
        # 第 2 週の 1 日だけ気象データ欠損とする
        if offset != 10:
            weather.append(DailyWeatherRecord(target_date=d, mean_temp_c=8.0, sunshine_hours=6.0))
    # さらに不完全日（12 時間のみ）を 1 日追加
    incomplete_day = start + timedelta(days=14)
    hourly.extend(
        [
            HourlyRecord(
                timestamp=datetime(
                    incomplete_day.year, incomplete_day.month, incomplete_day.day, h
                ),
                kwh=0.5,
            )
            for h in range(12)
        ]
    )

    res = build_weekly_efficiency_series(hourly, weather)
    assert res.excluded_power_incomplete_days == 1
    assert len(res.joined_daily) == 13
    assert len(res.weekly) == 1
    assert res.excluded_incomplete_weeks == 1
    assert res.weekly[0].week_start_date == date(2025, 1, 6)
    assert res.weekly[0].week_mid_date == date(2025, 1, 9)


# ---------------------------------------------------------------------------
# 2. 季節調整テスト（seasonal-adjustment-validation-report.md）
# ---------------------------------------------------------------------------
def _build_synthetic_weekly_series(
    start_year: int = 2019,
    n_years: int = 5,
    step_drop_from_year: int | None = None,
    step_multiplier: float = 0.90,
) -> list[WeeklyEfficiencyRecord]:
    """既知の年周期＋半年周期季節性を持つ合成週次発電効率系列を生成する."""
    # 最初の月曜日
    d = date(start_year, 1, 7)
    d -= timedelta(days=d.weekday())
    end_limit = date(start_year + n_years, 1, 1)
    records: list[WeeklyEfficiencyRecord] = []
    while d < end_limit:
        mid = d + timedelta(days=3)
        u = (mid.timetuple().tm_yday - 0.5) / 365.0
        seasonal = math.exp(
            0.05 * math.cos(2 * math.pi * u)
            + 0.03 * math.sin(2 * math.pi * u)
            - 0.02 * math.cos(4 * math.pi * u)
        )
        base_eff = 0.90 * seasonal
        if step_drop_from_year is not None and mid.year >= step_drop_from_year:
            base_eff *= step_multiplier
        theoretical = 100.0
        actual = theoretical * base_eff
        records.append(
            WeeklyEfficiencyRecord(
                week_start_date=d,
                week_mid_date=mid,
                actual_kwh=actual,
                theoretical_kwh=theoretical,
                efficiency=actual / theoretical,
            )
        )
        d += timedelta(days=7)
    return records


def test_harmonic_seasonal_adjustment_preserves_10pct_step_drop() -> None:
    """Phase I 固定の調和回帰 K=2 乗法季節調整で -10% ステップ低下が 100% 保存される."""
    weekly = _build_synthetic_weekly_series(
        start_year=2019,
        n_years=5,
        step_drop_from_year=2022,
        step_multiplier=0.90,
    )
    model = fit_harmonic_seasonal_model(weekly, phase1_start_year=2019, phase1_end_year=2021)
    assert model is not None
    assert model.phase1_weeks >= 150

    # 平年 365 日グリッド上で log 季節指数の年平均が 0 であること
    mean_log_idx = (
        sum(
            math.log(model.seasonal_index_for_date(date(2025, 1, 1) + timedelta(days=i)))
            for i in range(365)
        )
        / 365.0
    )
    assert abs(mean_log_idx) < 1e-12

    adjusted = apply_multiplicative_seasonal_adjustment(weekly, model)
    p1_vals = [w.sa_efficiency for w in adjusted if w.is_phase1]
    p2_vals = [w.sa_efficiency for w in adjusted if not w.is_phase1]
    p1_mean = sum(p1_vals) / len(p1_vals)
    p2_mean = sum(p2_vals) / len(p2_vals)
    # Phase I 平均 0.90、Phase II 平均 0.81（厳密に -10.0%）
    assert math.isclose(p1_mean, 0.90, rel_tol=1e-3)
    assert math.isclose(p2_mean / p1_mean, 0.90, rel_tol=1e-3)


def test_harmonic_seasonal_model_returns_none_when_phase1_insufficient() -> None:
    """Phase I の週数が不足する場合は None を返す."""
    weekly = _build_synthetic_weekly_series(start_year=2024, n_years=1)
    model = fit_harmonic_seasonal_model(weekly, phase1_start_year=2019, phase1_end_year=2021)
    assert model is None


# ---------------------------------------------------------------------------
# 3. 統計分布・SMC 較正テーブル精度テスト
# ---------------------------------------------------------------------------
def test_standard_library_stat_distributions_accuracy() -> None:
    """標準ライブラリ統計分布関数が既知の参照値と高精度に一致する."""
    assert math.isclose(norm_ppf(0.975), 1.9599639845, rel_tol=1e-7)
    assert math.isclose(norm_ppf(0.9975), 2.8070337683, rel_tol=1e-6)
    assert math.isclose(student_t_cdf(0.0, df=10), 0.5, abs_tol=1e-12)
    # t(df=10, p=0.975) = 2.22813885196
    t_crit = student_t_ppf(0.975, df=10)
    assert math.isclose(t_crit, 2.228138852, rel_tol=1e-7)
    # F(1, 8; 0.95) = 5.31765507
    assert math.isclose(f_critical_1_df(0.05, df=8), 5.31765507, rel_tol=1e-6)
    # 既定の SS-EWMA / CPD 較正テーブル値
    assert get_ewma_limit(0.10, 0.005) == 0.5608
    assert get_ewma_limit(0.10, 0.05) == 0.3063
    cpd_alarm = get_cpd_limits(52, 0.005)
    assert math.isclose(cpd_alarm[50], 3.362699, rel_tol=1e-6)
    assert math.isclose(cpd_alarm[52], 3.419606, rel_tol=1e-6)


# ---------------------------------------------------------------------------
# 4. SPC 3 手法（母数保護）・イベント集約・健全性ステータス
# ---------------------------------------------------------------------------
def test_t2_ignores_before_start_i_and_protects_parameters() -> None:
    """逐次 T² は i < 10 で非発報とし、単発スパイク 1 点を母数更新から除外する."""
    # 小さなゆらぎを持つ定常系列（50 週）の 25 週目に +0.35 の巨大スパイクを注入
    base = [0.90 + 0.01 * math.sin(i * 0.7) for i in range(50)]
    base[25] = 1.25
    res, mask, xbar_hist = detect_sequential_t2(base, alpha_alarm=0.005, start_i=10)

    # 最初の 9 点（index 0..8, i=1..9）は判定対象外
    assert all(r.stat is None and not r.alarm for r in res[:9])
    # index 25 が上側確定アラートかつ除外マスク True
    assert res[25].alarm is True
    assert res[25].alarm_direction == "upper"
    assert mask[25] is True
    # 除外された点では逐次平均 xbar が汚染されず前時点と同一
    assert xbar_hist[25] == xbar_hist[24]


def test_ewma_and_cpd_detect_sustained_drop_and_estimate_tau() -> None:
    """持続的な -10 pt ステップ低下を SS-EWMA と CPD が下側確定検知し、変化点 τ̂ を特定する."""
    # 40 週は 0.90 前後、40 週目以降は 0.80 前後へステップ低下
    values = [0.90 + 0.008 * math.sin(i * 1.1) for i in range(40)] + [
        0.80 + 0.008 * math.sin(i * 1.1) for i in range(40, 80)
    ]
    ewma_res = detect_ss_ewma_mean(values, ewma_lambda=0.10, alpha_alarm=0.005)
    cpd_res = detect_sliding_cpd_mean(values, window_weeks=52, alpha_alarm=0.005)

    ewma_hits = [i for i, r in enumerate(ewma_res) if r.alarm and r.alarm_direction == "lower"]
    cpd_hits = [i for i, r in enumerate(cpd_res) if r.alarm and r.alarm_direction == "lower"]
    assert len(ewma_hits) > 0
    assert len(cpd_hits) > 0

    first_cpd_tau = cpd_res[cpd_hits[0]].tau_index
    assert first_cpd_tau is not None
    # 真の変化点（index 39）から ±3 週以内に推定される
    assert abs(first_cpd_tau - 39) <= 3


def test_event_aggregation_and_health_summary_states() -> None:
    """ギャップ 2 週集約・CPD τ̂ 統合および直近 4 週基準 3 段階健全性ステータスを検証する."""
    start = date(2019, 1, 7)
    weekly_sa: list[SeasonallyAdjustedWeek] = []
    # 80 週の系列：0..44 は正常 0.90、45..79 は 0.78 へ低下（直近 4 週でも低下継続）
    for i in range(80):
        w_start = start + timedelta(days=7 * i)
        eff = 0.90 + 0.006 * math.sin(i * 1.3) if i < 45 else 0.78 + 0.006 * math.sin(i * 1.3)
        rec = WeeklyEfficiencyRecord(
            week_start_date=w_start,
            week_mid_date=w_start + timedelta(days=3),
            actual_kwh=100.0 * eff,
            theoretical_kwh=100.0,
            efficiency=eff,
        )
        weekly_sa.append(
            SeasonallyAdjustedWeek(
                record=rec,
                seasonal_index=1.0,
                sa_efficiency=eff,
                is_phase1=i < 30,
            )
        )

    spc_points = run_spc_detection(weekly_sa, SpcParams())
    events = aggregate_anomaly_events(spc_points)
    summary = evaluate_health_summary(spc_points, events, phase1_label="2019–2021")

    assert summary.lower_alarm_count >= 1
    assert summary.health_state in ("active_anomaly", "past_anomaly")
    # すべて新しい順（end_index 降順）に並んでいる
    end_indices = [ev.end_index for ev in events]
    assert end_indices == sorted(end_indices, reverse=True)

    # 異常なしケースは "normal"
    normal_sa = [
        SeasonallyAdjustedWeek(
            record=WeeklyEfficiencyRecord(
                week_start_date=start + timedelta(days=7 * i),
                week_mid_date=start + timedelta(days=7 * i + 3),
                actual_kwh=90.0 + 0.5 * math.sin(i),
                theoretical_kwh=100.0,
                efficiency=0.90 + 0.005 * math.sin(i),
            ),
            seasonal_index=1.0,
            sa_efficiency=0.90 + 0.005 * math.sin(i),
            is_phase1=i < 20,
        )
        for i in range(40)
    ]
    normal_pts = run_spc_detection(normal_sa, SpcParams())
    normal_evs = aggregate_anomaly_events(normal_pts)
    normal_summary = evaluate_health_summary(normal_pts, normal_evs, phase1_label="2019–2021")
    assert normal_summary.health_state == "normal"
    assert normal_summary.lower_alarm_count == 0


@pytest.mark.parametrize("p_invalid", [0.0, 1.0, -0.1, 1.5])
def test_norm_ppf_rejects_out_of_range_probability(p_invalid: float) -> None:
    """norm_ppf は (0, 1) 外の確率値で ValueError を送出する."""
    with pytest.raises(ValueError):
        norm_ppf(p_invalid)


def test_warn_alpha_001_and_003_calibrated_limits_are_monotonic() -> None:
    """注意レベル既定値が 0.01 であり、α=0.005/0.01/0.03/0.05 の限界値が単調減少する."""
    assert SpcParams().alpha_warn == 0.01
    ewma_limits = [get_ewma_limit(0.10, a) for a in (0.005, 0.01, 0.03, 0.05)]
    assert ewma_limits == sorted(ewma_limits, reverse=True)
    assert len(set(ewma_limits)) == 4

    cpd_at_52 = [get_cpd_limits(52, a)[52] for a in (0.005, 0.01, 0.03, 0.05)]
    assert cpd_at_52 == sorted(cpd_at_52, reverse=True)
    assert len(set(cpd_at_52)) == 4
