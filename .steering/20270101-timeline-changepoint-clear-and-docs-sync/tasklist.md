# タイムチャート変化点表示・選択解除ボタン・永続ドキュメント同期 タスクリスト（tasklist.md）

> **作業単位**：`.steering/20270101-timeline-changepoint-clear-and-docs-sync/`

---

## タスク一覧

- [x] **T-1**：`src/presentation/presenters/anomaly_chart_options.py` を改修する（下段 CPD 変化点白抜きダイヤ、選択中 CPD の上段変化点縦破線＋ラベル、空 `markArea`/`markLine` への `"data": []` 明示指定）
- [x] **T-2**：`src/presentation/components/efficiency_timeline.py` および `src/presentation/pages/dashboard.py` に凡例項目（◇変化点）とインプレース表示切替の［選択解除］ボタンを追加する
- [x] **T-3**：`tests/presentation/test_anomaly_presenters.py` に単体テストを追加する（CPD 変化点白抜きダイヤ・選択時縦破線、および選択解除時に `markArea.data == []` / `markLine.data == []` となること）
- [x] **T-4**：永続的ドキュメント 2 ファイル（`docs/functional-design.md`, `docs/development-guidelines.md`）を最新実装・知見へ同期する
- [x] **T-5**：品質ゲート 4 コマンド（`ruff check` / `ruff format --check` / `mypy` / `pytest`）を実行し全通過を確認する
