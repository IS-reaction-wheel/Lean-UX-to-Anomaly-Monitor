"""メインダッシュボードページ（@ui.page('/') 登録・2 タブ構成・エリア別部分更新）."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import Client, events, run, ui

from src.application.dto import AnalysisConfig, RawFileInput
from src.application.use_cases.analyze_solar_data import AnalyzeSolarDataUseCase
from src.presentation.components.annual_table import render_annual_table
from src.presentation.components.anomaly_drilldown import render_anomaly_drilldown
from src.presentation.components.anomaly_event_list import (
    get_filtered_event_list,
    render_anomaly_event_list,
)
from src.presentation.components.continuous_chart import render_continuous_chart
from src.presentation.components.daily_drilldown import render_daily_drilldown
from src.presentation.components.efficiency_timeline import render_efficiency_timeline
from src.presentation.components.health_summary import render_health_summary
from src.presentation.components.monthly_comparison import render_monthly_comparison
from src.presentation.components.settings_drawer import render_settings_dialog
from src.presentation.components.styles import (
    MAX_UPLOAD_FILE_SIZE_BYTES,
    inject_custom_styles,
)
from src.presentation.components.upload_area import open_hidden_picker, render_upload_area
from src.presentation.state import (
    DashboardState,
    TabKey,
    ViewKey,
)


def register_dashboard_page(use_case: AnalyzeSolarDataUseCase) -> None:
    """ユースケースを注入して NiceGUI のメインページ（`/`）を登録する.

    Args:
        use_case: 太陽光発電データ解析ユースケース。
    """

    @ui.page("/")
    def dashboard_page(client: Client) -> None:
        """太陽光発電 異常検知モニターのメイン画面（タブ単位のローカル状態で独立動作）.

        Args:
            client: NiceGUI が自動注入するブラウザタブ接続クライアント。
        """
        inject_custom_styles()
        state = DashboardState()

        power_file_input_id = f"power-file-picker-{state.session_id}"
        power_folder_input_id = f"power-folder-picker-{state.session_id}"
        weather_file_input_id = f"weather-file-picker-{state.session_id}"
        weather_folder_input_id = f"weather-folder-picker-{state.session_id}"

        power_upload: ui.upload
        weather_upload: ui.upload
        settings_dialog_holder: list[ui.dialog | None] = [None]
        timeline_updater_holder: list[Callable[[], None] | None] = [None]

        # 使い方ヘルプダイアログ（モック準拠）
        help_dialog = ui.dialog()
        with help_dialog, ui.card().classes("w-[480px] p-5 gap-3"):
            with ui.row().classes("w-full items-center justify-between border-b pb-2"):
                ui.label("使い方（CSV の入手と読み込み）").classes(
                    "text-sm font-bold text-slate-900"
                )
                ui.button(icon="close", on_click=help_dialog.close).props(
                    "flat round dense size=xs"
                )
            with ui.column().classes("gap-1.5 text-xs text-slate-600 leading-relaxed"):
                ui.label(
                    "1. スマホアプリから年ごとの発電量 CSV（dataOutput_YYYY.csv・UTF-8）を"
                    "出力します。"
                )
                ui.label(
                    "2. 気象庁サイトから横浜地方気象台の日別気象 CSV（data_YYYY.csv・CP932）を"
                    "取得します。"
                )
                ui.label(
                    "3. 読み込みバーの ①発電量・②気象データ それぞれへ D&D または"
                    "フォルダ選択で読み込みます。"
                )
                ui.label(
                    "4. データは PC 内のメモリ上でのみ処理され外部送信・永続保存されません。"
                    "発電量 CSV のみでも「月次経年比較」タブは利用できます。"
                )

        async def _execute_analysis(
            power_files: list[RawFileInput],
            weather_files: list[RawFileInput],
            config: AnalysisConfig,
            *,
            switch_to_anomaly_if_ready: bool = False,
        ) -> None:
            """発電量＋気象ファイル群に対してバックエンド解析を非同期実行する."""
            if not power_files:
                # FIX-1: 気象データ先行アップロード時は確実に is_loading を解除して操作可能に戻す
                state.weather_files = weather_files
                state.is_loading = False
                if not client.is_deleted:
                    with client:
                        weather_upload.reset()
                        ui.notify(
                            f"気象データ {len(weather_files)} 件を受け付けました。"
                            "続けて左の ① 発電量 CSV を読み込んでください。",
                            type="info",
                        )
                        upload_section.refresh()
                return

            state.is_loading = True
            if not client.is_deleted:
                with client:
                    upload_section.refresh()
            try:
                outcome = await run.io_bound(
                    use_case.execute,
                    power_files,
                    weather_files=weather_files,
                    config=config,
                )
                if outcome.status == "error":
                    state.last_error = outcome.error_summary or "CSV の読み込みに失敗しました。"
                    if not client.is_deleted:
                        with client:
                            ui.notify(state.last_error, type="negative")
                else:
                    state.power_files = power_files
                    state.weather_files = weather_files
                    state.config = config
                    state.result = outcome
                    state.last_error = None
                    state.selected_ym = None
                    state.selected_event_id = None
                    state.active_tab = "c"
                    state.focus_year = outcome.years[-1] if outcome.years else None

                    if outcome.anomaly is None:
                        state.active_view = "monthly"
                    elif switch_to_anomaly_if_ready or state.active_view == "anomaly":
                        state.active_view = "anomaly"

                    if not client.is_deleted:
                        with client:
                            if outcome.status == "partial":
                                ui.notify(
                                    "一部ファイルを除外して解析しました（警告を確認してください）",
                                    type="warning",
                                )
                            elif outcome.anomaly is None:
                                ui.notify(
                                    "発電量 CSV を読み込みました（月次経年比較を表示中）",
                                    type="positive",
                                )
                            else:
                                ui.notify(
                                    "発電量・気象データの解析と異常検知が完了しました",
                                    type="positive",
                                )
            finally:
                state.is_loading = False
                if not client.is_deleted:
                    with client:
                        power_upload.reset()
                        weather_upload.reset()
                        upload_section.refresh()
                        body_section.refresh()

        async def handle_power_upload(e: events.MultiUploadEventArguments) -> None:
            raw_files: list[RawFileInput] = []
            for uploaded in e.files:
                content = await uploaded.read()
                raw_files.append(RawFileInput(name=uploaded.name, content=content))
            await _execute_analysis(
                raw_files,
                list(state.weather_files),
                state.config,
                switch_to_anomaly_if_ready=bool(state.weather_files),
            )

        async def handle_weather_upload(e: events.MultiUploadEventArguments) -> None:
            raw_files: list[RawFileInput] = []
            for uploaded in e.files:
                content = await uploaded.read()
                raw_files.append(RawFileInput(name=uploaded.name, content=content))
            await _execute_analysis(
                list(state.power_files),
                raw_files,
                state.config,
                switch_to_anomaly_if_ready=True,
            )

        def handle_begin_upload(_: events.UiEventArguments) -> None:
            state.is_loading = True
            upload_section.refresh()

        def handle_rejected(_: events.UiEventArguments) -> None:
            state.is_loading = False
            state.last_error = (
                "ファイルサイズ上限（10 MB）を超過したファイルが含まれていたため"
                "拒否されました。1 年単位で出力された CSV を指定してください。"
            )
            if not client.is_deleted:
                with client:
                    power_upload.reset()
                    weather_upload.reset()
                    upload_section.refresh()
                    ui.notify(
                        "ファイルサイズ上限（10 MB）超過のため拒否されました",
                        type="warning",
                    )

        def open_settings() -> None:
            old = settings_dialog_holder[0]
            if old is not None:
                old.close()

            def _apply(new_cfg: AnalysisConfig) -> None:
                dlg.close()
                state.settings_open = False
                ui.timer(
                    0.01,
                    lambda: _execute_analysis(
                        list(state.power_files),
                        list(state.weather_files),
                        new_cfg,
                    ),
                    once=True,
                )

            def _reset() -> None:
                dlg.close()
                state.settings_open = False
                default_cfg = AnalysisConfig()
                if state.power_files:
                    ui.timer(
                        0.01,
                        lambda: _execute_analysis(
                            list(state.power_files),
                            list(state.weather_files),
                            default_cfg,
                        ),
                        once=True,
                    )
                else:
                    state.config = default_cfg
                    upload_section.refresh()

            def _close() -> None:
                dlg.close()
                state.settings_open = False

            dlg = render_settings_dialog(
                state,
                on_apply=_apply,
                on_reset=_reset,
                on_close=_close,
            )
            settings_dialog_holder[0] = dlg
            state.settings_open = True
            dlg.open()

        # ヘッダー（モック準拠：「? 使い方」「⚙ 詳細設定」）
        with ui.header().classes(
            "bg-white text-slate-800 border-b border-slate-200 shadow-none px-5 py-2.5"
        ):
            with ui.row().classes("w-full max-w-[1280px] mx-auto items-center justify-between"):
                with ui.row().classes("items-baseline gap-3"):
                    ui.label("太陽光発電 異常検知モニター").classes(
                        "text-[17px] font-bold tracking-tight text-slate-900"
                    )
                    ui.label(
                        "天候を加味した発電効率から、確認すべき異常期間を自動で特定する"
                    ).classes("text-xs text-slate-500")
                with ui.row().classes("items-center gap-2"):
                    ui.button(
                        "使い方",
                        icon="help_outline",
                        on_click=help_dialog.open,
                    ).props("outline dense size=xs color=grey-8 no-caps")
                    ui.button(
                        "詳細設定",
                        icon="settings",
                        on_click=open_settings,
                    ).props("outline dense size=xs color=grey-8 no-caps")

        # メインコンテナ（モック準拠：標準幅 1280px / 最小幅 1024px）
        with ui.column().classes(
            "w-full min-w-[1024px] max-w-[1280px] mx-auto px-5 py-3.5 gap-3.5"
        ):
            power_upload = ui.upload(
                multiple=True,
                auto_upload=True,
                max_file_size=MAX_UPLOAD_FILE_SIZE_BYTES,
                on_begin_upload=handle_begin_upload,
                on_multi_upload=handle_power_upload,
                on_rejected=handle_rejected,
            ).classes("hidden")

            weather_upload = ui.upload(
                multiple=True,
                auto_upload=True,
                max_file_size=MAX_UPLOAD_FILE_SIZE_BYTES,
                on_begin_upload=handle_begin_upload,
                on_multi_upload=handle_weather_upload,
                on_rejected=handle_rejected,
            ).classes("hidden")

            ui.html(
                f'<input id="{power_file_input_id}" type="file" multiple accept=".csv"'
                ' style="display:none" />'
                f'<input id="{power_folder_input_id}" type="file" webkitdirectory directory'
                ' multiple style="display:none" />'
                f'<input id="{weather_file_input_id}" type="file" multiple accept=".csv"'
                ' style="display:none" />'
                f'<input id="{weather_folder_input_id}" type="file" webkitdirectory directory'
                ' multiple style="display:none" />',
                sanitize=False,
            )

            # --- 共通・異常モニタリング側ハンドラ（最小範囲だけ部分更新） ---
            def dismiss_error() -> None:
                state.last_error = None
                upload_section.refresh()

            def switch_view(view_key: ViewKey) -> None:
                if state.active_view == view_key:
                    return
                state.active_view = view_key
                body_section.refresh()

            def select_event(event_id: str) -> None:
                if state.selected_event_id == event_id:
                    state.selected_event_id = None
                else:
                    state.selected_event_id = event_id
                    if state.result and state.result.anomaly:
                        ev = next(
                            (e for e in state.result.anomaly.events if e.event_id == event_id),
                            None,
                        )
                        if ev is not None:
                            state.enabled_methods.add(ev.method)
                            if ev.direction == "upper":
                                state.show_upper_events = True
                            if ev.level == "warn":
                                state.show_warn_level = True
                # FIX-2: B1/C を壊さず B2 と D だけ更新し、C はチャート本体のみインプレース更新
                event_list_section.refresh()
                if timeline_updater_holder[0] is not None:
                    timeline_updater_holder[0]()
                drilldown_section.refresh()

            def close_drilldown() -> None:
                state.selected_event_id = None
                event_list_section.refresh()
                if timeline_updater_holder[0] is not None:
                    timeline_updater_holder[0]()
                drilldown_section.refresh()

            def toggle_list_upper(val: bool) -> None:
                state.list_show_upper = val
                event_list_section.refresh()

            def toggle_list_warn(val: bool) -> None:
                state.list_show_warn = val
                event_list_section.refresh()

            # --- 既存月次比較（E）側ハンドラ ---
            def select_ym(year: int, month: int) -> None:
                if state.selected_ym == (year, month):
                    clear_ym_selection()
                    return
                state.selected_ym = (year, month)
                state.focus_year = year
                state.active_tab = "d"
                monthly_section.refresh()
                detail_section.refresh()

            def select_focus_year(year: int) -> None:
                state.focus_year = year
                monthly_section.refresh()

            def clear_ym_selection() -> None:
                state.selected_ym = None
                state.active_tab = "c"
                monthly_section.refresh()
                detail_section.refresh()

            def switch_monthly_tab(tab_key: TabKey) -> None:
                state.active_tab = tab_key
                detail_section.refresh()

            def toggle_monthly_series(value: bool) -> None:
                state.show_monthly_series = value
                detail_section.refresh()

            def toggle_rolling_12m(value: bool) -> None:
                state.show_rolling_12m = value
                detail_section.refresh()

            # --- エリア別 @ui.refreshable セクション ---
            @ui.refreshable
            def upload_section() -> None:
                render_upload_area(
                    state,
                    power_upload_id=power_upload.id,
                    power_file_input_id=power_file_input_id,
                    power_folder_input_id=power_folder_input_id,
                    weather_upload_id=weather_upload.id,
                    weather_file_input_id=weather_file_input_id,
                    weather_folder_input_id=weather_folder_input_id,
                    on_dismiss_error=dismiss_error,
                    on_open_settings=open_settings,
                )

            @ui.refreshable
            def summary_section() -> None:
                if state.result is None or state.result.anomaly is None:
                    return
                render_health_summary(state.result.anomaly)

            @ui.refreshable
            def event_list_section() -> None:
                if state.result is None or state.result.anomaly is None:
                    return
                render_anomaly_event_list(
                    state,
                    state.result.anomaly,
                    on_select_event=select_event,
                    on_toggle_list_upper=toggle_list_upper,
                    on_toggle_list_warn=toggle_list_warn,
                )

            @ui.refreshable
            def timeline_section() -> None:
                if state.result is None or state.result.anomaly is None:
                    timeline_updater_holder[0] = None
                    return
                timeline_updater_holder[0] = render_efficiency_timeline(
                    state,
                    state.result.anomaly,
                    on_select_event=select_event,
                )

            @ui.refreshable
            def drilldown_section() -> None:
                if state.result is None or state.result.anomaly is None:
                    return
                if state.selected_event_id is None:
                    return
                anomaly = state.result.anomaly
                selected_ev = next(
                    (e for e in anomaly.events if e.event_id == state.selected_event_id),
                    None,
                )
                if selected_ev is None:
                    return
                ordered = get_filtered_event_list(
                    anomaly,
                    show_upper=state.list_show_upper,
                    show_warn=state.list_show_warn,
                )
                if all(e.event_id != selected_ev.event_id for e in ordered):
                    ordered = list(anomaly.events)
                render_anomaly_drilldown(
                    state,
                    anomaly,
                    selected_ev,
                    ordered,
                    on_select_event=select_event,
                    on_close=close_drilldown,
                )

            def render_anomaly_view() -> None:
                if state.result is None:
                    return
                anomaly = state.result.anomaly
                if anomaly is None:
                    with ui.card().classes(
                        "w-full bg-white border border-amber-200 shadow-none rounded-lg py-10 px-6 "
                        "items-center text-center gap-3"
                    ):
                        ui.label("異常モニタリングには気象データ CSV が必要です").classes(
                            "text-base font-semibold text-slate-800"
                        )
                        ui.label(
                            "現在「月次経年比較」タブは利用可能です。天候・季節の影響を取り除いた"
                            "発電効率の異常検知を行うには、横浜地方気象台の日別 CSV を"
                            "追加してください。"
                        ).classes("text-xs text-slate-600")
                        with ui.row().classes("gap-2 mt-1"):
                            ui.button(
                                "気象 CSV を選択",
                                icon="upload_file",
                                on_click=lambda: open_hidden_picker(
                                    weather_file_input_id, weather_upload.id, state.is_loading
                                ),
                            ).props("outline dense size=sm color=blue-8 no-caps")
                            ui.button(
                                "気象フォルダを選択",
                                icon="folder_open",
                                on_click=lambda: open_hidden_picker(
                                    weather_folder_input_id, weather_upload.id, state.is_loading
                                ),
                            ).props("unelevated dense size=sm color=blue-8 no-caps")
                    return

                if anomaly.status != "ok" and anomaly.status_message:
                    with ui.row().classes(
                        "w-full bg-amber-50 border border-amber-300 rounded-lg px-4 py-3 "
                        "text-xs text-amber-950"
                    ):
                        ui.label(anomaly.status_message)
                    if not anomaly.weekly:
                        return

                # [B1] 独立 refreshable
                summary_section()

                # [B2] 左 350px ＋ [C] 右 1fr（それぞれ独立 refreshable）
                with ui.row().classes("w-full items-stretch gap-3.5 flex-nowrap"):
                    with ui.column().classes("w-[350px] shrink-0"):
                        event_list_section()
                    with ui.column().classes("flex-1 min-w-0"):
                        timeline_section()

                # 判断上の注意書き（CR-10：モック準拠で B2/C と D の間に配置）
                ui.label(
                    "判断上の注意：異常検知は「確認すべき期間の自動提案」です。"
                    "積雪・パネル汚れ・近隣の影・横浜地方気象台との局所的な天候差も含み得るため、"
                    "修理要否は詳細診断と現地状況を踏まえて判断してください。"
                ).classes(
                    "w-full text-xs text-slate-600 bg-slate-100/80 border border-slate-200 "
                    "rounded-md px-3.5 py-2"
                )

                # [D] 独立 refreshable（選択時のみ展開）
                drilldown_section()

            @ui.refreshable
            def monthly_section() -> None:
                if state.result is None:
                    return
                render_monthly_comparison(
                    state,
                    state.result,
                    on_select_ym=select_ym,
                    on_select_focus_year=select_focus_year,
                    on_clear_selection=clear_ym_selection,
                )

            @ui.refreshable
            def detail_section() -> None:
                if state.result is None:
                    return
                with ui.card().classes(
                    "w-full bg-white border border-slate-200 shadow-none rounded-lg p-4"
                ):
                    with ui.row().classes(
                        "w-full items-center gap-2 pb-3 mb-3 border-b border-slate-200"
                    ):
                        tab_defs: list[tuple[TabKey, str]] = [
                            ("c", "全期間の連続時系列"),
                            ("d", "日次詳細・補助指標"),
                            ("e", "年別数値・前年比"),
                        ]
                        for key, label in tab_defs:
                            is_active = state.active_tab == key
                            btn_props = (
                                "unelevated dense size=sm color=blue-8 no-caps"
                                if is_active
                                else "outline dense size=sm color=grey-7 no-caps"
                            )
                            ui.button(
                                label,
                                on_click=lambda _, k=key: switch_monthly_tab(k),
                            ).props(btn_props)

                    if state.active_tab == "c":
                        render_continuous_chart(
                            state,
                            state.result,
                            on_toggle_monthly=toggle_monthly_series,
                            on_toggle_rolling=toggle_rolling_12m,
                        )
                    elif state.active_tab == "d":
                        render_daily_drilldown(
                            state,
                            state.result,
                            on_clear_selection=clear_ym_selection,
                        )
                    else:
                        render_annual_table(state.result)

            @ui.refreshable
            def body_section() -> None:
                if state.result is None:
                    return

                # モック準拠の下線タブ＋赤件数バッジ＋カスタム設定ピル
                lower_cnt = (
                    state.result.anomaly.summary.lower_alarm_count
                    if state.result.anomaly is not None
                    else 0
                )
                with ui.row().classes(
                    "w-full items-center justify-between border-b border-slate-200"
                ):
                    with ui.row().classes("items-center gap-1"):
                        is_anom = state.active_view == "anomaly"
                        tab_anom_cls = (
                            "px-4 py-2 text-sm font-semibold border-b-2 cursor-pointer "
                            "flex items-center gap-1.5 transition "
                            + (
                                "text-blue-700 border-blue-700"
                                if is_anom
                                else "text-slate-500 border-transparent hover:text-slate-900"
                            )
                        )
                        tab_anom = ui.row().classes(tab_anom_cls)
                        tab_anom.on("click", lambda _: switch_view("anomaly"))
                        with tab_anom:
                            ui.label("異常モニタリング")
                            if lower_cnt > 0:
                                ui.label(str(lower_cnt)).classes(
                                    "text-[11px] px-1.5 py-0.5 rounded-full "
                                    "bg-red-100 text-red-700 font-bold num leading-none"
                                )

                        tab_mon_cls = (
                            "px-4 py-2 text-sm font-semibold border-b-2 cursor-pointer "
                            "flex items-center gap-1.5 transition "
                            + (
                                "text-blue-700 border-blue-700"
                                if not is_anom
                                else "text-slate-500 border-transparent hover:text-slate-900"
                            )
                        )
                        tab_mon = ui.row().classes(tab_mon_cls)
                        tab_mon.on("click", lambda _: switch_view("monthly"))
                        with tab_mon:
                            ui.label("月次経年比較")
                            ui.label("（既存ベース機能）").classes(
                                "text-[11px] font-normal text-slate-400"
                            )

                    if state.is_custom_config():
                        ui.label("カスタム設定で再計算済み（⚙詳細設定でリセット可）").classes(
                            "text-[11px] px-2.5 py-0.5 rounded-full bg-indigo-50 "
                            "text-indigo-700 border border-indigo-200 font-medium"
                        )

                if state.active_view == "anomaly":
                    render_anomaly_view()
                else:
                    monthly_section()
                    detail_section()

            upload_section()
            body_section()
