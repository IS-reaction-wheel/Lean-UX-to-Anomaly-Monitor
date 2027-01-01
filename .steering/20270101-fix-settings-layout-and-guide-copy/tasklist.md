# 詳細設定レイアウト崩れ・読み方ガイド整合・計算定義文言改善 タスクリスト（tasklist.md）

> **作業単位**：`.steering/20270101-fix-settings-layout-and-guide-copy/`

---

## タスク一覧

- [x] **T-1**：`src/presentation/components/settings_drawer.py` の横スクロールを解消し、中央縦スクロール＋フッター下端固定および 26 週ラベル修正を適用する
- [x] **T-2**：`src/presentation/components/efficiency_timeline.py` の読み方ガイドから数値パラメータ表記を削除し、設定非依存の簡潔説明へ統一する
- [x] **T-3**：`src/presentation/components/anomaly_drilldown.py` の「各指標の計算定義を見る」を平易かつ各項目 1 行で収まる表記へ改善する
- [x] **T-4**：品質ゲート 4 コマンド（`ruff check` / `ruff format --check` / `mypy` / `pytest`）を実行し全通過を確認する
