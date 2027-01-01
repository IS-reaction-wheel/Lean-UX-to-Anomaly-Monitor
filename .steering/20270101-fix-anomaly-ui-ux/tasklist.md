# 異常モニタリング UI/UX 改善・不具合修正 タスクリスト（tasklist.md）

> **作業単位**：`.steering/20270101-fix-anomaly-ui-ux/`

---

## タスク一覧

- [x] **F-1**：`src/presentation/state.py` に `drilldown_show_kwh`, `list_show_upper`, `list_show_warn` を追加（`event_list_filter` 置換）
- [x] **F-2**：`src/presentation/presenters/anomaly_chart_options.py` を改修（方向・レベル連動色、1 週イベント `idx ± 0.45` 網掛け、バー強調無効化＆全系列色明示、`show_kwh` 切替、凡例・余白調整）および `tests/presentation/test_anomaly_presenters.py` に単体テスト追加
- [x] **F-3**：`src/presentation/components/health_summary.py` をデザインモック準拠の 4 枚独立 KPI カードへ更新
- [x] **F-4**：`src/presentation/components/anomaly_event_list.py` に「上振れ」「注意(軽微)」の独立チェックボックスおよび方向別選択枠色（赤／青／黄）を実装
- [x] **F-5**：`src/presentation/components/efficiency_timeline.py` の指標・フィルタ切替を `ui.echart` のインプレース `chart.update()` へ変更（スクロール維持）
- [x] **F-6**：`src/presentation/components/anomaly_drilldown.py` の指標・週次実発電量重ね切替を `chart.update()` へ変更し、モック準拠の定量影響カード（実発電量合計・期待発電量合計・差分・平均効率変化）＋合流検知サマリーを実装
- [x] **F-7**：`src/presentation/pages/dashboard.py` を改修（気象先行アップロードの `is_loading` ロック解消、B1/B2/C/D の独立 `@ui.refreshable` 分割、モック準拠下線タブ＋赤件数バッジ＋ヘッダー「? 使い方」ダイアログ）
- [x] **F-8**：品質ゲート 4 コマンド（`ruff check` / `ruff format --check` / `mypy` / `pytest`）を実行し全通過を確認する
