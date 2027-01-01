# 技術仕様書（Architecture）

> **ドキュメントの位置づけ（SSOT）**  
> 本書は、本アプリケーション（Anomaly Monitor）の「**クリーンアーキテクチャの層構造・依存ルール・テクノロジースタック・開発ツールと手法・事前検証コードの流用方針・技術的制約・パフォーマンス要件**」を定義する正本（Single Source of Truth）である。  
> 要件・受け入れ条件は `docs/product-requirements.md`、機能構成・DTO 契約は `docs/functional-design.md`、具体的なディレクトリ・ファイル配置は `docs/repository-structure.md` を参照すること。

---

## 1. アーキテクチャ方針（クリーンアーキテクチャと疎結合）

### 1.1 層構造と依存方向
本プロジェクトは 4 層クリーンアーキテクチャ＋起動時の依存性注入（Composition Root）を採用する。  
機能追加（異常検知機能）においても**依存方向は常に「外側 → 内側」の一方向に限定**し、内側の層（Domain / Application）は外側の層（Infrastructure / Presentation）の具体実装を一切 `import` しない。

```mermaid
flowchart TB
    Root["Composition Root（app/）\n依存組み立て・uvicorn/NiceGUI 起動"]

    subgraph Outer["外側（フレームワーク・外部 I/O）"]
        Pres["Presentation 層\nNiceGUI 画面（A〜F）・状態・純粋表示変換"]
        Infra["Infrastructure 層\nCSV 解析・結合（発電量 / 気象・pandas 等）"]
    end

    subgraph Inner["内側（業務ルール・ユースケース）"]
        App["Application 層\nユースケース・DTO・抽象ポート（Protocol）"]
        Dom["Domain 層\n月次比較・物理モデル・季節調整・SPC 異常検知"]
    end

    Root --> Pres
    Root --> Infra
    Root --> App
    Pres -->|"DTO / UseCase 呼び出しのみ"| App
    Infra -.->|"Protocol を実装（DIP）"| App
    App --> Dom
```

### 1.2 各層の責務と禁止事項

| 層 | 責務 | 許可される依存 | 禁止事項 |
|:---|:---|:---|:---|
| **Domain 層** | ① 既存月次比較ロジック（完全月/日、基準レンジ、12M、補助指標、年別・前年比）<br>② 物理モデル・週次効率・調和回帰（$`K=2`$）乗法季節調整<br>③ SPC 異常検知（逐次 $`T^2`$ 母数保護・SS-EWMA 平均・52 週窓 CPD 平均・イベント集約・健全性判定）とドメイン値オブジェクト | **Python 標準ライブラリのみ**（`math`, `calendar`, `datetime`, `dataclasses`, `statistics` 等） | `nicegui`, `pandas`, `scipy`, `numpy`, `statsmodels`, ファイル I/O、HTTP/WebSocket、UI 表現（色・HTML・ECharts）への依存 |
| **Application 層** | ユースケース（`AnalyzeSolarDataUseCase`）、入出力 DTO 契約（`RawFileInput`, `AnalysisConfig`, `AnalysisResult`, `AnomalyAnalysisResult` 等）、汎用 CSV 解析・結合の抽象ポート（発電量用・気象用 `Protocol`）の定義とオーケストレーション | Domain 層、Python 標準ライブラリ | `nicegui` への依存、特定 CSV ライブラリ（`pandas` 等）や統計ライブラリ（`scipy` 等）の直接 `import`、表示都合の加工 |
| **Infrastructure 層** | 汎用 CSV 検証・パース実装（発電量 `utf-8-sig` / 気象 `cp932` 先頭 6 行スキップ・欠損行除外）、差し替え可能な時系列結合戦略（ファイル名昇順＋重複後勝ち）の具体実装 | Application 層（ポート実装）、Domain 層（値オブジェクト）、`pandas`・標準ライブラリ | `nicegui` への依存、太陽光発電固有の物理モデル・季節調整・SPC・月次集計ルールの実装 |
| **Presentation 層** | NiceGUI 画面構築（`@ui.page`・`@ui.refreshable`）、タブ独立の画面状態（`DashboardState`）、2 スロットファイル受領・`run.io_bound` 呼び出し、ECharts オプション生成・日常語ラベル変換・52 週詳細診断整形・ヒートマップ色計算（純粋関数 `presenters/`） | Application 層（DTO・ユースケース）、`nicegui`、標準ライブラリ | `pandas` / `scipy` / `infrastructure` の `import`、CSV 解析・検証ロジック、物理・SPC・集計ロジック、グローバル変数での画面状態保持 |
| **Composition Root（`app/`）** | 具象クラス（Infrastructure）をユースケース（Application）へ注入し、Presentation 層を起動する唯一の組み立て点 | 全層（組み立てのみ） | 業務ロジック・UI 描画ロジックの記述 |

