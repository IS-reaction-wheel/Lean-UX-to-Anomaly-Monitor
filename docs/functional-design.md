# 機能設計書（Functional Design）

> **ドキュメントの位置づけ（SSOT）**  
> 本書は、本アプリケーション（Anomaly Monitor）の「**システム構成・機能アーキテクチャ・データモデル（DTO 契約）・コアロジック仕様・コンポーネント設計・画面状態遷移・ユースケース／将来 API 境界**」を定義する正本（Single Source of Truth）である。  
> 要求・受け入れ条件は `docs/product-requirements.md`、技術スタック・クリーンアーキテクチャの依存ルール詳細は `docs/architecture.md`、ファイル配置は `docs/repository-structure.md` を参照すること。

---

## 1. システム構成図

本アプリケーションはローカル PC 上で単一の Python プロセス（NiceGUI / FastAPI / uvicorn）として動作し、データベースや外部 API を持たないステートレス構成である。  
**フロントエンド（Presentation 層）とバックエンド（Application / Domain / Infrastructure 層）は明確な DTO 契約とユースケース境界で疎結合に分離**する。

```mermaid
flowchart LR
    subgraph Browser["ブラウザ（Microsoft Edge / PC）"]
        UI_View["Vue 3 + Quasar + Tailwind CSS\nApache ECharts"]
    end

    subgraph Process["ローカル Python プロセス（NiceGUI / FastAPI / uvicorn）"]
        subgraph Frontend["Presentation 層（NiceGUI UI）"]
            Page["@ui.page('/')\nDashboardState（タブ独立）"]
            Comp["UI コンポーネント\n（A:読込 / B1-D:異常監視 / E:月次比較 / F:詳細設定）"]
            Presenter["純粋表示変換\n（ECharts オプション・色計算・詳細診断変換）"]
        end

        subgraph Boundary["ユースケース境界（DTO 契約のみ）"]
            UC["AnalyzeSolarDataUseCase\n（run.io_bound で非同期実行）"]
        end

        subgraph Backend["バックエンド（汎用 I/O + 固有ドメイン）"]
            Ingest["汎用 CSV 検証・結合\n（発電量 CSV / 気象 CSV）"]
            MonthlyDomain["既存：月次比較ドメイン\n（月次・基準・12M・日次・年別）"]
            WeatherDomain["新規：物理モデル・季節調整ドメイン\n（理論発電量・週次効率・調和回帰 K=2）"]
            SpcDomain["新規：SPC 異常検知ドメイン\n（逐次 T²・SS-EWMA・52週 CPD・イベント集約）"]
        end
    end

    UI_View <-->|"WebSocket (イベント / 差分更新)"| Page
    UI_View -->|"HTTP POST multipart (発電量/気象 CSV)"| Page
    Page --> Comp
    Comp --> Presenter
    Page -->|"power_files, weather_files, AnalysisConfig"| UC
    UC -->|"AnalysisResult (不変DTO)"| Page
    UC --> Ingest
    UC --> MonthlyDomain
    UC --> WeatherDomain
    UC --> SpcDomain
```

---

## 2. 機能ごとのアーキテクチャ

### 2.1 汎用領域と固有領域の分離
`ux/information-architecture_anomaly.md` §2（OOUI）に基づき、バックエンド機能を「**汎用データ取り込み領域**」と「**3 つの固有ドメイン領域**」に明確に分離する。

