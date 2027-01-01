# ユビキタス言語定義（Glossary）

> **ドキュメントの位置づけ（SSOT）**  
> 本書は、ドキュメント・UI 文言・ソースコード間で用語の意味と命名を統一するための正本（Single Source of Truth）である。  
> 各指標の厳密な計算式や境界判定ロジックの詳細は `docs/functional-design.md`、Python の一般的な命名規約は `docs/development-guidelines.md` を参照すること。

---

## 1. ドメイン用語

### 1.1 太陽光発電データ・月次比較指標（既存ベース）
| 日本語用語 | 英語表記 | コード上の命名例 | 定義 |
|:---|:---|:---|:---|
| 発電量 | Generation / Energy (kWh) | `kwh`, `actual_kwh` | 太陽光設備が発電した実測電力量。単位は kWh（日次は kWh/日、週次は kWh/週、年間は kWh/年）。 |
| 1 時間値レコード | Hourly Record | `HourlyRecord` | 発電量 CSV の 1 行に相当する 1 時間単位の（日時, 発電量）データ。 |
| 完全月 | Complete Month | `complete` (`bool`) | 当該月の全暦時間（暦日数 × 24 時間）が欠損・NaN なく揃っている月。年比較・基準算出の対象。 |
| 不完全月（除外月） | Incomplete / Excluded Month | `ExcludedMonth`, `exclude_reason` | 開始途中・終了途中・途中欠損により完全月に満たない月。年比較からは除外し、注記表示および連続時系列には含める。 |
| 同月基準レンジ | Monthly Baseline Range | `MonthlyBaseline` (`min_kwh`, `med_kwh`, `max_kwh`) | ある暦月（1〜12 月）について、比較対象に含まれる全年の完全月（対象年自身を含む）から算出した最小・中央値・最大。 |
| 基準成立 | Baseline Available | `has_baseline` (`bool`) | 同月の完全月が 2 年以上揃い（`n_years >= 2`）、基準レンジを算出できる状態。 |
| 基準中央値との差 | Baseline Difference Ratio | `diff_ratio` | 各完全月の発電量が同月の基準中央値からどれだけ乖離しているかを示す比率 `(kwh - med) / med`。 |
| 連続時系列 | Continuous Time Series | `ContinuousPoint` | 最小年月〜最大年月の全暦月を欠けなく並べた月次時系列。 |
| 直近 12 か月合計 | Rolling 12-Month Total | `rolling_12m_kwh` | 該当月を末尾とする連続 12 か月（すべて完全月）の発電量合計。季節変動を相殺して長期傾向を見る指標。 |
| 完全日 | Complete Day | `DailyPowerRecord` | 1 日の 24 時間すべてが欠損・NaN なく揃っている日。 |
| 期間内欠損・不完全日 | Missing / Incomplete Day | `missing_days` | データ対象期間内（`start_date` 〜 `end_date`）で 24 時間揃わない日。日次グラフでは `None`（棒なし）＋注記とする。 |
| 補助指標（月内上位 5 日平均） | Auxiliary Metric (Top-N Days Avg) | `AuxMetricPoint`, `top_n_avg`, `top_n_days` | 天候ノイズを緩和するため、完全月内の完全日から上位 `N` 日（確定デフォルト `N = 5`）の平均発電量（kWh/日）を算出した指標。 |
| 年間合計 | Annual Total | `annual_kwh` | 12 か月すべてが完全月として揃っている年の年間発電量合計。 |
| 前年比 | Year-over-Year Ratio (YoY) | `yoy_ratio` | 明示的に `year - 1` と比較した増減率 `(当年 - 前年) / 前年`。対象年・前年の双方が完全かつ前年 > 0 のみ算出。 |

