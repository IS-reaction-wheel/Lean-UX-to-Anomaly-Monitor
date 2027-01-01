# 異常検知機能追加 タスクリスト（tasklist.md）

> **作業単位**：`.steering/20270101-add-anomaly-detection/`  
> **進め方**：ボトムアップ実装・層別テストの原則に従い、各フェーズ完了ごとに品質ゲート 4 コマンド（`ruff check` / `ruff format --check` / `mypy` / `pytest`）を通過させてから次フェーズへ進む。

---

## Phase 0：AST 依存テスト補強・現状ベースライン確認

- [x] **T0-1**：`tests/test_architecture_boundaries.py` に `scipy` / `numpy` / `statsmodels` の禁止 `import` 検証（`domain`, `application`, `presentation`）を追加する
- [x] **T0-2**：既存テストおよび品質ゲート 4 コマンドを実行し、ベースラインがエラー 0 件であることを確認する

---

## Phase 1：Domain 層（標準ライブラリのみ・外部依存ゼロ）

- [x] **T1-1**：`src/domain/models.py` に気象・物理モデル・SPC 用の不変値オブジェクト（`DailyWeatherRecord`, `DailyPowerRecord`, `JoinedDailyRecord`, `WeeklyEfficiencyRecord`, `PhysicalModelParams`, `SpcParams`）を追加する
- [x] **T1-2**：`src/domain/services/weather_normalizer.py` を実装する（完全日抽出、内部結合、Spencer＋FAO-56、近藤式、Erbs＋Liu–Jordan、JIS C 8907、完全 7 日間週次効率算出）
- [x] **T1-3**：`src/domain/services/seasonal_adjuster.py` を実装する（Phase I 固定調和回帰 $`K=2`$、5×5 ガウス消去法、365 日グリッド年平均 0 中心化、乗法季節調整）
- [x] **T1-4**：`src/domain/services/stat_distributions.py` を実装する（標準ライブラリ `math` による $`t`$ 分布 CDF/逆 CDF・標準正規逆 CDF・$`F_{1,\nu}`$ 臨界値・SS-EWMA 静的限界値・SMC 事前較正 CPD 限界値テーブル＋カスタム近似）
- [x] **T1-5**：`src/domain/services/spc_detector.py` を実装する（Welford 逐次更新、`detect_sequential_t2` 母数保護 1 点除外、`detect_ss_ewma_mean`、`detect_sliding_cpd_mean`、`run_spc_detection`）
- [x] **T1-6**：`src/domain/services/event_aggregator.py` を実装する（ギャップ 2 週以内集約、CPD $`\hat{\tau}`$ 差 2 週以内統合、期間差分 kWh/pt 集計、直近 4 週基準 3 段階健全性ステータス判定）
- [x] **T1-7**：`tests/domain/` に新規単体テストを追加する（物理モデル 5 境界ケース、完全週判定、季節調整の異常保存性 100%、統計分布精度、逐次 $`T^2`$ 母数保護、SS-EWMA / CPD 検知・$`\hat{\tau}`$ 推定、イベント集約・健全性ステータス）
- [x] **T1-8**：**【Phase 1 品質ゲート】** `ruff check` / `ruff format --check` / `mypy` / `pytest` を実行し全通過を確認する

---

## Phase 2：Application 層（DTO・Ports・UseCase 拡張）

- [x] **T2-1**：`src/application/dto.py` に `AnalysisConfig`, `WeatherPeriodMeta`, `HealthSummary`, `WeeklyEfficiencyPoint`, `AnomalyEvent`, `AnomalyAnalysisResult` を追加し、`AnalysisResult` を後方互換で拡張する
- [x] **T2-2**：`src/application/ports.py` に `WeatherCsvSchemaConfig`, `ParsedWeatherFileData`, `WeatherCsvParserPort`, `WeatherSeriesMergerPort` を追加する
- [x] **T2-3**：`src/application/use_cases/analyze_solar_data.py` を拡張する（発電量のみ投入時の既存動作維持、気象投入時の検証・結合・異常検知パイプライン実行、日付結合 0 件／Phase I 不足ハンドリング、カスタム `AnalysisConfig` 再計算）
- [x] **T2-4**：`tests/application/test_analyze_solar_data.py` に異常検知パイプライン・発電量のみ・気象一部除外・日付結合 0 件・Phase I 不足・カスタム設定の単体テストを追加する
- [x] **T2-5**：**【Phase 2 品質ゲート】** `ruff check` / `ruff format --check` / `mypy` / `pytest` を実行し全通過を確認する

---

## Phase 3：Infrastructure 層（気象 CSV 検証・結合）