| 機能領域 | 責務 | 発電量・SPC ドメイン知識 | 流用元・方針 |
|:---|:---|:---|:---|
| **① 汎用 CSV 取り込み・結合**（FR-1〜3） | 発電量 CSV（`utf-8-sig`）および気象 CSV（`cp932`, 6 行スキップ）の拡張子・サイズ・文字コード・必須列・日時・数値検証、ファイル名昇順ソート、後勝ち重複排除・昇順整列 | **持たない**（パーサー・結合ルールはポート／戦略で分離） | 既存 `src/infrastructure/ingestion/` を拡張し、気象 CSV パーサー・結合器を独立追加 |
| **② 既存：月次比較ドメイン**（FR-4〜6） | 結合済み 1 時間値からの月次集計・完全月判定・同月基準レンジ・±20% 基準差・連続時系列・直近 12 か月合計・日次集計・完全日判定・上位 5 日平均・年別数値・前年比 | **持つ**（UI・I/O に非依存） | 既存 `src/domain/services/` をそのまま継承 |
| **③ 新規：物理モデル・季節調整ドメイン**（FR-7, FR-8） | 完全日×有効気象日の内部結合、Spencer＋FAO-56 解析解（$`H_0, N_0`$）、近藤式（$`H`$）、Erbs＋Liu–Jordan（$`H_T`$）、JIS C 8907 温度補正（$`\hat{E}_t`$）、完全 7 日間の週次効率 $`Y_w`$、Phase I 固定の調和回帰（$`K=2`$）乗法季節調整（$`I(t_w), Y_w^{\mathrm{sa,mult}}`$） | **持つ**（標準ライブラリ `math`/`calendar`/`datetime` のみで完結、外部依存ゼロ） | `notebook/weather_normalization_validation.ipynb` および `seasonal_adjustment_validation.ipynb` の検証済みアルゴリズムを純粋ドメインサービスとして移植 |
| **④ 新規：SPC 異常検知・イベント集約ドメイン**（FR-9, FR-10, FR-12） | 逐次 $`T^2`$（$`i \ge 10`$、母数保護モード）、SS-EWMA 平均（$`\lambda = 0.10`$）、スライディングウィンドウ CPD 平均（既定 52 週、$`m_0 = 9`$、SMC 事前較正テーブル保持）の実行、確定／注意の 2 段階判定、ギャップ 2 週以内集約・CPD $`\hat{\tau}`$ 差 2 週以内統合、52 週詳細診断データ生成 | **持つ**（標準ライブラリ中心、UI・I/O 非依存） | `notebook/spc_anomaly_detection_validation.ipynb` および `anomaly_detection_overview.ipynb` の確定アルゴリズムをドメインサービスとして移植 |
| **⑤ プレゼンテーション・UI**（エリア A〜F, FR-11〜15） | 2 スロット CSV 受領、`run.io_bound` 非同期実行、タブ独立の画面状態管理、2 タブ構成（異常モニタリング／月次経年比較）・52 週詳細診断展開・裏の詳細設定パネル、日常語ラベル表示と専門用語の段階開示 | **表示変換のみ**（集計・物理・SPC 計算ロジックは持たない） | 既存 `src/presentation/` のパターン＋`ux/design-mock_anomaly.html` の UI 設計をコンポーネント・Presenter に分離実装 |

### 2.2 コアロジック計算定義・境界判定ルール（確定仕様）

#### (a) 既存ベース機能（月次比較・日次詳細）
既存実装および `notebook/backend-validation-report.md` §4.1 の確定仕様をすべて継承する。
- **発電量 CSV 検証・結合**：拡張子 `.csv`、サイズ上限 10 MB、`utf-8-sig`、必須列（`データ日時`, `発電量(kwh)`）、日時 `%Y/%m/%d %H:%M`、非負数値チェック。ファイル名昇順・同一日時後勝ち。
- **完全月・完全日**：完全月＝`実時間数 == 暦日数 × 24` かつ NaN なし、完全日＝`実時間数 == 24` かつ NaN なし。
- **同月基準レンジ・±20% ヒートマップ・連続時系列・12 か月合計・上位 5 日平均・年別数値・前年比**：すべて既存仕様どおり。

#### (b) 気象データ取り込み・内部結合（FR-2, FR-3）
| 処理 | 計算定義・境界ルール |
|:---|:---|
| **気象 CSV 検証** | 拡張子 `.csv`、サイズ上限 10 MB、`cp932` デコード、先頭 6 行スキップ後のデータ行存在チェック、必須列（`年月日`, `平均気温(℃)`, `日照時間(時間)`）存在チェック、日付パース検証。発電量 CSV が誤投入された場合は「スロット種別不一致」として明確な原因・対処を返す。 |
| **欠損日除外・結合** | `平均気温(℃)` または `日照時間(時間)` のいずれかが NaN・数値変換不可の行は除外し、除外日数を記録する。複数ファイルはファイル名昇順で結合し、同一日付の重複は後勝ち（`keep="last"`）で排除・昇順整列する。 |
| **発電量×気象の内部結合** | 発電量の完全日（24 時間一致）と有効気象日を日付で内部結合する。突合結果が 0 件の場合はエラーとして通知する。**完全週（7 日）判定は必ず内部結合後に実施する**（気象欠損日による週欠けを正しく除外するため）。 |

