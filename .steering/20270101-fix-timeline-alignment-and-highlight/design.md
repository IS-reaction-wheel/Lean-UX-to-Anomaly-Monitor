# 全体推移の軸揃え・選択強調改善・シェード精度・しきい値開示 設計書（design.md）

> **作業単位**：`.steering/20270101-fix-timeline-alignment-and-highlight/`  
> **参照**：`requirements.md`、`docs/functional-design.md`、`docs/architecture.md`

---

## 1. 詳細設計

### 1.1 REQ-1：上下段 X 軸の完全一致（`anomaly_chart_options.py`）
- `build_timeline_options` の `grid` を上下とも `left: 112, right: 18` に統一する。
- これにより、上段（週次発電効率＋網掛け）と下段（3 種別イベント帯）の横軸ピクセル座標が完全に一致する。

### 1.2 REQ-2：発報週の連続サブ区間ごとのシェード分割（`anomaly_chart_options.py`）
- ヘルパ関数 `_split_contiguous_index_spans(indices, max_gap=2)` を追加し、`ev.week_dates` のインデックス列を「ギャップ `<= 2` 週の連続サブ区間」リスト `[(s1, e1), (s2, e2), ...]` へ分割する。
- 上段グラフの `markArea` は `ev.start_date 〜 ev.end_date` の 1 枚ベタ塗りではなく、各サブ区間 `(s, e)` ごとに `_build_mark_area_span(s, e, rgba)` を生成する。
- これにより、窓幅 104 週などで離れた 2 期間が同一変化点 $`\hat{\tau}`$ で統合された CPD イベントでも、実際に発報した区間のみにシェードが描画され、下段マーカーと 1 対 1 で一致する。

### 1.3 REQ-3：黒潰れしない上下貫通ハイライト強調（`anomaly_chart_options.py`）
- 選択イベントが存在する場合：
  - **下段イベント帯の `series[2]`（scatter）にも `markArea` を追加**し、選択イベントの各サブ区間へ薄い背景＋細い枠線（イベント色の `borderColor`, `borderWidth: 1.5`）を描画する。
  - **上段の選択イベント網掛け**は濃いめ（`alpha=0.26`）、非選択イベントの網掛けは極薄（選択あり時は `alpha=0.04`、未選択時は `alpha=0.09`）にしてコントラストを明確化する。
  - マーカー本体は `borderWidth: 0` を維持するため、27 週連続でも黒潰れは一切発生しない。

### 1.4 REQ-4：適用しきい値の DTO 開示（クリーンアーキテクチャ準拠）
- `Presentation` 層が `Domain` 層（`stat_distributions.py`）へ直接依存しないよう、**Application 層の DTO 経由**で適用しきい値を渡す。
  - `src/application/dto.py` に不変 DTO `AppliedThresholds`（`ewma_alarm_limit`, `ewma_warn_limit`, `cpd_alarm_limit_at_window`, `cpd_warn_limit_at_window`）を追加し、`AnomalyAnalysisResult` にオプショナルフィールド `thresholds: AppliedThresholds | None = None` を追加（後方互換維持）。
  - `src/application/use_cases/analyze_solar_data.py` で `get_ewma_limit` / `get_cpd_limits` から実値を取得して `thresholds` へ設定する。
  - `src/presentation/presenters/anomaly_formatters.py` の `build_event_causal_memo` および `src/presentation/components/settings_drawer.py` で、この `thresholds` を段階開示（詳細診断の「統計的根拠・専門指標を見る」および詳細設定の補足欄）に表示する。

---

## 2. 影響範囲

| 層 / 対象 | ファイル |
|:---|:---|
| Application 層 | `src/application/dto.py`, `src/application/use_cases/analyze_solar_data.py` |
| Presentation 層 | `src/presentation/presenters/anomaly_chart_options.py`, `src/presentation/presenters/anomaly_formatters.py`, `src/presentation/components/anomaly_drilldown.py`, `src/presentation/components/settings_drawer.py` |
| Tests | `tests/presentation/test_anomaly_presenters.py`, `tests/application/test_analyze_solar_data.py` |
