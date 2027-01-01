"""標準ライブラリのみで完結する統計分布計算および事前較正済み SPC 限界値テーブル.

`scipy` / `numpy` への依存を持たず、以下を高精度に提供する:
- 標準正規分布の逆 CDF（Acklam 有理関数近似）
- Student の t 分布の CDF（正則化不完全ベータ関数の Lentz 連分数展開）および逆 CDF
- F(1, df) 分布の上側臨界値
- SS-EWMA 平均の較正済み静的限界値
- CPD 平均の SMC 事前較正済み動的限界値テーブル（n = 10..104）およびカスタム時近似
"""

from __future__ import annotations

import math

# SS-EWMA 平均 較正済み静的限界値テーブル: (lambda, alpha) -> UCL
_EWMA_STATIC_LIMITS: dict[tuple[float, float], float] = {
    (0.05, 0.005): 0.3547,
    (0.05, 0.05): 0.1930,
    (0.10, 0.005): 0.5608,
    (0.10, 0.05): 0.3063,
    (0.20, 0.005): 0.8794,
    (0.20, 0.05): 0.4912,
}

# CPD 平均（m0 = 9）SMC 事前較正済み動的限界値テーブル（α = 0.005, seed = 44, particles = 3000）
_CPD_MEAN_SMC_ALARM: dict[int, float] = {
    10: 3.965482,
    11: 3.985400,
    12: 3.887718,
    13: 4.004070,
    14: 3.999031,
    15: 3.845598,
    16: 3.862005,
    17: 3.813019,
    18: 3.943580,
    19: 3.836836,
    20: 3.801253,
    21: 3.852927,
    22: 3.732059,
    23: 3.610921,
    24: 3.683460,
    25: 3.735044,
    26: 3.726953,
    27: 3.753492,
    28: 3.651694,
    29: 3.626050,
    30: 3.632357,
    31: 3.629658,
    32: 3.510888,
    33: 3.627975,
    34: 3.530179,
    35: 3.511980,
    36: 3.447592,
    37: 3.483482,
    38: 3.485902,
    39: 3.485146,
    40: 3.403047,
    41: 3.423265,
    42: 3.528664,
    43: 3.372641,
    44: 3.380806,
    45: 3.325564,
    46: 3.350174,
    47: 3.426086,
    48: 3.471759,
    49: 3.353516,
    50: 3.362699,
    51: 3.341389,
    52: 3.419606,
    53: 3.304686,
    54: 3.380611,
    55: 3.406129,
    56: 3.366199,
    57: 3.329827,
    58: 3.336195,
    59: 3.387276,
    60: 3.359997,
    61: 3.378732,
    62: 3.348444,
    63: 3.427435,
    64: 3.490295,
    65: 3.361242,
    66: 3.350348,
    67: 3.260702,
    68: 3.343068,
    69: 3.268798,
    70: 3.407628,
    71: 3.364592,
    72: 3.286709,
    73: 3.351599,
    74: 3.298155,
    75: 3.293187,
    76: 3.262935,
    77: 3.308731,
    78: 3.399923,
    79: 3.347640,
    80: 3.272158,
    81: 3.214613,
    82: 3.300306,
    83: 3.214555,
    84: 3.402808,
    85: 3.212806,
    86: 3.315440,
    87: 3.297044,
    88: 3.268912,
    89: 3.313744,
    90: 3.273471,
    91: 3.273102,
    92: 3.274879,
    93: 3.216736,
    94: 3.277033,
    95: 3.370689,
    96: 3.310992,
    97: 3.272886,
    98: 3.278644,
    99: 3.340566,
    100: 3.328388,
    101: 3.305651,
    102: 3.250881,
    103: 3.269943,
    104: 3.254899,
}

