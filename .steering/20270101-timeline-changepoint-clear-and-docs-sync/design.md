# タイムチャート変化点表示・選択解除ボタン・永続ドキュメント同期 設計書（design.md）

> **作業単位**：`.steering/20270101-timeline-changepoint-clear-and-docs-sync/`  
> **参照**：`requirements.md`、`docs/functional-design.md`、`docs/development-guidelines.md`

---

## 1. 詳細設計

### 1.1 REQ-1：タイムチャート（C）での CPD 変化点 $`\hat{\tau}`$ 表示（`anomaly_chart_options.py`）
- **下段「直近 1 年の水準変化」トラック（`y = 0`）**：
  - 表示中の CPD 確定イベント（`ev.method == "cpd" and ev.level == "alarm" and ev.tau_date in date_to_idx`）ごとに、推定変化点 $`\hat{\tau}`$ の位置へ白抜きダイヤマーカーを追加する（`symbol: "diamond"`, `symbolSize: 10 if is_selected else 8`, `itemStyle: {"color": "#FFFFFF", "borderColor": color, "borderWidth": 2, "opacity": marker_opacity}`、`eventId: ev.event_id` でクリック選択にも対応）。
- **上段グラフ（`series[1]` の `markLine`）**：
  - 選択中イベントが CPD（`is_selected and ev.method == "cpd" and ev.tau_date in date_to_idx`）のときのみ、推定変化点 $`\hat{\tau}`$ に縦破線（`color`, `width: 1.6`, `type: "dashed"`）とラベル（`変化点 YYYY-MM-DD`）を描画する。
- **凡例（`efficiency_timeline.py`）**：
  - 色凡例行に「◇ 変化点（水準変化）」の 1 項目を追加する。

### 1.2 REQ-2：［選択解除］ボタン追加＆ECharts マージ残存バグ修正
- **`anomaly_chart_options.py`**：
  - 上段・下段の `markArea` および `markLine` は、空のときも `{}` ではなく **常に `{"silent": True, "label": {"show": False}, "data": [...]}`（空なら `"data": []`）** を返すことで、ECharts の `chart.update()` マージ時に前回のハイライト枠や変化点縦破線が確実に消去されるようにする。
- **`efficiency_timeline.py` / `dashboard.py`**：
  - `render_efficiency_timeline` に `on_clear_selection: Callable[[], None]` を受け取り、色凡例行の右端に［選択解除］ボタンを配置する。
  - ボタンの表示／非表示（`btn_clear.set_visibility(state.selected_event_id is not None)`）も `_refresh_chart_in_place()` 内でインプレース同期するため、スクロール位置を一切飛ばさずに表示制御できる。

### 1.3 REQ-3：永続的ドキュメント（`docs/`）同期
- **`docs/functional-design.md`**：
  - §3.2 クラス図：`AppliedThresholds` および `AnomalyAnalysisResult.thresholds` を追加。
  - §5.1 `DashboardState`：`list_show_upper`, `list_show_warn`, `drilldown_show_kwh` へ更新（`event_list_filter` 置換）。
  - §5.2 コンポーネント表：B1（4 枚独立 KPI カード）、B2（独立トグル・方向別選択枠）、C（上下軸統一・変化点ダイヤ＆選択時縦破線・［選択解除］ボタン・インプレース更新）、D（実発電量重ねチェックボックス・モック準拠定量カード・適用しきい値開示）、F（適用しきい値表示）を同期。
- **`docs/development-guidelines.md`**：
  - §1.3 NiceGUI 固有規約へ、インプレース `chart.update()` によるスクロール維持原則と、ECharts `markArea`/`markLine` の空配列 `"data": []` 明示ルールを追記。

---

## 2. 影響範囲

| 区分 | 対象ファイル |
|:---|:---|
| Presentation 層 | `src/presentation/presenters/anomaly_chart_options.py`, `src/presentation/components/efficiency_timeline.py`, `src/presentation/pages/dashboard.py` |
| Tests | `tests/presentation/test_anomaly_presenters.py`（変化点ダイヤ・選択時縦破線・選択解除時の空 `data: []` 保証テスト追加） |
| 永続ドキュメント | `docs/functional-design.md`, `docs/development-guidelines.md` |