#### (c) 物理モデル・週次発電効率・季節調整（FR-7, FR-8）
| 処理 | 計算定義・境界ルール |
|:---|:---|
| **Step 1: 大気外日射量 $`H_0`$・可照時間 $`N_0`$** | Spencer 式（1971）による太陽赤緯 $`\delta`$・地心太陽距離補正係数 $`E_0`$ と FAO-56 日次解析解（太陽定数 $`I_{\mathrm{sc}} = 1367\text{ W/m}^2`$、緯度 $`\phi = 35.43833^\circ`$）。日照率は $`s = \mathrm{clip}(N / N_0, 0, 1)`$ でクランプ（冬期快晴日の微超過対策）。 |
| **Step 2: 水平面実日射量 $`H`$** | 近藤ほか（1991）式：$`N = 0`$ のとき $`H / H_0 = c (= 0.118)`$、$`N > 0`$ のとき $`H / H_0 = a + b \cdot s`$（$`a = 0.244, b = 0.511`$）。 |
| **Step 3: 斜面全天日射量 $`H_T`$** | Erbs 日次直散分離モデル（冬側 $`\omega_s < 1.4208`$ rad／夏側 $`\omega_s \ge 1.4208`$ rad・原典係数 `0.2832`、上限閾値フラット化）＋Liu–Jordan 等方性斜面日射モデル（真南向き、傾斜角 $`\beta = \arctan(0.15) \approx 8.5308^\circ`$、アルベド $`\rho = 0.2`$）。 |
| **Step 4: 温度補正・理論発電量 $`\hat{E}_t`$** | JIS C 8907:2005 準拠：$`T_{\mathrm{CR}} = T_{AV} + \Delta T`$（$`\Delta T = 21.5^\circ\text{C}`$）、$`K_{PT} = 1 + \alpha_{P\max}(T_{\mathrm{CR}} - T_{\mathrm{ref}})`$（$`\alpha_{P\max} = -0.004/\text{℃}, T_{\mathrm{ref}} = 25.0^\circ\text{C}`$）、$`\hat{E}_t = P_{\mathrm{AS}} \cdot (H_T \cdot K_{PT} / 3.6)`$（既定 $`P_{\mathrm{AS}} = 4.41\text{ kW}`$）。 |
| **週次発電効率 $`Y_w`$** | 月曜起算（月〜日）で 7 日間すべて揃う完全週のみ採用。週代表日は ISO 8601 準拠の木曜日 `week_mid = week_start + 3日`。$`E_w = \sum E_t`$、$`\hat{E}_w = \sum \hat{E}_t`$、$`Y_w = E_w / \hat{E}_w`$（和の比）。不完全週は除外し件数・リストを注記へ渡す。 |
| **乗法季節調整（調和回帰 $`K=2`$）** | Phase I（既定：2019–2021 年の完全週、最小必要週数未満時は季節調整不可として理由を明示）の $`\log Y_w`$ に対し、通日位相 $`u_w = 2\pi \cdot \mathrm{doy}(\text{week\_mid}) / 365.25`$ の 1〜2 次フーリエ級数（5×5 正規方程式の最小二乗解）を学習。平年 365 日グリッド上で年平均 0 中心化した $`S_{\log}(t)`$ から季節指数 $`I(t_w) = \exp(S_{\log}(t_w))`$ を求め、$`Y_w^{\mathrm{sa,mult}} = Y_w / I(t_w)`$ を算出する。 |

