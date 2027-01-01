"""エリア D（検知区間の 52 週詳細診断：インプレース更新＆モック準拠定量カード）."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from src.application.dto import AnomalyAnalysisResult, AnomalyEvent
from src.presentation.presenters.anomaly_chart_options import build_drilldown_options
from src.presentation.presenters.anomaly_formatters import (
    build_event_causal_memo,
    event_badge_classes,
    event_status_label,
    format_diff_kwh,
    format_diff_pt,
    format_efficiency_pct,
    method_display_label,
)
from src.presentation.state import DashboardState, EfficiencyMode


def _compute_event_totals(
    anomaly: AnomalyAnalysisResult,
    event: AnomalyEvent,
) -> tuple[float, float | None, float | None, float | None]:
    """検知区間内の `(実発電量合計, 期待発電量合計, 基準平均効率, 実測平均効率)` を算出する."""
    start_d = event.start_date
    end_d = event.end_date
    if event.method == "cpd" and event.tau_date is not None:
        # CPD は変化点より後〜終了週を集計対象とする
        in_span = [pt for pt in anomaly.weekly if event.tau_date < pt.week_mid_date <= end_d]
    else:
        in_span = [pt for pt in anomaly.weekly if start_d <= pt.week_mid_date <= end_d]

    if not in_span:
        return 0.0, None, None, None
    actual_sum = sum(pt.actual_kwh for pt in in_span)
    exp_vals = [pt.expected_kwh for pt in in_span if pt.expected_kwh is not None]
    exp_sum = sum(exp_vals) if exp_vals else None
    base_vals = [
        pt.baseline_restored_efficiency
        for pt in in_span
        if pt.baseline_restored_efficiency is not None
    ]
    base_avg = sum(base_vals) / len(base_vals) if base_vals else None
    actual_avg = sum(pt.efficiency for pt in in_span) / len(in_span)
    return actual_sum, exp_sum, base_avg, actual_avg


def render_anomaly_drilldown(
    state: DashboardState,
    anomaly: AnomalyAnalysisResult,
    event: AnomalyEvent,
    ordered_events: list[AnomalyEvent],
    *,
    on_select_event: Callable[[str], None],
    on_close: Callable[[], None],
) -> None:
    """選択イベント直下に展開する 52 週詳細診断エリアを描画する.

    季節調整後／未調整および週次実発電量重ね表示の切替は `chart.update()` で
    インプレース更新するため、画面リフレッシュやスクロール飛びが発生しない。

    Args:
        state: 画面状態。
        anomaly: 異常検知結果 DTO。
        event: 選択中の異常イベント。
        ordered_events: 前後ナビゲーション用のイベント並び（新しい順）。
        on_select_event: 前後イベント移動時のコールバック。
        on_close: 詳細診断を閉じるコールバック。
    """
    idx_list = [i for i, e in enumerate(ordered_events) if e.event_id == event.event_id]
    cur_pos = idx_list[0] if idx_list else -1
    newer_ev = ordered_events[cur_pos - 1] if cur_pos > 0 else None
    older_ev = ordered_events[cur_pos + 1] if (0 <= cur_pos < len(ordered_events) - 1) else None

    title_period = (
        f"{event.start_date} 週の異常診断"
        if event.span_weeks == 1
        else f"{event.start_date} 〜 {event.end_date} の詳細診断"
    )
    plain_memo, tech_memo = build_event_causal_memo(event, anomaly.config, anomaly.thresholds)
    actual_sum, exp_sum, base_avg, actual_avg = _compute_event_totals(anomaly, event)

    # 同期間に合流している他手法イベントを抽出
    overlapping = [
        other
        for other in anomaly.events
        if other.event_id != event.event_id
        and other.level == "alarm"
        and not (other.end_date < event.start_date or other.start_date > event.end_date)
    ]

    chart_holder: list[ui.echart] = []
    btn_sa_holder: list[ui.button] = []
    btn_raw_holder: list[ui.button] = []

    def _update_drilldown_chart() -> None:
        if not chart_holder:
            return
        new_opts = build_drilldown_options(
            anomaly.weekly,
            event,
            anomaly.events,
            efficiency_mode=state.drilldown_efficiency_mode,
            show_kwh=state.drilldown_show_kwh,
            window_weeks=anomaly.config.cpd_window_weeks,
        )
        chart = chart_holder[0]
        chart.options.clear()
        chart.options.update(new_opts)
        chart.update()

        if btn_sa_holder and btn_raw_holder:
            is_sa = state.drilldown_efficiency_mode == "sa"
            btn_sa_holder[0].props(
                "unelevated dense size=xs color=grey-10 no-caps"
                if is_sa
                else "outline dense size=xs color=grey-7 no-caps"
            )
            btn_raw_holder[0].props(
                "unelevated dense size=xs color=grey-10 no-caps"
                if not is_sa
                else "outline dense size=xs color=grey-7 no-caps"
            )

    def _set_mode(mode: EfficiencyMode) -> None:
        if state.drilldown_efficiency_mode == mode:
            return
        state.drilldown_efficiency_mode = mode
        _update_drilldown_chart()

    def _set_show_kwh(val: bool) -> None:
        state.drilldown_show_kwh = val
        _update_drilldown_chart()

    with ui.card().classes(
        "w-full bg-white border-2 border-slate-300 shadow-sm rounded-lg p-4 gap-3"
    ):
        # ヘッダー
        with ui.row().classes(
            "w-full items-center justify-between flex-wrap gap-2 pb-2.5 border-b border-slate-200"
        ):
            with ui.row().classes("items-center gap-2.5 flex-wrap"):
                ui.label(event_status_label(event)).classes(
                    f"text-xs font-bold px-2 py-0.5 rounded border {event_badge_classes(event)}"
                )
                ui.label(title_period).classes("text-base font-bold text-slate-900 num")
                ui.label(method_display_label(event.method)).classes(
                    "text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700"
                )
                if event.tau_date is not None:
                    tau_cls = "text-blue-700" if event.direction == "upper" else "text-red-700"
                    ui.label(f"推定変化点：{event.tau_date}").classes(
                        f"text-xs font-semibold num {tau_cls}"
                    )

            with ui.row().classes("items-center gap-1.5"):
                btn_older = ui.button(
                    "◀ 前の検知",
                    on_click=lambda: on_select_event(older_ev.event_id) if older_ev else None,
                ).props("outline dense size=xs color=grey-8 no-caps")
                if older_ev is None:
                    btn_older.disable()

                btn_newer = ui.button(
                    "次の検知 ▶",
                    on_click=lambda: on_select_event(newer_ev.event_id) if newer_ev else None,
                ).props("outline dense size=xs color=grey-8 no-caps")
                if newer_ev is None:
                    btn_newer.disable()

                ui.button("× 閉じる", on_click=on_close).props(
                    "outline dense size=xs color=grey-8 no-caps"
                )

        # 本体 2 カラム（左 1fr：52 週ズームグラフ、右 340px：定量影響＆合流サマリー）
        with ui.row().classes("w-full items-stretch gap-4 flex-nowrap"):
            with ui.column().classes("flex-1 min-w-0 gap-1.5"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                    with ui.row().classes("items-center gap-1"):
                        b_sa = ui.button(
                            "季節調整後（既定）",
                            on_click=lambda: _set_mode("sa"),
                        ).props(
                            "unelevated dense size=xs color=grey-10 no-caps"
                            if state.drilldown_efficiency_mode == "sa"
                            else "outline dense size=xs color=grey-7 no-caps"
                        )
                        b_raw = ui.button(
                            "未調整（生値）",
                            on_click=lambda: _set_mode("raw"),
                        ).props(
                            "unelevated dense size=xs color=grey-10 no-caps"
                            if state.drilldown_efficiency_mode == "raw"
                            else "outline dense size=xs color=grey-7 no-caps"
                        )
                        btn_sa_holder.append(b_sa)
                        btn_raw_holder.append(b_raw)

                    ui.checkbox(
                        "週次実発電量（kWh/週）を重ねて表示",
                        value=state.drilldown_show_kwh,
                        on_change=lambda e: _set_show_kwh(bool(e.value)),
                    ).props("dense size=xs").classes("text-xs text-slate-600")

                options = build_drilldown_options(
                    anomaly.weekly,
                    event,
                    anomaly.events,
                    efficiency_mode=state.drilldown_efficiency_mode,
                    show_kwh=state.drilldown_show_kwh,
                    window_weeks=anomaly.config.cpd_window_weeks,
                )
                chart = ui.echart(options).classes(
                    "w-full h-[315px] border border-slate-100 rounded"
                )
                chart_holder.append(chart)

            with ui.column().classes("w-[340px] shrink-0 gap-3"):
                # モック準拠の定量影響カード
                with ui.column().classes(
                    "w-full border border-slate-200 rounded-md p-3 bg-slate-50/70 gap-1.5"
                ):
                    ui.label("検知区間の定量影響").classes("text-xs font-bold text-slate-700")
                    with ui.grid(columns=2).classes("w-full gap-y-1 text-xs"):
                        ui.label("実発電量 合計").classes("text-slate-500")
                        ui.label(f"{actual_sum:,.1f} kWh").classes(
                            "text-right font-semibold num text-slate-800"
                        )
                        ui.label("期待発電量 合計").classes("text-slate-500")
                        ui.label(f"{exp_sum:,.1f} kWh" if exp_sum is not None else "—").classes(
                            "text-right font-semibold num text-slate-800"
                        )
                        ui.label("差分（ロス目安）").classes("text-slate-500")
                        kwh_cls = (
                            "text-red-700"
                            if (event.diff_kwh is not None and event.diff_kwh < 0)
                            else "text-blue-700"
                        )
                        ui.label(format_diff_kwh(event.diff_kwh)).classes(
                            f"text-right font-bold num {kwh_cls}"
                        )
                        ui.label("平均効率の変化").classes("text-slate-500")
                        pt_cls = (
                            "text-red-700"
                            if (event.diff_pt is not None and event.diff_pt < 0)
                            else "text-blue-700"
                        )
                        if (
                            event.method == "cpd"
                            and event.pre_level_sa is not None
                            and event.post_level_sa is not None
                        ):
                            eff_txt = (
                                f"{format_efficiency_pct(event.pre_level_sa)} → "
                                f"{format_efficiency_pct(event.post_level_sa)} "
                                f"({format_diff_pt(event.diff_pt)})"
                            )
                        elif base_avg is not None and actual_avg is not None:
                            eff_txt = (
                                f"{format_efficiency_pct(base_avg)} → "
                                f"{format_efficiency_pct(actual_avg)} "
                                f"({format_diff_pt(event.diff_pt)})"
                            )
                        else:
                            eff_txt = format_diff_pt(event.diff_pt)
                        ui.label(eff_txt).classes(f"text-right font-bold num {pt_cls}")

                    with ui.expansion("各指標の計算定義を見る").classes(
                        "w-full text-[11px] text-slate-500 mt-1"
                    ):
                        ui.label(
                            "・実発電量 合計：検知区間内の週次実発電量の合計（kWh）\n"
                            "・期待発電量 合計：気象理論発電量 × 季節復元基準効率 の合計\n"
                            "・差分（ロス目安）：実発電量 合計 − 期待発電量 合計"
                        ).classes("text-[11px] text-slate-500 whitespace-pre-line p-1")

                # 合流している検知結果＋因果メモ＋統計的根拠
                with ui.column().classes("w-full border border-slate-200 rounded-md p-3 gap-1.5"):
                    ui.label("この期間の見方・合流している検知").classes(
                        "text-xs font-bold text-slate-700"
                    )
                    ui.label(plain_memo).classes("text-xs text-slate-600 leading-relaxed")
                    if overlapping:
                        for ov in overlapping[:3]:
                            ui.label(
                                f"・合流：{method_display_label(ov.method)}"
                                f"（{event_status_label(ov)} / {ov.start_date}〜{ov.end_date}）"
                            ).classes("text-[11px] text-slate-600 num")
                    with ui.expansion("統計的根拠・専門指標を見る").classes(
                        "w-full text-[11px] text-slate-500 mt-1"
                    ):
                        ui.label(tech_memo).classes("text-[11px] text-slate-500 p-1")
