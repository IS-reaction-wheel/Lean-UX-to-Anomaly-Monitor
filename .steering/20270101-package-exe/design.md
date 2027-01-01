# Windows 実行ファイル（.exe）パッケージング 設計書（design.md）

> **作業単位**：`.steering/20270101-package-exe/`  
> **前提ドキュメント**：`.steering/20270101-package-exe/requirements.md`（承認済み）  
> **参照正本**：`docs/architecture.md`、`docs/development-guidelines.md`

---

## 1. 実装アプローチ概要

クリーンアーキテクチャの責務分離を維持したまま、変更箇所を **ビルド実行・検証**、**`dummy_data/` のサンプルデータ整備**、および **関連ドキュメント（`docs/architecture.md`, `README.md`）** に限定する。`src/` 配下（Domain / Application / Infrastructure / Presentation）および `pyproject.toml` は変更しない。

| 観点 | 設計方針 | 選定理由 |
|:---|:---|:---|
| ビルドツール・実行方法 | `uv run --isolated --no-dev --with pyinstaller pyinstaller ...` | `pyproject.toml` へ依存を追加せず、`.venv` 内の `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `scipy`, `statsmodels`, `pytest`, `mypy` 等）を隔離した最小構成でビルドするため。 |
| 出力形式 | `--onedir`（フォルダ一式出力）＋ `--console`（コンソールあり） | 起動時の展開待ちをなくし高速起動を実現しつつ、ウイルス対策ソフトの誤検知リスクを低減する。また、URL 案内と「ウィンドウを閉じる / `Ctrl+C`」による確実な終了手段を提供する。 |
| 成果物名 | `SolarAnomalyMonitor`（出力先：`dist/SolarAnomalyMonitor/SolarAnomalyMonitor.exe`） | 本アプリ名（太陽光発電 異常モニター / Anomaly Monitor）と一致させつつ、PyInstaller や Windows パス上の文字化けを避けるため ASCII 識別子を採用する（ブラウザタイトルは `太陽光発電 異常モニター`）。 |
| NiceGUI 静的アセット同梱 | `--collect-all nicegui` | 隔離環境内でも `.venv` の絶対パスに依存せず、NiceGUI 4.2.0 のフロントエンド資産（Vue 3 / Quasar / Tailwind / ECharts / テンプレート）とサブモジュールを一括同梱するため。 |
| アプリケーション本体解決 | `--paths .` | `app/main.py` の `sys.path.insert` は PyInstaller 静的解析時に実行されないため、`--paths .` でリポジトリルートを明示し `src.*` を漏れなく解決するため。 |

---

## 2. コンポーネント・ファイル別変更設計

### 2.1 `app/main.py` / `.gitignore` / `pyproject.toml`（確認のみ・原則変更なし）

- **`app/main.py`**：`getattr(sys, "frozen", False)` ガード、`native.find_open_port(start_port=8080, host="127.0.0.1")`、`_print_startup_banner()`、`title="太陽光発電 異常モニター"`、`show=True`、`reload=False`、`timeout_graceful_shutdown=1`、および発電量＋気象の DI がすでに実装済み。ビルド後のスモーク起動で不具合が出た場合のみ最小修正を行う。
- **`.gitignore`**：`build/`、`dist/`、`*.spec` がすべて記載済みのため変更なし。
- **`pyproject.toml`**：`[project].dependencies` は `nicegui>=4.2.0`・`pandas>=3.1.2` のみで、`src/`・`app/` からの外部 import もこれらと標準ライブラリのみで完結しているため変更なし。

### 2.2 PyInstaller ビルドコマンド

リポジトリルートで以下のコマンドを実行する。

```powershell
uv run --isolated --no-dev --with pyinstaller pyinstaller `
  --noconfirm `
  --clean `
  --onedir `
  --console `
  --name SolarAnomalyMonitor `
  --paths . `
  --collect-all nicegui `
  app/main.py
```

#### ビルド後の検証方針
1. `dist/SolarAnomalyMonitor/SolarAnomalyMonitor.exe` および `_internal/` 一式が生成されていること。
2. `_internal/` 配下に NiceGUI 静的アセットが同梱されており、`dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `scipy`, `statsmodels`, `pytest`, `mypy`）が混入していないこと。
3. ビルドした `.exe` をバックグラウンド起動し、ローカル URL（`http://127.0.0.1:<port>`）への HTTP 200 応答および異常終了・STDERR エラーがないことをスモーク確認すること（確認後プロセスを終了）。
4. 万一不足モジュール・アセットが判明した場合は、`--collect-submodules` / `--hidden-import` 等を最小限追加し、本書・`docs/architecture.md`・`README.md` へ正確に反映する。

### 2.3 `dummy_data/` の再生成設計（異常検知対応サンプルデータ）

