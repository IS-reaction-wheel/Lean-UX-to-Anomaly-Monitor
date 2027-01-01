# リポジトリ構造定義書（Repository Structure）

> **ドキュメントの位置づけ（SSOT）**  
> 本書は、本リポジトリの「**フォルダ・ファイル構成、各ディレクトリの役割、ファイル配置ルール**」を定義する正本（Single Source of Truth）である。  
> 各層の責務・依存方向ルールは `docs/architecture.md`、コーディング・命名・テスト規約は `docs/development-guidelines.md` を参照すること。

---

## 1. 全体フォルダ・ファイル構成

```text
Lean-UX-to-Anomaly-Monitor/
├── .agents/                          # AI エージェント向けプロジェクトルール（GEMINI.md）
├── .steering/                        # 作業単位のステアリングドキュメント（[YYYYMMDD]-[タイトル]/）
│   └── [YYYYMMDD]-[開発タイトル]/
│       ├── requirements.md           # 今回の作業要求
│       ├── design.md                 # 変更設計
│       └── tasklist.md               # 実装タスクリスト
├── app/                              # アプリケーション起動エントリポイント（Composition Root）
│   └── main.py                       # 依存組み立て（DI）と NiceGUI サーバー起動
├── data/                             # 実データ CSV（.gitignore 対象、GitHub 未アップロード）
│   ├── power_generation/             # 発電量 CSV（dataOutput_YYYY.csv）
│   └── weather_yokohama/             # 気象庁横浜 CSV（data_YYYY.csv）
├── dummy_data/                       # 動作確認用のダミーサンプルデータ
├── docs/                             # 永続的ドキュメント（仕様駆動開発の正本）
│   ├── product-requirements.md       # プロダクト要求定義書
│   ├── functional-design.md          # 機能設計書
│   ├── architecture.md               # 技術仕様書
│   ├── repository-structure.md       # リポジトリ構造定義書（本書）
│   ├── development-guidelines.md     # 開発ガイドライン
│   └── glossary.md                   # ユビキタス言語定義
├── notebook/                         # 事前検証コード・検証レポート（実装時の参照元）
│   ├── backend_validation.ipynb                     # 既存：月次集計バックエンド検証
│   ├── backend-validation-report.md                 # 既存：バックエンド検証レポート
│   ├── nicegui_spike.py                             # 既存：フロントエンド NiceGUI スパイク
│   ├── frontend-validation-report.md                # 既存：フロントエンド検証レポート
│   ├── weather_normalization_validation.ipynb       # 新規：物理モデル・理論発電量検証
│   ├── weather-normalization-validation-report.md   # 新規：物理モデル検証レポート
│   ├── seasonal_adjustment_validation.ipynb         # 新規：季節調整 5 手法比較検証
│   ├── seasonal-adjustment-validation-report.md     # 新規：季節調整検証レポート
│   ├── spc_anomaly_detection_validation.ipynb       # 新規：SPC 異常検知 3 系統検証
│   ├── spc-anomaly-detection-validation-report.md   # 新規：SPC 異常検知検証レポート
│   └── anomaly_detection_overview.ipynb             # 新規：異常検知統合ビュー確認
├── prompts_SDD/                      # UX/UI 検討・SDD 工程用プロンプト集
├── src/                              # アプリケーション本体（クリーンアーキテクチャ 4 層）
│   ├── __init__.py
│   ├── domain/                       # Domain 層（標準ライブラリのみ・外部 I/O 非依存）
│   │   ├── __init__.py
│   │   ├── models.py                 # ドメイン値オブジェクト（HourlyRecord, DailyWeatherRecord, WeeklyEfficiencyRecord 等）
│   │   └── services/                 # ドメインロジックサービス
│   │       ├── __init__.py
│   │       ├── monthly_aggregator.py     # 既存：月次集計・完全月判定・除外理由分類
│   │       ├── baseline_calculator.py    # 既存：同月基準レンジ・中央値差算出
│   │       ├── continuous_calculator.py  # 既存：連続時系列・直近 12 か月合計算出
│   │       ├── daily_calculator.py       # 既存：日次集計・完全日判定・欠損日・補助指標
│   │       ├── annual_calculator.py      # 既存：年別合計・年間/月別前年比算出
│   │       ├── weather_normalizer.py     # 新規：物理モデル（Spencer/近藤/Erbs+LJ/JIS）・週次効率算出
│   │       ├── seasonal_adjuster.py      # 新規：Phase I 固定調和回帰（K=2）乗法季節調整
│   │       ├── stat_distributions.py     # 新規：標準ライブラリによる統計分布計算・SMC 事前較正テーブル
│   │       ├── spc_detector.py           # 新規：逐次 T²（母数保護）・SS-EWMA 平均・52 週窓 CPD 平均
│   │       └── event_aggregator.py       # 新規：ギャップ 2 週集約・CPD τ 統合・健全性ステータス判定
│   ├── application/                  # Application 層（ユースケース・DTO・抽象ポート）
│   │   ├── __init__.py
│   │   ├── dto.py                    # 不変 DTO 契約（RawFileInput, AnalysisConfig, AnalysisResult, AnomalyAnalysisResult 等）
│   │   ├── ports.py                  # 抽象ポート（発電量・気象 CSV パーサー / 結合器 Protocol）
│   │   └── use_cases/
│   │       ├── __init__.py
│   │       └── analyze_solar_data.py # AnalyzeSolarDataUseCase（フロントとの単一境界）
│   ├── infrastructure/               # Infrastructure 層（汎用 CSV 検証・結合の具体実装）
│   │   ├── __init__.py
│   │   └── ingestion/                # 別 PJ 流用可能な汎用取り込みパッケージ
│   │       ├── __init__.py
│   │       ├── csv_parser.py             # 既存：発電量 CSV 検証（utf-8-sig・列/日時/数値・種別誤投入検知）
│   │       ├── time_series_merger.py     # 既存：発電量 CSV 結合（ファイル名昇順・重複後勝ち）
│   │       ├── weather_csv_parser.py     # 新規：気象庁 CSV 検証（cp932・6 行スキップ・欠損日除外・種別誤投入検知）
│   │       └── weather_series_merger.py  # 新規：気象 CSV 結合（ファイル名昇順・重複後勝ち・日付昇順）
│   └── presentation/                 # Presentation 層（NiceGUI UI・純粋表示変換）
│       ├── __init__.py
│       ├── state.py                  # DashboardState（@ui.page ローカル画面状態・2 タブ/詳細設定状態）
│       ├── presenters/               # NiceGUI 非依存の純粋表示変換（pytest 対象）
│       │   ├── __init__.py
│       │   ├── formatters.py             # 既存：月次数値・差（%）フォーマット、ヒートマップ色計算（±20% 飽和）
│       │   ├── chart_options.py          # 既存：月次比較・連続時系列・日次詳細 ECharts オプション構築
│       │   ├── anomaly_formatters.py     # 新規：日常語ラベル変換・状態バッジ・定量差・因果メモ生成
│       │   └── anomaly_chart_options.py  # 新規：全体俯瞰タイムライン・52 週詳細診断 ECharts オプション＋52 週スライス整形
│       ├── components/               # エリア単位の UI コンポーネント（@ui.refreshable）
│       │   ├── __init__.py
│       │   ├── styles.py                 # 共通カスタム CSS と配色定数
│       │   ├── upload_area.py            # エリア A（2 スロット読み込み・D&D・フォルダ選択・警告・設定ボタン）
│       │   ├── health_summary.py         # 新規：エリア B1（設備健全性サマリー）
│       │   ├── anomaly_event_list.py     # 新規：エリア B2（要確認の検知一覧）
│       │   ├── efficiency_timeline.py    # 新規：エリア C（週次発電効率 全体俯瞰タイムライン・ガイド・注記）
│       │   ├── anomaly_drilldown.py      # 新規：エリア D（検知区間の 52 週詳細診断）
│       │   ├── settings_drawer.py        # 新規：エリア F（裏の詳細設定ドロワー）
│       │   ├── monthly_comparison.py     # 既存：エリア E 内（基準レンジ図＋ヒートマップ表）
│       │   ├── continuous_chart.py       # 既存：エリア E 内（全期間連続時系列・直近 12 か月合計）
│       │   ├── daily_drilldown.py        # 既存：エリア E 内（日別推移・補助指標推移）
│       │   └── annual_table.py           # 既存：エリア E 内（年別数値・前年比テーブル）
│       └── pages/
│           ├── __init__.py
│           └── dashboard.py          # @ui.page('/') 2 タブ画面構成・イベント結線・run.io_bound 制御
├── tests/                            # 自動テスト（src/ の層構造をミラーリング）
│   ├── conftest.py                   # 共通フィクスチャ（人工発電量・気象 CSV 生成ヘルパ等）
│   ├── test_architecture_boundaries.py # AST 解析によるクリーンアーキテクチャ依存ルール自動検証
│   ├── domain/                       # Domain 層単体テスト（月次・物理モデル・季節調整・統計分布・SPC・イベント集約）
│   ├── application/                  # UseCase 単体テスト（両方投入・発電量のみ・一部除外・結合 0 件・設定変更等）
│   ├── infrastructure/               # 発電量／気象 CSV 検証・結合単体テスト（BOM・cp932・欠損・誤スロット等）
│   ├── presentation/                 # presenters/ 純粋関数単体テスト（月次系＋異常モニタリング系）
│   └── integration/                  # 実データ（存在時）または人工複数年 CSV による E2E 結合テスト
├── ux/                               # UX 5段階モデル成果物（既存＋_anomaly 版キャンバス・要件・IA・ワイヤー・モック）
├── pyproject.toml                    # プロジェクト設定・依存関係・ツール設定
├── uv.lock                           # 依存ロックファイル
└── README.md                         # リポジトリ概要
```