- [x] **T3-1**：`src/infrastructure/ingestion/weather_csv_parser.py` を実装する（`cp932`、先頭 6 行スキップ、必須列検証、片側 NaN 含む欠損行除外、発電量 CSV 誤投入検知）
- [x] **T3-2**：`src/infrastructure/ingestion/weather_series_merger.py` を実装する（ファイル名昇順・同一日付後勝ち・日付昇順整列）
- [x] **T3-3**：`src/infrastructure/ingestion/csv_parser.py` に気象 CSV 誤投入時のスロット種別不一致検知を補強する
- [x] **T3-4**：`tests/conftest.py`（人工気象 CSV 生成ヘルパ）および `tests/infrastructure/test_weather_ingestion.py`（`cp932`・6 行スキップ・片側 NaN 除外・重複後勝ち・誤スロット投入テスト）を追加する
- [x] **T3-5**：**【Phase 3 品質ゲート】** `ruff check` / `ruff format --check` / `mypy` / `pytest` を実行し全通過を確認する

---

## Phase 4：Presentation 層 純粋関数（`presenters/`・`state.py`）

- [x] **T4-1**：`src/presentation/state.py` の `DashboardState` を拡張する（2 スロットファイル保持、`AnalysisConfig`、2 タブ・選択イベント・表示フィルタ・詳細設定開閉状態）
- [x] **T4-2**：`src/presentation/presenters/anomaly_formatters.py` を実装する（日常語ラベル変換・状態バッジ・定量差フォーマット・因果メモ・統計補足文言）
- [x] **T4-3**：`src/presentation/presenters/anomaly_chart_options.py` を実装する（52 週スライス横軸計算＋端クリップ、C 全体俯瞰タイムライン＋密着 3 種別イベント帯 ECharts オプション、D 52 週詳細診断 ECharts オプション）
- [x] **T4-4**：`tests/presentation/test_anomaly_presenters.py` を追加する（日常語ラベル、52 週スライス境界クリップ、CPD 2 水準 vs SS-EWMA/$`T^2`$ 逐次基準線、フィルタ ON/OFF 反映）
- [x] **T4-5**：**【Phase 4 品質ゲート】** `ruff check` / `ruff format --check` / `mypy` / `pytest` を実行し全通過を確認する

---

## Phase 5：Presentation 層 UI コンポーネント・統合（Composition Root）

- [x] **T5-1**：`src/presentation/components/styles.py` を拡張し、異常モニタリング向け補助スタイル・カラー定数を追加する
- [x] **T5-2**：`src/presentation/components/upload_area.py` を 2 スロット構成（①発電量 CSV／②気象 CSV、各 D&D・ファイル・フォルダ選択、詳細設定ボタン、カスタム設定バッジ、使い方案内、一部除外の常時警告バナー）へ拡張する
- [x] **T5-3**：新規コンポーネントを実装する
  - `src/presentation/components/health_summary.py`（エリア B1）
  - `src/presentation/components/anomaly_event_list.py`（エリア B2）
  - `src/presentation/components/efficiency_timeline.py`（エリア C：表示切替・凡例・チャート・注意書き・除外注記・読み方ガイド）
  - `src/presentation/components/anomaly_drilldown.py`（エリア D：52 週ズーム・定量影響カード・因果メモ・前後イベント移動）
  - `src/presentation/components/settings_drawer.py`（エリア F：設備定数・Phase I・SPC パラメータ・リセット・適用再計算）
- [x] **T5-4**：`src/presentation/pages/dashboard.py` を 2 タブ構成（異常モニタリング／月次経年比較）・2 スロット投入・発電量のみ自動フォールバック・詳細設定再計算・イベント選択フィルタ自動同期へ拡張する
- [x] **T5-5**：`app/main.py` の `create_use_case()` に `PandasWeatherCsvParser` と `LastWinsWeatherSeriesMerger` の DI を追加する

---

## Phase 6：E2E 統合テスト・最終品質ゲート・実機確認準備

- [x] **T6-1**：`tests/integration/test_analyze_e2e.py` に発電量×気象 CSV 併用 E2E テスト（人工複数年データおよびローカル実データ存在時の整合確認：完全日 3,001 日・完全週 427 週・逐次 $`T^2`$ 除外 5 点等）を追加する
- [x] **T6-2**：**【最終品質ゲート】** 以下 4 コマンドすべてエラー 0 件を確認する
  - `uv run ruff check src tests app`
  - `uv run ruff format --check src tests app`
  - `uv run mypy src tests app`
  - `uv run pytest`
- [x] **T6-3**：ローカル起動手順およびブラウザ実機確認チェックリスト（2 スロット D&D・フォルダ選択・発電量のみ挙動・2 タブ切替・52 週詳細診断・詳細設定再計算・タブ独立性・リロード初期化）をユーザーへ提示する