#### (d) SPC 異常検知（3 手法）・イベント集約・52 週詳細診断（FR-9, FR-10, FR-12）
| 処理 | 計算定義・境界ルール |
|:---|:---|
| **共通前処理・逐次更新** | 季節調整済み週次効率 $`x_i = Y_w^{\mathrm{sa,mult}}`$（Phase I 開始以降の連続系列）に対し、Welford 法で逐次平均 $`\bar{x}_i`$・偏差平方和 $`S_i^2`$・不偏標準偏差 $`s_i`$ を更新。季節復元基準線は $`\bar{x}_{i-1} \cdot I(t_w)`$（初期区間は $`\bar{x}_i \cdot I(t_w)`$）、期待発電量は $`\hat{E}_w \cdot \bar{x}_{i-1} \cdot I(t_w)`$ とする。 |
| **① 逐次 $`T^2`$（単発の突発値）** | $`i \ge 10`$ で $`T_{\mathrm{SS}, i}^2 = \frac{i-1}{i}\frac{(x_i - \bar{x}_{i-1})^2}{s_{i-1}^2} \sim F_{1, i-2}`$ を評価（確定 $`\alpha = 0.005`$／注意 既定 $`\alpha = 0.01`$ の両側判定）。**母数保護モード**：確定アラートに該当した単発外れ値 1 点は、自身および後段 2 手法（SS-EWMA・CPD）の Welford 母数・統計量更新から除外する。 |
| **② SS-EWMA 平均（長期傾向のずれ）** | $`i \ge 3`$ で逐次 $`t`$ 統計量を正規変換 $`z_i = \Phi^{-1}(F_{t, i-2}(T_i))`$ し、$`E_i = \lambda z_i + (1 - \lambda) E_{i-1}`$ を更新（既定 $`\lambda = 0.10`$）。既定パラメータの静的限界値（確定 $`\pm 0.5608`$、既定注意 $`\pm 0.4926`$）で両側判定（カスタム $`\lambda`$ / $`\alpha`$ 時は較正テーブルまたは近似算出を使用）。 |
| **③ 52 週窓 CPD 平均（直近 1 年の水準変化）** | スライディングウィンドウ（既定 $`W = 52`$ 週、$`m_0 = 9`$、$`T^2`$ 除外点を除いた有効系列）上で全候補変化点 $`j`$ の 2 標本 $`t`$ 統計量最大値 $`T_{\max, n}`$ を算出。既定パラメータ用の SMC 事前較正済み動的限界値テーブル $`h_n`$ で確定（$`\alpha = 0.005`$）／注意（既定 $`\alpha = 0.01`$、選択肢 `0.01/0.03/0.05`）を判定し、発報時は推定変化点 $`\hat{\tau}_n`$ と前後 2 水準平均を算出する。カスタム窓幅・$`\alpha`$ 時はプリセットテーブルまたは近似算出で対応。 |
| **イベント集約・統合** | 各手法・各判定レベル（確定／注意）・各方向（下側／上側）ごとに、**同一方向かつ発報ギャップ 2 週以内**の発報週を 1 つの `AnomalyEvent` に集約する。さらに CPD については、**同一方向かつ推定変化点 $`\hat{\tau}`$ の差が 2 週以内**のイベントを 1 つに統合する。 |
| **健全性ステータス（B1）** | **直近 4 週基準の 3 段階**：直近 4 週以内に効率低下（下側・確定）イベントがあれば「直近異常中」、直近 4 週にはないが過去に下側・確定イベントがあれば「現在は正常（過去異常あり）」、全期間で 0 件なら「正常」。 |
| **52 週詳細診断の横軸ルール（D）** | ・**水準変化（CPD）**：発報終了週を終端とする直前 52 週（変化点前後の 2 水準段差線を描画）。<br>・**傾向ずれ（SS-EWMA）**：検知開始の約 26 週前〜終了後 8〜12 週（最低 52 週、逐次基準線を描画）。<br>・**突発値（$`T^2`$）**：対象週の前後 26 週ずつ計 52 週（逐次基準線を描画）。<br>いずれも利用可能データ範囲の端でクリップする。 |

---

## 3. データモデル定義

### 3.1 ER 図（データベース設計）
**対象外**：本アプリケーションはデータを永続化せず（DB レス・ローカルメモリ完結）、起動・リロードのたびに CSV を読み込む設計のため、RDB のテーブル定義および ER 図は不要とする（`docs/product-requirements.md` §6.3）。

### 3.2 インメモリ・データ契約（DTO モデル）
バックエンド（Application 層）とフロントエンド（Presentation 層）の境界で受け渡す不変（`frozen=True`）データ契約を以下に定義する。既存の月次比較用 DTO（`MonthlyRecord`, `MonthlyBaseline`, `ExcludedMonth`, `ContinuousPoint`, `DailyMonthDetail`, `AuxMetricPoint`, `AnnualSummary`）はそのまま維持し、**入力設定 `AnalysisConfig` と異常検知結果 `AnomalyAnalysisResult` を追加**する。