# CPD 平均（m0 = 9）SMC 事前較正済み動的限界値テーブル（α = 0.05, seed = 42, particles = 3000）
_CPD_MEAN_SMC_WARN: dict[int, float] = {
    10: 2.283231,
    11: 2.489521,
    12: 2.574995,
    13: 2.632597,
    14: 2.542199,
    15: 2.509298,
    16: 2.517772,
    17: 2.498422,
    18: 2.477974,
    19: 2.462757,
    20: 2.496632,
    21: 2.507506,
    22: 2.519789,
    23: 2.519232,
    24: 2.486024,
    25: 2.501441,
    26: 2.444651,
    27: 2.426575,
    28: 2.393216,
    29: 2.455803,
    30: 2.386922,
    31: 2.402934,
    32: 2.411862,
    33: 2.382348,
    34: 2.423004,
    35: 2.417979,
    36: 2.392578,
    37: 2.381737,
    38: 2.375900,
    39: 2.445480,
    40: 2.396401,
    41: 2.347765,
    42: 2.372727,
    43: 2.353158,
    44: 2.313357,
    45: 2.341651,
    46: 2.381359,
    47: 2.379904,
    48: 2.371932,
    49: 2.363962,
    50: 2.376262,
    51: 2.330114,
    52: 2.338045,
    53: 2.351129,
    54: 2.350233,
    55: 2.336228,
    56: 2.329474,
    57: 2.313845,
    58: 2.286634,
    59: 2.269972,
    60: 2.326292,
    61: 2.332778,
    62: 2.316524,
    63: 2.338890,
    64: 2.297013,
    65: 2.286111,
    66: 2.327909,
    67: 2.279405,
    68: 2.297331,
    69: 2.276067,
    70: 2.259162,
    71: 2.311982,
    72: 2.319645,
    73: 2.285635,
    74: 2.315325,
    75: 2.289277,
    76: 2.303841,
    77: 2.289858,
    78: 2.276276,
    79: 2.301155,
    80: 2.289972,
    81: 2.328822,
    82: 2.312445,
    83: 2.333059,
    84: 2.379779,
    85: 2.290152,
    86: 2.291671,
    87: 2.307633,
    88: 2.303245,
    89: 2.351268,
    90: 2.298229,
    91: 2.285772,
    92: 2.291810,
    93: 2.298849,
    94: 2.275937,
    95: 2.262031,
    96: 2.265557,
    97: 2.253499,
    98: 2.286171,
    99: 2.337406,
    100: 2.279952,
    101: 2.287863,
    102: 2.245308,
    103: 2.275636,
    104: 2.270117,
}