---

## 2. ディレクトリの役割

| ディレクトリ | 役割・ライフサイクル | 変更頻度 |
|:---|:---|:---|
| `app/` | Composition Root（具象クラスの生成・注入と `ui.run(...)` によるローカル起動のみを担当）。 | 低（起動設定・DI 構成変更時のみ） |
| `src/domain/` | 太陽光発電固有の純粋なビジネスルール・物理モデル・季節調整・SPC 異常検知ロジック。外部ライブラリ非依存。 | 中（ドメイン・検知仕様変更時） |
| `src/application/` | フロントエンドとバックエンドを繋ぐ単一ユースケース・不変 DTO・抽象ポート定義。 | 低〜中（入出力契約変更時） |
| `src/infrastructure/` | 汎用的な CSV 検証・パース・時系列結合の具体実装（発電量／気象）。別 PJ へディレクトリ単位で流用可能。 | 低（入力形式・結合戦略変更時） |
| `src/presentation/` | NiceGUI による画面状態・表示変換・UI コンポーネント（A〜F）。バックエンドロジックは持たない。 | 中（UI 改善・表示調整時） |
| `tests/` | `pytest` による自動テスト群。AST 依存テストおよび検証レポートからの委譲ケースを網羅する。 | 高（機能実装・不具合修正と同時） |
| `docs/` | プロジェクト全体の永続的仕様書（北極星）。基本設計が変わらない限り頻繁には更新しない。 | 低 |
| `.steering/` | 開発作業単位の一時ドキュメント（要求・設計・タスク）。作業完了後も履歴として保持する。 | 作業ごと |
| `ux/` / `notebook/` | 上流 UX 成果物および事前検証コード・レポート。本番コード（`src/`）からは `import` しない。 | 凍結（参照用） |
| `data/` | 開発者のローカル実データ CSV 置き場。個人情報・環境固有データのため Git 管理外とする。 | ユーザー管理 |
| `dummy_data/` | 動作確認用のサンプルデータ（Git 管理対象）。 | 低 |

