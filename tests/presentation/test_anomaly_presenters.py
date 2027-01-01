"""異常モニタリング Presentation 純粋関数（presenters/）の単体テスト."""

from __future__ import annotations

from datetime import date, timedelta

from src.application.dto import (
    AnalysisConfig,
    AnomalyEvent,
    AppliedThresholds,
    WeeklyEfficiencyPoint,
)
from src.presentation.presenters.anomaly_chart_options import (
    build_drilldown_options,
    build_timeline_options,
    filter_visible_events,
    slice_drilldown_window,
)
from src.presentation.presenters.anomaly_formatters import (
    build_event_causal_memo,
    event_status_label,
    format_diff_kwh,
    format_diff_pt,
    format_efficiency_pct,
    health_state_badge,
    method_display_label,
)


def _make_weekly_points(n: int = 80) -> list[WeeklyEfficiencyPoint]:
    start = date(2020, 1, 6)
    pts: list[WeeklyEfficiencyPoint] = []
    for i in range(n):
        w_start = start + timedelta(days=7 * i)
        w_mid = w_start + timedelta(days=3)
        pts.append(
            WeeklyEfficiencyPoint(
                week_mid_date=w_mid.isoformat(),
                week_start_date=w_start.isoformat(),
                actual_kwh=90.0,
                theoretical_kwh=100.0,
                efficiency=0.90,
                seasonal_index=1.02,
                sa_efficiency=0.882,
                baseline_sa_efficiency=0.90,
                baseline_restored_efficiency=0.918,
                expected_kwh=91.8,
                is_phase1=i < 30,
                is_t2_excluded=(i == 40),
            )
        )
    return pts


def test_formatters_use_plain_japanese_labels() -> None:
    """日常語ラベル変換・状態バッジ・数値フォーマットが仕様どおりに動作する."""
    assert method_display_label("t2") == "単発の突発値"
    assert method_display_label("ewma") == "長期傾向のずれ"
    assert method_display_label("cpd") == "直近1年の水準変化"
    assert format_efficiency_pct(0.8926) == "89.3%"
    assert format_diff_pt(-4.2) == "-4.2 pt"
    assert format_diff_kwh(-125.4) == "-125.4 kWh"
    label, _, _ = health_state_badge("active_anomaly")
    assert label == "直近異常中"

    ev = AnomalyEvent(
        event_id="EV-1",
        method="cpd",
        direction="lower",
        level="alarm",
        start_date="2021-01-07",
        end_date="2021-02-04",
        span_weeks=5,
        tau_date="2020-11-12",
        pre_level_sa=0.91,
        post_level_sa=0.85,
        diff_pt=-6.0,
        diff_kwh=-50.0,
        week_dates=["2021-01-07", "2021-02-04"],
    )
    assert event_status_label(ev) == "効率低下"
    plain, tech = build_event_causal_memo(ev)
    assert "CPD" not in plain
    assert "CPD" in tech


def test_filter_visible_events_respects_toggles() -> None:
    """上振れ・注意レベル・手法フィルタが期待どおりイベントを絞り込む."""
    events = [
        AnomalyEvent(
            event_id="EV-1",
            method="cpd",
            direction="lower",
            level="alarm",
            start_date="2021-01-07",
            end_date="2021-01-14",
            span_weeks=2,
            tau_date="2020-11-05",
            pre_level_sa=0.90,
            post_level_sa=0.84,
            diff_pt=-6.0,
            diff_kwh=-30.0,
            week_dates=["2021-01-07"],
        ),
        AnomalyEvent(
            event_id="EV-2",
            method="t2",
            direction="upper",
            level="alarm",
            start_date="2021-03-04",
            end_date="2021-03-04",
            span_weeks=1,
            tau_date=None,
            pre_level_sa=None,
            post_level_sa=None,
            diff_pt=18.0,
            diff_kwh=20.0,
            week_dates=["2021-03-04"],
        ),
        AnomalyEvent(
            event_id="EV-3",
            method="ewma",
            direction="lower",
            level="warn",
            start_date="2021-04-01",
            end_date="2021-04-08",
            span_weeks=2,
            tau_date=None,
            pre_level_sa=None,
            post_level_sa=None,
            diff_pt=-3.0,
            diff_kwh=-10.0,
            week_dates=["2021-04-01"],
        ),
    ]
    default_vis = filter_visible_events(
        events, show_upper=False, show_warn=False, enabled_methods={"t2", "ewma", "cpd"}
    )
    assert [e.event_id for e in default_vis] == ["EV-1"]

    all_vis = filter_visible_events(
        events, show_upper=True, show_warn=True, enabled_methods={"t2", "ewma", "cpd"}
    )
    assert len(all_vis) == 3