### 1.2 物理モデル・季節調整・SPC 異常検知用語（新規追加）
| 日本語用語（日常語／専門語） | 英語表記 | コード上の命名例 | 定義 |
|:---|:---|:---|:---|
| 有効気象日 | Valid Weather Day | `DailyWeatherRecord` | 気象庁 CSV において `平均気温(℃)` と `日照時間(時間)` の双方が非欠損・有効数値である日。 |
| 理論発電量（$`\hat{E}_t, \hat{E}_w`$） | Theoretical Generation | `theoretical_kwh` | 設備定格容量と外乱（太陽位置・傾斜・日照・気温）のみから物理モデル（Spencer・近藤・Erbs＋Liu–Jordan・JIS C 8907）で算出した理論発電量（kWh）。 |
| 完全週 | Complete Week | `WeeklyEfficiencyPoint` | 発電量完全日×有効気象日の内部結合後に、月曜起算（月〜日）で 7 日間すべてが揃う週。 |
| 週代表日 | Week Midpoint Date | `week_mid_date` | ISO 8601 の週所属基準に合わせ、週開始日（月曜）＋3 日の木曜日の日付（`YYYY-MM-DD`）。 |
| 週次発電効率（未調整 $`Y_w`$） | Weekly Efficiency (Raw) | `efficiency` | 完全週における和の比 $`E_w / \hat{E}_w`$（無次元小数。表示時に % 換算）。 |
| 基準期間（Phase I） | Phase I Baseline Period | `phase1_start_year`, `phase1_end_year`, `is_phase1` | 季節モデルを学習・固定する初期正常期間（既定：2019–2021 年）。Phase II の異常が季節成分へリークするのを防ぐ。 |
| 季節指数（$`I(t_w)`$） | Seasonal Index | `seasonal_index` | Phase I 固定の調和回帰（次数 $`K=2`$、$`\log Y_w`$ 空間、年平均 0 中心化）から得られる乗法季節係数 $`\exp(S_{\log}(t_w))`$。 |
| 季節調整後効率（$`Y_w^{\mathrm{sa,mult}}`$） | Seasonally Adjusted Efficiency | `sa_efficiency` | 乗法季節調整済みの週次発電効率 $`Y_w / I(t_w)`$（無次元小数）。SPC 異常検知の入力系列。 |
| 季節復元基準線 | Restored Seasonal Baseline | `baseline_restored_efficiency` | Welford 逐次基準平均 $`\bar{x}_{i-1}`$ に季節指数 $`I(t_w)`$ を掛け戻した、未調整効率スケール上の基準線。 |
| 期待発電量 | Expected Generation | `expected_kwh` | 週次理論発電量 $`\hat{E}_w`$ に季節復元基準線を掛けた期待発電量 $`\hat{E}_w \cdot \bar{x}_{i-1} \cdot I(t_w)`$（kWh/週）。 |
| 単発の突発値（逐次 $`T^2`$） | Single-Point Outlier (Sequential $`T^2`$) | `method="t2"`, `detect_sequential_t2` | 「今この 1 点だけ変」。全期間の逐次基準に対し、単発の外れ値を遅延 0 週で判定する手法（$`i \ge 10`$）。 |
| 母数保護モード（1 点除外） | Parameter Protection (1-Point Exclusion) | `is_t2_excluded` | 逐次 $`T^2`$ で確定アラートとなった単発外れ値 1 点を、自身および後段 2 手法（SS-EWMA・CPD）の母数・統計量更新から除外する仕組み。 |
| 長期傾向のずれ（SS-EWMA 平均） | Long-Term Trend Shift (SS-EWMA Mean) | `method="ewma"`, `detect_ss_ewma_mean` | 「いつもと違う」。全期間の逐次基準に対し、直近の指数平滑平均（既定 $`\lambda = 0.10`$）のずれを監視する手法。 |
| 直近 1 年の水準変化（52 週窓 CPD 平均） | Recent 1-Year Level Shift (Sliding CPD Mean) | `method="cpd"`, `detect_sliding_cpd_mean` | 「少し前と今が違う」。直近 52 週スライディング窓内で前半・後半の 2 水準シフトを監視し、推定変化点 $`\hat{\tau}`$ を特定する手法。 |
| 推定変化点（$`\hat{\tau}`$） | Estimated Change Point | `tau_date` | CPD が発報した際に最も 2 水準差が大きくなる境目として推定された週代表日（`YYYY-MM-DD`）。 |
| 確定アラート／注意レベル | Alarm / Warning Level | `level` (`"alarm"` / `"warn"`) | 確定アラート＝$`\alpha = 0.005`$（$`\mathrm{ARL}_0 = 200`$ 週、イベント発報）、注意レベル＝既定 $`\alpha = 0.01`$（$`\mathrm{ARL}_0 = 100`$ 週、詳細設定で `0.01/0.03/0.05` 選択可、控えめ表示・ON/OFF 切替）。 |
| 効率低下／上振れ | Lower / Upper Direction | `direction` (`"lower"` / `"upper"`) | 下側（効率低下＝故障・劣化リスク、主警告）／上側（上振れ・回復＝参考情報、初期 OFF）。 |
| 異常イベント（検知区間） | Anomaly Event | `AnomalyEvent` | 同一方向・発報ギャップ 2 週以内を集約し、CPD はさらに $`\hat{\tau}`$ 差 2 週以内を統合した評価単位。 |
| 健全性ステータス | Health State | `health_state` (`"active_anomaly"` / `"past_anomaly"` / `"normal"`) | 直近 4 週基準の 3 段階状態（直近異常中／現在は正常・過去異常あり／正常）。 |
| 解析設定プロファイル | Analysis Config Profile | `AnalysisConfig` | 設備定数・Phase I 期間・SPC パラメータを束ねた不変設定オブジェクト（既定値で無操作運用、裏画面 `F` から変更可）。 |

