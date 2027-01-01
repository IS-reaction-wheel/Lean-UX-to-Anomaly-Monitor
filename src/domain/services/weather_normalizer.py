"""太陽光発電物理モデルによる理論発電量および週次発電効率算出サービス.

外部ライブラリに依存せず、Python 標準ライブラリのみで以下のステップを実装する:
1. Spencer 式（1971）＋ FAO-56 日次解析解による大気外全天日射量 H_0・可照時間 N_0
2. 近藤ほか（1991）式による水平面実日射量 H
3. Erbs 日次直散分離＋ Liu–Jordan 等方性斜面日射量 H_T
4. JIS C 8907:2005 温度補正および日次理論発電量 Ê_t
5. 完全日×有効気象日の内部結合と、月曜起算の完全 7 日間週次発電効率 Y_w
"""

from __future__ import annotations

import calendar
import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from src.domain.models import (
    DailyPowerRecord,
    DailyWeatherRecord,
    HourlyRecord,
    JoinedDailyRecord,
    PhysicalModelParams,
    WeeklyEfficiencyRecord,
)


@dataclass(frozen=True)
class WeeklyNormalizationResult:
    """日次内部結合・物理モデル適用・週次集計の出力コンテナ.

    Attributes:
        weekly: 完全 7 日間の週次発電効率レコード一覧（週開始日昇順）。
        joined_daily: 内部結合された日次レコード一覧（日付昇順）。
        excluded_power_incomplete_days: 24 時間揃わず除外された発電量不完全日数。
        excluded_incomplete_weeks: 内部結合後に 7 日間揃わず除外された不完全週数。
    """

    weekly: list[WeeklyEfficiencyRecord]
    joined_daily: list[JoinedDailyRecord]
    excluded_power_incomplete_days: int
    excluded_incomplete_weeks: int


def _clip(value: float, low: float, high: float) -> float:
    """値を [low, high] の閉区間にクランプする."""
    return max(low, min(high, value))


def compute_extraterrestrial_solar(
    target_date: date,
    latitude_deg: float,
    solar_constant_w_m2: float = 1367.0,
) -> tuple[float, float, float, float]:
    """ステップ 1: 大気外全天日射量 H_0・可照時間 N_0・日没時角 ω_s・赤緯 δ を算出する.

    Args:
        target_date: 対象日。
        latitude_deg: 緯度（度）。
        solar_constant_w_m2: 太陽定数（W/m²）。

    Returns:
        `(h0_mj_m2, n0_hours, omega_s_rad, delta_rad)` のタプル。
    """
    days_in_year = 366 if calendar.isleap(target_date.year) else 365
    d_n = target_date.timetuple().tm_yday
    gamma = 2.0 * math.pi * (d_n - 1) / days_in_year
    e0 = (
        1.000110
        + 0.034221 * math.cos(gamma)
        + 0.001280 * math.sin(gamma)
        + 0.000719 * math.cos(2.0 * gamma)
        + 0.000077 * math.sin(2.0 * gamma)
    )
    delta = (
        0.006918
        - 0.399912 * math.cos(gamma)
        + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2.0 * gamma)
        + 0.000907 * math.sin(2.0 * gamma)
        - 0.002697 * math.cos(3.0 * gamma)
        + 0.001480 * math.sin(3.0 * gamma)
    )
    phi = math.radians(latitude_deg)
    omega_s = math.acos(_clip(-math.tan(phi) * math.tan(delta), -1.0, 1.0))
    n0 = (24.0 / math.pi) * omega_s
    h0 = (
        (86400.0 / math.pi)
        * solar_constant_w_m2
        * e0
        * (
            omega_s * math.sin(phi) * math.sin(delta)
            + math.cos(phi) * math.cos(delta) * math.sin(omega_s)
        )
        * 1e-6
    )
    return h0, n0, omega_s, delta


def compute_daily_theoretical_kwh(
    target_date: date,
    mean_temp_c: float,
    sunshine_hours: float,
    params: PhysicalModelParams | None = None,
) -> float:
    """ステップ 1〜4 一貫計算により日次理論発電量 Ê_t（kWh/日）を算出する.

    Args:
        target_date: 対象日。
        mean_temp_c: 日平均気温（℃）。
        sunshine_hours: 日照時間（時間）。
        params: 物理モデルパラメータ（省略時は既定の自宅設備定数）。

    Returns:
        日次理論発電量（kWh/日）。
    """
    cfg = params or PhysicalModelParams()
    h0, n0, omega_s, delta = compute_extraterrestrial_solar(
        target_date,
        latitude_deg=cfg.latitude_deg,
        solar_constant_w_m2=cfg.solar_constant_w_m2,
    )

    # ステップ 2: 近藤ほか (1991) 式による水平面実日射量 H [MJ/m²/日]
    sunshine_ratio = _clip(sunshine_hours / n0, 0.0, 1.0) if n0 > 0.0 else 0.0
    if sunshine_hours <= 0.0:
        h = cfg.kondo_c * h0
    else:
        h = h0 * (cfg.kondo_a + cfg.kondo_b * sunshine_ratio)

    # ステップ 3: Erbs 日次直散分離 + Liu–Jordan 等方性斜面日射量 H_T [MJ/m²/日]
    kt = h / h0 if h0 > 0.0 else 0.0
    if omega_s < 1.4208:
        kd = (
            1.0 - 0.2727 * kt + 2.4495 * (kt**2) - 11.9514 * (kt**3) + 9.3879 * (kt**4)
            if kt < 0.715
            else 0.143
        )
    else:
        kd = 1.0 + 0.2832 * kt - 2.5557 * (kt**2) + 0.8448 * (kt**3) if kt < 0.722 else 0.175
    kd = _clip(kd, 0.0, 1.0)
    hd = kd * h
    hb = h - hd

    phi = math.radians(cfg.latitude_deg)
    tilt_rad = math.atan(cfg.roof_slope)
    phi_minus_beta = phi - tilt_rad
    omega_s_prime = min(
        omega_s,
        math.acos(_clip(-math.tan(phi_minus_beta) * math.tan(delta), -1.0, 1.0)),
    )
    num = math.cos(phi_minus_beta) * math.cos(delta) * math.sin(
        omega_s_prime
    ) + omega_s_prime * math.sin(phi_minus_beta) * math.sin(delta)
    den = math.cos(phi) * math.cos(delta) * math.sin(omega_s) + omega_s * math.sin(phi) * math.sin(
        delta
    )
    rb = num / den if den > 0.0 else 1.0
    h_t = (
        hb * rb
        + hd * (1.0 + math.cos(tilt_rad)) / 2.0
        + h * cfg.albedo * (1.0 - math.cos(tilt_rad)) / 2.0
    )

    # ステップ 4: JIS C 8907:2005 温度補正・理論発電量 Ê_t [kWh/日]
    t_cr = mean_temp_c + cfg.jis_delta_t_c
    k_pt = 1.0 + (cfg.jis_alpha_pmax_pct / 100.0) * (t_cr - cfg.jis_t_ref_c)
    x_t = h_t * k_pt
    return cfg.rated_capacity_kw * (x_t / 3.6)


