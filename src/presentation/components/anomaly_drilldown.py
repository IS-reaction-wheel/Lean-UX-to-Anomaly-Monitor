"""エリア D（検知区間の 52 週詳細診断）コンポーネント."""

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


def render_anomaly_drilldown(
    state: DashboardState,
    anomaly: AnomalyAnalysisResult,
    event: AnomalyEvent,
    ordered_events: list[AnomalyEvent],
    *,
    on_select_event: Callable[[str], None],
    on_close: Callable[[], None],
    on_change_mode: Callable[[EfficiencyMode], None],
) -> None:
    """選択イベント直下に展開する 52 週詳細診断エリアを描画する.

    Args:
        state: 画面状態。
        anomaly: 異常検知結果 DTO。
        event: 選択中の異常イベント。
        ordered_events: 前後ナビゲーション用のイベント並び（新しい順）。
        on_select_event: 前後イベント移動時のコールバック。
        on_close: 詳細診断を閉じるコールバック。
        on_change_mode: 52 週ズームの季節調整後／未調整切替コールバック。
    """
    idx_list = [i for i, e in enumerate(ordered_events) if e.event_id == event.event_id]
    cur_pos = idx_list[0] if idx_list else -1
    # ordered_events は新しい順（0 が最新）
    newer_ev = ordered_events[cur_pos - 1] if cur_pos > 0 else None
    older_ev = ordered_events[cur_pos + 1] if (0 <= cur_pos < len(ordered_events) - 1) else None

    title_period = (
        f"{event.start_date} 週"
        if event.span_weeks == 1
        else f"{event.start_date} 〜 {event.end_date}"
    )
    plain_memo, tech_memo = build_event_causal_memo(event, anomaly.config)

    with ui.card().classes(
        "w-full bg-white border-2 border-slate-300 shadow-none rounded-lg p-4 gap-3"
    ):
        # ヘッダー（種別・期間・前後移動・閉じる）
        with ui.row().classes(
            "w-full items-center justify-between flex-wrap gap-2 pb-2 border-b border-slate-200"
        ):
            with ui.row().classes("items-center gap-2.5 flex-wrap"):
                ui.label(f"詳細診断：{title_period}").classes(
                    "text-sm font-bold text-slate-900 num"
                )
                ui.label(method_display_label(event.method)).classes(
                    "text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-800"
                )
                ui.label(event_status_label(event)).classes(
                    f"text-xs font-semibold px-2 py-0.5 rounded border {event_badge_classes(event)}"
                )
                if event.tau_date is not None:
                    ui.label(f"推定変化点：{event.tau_date}").classes(
                        "text-xs text-red-700 font-medium num"
                    )

            with ui.row().classes("items-center gap-1.5"):
                btn_older = ui.button(
                    "◀ 前の検知（古い）",
                    on_click=lambda: on_select_event(older_ev.event_id) if older_ev else None,
                ).props("outline dense size=xs color=grey-8 no-caps")
                if older_ev is None:
                    btn_older.disable()

                btn_newer = ui.button(
                    "次の検知（新しい） ▶",
                    on_click=lambda: on_select_event(newer_ev.event_id) if newer_ev else None,
                ).props("outline dense size=xs color=grey-8 no-caps")
                if newer_ev is None:
                    btn_newer.disable()

                ui.button("閉じる", icon="close", on_click=on_close).props(
                    "flat dense size=xs color=grey-7 no-caps"
                )

        # 本体 2 カラム（左 68%：52 週ズームグラフ、右 32%：定量影響カード＋因果メモ）
        with ui.row().classes("w-full items-stretch gap-4 flex-nowrap"):
            with ui.column().classes("w-[68%] gap-2"):
                with ui.row().classes("w-full items-center justify-between"):
                    ui.label(
                        f"周辺 {anomaly.config.cpd_window_weeks} 週ズーム（効率＋実発電量）"
                    ).classes("text-xs font-semibold text-slate-700")
                    with ui.row().classes("items-center gap-1"):
                        for mode_key, label in (("sa", "季節調整後（推奨）"), ("raw", "未調整")):
                            is_active = state.drilldown_efficiency_mode == mode_key
                            props = (
                                "unelevated dense size=xs color=blue-8 no-caps"
                                if is_active
                                else "outline dense size=xs color=grey-7 no-caps"
                            )
                            ui.button(
                                label,
                                on_click=lambda _, m=mode_key: on_change_mode(m),
                            ).props(props)

                options = build_drilldown_options(
                    anomaly.weekly,
                    event,
                    anomaly.events,
                    efficiency_mode=state.drilldown_efficiency_mode,
                    window_weeks=anomaly.config.cpd_window_weeks,
                )
                ui.echart(options).classes("w-full h-[300px]")

            with ui.column().classes("w-[32%] gap-2.5"):
                # 定量影響カード
                with ui.column().classes(
                    "w-full bg-slate-50 border border-slate-200 rounded-md p-3 gap-2"
                ):
                    ui.label("定量的な影響").classes("text-xs font-semibold text-slate-800")
                    with ui.grid(columns=2).classes("w-full gap-2"):
                        with ui.column().classes("gap-0"):
                            ui.label("基準との効率差").classes("text-[11px] text-slate-500")
                            pt_cls = (
                                "text-red-700"
                                if (event.diff_pt is not None and event.diff_pt < 0)
                                else "text-blue-700"
                            )
                            ui.label(format_diff_pt(event.diff_pt)).classes(
                                f"text-base font-bold num {pt_cls}"
                            )
                        with ui.column().classes("gap-0"):
                            ui.label("期待発電量との差").classes("text-[11px] text-slate-500")
                            kwh_cls = (
                                "text-red-700"
                                if (event.diff_kwh is not None and event.diff_kwh < 0)
                                else "text-blue-700"
                            )
                            ui.label(format_diff_kwh(event.diff_kwh)).classes(
                                f"text-base font-bold num {kwh_cls}"
                            )

                    if (
                        event.method == "cpd"
                        and event.pre_level_sa is not None
                        and event.post_level_sa is not None
                    ):
                        ui.label(
                            f"変化前平均 {format_efficiency_pct(event.pre_level_sa)} → "
                            f"変化後平均 {format_efficiency_pct(event.post_level_sa)}"
                        ).classes("text-xs text-slate-700 num")

                    with ui.expansion("計算定義の補足").classes(
                        "w-full text-[11px] text-slate-500"
                    ):
                        ui.label(
                            "・期待発電量 = 週次理論発電量 × 逐次基準効率 × 季節指数\n"
                            "・水準変化の効率差は推定変化点前後の季節調整後平均の差（pt）を表示"
                        ).classes("text-[11px] text-slate-600 whitespace-pre-line p-1")

                # 日常語の因果メモ＋統計的根拠（段階開示）
                with ui.column().classes(
                    "w-full bg-slate-50 border border-slate-200 rounded-md p-3 gap-1.5"
                ):
                    ui.label("この検知の見方").classes("text-xs font-semibold text-slate-800")
                    ui.label(plain_memo).classes("text-xs text-slate-700 leading-relaxed")
                    with ui.expansion("統計的根拠（詳細）").classes(
                        "w-full text-[11px] text-slate-500 mt-1"
                    ):
                        ui.label(tech_memo).classes("text-[11px] text-slate-600 p-1")
