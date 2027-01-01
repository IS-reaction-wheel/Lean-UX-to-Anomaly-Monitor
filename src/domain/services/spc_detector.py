"""単変量 SPC 異常検知（平均監視 3 手法：逐次 T²・SS-EWMA・スライディング窓 CPD）サービス.

3 手法をそれぞれ独立関数として実装し、`run_spc_detection` で母数保護パイプラインを連携実行する:
1. 逐次 T²（i >= 10、母数保護モード）：確定アラートの単発外れ値 1 点を除外マスク化
2. SS-EWMA 平均（λ = 0.10）：単発外れ値 1 点を母数・統計量更新から除外して監視
3. スライディングウィンドウ CPD 平均（W = 52 週、m0 = 9）：単発外れ値 1 点を除外して監視
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from src.domain.models import SpcParams
from src.domain.services.seasonal_adjuster import SeasonallyAdjustedWeek
from src.domain.services.stat_distributions import (
    f_critical_1_df,
    get_cpd_limits,
    get_ewma_limit,
    norm_ppf,
    student_t_cdf,
)

Direction = Literal["lower", "upper"]


@dataclass(frozen=True)
class MethodPointResult:
    """単一手法の 1 週分判定結果.

    Attributes:
        stat: 監視統計量（監視開始前は `None`）。
        alarm: 確定アラート（α = alpha_alarm）発報フラグ。
        alarm_direction: 確定アラートの方向（非発報時は `None`）。
        warn: 注意レベル（α = alpha_warn、確定アラートを除く）発報フラグ。
        warn_direction: 注意レベルの方向（非発報時は `None`）。
        tau_index: CPD 推定変化点の 0-based インデックス（非 CPD または非発報時は `None`）。
        pre_level_sa: CPD 推定変化点前の季節調整後効率平均（非発報時は `None`）。
        post_level_sa: CPD 推定変化点後の季節調整後効率平均（非発報時は `None`）。
    """

    stat: float | None
    alarm: bool
    alarm_direction: Direction | None
    warn: bool
    warn_direction: Direction | None
    tau_index: int | None = None
    pre_level_sa: float | None = None
    post_level_sa: float | None = None


@dataclass(frozen=True)
class WeeklySpcPoint:
    """1 週分の季節調整・逐次基準・3 手法異常検知の統合結果.

    Attributes:
        index: 監視対象系列内の 0-based インデックス。
        week: 季節調整済み週次レコード。
        baseline_sa_efficiency: Welford 逐次基準平均 x̄_i（母数保護後）。
        baseline_restored_efficiency: 季節復元基準線 x̄_i · I(t_w)。
        expected_kwh: 期待発電量 Ê_w · x̄_i · I(t_w)（kWh/週）。
        is_t2_excluded: 逐次 T² 確定アラートにより母数保護除外された単発外れ値か。
        t2: 逐次 T² 判定結果。
        ewma: SS-EWMA 平均判定結果。
        cpd: スライディングウィンドウ CPD 平均判定結果。
    """

    index: int
    week: SeasonallyAdjustedWeek
    baseline_sa_efficiency: float | None
    baseline_restored_efficiency: float | None
    expected_kwh: float | None
    is_t2_excluded: bool
    t2: MethodPointResult
    ewma: MethodPointResult
    cpd: MethodPointResult


def _clip(value: float, low: float, high: float) -> float:
    """値を [low, high] にクランプする."""
    return max(low, min(high, value))


def detect_sequential_t2(
    values: Sequence[float],
    *,
    alpha_alarm: float = 0.005,
    alpha_warn: float = 0.05,
    start_i: int = 10,
) -> tuple[list[MethodPointResult], list[bool], list[float | None]]:
    """手法 1: 逐次 T²（母数保護モード）を実行する.

    Args:
        values: 季節調整済み週次効率系列 Y_w^{sa,mult}。
        alpha_alarm: 確定アラート有意水準。
        alpha_warn: 注意レベル有意水準。
        start_i: 監視開始時点（既定 10）。

    Returns:
        `(各週の判定結果, 単発外れ値 1 点除外マスク, 逐次基準平均履歴)` のタプル。
    """
    n = len(values)
    results: list[MethodPointResult] = []
    excluded_mask: list[bool] = [False] * n
    xbar_hist: list[float | None] = [None] * n

    f_alarm_cache: dict[int, float] = {}
    f_warn_cache: dict[int, float] = {}

    k = 0
    xbar = 0.0
    s2 = 0.0

    for t, xi in enumerate(values):
        if k == 0:
            k = 1
            xbar = xi
            s2 = 0.0
            xbar_hist[t] = xbar
            results.append(MethodPointResult(None, False, None, False, None))
            continue
        if k == 1:
            k = 2
            diff = xi - xbar
            xbar += diff / 2.0
            s2 += 0.5 * diff * diff
            xbar_hist[t] = xbar
            results.append(MethodPointResult(None, False, None, False, None))
            continue

        k_eff = k + 1
        s_prev_sq = max(s2 / (k - 1), 1e-18)
        t_stat = math.sqrt(k / k_eff) * (xi - xbar) / math.sqrt(s_prev_sq)
        t2_val = t_stat * t_stat
        direction: Direction = "upper" if t_stat > 0.0 else "lower"

        hit_alarm = False
        hit_warn = False
        stat_out: float | None = None

        if k_eff >= start_i:
            df = k - 1
            if df not in f_alarm_cache:
                f_alarm_cache[df] = f_critical_1_df(alpha_alarm, df)
                f_warn_cache[df] = f_critical_1_df(alpha_warn, df)
            f_lim = f_alarm_cache[df]
            f_warn = f_warn_cache[df]
            stat_out = t2_val
            if t2_val > f_lim:
                hit_alarm = True
                excluded_mask[t] = True
            elif t2_val > f_warn:
                hit_warn = True

        # 確定アラートの単発外れ値 1 点は Welford 母数更新から除外する
        if not hit_alarm:
            k += 1
            diff = xi - xbar
            xbar += diff / k
            s2 += ((k - 1.0) / k) * diff * diff

        xbar_hist[t] = xbar
        results.append(
            MethodPointResult(
                stat=stat_out,
                alarm=hit_alarm,
                alarm_direction=direction if hit_alarm else None,
                warn=hit_warn,
                warn_direction=direction if hit_warn else None,
            )
        )

    return results, excluded_mask, xbar_hist


def detect_ss_ewma_mean(
    values: Sequence[float],
    *,
    ewma_lambda: float = 0.10,
    alpha_alarm: float = 0.005,
    alpha_warn: float = 0.05,
    skip_mask: Sequence[bool] | None = None,
) -> list[MethodPointResult]:
    """手法 2: SS-EWMA 平均監視を実行する.

    Args:
        values: 季節調整済み週次効率系列 Y_w^{sa,mult}。
        ewma_lambda: 平滑化係数 λ（既定 0.10）。
        alpha_alarm: 確定アラート有意水準。
        alpha_warn: 注意レベル有意水準。
        skip_mask: 逐次 T² で除外された単発外れ値マスク。

    Returns:
        各週の判定結果一覧。
    """
    ucl_alarm = get_ewma_limit(ewma_lambda, alpha_alarm)
    ucl_warn = get_ewma_limit(ewma_lambda, alpha_warn)
    results: list[MethodPointResult] = []

    k = 0
    xbar = 0.0
    s2 = 0.0
    e_val = 0.0

    for t, xi in enumerate(values):
        skip = bool(skip_mask[t]) if skip_mask is not None else False

        if k == 0:
            if not skip:
                k = 1
                xbar = xi
                s2 = 0.0
            e_val = 0.0
            results.append(MethodPointResult(None, False, None, False, None))
            continue
        if k == 1:
            if not skip:
                k = 2
                diff = xi - xbar
                xbar += diff / 2.0
                s2 += 0.5 * diff * diff
            e_val = 0.0
            results.append(MethodPointResult(None, False, None, False, None))
            continue

        if skip:
            results.append(MethodPointResult(e_val, False, None, False, None))
            continue

        k_eff = k + 1
        s_prev = math.sqrt(max(s2 / (k - 1), 1e-18))
        t_k = math.sqrt(k / k_eff) * (xi - xbar) / s_prev
        cdf_val = _clip(student_t_cdf(t_k, df=k - 1), 1e-15, 1.0 - 1e-15)
        z_k = norm_ppf(cdf_val)
        e_val = ewma_lambda * z_k + (1.0 - ewma_lambda) * e_val

        hit_alarm = False
        hit_warn = False
        direction: Direction | None = None
        if e_val > ucl_alarm:
            hit_alarm = True
            direction = "upper"
        elif e_val < -ucl_alarm:
            hit_alarm = True
            direction = "lower"
        elif e_val > ucl_warn:
            hit_warn = True
            direction = "upper"
        elif e_val < -ucl_warn:
            hit_warn = True
            direction = "lower"

        k += 1
        diff = xi - xbar
        xbar += diff / k
        s2 += ((k - 1.0) / k) * diff * diff

        results.append(
            MethodPointResult(
                stat=e_val,
                alarm=hit_alarm,
                alarm_direction=direction if hit_alarm else None,
                warn=hit_warn,
                warn_direction=direction if hit_warn else None,
            )
        )

    return results


def detect_sliding_cpd_mean(
    values: Sequence[float],
    *,
    window_weeks: int = 52,
    alpha_alarm: float = 0.005,
    alpha_warn: float = 0.05,
    m0: int = 9,
    skip_mask: Sequence[bool] | None = None,
) -> list[MethodPointResult]:
    """手法 3: スライディングウィンドウ CPD 平均監視を実行する.

    Args:
        values: 季節調整済み週次効率系列 Y_w^{sa,mult}。
        window_weeks: スライディングウィンドウ幅 W（既定 52 週）。
        alpha_alarm: 確定アラート有意水準。
        alpha_warn: 注意レベル有意水準。
        m0: 初期点数（既定 9）。
        skip_mask: 逐次 T² で除外された単発外れ値マスク。

    Returns:
        各週の判定結果一覧（発報時は推定変化点 `tau_index` と前後 2 水準平均を含む）。
    """
    h_alarm = get_cpd_limits(window_weeks, alpha_alarm, m0=m0)
    h_warn = get_cpd_limits(window_weeks, alpha_warn, m0=m0)
    results: list[MethodPointResult] = []

    buf_x: list[float] = []
    buf_idx: list[int] = []
    last_stat: float | None = None

    for t, xi in enumerate(values):
        if skip_mask is not None and skip_mask[t]:
            results.append(MethodPointResult(last_stat, False, None, False, None))
            continue

        buf_x.append(xi)
        buf_idx.append(t)
        if len(buf_x) > window_weeks:
            buf_x.pop(0)
            buf_idx.pop(0)

        length = len(buf_x)
        if length < m0 + 1:
            results.append(MethodPointResult(None, False, None, False, None))
            continue

        # 累積和と総偏差平方和を O(L) で算出
        prefix_sum: list[float] = []
        acc = 0.0
        for v in buf_x:
            acc += v
            prefix_sum.append(acc)
        w_n = prefix_sum[-1]
        mean_all = w_n / length
        s2_curr = sum((v - mean_all) ** 2 for v in buf_x)

        best_t = -1.0
        best_j = m0
        for j in range(m0, length):
            w_j = prefix_sum[j - 1]
            diff_num = length * w_j - j * w_n
            v2 = (diff_num * diff_num) / (length * j * (length - j))
            denom = max(s2_curr - v2, 1e-15)
            t2_val = (length - 2.0) * v2 / denom
            t_val = math.sqrt(max(t2_val, 0.0))
            if t_val > best_t:
                best_t = t_val
                best_j = j

        last_stat = best_t
        lim_alarm = h_alarm[min(length, max(h_alarm))]
        lim_warn = h_warn[min(length, max(h_warn))]

        hit_alarm = best_t > lim_alarm
        hit_warn = (not hit_alarm) and (best_t > lim_warn)

        if hit_alarm or hit_warn:
            mean_before = prefix_sum[best_j - 1] / best_j
            mean_after = (w_n - prefix_sum[best_j - 1]) / (length - best_j)
            direction: Direction = "upper" if mean_after > mean_before else "lower"
            tau_index = buf_idx[best_j - 1]
            results.append(
                MethodPointResult(
                    stat=best_t,
                    alarm=hit_alarm,
                    alarm_direction=direction if hit_alarm else None,
                    warn=hit_warn,
                    warn_direction=direction if hit_warn else None,
                    tau_index=tau_index,
                    pre_level_sa=mean_before,
                    post_level_sa=mean_after,
                )
            )
        else:
            results.append(MethodPointResult(best_t, False, None, False, None))

    return results


def run_spc_detection(
    weekly_sa: Sequence[SeasonallyAdjustedWeek],
    params: SpcParams | None = None,
) -> list[WeeklySpcPoint]:
    """季節調整済み週次効率系列に対し、3 手法の母数保護 SPC 異常検知を一括実行する.

    Args:
        weekly_sa: 乗法季節調整済みの週次レコード一覧。
        params: SPC パラメータ（省略時は検証済み既定値）。

    Returns:
        各週の統合 SPC 結果一覧。
    """
    cfg = params or SpcParams()
    values = [w.sa_efficiency for w in weekly_sa]

    t2_res, outlier_mask, xbar_hist = detect_sequential_t2(
        values,
        alpha_alarm=cfg.alpha_alarm,
        alpha_warn=cfg.alpha_warn,
        start_i=cfg.t2_start_i,
    )
    ewma_res = detect_ss_ewma_mean(
        values,
        ewma_lambda=cfg.ewma_lambda,
        alpha_alarm=cfg.alpha_alarm,
        alpha_warn=cfg.alpha_warn,
        skip_mask=outlier_mask,
    )
    cpd_res = detect_sliding_cpd_mean(
        values,
        window_weeks=cfg.cpd_window_weeks,
        alpha_alarm=cfg.alpha_alarm,
        alpha_warn=cfg.alpha_warn,
        m0=cfg.cpd_m0,
        skip_mask=outlier_mask,
    )

    points: list[WeeklySpcPoint] = []
    for idx, week in enumerate(weekly_sa):
        xbar = xbar_hist[idx]
        restored = xbar * week.seasonal_index if xbar is not None else None
        expected_kwh = week.record.theoretical_kwh * restored if restored is not None else None
        points.append(
            WeeklySpcPoint(
                index=idx,
                week=week,
                baseline_sa_efficiency=xbar,
                baseline_restored_efficiency=restored,
                expected_kwh=expected_kwh,
                is_t2_excluded=outlier_mask[idx],
                t2=t2_res[idx],
                ewma=ewma_res[idx],
                cpd=cpd_res[idx],
            )
        )
    return points