def test_slice_drilldown_window_clips_to_data_bounds() -> None:
    """52 週詳細診断の横軸スライスがデータ端で正しくクリップされる."""
    weekly = _make_weekly_points(80)
    ev_early = AnomalyEvent(
        event_id="EV-EARLY",
        method="t2",
        direction="lower",
        level="alarm",
        start_date=weekly[5].week_mid_date,
        end_date=weekly[5].week_mid_date,
        span_weeks=1,
        tau_date=None,
        pre_level_sa=None,
        post_level_sa=None,
        diff_pt=-15.0,
        diff_kwh=-15.0,
        week_dates=[weekly[5].week_mid_date],
    )
    start_i, end_i, sliced = slice_drilldown_window(weekly, ev_early, window_weeks=52)
    assert start_i == 0
    assert end_i == 51
    assert len(sliced) == 52


def test_build_timeline_and_drilldown_options_distinguish_cpd_vs_ewma() -> None:
    """全体タイムラインと詳細診断のオプションが CPD 2 水準 vs EWMA 逐次基準線を描き分ける."""
    weekly = _make_weekly_points(80)
    cpd_ev = AnomalyEvent(
        event_id="EV-CPD",
        method="cpd",
        direction="lower",
        level="alarm",
        start_date=weekly[60].week_mid_date,
        end_date=weekly[64].week_mid_date,
        span_weeks=5,
        tau_date=weekly[50].week_mid_date,
        pre_level_sa=0.91,
        post_level_sa=0.84,
        diff_pt=-7.0,
        diff_kwh=-60.0,
        week_dates=[weekly[60].week_mid_date, weekly[64].week_mid_date],
    )
    ewma_ev = AnomalyEvent(
        event_id="EV-EWMA",
        method="ewma",
        direction="lower",
        level="alarm",
        start_date=weekly[60].week_mid_date,
        end_date=weekly[65].week_mid_date,
        span_weeks=6,
        tau_date=None,
        pre_level_sa=None,
        post_level_sa=None,
        diff_pt=-5.0,
        diff_kwh=-45.0,
        week_dates=[weekly[60].week_mid_date],
    )

    tl_opt = build_timeline_options(weekly, [cpd_ev, ewma_ev], selected_event_id="EV-CPD")
    assert len(tl_opt["series"]) == 3

    cpd_opt = build_drilldown_options(weekly, cpd_ev, [cpd_ev, ewma_ev], efficiency_mode="sa")
    ewma_opt = build_drilldown_options(weekly, ewma_ev, [cpd_ev, ewma_ev], efficiency_mode="sa")
    assert cpd_opt["series"][0]["name"] == "変化点前後 2水準"
    assert cpd_opt["series"][0]["step"] == "end"
    assert cpd_opt["series"][0]["lineStyle"]["color"] == "#DC2626"
    assert ewma_opt["series"][0]["name"] == "逐次基準線"
    assert ewma_opt["series"][0]["step"] is False

    # 上振れ CPD は青色・1 週イベントでも網掛け範囲（±0.45）が生成される
    up_cpd = AnomalyEvent(
        event_id="EV-UP",
        method="cpd",
        direction="upper",
        level="alarm",
        start_date=weekly[60].week_mid_date,
        end_date=weekly[60].week_mid_date,
        span_weeks=1,
        tau_date=weekly[50].week_mid_date,
        pre_level_sa=0.84,
        post_level_sa=0.91,
        diff_pt=7.0,
        diff_kwh=60.0,
        week_dates=[weekly[60].week_mid_date],
    )
    up_opt = build_drilldown_options(weekly, up_cpd, [up_cpd], efficiency_mode="sa", show_kwh=True)
    assert up_opt["series"][0]["type"] == "bar"
    assert up_opt["series"][1]["lineStyle"]["color"] == "#2563EB"
    mark_area_data = up_opt["series"][2]["markArea"]["data"]
    assert len(mark_area_data) == 1
    assert mark_area_data[0][0]["xAxis"] < mark_area_data[0][1]["xAxis"]
    assert "37, 99, 235" in mark_area_data[0][0]["itemStyle"]["color"]


