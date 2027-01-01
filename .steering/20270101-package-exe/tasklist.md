# Windows 実行ファイル（.exe）パッケージング タスクリスト（tasklist.md）

> **作業単位**：`.steering/20270101-package-exe/`  
> **前提ドキュメント**：`requirements.md`（承認済み）、`design.md`（承認済み）

---

## タスク一覧

### フェーズ 1：ダミーデータ再生成（異常検知対応）
- [x] **T-1**：`dummy_data/` の再生成（2019〜2025 年、発電量・気象各 7 ファイル）
  - 一時スクリプト（scratch 配下）にて、気象庁横浜形式（`cp932`、先頭 6 行メタヘッダ）の気象ダミーと、物理モデル整合＋`ux/design-mock_anomaly.html` 参考の擬似異常シナリオ入り発電量ダミー（`utf-8-sig`、5 列固定）を生成する
  - `AnalyzeSolarDataUseCase` を既定 `AnalysisConfig`（Phase I: 2019–2021）で実行し、`status == "ok"`・`anomaly.status == "ok"` および 3 手法（$`T^2`$・SS-EWMA・CPD）の検知結果が期待どおり得られることを確認する

### フェーズ 2：ドキュメント更新
- [x] **T-2**：`docs/architecture.md` の更新
  - §3.2 の PyInstaller ビルドコマンドの `--name` を `SolarPowerChecker` → `SolarAnomalyMonitor` へ更新する
- [x] **T-3**：`README.md` の更新
  - L14 の誤記を git 履歴（`aedfbf6`）の原文へ修復する
  - 項目 8（`PyInstaller` によるパッケージ化）の `TBD` を解消する
  - `dummy_data/` の表・注記（2019〜2025 年、発電量＋気象各 7 ファイル、擬似異常シナリオ含む）を更新する
  - ビルド・起動手順見出しの `：TBD` を削除し、コマンド・出力先・起動方法を `SolarAnomalyMonitor` へ更新する

### フェーズ 3：PyInstaller ビルドおよび成果物検証
- [x] **T-4**：最小依存での PyInstaller `--onedir` ビルド実行
  - `uv run --isolated --no-dev --with pyinstaller pyinstaller --noconfirm --clean --onedir --console --name SolarAnomalyMonitor --paths . --collect-all nicegui app/main.py`
  - `dist/SolarAnomalyMonitor/SolarAnomalyMonitor.exe` および `_internal/` 一式の生成を確認する（不足モジュール等が出た場合は最小限のオプション追加で解消しドキュメントへ反映）
- [x] **T-5**：ビルド成果物の健全性・スモーク確認
  - `_internal/` 配下に NiceGUI 静的アセットが同梱されていること、かつ `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `scipy`, `statsmodels`, `pytest`, `mypy` 等）が混入していないことを確認する
  - `.exe` の起動〜ローカル URL への HTTP 200 応答および STDERR エラーなしのスモーク確認を行い、確認後プロセスを終了する

### フェーズ 4：品質ゲートおよび完了報告
- [x] **T-6**：品質ゲート 4 コマンドの実行とエラー 0 件確認
  - `uv run ruff check src tests app`
  - `uv run ruff format --check src tests app`
  - `uv run mypy src tests app`
  - `uv run pytest`
- [x] **T-7**：`tasklist.md` の進捗チェックをすべて完了 `[x]` に更新し、ユーザー向け `.exe` 実機確認チェックリストを提示する

---

## 完了条件

1. 上記タスク **T-1 〜 T-7** がすべて完了し、チェックボックスが `[x]` であること。
2. `dummy_data/`（2019〜2025 年、発電量・気象各 7 ファイル）が既定設定のまま正常解析され、異常検知 3 手法の動作を確認できること。
3. `dist/SolarAnomalyMonitor/SolarAnomalyMonitor.exe` が `dev` 依存なしで正常に生成・スモーク起動確認されていること。
4. `docs/architecture.md` と `README.md` の該当箇所が最新化され、不整合がないこと。
5. 品質ゲート 4 コマンドすべてがエラー 0 件で通過していること。
6. `src/` 配下・`pyproject.toml` に不要な変更が入っていないこと、`git commit` 等の Git 書き込み操作を行っていないこと。
7. ユーザーがローカル PC 上で `.exe` の実機確認を実施するためのチェックリストが提示されていること。
