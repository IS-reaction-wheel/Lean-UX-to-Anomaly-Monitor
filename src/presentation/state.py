"""画面スコープの状態クラス（@ui.page('/') 単位で独立生成）."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Literal

from src.application.dto import AnalysisConfig, AnalysisResult, RawFileInput

TabKey = Literal["c", "d", "e"]
ViewKey = Literal["anomaly", "monthly"]
EfficiencyMode = Literal["raw", "sa"]
MethodKey = Literal["t2", "ewma", "cpd"]


@dataclass
class DashboardState:
    """1 ブラウザタブ（1 クライアント接続）単位の画面状態.

    グローバル変数には置かず、`@ui.page('/')` の関数内で生成することで、
    リロード時の初期化と複数タブ間の独立性を保証する。

    Attributes:
        session_id: タブ識別用の短縮 UUID（DOM ID 衝突回避用）。
        power_files: セッション内で投入済みの発電量 CSV 群（再計算・片側追加用）。
        weather_files: セッション内で投入済みの気象 CSV 群（再計算・片側追加用）。
        config: 現在の解析設定プロファイル。
        result: バックエンドから返却された最新の正常／一部除外解析結果。
        is_loading: 非同期処理実行中フラグ（Loading 表示・二重投入防止）。
        last_error: 全件失敗時またはサイズ上限超過時のエラー通知メッセージ。
        active_view: トップレベルの 2 ビュー切替タブ（`"anomaly"` / `"monthly"`）。
        selected_event_id: 異常モニタリング側で選択中のイベント ID。
        efficiency_mode: C 全体俯瞰タイムラインの指標切替（既定 `"raw"`）。
        drilldown_efficiency_mode: D 52 週詳細診断の指標切替（既定 `"sa"`）。
        drilldown_show_kwh: D 52 週詳細診断の週次実発電量重ね表示 ON/OFF（既定 `False`）。
        show_upper_events: C 上振れ（上側イベント）の表示 ON/OFF（既定 `False`）。
        show_warn_level: C 注意レベル（α = 0.05）の表示 ON/OFF（既定 `False`）。
        list_show_upper: B2 検知一覧に上振れ（確定）を含めるか（既定 `False`）。
        list_show_warn: B2 検知一覧に軽微（注意レベル）を含めるか（既定 `False`）。
        enabled_methods: C の 3 種別イベント帯フィルタ。
        settings_open: F 詳細設定ドロワーの開閉状態。
        focus_year: 月次比較（E）B(a) 基準レンジ図で折れ線強調する年。
        selected_ym: 月次比較（E）で単一に共有する選択年月 `(year, month)`。
        active_tab: 月次比較（E）の詳細パネルアクティブタブ（`"c"` / `"d"` / `"e"`）。
        show_monthly_series: 月次比較（E）C チャートの月次系列表示フラグ。
        show_rolling_12m: 月次比較（E）C チャートの直近 12 か月合計系列表示フラグ。
    """

    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    power_files: list[RawFileInput] = field(default_factory=list)
    weather_files: list[RawFileInput] = field(default_factory=list)
    config: AnalysisConfig = field(default_factory=AnalysisConfig)
    result: AnalysisResult | None = None
    is_loading: bool = False
    last_error: str | None = None
    active_view: ViewKey = "anomaly"
    selected_event_id: str | None = None
    efficiency_mode: EfficiencyMode = "raw"
    drilldown_efficiency_mode: EfficiencyMode = "sa"
    drilldown_show_kwh: bool = False
    show_upper_events: bool = False
    show_warn_level: bool = False
    list_show_upper: bool = False
    list_show_warn: bool = False
    enabled_methods: set[MethodKey] = field(default_factory=lambda: {"t2", "ewma", "cpd"})
    settings_open: bool = False
    focus_year: int | None = None
    selected_ym: tuple[int, int] | None = None
    active_tab: TabKey = "c"
    show_monthly_series: bool = True
    show_rolling_12m: bool = True

    def is_custom_config(self) -> bool:
        """現在の設定が既定の `AnalysisConfig()` から変更されているかを返す."""
        return self.config != AnalysisConfig()