### 1.3 汎用データ取り込みの差し替え構造（FR-1〜3 対応）
- `Application` 層に汎用インターフェース（`typing.Protocol`）として以下を定義する。
  - 発電量系（既存）：`CsvParserPort` / `TimeSeriesMergerPort`
  - 気象系（追加）：`WeatherCsvParserPort` / `WeatherSeriesMergerPort`
- `Infrastructure` 層に各デフォルト実装（発電量：`utf-8-sig`・5 列固定、気象：`cp932`・先頭 6 行スキップ・欠損行除外、いずれもファイル名昇順＋後勝ち結合）を配置する。
- これにより、別プロジェクトへ流用する際も **結合ロジックや CSV フォーマット検証のみを差し替え可能** とし、ユースケースや UI 入力枠の構造をそのまま再利用できる。

### 1.4 フロントエンドとバックエンドの疎結合ルール
- Presentation 層とバックエンドの接点は `AnalyzeSolarDataUseCase.execute(raw_files, *, weather_files=(), config=None, top_n_days=5) -> AnalysisResult` のみとする。
- やり取りするデータは `frozen=True` の不変 DTO に限定し、UI 側からバックエンド内部状態を変更できないようにする。
- 層間依存ルールは `tests/test_architecture_boundaries.py` の **AST 解析テストで自動機械検証** する（`domain` の外部依存ゼロ、`application` の `infrastructure`/`presentation`/`pandas` 禁止、`presentation` の `infrastructure`/`pandas` 禁止など）。

---

## 2. 事前検証コードの流用方針

事前検証成果物（`notebook/` 配下の検証コードおよび `ux/design-mock_anomaly.html`）は、**クリーンアーキテクチャの責務分離・依存ルールを維持できる範囲で積極的に流用する**（層をまたぐ密結合なコピーは禁止）。

| 事前検証成果物 | 積極的に流用する知見・実装 | 再構成・配置先 | 流用禁止（やり直す点） |
|:---|:---|:---|:---|
| `notebook/backend_validation.ipynb`（既存継承） | 発電量 CSV 検証・結合、完全月/日判定、基準レンジ・12M・補助指標・前年比計算 | `Infrastructure` 層（検証・結合）／`Domain` 層（月次比較サービス） | Notebook の DataFrame 引き回し・層混在構造 |
| `notebook/weather_normalization_validation.ipynb` | 気象 CSV 読み込み（`cp932`, 6 行スキップ, 片側 NaN 除外）、Spencer＋FAO-56 解析解、近藤式、Erbs＋Liu–Jordan、JIS C 8907 温度補正、内部結合後の完全 7 日間週次集計 | ・気象 CSV 検証・結合 → `Infrastructure` 層<br>・ステップ 1〜4 物理モデル・週次集計 → `Domain` 層（標準ライブラリのみ） | Notebook 上の `pandas` 集計と物理計算が一体化した関数をそのまま `Domain` へ持ち込むこと |
| `notebook/seasonal_adjustment_validation.ipynb` | Phase I 固定の調和回帰（$`K=2`$、$`\log Y_w`$ 空間、5×5 正規方程式、365 日グリッド年平均 0 中心化）による乗法季節調整 | `Domain` 層（季節調整サービス、`math` のみでガウス消去法実装） | `numpy` / `scipy` / `statsmodels` 依存の比較用コード（STL・SSA 等）を持ち込むこと |
| `notebook/spc_anomaly_detection_validation.ipynb` / `anomaly_detection_overview.ipynb` | Welford 逐次更新、逐次 $`T^2`$（$`i \ge 10`$、母数保護 1 点除外）、SS-EWMA 平均（$`\lambda=0.10`$）、52 週窓 CPD 平均（$`m_0=9`$、SMC 事前較正テーブル $`h_n`$）、ギャップ 2 週以内集約・CPD $`\hat{\tau}`$ 差 2 週以内統合 | `Domain` 層（SPC 異常検知サービス・統計分布ユーティリティ・イベント集約サービス） | 分散監視（SS-EWMA 分散・CPD 分散）、`scipy.stats` 直接依存、Notebook の `matplotlib` 統合ビュー（4-1〜4-3）の過密レイアウト |
| `notebook/nicegui_spike.py` / `ux/design-mock_anomaly.html` | 非表示 `ui.upload`＋`webkitdirectory` 合流パターン、`:formatter`/`:min` 記法、`run.io_bound`＋`client.is_deleted` ガード、モックの 2 タブ・52 週詳細診断・裏の詳細設定 UI 設計 | `Presentation` 層（コンポーネント A〜F および純粋関数 `presenters/`） | モックのダミーデータや生 HTML 組み立て（XSS 懸念）をそのまま持ち込むこと |

