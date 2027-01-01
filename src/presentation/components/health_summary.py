"""エリア B1（設備健全性サマリー：デザインモック準拠 4 枚独立 KPI カード）コンポーネント."""

from __future__ import annotations

from nicegui import ui

from src.application.dto import AnomalyAnalysisResult
from src.presentation.presenters.anomaly_formatters import (
    format_diff_pt,
    format_efficiency_pct,
)


def render_health_summary(anomaly: AnomalyAnalysisResult) -> None:
    """異常モニタリング上部の 4 枚独立 KPI サマリーカードを描画する.

    Args:
        anomaly: 異常検知パイプラインの解析結果 DTO。
    """
    summary = anomaly.summary

    if summary.health_state == "active_anomaly":
        card_cls = "bg-red-50 border-red-300 text-red-900"
        dot_cls = "bg-red-600"
        status_title = "直近異常中（要確認）"
        status_sub = "直近 4 週以内に効率低下を検知"
    elif summary.health_state == "past_anomaly":
        card_cls = "bg-amber-50 border-amber-300 text-amber-950"
        dot_cls = "bg-amber-500"
        status_title = "現在は正常（過去異常あり）"
        status_sub = "直近 4 週は正常・過去に低下あり"
    else:
        card_cls = "bg-emerald-50 border-emerald-300 text-emerald-950"
        dot_cls = "bg-emerald-600"
        status_title = "正常"
        status_sub = "効率低下の確定検知なし"

    with ui.grid(columns=4).classes("w-full gap-3"):
        # カード 1: 現在の状態（直近 4 週基準）
        with ui.column().classes(f"rounded-lg border p-3 justify-between gap-1 {card_cls}"):
            ui.label("現在の状態（直近 4 週基準）").classes("text-[11px] font-medium opacity-80")
            with ui.column().classes("gap-0.5"):
                with ui.row().classes("items-center gap-2"):
                    ui.element("span").classes(f"w-2.5 h-2.5 rounded-full shrink-0 {dot_cls}")
                    ui.label(status_title).classes("text-sm font-bold leading-snug")
                ui.label(status_sub).classes("text-[10px] opacity-80 pl-4")

        # カード 2: 異常検知件数（低下側）
        with ui.column().classes(
            "bg-white rounded-lg border border-slate-200 p-3 justify-between gap-1"
        ):
            ui.label("異常検知件数（低下側）").classes("text-[11px] font-medium text-slate-500")
            with ui.row().classes("items-baseline gap-2 flex-wrap"):
                cnt_cls = "text-red-600" if summary.lower_alarm_count > 0 else "text-emerald-700"
                ui.label(f"{summary.lower_alarm_count} 件").classes(
                    f"text-xl font-bold num {cnt_cls}"
                )
                ui.label(
                    f"水準 {summary.lower_cpd_count} / "
                    f"傾向 {summary.lower_ewma_count} / "
                    f"突発 {summary.lower_t2_count}"
                ).classes("text-[11px] text-slate-500 num")

        # カード 3: 最新週の発電効率（季節基準比）
        with ui.column().classes(
            "bg-white rounded-lg border border-slate-200 p-3 justify-between gap-1"
        ):
            ui.label("最新週の発電効率（季節基準比）").classes(
                "text-[11px] font-medium text-slate-500"
            )
            with ui.row().classes("items-baseline gap-2 num"):
                ui.label(format_efficiency_pct(summary.latest_efficiency)).classes(
                    "text-xl font-bold text-slate-800"
                )
                diff_cls = (
                    "text-red-600"
                    if (summary.latest_diff_pt is not None and summary.latest_diff_pt < 0)
                    else "text-slate-600"
                )
                ui.label(format_diff_pt(summary.latest_diff_pt)).classes(
                    f"text-xs font-semibold {diff_cls}"
                )

        # カード 4: 監視対象期間（完全週）
        with ui.column().classes(
            "bg-white rounded-lg border border-slate-200 p-3 justify-between gap-1"
        ):
            ui.label("監視対象期間（完全週）").classes("text-[11px] font-medium text-slate-500")
            with ui.column().classes("gap-0.5"):
                ui.label(summary.period_label).classes("text-sm font-bold num text-slate-800")
                ui.label(f"完全 {summary.complete_weeks} 週 / 基準 {summary.phase1_label}").classes(
                    "text-[11px] text-slate-500 num"
                )
