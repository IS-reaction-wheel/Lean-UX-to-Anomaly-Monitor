# 異常検知機能追加 要求定義書（requirements.md）

> **作業単位**：`.steering/20270101-add-anomaly-detection/`  
> **参照正本**：`docs/product-requirements.md`、`docs/functional-design.md`、`docs/architecture.md`、`docs/repository-structure.md`、`docs/development-guidelines.md`、`docs/glossary.md`

---

## 1. 今回の作業の目的・スコープ

更新済みの永続的ドキュメント（`docs/`）および事前検証成果物（`notebook/weather_normalization_validation.ipynb`・`seasonal_adjustment_validation.ipynb`・`spc_anomaly_detection_validation.ipynb`・`anomaly_detection_overview.ipynb`・`ux/design-mock_anomaly.html`）に基づき、既存の太陽光発電データ可視化アプリへ **SPC ベースの異常検知機能（天候補正・季節調整・異常検知 3 手法・異常モニタリング UI・52 週詳細診断・裏の詳細設定パネル）** をクリーンアーキテクチャの責務分離を維持したまま追加実装する。

### 実装対象範囲
1. **クリーンアーキテクチャ 4 層（`src/`）と Composition Root（`app/main.py`）の拡張**
   - `Domain` 層（標準ライブラリのみ・外部依存ゼロ）：
     - ドメイン値オブジェクト拡張（`DailyWeatherRecord`, `DailyPowerRecord`, `JoinedDailyRecord`, `WeeklyEfficiencyRecord` 等）。
     - 物理モデル・週次発電効率算出（`weather_normalizer.py`：Spencer＋FAO-56、近藤式、Erbs＋Liu–Jordan、JIS C 8907、内部結合後の完全 7 日間判定）。
     - 季節調整（`seasonal_adjuster.py`：Phase I 固定の調和回帰 $`K=2`$、5×5 正規方程式、365 日グリッド年平均 0 中心化、乗法季節調整）。
     - 統計分布・SMC 事前較正テーブル（`stat_distributions.py`：標準ライブラリ `math` による $`t`$ 分布 CDF/逆 CDF・標準正規逆 CDF・CPD 動的限界値テーブル）。
     - SPC 異常検知 3 手法（`spc_detector.py`：逐次 $`T^2`$ 母数保護・SS-EWMA 平均・52 週窓 CPD 平均）。
     - イベント集約・健全性判定（`event_aggregator.py`：ギャップ 2 週集約、CPD $`\hat{\tau}`$ 差 2 週統合、直近 4 週基準 3 段階ステータス）。
   - `Application` 層：
     - DTO 拡張（`AnalysisConfig`, `WeatherPeriodMeta`, `AnomalyAnalysisResult`, `HealthSummary`, `WeeklyEfficiencyPoint`, `AnomalyEvent`、既存 `AnalysisResult` 後方互換維持）。
     - 抽象ポート拡張（`WeatherCsvParserPort`, `WeatherSeriesMergerPort`）。
     - `AnalyzeSolarDataUseCase` 拡張（発電量のみ投入時の既存月次フォールバック＋気象投入時の異常検知パイプライン実行・カスタム設定再計算）。
   - `Infrastructure` 層：
     - 気象庁 CSV パーサー（`weather_csv_parser.py`：`cp932`・先頭 6 行スキップ・片側 NaN 除外・誤スロット投入検知）と結合器（`weather_series_merger.py`：ファイル名昇順・後勝ち）。
     - 既存発電量 CSV パーサーへの気象 CSV 誤投入検知の補強。
   - `Presentation` 層：
     - `DashboardState` 拡張（2 スロットファイル保持、`AnalysisConfig`、2 タブ状態、異常モニタリング選択・フィルタ状態、詳細設定開閉）。
     - 純粋表示変換（`anomaly_formatters.py`, `anomaly_chart_options.py`：日常語ラベル変換・状態バッジ・因果メモ・全体俯瞰タイムライン＋3 種別イベント帯・52 週詳細診断グラフ＋横軸クリップ）。
     - UI コンポーネント（`upload_area.py` の 2 スロット化、新規 `health_summary.py`・`anomaly_event_list.py`・`efficiency_timeline.py`・`anomaly_drilldown.py`・`settings_drawer.py`、2 タブ構成 `dashboard.py`）。
   - `app/main.py`：気象 CSV パーサー・結合器の DI 追加。
