"""SPC 異常発報のイベント集約・CPD 変化点統合・健全性ステータス判定サービス."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from src.domain.services.spc_detector import Direction, MethodPointResult, WeeklySpcPoint

SpcMethod = Literal["t2", "ewma", "cpd"]
AlertLevel = Literal["alarm", "warn"]
HealthState = Literal["active_anomaly", "past_anomaly", "normal"]

RECENT_HEALTH_WEEKS = 4


@dataclass(frozen=True)
class AggregatedAnomalyEvent:
    """集約・統合済みの異常イベント（評価すべき期間の単位）.

    Attributes:
        event_id: 一意なイベント ID（例: `EV-1`）。
        method: 検知手法識別子（`"t2"`, `"ewma"`, `"cpd"`）。
        direction: 異常方向（`"lower"` = 効率低下 / `"upper"` = 上振れ）。
        level: 判定レベル（`"alarm"` = 確定 / `"warn"` = 注意）。
        start_index: 開始週の系列インデックス。
        end_index: 終了週の系列インデックス。
        start_date: 開始週の週代表日（`YYYY-MM-DD`）。
        end_date: 終了週の週代表日（`YYYY-MM-DD`）。
        span_weeks: 開始〜終了のスパン週数。
        tau_index: CPD 推定変化点の系列インデックス（非 CPD は `None`）。
        tau_date: CPD 推定変化点の週代表日（`YYYY-MM-DD`、非 CPD は `None`）。
        pre_level_sa: CPD 推定変化点前の季節調整後効率平均（小数）。
        post_level_sa: CPD 推定変化点後の季節調整後効率平均（小数）。
        diff_pt: 基準との効率差（パーセントポイント、例: `-4.2`）。
        diff_kwh: 対象期間の実発電量 − 期待発電量（kWh）。
        week_dates: 発報した週代表日リスト（`YYYY-MM-DD`）。
    """

    event_id: str
    method: SpcMethod
    direction: Direction
    level: AlertLevel
    start_index: int
    end_index: int
    start_date: str
    end_date: str
    span_weeks: int
    tau_index: int | None
    tau_date: str | None
    pre_level_sa: float | None
    post_level_sa: float | None
    diff_pt: float | None
    diff_kwh: float | None
    week_dates: list[str]


@dataclass(frozen=True)
class HealthSummaryInfo:
    """設備健全性サマリーの算出結果.

    Attributes:
        health_state: 直近 4 週基準の 3 段階健全性ステータス。
        period_label: 監視対象期間ラベル。
        complete_weeks: 監視対象の完全週数。
        phase1_label: Phase I 基準期間ラベル（例: `2019–2021`）。
        latest_efficiency: 最新週の未調整発電効率（小数）。
        latest_baseline_efficiency: 最新週の季節復元基準効率（小数）。
        latest_diff_pt: 最新週の基準差（pt）。
        lower_alarm_count: 下側（効率低下）確定アラートイベント総数。
        lower_t2_count: 下側確定の逐次 T² イベント数。
        lower_ewma_count: 下側確定の SS-EWMA イベント数。
        lower_cpd_count: 下側確定の CPD イベント数。
    """

    health_state: HealthState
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


@dataclass
class _RawGroup:
    """集約途中のミュータブルなグループコンテナ."""

    indices: list[int]
    direction: Direction
    tau_index: int | None
    pre_level_sa: float | None
    post_level_sa: float | None


def _get_method_result(point: WeeklySpcPoint, method: SpcMethod) -> MethodPointResult:
    """指定手法の判定結果を取り出す."""
    if method == "t2":
        return point.t2
    if method == "ewma":
        return point.ewma
    return point.cpd


def _extract_groups_for_method_and_level(
    points: Sequence[WeeklySpcPoint],
    method: SpcMethod,
    level: AlertLevel,
    *,
    max_gap_weeks: int,
) -> list[_RawGroup]:
    """同一方向・ギャップ max_gap_weeks 週以内を 1 グループに集約する."""
    hits: list[tuple[int, Direction, MethodPointResult]] = []
    for pt in points:
        mres = _get_method_result(pt, method)
        if level == "alarm" and mres.alarm and mres.alarm_direction is not None:
            hits.append((pt.index, mres.alarm_direction, mres))
        elif level == "warn" and mres.warn and mres.warn_direction is not None:
            hits.append((pt.index, mres.warn_direction, mres))

    if not hits:
        return []

    first_idx, first_dir, first_mres = hits[0]
    groups: list[_RawGroup] = [
        _RawGroup(
            indices=[first_idx],
            direction=first_dir,
            tau_index=first_mres.tau_index,
            pre_level_sa=first_mres.pre_level_sa,
            post_level_sa=first_mres.post_level_sa,
        )
    ]

    for idx, direction, mres in hits[1:]:
        cur = groups[-1]
        if direction == cur.direction and (idx - cur.indices[-1]) <= (max_gap_weeks + 1):
            cur.indices.append(idx)
        else:
            groups.append(
                _RawGroup(
                    indices=[idx],
                    direction=direction,
                    tau_index=mres.tau_index,
                    pre_level_sa=mres.pre_level_sa,
                    post_level_sa=mres.post_level_sa,
                )
            )
    return groups


def _merge_cpd_groups_by_tau(
    groups: Sequence[_RawGroup],
    *,
    max_tau_diff_weeks: int,
) -> list[_RawGroup]:
    """同一方向かつ推定変化点 τ̂ の差が max_tau_diff_weeks 以内の CPD グループを統合する."""
    merged: list[_RawGroup] = []
    for grp in groups:
        matched: _RawGroup | None = None
        if grp.tau_index is not None:
            for candidate in merged:
                if (
                    candidate.direction == grp.direction
                    and candidate.tau_index is not None
                    and abs(candidate.tau_index - grp.tau_index) <= max_tau_diff_weeks
                ):
                    matched = candidate
                    break
        if matched is None:
            merged.append(
                _RawGroup(
                    indices=list(grp.indices),
                    direction=grp.direction,
                    tau_index=grp.tau_index,
                    pre_level_sa=grp.pre_level_sa,
                    post_level_sa=grp.post_level_sa,
                )
            )
        else:
            matched.indices = sorted(set(matched.indices) | set(grp.indices))
    return merged


def _compute_event_quant_impact(
    points: Sequence[WeeklySpcPoint],
    method: SpcMethod,
    group: _RawGroup,
) -> tuple[float | None, float | None]:
    """イベントの定量影響（効率差 pt・期待発電量差 kWh）を算出する."""
    start_idx = group.indices[0]
    end_idx = group.indices[-1]

    if method == "cpd" and group.tau_index is not None:
        # CPD は変化点直後の週〜終了週までを影響区間として集計
        eval_start = min(group.tau_index + 1, end_idx)
        eval_slice = points[eval_start : end_idx + 1]
    else:
        eval_slice = points[start_idx : end_idx + 1]

    diff_kwh_terms: list[float] = []
    diff_pt_terms: list[float] = []
    for pt in eval_slice:
        if pt.expected_kwh is not None:
            diff_kwh_terms.append(pt.week.record.actual_kwh - pt.expected_kwh)
        if pt.baseline_restored_efficiency is not None:
            diff_pt_terms.append(
                (pt.week.record.efficiency - pt.baseline_restored_efficiency) * 100.0
            )

    diff_kwh = sum(diff_kwh_terms) if diff_kwh_terms else None
    if method == "cpd" and group.pre_level_sa is not None and group.post_level_sa is not None:
        diff_pt: float | None = (group.post_level_sa - group.pre_level_sa) * 100.0
    elif diff_pt_terms:
        diff_pt = sum(diff_pt_terms) / len(diff_pt_terms)
    else:
        diff_pt = None
    return diff_pt, diff_kwh


def aggregate_anomaly_events(
    points: Sequence[WeeklySpcPoint],
    *,
    max_gap_weeks: int = 2,
    cpd_max_tau_diff_weeks: int = 2,
) -> list[AggregatedAnomalyEvent]:
    """全 3 手法・2 判定レベルの発報週を集約・統合し、新しい順のイベント一覧を返す.

    Args:
        points: `run_spc_detection` の出力一覧。
        max_gap_weeks: 同一イベントへ集約する最大発報ギャップ週数（既定 2）。
        cpd_max_tau_diff_weeks: CPD イベント統合の最大 τ̂ 差週数（既定 2）。

    Returns:
        終了週の新しい順（降順）に並んだ `AggregatedAnomalyEvent` 一覧。
    """
    if not points:
        return []

    raw_items: list[tuple[SpcMethod, AlertLevel, _RawGroup]] = []
    methods: tuple[SpcMethod, ...] = ("t2", "ewma", "cpd")
    levels: tuple[AlertLevel, ...] = ("alarm", "warn")

    for method in methods:
        for level in levels:
            groups = _extract_groups_for_method_and_level(
                points,
                method,
                level,
                max_gap_weeks=max_gap_weeks,
            )
            if method == "cpd":
                groups = _merge_cpd_groups_by_tau(
                    groups,
                    max_tau_diff_weeks=cpd_max_tau_diff_weeks,
                )
            for grp in groups:
                raw_items.append((method, level, grp))

    # 新しい順（終了週降順 → 開始週降順 → 確定優先 → 手法順）で決定的にソート
    method_order: dict[SpcMethod, int] = {"cpd": 0, "ewma": 1, "t2": 2}
    level_order: dict[AlertLevel, int] = {"alarm": 0, "warn": 1}
    raw_items.sort(
        key=lambda item: (
            -item[2].indices[-1],
            -item[2].indices[0],
            level_order[item[1]],
            method_order[item[0]],
        )
    )

    events: list[AggregatedAnomalyEvent] = []
    for seq_no, (method, level, grp) in enumerate(raw_items, start=1):
        start_idx = grp.indices[0]
        end_idx = grp.indices[-1]
        start_date = points[start_idx].week.record.week_mid_date.isoformat()
        end_date = points[end_idx].week.record.week_mid_date.isoformat()
        tau_date = (
            points[grp.tau_index].week.record.week_mid_date.isoformat()
            if grp.tau_index is not None and 0 <= grp.tau_index < len(points)
            else None
        )
        diff_pt, diff_kwh = _compute_event_quant_impact(points, method, grp)
        week_dates = [points[i].week.record.week_mid_date.isoformat() for i in grp.indices]
        events.append(
            AggregatedAnomalyEvent(
                event_id=f"EV-{seq_no}",
                method=method,
                direction=grp.direction,
                level=level,
                start_index=start_idx,
                end_index=end_idx,
                start_date=start_date,
                end_date=end_date,
                span_weeks=end_idx - start_idx + 1,
                tau_index=grp.tau_index,
                tau_date=tau_date,
                pre_level_sa=grp.pre_level_sa,
                post_level_sa=grp.post_level_sa,
                diff_pt=diff_pt,
                diff_kwh=diff_kwh,
                week_dates=week_dates,
            )
        )
    return events


def evaluate_health_summary(
    points: Sequence[WeeklySpcPoint],
    events: Sequence[AggregatedAnomalyEvent],
    *,
    phase1_label: str,
) -> HealthSummaryInfo:
    """直近 4 週基準の 3 段階健全性ステータスとサマリー指標を算出する.

    Args:
        points: SPC 異常検知結果一覧。
        events: 集約済み異常イベント一覧。
        phase1_label: Phase I 基準期間の表示ラベル。

    Returns:
        `HealthSummaryInfo`。
    """
    lower_alarms = [ev for ev in events if ev.level == "alarm" and ev.direction == "lower"]
    lower_t2 = sum(1 for ev in lower_alarms if ev.method == "t2")
    lower_ewma = sum(1 for ev in lower_alarms if ev.method == "ewma")
    lower_cpd = sum(1 for ev in lower_alarms if ev.method == "cpd")

    if not points:
        return HealthSummaryInfo(
            health_state="normal",
            period_label="—",
            complete_weeks=0,
            phase1_label=phase1_label,
            latest_efficiency=None,
            latest_baseline_efficiency=None,
            latest_diff_pt=None,
            lower_alarm_count=0,
            lower_t2_count=0,
            lower_ewma_count=0,
            lower_cpd_count=0,
        )

    first_date = points[0].week.record.week_mid_date.strftime("%Y/%m/%d")
    last_date = points[-1].week.record.week_mid_date.strftime("%Y/%m/%d")
    latest = points[-1]
    latest_eff = latest.week.record.efficiency
    latest_base = latest.baseline_restored_efficiency
    latest_diff_pt = (latest_eff - latest_base) * 100.0 if latest_base is not None else None

    recent_cutoff = max(0, len(points) - RECENT_HEALTH_WEEKS)
    has_recent_lower = any(ev.end_index >= recent_cutoff for ev in lower_alarms)
    if has_recent_lower:
        state: HealthState = "active_anomaly"
    elif lower_alarms:
        state = "past_anomaly"
    else:
        state = "normal"

    return HealthSummaryInfo(
        health_state=state,
        period_label=f"{first_date} 〜 {last_date}",
        complete_weeks=len(points),
        phase1_label=phase1_label,
        latest_efficiency=latest_eff,
        latest_baseline_efficiency=latest_base,
        latest_diff_pt=latest_diff_pt,
        lower_alarm_count=len(lower_alarms),
        lower_t2_count=lower_t2,
        lower_ewma_count=lower_ewma,
        lower_cpd_count=lower_cpd,
    )