---

## 3. テクノロジースタック

### 3.1 実行環境・ランタイム（`pyproject.toml` 準拠）
| 区分 | 技術・バージョン | 役割・選定理由 |
|:---|:---|:---|
| OS / ブラウザ | Windows 11 / Microsoft Edge | 利用環境要件（PC 固定・ローカル実行） |
| 言語 | Python `>=3.12` | 型ヒント（`X \| Y`, `dataclass`, `Protocol`）と高速な標準実行環境 |
| パッケージ管理 | `uv`（`pyproject.toml` / `uv.lock`） | 再現性の高い高速な依存管理・仮想環境実行 |
| UI フレームワーク | `nicegui>=4.2.0`（内部：FastAPI / uvicorn / Vue 3 / Quasar / Tailwind CSS / Apache ECharts） | Python 中心でモック同等のリッチ UI・双方向イベント・ECharts 描画を実現 |
| データ処理（Infra） | `pandas>=3.1.2` | Infrastructure 層における発電量・気象 CSV パース・型変換・結合処理の効率化 |
| テスト | `pytest>=9.2.0` / `pytest-cov>=7.1.0`（`dev` 依存） | 全層・AST 境界・Presentation 純粋関数の自動単体・統合テストおよびカバレッジ計測 |
| リント・フォーマット | `ruff>=0.17.8`（`dev` 依存） | コーディング規約チェック・import 整列・コードフォーマット |
| 静的型チェック | `mypy>=2.5.0` / `pandas-stubs`（`dev` 依存） | 型ヒント・`Protocol` 適合性・`None` 安全性および `pandas` 利用箇所の静的検証 |
| パッケージング（配布） | `PyInstaller`（`uv run --isolated --no-dev --with pyinstaller` で一時導入） | Windows 向け `.exe`（`--onedir`・コンソールあり）の最小依存ビルド（`dev` 依存を隔離・除外） |

> **本番依存の最小化方針**：`scipy`・`statsmodels`・`matplotlib`・`plotly`・`seaborn`・`jupyter` は `notebook/` 事前検証専用の `dev` 依存にとどめ、**本番ランタイム（`src/` / `app/`）からは一切依存しない**。これにより Domain 層の純粋性と `.exe` ビルドの軽量性を維持する。

### 3.2 開発ツールと手法
- **開発手法**：仕様駆動開発（SDD）。`docs/`（永続的ドキュメント）を正本とし、機能追加ごとに `.steering/[YYYYMMDD]-[タイトル]/` で要件・設計・タスクを管理する。
- **品質検証コマンド（標準）**：
  - リント：`uv run ruff check src tests app`
  - フォーマット確認：`uv run ruff format --check src tests app`
  - 型チェック：`uv run mypy src tests app`
  - テスト：`uv run pytest`（カバレッジ計測時は `--cov=src` を付与）
- **Windows 実行ファイル（`.exe`）ビルドコマンド**：
  - `uv run --isolated --no-dev --with pyinstaller pyinstaller --noconfirm --clean --onedir --console --name SolarAnomalyMonitor --paths . --collect-all nicegui app/main.py`

---

## 4. 技術的制約と要件

事前検証および機能追加設計で確認済みの技術的制約を以下に示す。

