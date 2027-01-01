"""フロントエンド・バックエンド境界の不変データ契約（DTO）定義."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class RawFileInput:
    """ブラウザまたは呼び出し元から渡される生ファイル入力.

    Attributes:
        name: ファイル名（フォルダ選択時は相対パスまたはファイル名）。
        content: ファイルの生バイト列。
    """

    name: str
    content: bytes


@dataclass(frozen=True)
class AnalysisConfig:
    """解析設定プロファイル（裏の詳細設定画面および既定値契約）.

    Attributes:
        latitude_deg: 観測地点緯度（度、既定：横浜地方気象台 35°26.3'）。
        roof_slope: 屋根勾配（寸 / 10、既定：0.15）。
        rated_capacity_kw: アレイ定格容量（kW、既定：4.41）。
        phase1_start_year: 季節調整基準期間（Phase I）開始年（既定：2019）。
        phase1_end_year: 季節調整基準期間（Phase I）終了年（既定：2021）。
        alpha_alarm: 確定アラート有意水準（既定：0.005）。
        alpha_warn: 注意レベル有意水準（既定：0.01）。
        ewma_lambda: SS-EWMA 平滑化係数（既定：0.10）。
        cpd_window_weeks: CPD スライディングウィンドウ幅（既定：52 週）。
        top_n_days: 月次日次詳細の補助指標（上位 N 日平均）の日数（既定：5）。
    """

    latitude_deg: float = 35.0 + 26.3 / 60.0
    roof_slope: float = 0.15
    rated_capacity_kw: float = 4.41
    phase1_start_year: int = 2019
    phase1_end_year: int = 2021
    alpha_alarm: float = 0.005
    alpha_warn: float = 0.01
    ewma_lambda: float = 0.10
    cpd_window_weeks: int = 52
    top_n_days: int = 5


@dataclass(frozen=True)
class FileValidationResult:
    """ファイル単位の検証結果.

    Attributes:
        name: ファイル名。
        status: 検証結果（`"ok"` または `"excluded"`）。
        cause: 除外時の原因説明。正常時は `None`。
        fix: 除外時の対処案内。正常時は `None`。
    """

    name: str
    status: Literal["ok", "excluded"]
    cause: str | None = None
    fix: str | None = None


@dataclass(frozen=True)
class PeriodMeta:
    """読み込み済み発電量データ全体のメタ情報.

    Attributes:
        period_label: 対象期間の表示用ラベル（例: `2018/10/04 〜 2026/12/25`）。
        start_date: 開始日 `(year, month, day)`。
        end_date: 終了日 `(year, month, day)`。
        file_count: 投入された総ファイル数。
        valid_file_count: 正常に読み込まれたファイル数。
        excluded_file_count: 異常により除外されたファイル数。
        record_count: 結合・重複排除後の 1 時間値レコード数。
    """

    period_label: str
    start_date: tuple[int, int, int]
    end_date: tuple[int, int, int]
    file_count: int
    valid_file_count: int
    excluded_file_count: int
    record_count: int


@dataclass(frozen=True)
class WeatherPeriodMeta:
    """読み込み済み気象データ全体のメタ情報.

    Attributes:
        period_label: 対象期間の表示用ラベル（例: `2018/01/01 〜 2026/12/25`）。
        start_date: 開始日 `(year, month, day)`。
        end_date: 終了日 `(year, month, day)`。
        file_count: 投入された総ファイル数。
        valid_file_count: 正常に読み込まれたファイル数。
        excluded_file_count: 異常により除外されたファイル数。
        valid_days: 結合・重複排除後の有効気象日数。
        excluded_missing_days: 欠損（片側 NaN 含む）により除外された行数合計。
    """

    period_label: str
    start_date: tuple[int, int, int]
    end_date: tuple[int, int, int]
    file_count: int
    valid_file_count: int
    excluded_file_count: int
    valid_days: int
    excluded_missing_days: int


@dataclass(frozen=True)
class MonthlyRecord:
    """月次集計レコード（基準差・前年比つき）.

    Attributes:
        year: 西暦年。
        month: 月（1〜12）。
        kwh: 月間発電量合計（kWh）。
        complete: 完全月フラグ。
        diff_ratio: 同月の基準中央値との差（比率）。不完全月または基準不成立時は `None`。
        yoy_ratio: 明示的に前年同月と比較した前年比。対象外は `None`。
    """

    year: int
    month: int
    kwh: float
    complete: bool
    diff_ratio: float | None
    yoy_ratio: float | None


@dataclass(frozen=True)
class MonthlyBaseline:
    """月別（1〜12 月）の基準レンジ.

    Attributes:
        month: 月（1〜12）。
        min_kwh: 最小値（kWh）。基準不成立時は `None`。
        med_kwh: 中央値（kWh）。基準不成立時は `None`。
        max_kwh: 最大値（kWh）。基準不成立時は `None`。
        n_years: 基準算出に用いた完全月の年数。
        has_baseline: 基準成立フラグ（`n_years >= 2`）。
    """

    month: int
    min_kwh: float | None
    med_kwh: float | None
    max_kwh: float | None
    n_years: int
    has_baseline: bool


@dataclass(frozen=True)
class ExcludedMonth:
    """年比較から除外された不完全月.

    Attributes:
        year: 西暦年。
        month: 月（1〜12）。
        kwh: 月間発電量合計（kWh）。
        exclude_reason: 除外理由の説明文。
    """

    year: int
    month: int
    kwh: float
    exclude_reason: str


@dataclass(frozen=True)
class ContinuousPoint:
    """全期間の連続時系列ポイント.

    Attributes:
        ym: 年月キー（`YYYY-MM`）。
        kwh: 月間発電量（kWh）。欠損月は `None`。
        complete: 完全月フラグ。
        rolling_12m_kwh: 直近 12 か月合計（kWh/年）。連続 12 完全月未満は `None`。
    """

    ym: str
    kwh: float | None
    complete: bool
    rolling_12m_kwh: float | None


@dataclass(frozen=True)
class DailyMonthDetail:
    """選択月の日次推移データ.

    Attributes:
        values: 暦日数（28〜31）長の日別発電量リスト（欠損・不完全・期間外は `None`）。
        missing_days: データ対象期間内の欠損・不完全日の日付番号リスト。
        top_n: 上位日強調および補助指標の日数。
    """

    values: list[float | None]
    missing_days: list[int]
    top_n: int = 5


@dataclass(frozen=True)
class AuxMetricPoint:
    """補助指標（月内上位 N 日平均発電量）の 1 ポイント.

    Attributes:
        year: 西暦年。
        month: 月（1〜12）。
        top_n_avg: 月内上位 N 日の平均発電量（kWh/日）。算出不可時は `None`。
        valid_days: 当該月内の完全日数。
    """

    year: int
    month: int
    top_n_avg: float | None
    valid_days: int


@dataclass(frozen=True)
class AnnualSummary:
    """年別集計サマリ.

    Attributes:
        year: 西暦年。
        complete_months: 完全月数（0〜12）。
        annual_kwh: 12 か月完全年の年間合計（kWh/年）。不完全年は `None`。
        yoy_ratio: 年間前年比。前年または当年が不完全、または前年 <= 0 の場合は `None`。
    """

    year: int
    complete_months: int
    annual_kwh: float | None
    yoy_ratio: float | None


@dataclass(frozen=True)
class HealthSummary:
    """異常モニタリング上部の設備健全性サマリー DTO.

    Attributes:
        health_state: 直近 4 週基準の 3 段階状態。
        period_label: 監視対象期間ラベル。
        complete_weeks: 監視対象の完全週数。
        phase1_label: Phase I 基準期間ラベル。
        latest_efficiency: 最新週の未調整発電効率（小数）。
        latest_baseline_efficiency: 最新週の季節復元基準効率（小数）。
        latest_diff_pt: 最新週の基準差（pt）。
        lower_alarm_count: 下側（効率低下）確定アラートイベント総数。
        lower_t2_count: 下側確定の逐次 T² イベント数。
        lower_ewma_count: 下側確定の SS-EWMA イベント数。
        lower_cpd_count: 下側確定の CPD イベント数。
    """

    health_state: Literal["active_anomaly", "past_anomaly", "normal"]
    period_label: str
    complete_weeks: int
    phase1_label: str
    latest_efficiency: float | None
    latest_baseline_efficiency: float | None
    latest_diff_pt: float | None
    lower_alarm_count: int
    lower_t2_count: int
    lower_ewma_count: int
    lower_cpd_count: int


@dataclass(frozen=True)
class WeeklyEfficiencyPoint:
    """週次発電効率および基準線の 1 ポイント DTO.

    Attributes:
        week_mid_date: 週代表日（木曜日、`YYYY-MM-DD`）。
        week_start_date: 週開始日（月曜日、`YYYY-MM-DD`）。
        actual_kwh: 週次実発電量（kWh/週）。
        theoretical_kwh: 週次理論発電量（kWh/週）。
        efficiency: 未調整発電効率（小数）。
        seasonal_index: 乗法季節指数 I(t_w)。
        sa_efficiency: 季節調整後効率（小数）。
        baseline_sa_efficiency: Welford 逐次基準平均（小数）。
        baseline_restored_efficiency: 季節復元基準線（小数）。
        expected_kwh: 期待発電量（kWh/週）。
        is_phase1: Phase I 期間に属するか。
        is_t2_excluded: 逐次 T² 確定アラートで母数保護除外された点か。
    """

    week_mid_date: str
    week_start_date: str
    actual_kwh: float
    theoretical_kwh: float
    efficiency: float
    seasonal_index: float | None
    sa_efficiency: float | None
    baseline_sa_efficiency: float | None
    baseline_restored_efficiency: float | None
    expected_kwh: float | None
    is_phase1: bool
    is_t2_excluded: bool


@dataclass(frozen=True)
class AnomalyEvent:
    """集約・統合済みの異常イベント DTO.

    Attributes:
        event_id: 一意なイベント ID（例: `EV-1`）。
        method: 手法識別子（`"t2"` / `"ewma"` / `"cpd"`）。
        direction: 異常方向（`"lower"` / `"upper"`）。
        level: 判定レベル（`"alarm"` / `"warn"`）。
        start_date: 開始週代表日（`YYYY-MM-DD`）。
        end_date: 終了週代表日（`YYYY-MM-DD`）。
        span_weeks: 開始〜終了のスパン週数。
        tau_date: CPD 推定変化点の週代表日（非 CPD は `None`）。
        pre_level_sa: CPD 変化点前の季節調整後効率平均（小数）。
        post_level_sa: CPD 変化点後の季節調整後効率平均（小数）。
        diff_pt: 基準との効率差（pt）。
        diff_kwh: 期間合計の期待発電量差（kWh）。
        week_dates: 発報した週代表日リスト（`YYYY-MM-DD`）。
    """

    event_id: str
    method: Literal["t2", "ewma", "cpd"]
    direction: Literal["lower", "upper"]
    level: Literal["alarm", "warn"]
    start_date: str
    end_date: str
    span_weeks: int
    tau_date: str | None
    pre_level_sa: float | None
    post_level_sa: float | None
    diff_pt: float | None
    diff_kwh: float | None
    week_dates: list[str]


@dataclass(frozen=True)
class AppliedThresholds:
    """現在の設定で実際に適用された SPC 限界値（段階開示用）.

    Attributes:
        ewma_alarm_limit: SS-EWMA 確定アラート静的限界値（正値）。
        ewma_warn_limit: SS-EWMA 注意レベル静的限界値（正値）。
        cpd_alarm_limit_at_window: CPD 確定アラート動的限界値（窓端 n=W での値）。
        cpd_warn_limit_at_window: CPD 注意レベル動的限界値（窓端 n=W での値）。
    """

    ewma_alarm_limit: float
    ewma_warn_limit: float
    cpd_alarm_limit_at_window: float
    cpd_warn_limit_at_window: float


@dataclass(frozen=True)
class AnomalyAnalysisResult:
    """異常検知パイプライン（物理モデル・季節調整・SPC）の出力契約.

    Attributes:
        status: 実行結果（`"ok"` / `"insufficient_data"` / `"no_overlap"`）。
        status_message: 算出不可・不足時の案内文言（正常時は `None`）。
        config: 計算に使用した `AnalysisConfig`。
        summary: 設備健全性サマリー。
        weekly: 週次発電効率・基準線系列一覧。
        events: 集約・統合済み異常イベント一覧（新しい順）。
        excluded_incomplete_weeks: 内部結合後に 7 日未満で除外された不完全週数。
        joined_days: 発電量完全日×有効気象日の内部結合日数。
        excluded_power_incomplete_days: 発電量側の不完全日数。
        excluded_weather_missing_days: 気象側の欠損除外日数。
    """

    status: Literal["ok", "insufficient_data", "no_overlap"]
    status_message: str | None
    config: AnalysisConfig
    summary: HealthSummary
    weekly: list[WeeklyEfficiencyPoint]
    events: list[AnomalyEvent]
    excluded_incomplete_weeks: int
    joined_days: int
    excluded_power_incomplete_days: int
    excluded_weather_missing_days: int
    thresholds: AppliedThresholds | None = None


@dataclass(frozen=True)
class AnalysisResult:
    """太陽光発電データ解析ユースケースの出力契約.

    Attributes:
        status: 全体結果（`"ok"` 全件正常 / `"partial"` 一部除外 / `"error"` 全件失敗）。
        files: 発電量ファイル単位の検証結果一覧。
        meta: 発電量メタ情報（全件失敗時は `None`）。
        years: 対象年リスト（昇順）。
        monthly: 月次集計レコード一覧。
        baseline: 月別基準レンジ一覧（1〜12 月）。
        excluded_months: 除外月リスト。
        continuous: 全期間の連続時系列一覧。
        daily: `YYYY-MM` をキーとする日次推移辞書。
        aux_metric: 補助指標一覧。
        annual: 年別集計サマリ一覧。
        error_summary: 全件失敗時の要約エラーメッセージ。
        weather_files: 気象ファイル単位の検証結果一覧（未投入時は空）。
        weather_meta: 気象データメタ情報（未投入・全件失敗時は `None`）。
        anomaly: 異常検知パイプライン結果（気象未投入時は `None`）。
    """

    status: Literal["ok", "partial", "error"]
    files: list[FileValidationResult]
    meta: PeriodMeta | None
    years: list[int]
    monthly: list[MonthlyRecord]
    baseline: list[MonthlyBaseline]
    excluded_months: list[ExcludedMonth]
    continuous: list[ContinuousPoint]
    daily: dict[str, DailyMonthDetail]
    aux_metric: list[AuxMetricPoint]
    annual: list[AnnualSummary]
    error_summary: str | None = None
    weather_files: list[FileValidationResult] = field(default_factory=list)
    weather_meta: WeatherPeriodMeta | None = None
    anomaly: AnomalyAnalysisResult | None = None