#### 現状の課題
- 現行の `dummy_data/` は 2022〜2025 年（4 年分）のみで、既定の基準期間（Phase I: **2019–2021 年**）のデータが存在しないため、既定設定のまま読み込むと `insufficient_data` となり異常検知を試せない。
- また、前作から引き継いだ発電量ダミーが気象データと物理モデル上で整合しておらず、Phase I を調整しても効率が `33%〜185%` と非現実的に乱高下してしまう。

#### 再生成方針（`ux/design-mock_anomaly.html` 参照）
一時的な生成スクリプト（`<appDataDir>/brain/.../scratch/` に配置しリポジトリには残さない）で、再現性のある固定シードにより **2019〜2025 年（7 年分）** の完全合成ダミーデータを生成する。

1. **気象ダミー（`dummy_data/weather_yokohama/data_2019.csv` 〜 `data_2025.csv`）**
   - 気象庁横浜 CSV と同一仕様（`cp932`、先頭 6 行メタヘッダ、列：`年月日,最高気温(℃),平均気温(℃),最低気温(℃),日照時間(時間),日照時間_現象なし情報`）。
   - 季節に応じた現実的な気温（冬 ~5℃〜夏 ~28℃）と日照時間（0〜可照時間内）を合成生成。
2. **発電量ダミー（`dummy_data/power_generation/dataOutput_2019.csv` 〜 `dataOutput_2025.csv`）**
   - スマホアプリ出力 CSV と同一仕様（`utf-8-sig`、5 列固定、`発電量(kwh)` 以外は `0.00`、1 時間間隔 24 行/日）。
   - 本アプリの物理モデル（`weather_normalizer.py`）で上記気象ダミーから日次理論発電量 $`\hat{E}_t`$ を算出し、基準効率（約 89%）× 穏やかな季節変動（冬低・夏高 ±3%）× 小ノイズ（±1.5%）を掛けて日次発電量 $`E_t`$ を生成し、昼間の時間帯へ太陽高度風に配分する。
   - `ux/design-mock_anomaly.html` のシナリオを参考に、Phase II（2022〜2025 年）へ以下の擬似異常を注入する：
     - **Phase I（2019–2021 年）**：安定した正常運転（基準期間として安定学習）。
     - **2022 年**：1 月に単発の突発値低下（$`T^2`$ 確定アラート対象）、夏に軽微な上振れ（注意レベル参考）。
     - **2023 年**：春〜夏に中程度の効率低下（SS-EWMA / CPD 確定アラート対象）、秋に回復・上振れ。
     - **2024 年**：2 月に単発の突発値低下（$`T^2`$ 確定アラート対象）、秋に軽微な低下（注意レベル対象）。
     - **2025 年**：夏〜秋に持続的な効率低下（SS-EWMA / CPD 確定アラート対象）＋ 8 月に単発急落（$`T^2`$ 母数保護の動作確認用）。
3. **検証**
   - 生成後に `AnalyzeSolarDataUseCase` を**既定の `AnalysisConfig`（無操作）**で実行し、`status == "ok"`、`anomaly.status == "ok"`、および 3 手法（$`T^2`$・SS-EWMA・CPD）の確定アラート・注意レベル・上振れが狙いどおり検出されることを確認する。

### 2.4 ドキュメント更新設計

| ファイル | 更新箇所と内容 |
|:---|:---|
| `docs/architecture.md` | §3.2 の PyInstaller ビルドコマンドの `--name` を `SolarPowerChecker` → `SolarAnomalyMonitor` へ更新。 |
| `README.md` | ① **L14**：git 履歴（commit `aedfbf6`）の原文 `- [前リポジトリ](https://github.com/IS-reaction-wheel/Lean-UX-to-Code)に対する機能追加として、異常検知を実装する。` へ修復。<br>② **L54–55（項目 8）**：`PyInstaller` によるパッケージ化の `TBD` を解消し、`--onedir` 形式での `.exe` パッケージング実施内容とビルド手順セクションへの案内を記載。<br>③ **L65 / L72（`dummy_data/` 表・注記）**：2019〜2025 年のサンプル各 7 ファイル（発電量 CSV＋気象 CSV）であり、既定設定のまま異常検知（3 手法）および月次比較を試せる擬似異常シナリオ入りダミーデータである旨へ更新。<br>④ **L77–100（ビルド・起動手順）**：見出しの `：TBD` を削除し、コマンド・出力先・起動方法の `SolarPowerChecker` を `SolarAnomalyMonitor` へ更新。 |

---

## 3. データ構造・影響範囲の分析

- **データ構造（DTO / Domain モデル）の変更**：なし。
- **テストへの影響**：
  - `tests/` 配下に `dummy_data/` へ依存するテストは存在しないことを確認済み。
  - `src/` 配下は変更しないため、既存の単体テスト・AST 境界テスト・統合テストへの破壊的影響なし。
- **クリーンアーキテクチャへの影響**：なし（依存方向・責務分離を完全に維持）。
