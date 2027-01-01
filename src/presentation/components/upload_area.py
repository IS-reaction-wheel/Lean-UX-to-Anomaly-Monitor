"""エリア A（2 スロットデータ読み込み・使い方案内・常時警告・エラー表示）コンポーネント."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from src.presentation.state import DashboardState


def bind_drop_zone_js(drop_zone_id: str, upload_element_id: int) -> None:
    """Tailwind 製 D&D 枠へネイティブ drag/drop ハンドラを紐付け `ui.upload` へ合流させる.

    Args:
        drop_zone_id: D&D 枠の DOM ID。
        upload_element_id: 非表示 `ui.upload` の NiceGUI 要素 ID。
    """
    ui.run_javascript(
        f"""
        const dz = document.getElementById('{drop_zone_id}');
        if (!dz || dz.dataset.bound === '1') return;
        dz.dataset.bound = '1';
        dz.addEventListener('dragover', (ev) => {{
            ev.preventDefault();
            dz.classList.add('bg-blue-50', 'border-blue-400');
        }});
        dz.addEventListener('dragleave', () => {{
            dz.classList.remove('bg-blue-50', 'border-blue-400');
        }});
        dz.addEventListener('drop', (ev) => {{
            ev.preventDefault();
            dz.classList.remove('bg-blue-50', 'border-blue-400');
            const files = Array.from((ev.dataTransfer && ev.dataTransfer.files) || []);
            if (!files.length) return;
            const uploader = getElement({upload_element_id});
            if (uploader && uploader.$refs && uploader.$refs.qRef) {{
                uploader.$refs.qRef.addFiles(files);
            }}
        }});
        """
    )


def open_hidden_picker(input_id: str, upload_element_id: int, is_loading: bool) -> None:
    """非表示の `<input type="file">` を起動し、選択結果を `ui.upload` へ合流させる.

    Args:
        input_id: 対象 `<input>` の DOM ID。
        upload_element_id: 非表示 `ui.upload` の NiceGUI 要素 ID。
        is_loading: 処理中フラグ（True の場合は無視）。
    """
    if is_loading:
        return
    ui.run_javascript(
        f"""
        const input = document.getElementById('{input_id}');
        if (!input) return;
        input.value = '';
        input.onchange = (ev) => {{
            const files = Array.from(ev.target.files || []);
            if (!files.length) return;
            const uploader = getElement({upload_element_id});
            if (uploader && uploader.$refs && uploader.$refs.qRef) {{
                uploader.$refs.qRef.addFiles(files);
            }}
        }};
        input.click();
        """
    )


def render_upload_area(
    state: DashboardState,
    *,
    power_upload_id: int,
    power_file_input_id: str,
    power_folder_input_id: str,
    weather_upload_id: int,
    weather_file_input_id: str,
    weather_folder_input_id: str,
    on_dismiss_error: Callable[[], None],
    on_open_settings: Callable[[], None],
) -> None:
    """エリア A（2 スロット Empty 大型枠／Ready コンパクトバー・警告・エラー）を描画する.

    Args:
        state: タブ単位の画面状態。
        power_upload_id: 発電量用非表示 `ui.upload` の要素 ID。
        power_file_input_id: 発電量ファイル選択 `<input>` の DOM ID。
        power_folder_input_id: 発電量フォルダ選択 `<input>` の DOM ID。
        weather_upload_id: 気象用非表示 `ui.upload` の要素 ID。
        weather_file_input_id: 気象ファイル選択 `<input>` の DOM ID。
        weather_folder_input_id: 気象フォルダ選択 `<input>` の DOM ID。
        on_dismiss_error: エラー通知を閉じるコールバック。
        on_open_settings: 詳細設定パネルを開くコールバック。
    """
    is_ready = state.result is not None and state.result.meta is not None
    mode_suffix = "compact" if is_ready else "full"
    dz_power_id = f"dz-power-{state.session_id}-{mode_suffix}"
    dz_weather_id = f"dz-weather-{state.session_id}-{mode_suffix}"
    disabled_cls = " opacity-50 pointer-events-none" if state.is_loading else ""

    if is_ready and state.result is not None and state.result.meta is not None:
        meta = state.result.meta
        w_meta = state.result.weather_meta
        with ui.row().classes(
            "w-full items-center gap-3 py-2 px-4 bg-white border border-slate-200 rounded-lg"
            + disabled_cls
        ):
            # スロット 1: 発電量 CSV（コンパクト）
            dz_p = (
                ui.element("div")
                .props(f'id="{dz_power_id}"')
                .classes(
                    "flex-1 border border-dashed border-slate-300 rounded bg-slate-50 "
                    "hover:bg-blue-50 hover:border-blue-400 transition px-3 py-1.5 "
                    "flex items-center justify-between gap-2 text-xs"
                )
            )
            with dz_p:
                with ui.column().classes("gap-0 num"):
                    ui.label(f"① 発電量 CSV: {meta.valid_file_count}/{meta.file_count} 件").classes(
                        "font-semibold text-slate-800"
                    )
                    ui.label(meta.period_label).classes("text-[10px] text-slate-500")
                with ui.row().classes("gap-1"):
                    ui.button(
                        "ファイル",
                        on_click=lambda: open_hidden_picker(
                            power_file_input_id, power_upload_id, state.is_loading
                        ),
                    ).props("flat dense size=xs color=blue-8 no-caps")
                    ui.button(
                        "フォルダ",
                        on_click=lambda: open_hidden_picker(
                            power_folder_input_id, power_upload_id, state.is_loading
                        ),
                    ).props("flat dense size=xs color=blue-8 no-caps")

            # スロット 2: 気象データ CSV（コンパクト）
            dz_w = (
                ui.element("div")
                .props(f'id="{dz_weather_id}"')
                .classes(
                    "flex-1 border border-dashed rounded px-3 py-1.5 transition "
                    "flex items-center justify-between gap-2 text-xs "
                    + (
                        "border-slate-300 bg-slate-50 hover:bg-blue-50 hover:border-blue-400"
                        if w_meta is not None
                        else "border-amber-300 bg-amber-50 hover:bg-amber-100"
                    )
                )
            )
            with dz_w:
                with ui.column().classes("gap-0 num"):
                    if w_meta is not None:
                        ui.label(
                            f"② 気象データ CSV: {w_meta.valid_file_count}/{w_meta.file_count} 件"
                        ).classes("font-semibold text-slate-800")
                        ui.label(w_meta.period_label).classes("text-[10px] text-slate-500")
                    else:
                        ui.label("② 気象データ CSV: 未投入").classes("font-semibold text-amber-900")
                        ui.label("投入すると異常検知が有効になります").classes(
                            "text-[10px] text-amber-700"
                        )
                with ui.row().classes("gap-1"):
                    ui.button(
                        "ファイル",
                        on_click=lambda: open_hidden_picker(
                            weather_file_input_id, weather_upload_id, state.is_loading
                        ),
                    ).props("flat dense size=xs color=blue-8 no-caps")
                    ui.button(
                        "フォルダ",
                        on_click=lambda: open_hidden_picker(
                            weather_folder_input_id, weather_upload_id, state.is_loading
                        ),
                    ).props("flat dense size=xs color=blue-8 no-caps")

            if state.is_loading:
                with ui.row().classes("items-center gap-1.5 text-xs text-blue-800"):
                    ui.spinner(size="xs", color="blue-8")
                    ui.label("解析中...")

        if state.is_custom_config():
            with ui.row().classes(
                "w-full items-center justify-between bg-indigo-50 border border-indigo-200 "
                "rounded px-3 py-1.5 text-xs text-indigo-900"
            ):
                ui.label("カスタム設定で再計算済み（ヘッダーの「詳細設定」から既定値へ戻せます）")
                ui.button("詳細設定を開く", on_click=on_open_settings).props(
                    "flat dense size=xs color=indigo-9 no-caps"
                )
    else:
        with ui.card().classes(
            "w-full bg-white border border-slate-200 shadow-none rounded-lg p-6 gap-4"
        ):
            ui.label("発電量 CSV と気象データ CSV を読み込んで健全性・異常検知を開始する").classes(
                "text-base font-semibold text-slate-800"
            )

            with ui.grid(columns=2).classes("w-full gap-4" + disabled_cls):
                # スロット 1: 発電量 CSV（大型）
                dz_p = (
                    ui.element("div")
                    .props(f'id="{dz_power_id}"')
                    .classes(
                        "w-full border-2 border-dashed border-slate-300 rounded-lg bg-slate-50 "
                        "hover:bg-blue-50 hover:border-blue-400 transition py-8 px-5 text-center"
                    )
                )
                with dz_p:
                    ui.label("① 太陽光発電量 CSV（必須）").classes(
                        "text-sm font-bold text-slate-800"
                    )
                    ui.label("dataOutput_YYYY.csv（1時間値・UTF-8）を D&D または選択").classes(
                        "text-xs text-slate-500 mt-1"
                    )
                    if state.power_files:
                        ui.label(f"選択済み: {len(state.power_files)} ファイル").classes(
                            "text-xs font-semibold text-blue-700 mt-1 num"
                        )
                    with ui.row().classes("justify-center items-center gap-2 mt-4"):
                        ui.button(
                            "ファイル選択",
                            icon="upload_file",
                            on_click=lambda: open_hidden_picker(
                                power_file_input_id, power_upload_id, state.is_loading
                            ),
                        ).props("outline dense size=sm color=blue-8 no-caps")
                        ui.button(
                            "フォルダ選択",
                            icon="folder_open",
                            on_click=lambda: open_hidden_picker(
                                power_folder_input_id, power_upload_id, state.is_loading
                            ),
                        ).props("unelevated dense size=sm color=blue-8 no-caps")

                # スロット 2: 気象データ CSV（大型）
                dz_w = (
                    ui.element("div")
                    .props(f'id="{dz_weather_id}"')
                    .classes(
                        "w-full border-2 border-dashed border-slate-300 rounded-lg bg-slate-50 "
                        "hover:bg-blue-50 hover:border-blue-400 transition py-8 px-5 text-center"
                    )
                )
                with dz_w:
                    ui.label("② 気象データ CSV（異常検知に必要）").classes(
                        "text-sm font-bold text-slate-800"
                    )
                    ui.label(
                        "横浜地方気象台 日別データ data_YYYY.csv（Shift_JIS）を D&D または選択"
                    ).classes("text-xs text-slate-500 mt-1")
                    if state.weather_files:
                        ui.label(f"選択済み: {len(state.weather_files)} ファイル").classes(
                            "text-xs font-semibold text-emerald-700 mt-1 num"
                        )
                    with ui.row().classes("justify-center items-center gap-2 mt-4"):
                        ui.button(
                            "ファイル選択",
                            icon="upload_file",
                            on_click=lambda: open_hidden_picker(
                                weather_file_input_id, weather_upload_id, state.is_loading
                            ),
                        ).props("outline dense size=sm color=blue-8 no-caps")
                        ui.button(
                            "フォルダ選択",
                            icon="folder_open",
                            on_click=lambda: open_hidden_picker(
                                weather_folder_input_id, weather_upload_id, state.is_loading
                            ),
                        ).props("unelevated dense size=sm color=blue-8 no-caps")

            if state.is_loading:
                with ui.row().classes(
                    "w-full justify-center items-center gap-2 py-2 text-sm text-blue-800"
                ):
                    ui.spinner(size="sm", color="blue-8")
                    ui.label("CSV の結合・物理モデル・異常検知を実行しています...")

            # 使い方案内（CR-11）
            with ui.column().classes(
                "w-full pt-3 border-t border-slate-100 gap-1 text-xs text-slate-600"
            ):
                ui.label("使い方の案内").classes("font-semibold text-slate-700")
                ui.label(
                    "1. 左スロットへスマホアプリ出力の発電量 CSV（dataOutput_YYYY.csv）を、"
                    "右スロットへ気象庁ダウンロードの横浜日別 CSV（data_YYYY.csv）を投入します。"
                )
                ui.label(
                    "2. 発電量 CSV のみでも「月次経年比較」タブが即座に利用できます。"
                    "後から気象データ CSV を追加すると「異常モニタリング」タブが有効化されます。"
                )
                ui.label(
                    "※ フォルダ選択時にブラウザの確認ダイアログ（「アップロードしますか？」）が"
                    "表示されますが、データは PC 内で処理され外部送信されません。"
                ).classes("text-slate-500 mt-1")

    def _bind_both_drop_zones() -> None:
        bind_drop_zone_js(dz_power_id, power_upload_id)
        bind_drop_zone_js(dz_weather_id, weather_upload_id)

    ui.timer(0.1, _bind_both_drop_zones, once=True)

    # 全件失敗・サイズ超過時のエラー通知（閉じられる）
    if state.last_error:
        with ui.row().classes(
            "w-full items-start justify-between bg-red-50 border border-red-200 "
            "rounded-lg px-4 py-3 text-xs text-red-900"
        ):
            with ui.column().classes("gap-1"):
                ui.label("読み込みエラー（既存の表示は維持しています）").classes("font-semibold")
                ui.label(state.last_error)
            ui.button("閉じる", on_click=on_dismiss_error).props(
                "flat dense size=xs color=red-9 no-caps"
            )

    # 一部ファイル除外時の常時警告（閉じられない：CR-13）
    if state.result is not None and state.result.status == "partial":
        excluded_power = [f for f in state.result.files if f.status == "excluded"]
        excluded_weather = [f for f in state.result.weather_files if f.status == "excluded"]
        total_excluded = len(excluded_power) + len(excluded_weather)
        with ui.column().classes(
            "w-full bg-amber-50 border border-amber-300 rounded-lg "
            "px-4 py-3 text-xs text-amber-950 gap-1.5"
        ):
            ui.label(
                f"警告：{total_excluded} 件の異常ファイルを除外して表示しています"
                "（結果に欠けがあります）"
            ).classes("font-semibold")
            for item in excluded_power:
                ui.label(
                    f"・[発電量] {item.name}：{item.cause or '形式不正'}"
                    f"（対処：{item.fix or 'CSV を確認してください'}）"
                )
            for item in excluded_weather:
                ui.label(
                    f"・[気象] {item.name}：{item.cause or '形式不正'}"
                    f"（対処：{item.fix or 'CSV を確認してください'}）"
                )
