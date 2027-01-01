# 異常検知機能追加 設計書（design.md）

> **作業単位**：`.steering/20270101-add-anomaly-detection/`  
> **参照正本**：`docs/functional-design.md`、`docs/architecture.md`、`docs/repository-structure.md`、`docs/development-guidelines.md`、`docs/glossary.md`

---

## 1. 実装アプローチ（ボトムアップ・層別テスト）

依存方向（外側 → 内側）に従い、**内側の層からボトムアップ**で実装し、**各層ごとに単体テスト＋品質ゲート 4 コマンド（`ruff check` / `ruff format --check` / `mypy` / `pytest`）を通過させてから次の層へ進む**。

1. **AST 依存テスト補強（`tests/test_architecture_boundaries.py`）**：`domain` / `application` / `presentation` への `scipy`, `numpy`, `statsmodels` 禁止ルールを先行追加。
2. **Domain 層（`src/domain/`）**：標準ライブラリのみで値オブジェクト拡張と新規 5 サービス（物理モデル・季節調整・統計分布＆SMC テーブル・SPC 3 手法・イベント集約）を実装し、合成入力・境界ケース単体テストを全通過させる。
3. **Application 層（`src/application/`）**：`AnalysisConfig`・`AnomalyAnalysisResult` 等の不変 DTO 追加、気象用ポート（`Protocol`）追加、`AnalyzeSolarDataUseCase` 拡張を行い、モックポートによる単体テストを全通過させる。
4. **Infrastructure 層（`src/infrastructure/ingestion/`）**：`PandasWeatherCsvParser`（`cp932`・6 行スキップ・片側 NaN 除外・誤スロット検知）と `LastWinsWeatherSeriesMerger`（ファイル名昇順＋後勝ち）を追加し、既存 `PandasCsvParser` へも気象 CSV 誤投入検知を補強して単体テストを全通過させる。
5. **Presentation 層（`src/presentation/`）**：
   - まず NiceGUI 非依存の `presenters/`（`anomaly_formatters.py`, `anomaly_chart_options.py`）と `state.py` を実装・単体テスト通過。
   - 次に `components/`（`upload_area.py` の 2 スロット化、新規 `health_summary.py`, `anomaly_event_list.py`, `efficiency_timeline.py`, `anomaly_drilldown.py`, `settings_drawer.py`）と `pages/dashboard.py`（2 タブ構成・詳細設定再計算）を実装する。
6. **Composition Root（`app/main.py`）＆ 統合テスト（`tests/integration/`）**：DI 組み立てを更新し、人工データおよびローカル実データ（存在時）による E2E 統合テスト・品質ゲート 4 コマンドをすべて通過させる。

---

## 2. コンポーネント・モジュール詳細設計

### 2.1 Domain 層（`src/domain/` — Python 標準ライブラリのみ）

