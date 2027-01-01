"""異常モニタリング画面向けの純粋フォーマット・日常語ラベル変換関数（NiceGUI 非依存）."""

from __future__ import annotations

from typing import Literal

from src.application.dto import AnalysisConfig, AnomalyEvent, AppliedThresholds

MethodKey = Literal["t2", "ewma", "cpd"]
HealthState = Literal["active_anomaly", "past_anomaly", "normal"]


def method_display_label(method: MethodKey) -> str:
    """SPC 手法識別子をメイン画面用の日常語ラベルへ変換する.

    Args:
        method: 手法識別子（`"t2"` / `"ewma"` / `"cpd"`）。

    Returns:
        日常語の役割ベースラベル。
    """
    labels: dict[MethodKey, str] = {
        "t2": "単発の突発値",
        "ewma": "長期傾向のずれ",
        "cpd": "直近1年の水準変化",
    }
    return labels[method]


def method_tech_name(method: MethodKey, config: AnalysisConfig | None = None) -> str:
    """SPC 手法識別子を段階開示用の専門手法名へ変換する.

    Args:
        method: 手法識別子。
        config: パラメータ表記用の設定（省略時は既定値）。

    Returns:
        専門手法名（読み方ガイド・詳細診断補足向け）。
    """
    cfg = config or AnalysisConfig()
    if method == "t2":
        return "逐次 T²（母数保護モード）"
    if method == "ewma":
        return f"SS-EWMA 平均（λ = {cfg.ewma_lambda:.2f}）"
    return f"CPD 平均（{cfg.cpd_window_weeks}週スライディング窓）"


def event_status_label(event: AnomalyEvent) -> str:
    """イベントの方向・判定レベルから状態ラベルを返す.

    Args:
        event: 異常イベント DTO。

    Returns:
        状態ラベル文字列。
    """
    if event.level == "warn":
        return "注意（軽微な低下）" if event.direction == "lower" else "注意（軽微な上振れ）"
    return "効率低下" if event.direction == "lower" else "上振れ（参考）"


def event_badge_classes(event: AnomalyEvent) -> str:
    """イベントの方向・判定レベルに対応する Tailwind バッジクラスを返す."""
    if event.level == "warn":
        return "bg-amber-100 text-amber-800 border-amber-300"
    if event.direction == "lower":
        return "bg-red-100 text-red-800 border-red-300"
    return "bg-blue-100 text-blue-800 border-blue-300"


def health_state_badge(state: HealthState) -> tuple[str, str, str]:
    """健全性ステータスに対応する `(ラベル, 説明, Tailwind クラス)` を返す.

    Args:
        state: 直近 4 週基準の 3 段階健全性ステータス。

    Returns:
        `(状態ラベル, 補足説明, バッジの Tailwind クラス)` のタプル。
    """
    if state == "active_anomaly":
        return (
            "直近異常中",
            "直近 4 週以内に効率低下が検知されています。下の詳細診断を確認してください。",
            "bg-red-100 text-red-800 border-red-300",
        )
    if state == "past_anomaly":
        return (
            "現在は正常（過去異常あり）",
            "直近 4 週は正常範囲ですが、過去に効率低下イベントが検知されています。",
            "bg-amber-100 text-amber-800 border-amber-300",
        )
    return (
        "正常",
        "効率低下の確定アラートは検知されていません。",
        "bg-emerald-100 text-emerald-800 border-emerald-300",
    )


def format_efficiency_pct(value: float | None) -> str:
    """発電効率（無次元小数）をパーセント表記へフォーマットする."""
    if value is None:
        return "—"
    return f"{value * 100.0:.1f}%"


def format_diff_pt(value: float | None) -> str:
    """効率差（パーセントポイント）を符号付き pt 表記へフォーマットする."""
    if value is None:
        return "—"
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.1f} pt"


def format_diff_kwh(value: float | None) -> str:
    """期待発電量差（kWh）を符号付き kWh 表記へフォーマットする."""
    if value is None:
        return "—"
    sign = "+" if value > 0 else ""
    return f"{sign}{value:,.1f} kWh"


def build_event_causal_memo(
    event: AnomalyEvent,
    config: AnalysisConfig | None = None,
    thresholds: AppliedThresholds | None = None,
) -> tuple[str, str]:
    """イベント詳細診断に表示する `(日常語の因果メモ, 段階開示の統計的根拠)` を生成する.

    Args:
        event: 選択された異常イベント。
        config: 解析設定プロファイル。

    Returns:
        `(日常語の読み方メモ, 折りたたみ用の統計的根拠文言)` のタプル。
    """
    cfg = config or AnalysisConfig()
    dir_txt = "効率低下（下側）" if event.direction == "lower" else "上振れ（上側）"
    alpha_txt = (
        f"α = {cfg.alpha_warn}（注意レベル）"
        if event.level == "warn"
        else f"α = {cfg.alpha_alarm}（確定アラート）"
    )

    if event.method == "t2":
        plain = (
            "この週だけ周囲と大きく外れた単発の突発値です。"
            "積雪・一時的な影・局所的な天候差・計測ノイズの可能性が高く、"
            "この 1 点は他の異常検知の基準計算から自動で除外されています。"
        )
        tech = (
            f"手法：{method_tech_name('t2', cfg)}｜判定：{dir_txt}・{alpha_txt} の "
            "F 分布臨界値を超過。確定アラート時は母数保護のため Welford 母数と "
            "SS-EWMA / CPD 更新から当該 1 点を除外済み。"
        )
        return plain, tech

    if event.method == "ewma":
        plain = (
            f"全期間の正常基準と比べて、{event.span_weeks} 週間にわたり発電効率の傾向が"
            f"{'下側へずれています' if event.direction == 'lower' else '上側へずれています'}。"
            "パネル汚れ・経年劣化・パワコン出力低下など持続的な変化がないか確認してください。"
        )
        lim_txt = ""
        if thresholds is not None:
            lim_val = (
                thresholds.ewma_warn_limit if event.level == "warn" else thresholds.ewma_alarm_limit
            )
            lim_txt = f"（適用限界値: ±{lim_val:.4f}）"
        tech = (
            f"手法：{method_tech_name('ewma', cfg)}｜判定：{dir_txt}・{alpha_txt} の"
            f"較正済み静的限界値{lim_txt}を超過。同一方向・ギャップ 2 週以内を 1 区間として集約"
            f"（継続 {event.span_weeks} 週、発報 {len(event.week_dates)} 週）。"
        )
        return plain, tech

    tau_label = event.tau_date or event.start_date
    plain = (
        f"直近 1 年間の推移の中で、{tau_label} 頃を境に発電効率の平均水準が"
        f"{'一段下がっています' if event.direction == 'lower' else '一段上がっています'}。"
        "境目の前後で周囲の影・設備トラブル・清掃や修理などの出来事がなかったか確認してください。"
    )
    cpd_lim_txt = ""
    if thresholds is not None:
        cpd_val = (
            thresholds.cpd_warn_limit_at_window
            if event.level == "warn"
            else thresholds.cpd_alarm_limit_at_window
        )
        cpd_lim_txt = f"（窓端 h_{cfg.cpd_window_weeks} = {cpd_val:.3f}）"
    tech = (
        f"手法：{method_tech_name('cpd', cfg)}｜判定：{dir_txt}・{alpha_txt} の"
        f"動的限界値{cpd_lim_txt}を超過。推定変化点 τ̂ = {tau_label}。"
        "同一方向かつ τ̂ 差 2 週以内のイベントを統合済み。"
    )
    return plain, tech