```mermaid
classDiagram
    class RawFileInput {
        +str name
        +bytes content
    }

    class AnalysisConfig {
        +float latitude_deg = 35.43833
        +float roof_slope = 0.15
        +float rated_capacity_kw = 4.41
        +int phase1_start_year = 2019
        +int phase1_end_year = 2021
        +float alpha_alarm = 0.005
        +float alpha_warn = 0.01
        +float ewma_lambda = 0.10
        +int cpd_window_weeks = 52
        +int top_n_days = 5
    }

    class AnalysisResult {
        +str status  %% "ok" | "partial" | "error"
        +list~FileValidationResult~ files
        +list~FileValidationResult~ weather_files
        +PeriodMeta | None meta
        +WeatherPeriodMeta | None weather_meta
        +list~int~ years
        +list~MonthlyRecord~ monthly
        +list~MonthlyBaseline~ baseline
        +list~ExcludedMonth~ excluded_months
        +list~ContinuousPoint~ continuous
        +dict~str, DailyMonthDetail~ daily
        +list~AuxMetricPoint~ aux_metric
        +list~AnnualSummary~ annual
        +AnomalyAnalysisResult | None anomaly
        +str | None error_summary
    }

    class WeatherPeriodMeta {
        +str period_label
        +tuple~int,int,int~ start_date
        +tuple~int,int,int~ end_date
        +int file_count
        +int valid_file_count
        +int excluded_file_count
        +int valid_days
        +int excluded_missing_days
    }

    class AnomalyAnalysisResult {
        +str status  %% "ok" | "insufficient_data" | "no_overlap"
        +str | None status_message
        +AnalysisConfig config
        +HealthSummary summary
        +list~WeeklyEfficiencyPoint~ weekly
        +list~AnomalyEvent~ events
        +int excluded_incomplete_weeks
        +int joined_days
        +int excluded_power_incomplete_days
        +int excluded_weather_missing_days
        +AppliedThresholds | None thresholds
    }

    class AppliedThresholds {
        +float ewma_alarm_limit
        +float ewma_warn_limit
        +float cpd_alarm_limit_at_window
        +float cpd_warn_limit_at_window
    }

    class HealthSummary {
        +str health_state  %% "active_anomaly" | "past_anomaly" | "normal"
        +str period_label
        +int complete_weeks
        +str phase1_label
        +float | None latest_efficiency
        +float | None latest_baseline_efficiency
        +float | None latest_diff_pt
        +int lower_alarm_count
        +int lower_t2_count
        +int lower_ewma_count
        +int lower_cpd_count
    }

    class WeeklyEfficiencyPoint {
        +str week_mid_date
        +str week_start_date
        +float actual_kwh
        +float theoretical_kwh
        +float efficiency
        +float | None seasonal_index
        +float | None sa_efficiency
        +float | None baseline_sa_efficiency
        +float | None baseline_restored_efficiency
        +float | None expected_kwh
        +bool is_phase1
        +bool is_t2_excluded
    }

    class AnomalyEvent {
        +str event_id
        +str method  %% "t2" | "ewma" | "cpd"
        +str direction  %% "lower" | "upper"
        +str level  %% "alarm" | "warn"
        +str start_date
        +str end_date
        +int span_weeks
        +str | None tau_date
        +float | None pre_level_sa
        +float | None post_level_sa
        +float | None diff_pt
        +float | None diff_kwh
        +list~str~ week_dates
    }

    AnalysisResult "1" *-- "0..1" WeatherPeriodMeta
    AnalysisResult "1" *-- "0..1" AnomalyAnalysisResult
    AnomalyAnalysisResult "1" *-- "1" AnalysisConfig
    AnomalyAnalysisResult "1" *-- "1" HealthSummary
    AnomalyAnalysisResult "1" *-- "*" WeeklyEfficiencyPoint
    AnomalyAnalysisResult "1" *-- "*" AnomalyEvent
    AnomalyAnalysisResult "1" *-- "0..1" AppliedThresholds
```

#### エラー種別と原因・対処マッピング（CR-13）
既存のエラーマッピング（サイズ超過、CSV 以外、フォルダ内 CSV なし、UTF-8 文字コード不正、空ファイル、発電量必須列不足、日時・数値不正）に加え、気象データ・異常検知固有の以下を追加する。

| エラー種別 | 検知層 | `cause`（原因の例） | `fix`（対処の例） |
|:---|:---|:---|:---|
| スロット種別不一致（発電量→気象／気象→発電量） | Infrastructure（検証器） | 指定されたスロットとは異なる種別の CSV です | 発電量 CSV は左スロット、気象庁 CSV は右スロットへ投入してください |
| 気象 CSV 文字コード不正 | Infrastructure（検証器） | Shift_JIS（CP932）として読み込めません | 気象庁サイトからダウンロードした元の CSV（Shift_JIS）を使用してください |
| 気象 CSV 必須列不足・ヘッダ不正 | Infrastructure（検証器） | 必須列（`年月日`, `平均気温(℃)`, `日照時間(時間)`）が見つかりません | 横浜地方気象台の日別データ CSV（先頭 6 行ヘッダ形式）か確認してください |
| 日付結合結果 0 件 | Application（ユースケース） | 発電量データと気象データで重複する日付がありません | 同じ年の発電量 CSV と気象データ CSV を組み合わせて読み込んでください |
| Phase I 期間不足／週数不足 | Domain / Application | 季節調整の基準期間（Phase I）または監視点数が不足しています | 基準期間の CSV を追加するか、詳細設定で基準期間を調整してください |