def test_timeline_selected_event_marker_preserves_color_without_black_border() -> None:
    """全体タイムライン下段の選択イベントマーカーに黒枠が付かず元の意味色が保たれる."""
    weekly = _make_weekly_points(80)
    ev = AnomalyEvent(
        event_id="EV-SEL",
        method="ewma",
        direction="lower",
        level="alarm",
        start_date=weekly[40].week_mid_date,
        end_date=weekly[45].week_mid_date,
        span_weeks=6,
        tau_date=None,
        pre_level_sa=None,
        post_level_sa=None,
        diff_pt=-5.0,
        diff_kwh=-40.0,
        week_dates=[weekly[i].week_mid_date for i in range(40, 46)],
    )
    opt = build_timeline_options(weekly, [ev], selected_event_id="EV-SEL")
    band_points = opt["series"][2]["data"]
    assert len(band_points) == 6
    for pt in band_points:
        assert pt["itemStyle"]["color"] == "#DC2626"
        assert pt["itemStyle"]["borderWidth"] == 0
        assert "borderColor" not in pt["itemStyle"]


def test_timeline_aligns_grids_splits_disjoint_shading_and_highlights_lower_band() -> None:
    """上下 grid の左右余白が一致し、離れた発報週が個別シェード＆下段選択枠になる."""
    weekly = _make_weekly_points(80)
    # 20 週離れた 2 期間が統合された CPD イベントを模擬
    ev_split = AnomalyEvent(
        event_id="EV-SPLIT",
        method="cpd",
        direction="upper",
        level="alarm",
        start_date=weekly[20].week_mid_date,
        end_date=weekly[45].week_mid_date,
        span_weeks=26,
        tau_date=weekly[15].week_mid_date,
        pre_level_sa=0.85,
        post_level_sa=0.92,
        diff_pt=7.0,
        diff_kwh=50.0,
        week_dates=[
            weekly[20].week_mid_date,
            weekly[21].week_mid_date,
            weekly[44].week_mid_date,
            weekly[45].week_mid_date,
        ],
    )
    opt = build_timeline_options(weekly, [ev_split], show_upper=True, selected_event_id="EV-SPLIT")
    # 上下 grid の left / right が完全一致
    assert opt["grid"][0]["left"] == opt["grid"][1]["left"]
    assert opt["grid"][0]["right"] == opt["grid"][1]["right"]
    # 上段 markArea・下段 markArea とも離れた 2 サブ区間に分割される（中間をベタ塗りしない）
    upper_areas = opt["series"][1]["markArea"]["data"]
    lower_areas = opt["series"][2]["markArea"]["data"]
    assert len(upper_areas) == 2
    assert len(lower_areas) == 2
    assert lower_areas[0][0]["itemStyle"]["borderColor"] == "#2563EB"

    # 適用しきい値が統計的根拠文言に含まれること
    th = AppliedThresholds(
        ewma_alarm_limit=0.5608,
        ewma_warn_limit=0.4926,
        cpd_alarm_limit_at_window=3.42,
        cpd_warn_limit_at_window=3.125,
    )
    _, tech = build_event_causal_memo(ev_split, AnalysisConfig(), th)
    assert "3.420" in tech


def test_timeline_cpd_changepoint_diamond_and_clear_selection_resets_mark_data() -> None:
    """CPD 変化点白抜きダイヤ・選択時縦破線が表示され、選択解除時は空 data=[] を返す."""
    weekly = _make_weekly_points(80)
    cpd_ev = AnomalyEvent(
        event_id="EV-TAU",
        method="cpd",
        direction="lower",
        level="alarm",
        start_date=weekly[40].week_mid_date,
        end_date=weekly[43].week_mid_date,
        span_weeks=4,
        tau_date=weekly[30].week_mid_date,
        pre_level_sa=0.91,
        post_level_sa=0.84,
        diff_pt=-7.0,
        diff_kwh=-50.0,
        week_dates=[weekly[i].week_mid_date for i in range(40, 44)],
    )
    opt_sel = build_timeline_options(weekly, [cpd_ev], selected_event_id="EV-TAU")
    band_points = opt_sel["series"][2]["data"]
    diamonds = [pt for pt in band_points if pt["symbol"] == "diamond"]
    assert len(diamonds) == 1
    assert diamonds[0]["value"][0] == weekly[30].week_mid_date
    assert diamonds[0]["itemStyle"]["color"] == "#FFFFFF"
    assert diamonds[0]["itemStyle"]["borderColor"] == "#DC2626"
    # 選択中は上段に変化点縦破線が表示される
    assert len(opt_sel["series"][1]["markLine"]["data"]) == 1
    assert opt_sel["series"][1]["markLine"]["data"][0]["xAxis"] == weekly[30].week_mid_date

    # 選択解除時は ECharts マージ残存を防ぐため明示的に data: [] を返す
    opt_none = build_timeline_options(weekly, [cpd_ev], selected_event_id=None)
    assert opt_none["series"][1]["markLine"]["data"] == []
    assert opt_none["series"][2]["markArea"]["data"] == []