def norm_ppf(p: float) -> float:
    """標準正規分布の逆累積分布関数 Φ^{-1}(p) を Acklam 近似で算出する.

    Args:
        p: 確率値（0 < p < 1）。

    Returns:
        対応する標準正規分位点。

    Raises:
        ValueError: `p` が `(0, 1)` の範囲外の場合。
    """
    if not (0.0 < p < 1.0):
        raise ValueError(f"確率 p は (0, 1) の範囲である必要があります: {p}")

    a = (
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    )
    b = (
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    )
    c = (
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    )
    d = (
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    )

    p_low = 0.02425
    p_high = 1.0 - p_low

    if p < p_low:
        q = math.sqrt(-2.0 * math.log(p))
        num = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q) + c[5]
        den = ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q) + 1.0
        return num / den
    if p <= p_high:
        q = p - 0.5
        r = q * q
        num = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q
        den = ((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0
        return num / den

    q = math.sqrt(-2.0 * math.log(1.0 - p))
    num = -((((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q) + c[5])
    den = ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q) + 1.0
    return num / den


def _betacf(a: float, b: float, x: float) -> float:
    """不完全ベータ関数用の修正 Lentz 連分数展開."""
    max_iter = 200
    eps = 3.0e-12
    fpmin = 1.0e-30

    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d

    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    """正則化不完全ベータ関数 I_x(a, b) を算出する."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    log_bt = (
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1.0 - x)
    )
    bt = math.exp(log_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def student_t_cdf(t_val: float, df: int) -> float:
    """自由度 `df` の Student の t 分布の累積分布関数 F_{t, df}(t) を算出する.

    Args:
        t_val: 統計量 t。
        df: 自由度（1 以上の整数）。

    Returns:
        下側累積確率（0.0 〜 1.0）。
    """
    if df < 1:
        raise ValueError(f"自由度 df は 1 以上である必要があります: {df}")
    if t_val == 0.0:
        return 0.5
    x = df / (df + t_val * t_val)
    ibeta = _regularized_incomplete_beta(df / 2.0, 0.5, x)
    if t_val > 0.0:
        return 1.0 - 0.5 * ibeta
    return 0.5 * ibeta


def student_t_ppf(p: float, df: int) -> float:
    """自由度 `df` の Student の t 分布の逆 CDF（分位点）を算出する.

    Args:
        p: 確率値（0 < p < 1）。
        df: 自由度（1 以上の整数）。

    Returns:
        対応する t 分位点。
    """
    if not (0.0 < p < 1.0):
        raise ValueError(f"確率 p は (0, 1) の範囲である必要があります: {p}")
    if df < 1:
        raise ValueError(f"自由度 df は 1 以上である必要があります: {df}")
    if p == 0.5:
        return 0.0
    if p < 0.5:
        return -student_t_ppf(1.0 - p, df)

    low = 0.0
    high = max(norm_ppf(p), 1.0)
    while student_t_cdf(high, df) < p:
        high *= 2.0

    for _ in range(70):
        mid = 0.5 * (low + high)
        if student_t_cdf(mid, df) < p:
            low = mid
        else:
            high = mid
    return 0.5 * (low + high)


def f_critical_1_df(alpha: float, df: int) -> float:
    """F(1, df) 分布の上側 α 臨界値 F_{1, df; 1 - α} を算出する.

    F(1, df) は t(df)^2 と同分布であるため、(t_{df; 1 - α/2})^2 として厳密計算する。

    Args:
        alpha: 有意水準（0 < alpha < 1）。
        df: 分母自由度（1 以上の整数）。

    Returns:
        上側 α 臨界値。
    """
    t_crit = student_t_ppf(1.0 - alpha / 2.0, df)
    return t_crit * t_crit


def get_ewma_limit(ewma_lambda: float, alpha: float) -> float:
    """SS-EWMA 平均監視の静的限界値（上側正値）を返す.

    既定・代表パラメータは較正済みテーブル値を返し、カスタム値では
    正規漸近近似（`ρ * sqrt(λ / (2 - λ))`）により決定的に算出する。

    Args:
        ewma_lambda: 平滑化係数 λ（0 < λ <= 1）。
        alpha: 有意水準 α（0 < α < 1）。

    Returns:
        SS-EWMA 平均の上側限界値（下側限界値はその符号反転）。
    """
    lam_key = round(ewma_lambda, 4)
    alpha_key = round(alpha, 4)
    if (lam_key, alpha_key) in _EWMA_STATIC_LIMITS:
        return _EWMA_STATIC_LIMITS[(lam_key, alpha_key)]

    # カスタム値用：基準 (λ=0.10) の較正比を参考にした決定的近似
    z_crit = norm_ppf(1.0 - alpha / 2.0)
    # 較正済み (0.10, 0.005)->0.5608 は z_crit*sqrt(λ/(2-λ)) の約 0.873 倍
    # (0.10, 0.05)->0.3063 は約 0.681 倍（逐次監視の自己相関補正）
    scale = 0.873 if alpha <= 0.01 else 0.681
    return z_crit * scale * math.sqrt(ewma_lambda / (2.0 - ewma_lambda))


def _qiu_cpd_mean_approx(n: int, alpha: float) -> float:
    """カスタム窓幅・カスタム α 向けの CPD 平均動的限界値近似（Qiu 2014 準拠）."""
    # α=0.005 基準の経験近似曲線を z 分位比でスケール
    base_005 = 3.22 + 0.78 / math.sqrt(max(n - 8, 1))
    z_ratio = norm_ppf(1.0 - alpha / 2.0) / norm_ppf(1.0 - 0.005 / 2.0)
    return max(base_005 * z_ratio, 1.5)


def get_cpd_limits(window_weeks: int, alpha: float, m0: int = 9) -> dict[int, float]:
    """CPD 平均監視の動的限界値テーブル {n: h_n} を返す.

    `α = 0.005` / `α = 0.05` かつ `m0 = 9` かつ `n <= 104` は SMC 事前較正済み
    固定テーブルを使用し、それを超える窓幅やカスタム α は決定的近似式で補完する。

    Args:
        window_weeks: スライディングウィンドウ幅 W。
        alpha: 有意水準 α。
        m0: CPD 初期点数（既定 9）。

    Returns:
        `n in [m0 + 1, window_weeks]` をキーとする動的限界値辞書。
    """
    alpha_key = round(alpha, 4)
    table: dict[int, float] | None = None
    if m0 == 9 and alpha_key == 0.005:
        table = _CPD_MEAN_SMC_ALARM
    elif m0 == 9 and alpha_key == 0.05:
        table = _CPD_MEAN_SMC_WARN

    limits: dict[int, float] = {}
    for n in range(m0 + 1, max(window_weeks, m0 + 1) + 1):
        if table is not None and n in table:
            limits[n] = table[n]
        else:
            limits[n] = _qiu_cpd_mean_approx(n, alpha)
    return limits
