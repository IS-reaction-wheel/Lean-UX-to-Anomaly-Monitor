"""Phase I 固定の調和回帰（次数 K=2）による乗法季節調整サービス.

Python 標準ライブラリのみ（5×5 正規方程式のガウス消去法）で完結し、
Phase II へのリーク防止および過去値リビジョン防止を担保する。
"""

from __future__ import annotations

import calendar
import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from src.domain.models import WeeklyEfficiencyRecord

MIN_PHASE1_WEEKS_FOR_HARMONIC = 10


@dataclass(frozen=True)
class HarmonicSeasonalModel:
    """Phase I で学習・固定された調和回帰（K=2）乗法季節モデル.

    Attributes:
        phase1_start_year: 学習基準期間の開始年（含む）。
        phase1_end_year: 学習基準期間の終了年（含む）。
        phase1_weeks: 学習に使用した Phase I の完全週数。
        intercept: log(Y) の切片項。
        cos1: 1 次余弦係数 a1。
        sin1: 1 次正弦係数 b1。
        cos2: 2 次余弦係数 a2。
        sin2: 2 次正弦係数 b2。
        grid_mean_offset: 平年 365 日グリッド上の年平均 0 中心化オフセット。
    """

    phase1_start_year: int
    phase1_end_year: int
    phase1_weeks: int
    intercept: float
    cos1: float
    sin1: float
    cos2: float
    sin2: float
    grid_mean_offset: float

    def seasonal_index_for_date(self, target_date: date) -> float:
        """指定日に対する乗法季節指数 I(t) = exp(S_log(t)) を返す.

        Args:
            target_date: 対象日（週代表日）。

        Returns:
            乗法季節指数（正の実数）。
        """
        u = _frac_year(target_date)
        s_log = self._raw_seasonal_log(u) - self.grid_mean_offset
        return math.exp(s_log)

    def _raw_seasonal_log(self, u: float) -> float:
        """位相 u in [0, 1) における未中心化季節成分を算出する."""
        ang1 = 2.0 * math.pi * u
        ang2 = 4.0 * math.pi * u
        return (
            self.cos1 * math.cos(ang1)
            + self.sin1 * math.sin(ang1)
            + self.cos2 * math.cos(ang2)
            + self.sin2 * math.sin(ang2)
        )


@dataclass(frozen=True)
class SeasonallyAdjustedWeek:
    """乗法季節調整済みの週次レコード.

    Attributes:
        record: 元の週次発電効率レコード。
        seasonal_index: 乗法季節指数 I(t_w)。
        sa_efficiency: 季節調整後効率 Y_w^{sa,mult} = Y_w / I(t_w)。
        is_phase1: Phase I 期間に属する週か。
    """

    record: WeeklyEfficiencyRecord
    seasonal_index: float
    sa_efficiency: float
    is_phase1: bool


def _frac_year(target_date: date) -> float:
    """通日位相 u = (doy - 0.5) / days_in_year を算出する."""
    days_in_year = 366 if calendar.isleap(target_date.year) else 365
    doy = target_date.timetuple().tm_yday
    return (doy - 0.5) / days_in_year


def _solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float] | None:
    """部分ピボット選択付きガウス消去法で連立一次方程式 A x = b を解く.

    Args:
        matrix: 正方係数行列 A（サイズ n×n）。
        rhs: 右辺ベクトル b（長さ n）。

    Returns:
        解ベクトル x。特異行列の場合は `None`。
    """
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]

    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot_row][col]) < 1e-12:
            return None
        if pivot_row != col:
            aug[col], aug[pivot_row] = aug[pivot_row], aug[col]

        pivot_val = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= pivot_val

        for r in range(n):
            if r == col:
                continue
            factor = aug[r][col]
            if factor == 0.0:
                continue
            for j in range(col, n + 1):
                aug[r][j] -= factor * aug[col][j]

    return [aug[i][n] for i in range(n)]


