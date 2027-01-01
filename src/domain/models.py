"""ドメイン層の値オブジェクトおよび計算パラメータ定義."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class HourlyRecord:
    """1 時間単位の発電量レコード.

    Attributes:
        timestamp: 計測日時（1 時間刻み）。
        kwh: 発電量（kWh、非負実数）。
    """

    timestamp: datetime
    kwh: float


@dataclass(frozen=True)
class DailyWeatherRecord:
    """日次の有効気象データレコード（横浜地方気象台）.

    Attributes:
        target_date: 対象日。
        mean_temp_c: 日平均気温（℃）。
        sunshine_hours: 日照時間（時間）。
    """

    target_date: date
    mean_temp_c: float
    sunshine_hours: float


@dataclass(frozen=True)
class DailyPowerRecord:
    """完全日（24 時間一致）の日次発電量レコード.

    Attributes:
        target_date: 対象日。
        kwh: 日次実発電量合計（kWh/日）。
    """

    target_date: date
    kwh: float


@dataclass(frozen=True)
class JoinedDailyRecord:
    """発電量完全日と有効気象日を日付で内部結合した日次レコード.

    Attributes:
        target_date: 対象日。
        actual_kwh: 実測日次発電量（kWh/日）。
        mean_temp_c: 日平均気温（℃）。
        sunshine_hours: 日照時間（時間）。
        theoretical_kwh: 物理モデルによる理論発電量（kWh/日）。
    """

    target_date: date
    actual_kwh: float
    mean_temp_c: float
    sunshine_hours: float
    theoretical_kwh: float


@dataclass(frozen=True)
class WeeklyEfficiencyRecord:
    """月曜起算の完全 7 日間で集計した週次発電効率レコード.

    Attributes:
        week_start_date: 週開始日（月曜日）。
        week_mid_date: 週代表日（木曜日、ISO 8601 準拠）。
        actual_kwh: 週次実発電量合計（kWh/週）。
        theoretical_kwh: 週次理論発電量合計（kWh/週）。
        efficiency: 未調整の週次発電効率（実測 / 理論、無次元小数）。
    """

    week_start_date: date
    week_mid_date: date
    actual_kwh: float
    theoretical_kwh: float
    efficiency: float


@dataclass(frozen=True)
class PhysicalModelParams:
    """太陽光発電物理モデルの設備・地理・公的標準パラメータ.

    Attributes:
        latitude_deg: 観測地点緯度（度）。既定は横浜地方気象台 35°26.3'。
        roof_slope: 屋根勾配（寸 / 10）。既定は 1.5/10 = 0.15。
        rated_capacity_kw: アレイ定格容量（kW）。既定は 4.41 kW。
        solar_constant_w_m2: 太陽定数（W/m²）。既定は 1367.0。
        albedo: 地表面アルベド。既定は 0.2。
        kondo_a: 近藤式係数 a（既定 0.244）。
        kondo_b: 近藤式係数 b（既定 0.511）。
        kondo_c: 近藤式無日照時係数 c（既定 0.118）。
        jis_delta_t_c: JIS C 8907 温度上昇 ΔT（既定 21.5 ℃）。
        jis_alpha_pmax_pct: JIS C 8907 最大出力温度係数（既定 -0.4 %/℃）。
        jis_t_ref_c: JIS C 8907 基準温度（既定 25.0 ℃）。
    """

    latitude_deg: float = 35.0 + 26.3 / 60.0
    roof_slope: float = 0.15
    rated_capacity_kw: float = 4.41
    solar_constant_w_m2: float = 1367.0
    albedo: float = 0.2
    kondo_a: float = 0.244
    kondo_b: float = 0.511
    kondo_c: float = 0.118
    jis_delta_t_c: float = 21.5
    jis_alpha_pmax_pct: float = -0.4
    jis_t_ref_c: float = 25.0


@dataclass(frozen=True)
class SpcParams:
    """SPC 異常検知パラメータ.

    Attributes:
        alpha_alarm: 確定アラートの有意水準（既定 0.005、ARL0 = 200 週）。
        alpha_warn: 注意レベルの有意水準（既定 0.01、ARL0 = 100 週）。
        ewma_lambda: SS-EWMA 平滑化係数（既定 0.10）。
        cpd_window_weeks: CPD スライディングウィンドウ幅（既定 52 週）。
        t2_start_i: 逐次 T² 監視開始時点（既定 10）。
        cpd_m0: CPD 初期点数（既定 9、n >= 10 から監視）。
        event_max_gap_weeks: 同一イベントへ集約する最大発報ギャップ週数（既定 2）。
        cpd_max_tau_diff_weeks: CPD イベントを同一変化点として統合する最大 τ̂ 差週数（既定 2）。
    """

    alpha_alarm: float = 0.005
    alpha_warn: float = 0.01
    ewma_lambda: float = 0.10
    cpd_window_weeks: int = 52
    t2_start_i: int = 10
    cpd_m0: int = 9
    event_max_gap_weeks: int = 2
    cpd_max_tau_diff_weeks: int = 2