---

## 2. ビジネス・プロセス用語

| 日本語用語 | 英語表記 | 定義 |
|:---|:---|:---|
| 設備の健全性 | System Health | 太陽光設備が経年劣化や故障なく適正に発電できているかの状態。本アプリは「評価すべき期間の自動提案と定量材料の提示」までを行い、最終的な修理要否は利用者が判断する。 |
| 汎用データ取り込み領域 | Generic Data Ingestion | ドメイン知識を持たず、複数 CSV（発電量・気象）の検証・結合を担う再利用可能な基盤領域（`src/infrastructure/ingestion/`）。 |
| 固有ドメイン領域 | Solar & SPC Domain | 結合済み時系列から月次比較・物理モデル・季節調整・SPC 異常検知を算出する業務ロジック領域（`src/domain/`）。 |
| 永続化なし（ステートレス） | Stateless / No Persistence | DB やローカル保存を持たず、起動・リロードのたびにユーザーが CSV を渡し直す運用方針。 |
| 仕様駆動開発（SDD） | Spec-Driven Development | `docs/`（永続的ドキュメント）と `.steering/`（作業単位ドキュメント）を正本として設計・実装・検証を進める開発手法。 |

---

## 3. UI/UX・画面状態用語

| 日本語用語 | 英語表記 | コード上の命名例 | 定義 |
|:---|:---|:---|:---|
| エリア A（データ読み込みバー） | Upload Area (2-Slot) | `upload_area` | 2 スロット（①発電量 CSV／②気象 CSV）の D&D・フォルダ選択・読込サマリ・使い方・詳細設定ボタン・警告を配置する共通ヘッダー。 |
| エリア B1（設備健全性サマリー） | Health Summary | `health_summary` | 異常モニタリング上部。対象期間・最新週効率・効率低下確定件数・現在の状態（直近 4 週基準 3 段階）を表示。 |
| エリア B2（要確認の検知一覧） | Anomaly Event List | `anomaly_event_list` | 異常モニタリング左ペイン。集約済み異常イベントの時間順（新しい順）リスト。選択で C と D へ連動。 |
| エリア C（全体俯瞰タイムライン） | Efficiency Timeline | `efficiency_timeline` | 異常モニタリング右ペイン。週次発電効率グラフ＋密着 3 種別イベント帯・表示切替バー・注意書き・読み方ガイドを配置。 |
| エリア D（イベント詳細診断） | Anomaly Drilldown (52w) | `anomaly_drilldown` | イベント選択時に C 直下へ展開する 52 週ズーム診断（種別別基準線・2 水準段差・実発電量重ね・定量影響カード・因果メモ）。 |
| エリア E（月次経年比較ビュー） | Monthly Comparison Tab | `monthly_comparison`, `continuous_chart`, `daily_drilldown`, `annual_table` | タブ 2（既存ベース機能）。月次基準レンジ・±20% ヒートマップ・連続時系列／12 か月合計・日次詳細・年別数値を配置。 |
| エリア F（詳細設定パネル） | Settings Drawer | `settings_drawer` | ヘッダー右端ボタンから開閉する裏画面ドロワー。設備定数・Phase I・SPC パラメータの確認・変更・既定値リセットを行う。 |
| 選択イベント ID | Selected Event ID | `selected_event_id` | 異常モニタリング側（B2/C/D）で共有する選択中イベントの識別子。月次比較側（`selected_ym`）とは独立。 |
| 注目年・選択年月 | Focus Year / Selected YM | `focus_year`, `selected_ym` | 月次比較ビュー（E）側で共有する注目年・選択年月。異常モニタリング側とは干渉しない。 |
| 飽和レンジ | Saturation Range | `HEATMAP_SATURATION_RATIO` | ヒートマップの発散配色で濃淡が上限に達する基準差の閾値（確定値 `±20%` = `0.20`）。 |
| 発電量のみ状態 | Power-Only Ready | `result.anomaly is None` | 発電量 CSV のみ投入済み・気象 CSV 未投入の状態。タブ 2（E）を自動表示し、タブ 1 に気象データ追加案内を表示。 |
| 一部除外（警告）／全件失敗（エラー） | Partial / Error | `status="partial"` / `"error"` | 一部除外は正常ファイルのみで続行＋閉じられない警告常時表示。全件失敗は既存表示を維持したままエラー通知。 |