def extract_complete_daily_power(
    hourly_records: Sequence[HourlyRecord],
) -> tuple[list[DailyPowerRecord], int]:
    """1 時間値レコードから完全日（24 時間一致・重複なし）の日次発電量を抽出する.

    Args:
        hourly_records: 重複排除・昇順整列済みの 1 時間値発電量レコード群。

    Returns:
        `(完全日レコード一覧, 除外された不完全日数)` のタプル。
    """
    by_date: dict[date, list[HourlyRecord]] = defaultdict(list)
    for rec in hourly_records:
        by_date[rec.timestamp.date()].append(rec)

    complete_days: list[DailyPowerRecord] = []
    incomplete_count = 0
    for target_date in sorted(by_date):
        day_recs = by_date[target_date]
        unique_hours = {r.timestamp.hour for r in day_recs}
        if len(day_recs) == 24 and len(unique_hours) == 24:
            complete_days.append(
                DailyPowerRecord(
                    target_date=target_date,
                    kwh=sum(r.kwh for r in day_recs),
                )
            )
        else:
            incomplete_count += 1
    return complete_days, incomplete_count


def build_weekly_efficiency_series(
    hourly_records: Sequence[HourlyRecord],
    weather_records: Sequence[DailyWeatherRecord],
    params: PhysicalModelParams | None = None,
) -> WeeklyNormalizationResult:
    """発電量完全日×有効気象日を内部結合し、完全 7 日間の週次発電効率系列を構築する.

    Args:
        hourly_records: 1 時間値発電量レコード群。
        weather_records: 有効な日次気象レコード群。
        params: 物理モデルパラメータ。

    Returns:
        週次発電効率系列および除外統計を含む `WeeklyNormalizationResult`。
    """
    cfg = params or PhysicalModelParams()
    complete_power, excluded_power_days = extract_complete_daily_power(hourly_records)
    weather_map: dict[date, DailyWeatherRecord] = {w.target_date: w for w in weather_records}

    joined_daily: list[JoinedDailyRecord] = []
    for p_rec in complete_power:
        w_rec = weather_map.get(p_rec.target_date)
        if w_rec is None:
            continue
        e_hat = compute_daily_theoretical_kwh(
            target_date=p_rec.target_date,
            mean_temp_c=w_rec.mean_temp_c,
            sunshine_hours=w_rec.sunshine_hours,
            params=cfg,
        )
        joined_daily.append(
            JoinedDailyRecord(
                target_date=p_rec.target_date,
                actual_kwh=p_rec.kwh,
                mean_temp_c=w_rec.mean_temp_c,
                sunshine_hours=w_rec.sunshine_hours,
                theoretical_kwh=e_hat,
            )
        )

    # 月曜起算（weekday(): 月=0..日=6）で完全 7 日間を集計（必ず内部結合後に判定）
    by_week: dict[date, list[JoinedDailyRecord]] = defaultdict(list)
    for d_rec in joined_daily:
        week_start = d_rec.target_date - timedelta(days=d_rec.target_date.weekday())
        by_week[week_start].append(d_rec)

    weekly: list[WeeklyEfficiencyRecord] = []
    excluded_incomplete_weeks = 0
    for week_start in sorted(by_week):
        week_days = by_week[week_start]
        if len(week_days) != 7:
            excluded_incomplete_weeks += 1
            continue
        e_sum = sum(d.actual_kwh for d in week_days)
        e_hat_sum = sum(d.theoretical_kwh for d in week_days)
        if e_hat_sum <= 0.0:
            excluded_incomplete_weeks += 1
            continue
        weekly.append(
            WeeklyEfficiencyRecord(
                week_start_date=week_start,
                week_mid_date=week_start + timedelta(days=3),
                actual_kwh=e_sum,
                theoretical_kwh=e_hat_sum,
                efficiency=e_sum / e_hat_sum,
            )
        )

    return WeeklyNormalizationResult(
        weekly=weekly,
        joined_daily=joined_daily,
        excluded_power_incomplete_days=excluded_power_days,
        excluded_incomplete_weeks=excluded_incomplete_weeks,
    )