---

## 3. ファイル配置ルール

1. **層境界と配置の一致（クリーンアーキテクチャ厳守）**
   - ファイルは必ず責務に対応する層（`domain` / `application` / `infrastructure` / `presentation`）に配置し、`docs/architecture.md` §1.2 の依存方向ルールに違反する `import` を禁止する（`tests/test_architecture_boundaries.py` で機械検証）。
   - `src/` 配下の本番コードから `notebook/` 配下のモジュールを直接 `import` してはならない（知見・コードは責務分割して `src/` へ移植する）。
2. **純粋関数と NiceGUI UI の分離**
   - `ui.echart` のオプション辞書構築、52 週スライス整形、日常語ラベル変換、数値・配色フォーマットなど、NiceGUI の UI インスタンスに依存しない処理は `src/presentation/components/` ではなく `src/presentation/presenters/` に配置し、`pytest` で直接テスト可能にする。
3. **汎用機能（別 PJ 流用単位）の独立配置**
   - 汎用 CSV 検証・結合コードは `src/infrastructure/ingestion/` に閉じ込め、ドメイン固有の物理・統計ロジックを持ち込まない。スキーマ（列名・文字コード・スキップ行数等）は設定オブジェクト経由で注入する。
4. **テストの配置規則**
   - `tests/` 配下は `src/` のパッケージ構造をミラーリングし、テストファイル名は `test_<対象モジュール名>.py` とする。
   - `data/` 配下のローカル実データが存在しない環境（CI 等）でも `tests/` の単体テストがすべて通るよう、テストデータは `tests/conftest.py` 等でインメモリ生成する（実データ依存テストがある場合は `data/` 不在時に自動スキップする）。
5. **図表・画像ファイルの配置**
   - 永続的ドキュメントの図表は `docs/*.md` 内へ Mermaid 記法で直接記載し、独立した `diagrams/` フォルダは作成しない。画像がどうしても必要な場合のみ `docs/images/` を使用する。
6. **ステアリングディレクトリ命名**
   - 作業単位のドキュメントは `.steering/[YYYYMMDD]-[開発タイトル]/` に配置し、`requirements.md` / `design.md` / `tasklist.md` の 3 ファイルで構成する。
