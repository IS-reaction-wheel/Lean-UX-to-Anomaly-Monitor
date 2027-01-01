"""エリア B1（設備健全性サマリー）コンポーネント."""

from __future__ import annotations

from nicegui import ui

from src.application.dto import AnomalyAnalysisResult
from src.presentation.presenters.anomaly_formatters import (
    format_diff_pt,
    format_efficiency_pct,
    health_state_badge,
)


def render_health_summary(anomaly: AnomalyAnalysisResult) -> None:
    """異常モニタリング上部の設備健全性サマリーを描画する.

    Args:
        anomaly: 異常検知パイプラインの解析結果 DTO。
    """
    summary = anomaly.summary
    badge_label, badge_desc, badge_cls = health_state_badge(summary.health_state)

    with ui.card().classes(
        "w-full bg-white border border-slate-200 shadow-none rounded-lg p-4 gap-3"
    ):
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
            with ui.row().classes("items-center gap-3"):
                ui.label(badge_label).classes(
                    f"text-xs font-bold px-2.5 py-1 rounded-full border {badge_cls}"
                )
                ui.label(badge_desc).classes("text-xs text-slate-600")
            ui.label(
                f"監視対象: {summary.period_label}（完全 {summary.complete_weeks} 週 / "
                f"基準 {summary.phase1_label}）"
            ).classes("text-xs text-slate-500 num")

        with ui.grid(columns=4).classes("w-full gap-3"):
            # KPI 1: 最新週の発電効率
            with ui.column().classes(
                "bg-slate-50 border border-slate-200 rounded-md px-3 py-2 gap-0.5"
            ):
                ui.label("最新週の発電効率").classes("text-[11px] text-slate-500")
                with ui.row().classes("items-baseline gap-2 num"):
                    ui.label(format_efficiency_pct(summary.latest_efficiency)).classes(
                        "text-lg font-bold text-slate-900"
                    )
                    diff_cls = (
                        "text-red-700 font-semibold"
                        if (summary.latest_diff_pt is not None and summary.latest_diff_pt < 0)
                        else "text-slate-600"
                    )
                    ui.label(f"基準比 {format_diff_pt(summary.latest_diff_pt)}").classes(
                        f"text-xs {diff_cls}"
                    )

            # KPI 2: 効率低下 確定アラート総数
            with ui.column().classes(
                "bg-slate-50 border border-slate-200 rounded-md px-3 py-2 gap-0.5"
            ):
                ui.label("効率低下の確定検知（全期間）").classes("text-[11px] text-slate-500")
                count_cls = "text-red-700" if summary.lower_alarm_count > 0 else "text-emerald-700"
                ui.label(f"{summary.lower_alarm_count} 件").classes(
                    f"text-lg font-bold num {count_cls}"
                )

            # KPI 3: 3 種別内訳
            with ui.column().classes(
                "bg-slate-50 border border-slate-200 rounded-md px-3 py-2 gap-0.5"
            ):
                ui.label("効率低下の内訳（3種別）").classes("text-[11px] text-slate-500")
                ui.label(
                    f"水準変化 {summary.lower_cpd_count} / "
                    f"傾向ずれ {summary.lower_ewma_count} / "
                    f"突発値 {summary.lower_t2_count}"
                ).classes("text-xs font-semibold text-slate-800 num mt-1")

            # KPI 4: 突合データ規模
            with ui.column().classes(
                "bg-slate-50 border border-slate-200 rounded-md px-3 py-2 gap-0.5"
            ):
                ui.label("突合済み有効データ").classes("text-[11px] text-slate-500")
                ui.label(f"完全 {summary.complete_weeks} 週（{anomaly.joined_days:,} 日）").classes(
                    "text-xs font-semibold text-slate-800 num mt-1"
                )