| カテゴリ | 制約・注意点 | 設計上の対策 |
|:---|:---|:---|
| **文字コード（発電量 vs 気象）** | 発電量 CSV は UTF-8 with BOM（`utf-8-sig`）、気象庁 CSV は Shift_JIS（`cp932`）・先頭 6 行メタ情報スキップ。 | 各パーサーで厳密にエンコーディングとヘッダ構造を検証し、誤スロット投入時は「スロット種別不一致」として原因・対処を明示する。 |
| **気象データの一部列欠損** | 実データに片側列のみ NaN（例：`2026-12-16` 平均気温 NaN・日照 0.0h）が存在する。 | `平均気温(℃)`・`日照時間(時間)` のいずれか一方でも欠損・数値変換不可の行は除外し、除外日数をメタ情報へ記録。完全週判定は必ず発電量×気象の内部結合後に実施する。 |
| **統計分布計算の `scipy` 非依存化** | SS-EWMA の正規変換 $`z_i = \Phi^{-1}(F_{t, i-2}(T_i))`$ および逐次 $`T^2`$ の $`F_{1, i-2; 1-\alpha}`$ 臨界値（$`= t_{i-2; 1-\alpha/2}^2`$）に $`t`$ 分布・正規分布関数が必要。 | 正則化不完全ベータ関数（連分数展開）＋逆 CDF 二分法／Acklam 近似を標準ライブラリ `math` のみで純粋実装し、`tests/` で検証レポート値および `scipy` 参照値との高精度一致を担保する。 |
| **CPD 動的限界値 $`h_n`$ の性能・再現性** | SMC 較正を毎回フル実行すると処理時間・乱数揺れが問題になる。 | 既定パラメータおよび代表プリセット（$`W \le 104, m_0=9, \alpha \in \{0.005, 0.01, 0.03, 0.05\}`$）の SMC 較正済み固定テーブルを Domain 層に保持する。カスタム設定時は Qiu (2014) 近似式で決定的に算出する。 |
| **NiceGUI 4.x API・2 スロット管理** | `on_multi_upload` は `e.files`＋`await f.read()` を使用。2 スロット構成では片側投入時にもう片側の投入済みファイルを保持して再解析する必要がある。 | 発電量用・気象用それぞれに独立した非表示 `ui.upload`（`max_file_size=10MB`）と `<input webkitdirectory>` を配置し、`DashboardState` に投入済み `RawFileInput` 群を保持する。処理後および `on_rejected` 時は `upload.reset()` を呼ぶ。 |
| **非同期スロット削除例外** | `@ui.refreshable` 内から起動した `async` ハンドラが `await` 前に自身を `.refresh()` すると、元スロットが破棄され `await` 後の UI 操作で例外が発生する。 | `@ui.page` で受け取った `client: Client` を保持し、`await` 後の全 UI 操作を `if not client.is_deleted: with client:` で囲む。 |
| **フォルダ選択（Edge 仕様）** | `<input type="file" webkitdirectory>` 実行時に Edge 標準のアップロード確認ダイアログが表示される。 | 使い方案内（CR-11）に「データは PC 内で処理され外部送信されない」旨を明記する。 |
| **ECharts 動的プロパティ・描画** | `tooltip.formatter` や軸コールバックは NiceGUI の `:` プレフィックス記法を用いる。タブ切替時の幅 0px 崩れ防止が必要。 | タブ切替・詳細診断展開時は `@ui.refreshable` 内でチャートを再生成し、オプション生成は純粋関数（`presenters/`）に分離する。 |
| **Windows 起動・終了制御** | ポート競合や WebSocket 切断無期限待機を防ぐ必要がある。 | `app/main.py` で空きポート自動取得（既定 8080〜）＋`timeout_graceful_shutdown=1` で起動する。 |
| **セキュリティ・XSS** | `ui.html()` の生 HTML 組み立ては XSS リスクを招く。 | UI 構築は NiceGUI 標準コンポーネント＋Tailwind＋`.on('click')` で行い、生 HTML 組み立てを原則禁止する。1 ファイル上限 10 MB を `ui.upload` で防御する。 |

---

## 5. パフォーマンス要件

| 指標 | 要件・目標値 | 設計根拠 |
|:---|:---|:---|
| **初期表示時間** | アプリ起動〜Empty 画面表示まで **2 秒以内** | 起動時は軽量な初期 UI のみ描画し、重い計算・外部通信を一切行わない。 |
| **一括解析・異常検知・描画時間（E2E）** | 実データ 9 年分（発電量 9 ファイル＋気象 9 ファイル、週次約 427 週）を **3〜5 秒以内**（目標値） | ・既存月次集計：実測平均約 **0.24 秒**<br>・物理モデル（3,001 日）・調和回帰（5×5 正規方程式）・逐次 $`T^2`$・SS-EWMA（$`O(N)`$）・52 週窓 CPD（固定テーブル参照・$`O(N \cdot W)`$）：純粋 Python で計 **数十 ms オーダー**<br>・合計バックエンド処理は **1 秒未満** で完了する見込みであり、ブラウザ ECharts 描画を含めても目標 3〜5 秒以内に十分収まる。 |
| **スケール上限** | 最大 20 年分（発電量 約 18 万行、気象 約 7,300 行、週次 約 1,050 週）まで破綻なく処理・表示 | 週次系列は最大でも約 1,050 点であり、メモリ・計算量・ECharts 描画負荷ともにローカル PC で余裕をもって処理可能。 |
| **非同期実行方式** | イベントループをブロックせず Loading 表示・二重実行防止を維持 | `await run.io_bound(...)`（スレッドプール実行）を採用。詳細設定（F）からの再計算も同じ非同期パイプラインを通す。 |
| **画面再描画コスト** | イベント選択・フィルタ切替・タブ切替時の体感遅延を最小化 | `@ui.refreshable` をエリア単位（`A`, `B1`, `B2`, `C`, `D`, `E`, `F`）に分割し、必要部分のみ部分再描画する。 |
| **メモリ使用量** | タブクローズ・リロードで確実に解放 | `DashboardState`（投入済みファイル・`AnalysisConfig`・`AnalysisResult`）は `@ui.page('/')` スコープのみに保持し、グローバルキャッシュを持たない。 |