| モジュール | 区分 | 主な型・関数 | 責務 |
|:---|:---|:---|:---|
| `models.py` | 拡張 | `DailyWeatherRecord(date, mean_temp_c, sunshine_hours)`, `DailyPowerRecord(date, kwh)`, `JoinedDailyRecord(...)`, `WeeklyEfficiencyRecord(...)`, `PhysicalModelParams`, `SpcParams` | 既存 `HourlyRecord` に加え、物理モデル・季節調整・SPC 間で受け渡す不変値オブジェクト（`frozen=True`）を定義。 |
| `services/weather_normalizer.py` | 新規 | `extract_complete_daily_power(records)`, `compute_daily_theoretical_kwh(day, mean_temp_c, sunshine_hours, params)`, `build_weekly_efficiency_series(hourly_records, weather_records, params)` | 完全日（24 時間一致）×有効気象日の内部結合 → Spencer＋FAO-56（$`H_0, N_0`$, $`s`$ クランプ）→ 近藤式（$`H`$）→ Erbs＋Liu–Jordan（$`H_T`$）→ JIS C 8907（$`\hat{E}_t`$）→ 月曜起算の完全 7 日間（代表日＝木曜）で週次効率 $`Y_w = E_w / \hat{E}_w`$ を算出。除外日数・不完全週数も返却。 |
| `services/seasonal_adjuster.py` | 新規 | `HarmonicSeasonalModel`, `fit_harmonic_seasonal_model(weekly, phase1_start_year, phase1_end_year)`, `apply_multiplicative_seasonal_adjustment(weekly, model)` | Phase I 完全週の $`\log Y_w`$ に対し 5×5 正規方程式（ガウス消去法）で $`K=2`$ 調和回帰を学習。365 日グリッド上で年平均 0 中心化した $`S_{\log}(t)`$ から季節指数 $`I(t_w)`$ と $`Y_w^{\mathrm{sa,mult}} = Y_w / I(t_w)`$ を算出。Phase I 不足時（10 週未満等）は `None` を返す。 |
| `services/stat_distributions.py` | 新規 | `student_t_cdf(t, df)`, `student_t_ppf(p, df)`, `norm_ppf(p)`, `f_critical_1_df(alpha, df)`, `get_ewma_limit(ewma_lambda, alpha)`, `get_cpd_limits(window_weeks, alpha)` | 標準ライブラリ `math` のみで正則化不完全ベータ関数（Lentz 連分数展開）・逆 CDF（二分法／Acklam 近似）を実装。SS-EWMA 静的限界値および CPD 動的限界値 $`h_n`$（既定 $`W=52`$・代表プリセット $`W=104`$ の SMC 事前較正固定テーブル＋カスタム時 Qiu 近似式）を提供。 |
| `services/spc_detector.py` | 新規 | `WeeklySpcPoint`, `detect_sequential_t2(...)`, `detect_ss_ewma_mean(...)`, `detect_sliding_cpd_mean(...)`, `run_spc_detection(weekly_sa, params)` | 3 手法を独立関数として実装し、`run_spc_detection` で母数保護パイプラインを連携実行。①逐次 $`T^2`$（$`i \ge 10`$、確定アラート 1 点除外マスク生成）→ ②SS-EWMA 平均（除外点を母数・統計量更新から除外）→ ③52 週窓 CPD 平均（除外点を除いた有効系列上で $`m_0=9`$ の 2 標本 $`t`$ 最大値・$`\hat{\tau}`$・前後 2 水準平均を算出）。季節復元基準線・期待発電量も同時算出。 |
| `services/event_aggregator.py` | 新規 | `AggregatedAnomalyEvent`, `HealthSummaryInfo`, `aggregate_anomaly_events(spc_points)`, `evaluate_health_summary(spc_points, events, phase1_label)` | 手法・レベル・方向ごとにギャップ 2 週以内の発報週を集約し、CPD はさらに同一方向かつ $`\hat{\tau}`$ 差 2 週以内のイベントを統合。各イベントの期間合計差分（kWh）・効率差（pt）と、直近 4 週基準の 3 段階健全性ステータスを算出。 |

### 2.2 Application 層（`src/application/` — Domain 層＋標準ライブラリのみ）

| モジュール | 区分 | 主な型・メソッド | 責務 |
|:---|:---|:---|:---|
| `dto.py` | 拡張 | `AnalysisConfig`, `WeatherPeriodMeta`, `HealthSummary`, `WeeklyEfficiencyPoint`, `AnomalyEvent`, `AnomalyAnalysisResult`（既存 `AnalysisResult` へデフォルト値付きで `weather_files`, `weather_meta`, `anomaly` を追加） | `docs/functional-design.md` §3.2 準拠の不変 DTO 契約。既存フィールド・コンストラクタ呼び出しとの後方互換性を維持。 |
| `ports.py` | 拡張 | `WeatherCsvSchemaConfig`, `ParsedWeatherFileData`, `WeatherCsvParserPort(Protocol)`, `WeatherSeriesMergerPort(Protocol)` | 気象庁 CSV 検証・結合の抽象ポート定義。 |
| `use_cases/analyze_solar_data.py` | 拡張 | `AnalyzeSolarDataUseCase(parser, merger, weather_parser=None, weather_merger=None).execute(raw_files, *, weather_files=(), config=None, top_n_days=5)` | 既存月次集計を実行しつつ、`weather_files` が渡された場合は気象検証・結合 → 物理モデル → 季節調整 → SPC 異常検知 → イベント集約を実行し `AnomalyAnalysisResult` を構築。気象ファイル一部除外も全体 `status="partial"` に反映。気象未投入時は `anomaly=None`。 |

