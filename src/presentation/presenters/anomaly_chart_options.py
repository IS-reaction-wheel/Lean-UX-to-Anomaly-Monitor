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
COLOR_BASELINE_LINE = "#94A3B8"
COLOR_LOWER_ALARM = "#DC2626"
COLOR_UPPER_ALARM = "#2563EB"
COLOR_WARN = "#D97706"
COLOR_KWH_BAR = "rgba(148, 163, 184, 0.30)"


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
    """イベントの方向・判定レベルに応じた主表示色を返す."""
    if event.level == "warn":
        return COLOR_WARN
    return COLOR_LOWER_ALARM if event.direction == "lower" else COLOR_UPPER_ALARM


def _event_area_rgba(event: AnomalyEvent, *, alpha: float = 0.16) -> str:
    """イベントの方向・判定レベルに応じた網掛け背景色（RGBA）を返す."""
    if event.level == "warn":
        return f"rgba(217, 119, 6, {alpha})"
    if event.direction == "lower":
        return f"rgba(220, 38, 38, {alpha})"
    return f"rgba(37, 99, 235, {alpha})"


def _build_mark_area_span(
    start_idx: int,
    end_idx: int,
    color_rgba: str,
    *,
    border_color: str | None = None,
    border_width: float = 0.0,
) -> list[dict[str, Any]]:
    """カテゴリ軸上で単週（start == end）でも幅が消えない markArea 範囲を生成する."""
    item_style: dict[str, Any] = {"color": color_rgba}
    if border_color is not None and border_width > 0.0:
        item_style["borderColor"] = border_color
        item_style["borderWidth"] = border_width
    return [
        {
            "xAxis": max(0.0, start_idx - 0.45),
            "itemStyle": item_style,
        },
        {
            "xAxis": end_idx + 0.45,
        },
    ]