def fit_harmonic_seasonal_model(
    weekly: Sequence[WeeklyEfficiencyRecord],
    phase1_start_year: int = 2019,
    phase1_end_year: int = 2021,
) -> HarmonicSeasonalModel | None:
    """Phase I 期間の完全週から調和回帰（K=2）乗法季節モデルを学習する.

    Args:
        weekly: 完全 7 日間の週次発電効率レコード一覧。
        phase1_start_year: 基準期間開始年（含む）。
        phase1_end_year: 基準期間終了年（含む）。

    Returns:
        学習済み `HarmonicSeasonalModel`。Phase I の有効週数が不足している場合や
        正規方程式が特異な場合は `None`。
    """
    p1_rows = [
        w
        for w in weekly
        if phase1_start_year <= w.week_mid_date.year <= phase1_end_year and w.efficiency > 0.0
    ]
    if len(p1_rows) < MIN_PHASE1_WEEKS_FOR_HARMONIC:
        return None

    # 計画行列 X = [1, cos(2πu), sin(2πu), cos(4πu), sin(4πu)] の正規方程式 X^T X β = X^T y
    xtx = [[0.0] * 5 for _ in range(5)]
    xty = [0.0] * 5

    for w in p1_rows:
        u = _frac_year(w.week_mid_date)
        ang1 = 2.0 * math.pi * u
        ang2 = 4.0 * math.pi * u
        feats = [1.0, math.cos(ang1), math.sin(ang1), math.cos(ang2), math.sin(ang2)]
        y_log = math.log(w.efficiency)
        for i in range(5):
            xty[i] += feats[i] * y_log
            for j in range(5):
                xtx[i][j] += feats[i] * feats[j]

    beta = _solve_linear_system(xtx, xty)
    if beta is None:
        return None

    # 平年 365 日グリッド上で年平均 0 中心化を厳密に保証する
    cos1, sin1, cos2, sin2 = beta[1], beta[2], beta[3], beta[4]
    grid_sum = 0.0
    for d in range(1, 366):
        u_grid = (d - 0.5) / 365.0
        ang1 = 2.0 * math.pi * u_grid
        ang2 = 4.0 * math.pi * u_grid
        grid_sum += (
            cos1 * math.cos(ang1)
            + sin1 * math.sin(ang1)
            + cos2 * math.cos(ang2)
            + sin2 * math.sin(ang2)
        )
    grid_mean_offset = grid_sum / 365.0

    return HarmonicSeasonalModel(
        phase1_start_year=phase1_start_year,
        phase1_end_year=phase1_end_year,
        phase1_weeks=len(p1_rows),
        intercept=beta[0],
        cos1=cos1,
        sin1=sin1,
        cos2=cos2,
        sin2=sin2,
        grid_mean_offset=grid_mean_offset,
    )


def apply_multiplicative_seasonal_adjustment(
    weekly: Sequence[WeeklyEfficiencyRecord],
    model: HarmonicSeasonalModel,
    *,
    filter_from_phase1_start: bool = True,
) -> list[SeasonallyAdjustedWeek]:
    """学習済み調和回帰モデルを用いて週次発電効率へ乗法季節調整を適用する.

    Args:
        weekly: 完全 7 日間の週次発電効率レコード一覧。
        model: 学習済み `HarmonicSeasonalModel`。
        filter_from_phase1_start: `True` のとき、Phase I 開始年以降の週のみを
            監視対象系列として抽出する（不完全初期年を除外する検証仕様準拠）。

    Returns:
        季節調整済み週次レコード一覧。
    """
    adjusted: list[SeasonallyAdjustedWeek] = []
    for rec in weekly:
        if filter_from_phase1_start and rec.week_mid_date.year < model.phase1_start_year:
            continue
        idx = model.seasonal_index_for_date(rec.week_mid_date)
        sa_eff = rec.efficiency / idx
        is_p1 = model.phase1_start_year <= rec.week_mid_date.year <= model.phase1_end_year
        adjusted.append(
            SeasonallyAdjustedWeek(
                record=rec,
                seasonal_index=idx,
                sa_efficiency=sa_eff,
                is_phase1=is_p1,
            )
        )
    return adjusted
