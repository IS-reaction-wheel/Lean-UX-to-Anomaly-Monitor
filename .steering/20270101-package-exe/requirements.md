# Windows 実行ファイル（.exe）パッケージング 要求定義書（requirements.md）

> **作業単位**：`.steering/20270101-package-exe/`  
> **参照正本**：`docs/product-requirements.md`、`docs/functional-design.md`、`docs/architecture.md`、`docs/repository-structure.md`、`docs/development-guidelines.md`、`docs/glossary.md`  
> **入力指示**：`prompts_SDD/create_package_exe.md`

---

## 1. 今回の作業の目的・スコープ

異常検知機能を追加・完成させた太陽光発電分析アプリケーション（太陽光発電 異常モニター）を、Python 環境やターミナルの操作なしにダブルクリックで起動できる **Windows 向け実行ファイル（`.exe` / コンソールあり）** としてパッケージングし、あわせて `README.md` および関連ドキュメントの必要箇所を更新する。

### 対象範囲
1. **起動エントリポイントの確認・必要に応じた調整（`app/main.py`）**
   - 現行 `app/main.py` には、`getattr(sys, "frozen", False)` ガード、空きポート自動取得（`nicegui.native.find_open_port()`）、既定ブラウザ自動起動（`show=True`）、`reload=False`、`timeout_graceful_shutdown=1`、および起動時の URL・終了方法案内（`_print_startup_banner`）がすでに実装済みであることを確認する。
   - 異常検知機能を含む最新構成で `.exe` 実行および従来の開発起動（`uv run python app/main.py`）がともに正常動作することを確認し、不具合がある場合のみ最小限の修正を行う。
2. **PyInstaller による最小依存ビルドの実行と検証**
   - `uv run --isolated --no-dev --with pyinstaller ...` により、`pyproject.toml` の `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `scipy`, `statsmodels`, `pytest`, `mypy` 等）を隔離・除外して `--onedir` ＋ `--console` 形式でビルドする。
   - NiceGUI 実行に必要な静的アセット（Vue 3 / Quasar / Tailwind / ECharts 等）と `src/` 配下の全モジュールを過不足なく同梱し、`dist/` 配下に実行ファイル一式を生成する。
   - 生成された `.exe` のスモーク起動および `_internal/` 内の `dev` 依存非混入を確認する。
3. **Git 除外設定の確認（`.gitignore`）**
   - `build/`、`dist/`、`*.spec` が `.gitignore` に記載され、Git 管理対象外であることを確認する（現行で記載済み）。
4. **ドキュメントおよび `README.md` の更新**
   - 影響分析で合意した `README.md` のパッケージ化関連箇所（項目 8 の `TBD` 解消、ビルド手順見出しの `：TBD` 解消、出力名・手順の最新化等）および必要に応じて `docs/architecture.md`（ビルドコマンドの `--name` 等）を更新する。

### 対象外（スコープ外）
- `src/` 配下（Domain / Application / Infrastructure / Presentation）の業務ロジック・UI コンポーネントの機能変更（クリーンアーキテクチャの責務分離を維持し、原則変更しない）。
- `--onefile` 形式での単一バイナリ化、コンソール非表示（`--noconsole` / `--windowed`）モード、ネイティブウィンドウ（`native=True` / `pywebview`）化。
- コード署名（Code Signing）やインストーラ（MSIX / Inno Setup 等）の作成。
- `README.md` 内のデザインモック URL・Zenn 記事 URL など、本パッケージング作業と無関係な外部公開待ち `TBD` の書き換え（ユーザーから別途指示がない限り維持する）。
- `git commit` 等の Git 書き込み操作（ユーザー手動）。

---

## 2. 対象ユーザーストーリー

| ID | ユーザーストーリー |
|:---|:---|
| **US-EXE-1** | 設備の所有者として、Python や `uv` のコマンドを打たずに、フォルダ内の `.exe` をダブルクリックするだけで「太陽光発電 異常モニター」を起動し、既定ブラウザ（Microsoft Edge）で分析画面を開きたい。 |
| **US-EXE-2** | 設備の所有者として、利用終了時にコンソールウィンドウを閉じる（または `Ctrl+C` を押す）だけで確実にローカルサーバープロセスを終了させたい。 |
| **US-EXE-3** | 開発者として、`scipy` や `jupyter` 等の `dev` 依存を含めない最小限のランタイム依存のみで再現性高く `.exe` をビルドし、かつ従来の `uv run python app/main.py` による開発起動や自動品質ゲートを壊さずに維持したい。 |

---

## 3. 受け入れ条件

1. **ビルド成功と成果物生成**
   - `uv run --isolated --no-dev --with pyinstaller ...` により `--onedir` ＋ `--console` ビルドがエラーなく完了し、`dist/<アプリ名>/<アプリ名>.exe` と実行に必要な `_internal/` 一式が生成されること。
   - ビルド成果物に `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `scipy`, `statsmodels`, `pytest`, `mypy` 等）が混入していないこと。
   - 生成した `.exe` がローカルサーバーとして正常起動し、HTTP 200 応答を返すこと。
2. **起動・終了・開発実行の両立**
   - `app/main.py` が空きポートを自動取得して `http://127.0.0.1:<port>` で起動し、ローカル URL と終了方法を標準出力に表示すること。
   - `show=True`、`reload=False`、`timeout_graceful_shutdown=1` が設定されていること。
   - 従来の `uv run python app/main.py` による開発起動が壊れていないこと。
3. **クリーンアーキテクチャおよび Git 管理ルール遵守**
   - `src/` 配下の業務ロジック・UI および `pyproject.toml` に不要な変更が入っていないこと。
   - `build/`、`dist/`、`*.spec` が `.gitignore` で除外されていること。
4. **ドキュメント・`README.md` の整合**
   - `README.md` のパッケージング関連箇所（項目 8、ビルド・起動手順セクション等）および必要な `docs/` 記載が、実際のビルドコマンド・成果物名と一致していること。
5. **自動品質ゲートの全通過**
   - 以下 4 コマンドがすべてエラー 0 件で通過すること：
     - `uv run ruff check src tests app`
     - `uv run ruff format --check src tests app`
     - `uv run mypy src tests app`
     - `uv run pytest`
6. **実機確認チェックリストの提示**
   - 完了報告時に、ユーザーがローカル PC 上で `.exe` を検証するためのチェックリスト（ターミナル起動確認 → ダブルクリック起動 → Edge 自動表示 → 発電量・気象 CSV の 2 スロット D&D／フォルダ選択 → リロード初期化 → コンソール終了後のプロセス消失確認）が提示されていること。

---

## 4. 制約事項

- **依存追加の禁止**：`pyproject.toml` へ依存を追加する必要が生じた場合は、無断で追加・インストールせず必ず事前にユーザーへ提案・承認を得ること（本番コードは `nicegui`, `pandas`, 標準ライブラリのみで完結しているため追加不要の見込み）。
- **層境界の維持**：`docs/architecture.md` §1.2 の依存ルールを厳守し、`src/` 配下へのパッケージング固有コードの混入を避けること。
- **承認ゲートの遵守**：`.steering/20270101-package-exe/` 配下のドキュメント（`requirements.md` → `design.md` → `tasklist.md`）は 1 ファイルごとにユーザー承認を得てから次へ進むこと。
- **Git 操作の制限**：`git commit`・`git push` 等の Git 書き込み操作は行わないこと。
