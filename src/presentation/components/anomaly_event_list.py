"""エリア B2（要確認の検知一覧：上振れ・軽微(注意)独立フィルタ対応）コンポーネント."""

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
from src.presentation.state import DashboardState


def get_filtered_event_list(
    anomaly: AnomalyAnalysisResult,
    *,
    show_upper: bool = False,
    show_warn: bool = False,
) -> list[AnomalyEvent]:
    """一覧フィルタ（低下確定ベース＋上振れ／注意(軽微)の独立トグル）に応じたイベントを返す.

    Args:
        anomaly: 異常検知結果 DTO。
        show_upper: 上振れイベントを含めるか。
        show_warn: 注意レベル（軽微な変化）を含めるか。

    Returns:
        表示対象の `AnomalyEvent` 一覧（新しい順）。
    """
    filtered: list[AnomalyEvent] = []
    for ev in anomaly.events:
        if ev.direction == "upper" and not show_upper:
            continue
        if ev.level == "warn" and not show_warn:
            continue
        filtered.append(ev)
    return filtered


def _selected_card_classes(event: AnomalyEvent) -> str:
    """イベントの方向・レベルに応じた選択時枠色クラスを返す."""
    if event.level == "warn":
        return "bg-amber-50 border-amber-500 ring-1 ring-amber-400"
    if event.direction == "upper":
        return "bg-blue-50 border-blue-500 ring-1 ring-blue-400"
    return "bg-red-50 border-red-500 ring-1 ring-red-400"


def render_anomaly_event_list(
    state: DashboardState,
    anomaly: AnomalyAnalysisResult,
    *,
    on_select_event: Callable[[str], None],
    on_toggle_list_upper: Callable[[bool], None],
    on_toggle_list_warn: Callable[[bool], None],
) -> None:
    """異常モニタリング左ペイン（要確認の検知一覧）を描画する.

    Args:
        state: 画面状態。
        anomaly: 異常検知結果 DTO。
        on_select_event: イベント選択時のコールバック（引数: `event_id`）。
        on_toggle_list_upper: 上振れ表示トグルのコールバック。
        on_toggle_list_warn: 注意（軽微）表示トグルのコールバック。
    """
    visible = get_filtered_event_list(
        anomaly,
        show_upper=state.list_show_upper,
        show_warn=state.list_show_warn,
    )

    with ui.card().classes(
        "w-full h-[460px] bg-white border border-slate-200 shadow-none rounded-lg p-3 "
        "flex flex-col gap-2"
    ):
        with ui.column().classes("w-full gap-1.5 pb-2 border-b border-slate-100"):
            with ui.row().classes("w-full items-baseline justify-between"):
                ui.label("要確認の検知一覧").classes("text-sm font-bold text-slate-800")
                ui.label(f"{len(visible)} 件（新しい順）").classes("text-[11px] text-slate-500 num")
            with ui.row().classes("w-full items-center justify-between text-[11px] text-slate-600"):
                ui.label("低下(確定) ＋").classes("text-[11px] font-medium text-red-700")
                with ui.row().classes("items-center gap-2"):
                    ui.checkbox(
                        "上振れ",
                        value=state.list_show_upper,
                        on_change=lambda e: on_toggle_list_upper(bool(e.value)),
                    ).props("dense size=xs")
                    ui.checkbox(
                        "軽微(注意)",
                        value=state.list_show_warn,
                        on_change=lambda e: on_toggle_list_warn(bool(e.value)),
                    ).props("dense size=xs")

        if not visible:
            with ui.column().classes(
                "w-full py-10 px-3 items-center text-center bg-slate-50 rounded border "
                "border-dashed border-slate-200 gap-1"
            ):
                ui.label("該当する検知イベントはありません").classes(
                    "text-xs font-semibold text-emerald-700"
                )
                ui.label(
                    "「上振れ」「軽微(注意)」にチェックを入れると参考イベントも表示できます。"
                ).classes("text-[11px] text-slate-500")
            return

        with ui.scroll_area().classes("w-full flex-1 pr-1"):
            with ui.column().classes("w-full gap-1.5"):
                for ev in visible:
                    is_selected = ev.event_id == state.selected_event_id
                    row_cls = "w-full p-2.5 rounded-md border cursor-pointer transition " + (
                        _selected_card_classes(ev)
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