---

## 4. ユースケース・画面遷移・ワイヤーフレーム

### 4.1 ユースケース図

```mermaid
flowchart LR
    User(("設備所有者"))
    UC1["複数年の発電量・気象 CSV を読み込む\n（2スロット D&D / フォルダ指定）"]
    UC2["設備健全性サマリーと\n要確認イベント一覧を確認する"]
    UC3["週次発電効率と 3 種別イベント帯を\n全体タイムラインで俯瞰する"]
    UC4["選択イベントを 52 週詳細診断で\n深掘りし定量差を確認する"]
    UC5["月次発電量の経年比較・\n長期推移・日次詳細を確認する"]
    UC6["詳細設定パネルで前提・\nパラメータを変更し再計算する"]

    User --> UC1
    User --> UC2
    User --> UC3
    User --> UC4
    User --> UC5
    User --> UC6
```

### 4.2 画面状態遷移図
`ux/information-architecture_anomaly.md` §1・§4 に基づく 1 画面完結（2 タブ＋裏設定パネル）の状態遷移を以下に示す。

```mermaid
stateDiagram-v2
    [*] --> Empty: 起動 / リロード
    Empty --> Loading: CSV 投入（発電量＋気象 / 発電量のみ）
    Loading --> ReadyAnomaly: 両方正常（status="ok" / "partial"）
    Loading --> ReadyPowerOnly: 発電量のみ正常（気象未投入）
    Loading --> Empty: 全件失敗（既存結果なし）+ エラー通知
    Loading --> ReadyAnomaly: 全件失敗（既存結果あり）+ エラー維持

    ReadyPowerOnly --> Loading: 気象 CSV 追加 / CSV 差し替え
    ReadyAnomaly --> Loading: CSV 差し替え / 設定適用して再計算

    state ReadyAnomaly {
        [*] --> TabAnomaly: 既定（タブ 1：異常モニタリング B1/B2/C）
        TabAnomaly --> DrilldownD: イベント選択（C 直下に D 展開）
        DrilldownD --> TabAnomaly: 閉じる / 選択解除
        TabAnomaly --> TabMonthly: タブ 2 切替（月次経年比較 E）
        DrilldownD --> TabMonthly: タブ 2 切替
        TabMonthly --> TabAnomaly: タブ 1 切替
        TabAnomaly --> SettingsF: ヘッダー詳細設定ボタン
        SettingsF --> TabAnomaly: 閉じる
    }
```

### 4.3 ワイヤーフレーム・デザインモック参照
画面レイアウト・エリア配置（`A`〜`F`）および視覚仕様は、上流 UX 工程の成果物を正とする。
- メイン画面（Ready：異常モニタリング）：`ux/wireframe-01-ready_anomaly.drawio`
- 状態バリエーション（Empty / 発電量のみ / Error・一部除外）：`ux/wireframe-02-states_anomaly.drawio`
- イベント詳細診断（52 週ズーム）＋裏の詳細設定：`ux/wireframe-03-drilldown_anomaly.drawio`
- 月次経年比較タブ（既存ベース機能）：`ux/wireframe-04-monthly_anomaly.drawio`
- 表層デザインモック：`ux/design-mock_anomaly.html`

---

## 5. コンポーネント設計（Presentation 層）

### 5.1 画面状態管理（`@ui.page('/')` スコープ）
グローバル変数は一切使用せず、`@ui.page('/')` のリクエストごとに `DashboardState`（dataclass）を生成する（タブ独立性・リロード初期化の担保）。

