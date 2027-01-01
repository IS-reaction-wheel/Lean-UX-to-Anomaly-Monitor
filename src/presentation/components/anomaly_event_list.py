"""エリア B2（要確認の検知一覧）コンポーネント."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from src.application.dto import AnomalyAnalysisResult, AnomalyEvent
from src.presentation.presenters.anomaly_formatters import (
    event_badge_classes,
    event_status_label,
    format_diff_pt,
    method_display_label,
)
from src.presentation.state import DashboardState, EventListFilter


def get_filtered_event_list(
    anomaly: AnomalyAnalysisResult,
    list_filter: EventListFilter,
) -> list[AnomalyEvent]:
    """一覧フィルタ（低下のみ／すべて）に応じた表示対象イベント一覧を返す."""
    if list_filter == "lower_only":
        return [ev for ev in anomaly.events if ev.direction == "lower" and ev.level == "alarm"]
    return list(anomaly.events)


def render_anomaly_event_list(
    state: DashboardState,
    anomaly: AnomalyAnalysisResult,
    *,
    on_select_event: Callable[[str], None],
    on_change_filter: Callable[[EventListFilter], None],
) -> None:
    """異常モニタリング左ペイン（要確認の検知一覧）を描画する.

    Args:
        state: 画面状態。
        anomaly: 異常検知結果 DTO。
        on_select_event: イベント選択時のコールバック（引数: `event_id`）。
        on_change_filter: フィルタ切替コールバック。
    """
    visible = get_filtered_event_list(anomaly, state.event_list_filter)

    with ui.card().classes(
        "w-full h-full bg-white border border-slate-200 shadow-none rounded-lg p-3 gap-2"
    ):
        with ui.row().classes("w-full items-center justify-between"):
            with ui.column().classes("gap-0"):
                ui.label("要確認の検知一覧").classes("text-sm font-semibold text-slate-800")
                ui.label("選択すると下に 52 週詳細診断を表示").classes("text-[11px] text-slate-500")
            with ui.row().classes("gap-1"):
                for key, label in (("lower_only", "低下のみ"), ("all", "すべて")):
                    is_active = state.event_list_filter == key
                    props = (
                        "unelevated dense size=xs color=red-8 no-caps"
                        if is_active
                        else "outline dense size=xs color=grey-7 no-caps"
                    )
                    ui.button(
                        label,
                        on_click=lambda _, k=key: on_change_filter(k),
                    ).props(props)

        if not visible:
            with ui.column().classes(
                "w-full py-8 px-3 items-center text-center bg-slate-50 rounded border "
                "border-dashed border-slate-200 gap-1"
            ):
                if state.event_list_filter == "lower_only":
                    ui.label("効率低下の確定検知はありません").classes(
                        "text-xs font-semibold text-emerald-700"
                    )
                    ui.label("「すべて」に切り替えると上振れ・注意レベルも確認できます。").classes(
                        "text-[11px] text-slate-500"
                    )
                else:
                    ui.label("検知されたイベントはありません").classes("text-xs text-slate-500")
            return

        with ui.scroll_area().classes("w-full h-[360px] pr-1"):
            with ui.column().classes("w-full gap-1.5"):
                for ev in visible:
                    is_selected = ev.event_id == state.selected_event_id
                    row_cls = "w-full p-2.5 rounded-md border cursor-pointer transition " + (
                        "bg-red-50 border-red-400 ring-1 ring-red-300"
                        if is_selected
                        else "bg-white border-slate-200 hover:bg-slate-50"
                    )
                    card = ui.column().classes(row_cls)
                    card.on("click", lambda _, eid=ev.event_id: on_select_event(eid))
                    with card:
                        with ui.row().classes("w-full items-center justify-between gap-1"):
                            ui.label(method_display_label(ev.method)).classes(
                                "text-xs font-semibold text-slate-800"
                            )
                            ui.label(event_status_label(ev)).classes(
                                f"text-[10px] font-semibold px-1.5 py-0.5 rounded border "
                                f"{event_badge_classes(ev)}"
                            )
                        period_txt = (
                            ev.start_date
                            if ev.span_weeks == 1
                            else f"{ev.start_date} 〜 {ev.end_date}"
                        )
                        with ui.row().classes(
                            "w-full items-center justify-between text-[11px] text-slate-600 num"
                        ):
                            ui.label(f"{period_txt}（{ev.span_weeks}週）")
                            diff_cls = (
                                "text-red-700 font-semibold"
                                if (ev.diff_pt is not None and ev.diff_pt < 0)
                                else "text-blue-700 font-medium"
                            )
                            ui.label(format_diff_pt(ev.diff_pt)).classes(diff_cls)
                        if ev.tau_date is not None:
                            ui.label(f"変化の境目（推定）: {ev.tau_date}").classes(
                                "text-[10px] text-slate-500 num"
                            )
