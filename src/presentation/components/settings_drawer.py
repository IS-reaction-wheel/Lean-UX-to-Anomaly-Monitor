"""エリア F（裏の詳細設定ドロワー：設備定数・Phase I・SPC パラメータ）コンポーネント."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable

from nicegui import ui

from src.application.dto import AnalysisConfig
from src.presentation.state import DashboardState


def render_settings_dialog(
    state: DashboardState,
    *,
    on_apply: Callable[[AnalysisConfig], Awaitable[None] | None],
    on_reset: Callable[[], Awaitable[None] | None],
    on_close: Callable[[], None],
) -> ui.dialog:
    """詳細設定パネル（裏画面モーダル／ドロワー）を生成して返す.

    Args:
        state: 画面状態。
        on_apply: ［適用して再計算］押下時のコールバック。
        on_reset: ［既定値に戻す］押下時のコールバック。
        on_close: 閉じるボタン押下時のコールバック。

    Returns:
        生成された `ui.dialog`。
    """
    cfg = state.config
    dialog = ui.dialog().props("position=right full-height")

    with (
        dialog,
        ui.card().classes(
            "w-[420px] max-w-[95vw] h-full bg-white p-5 flex flex-col flex-nowrap "
            "justify-between overflow-hidden"
        ),
    ):
        with ui.column().classes(
            "w-full flex-1 min-h-0 gap-3 overflow-y-auto overflow-x-hidden pr-1"
        ):
            with ui.row().classes("w-full items-start justify-between border-b pb-3"):
                with ui.column().classes("gap-0.5"):
                    ui.label("詳細設定（計算前提・パラメータ）").classes(
                        "text-sm font-bold text-slate-900"
                    )
                    ui.label("通常は既定値（自宅設備・検証済み設定）のまま利用できます").classes(
                        "text-[11px] text-slate-500"
                    )
                ui.button(icon="close", on_click=on_close).props("flat round dense size=xs")

            # 1. 設備・地理定数
            with ui.column().classes("w-full gap-2"):
                ui.label("1. 設備・地理定数").classes("text-xs font-semibold text-slate-700")
                cap_in = ui.number(
                    label="アレイ定格容量 [kW]",
                    value=cfg.rated_capacity_kw,
                    min=0.5,
                    max=50.0,
                    step=0.01,
                    format="%.2f",
                ).classes("w-full num")
                slope_in = ui.number(
                    label="屋根勾配（寸 / 10、例: 1.5寸 = 0.15）",
                    value=cfg.roof_slope,
                    min=0.0,
                    max=1.5,
                    step=0.01,
                    format="%.2f",
                ).classes("w-full num")
                lat_in = ui.number(
                    label="観測地点緯度 [度]（横浜: 35.4383）",
                    value=round(cfg.latitude_deg, 5),
                    min=20.0,
                    max=46.0,
                    step=0.001,
                    format="%.4f",
                ).classes("w-full num")

            # 2. 季節調整の基準期間（Phase I）
            with ui.column().classes("w-full gap-2 pt-2 border-t border-slate-100"):
                ui.label("2. 季節調整の基準期間（Phase I）").classes(
                    "text-xs font-semibold text-slate-700"
                )
                with ui.row().classes("w-full gap-2"):
                    p1_start_in = ui.number(
                        label="開始年",
                        value=cfg.phase1_start_year,
                        min=2010,
                        max=2040,
                        step=1,
                        format="%d",
                    ).classes("flex-1 num")
                    p1_end_in = ui.number(
                        label="終了年",
                        value=cfg.phase1_end_year,
                        min=2010,
                        max=2040,
                        step=1,
                        format="%d",
                    ).classes("flex-1 num")

            # 3. SPC 異常検知パラメータ
            with ui.column().classes("w-full gap-2 pt-2 border-t border-slate-100"):
                ui.label("3. 異常検知パラメータ（SPC）").classes(
                    "text-xs font-semibold text-slate-700"
                )
                alpha_alarm_in = ui.select(
                    options={
                        0.005: "0.005（既定：ARL0=200週）",
                        0.002: "0.002（厳格：ARL0=500週）",
                        0.01: "0.010（やや敏感：ARL0=100週）",
                    },
                    value=cfg.alpha_alarm,
                    label="確定アラート有意水準 α",
                ).classes("w-full")
                alpha_warn_in = ui.select(
                    options={
                        0.01: "0.01（既定：ARL0=100週）",
                        0.03: "0.03（やや敏感：ARL0=33週）",
                        0.05: "0.05（敏感：ARL0=20週）",
                    },
                    value=cfg.alpha_warn,
                    label="注意レベル有意水準 α",
                ).classes("w-full")
                lambda_in = ui.number(
                    label="SS-EWMA 平滑化係数 λ（0.05〜0.50）",
                    value=cfg.ewma_lambda,
                    min=0.05,
                    max=0.50,
                    step=0.05,
                    format="%.2f",
                ).classes("w-full num")
                cpd_win_in = ui.select(
                    options={
                        52: "52 週（既定：1年間・SMC事前較正済み）",
                        104: "104 週（2年間・SMC事前較正済み）",
                        26: "26 週（半年・SMC事前較正済み）",
                    },
                    value=cfg.cpd_window_weeks,
                    label="水準変化（CPD）監視窓幅",
                ).classes("w-full")
                ui.label(
                    "※ 26 / 52 / 104 週プリセット（α=0.005/0.01/0.03/0.05）では"
                    " SMC 事前較正済みテーブルを使用して高速・決定的に計算します。"
                ).classes("w-full text-[11px] text-slate-500 break-words")
                if (
                    state.result is not None
                    and state.result.anomaly is not None
                    and state.result.anomaly.thresholds is not None
                ):
                    th = state.result.anomaly.thresholds
                    with ui.column().classes(
                        "w-full bg-slate-50 border border-slate-200 rounded p-2 gap-0.5 "
                        "text-[11px] text-slate-600 num"
                    ):
                        ui.label("現在の適用しきい値（参考）").classes(
                            "font-semibold text-slate-700"
                        )
                        ui.label(
                            f"・SS-EWMA: 確定 ±{th.ewma_alarm_limit:.4f} / "
                            f"注意 ±{th.ewma_warn_limit:.4f}"
                        )
                        ui.label(
                            f"・CPD (h_{cfg.cpd_window_weeks}): "
                            f"確定 {th.cpd_alarm_limit_at_window:.3f} / "
                            f"注意 {th.cpd_warn_limit_at_window:.3f}"
                        )

        # フッターボタン（常に下端固定・横スクロールなし）
        with ui.row().classes(
            "w-full shrink-0 items-center justify-between pt-3 border-t border-slate-200"
        ):

            async def _handle_reset() -> None:
                res = on_reset()
                if inspect.isawaitable(res):
                    await res

            ui.button("既定値に戻す", on_click=_handle_reset).props(
                "flat dense size=sm color=grey-7 no-caps"
            )

            async def _submit() -> None:
                start_yr = int(p1_start_in.value or 2019)
                end_yr = int(p1_end_in.value or 2021)
                if start_yr > end_yr:
                    start_yr, end_yr = end_yr, start_yr
                new_cfg = AnalysisConfig(
                    latitude_deg=float(lat_in.value or 35.43833),
                    roof_slope=float(slope_in.value if slope_in.value is not None else 0.15),
                    rated_capacity_kw=float(cap_in.value or 4.41),
                    phase1_start_year=start_yr,
                    phase1_end_year=end_yr,
                    alpha_alarm=float(alpha_alarm_in.value or 0.005),
                    alpha_warn=float(alpha_warn_in.value or 0.01),
                    ewma_lambda=float(lambda_in.value or 0.10),
                    cpd_window_weeks=int(cpd_win_in.value or 52),
                    top_n_days=cfg.top_n_days,
                )
                res = on_apply(new_cfg)
                if inspect.isawaitable(res):
                    await res

            ui.button("適用して再計算", on_click=_submit).props(
                "unelevated dense size=sm color=blue-8 no-caps"
            )

    return dialog