| 状態フィールド | 型 | 初期値 | 役割 |
|:---|:---|:---|:---|
| `power_files` / `weather_files` | `list[RawFileInput]` | `[]` | 再計算（詳細設定変更・片側追加投入）用にセッション内で保持する投入済みファイル群 |
| `config` | `AnalysisConfig` | 既定値 | 現在の解析設定プロファイル（カスタム変更有無の判定にも使用） |
| `result` | `AnalysisResult \| None` | `None` | バックエンドから返却された最新の解析結果（全件失敗時は破棄せず維持） |
| `is_loading` | `bool` | `False` | 非同期処理中フラグ（Loading 表示・二重投入防止） |
| `last_error` | `str \| None` | `None` | 全件失敗時・結合 0 件時・サイズ超過時のエラー通知メッセージ |
| `active_view` | `Literal["anomaly", "monthly"]` | `"anomaly"` | トップレベルの 2 ビュー切替タブ（発電量のみ投入時は自動で `"monthly"`） |
| `selected_event_id` | `str \| None` | `None` | 異常モニタリング側で選択中のイベント ID（`None` 時は D 非表示） |
| `efficiency_mode` | `Literal["raw", "sa"]` | `"raw"` | C の指標切替（既定：未調整 $`Y_w`$＋季節復元基準線／切替：季節調整後 $`Y_w^{\mathrm{sa,mult}}`$） |
| `drilldown_efficiency_mode` | `Literal["sa", "raw"]` | `"sa"` | D の 52 週ズーム指標切替（既定：季節調整後／切替：未調整） |
| `drilldown_show_kwh` | `bool` | `False` | D の週次実発電量（kWh/週）重ね表示 ON/OFF（既定 OFF） |
| `show_upper_events` | `bool` | `False` | C 上振れ（上側イベント）の表示 ON/OFF（既定 OFF） |
| `show_warn_level` | `bool` | `False` | C 注意レベル（既定 $`\alpha = 0.01`$）の表示 ON/OFF（既定 OFF） |
| `list_show_upper` | `bool` | `False` | B2 検知一覧に上振れを含めるか（独立トグル、既定 OFF） |
| `list_show_warn` | `bool` | `False` | B2 検知一覧に軽微（注意レベル）を含めるか（独立トグル、既定 OFF） |
| `enabled_methods` | `set[Literal["t2", "ewma", "cpd"]]` | `{"t2", "ewma", "cpd"}` | C の 3 種別イベント帯フィルタ |
| `settings_open` | `bool` | `False` | F 詳細設定ドロワーの開閉状態 |
| `focus_year` / `selected_ym` / `active_tab` / `show_monthly_series` / `show_rolling_12m` | 既存と同じ | 既存と同じ | E（月次経年比較タブ）側の独立した選択状態（異常モニタリング側と干渉させない） |

### 5.2 UI コンポーネント構成（エリア A〜F）

| エリア | コンポーネント | 再描画単位 | 主な責務と採用パターン |
|:---|:---|:---|:---|
| **A** | `upload_area` | `@ui.refreshable` | ・**2 スロット読み込み口**（①発電量 CSV／②気象データ CSV）：各スロット独立の非表示 `ui.upload(multiple=True, auto_upload=True, max_file_size=10MB)` と D&D・ファイル選択・フォルダ選択（`<input webkitdirectory>` → `qRef.addFiles()`）を保持。<br>・Empty 時は 2 スロット大型枠＋使い方案内（CR-11）、Ready 時はコンパクトバー（各スロットの件数・期間、使い方ボタン、詳細設定ボタン）＋カスタム設定バッジ。<br>・一部除外時は「一部ファイルを除外して表示中（結果に欠けあり）」の閉じられない警告バナーを常時表示。 |
| **B1** | `health_summary` | `@ui.refreshable` | ・異常モニタリング上部の 4 枚独立 KPI カード：現在の状態（直近 4 週基準 3 段階・色付きカード＋ドット）、異常検知件数（低下側・3 種別内訳）、最新週効率と基準差（pt）、監視対象期間（完全週・Phase I）。 |
| **B2** | `anomaly_event_list` | `@ui.refreshable` | ・異常モニタリング左ペイン：集約・統合済み検知区間の**時間順（新しい順）**リスト。効率低下（確定）を基本とし、「上振れ」「軽微(注意)」を独立チェックボックスで切替。方向・レベル別の選択枠色（赤／青／黄）でハイライトし、選択で C のインプレース更新と D の展開へ連動。 |
| **C** | `efficiency_timeline` | `@ui.refreshable`＋インプレース `chart.update()` | ・異常モニタリング右ペイン：表示切替バー（未調整／季節調整後、上振れ・注意・3 種別フィルタ）、色凡例（◇変化点含む）＋［選択解除］ボタン、上下軸統一（`left: 112`）の `ui.echart`（発報サブ区間ごとの網掛け・CPD 変化点白抜きダイヤ＆選択時縦破線・下段選択ハイライト枠）。指標・フィルタ切替は DOM 再構築せず `chart.update()` でスクロール位置を維持。<br>・下端に読み方ガイド（展開式、CR-12）と除外データ注記（折りたたみ、CR-8）を配置。 |
| **D** | `anomaly_drilldown` | `@ui.refreshable`＋インプレース `chart.update()` | ・イベント選択時、C の直下に展開する詳細診断エリア：ヘッダー（種別・期間・変化点・前後移動・閉じる）、52 週ズーム `ui.echart`（既定季節調整後／未調整切替・週次実発電量重ねチェックボックス、いずれも `chart.update()` でスクロール維持、方向・レベル別色分け）、定量影響カード（実発電量合計・期待発電量合計・差分 kWh・平均効率変化＋計算定義折りたたみ）、合流検知＆因果メモ（適用しきい値を含む統計的根拠の折りたたみ付き）。 |
| **E** | 既存 4 コンポーネント（`monthly_comparison`, `continuous_chart`, `daily_drilldown`, `annual_table`） | `@ui.refreshable` | ・タブ 2（月次経年比較）内に既存構成をそのまま配置。発電量 CSV のみ投入時は自動でタブ 2 を表示し、タブ 1 には気象データ追加案内を表示。 |
| **F** | `settings_drawer` | `ui.dialog`（右ドロワー） | ・ヘッダー右端の歯車ボタンで開閉する右ドロワー：設備定数（定格容量・屋根勾配・緯度）、Phase I 期間、SPC パラメータ（確定 $`\alpha`$・注意 $`\alpha`$ `0.01/0.03/0.05`・$`\lambda`$・CPD 窓幅 `26/52/104`）、現在の適用しきい値（参考）表示、［既定値に戻す］・［適用して再計算］ボタン（`async` コールバックで直接再解析）。 |