### 2.3 Infrastructure 層（`src/infrastructure/ingestion/` — 汎用・別 PJ 流用単位）

| モジュール | 区分 | 主なクラス | 責務 |
|:---|:---|:---|:---|
| `csv_parser.py` | 軽微拡張 | `PandasCsvParser` | 既存検証に加え、気象庁 CSV（`cp932` で先頭に「ダウンロードした時刻」や `年月日` 等を含むファイル）が発電量スロットへ誤投入された場合に「スロット種別不一致」の明確な `cause`/`fix` を返す。 |
| `weather_csv_parser.py` | 新規 | `PandasWeatherCsvParser`（`WeatherCsvParserPort` 実装） | 拡張子 `.csv` チェック、`cp932` デコード、発電量 CSV 誤投入検知、先頭 6 行スキップ後のデータ検証、必須列（`年月日`, `平均気温(℃)`, `日照時間(時間)`）チェック、片側列のみ NaN を含む欠損行の除外と除外日数カウント。 |
| `weather_series_merger.py` | 新規 | `LastWinsWeatherSeriesMerger`（`WeatherSeriesMergerPort` 実装） | 正常な気象ファイル群をファイル名昇順で結合し、同一日付重複を後勝ち（`keep="last"`）で排除・日付昇順整列した `list[DailyWeatherRecord]` を返す。 |

### 2.4 Presentation 層（`src/presentation/` — NiceGUI + 純粋表示変換）

| モジュール | 区分 | 主な要素 | 責務 |
|:---|:---|:---|:---|
| `state.py` | 拡張 | `DashboardState` | 2 スロット投入ファイル保持（`power_files`, `weather_files`）、`config: AnalysisConfig`、`active_view`（`"anomaly" \| "monthly"`）、`selected_event_id`、`efficiency_mode`、`drilldown_efficiency_mode`、`show_upper_events`、`show_warn_level`、`event_list_filter`、`enabled_methods`、`settings_open` を追加。 |
| `presenters/anomaly_formatters.py` | 新規 | `method_display_label`, `method_tech_name`, `event_status_label`, `health_state_badge`, `format_efficiency_pct`, `format_diff_pt`, `format_diff_kwh`, `build_event_causal_memo` | 日常語ラベル変換（`単発の突発値`／`長期傾向のずれ`／`直近 1 年の水準変化`）、状態バッジ、定量差フォーマット、因果メモ・統計補足文言生成（NiceGUI 非依存・`pytest` 対象）。 |
| `presenters/anomaly_chart_options.py` | 新規 | `slice_drilldown_window(weekly, event, window_weeks=52)`, `build_timeline_options(...)`, `build_drilldown_options(...)` | C 全体俯瞰タイムライン（週次発電効率＋季節基準線＋密着 3 種別イベント帯）および D 52 週詳細診断グラフ（CPD 2 水準段差線 vs SS-EWMA/$`T^2`$ 逐次基準線、Y 軸上限自動スケール、実発電量重ね、除外突発値・継続帯）の ECharts オプション構築（NiceGUI 非依存・`pytest` 対象）。 |
| `components/upload_area.py` | 拡張 | `render_upload_area(...)` | 2 スロット読み込み口（①発電量 CSV／②気象データ CSV：各独立 `ui.upload`＋D&D＋`webkitdirectory` フォルダ選択）、Empty 大型枠＋使い方案内、Ready コンパクトバー（件数・期間・使い方ボタン・詳細設定ボタン・カスタム設定バッジ）、一部除外の閉じられない警告バナー。 |
| `components/health_summary.py` | 新規 | `render_health_summary(...)` | エリア B1：健全性ステータスバッジ（直近 4 週基準 3 段階）、対象期間・完全週数・Phase I、最新週効率と基準差、効率低下確定件数（3 種別内訳）。 |
| `components/anomaly_event_list.py` | 新規 | `render_anomaly_event_list(...)` | エリア B2：時間順（新しい順）イベントリスト、低下のみ／すべて切替、選択ハイライト。 |
| `components/efficiency_timeline.py` | 新規 | `render_efficiency_timeline(...)` | エリア C：表示切替バー（未調整／季節調整後、上振れ ON/OFF、注意 ON/OFF、3 種別フィルタ）、色凡例、`ui.echart`、判断上の注意書き、除外データ注記（折りたたみ）、読み方ガイド（展開式）。 |
| `components/anomaly_drilldown.py` | 新規 | `render_anomaly_drilldown(...)` | エリア D：選択イベントヘッダー（前後移動・閉じる）、52 週ズーム `ui.echart`（既定季節調整後／未調整切替）、定量影響カード（計算定義折りたたみ）、因果メモ（統計的根拠折りたたみ）。 |
| `components/settings_drawer.py` | 新規 | `render_settings_drawer(...)` | エリア F：右ドロワー（設備定数・Phase I・SPC パラメータ入力、［既定値に戻す］・［適用して再計算］ボタン）。 |
| `pages/dashboard.py` | 拡張 | `register_dashboard_page(use_case)` | 2 タブ構成（異常モニタリング／月次経年比較）、2 スロット投入ハンドラ、発電量のみ投入時のタブ 2 自動選択＋タブ 1 気象案内、詳細設定再計算、イベント選択時のフィルタ自動同期、`client.is_deleted` ガード。 |

