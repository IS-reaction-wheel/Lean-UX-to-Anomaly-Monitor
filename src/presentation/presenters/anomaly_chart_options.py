"""異常モニタリング（エリア C 全体俯瞰・エリア D 52 週詳細診断）の ECharts オプション構築.

NiceGUI インスタンスに依存しない純粋関数群として実装し、`pytest` で直接検証可能にする。
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal

from src.application.dto import AnomalyEvent, WeeklyEfficiencyPoint
from src.presentation.presenters.anomaly_formatters import (
    event_status_label,
    method_display_label,
)

EfficiencyMode = Literal["raw", "sa"]
MethodKey = Literal["t2", "ewma", "cpd"]

COLOR_ACTUAL_LINE = "#1F2937"
COLOR_BASELINE_LINE = "#9CA3AF"
COLOR_LOWER_ALARM = "#DC2626"
COLOR_UPPER_ALARM = "#2563EB"
COLOR_WARN = "#D97706"
COLOR_SELECTED_BG = "rgba(220, 38, 38, 0.14)"


def filter_visible_events(
    events: Sequence[AnomalyEvent],
    *,
    show_upper: bool,
    show_warn: bool,
    enabled_methods: set[MethodKey],
) -> list[AnomalyEvent]:
    """UI フィルタ条件に一致する異常イベント一覧を返す.

    Args:
        events: 全異常イベント一覧。
        show_upper: 上振れ（上側）を表示するか。
        show_warn: 注意レベル（α = 0.05）を表示するか。
        enabled_methods: 有効化された手法セット。

    Returns:
        表示対象の `AnomalyEvent` 一覧。
    """
    filtered: list[AnomalyEvent] = []
    for ev in events:
        if ev.method not in enabled_methods:
            continue
        if ev.direction == "upper" and not show_upper:
            continue
        if ev.level == "warn" and not show_warn:
            continue
        filtered.append(ev)
    return filtered


def _event_color(event: AnomalyEvent) -> str:
    """イベントの方向・判定レベルに応じた表示色を返す."""
    if event.level == "warn":
        return COLOR_WARN
    return COLOR_LOWER_ALARM if event.direction == "lower" else COLOR_UPPER_ALARM


def slice_drilldown_window(
    weekly: Sequence[WeeklyEfficiencyPoint],
    event: AnomalyEvent,
    *,
    window_weeks: int = 52,
) -> tuple[int, int, list[WeeklyEfficiencyPoint]]:
    """選択イベントに対する 52 週詳細診断の横軸スライス範囲を計算する.

    横軸ルール（`docs/functional-design.md` §2.2 (d)）:
    - 水準変化（CPD）: 発報終了週を終端とする直前 52 週
    - 傾向ずれ（SS-EWMA）: 検知開始の約 26 週前〜終了後 10 週（最低 52 週幅）
    - 突発値（逐次 T²）: 対象週の前後 26 週ずつ計 52 週
    いずれも利用可能データ範囲 `[0, len(weekly) - 1]` でクリップする。

    Args:
        weekly: 全週次発電効率系列。
        event: 選択イベント。
        window_weeks: 基準窓幅（既定 52 週）。

    Returns:
        `(start_idx, end_idx, sliced_points)` のタプル。
    """
    n = len(weekly)
    if n == 0:
        return 0, -1, []

    date_to_idx = {pt.week_mid_date: idx for idx, pt in enumerate(weekly)}
    ev_start = date_to_idx.get(event.start_date, 0)
    ev_end = date_to_idx.get(event.end_date, ev_start)
    half = window_weeks // 2

    if event.method == "cpd":
        end_idx = min(n - 1, ev_end)
        start_idx = max(0, end_idx - window_weeks + 1)
    elif event.method == "ewma":
        start_idx = max(0, ev_start - half)
        end_idx = min(n - 1, ev_end + 10)
        if end_idx - start_idx + 1 < window_weeks:
            end_idx = min(n - 1, start_idx + window_weeks - 1)
            start_idx = max(0, end_idx - window_weeks + 1)
    else:
        center = (ev_start + ev_end) // 2
        start_idx = max(0, center - half)
        end_idx = min(n - 1, start_idx + window_weeks - 1)
        start_idx = max(0, end_idx - window_weeks + 1)

    return start_idx, end_idx, list(weekly[start_idx : end_idx + 1])


def build_timeline_options(
    weekly: Sequence[WeeklyEfficiencyPoint],
    events: Sequence[AnomalyEvent],
    *,
    efficiency_mode: EfficiencyMode = "raw",
    show_upper: bool = False,
    show_warn: bool = False,
    enabled_methods: set[MethodKey] | None = None,
    selected_event_id: str | None = None,
) -> dict[str, Any]:
    """エリア C: 週次発電効率 全体俯瞰タイムライン＋密着 3 種別イベント帯の ECharts オプション.

    Args:
        weekly: 週次発電効率系列。
        events: 全異常イベント一覧。
        efficiency_mode: `"raw"`（未調整＋季節復元基準線）または `"sa"`（季節調整後＋逐次基準線）。
        show_upper: 上振れイベント表示フラグ。
        show_warn: 注意レベルイベント表示フラグ。
        enabled_methods: 有効化する手法セット（省略時は全 3 手法）。
        selected_event_id: 現在選択中のイベント ID。

    Returns:
        `ui.echart` へそのまま渡せるオプション辞書。
    """
    methods: set[MethodKey] = (
        enabled_methods if enabled_methods is not None else {"t2", "ewma", "cpd"}
    )
    visible_events = filter_visible_events(
        events,
        show_upper=show_upper,
        show_warn=show_warn,
        enabled_methods=methods,
    )

    dates = [pt.week_mid_date for pt in weekly]
    eff_values: list[float | None] = []
    base_values: list[float | None] = []
    for pt in weekly:
        if efficiency_mode == "sa":
            eff_values.append(
                round(pt.sa_efficiency * 100.0, 2) if pt.sa_efficiency is not None else None
            )
            base_values.append(
                round(pt.baseline_sa_efficiency * 100.0, 2)
                if pt.baseline_sa_efficiency is not None
                else None
            )
        else:
            eff_values.append(round(pt.efficiency * 100.0, 2))
            base_values.append(
                round(pt.baseline_restored_efficiency * 100.0, 2)
                if pt.baseline_restored_efficiency is not None
                else None
            )

    # 下段イベント帯用データ（Y 軸カテゴリ: 0=直近1年の水準変化, 1=長期傾向のずれ, 2=単発の突発値）
    track_labels = [
        method_display_label("cpd"),
        method_display_label("ewma"),
        method_display_label("t2"),
    ]
    method_to_track: dict[MethodKey, int] = {"cpd": 0, "ewma": 1, "t2": 2}
    date_to_idx = {d: i for i, d in enumerate(dates)}

    band_points: list[dict[str, Any]] = []
    mark_areas: list[list[dict[str, Any]]] = []

    for ev in visible_events:
        color = _event_color(ev)
        is_selected = ev.event_id == selected_event_id
        track_y = method_to_track[ev.method]
        if is_selected:
            mark_areas.append(
                [
                    {
                        "xAxis": ev.start_date,
                        "itemStyle": {"color": COLOR_SELECTED_BG},
                    },
                    {"xAxis": ev.end_date},
                ]
            )
        for w_date in ev.week_dates:
            if w_date not in date_to_idx:
                continue
            band_points.append(
                {
                    "value": [w_date, track_y],
                    "eventId": ev.event_id,
                    "eventLabel": (
                        f"{method_display_label(ev.method)} / {event_status_label(ev)}"
                        f" ({ev.start_date}〜{ev.end_date})"
                    ),
                    "symbol": "diamond" if ev.method == "t2" else "roundRect",
                    "symbolSize": [11, 11] if is_selected else [8, 9],
                    "itemStyle": {
                        "color": color,
                        "borderColor": "#111827" if is_selected else color,
                        "borderWidth": 2 if is_selected else 0,
                        "opacity": 1.0 if ev.level == "alarm" else 0.72,
                    },
                }
            )

    eff_name = "季節調整後 発電効率 (%)" if efficiency_mode == "sa" else "未調整 発電効率 Y_w (%)"
    base_name = "逐次基準線 (%)" if efficiency_mode == "sa" else "季節復元 基準線 (%)"

    return {
        "animation": False,
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "line"},
        },
        "axisPointer": {"link": [{"xAxisIndex": "all"}]},
        "legend": {
            "top": 2,
            "right": 12,
            "textStyle": {"fontSize": 11, "color": "#475569"},
            "data": [eff_name, base_name],
        },
        "grid": [
            {"left": 56, "right": 20, "top": 32, "height": "58%"},
            {"left": 118, "right": 20, "top": "74%", "height": "20%"},
        ],
        "xAxis": [
            {
                "type": "category",
                "gridIndex": 0,
                "data": dates,
                "axisLabel": {"show": False},
                "axisTick": {"show": False},
            },
            {
                "type": "category",
                "gridIndex": 1,
                "data": dates,
                "axisLabel": {"fontSize": 10, "color": "#64748B"},
            },
        ],
        "yAxis": [
            {
                "type": "value",
                "gridIndex": 0,
                "name": "効率 (%)",
                "nameTextStyle": {"fontSize": 10, "color": "#64748B"},
                "scale": True,
                "axisLabel": {"fontSize": 10, "color": "#64748B"},
                "splitLine": {"lineStyle": {"color": "#E2E8F0"}},
            },
            {
                "type": "category",
                "gridIndex": 1,
                "data": track_labels,
                "axisLabel": {"fontSize": 10, "color": "#334155"},
                "splitLine": {"show": True, "lineStyle": {"color": "#F1F5F9"}},
            },
        ],
        "series": [
            {
                "name": base_name,
                "type": "line",
                "xAxisIndex": 0,
                "yAxisIndex": 0,
                "data": base_values,
                "showSymbol": False,
                "lineStyle": {"color": COLOR_BASELINE_LINE, "width": 1.4, "type": "dashed"},
                "z": 1,
            },
            {
                "name": eff_name,
                "type": "line",
                "xAxisIndex": 0,
                "yAxisIndex": 0,
                "data": eff_values,
                "showSymbol": False,
                "lineStyle": {"color": COLOR_ACTUAL_LINE, "width": 1.6},
                "markArea": {"silent": True, "data": mark_areas} if mark_areas else {},
                "z": 2,
            },
            {
                "name": "検知イベント",
                "type": "scatter",
                "xAxisIndex": 1,
                "yAxisIndex": 1,
                "data": band_points,
                "z": 4,
            },
        ],
    }


def build_drilldown_options(
    weekly: Sequence[WeeklyEfficiencyPoint],
    event: AnomalyEvent,
    all_events: Sequence[AnomalyEvent],
    *,
    efficiency_mode: EfficiencyMode = "sa",
    window_weeks: int = 52,
) -> dict[str, Any]:
    """エリア D: 選択イベントの 52 週詳細診断 ECharts オプションを構築する.

    - CPD（水準変化）のみ変化点 τ̂ 前後の 2 水準段差線（未調整時は季節復元カーブ）を描画。
    - SS-EWMA / 逐次 T² は逐次基準線を描画。
    - 同期間内の T² 除外突発値・SS-EWMA 継続異常帯・週次実発電量（右軸バー）を重ね表示。

    Args:
        weekly: 全週次発電効率系列。
        event: 詳細診断対象の選択イベント。
        all_events: 同期間内の他手法イベントを重ね表示するための全イベント一覧。
        efficiency_mode: `"sa"`（既定：季節調整後）または `"raw"`（未調整）。
        window_weeks: ズーム窓幅（既定 52 週）。

    Returns:
        `ui.echart` へそのまま渡せるオプション辞書。
    """
    _, _, sliced = slice_drilldown_window(weekly, event, window_weeks=window_weeks)
    dates = [pt.week_mid_date for pt in sliced]
    date_set = set(dates)

    eff_values: list[float | None] = []
    ref_values: list[float | None] = []
    kwh_values: list[float] = []
    t2_excluded_points: list[dict[str, Any]] = []

    use_cpd_two_level = (
        event.method == "cpd"
        and event.tau_date is not None
        and event.pre_level_sa is not None
        and event.post_level_sa is not None
    )

    for pt in sliced:
        kwh_values.append(round(pt.actual_kwh, 1))
        if efficiency_mode == "sa":
            eff_val = round(pt.sa_efficiency * 100.0, 2) if pt.sa_efficiency is not None else None
            base_val = (
                round(pt.baseline_sa_efficiency * 100.0, 2)
                if pt.baseline_sa_efficiency is not None
                else None
            )
        else:
            eff_val = round(pt.efficiency * 100.0, 2)
            base_val = (
                round(pt.baseline_restored_efficiency * 100.0, 2)
                if pt.baseline_restored_efficiency is not None
                else None
            )
        eff_values.append(eff_val)

        if use_cpd_two_level and event.tau_date is not None:
            level_sa = (
                event.pre_level_sa if pt.week_mid_date <= event.tau_date else event.post_level_sa
            )
            if level_sa is not None:
                if efficiency_mode == "raw" and pt.seasonal_index is not None:
                    ref_values.append(round(level_sa * pt.seasonal_index * 100.0, 2))
                else:
                    ref_values.append(round(level_sa * 100.0, 2))
            else:
                ref_values.append(base_val)
        else:
            ref_values.append(base_val)

        if pt.is_t2_excluded and eff_val is not None:
            t2_excluded_points.append(
                {
                    "value": [pt.week_mid_date, eff_val],
                    "itemStyle": {"color": "#7C3AED"},
                }
            )

    # 選択イベント帯および同期間内の SS-EWMA 確定異常帯を markArea へ配置
    mark_areas: list[list[dict[str, Any]]] = []
    if event.start_date in date_set and event.end_date in date_set:
        mark_areas.append(
            [
                {
                    "name": "選択検知区間",
                    "xAxis": event.start_date,
                    "itemStyle": {"color": "rgba(220, 38, 38, 0.16)"},
                },
                {"xAxis": event.end_date},
            ]
        )
    for other in all_events:
        if other.event_id == event.event_id or other.method != "ewma" or other.level != "alarm":
            continue
        if other.start_date in date_set and other.end_date in date_set:
            mark_areas.append(
                [
                    {
                        "name": "長期傾向ずれ",
                        "xAxis": other.start_date,
                        "itemStyle": {"color": "rgba(217, 119, 6, 0.12)"},
                    },
                    {"xAxis": other.end_date},
                ]
            )

    mark_lines: list[dict[str, Any]] = []
    if event.method == "cpd" and event.tau_date is not None and event.tau_date in date_set:
        mark_lines.append(
            {
                "xAxis": event.tau_date,
                "label": {"formatter": f"変化点 {event.tau_date}", "fontSize": 10},
                "lineStyle": {"color": COLOR_LOWER_ALARM, "width": 1.6, "type": "dashed"},
            }
        )

    eff_label = "季節調整後 効率 (%)" if efficiency_mode == "sa" else "未調整 効率 (%)"
    ref_label = "変化点前後 2水準" if use_cpd_two_level else "逐次基準線"

    return {
        "animation": False,
        "tooltip": {"trigger": "axis"},
        "legend": {
            "top": 2,
            "right": 12,
            "textStyle": {"fontSize": 11, "color": "#475569"},
        },
        "grid": {"left": 56, "right": 56, "top": 36, "bottom": 30},
        "xAxis": {
            "type": "category",
            "data": dates,
            "axisLabel": {"fontSize": 10, "color": "#64748B"},
        },
        "yAxis": [
            {
                "type": "value",
                "name": "効率 (%)",
                "nameTextStyle": {"fontSize": 10, "color": "#64748B"},
                "scale": True,
                "axisLabel": {"fontSize": 10, "color": "#64748B"},
                "splitLine": {"lineStyle": {"color": "#E2E8F0"}},
            },
            {
                "type": "value",
                "name": "発電量 (kWh/週)",
                "nameTextStyle": {"fontSize": 10, "color": "#94A3B8"},
                "axisLabel": {"fontSize": 10, "color": "#94A3B8"},
                "splitLine": {"show": False},
            },
        ],
        "series": [
            {
                "name": "実発電量 (kWh/週)",
                "type": "bar",
                "yAxisIndex": 1,
                "data": kwh_values,
                "itemStyle": {"color": "rgba(148, 163, 184, 0.28)"},
                "barMaxWidth": 12,
                "z": 1,
            },
            {
                "name": ref_label,
                "type": "line",
                "yAxisIndex": 0,
                "data": ref_values,
                "showSymbol": False,
                "step": "end" if (use_cpd_two_level and efficiency_mode == "sa") else False,
                "lineStyle": {
                    "color": COLOR_LOWER_ALARM if use_cpd_two_level else COLOR_BASELINE_LINE,
                    "width": 1.8 if use_cpd_two_level else 1.4,
                    "type": "solid" if use_cpd_two_level else "dashed",
                },
                "z": 2,
            },
            {
                "name": eff_label,
                "type": "line",
                "yAxisIndex": 0,
                "data": eff_values,
                "showSymbol": True,
                "symbolSize": 4,
                "lineStyle": {"color": COLOR_ACTUAL_LINE, "width": 1.8},
                "markArea": {"silent": True, "data": mark_areas} if mark_areas else {},
                "markLine": {"silent": True, "symbol": "none", "data": mark_lines}
                if mark_lines
                else {},
                "z": 3,
            },
            {
                "name": "除外された突発値",
                "type": "scatter",
                "yAxisIndex": 0,
                "data": t2_excluded_points,
                "symbol": "diamond",
                "symbolSize": 10,
                "z": 4,
            },
        ],
    }