---

## 4. 英語・日本語対応およびコード上の命名統一ルール

コード・DTO・テスト・ドキュメント間で同義語の揺れを防ぐため、以下の表記を標準とする。

| 概念 | 採用する識別子 | 避ける表記（揺れ防止） |
|:---|:---|:---|
| 発電量（実測／理論／期待） | `kwh` / `actual_kwh` / `theoretical_kwh` / `expected_kwh` | `power`, `generation`, `pred_kwh`, `est_kwh` |
| 発電効率（未調整／季節調整後） | `efficiency` / `sa_efficiency` | `eff`, `ratio`, `pr`, `performance_ratio` |
| 効率の内部表現 | 無次元小数（例：`0.8926` = `89.26%`） | パーセント値（`89.26`）をバックエンド DTO へ混在させること |
| 効率差（パーセントポイント） | `diff_pt`（例：`-4.2` pt = `-0.042 × 100`） | `diff_eff`, `delta_pct`（比率の `diff_ratio` と混同させない） |
| 比率の内部表現 | 小数（例：`-0.20` = `-20.0%`） | パーセント値（`-20.0`）をバックエンド DTO へ混在させること |
| SPC 手法識別子 | `method`: `"t2"` / `"ewma"` / `"cpd"` | `"T2"`, `"SS-EWMA"`, `"change_point"`, `"shift"`（UI ラベルは Presenter で変換） |
| 異常方向・判定レベル | `direction`: `"lower"` / `"upper"`、`level`: `"alarm"` / `"warn"` | `"down"`/`"up"`, `"critical"`/`"warning"` |
| 週代表日・変化点日 | `week_mid_date`, `tau_date`（`YYYY-MM-DD`） | `week_date`, `cp_date`, `change_date` |
| 完全月・完全日フラグ | `complete` | `is_full`, `valid_month` |
| 同月基準・基準差・前年比 | `baseline`, `diff_ratio`, `yoy_ratio` | `ref`, `diff_pct`, `yoy` |
| 除外ファイル・理由 | `excluded`, `cause`, `fix`, `exclude_reason` | `invalid`, `error_msg`, `reason_text` |
| 選択状態 | `selected_event_id`, `focus_year`, `selected_ym` | `active_event`, `current_month`, `picked_ym` |