### 2.5 Composition Root（`app/main.py`）
- `create_use_case()` で `PandasWeatherCsvParser(WeatherCsvSchemaConfig())` と `LastWinsWeatherSeriesMerger()` を追加生成して `AnalyzeSolarDataUseCase` へ注入する。

---

## 3. データ構造の変更と後方互換性

- `AnalysisResult` の新規フィールド（`weather_files`, `weather_meta`, `anomaly`）にはデフォルト値（`field(default_factory=list)` / `None`）を設定し、既存の単体テストや呼び出し元を破壊しない。
- `AnalyzeSolarDataUseCase.__init__` の `weather_parser` / `weather_merger` および `execute` の `weather_files` / `config` もオプショナル引数とし、既存テストの互換性を維持する。

---

## 4. 影響範囲の分析

| 区分 | 対象パス | 影響内容 |
|:---|:---|:---|
| 新規作成 | `src/domain/services/{weather_normalizer,seasonal_adjuster,stat_distributions,spc_detector,event_aggregator}.py`<br>`src/infrastructure/ingestion/{weather_csv_parser,weather_series_merger}.py`<br>`src/presentation/presenters/{anomaly_formatters,anomaly_chart_options}.py`<br>`src/presentation/components/{health_summary,anomaly_event_list,efficiency_timeline,anomaly_drilldown,settings_drawer}.py`<br>対応する `tests/` 単体・結合テスト | 異常検知機能のバックエンド・フロントエンドおよびテストを新規追加 |
| 拡張・修正 | `src/domain/models.py`, `src/application/{dto,ports}.py`, `src/application/use_cases/analyze_solar_data.py`, `src/infrastructure/ingestion/csv_parser.py`, `src/presentation/{state.py,components/styles.py,components/upload_area.py,pages/dashboard.py}`, `app/main.py`, `tests/test_architecture_boundaries.py`, `tests/conftest.py`, `tests/integration/test_analyze_e2e.py` | 既存ベース機能の後方互換を維持しつつ異常検知機能・2 スロット・2 タブ・DI・AST テストを統合 |
| 変更なし | `src/domain/services/{monthly_aggregator,baseline_calculator,continuous_calculator,daily_calculator,annual_calculator}.py`, `src/presentation/components/{monthly_comparison,continuous_chart,daily_drilldown,annual_table}.py`, `pyproject.toml`, `notebook/`, `ux/`, `data/` | 既存の月次比較ドメイン・UI コンポーネントはそのまま継承し、不要な変更を加えない |