### 5.3 非同期実行とクライアント生存ガード
- ファイル受領または詳細設定の「適用して再計算」後、`is_loading = True` にして UI をリフレッシュし、`await run.io_bound(use_case.execute, ...)` でバックエンドを実行する。
- `try / finally` で `is_loading = False` を確実に復元し、`await` 後のすべての UI 操作は `@ui.page` で受け取った `client: Client` に対して `if not client.is_deleted: with client:` の中で実行する（スロット削除例外・処理中リロード例外の防止）。
- ECharts オプション構築関数（タイムライン・52 週詳細診断・既存 4 グラフ）および表示変換関数（日常語ラベル変換・ヒートマップ色計算・52 週スライス整形）はすべて NiceGUI インスタンスに依存しない**純粋関数（`presenters/`）**として分離し、`pytest` で単体テストする。

---

## 6. ユースケース境界および将来 API 設計

### 6.1 現行のユースケース境界（単一プロセス内呼び出し）
Presentation 層が呼び出すバックエンドのエントリポイントは、引き続き単一のユースケースインターフェースに限定する。

```python
# Application 層エントリポイント（契約イメージ）
class AnalyzeSolarDataUseCase:
    def execute(
        self,
        raw_files: Sequence[RawFileInput],
        *,
        weather_files: Sequence[RawFileInput] = (),
        config: AnalysisConfig | None = None,
        top_n_days: int = 5,
    ) -> AnalysisResult: ...
```
※ 既存の呼び出しシグネチャ（`raw_files`, `top_n_days`）との後方互換性を維持しつつ、`weather_files` と `config` を拡張引数として受け取る。

### 6.2 将来バックエンドを API 化・別プロセス化する場合のマッピング方針
現時点で REST API サーバー構築は行わないが、上記の疎結合境界を維持することで、将来的な分離時には以下の 1 エンドポイントで無修正移行できる設計とする。

| 項目 | 将来 API マッピング案 |
|:---|:---|
| エンドポイント | `POST /api/v1/solar/analyze` |
| リクエスト | `multipart/form-data`（`power_files[]`: 発電量 CSV 群、`weather_files[]`: 気象 CSV 群（任意）、`config`: `AnalysisConfig` JSON（任意）） |
| レスポンス（200 OK） | `AnalysisResult` の JSON シリアライズ（`status`: `"ok" \| "partial" \| "error"`、`anomaly`: 気象未投入時は `null`） |
| 再利用範囲 | `Domain` / `Application` / `Infrastructure` 層および `tests/` のバックエンドテスト一式を無修正で再利用可能 |
