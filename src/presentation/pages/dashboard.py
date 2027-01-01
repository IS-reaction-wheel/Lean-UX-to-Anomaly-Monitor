"""メインダッシュボードページ（@ui.page('/') 登録・2 タブ構成・非同期制御）."""

from __future__ import annotations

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
    EfficiencyMode,
    EventListFilter,
    MethodKey,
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
        """太陽光発電 異常モニターのメイン画面（タブ単位のローカル状態で独立動作）.

        Args:
            client: NiceGUI が自動注入するブラウザタブ接続クライアント。
        """
        inject_custom_styles()
        state = DashboardState()

        # 非表示入力要素の DOM ID
        power_file_input_id = f"power-file-picker-{state.session_id}"
        power_folder_input_id = f"power-folder-picker-{state.session_id}"
        weather_file_input_id = f"weather-file-picker-{state.session_id}"
        weather_folder_input_id = f"weather-folder-picker-{state.session_id}"

        power_upload: ui.upload
        weather_upload: ui.upload
        settings_dialog_holder: list[ui.dialog | None] = [None]

        async def _execute_analysis(
            power_files: list[RawFileInput],
            weather_files: list[RawFileInput],
            config: AnalysisConfig,
            *,
            switch_to_anomaly_if_ready: bool = False,
        ) -> None:
            """発電量＋気象ファイル群に対してバックエンド解析を非同期実行する."""
            if not power_files:
                # 気象データだけ先に投入された場合は保持して発電量投入を待つ
                state.weather_files = weather_files
                if not client.is_deleted:
                    with client:
                        ui.notify(
                            f"気象データ {len(weather_files)} 件を受け付けました。"
                            "続けて発電量 CSV を読み込んでください。",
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
                        # DP-1: 発電量 CSV のみ投入時は月次経年比較タブを自動表示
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
            """発電量スロットのアップロードを受信して解析を実行する."""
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
            """気象スロットのアップロードを受信して解析を実行する."""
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
            """詳細設定パネル（F）を最新状態で生成して開く."""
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

        # ヘッダー（タイトル＋詳細設定ボタン）
        with ui.header().classes(
            "bg-white text-slate-800 border-b border-slate-200 shadow-none px-6 py-2.5"
        ):
            with ui.row().classes("w-full max-w-[1360px] mx-auto items-center justify-between"):
                with ui.row().classes("items-baseline gap-3"):
                    ui.label("太陽光発電 異常モニター").classes(
                        "text-base font-bold text-slate-900"
                    )
                    ui.label("発電効率の異常検知 ＆ 月次経年比較").classes("text-xs text-slate-500")
                with ui.row().classes("items-center gap-3"):
                    ui.label("ローカル処理完結・データ外部送信なし").classes(
                        "text-[11px] text-slate-400"
                    )
                    ui.button(
                        "詳細設定",
                        icon="settings",
                        on_click=open_settings,
                    ).props("outline dense size=xs color=grey-8 no-caps")

        # メインコンテナ（標準幅 1280〜1360px / 最小幅 1024px）
        with ui.column().classes("w-full min-w-[1024px] max-w-[1360px] mx-auto px-6 py-4 gap-4"):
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

            # --- 共通・異常モニタリング側ハンドラ ---
            def dismiss_error() -> None:
                state.last_error = None
                upload_section.refresh()

            def switch_view(view_key: ViewKey) -> None:
                state.active_view = view_key
                body_section.refresh()

            def select_event(event_id: str) -> None:
                if state.selected_event_id == event_id:
                    state.selected_event_id = None
                else:
                    state.selected_event_id = event_id
                    # 一覧で選択したイベントがタイムラインで非表示設定なら自動でフィルタを ON に同期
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
                anomaly_section.refresh()

            def close_drilldown() -> None:
                state.selected_event_id = None
                anomaly_section.refresh()

            def change_event_list_filter(flt: EventListFilter) -> None:
                state.event_list_filter = flt
                anomaly_section.refresh()

            def change_efficiency_mode(mode: EfficiencyMode) -> None:
                state.efficiency_mode = mode
                anomaly_section.refresh()

            def change_drilldown_mode(mode: EfficiencyMode) -> None:
                state.drilldown_efficiency_mode = mode
                anomaly_section.refresh()

            def toggle_upper(value: bool) -> None:
                state.show_upper_events = value
                anomaly_section.refresh()

            def toggle_warn(value: bool) -> None:
                state.show_warn_level = value
                anomaly_section.refresh()

            def toggle_method(method: MethodKey, enabled: bool) -> None:
                if enabled:
                    state.enabled_methods.add(method)
                else:
                    state.enabled_methods.discard(method)
                anomaly_section.refresh()

            # --- 既存月次比較（E）側ハンドラ（異常モニタリング側とは独立） ---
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

            # --- @ui.refreshable セクション定義 ---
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
            def anomaly_section() -> None:
                if state.result is None:
                    return
                anomaly = state.result.anomaly
                if anomaly is None:
                    # 発電量 CSV のみ投入時の気象データ案内カード（FR-4 / DP-1）
                    with ui.card().classes(
                        "w-full bg-white border border-amber-200 shadow-none rounded-lg p-6 "
                        "items-center text-center gap-3"
                    ):
                        ui.label(
                            "気象データ CSV を読み込むと異常モニタリングが有効になります"
                        ).classes("text-sm font-bold text-slate-800")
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

                # [B1] 設備健全性サマリー
                render_health_summary(anomaly)

                # [B2] 左 30%（要確認の検知一覧）＋ [C] 右 70%（全体俯瞰タイムライン）
                with ui.row().classes("w-full items-stretch gap-4 flex-nowrap"):
                    with ui.column().classes("w-[30%] min-w-[300px]"):
                        render_anomaly_event_list(
                            state,
                            anomaly,
                            on_select_event=select_event,
                            on_change_filter=change_event_list_filter,
                        )
                    with ui.column().classes("w-[70%] flex-1"):
                        render_efficiency_timeline(
                            state,
                            anomaly,
                            on_select_event=select_event,
                            on_change_efficiency_mode=change_efficiency_mode,
                            on_toggle_upper=toggle_upper,
                            on_toggle_warn=toggle_warn,
                            on_toggle_method=toggle_method,
                        )

                # [D] 選択イベントの詳細診断（52 週ズーム：C 直下へ展開）
                if state.selected_event_id is not None:
                    selected_ev = next(
                        (e for e in anomaly.events if e.event_id == state.selected_event_id),
                        None,
                    )
                    if selected_ev is not None:
                        ordered = get_filtered_event_list(anomaly, state.event_list_filter)
                        if all(e.event_id != selected_ev.event_id for e in ordered):
                            ordered = list(anomaly.events)
                        render_anomaly_drilldown(
                            state,
                            anomaly,
                            selected_ev,
                            ordered,
                            on_select_event=select_event,
                            on_close=close_drilldown,
                            on_change_mode=change_drilldown_mode,
                        )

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
                # トップレベル 2 ビュー切替タブ
                with ui.row().classes(
                    "w-full items-center justify-between border-b border-slate-200 pb-2"
                ):
                    with ui.row().classes("items-center gap-2"):
                        view_defs: list[tuple[ViewKey, str]] = [
                            ("anomaly", "異常モニタリング（発電効率）"),
                            ("monthly", "月次経年比較（実発電量）"),
                        ]
                        for v_key, v_label in view_defs:
                            is_active = state.active_view == v_key
                            props = (
                                "unelevated dense size=sm color=blue-9 no-caps"
                                if is_active
                                else "outline dense size=sm color=grey-7 no-caps"
                            )
                            ui.button(
                                v_label,
                                on_click=lambda _, vk=v_key: switch_view(vk),
                            ).props(props)

                if state.active_view == "anomaly":
                    anomaly_section()
                else:
                    monthly_section()
                    detail_section()

            upload_section()
            body_section()