2. **自動テスト一式（`tests/`）の拡張**
   - 既存テスト全件の維持・通過に加え、`docs/development-guidelines.md` §4.2 (b) の委譲テストケース（物理モデル境界・季節調整異常保存性・統計分布精度・SPC 母数保護・イベント集約・気象 CSV・ユースケース・Presenter・E2E）および AST 依存テスト（`test_architecture_boundaries.py` の `scipy`/`numpy`/`statsmodels` 禁止ルール補強）を実装する。

### 対象外（スコープ外）
- `docs/product-requirements.md` §6.3 に記載されたスコープ外項目（分散監視、DB 永続化、外部 API 自動取得、消費/売電/買電集計、スマホ/タブレット向けレスポンシブ対応等）。
- `notebook/`・`ux/` の既存ファイルの変更。
- PyInstaller による `.exe` ビルドの更新（本作業では開発環境での実装・テスト・ローカル起動確認までとし、パッケージングは必要に応じて別作業とする）。

---

## 2. 対象ユーザーストーリー・機能要件

- **ユーザーストーリー**：`US-1` 〜 `US-7`（`docs/product-requirements.md` §4）
- **機能要件**：`FR-1` 〜 `FR-15`（既存月次比較の維持＋異常検知 Must/Should 要件すべて）
- **コンテンツ要件**：`CR-1` 〜 `CR-13`（日常語ラベル＋専門用語の段階開示、判断上の注意書き、除外データ注記、エラー原因／対処を含む）

---

## 3. 受け入れ条件

1. **機能受け入れ条件**：`docs/product-requirements.md` §7 の `AC-1` 〜 `AC-7` をすべて満たすこと。
2. **既存機能の非破壊**：既存ベース機能（月次経年比較・日次ドリルダウン・年別数値）および既存の単体・統合テストが引き続きすべて正常動作すること。
3. **自動品質ゲートの全通過**：ボトムアップ実装の各層完了時および最終完了時に、以下 4 コマンドがすべてエラー 0 件で完了すること。
   - `uv run ruff check src tests app`
   - `uv run ruff format --check src tests app`
   - `uv run mypy src tests app`
   - `uv run pytest`
4. **実データ非依存テスト＋実データ整合検証**：`data/` が存在しない環境でも単体テストが全件成功し、ローカルに `data/power_generation/`・`data/weather_yokohama/` が存在する場合は実データ E2E テストで検証レポートと整合する結果（完全日 3,001 日、完全週 427 週、逐次 $`T^2`$ 除外 5 点等）を確認すること。
5. **ローカル実機確認準備**：`uv run python app/main.py` で正常起動し、Microsoft Edge 上で実機確認チェックリストを実施できる状態であること。

---

## 4. 制約事項

- `docs/architecture.md` §1.2 の依存方向ルール（外側 → 内側、`domain` の外部依存ゼロ、`presentation` での `pandas`/`infrastructure` 禁止）を厳守し、AST テストで機械検証すること。
- `pyproject.toml` の本番依存（`nicegui`, `pandas`）のみを使用し、`src/` から `scipy`/`statsmodels` 等へ依存しないこと。新たなライブラリの無断追加は行わない。
- `notebook/` 配下からの直接 `import` は禁止し、検証済みロジックは責務分離したうえで `src/` へ移植すること。
- Git の書き込み操作（`commit` 等）は自動実行しないこと。
