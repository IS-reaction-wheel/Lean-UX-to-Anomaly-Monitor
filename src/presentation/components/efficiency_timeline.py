"""エリア C（週次発電効率 全体俯瞰タイムライン：インプレース更新でスクロール維持）."""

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
    on_clear_selection: Callable[[], None],
) -> Callable[[], None]:
    """異常モニタリング右ペイン（全体俯瞰タイムライン）を描画し、チャート更新関数を返す.

    指標・フィルタ切替時は DOM を再構築せず `chart.update()` のみ実行することで、
    画面のちらつきとスクロール位置の飛びを完全に防止する。

    Args:
        state: 画面状態。
        anomaly: 異常検知結果 DTO。
        on_select_event: イベント帯クリック時のコールバック。

    Returns:
        外部（B2 選択連動など）からチャートのみをインプレース更新するためのコールバック。
    """
    chart_holder: list[ui.echart] = []
    btn_raw_holder: list[ui.button] = []
    btn_sa_holder: list[ui.button] = []
    chk_upper_holder: list[ui.checkbox] = []
    chk_warn_holder: list[ui.checkbox] = []
    chk_method_holders: dict[MethodKey, ui.checkbox] = {}
    btn_clear_holder: list[ui.button] = []
    eff_legend_holder: list[ui.label] = []
    base_legend_holder: list[ui.label] = []

    def _refresh_chart_in_place() -> None:
        if not chart_holder:
            return
        new_opts = build_timeline_options(
            anomaly.weekly,
            anomaly.events,
            efficiency_mode=state.efficiency_mode,
            show_upper=state.show_upper_events,
            show_warn=state.show_warn_level,
            enabled_methods=state.enabled_methods,
            selected_event_id=state.selected_event_id,
        )
        chart = chart_holder[0]
        chart.options.clear()
        chart.options.update(new_opts)
        chart.update()

        # ボタン・チェックボックスの表示状態も DOM 再構築なしで同期
        if btn_raw_holder and btn_sa_holder:
            is_raw = state.efficiency_mode == "raw"
            btn_raw_holder[0].props(
                "unelevated dense size=xs color=grey-10 no-caps"
                if is_raw
                else "outline dense size=xs color=grey-7 no-caps"
            )
            btn_sa_holder[0].props(
                "unelevated dense size=xs color=grey-10 no-caps"
                if not is_raw
                else "outline dense size=xs color=grey-7 no-caps"
            )
        if chk_upper_holder and chk_upper_holder[0].value != state.show_upper_events:
            chk_upper_holder[0].value = state.show_upper_events
        if chk_warn_holder and chk_warn_holder[0].value != state.show_warn_level:
            chk_warn_holder[0].value = state.show_warn_level
        for mk, chk in chk_method_holders.items():
            wanted = mk in state.enabled_methods
            if chk.value != wanted:
                chk.value = wanted
        if btn_clear_holder:
            btn_clear_holder[0].set_visibility(state.selected_event_id is not None)
        if eff_legend_holder:
            eff_legend_holder[0].set_text(
                "季節調整後効率" if state.efficiency_mode == "sa" else "未調整効率"
            )
        if base_legend_holder:
            base_legend_holder[0].set_text(
                "逐次基準線" if state.efficiency_mode == "sa" else "季節基準線"
            )

    def _set_mode(mode: EfficiencyMode) -> None:
        if state.efficiency_mode == mode:
            return
        state.efficiency_mode = mode
        _refresh_chart_in_place()

    def _set_upper(val: bool) -> None:
        state.show_upper_events = val
        _refresh_chart_in_place()

    def _set_warn(val: bool) -> None:
        state.show_warn_level = val
        _refresh_chart_in_place()

    def _set_method(mk: MethodKey, enabled: bool) -> None:
        if enabled:
            state.enabled_methods.add(mk)
        else:
            state.enabled_methods.discard(mk)
        _refresh_chart_in_place()

    with ui.card().classes(
        "w-full h-[460px] bg-white border border-slate-200 shadow-none rounded-lg p-3 "
        "flex flex-col gap-1.5"
    ):
        # ヘッダー＋表示切替コントロール（モック準拠）
        with ui.row().classes(
            "w-full items-center justify-between flex-wrap gap-2 pb-1.5 border-b border-slate-100"
        ):
            ui.label("週次発電効率 全体推移").classes("text-sm font-bold text-slate-800")

            with ui.row().classes("items-center gap-2 flex-wrap text-[11px] text-slate-600"):
                with ui.row().classes("items-center gap-0.5"):
                    b_raw = ui.button(
                        "未調整効率",
                        on_click=lambda: _set_mode("raw"),
                    ).props(
                        "unelevated dense size=xs color=grey-10 no-caps"
                        if state.efficiency_mode == "raw"
                        else "outline dense size=xs color=grey-7 no-caps"
                    )
                    b_sa = ui.button(
                        "季節調整後",
                        on_click=lambda: _set_mode("sa"),
                    ).props(
                        "unelevated dense size=xs color=grey-10 no-caps"
                        if state.efficiency_mode == "sa"
                        else "outline dense size=xs color=grey-7 no-caps"
                    )
                    btn_raw_holder.append(b_raw)
                    btn_sa_holder.append(b_sa)

                chk_u = ui.checkbox(
                    "上振れ",
                    value=state.show_upper_events,
                    on_change=lambda e: _set_upper(bool(e.value)),
                ).props("dense size=xs")
                chk_w = ui.checkbox(
                    "注意(軽微)",
                    value=state.show_warn_level,
                    on_change=lambda e: _set_warn(bool(e.value)),
                ).props("dense size=xs")
                chk_upper_holder.append(chk_u)
                chk_warn_holder.append(chk_w)

                ui.label("|").classes("text-slate-300")
                method_items: tuple[tuple[MethodKey, str], ...] = (
                    ("cpd", "水準変化"),
                    ("ewma", "傾向ずれ"),
                    ("t2", "突発値"),
                )
                for mk, short_lbl in method_items:
                    chk_m = ui.checkbox(
                        short_lbl,
                        value=mk in state.enabled_methods,
                        on_change=lambda e, k=mk: _set_method(k, bool(e.value)),
                    ).props("dense size=xs")
                    chk_method_holders[mk] = chk_m

        # 色凡例＋選択解除ボタン
        with ui.row().classes(
            "w-full items-center justify-between gap-2 text-[10px] text-slate-500 flex-wrap"
        ):
            with ui.row().classes("items-center gap-4 flex-wrap"):
                with ui.row().classes("items-center gap-1"):
                    ui.element("span").classes("inline-block w-2.5 h-2.5 rounded-sm bg-red-600")
                    ui.label("異常（低下・優先確認）")
                with ui.row().classes("items-center gap-1"):
                    ui.element("span").classes("inline-block w-2.5 h-2.5 rounded-sm bg-amber-500")
                    ui.label("注意レベル（軽微）")
                with ui.row().classes("items-center gap-1"):
                    ui.element("span").classes("inline-block w-2.5 h-2.5 rounded-sm bg-blue-600")
                    ui.label("上振れ（参考）")
                with ui.row().classes("items-center gap-1"):
                    ui.label("◇").classes("text-xs font-bold text-red-600 leading-none")
                    ui.label("推定変化点")
                with ui.row().classes("items-center gap-1"):
                    ui.element("span").classes("inline-block w-3.5 border-t-2 border-slate-800")
                    eff_lbl = ui.label(
                        "季節調整後効率" if state.efficiency_mode == "sa" else "未調整効率"
                    )
                    eff_legend_holder.append(eff_lbl)
                with ui.row().classes("items-center gap-1"):
                    ui.element("span").classes(
                        "inline-block w-3.5 border-t border-dashed border-slate-400"
                    )
                    base_lbl = ui.label(
                        "逐次基準線" if state.efficiency_mode == "sa" else "季節基準線"
                    )
                    base_legend_holder.append(base_lbl)

            btn_clear = ui.button(
                "× 選択解除",
                on_click=on_clear_selection,
            ).props("outline dense size=xs color=grey-8 no-caps")
            btn_clear.set_visibility(state.selected_event_id is not None)
            btn_clear_holder.append(btn_clear)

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

        chart = ui.echart(options, on_point_click=_handle_chart_click).classes(
            "w-full flex-1 min-h-0"
        )
        chart_holder.append(chart)

        # 下部：読み方ガイド & 除外データ注記（コンパクト折りたたみ）
        with ui.row().classes("w-full gap-2 pt-1 border-t border-slate-100"):
            with ui.expansion(
                "読み方ガイド（3種別・色の意味）",
                icon="help_outline",
            ).classes(
                "flex-1 text-[11px] text-slate-600 bg-slate-50 rounded border border-slate-200"
            ):
                with ui.column().classes("p-2 gap-1 text-[11px] text-slate-600"):
                    cpd_tech = method_tech_name("cpd", anomaly.config)
                    ewma_tech = method_tech_name("ewma", anomaly.config)
                    t2_tech = method_tech_name("t2", anomaly.config)
                    ui.label(
                        f"・{method_display_label('cpd')}（{cpd_tech}）："
                        "直近 1 年内で少し前と今の水準が一段変わったかを検知し変化点を示します。"
                    )
                    ui.label(
                        f"・{method_display_label('ewma')}（{ewma_tech}）："
                        "全期間の基準に対して直近の傾向が持続的にずれていないかを検知します。"
                    )
                    ui.label(
                        f"・{method_display_label('t2')}（{t2_tech}）："
                        "1 週だけ極端に外れた突発値を検知し、他手法の基準計算から自動除外します。"
                    )

            excl_days = (
                anomaly.excluded_power_incomplete_days + anomaly.excluded_weather_missing_days
            )
            with ui.expansion(
                f"除外データ注記（不完全週 {anomaly.excluded_incomplete_weeks} 週 / "
                f"欠損・不完全日 {excl_days} 日）",
                icon="info",
            ).classes(
                "flex-1 text-[11px] text-slate-600 bg-slate-50 rounded border border-slate-200"
            ):
                ui.label(
                    f"発電量不完全日 {anomaly.excluded_power_incomplete_days} 日・"
                    f"気象欠損日 {anomaly.excluded_weather_missing_days} 日・"
                    f"完全 7 日未満の不完全週 {anomaly.excluded_incomplete_weeks} 週を"
                    "除外しています。"
                ).classes("p-2 text-[11px] text-slate-600")

    return _refresh_chart_in_place