def _split_contiguous_index_spans(
    indices: Sequence[int],
    *,
    max_gap: int = 2,
) -> list[tuple[int, int]]:
    """昇順インデックス列をギャップ max_gap 以内の連続サブ区間リストへ分割する."""
    if not indices:
        return []
    ordered = sorted(set(indices))
    spans: list[tuple[int, int]] = []
    cur_start = ordered[0]
    cur_end = ordered[0]
    for idx in ordered[1:]:
        if idx - cur_end <= max_gap + 1:
            cur_end = idx
        else:
            spans.append((cur_start, cur_end))
            cur_start = idx
            cur_end = idx
    spans.append((cur_start, cur_end))
    return spans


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

    track_labels = [
        method_display_label("cpd"),
        method_display_label("ewma"),
        method_display_label("t2"),
    ]
    method_to_track: dict[MethodKey, int] = {"cpd": 0, "ewma": 1, "t2": 2}
    date_to_idx = {d: i for i, d in enumerate(dates)}

    band_points: list[dict[str, Any]] = []
    mark_areas: list[list[dict[str, Any]]] = []
    mark_lines: list[dict[str, Any]] = []
    band_mark_areas: list[list[dict[str, Any]]] = []
    has_selection = selected_event_id is not None

    for ev in visible_events:
        color = _event_color(ev)
        is_selected = ev.event_id == selected_event_id
        track_y = method_to_track[ev.method]

        ev_indices = [date_to_idx[d] for d in ev.week_dates if d in date_to_idx]
        sub_spans = _split_contiguous_index_spans(ev_indices, max_gap=2)
        for s_idx, e_idx in sub_spans:
            if is_selected:
                mark_areas.append(
                    _build_mark_area_span(s_idx, e_idx, _event_area_rgba(ev, alpha=0.26))
                )
                band_mark_areas.append(
                    _build_mark_area_span(
                        s_idx,
                        e_idx,
                        _event_area_rgba(ev, alpha=0.14),
                        border_color=color,
                        border_width=1.5,
                    )
                )
            elif ev.level == "alarm":
                unselected_alpha = 0.04 if has_selection else 0.09
                mark_areas.append(
                    _build_mark_area_span(
                        s_idx, e_idx, _event_area_rgba(ev, alpha=unselected_alpha)
                    )
                )

        base_opacity = 1.0 if ev.level == "alarm" else 0.72
        marker_opacity = 1.0 if is_selected else (0.50 if has_selection else base_opacity)

        # CPD 確定イベントの推定変化点 τ̂：下段に白抜きダイヤ、選択中のみ上段に縦破線＋ラベル
        if (
            ev.method == "cpd"
            and ev.level == "alarm"
            and ev.tau_date is not None
            and ev.tau_date in date_to_idx
        ):
            band_points.append(
                {
                    "value": [ev.tau_date, track_y],
                    "eventId": ev.event_id,
                    "eventLabel": (
                        f"推定変化点 {ev.tau_date}（{method_display_label(ev.method)} / "
                        f"{event_status_label(ev)}）"
                    ),
                    "symbol": "diamond",
                    "symbolSize": 11 if is_selected else 8,
                    "itemStyle": {
                        "color": "#FFFFFF",
                        "borderColor": color,
                        "borderWidth": 2,
                        "opacity": marker_opacity,
                    },
                }
            )
            if is_selected:
                mark_lines.append(
                    {
                        "xAxis": ev.tau_date,
                        "label": {
                            "formatter": f"変化点 {ev.tau_date}",
                            "fontSize": 10,
                            "color": color,
                            "distance": 2,
                        },
                        "lineStyle": {"color": color, "width": 1.6, "type": "dashed"},
                    }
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
                    "symbol": "triangle" if ev.method == "t2" else "roundRect",
                    "symbolSize": [9, 13] if is_selected else [7, 8],
                    "itemStyle": {
                        "color": color,
                        "borderWidth": 0,
                        "opacity": marker_opacity,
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
            "top": 0,
            "right": 18,
            "itemHeight": 10,
            "textStyle": {"fontSize": 11, "color": "#475569"},
            "data": [eff_name, base_name],
        },
        "grid": [
            {"left": 112, "right": 18, "top": 44, "height": "52%"},
            {"left": 112, "right": 18, "top": "74%", "height": "20%"},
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
                "itemStyle": {"color": COLOR_BASELINE_LINE},
                "lineStyle": {"color": COLOR_BASELINE_LINE, "width": 1.4, "type": "dashed"},
                "emphasis": {"disabled": True},
                "z": 1,
            },
            {
                "name": eff_name,
                "type": "line",
                "xAxisIndex": 0,
                "yAxisIndex": 0,
                "data": eff_values,
                "showSymbol": False,
                "itemStyle": {"color": COLOR_ACTUAL_LINE},
                "lineStyle": {"color": COLOR_ACTUAL_LINE, "width": 1.5},
                "markArea": {
                    "silent": True,
                    "label": {"show": False},
                    "data": mark_areas,
                },
                "markLine": {
                    "silent": True,
                    "symbol": "none",
                    "data": mark_lines,
                },
                "z": 2,
            },
            {
                "name": "検知イベント",
                "type": "scatter",
                "xAxisIndex": 1,
                "yAxisIndex": 1,
                "data": band_points,
                "markArea": {
                    "silent": True,
                    "label": {"show": False},
                    "data": band_mark_areas,
                },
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
    show_kwh: bool = False,
    window_weeks: int = 52,
) -> dict[str, Any]:
    """エリア D: 選択イベントの 52 週詳細診断 ECharts オプションを構築する.

    - CPD（水準変化）のみ変化点 τ̂ 前後の 2 水準段差線（未調整時は季節復元カーブ）を描画。
    - SS-EWMA / 逐次 T² は逐次基準線を描画。
    - 水準線・変化点・網掛けの色はイベントの方向・判定レベル
      （赤＝低下／青＝上振れ／黄＝注意）に連動。
    - 1 週のみのイベントでもカテゴリインデックス幅（±0.45）で網掛けが確実に表示される。

    Args:
        weekly: 全週次発電効率系列。
        event: 詳細診断対象の選択イベント。
        all_events: 同期間内の他手法イベントを重ね表示するための全イベント一覧。
        efficiency_mode: `"sa"`（既定：季節調整後）または `"raw"`（未調整）。
        show_kwh: 右軸に週次実発電量（kWh/週）を重ね表示するか（既定 `False`）。
        window_weeks: ズーム窓幅（既定 52 週）。

    Returns:
        `ui.echart` へそのまま渡せるオプション辞書。
    """
    _, _, sliced = slice_drilldown_window(weekly, event, window_weeks=window_weeks)
    dates = [pt.week_mid_date for pt in sliced]
    date_to_idx = {d: i for i, d in enumerate(dates)}

    event_color = _event_color(event)
    event_area_color = _event_area_rgba(event, alpha=0.18)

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

    # 選択イベント帯（1 週イベントでも幅 ±0.45 で確実に網掛け表示）
    mark_areas: list[list[dict[str, Any]]] = []
    ev_s_idx = date_to_idx.get(event.start_date)
    ev_e_idx = date_to_idx.get(event.end_date)
    if ev_s_idx is not None and ev_e_idx is not None:
        mark_areas.append(_build_mark_area_span(ev_s_idx, ev_e_idx, event_area_color))

    # 同期間内の他手法（SS-EWMA 確定）帯も薄く重ねる
    for other in all_events:
        if other.event_id == event.event_id or other.method != "ewma" or other.level != "alarm":
            continue
        o_s = date_to_idx.get(other.start_date)
        o_e = date_to_idx.get(other.end_date)
        if o_s is not None and o_e is not None:
            mark_areas.append(_build_mark_area_span(o_s, o_e, _event_area_rgba(other, alpha=0.09)))

    mark_lines: list[dict[str, Any]] = []
    if event.method == "cpd" and event.tau_date is not None and event.tau_date in date_to_idx:
        mark_lines.append(
            {
                "xAxis": event.tau_date,
                "label": {
                    "formatter": f"変化点 {event.tau_date}",
                    "fontSize": 10,
                    "color": event_color,
                    "distance": 4,
                },
                "lineStyle": {"color": event_color, "width": 1.6, "type": "dashed"},
            }
        )

    eff_label = "季節調整後 効率 (%)" if efficiency_mode == "sa" else "未調整 効率 (%)"
    ref_label = "変化点前後 2水準" if use_cpd_two_level else "逐次基準線"
    ref_color = event_color if use_cpd_two_level else COLOR_BASELINE_LINE

    series: list[dict[str, Any]] = []
    if show_kwh:
        series.append(
            {
                "name": "実発電量 (kWh/週)",
                "type": "bar",
                "yAxisIndex": 1,
                "data": kwh_values,
                "itemStyle": {"color": COLOR_KWH_BAR},
                "emphasis": {"disabled": True},
                "select": {"disabled": True},
                "barMaxWidth": 12,
                "z": 1,
            }
        )

    series.extend(
        [
            {
                "name": ref_label,
                "type": "line",
                "yAxisIndex": 0,
                "data": ref_values,
                "showSymbol": False,
                "step": "end" if (use_cpd_two_level and efficiency_mode == "sa") else False,
                "itemStyle": {"color": ref_color},
                "lineStyle": {
                    "color": ref_color,
                    "width": 1.8 if use_cpd_two_level else 1.4,
                    "type": "solid" if use_cpd_two_level else "dashed",
                },
                "emphasis": {"disabled": True},
                "z": 2,
            },
            {
                "name": eff_label,
                "type": "line",
                "yAxisIndex": 0,
                "data": eff_values,
                "showSymbol": True,
                "symbolSize": 4,
                "itemStyle": {"color": COLOR_ACTUAL_LINE},
                "lineStyle": {"color": COLOR_ACTUAL_LINE, "width": 1.8},
                "markArea": {
                    "silent": True,
                    "label": {"show": False},
                    "data": mark_areas,
                },
                "markLine": {
                    "silent": True,
                    "symbol": "none",
                    "data": mark_lines,
                },
                "z": 3,
            },
            {
                "name": "除外された突発値",
                "type": "scatter",
                "yAxisIndex": 0,
                "data": t2_excluded_points,
                "symbol": "diamond",
                "symbolSize": 9,
                "itemStyle": {"color": "#7C3AED"},
                "z": 4,
            },
        ]
    )

    y_axes: list[dict[str, Any]] = [
        {
            "type": "value",
            "name": "効率 (%)",
            "nameGap": 10,
            "nameTextStyle": {"fontSize": 10, "color": "#64748B"},
            "scale": True,
            "axisLabel": {"fontSize": 10, "color": "#64748B"},
            "splitLine": {"lineStyle": {"color": "#E2E8F0"}},
        }
    ]
    if show_kwh:
        y_axes.append(
            {
                "type": "value",
                "name": "kWh/週",
                "nameGap": 10,
                "nameTextStyle": {"fontSize": 10, "color": "#94A3B8"},
                "axisLabel": {"fontSize": 10, "color": "#94A3B8"},
                "splitLine": {"show": False},
            }
        )

    return {
        "animation": False,
        "tooltip": {"trigger": "axis"},
        "legend": {
            "top": 2,
            "left": "center",
            "itemGap": 14,
            "textStyle": {"fontSize": 11, "color": "#475569"},
        },
        "grid": {"left": 52, "right": 50 if show_kwh else 20, "top": 48, "bottom": 28},
        "xAxis": {
            "type": "category",
            "data": dates,
            "axisLabel": {"fontSize": 10, "color": "#64748B"},
        },
        "yAxis": y_axes,
        "series": series,
    }
