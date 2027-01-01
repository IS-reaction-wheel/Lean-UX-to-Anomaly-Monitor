"""エリア C（週次発電効率 全体俯瞰タイムライン・表示切替・注意書き・ガイド）コンポーネント."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import events, ui

from src.application.dto import AnomalyAnalysisResult
from src.presentation.presenters.anomaly_chart_options import build_timeline_options
from src.presentation.presenters.anomaly_formatters import method_display_label, method_tech_name
from src.presentation.state import DashboardState, EfficiencyMode, MethodKey


def render_efficiency_timeline(
    state: DashboardState,
    anomaly: AnomalyAnalysisResult,
    *,
    on_select_event: Callable[[str], None],
    on_change_efficiency_mode: Callable[[EfficiencyMode], None],
    on_toggle_upper: Callable[[bool], None],
    on_toggle_warn: Callable[[bool], None],
    on_toggle_method: Callable[[MethodKey, bool], None],
) -> None:
    """異常モニタリング右ペイン（全体俯瞰タイムライン＋3 種別イベント帯）を描画する.

    Args:
        state: 画面状態。
        anomaly: 異常検知結果 DTO。
        on_select_event: イベント帯クリック時のコールバック。
        on_change_efficiency_mode: 未調整／季節調整後の切替コールバック。
        on_toggle_upper: 上振れ表示 ON/OFF コールバック。
        on_toggle_warn: 注意レベル表示 ON/OFF コールバック。
        on_toggle_method: 3 種別レイヤー ON/OFF コールバック。
    """
    with ui.card().classes(
        "w-full bg-white border border-slate-200 shadow-none rounded-lg p-4 gap-2.5"
    ):
        # ヘッダー＋表示切替バー
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
            with ui.row().classes("items-center gap-2"):
                ui.label("週次発電効率 全体俯瞰タイムライン").classes(
                    "text-sm font-semibold text-slate-800"
                )
                with ui.row().classes("items-center gap-1"):
                    for mode_key, label in (("raw", "未調整"), ("sa", "季節調整後")):
                        is_active = state.efficiency_mode == mode_key
                        props = (
                            "unelevated dense size=xs color=blue-8 no-caps"
                            if is_active
                            else "outline dense size=xs color=grey-7 no-caps"
                        )
                        ui.button(
                            label,
                            on_click=lambda _, m=mode_key: on_change_efficiency_mode(m),
                        ).props(props)

            with ui.row().classes("items-center gap-3 text-xs text-slate-600"):
                ui.checkbox(
                    "上振れ（参考）",
                    value=state.show_upper_events,
                    on_change=lambda e: on_toggle_upper(bool(e.value)),
                ).props("dense")
                ui.checkbox(
                    "注意レベル",
                    value=state.show_warn_level,
                    on_change=lambda e: on_toggle_warn(bool(e.value)),
                ).props("dense")

        # 3 種別フィルタ＋色凡例
        with ui.row().classes(
            "w-full items-center justify-between flex-wrap gap-2 pb-1 border-b border-slate-100"
        ):
            with ui.row().classes("items-center gap-3 text-xs text-slate-700"):
                for m_key in ("cpd", "ewma", "t2"):
                    mk: MethodKey = m_key
                    ui.checkbox(
                        method_display_label(mk),
                        value=mk in state.enabled_methods,
                        on_change=lambda e, k=mk: on_toggle_method(k, bool(e.value)),
                    ).props("dense")

            with ui.row().classes("items-center gap-3 text-[11px] text-slate-500"):
                with ui.row().classes("items-center gap-1"):
                    ui.element("span").classes("inline-block w-2.5 h-2.5 rounded-sm bg-red-600")
                    ui.label("効率低下（優先確認）")
                with ui.row().classes("items-center gap-1"):
                    ui.element("span").classes("inline-block w-2.5 h-2.5 rounded-sm bg-amber-500")
                    ui.label("注意レベル")
                with ui.row().classes("items-center gap-1"):
                    ui.element("span").classes("inline-block w-2.5 h-2.5 rounded-sm bg-blue-600")
                    ui.label("上振れ（参考）")

        # ECharts 全体俯瞰タイムライン
        options = build_timeline_options(
            anomaly.weekly,
            anomaly.events,
            efficiency_mode=state.efficiency_mode,
            show_upper=state.show_upper_events,
            show_warn=state.show_warn_level,
            enabled_methods=state.enabled_methods,
            selected_event_id=state.selected_event_id,
        )

        def _handle_chart_click(e: events.EChartPointClickEventArguments) -> None:
            data = e.data
            if isinstance(data, dict):
                eid = data.get("eventId")
                if isinstance(eid, str) and eid:
                    on_select_event(eid)

        ui.echart(options, on_point_click=_handle_chart_click).classes("w-full h-[320px]")

        # 判断上の注意書き（CR-10：常時表示）
        with ui.row().classes(
            "w-full bg-slate-50 border border-slate-200 rounded px-3 py-2 text-[11px] "
            "text-slate-600 items-start gap-2"
        ):
            ui.label(
                "判断上の注意：異常検知は「確認すべき期間の自動提案」です。"
                "積雪・パネル汚れ・近隣の影・横浜地方気象台との局所的な天候差も含み得るため、"
                "修理要否などの最終判断は詳細診断と現地状況を踏まえて行ってください。"
            )

        # 除外データ注記（CR-8）＆ 読み方ガイド（CR-12：専門用語の段階開示）
        with ui.row().classes("w-full gap-2"):
            with ui.expansion(
                f"除外データの内訳（不完全週 {anomaly.excluded_incomplete_weeks} 週 / "
                f"発電量不完全日 {anomaly.excluded_power_incomplete_days} 日 / "
                f"気象欠損日 {anomaly.excluded_weather_missing_days} 日）",
                icon="info",
            ).classes("flex-1 text-xs text-slate-600 bg-slate-50 rounded border border-slate-200"):
                with ui.column().classes("p-2 gap-1 text-[11px] text-slate-600"):
                    ui.label(
                        "・発電量は 24 時間すべて揃う完全日のみ、気象データは平均気温・日照時間の"
                        "双方が有効な日のみを日付で内部結合しています。"
                    )
                    ui.label(
                        "・内部結合後、月曜起算で 7 日間すべて揃う完全週のみを週次発電効率の"
                        "算出対象としています（不完全週の統計的補完は行いません）。"
                    )

            with ui.expansion(
                "異常検知の読み方ガイド（3 種類の違いと統計手法の補足）",
                icon="help_outline",
            ).classes("flex-1 text-xs text-slate-600 bg-slate-50 rounded border border-slate-200"):
                with ui.column().classes("p-2 gap-1.5 text-[11px] text-slate-600"):
                    cpd_tech = method_tech_name("cpd", anomaly.config)
                    ewma_tech = method_tech_name("ewma", anomaly.config)
                    t2_tech = method_tech_name("t2", anomaly.config)
                    ui.label(
                        f"・{method_display_label('cpd')}（専門名：{cpd_tech}）："
                        "直近 1 年の中で少し前と今の平均水準が一段変わったかを検知し、"
                        "境目（変化点）を示します。"
                    )
                    ui.label(
                        f"・{method_display_label('ewma')}（専門名：{ewma_tech}）："
                        "全期間の基準に対して、直近の傾向が持続的にずれていないかを検知します"
                        "（経年劣化に強い）。"
                    )
                    ui.label(
                        f"・{method_display_label('t2')}（専門名：{t2_tech}）："
                        "今この 1 週だけ極端に外れた突発値を検知し、"
                        "他の手法の基準計算から自動除外します。"
                    )
                    ui.label(
                        "※ まず赤色（効率低下の確定検知）を優先して確認してください。"
                    ).classes("font-semibold text-red-700")
