# イベント帯選択色・監視窓幅反映・注意レベル既定値変更 タスクリスト（tasklist.md）

> **作業単位**：`.steering/20270101-fix-band-color-window-and-warn-alpha/`

---

## タスク一覧

- [x] **T-1**：`dev` 環境で $`\alpha \in \{0.01, 0.03\}`$ の SS-EWMA 静的限界値（$`\lambda \in \{0.05, 0.10, 0.20\}`$）および CPD 平均 SMC 動的限界値テーブル（$`n = 10 \dots 104`$）を較正算出する
- [x] **T-2**：`src/domain/models.py`（`SpcParams.alpha_warn = 0.01`）、`src/domain/services/stat_distributions.py`（`0.01` / `0.03` 較正テーブル追加）、`src/application/dto.py`（`AnalysisConfig.alpha_warn = 0.01`）を更新する
- [x] **T-3**：`src/presentation/presenters/anomaly_chart_options.py` の選択マーカー黒枠を廃止し、意味色を保ったサイズ＋不透明度ハイライトへ修正する
- [x] **T-4**：`src/presentation/components/settings_drawer.py`（注意レベル選択肢 `0.01 / 0.03 / 0.05`、`async` コールバック対応）および `src/presentation/pages/dashboard.py`（直接 `await _execute_analysis(...)` で監視窓幅・詳細設定を確実に再計算反映）を修正する
- [x] **T-5**：`docs/`（`product-requirements.md`, `functional-design.md`, `architecture.md`, `glossary.md`）の注意レベル既定値を `0.01` へ整合更新する
- [x] **T-6**：単体テストを追加・更新する（`0.01` / `0.03` 較正テーブル検証、選択マーカーに黒枠が付かないこと、監視窓幅変更による再計算反映）
- [x] **T-7**：品質ゲート 4 コマンド（`ruff check` / `ruff format --check` / `mypy` / `pytest`）を実行し全通過を確認する
