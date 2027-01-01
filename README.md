# Lean-UX-to-Anomaly-Monitor
[Lean-UX-to-Code](https://github.com/IS-reaction-wheel/Lean-UX-to-Code) の続編です。
- 引き続き、太陽光発電データ（1時間間隔）を題材に利用。
- 経年劣化に対し、統計的工程管理（SPC：Statistical Process Control）ベースの異常検知機能を追加。
- 発電量の経年劣化の定量化を行うには、天候の影響を取り除く必要があり、これに伴うコアロジックを追加。
- 前回同様、Lean UX キャンバス起点でソフトウェアの機能追加を実施。

**デザインモック（クリックで操作可能なモックを開く）**

[![デザインモック（クリックで操作可能なモックを開く）](ux/design-mock_anomaly.png)](https://is-reaction-wheel.github.io/Lean-UX-to-Anomaly-Monitor/ux/design-mock_anomaly.html)

## 開発の進め方
- [前リポジトリ](https://github.com/IS-reaction-wheel/Lean-UX-to-Code)に対する機能追加として、異常検知を実装する。
    > 仕様駆動開発のドキュメント一式（永続的ドキュメント、ステアリングファイル, UX など設計書、バックエンド確認用 `notebook` など）、`src`/`test` コードを引き継いで実装を行う。

## 目標と実行結果
1. `notebook` による発電量の理論値算出のコアロジック確認。（[指示プロンプト](prompts_SDD/create_weather_normalization_validation.md)）
    > 横浜地方気象台の気象データを使用する。

    > ロジックの詳細は [`notebook`](notebook/weather_normalization_validation.ipynb) 参照。

    > 確認結果は[レポート](notebook/weather-normalization-validation-report.md)を参照。
    - 水平面・大気外全天日射量 $`H_0`$ と可照時間 $`N_0`$ の理論値計算。
        > 太陽位置・大気外日射の理論値計算は Spencer 式（1971）を使用。その日次積分は解析解による。
    - 日照率から水平面実日射量 $`H`$ への補正。
        > 近藤ほか（1991）（参考文献 5）を使用。
    - 太陽光パネル設置角度に対する斜面全天日射量 $`H_T`$ の計算。
        > Erbs 日次直散分離モデル + Liu–Jordan 等方性斜面日射モデルを使用。
    - 太陽光発電量の温度補正値 $`\hat{E}`$ の計算。
        > JIS C 8907 による。
    > 各種グラフを整理したところ、太陽光発電設備の健全性確認（異常検知）としては、週次で**発電効率 = 発電量実測 / 理論値**をモニタリングすることが良さそう。日次に対しては 7日平均で外乱ノイズを抑制する形になる。なお、月次モニタリングでは検出が遅すぎる。

    > ただし、データには、冬に発電効率が減少、夏に発電効率が上昇する季節性変動が見られており、健全性確認データとしては季節調整を行った方が良さそう。毎年同程度の季節変動が発生しているので、設備まわり（設置条件や物理特性など）の系統誤差なのではないかと思われる。
2. `notebook` によるデータの季節調整方法の検討。
    - 検討の結果、調和回帰（次数2）での乗法季節調整を採用する。
        > [指示プロンプト](prompts_SDD/create_seasonal_adjustment_validation.md), [`notebook`](notebook/seasonal_adjustment_validation.ipynb), [レポート](notebook/seasonal-adjustment-validation-report.md)。
3. `notebook` による異常検知アルゴリズムの動作確認。
    - $`T^2`$ 統計量（ $`T^2`$ ）, Self-Starting EWMA（SS-EWMA）, Change-Point Detection（CPD）を試行。
    - 逐次平均、逐次分散値を基準に、異常の有無をオンライン検知する。
    - 確認の結果、いずれも異常検知アルゴリズムとして採用する。それぞれ役割が異なる。
        > [指示プロンプト-1](prompts_SDD/create_spc_validation.md), [指示プロンプト-2](prompts_SDD/mod_spc_validation.md), [`notebook`](notebook/spc_anomaly_detection_validation.ipynb), [レポート](notebook/spc-anomaly-detection-validation-report.md)。
        - **$`T^2`$：今この 1 点だけ変**
          > 全期間を通した基準（逐次平均値など）に対して、今が外れ値かどうかを判定する。
        - **SS-EWMA：いつもと違う**
          > 全期間を通した基準（逐次平均値など）に対して、直近の所定期間（平滑化係数 $`\lambda`$ で調整）の傾向がずれているかを判定する。
        - **CPD：少し前と今が違う**
          > 設定したスライディング窓の区間内で、データがシフトしているか ≒ 前半と後半の 2 水準（2水準の平均値）に分けられるかを判定する。
    - [**上記を整理した異常検知可視化のユースケース例**](notebook/anomaly_detection_overview.ipynb)[（指示プロンプト）](prompts_SDD/create_anomaly_detection_overview.md)
        > ただし、まだ、図が直感的に読み取りにくいので、後段の UI 設計パートでのブラッシュアップが必要。
4. VS Code 内での Lean UX キャンバスの作成。
    - [前リポジトリ](https://github.com/IS-reaction-wheel/Lean-UX-to-Code)と同様に、[Lean UX キャンバス](ux/lean-ux-canvas_anomaly.md)を作成。
5. UI の要件定義と情報設計。
    - [前リポジトリ](https://github.com/IS-reaction-wheel/Lean-UX-to-Code)と同様に、[要件定義](ux/scope-requirements_anomaly.md), [情報設計書とワイヤーフレーム](ux/information-architecture_anomaly.md)を作成。
6. VS Code 内での[デザインモック](https://is-reaction-wheel.github.io/Lean-UX-to-Anomaly-Monitor/ux/design-mock_anomaly.html)の作成。
    - [前リポジトリ](https://github.com/IS-reaction-wheel/Lean-UX-to-Code)と同様に、デザインモックを作成。
7. 仕様駆動開発（SDD）によるフロントエンド + バックエンドの実装。
    - [前リポジトリ](https://github.com/IS-reaction-wheel/Lean-UX-to-Code)と同様に、仕様駆動開発を実施。
    - 前回との違いは、**機能追加**であること。ソフトウェアアーキテクチャに、クリーンアーキテクチャを採用しているので、仕様駆動開発が破綻せずに、機能追加を実現できる。
    - なお、機能追加後、UI のデバッグのための修正を繰り返しているが、とくに破綻せず修正を終えられている。
8. `PyInstaller` によるパッケージ化。
    - [前リポジトリ](https://github.com/IS-reaction-wheel/Lean-UX-to-Code)と同様に、完成済みの太陽光発電 異常モニターを、Python 環境の操作なしにダブルクリックで起動できる Windows 向け実行ファイル（`.exe`）としてパッケージング。

## フォルダ・ファイル構成
|フォルダ・ファイル|説明|備考|
|:---|:---|:---|
|app/|アプリを起動するスクリプト|-|
|data/|太陽光発電データ（csv）|GitHubには未アップロード|
|docs/|永続的ドキュメント（仕様書）|-|
|dummy_data/|動作確認用のダミーデータ（発電量・気象 csv）|2019〜2025年のサンプル各7ファイル（擬似異常シナリオ入り）|
|notebook/|各実装要素の確認、兼、仕様駆動開発の仕様書|-|
|prompts_SDD/|UX/UI 検討・仕様駆動開発のドキュメント作成指示プロンプト|-|
|src/|主要な実装コード（Clean Architecture）|-|
|tests/|単体テスト・統合テストコード|-|
|ux/|Lean UX, 要件定義, 情報設計, デザインモック|-|
|README.md|本リポジトリの概要|-|

> `dummy_data/` には、アプリの動作をお試し頂くための 2019〜2025 年の合成サンプルデータ（`power_generation/`：発電量 CSV 7 ファイル、`weather_yokohama/`：気象 CSV 7 ファイル）を置いています。既定の基準期間（Phase I: 2019〜2021 年）および Phase II（2022〜2025 年）の擬似異常シナリオ（$`T^2`$・SS-EWMA・CPD の各検知パターン）を含んでおり、設定変更なしで異常モニタリングと月次経年比較の両方を体験できます。なお、発電量 CSV では `発電量(kwh)` のみを使用するため、`消費量(kwh)`・`売電量(kwh)`・`買電量(kwh)` は一律 `0.00` としています。

## 環境
- 開発環境：Windows / Python / VS Code / Antigravity

## アプリの起動・Windows 実行ファイル（`.exe`）ビルド手順

### 開発環境での起動
```powershell
uv run python app/main.py
```
空きポート（既定開始ポート `8080`）を自動取得し、ローカル URL と終了方法をコンソールへ表示したうえで既定ブラウザ（Microsoft Edge）を自動起動します。

### Windows 実行ファイル（`.exe`）のビルド
`.venv` 内の `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `scipy`, `statsmodels`, `pytest`, `mypy` 等）を巻き込まないよう、`uv run --isolated --no-dev --with pyinstaller` を使用して `--onedir` 形式でビルドします。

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

- **出力先**：`dist/SolarAnomalyMonitor/SolarAnomalyMonitor.exe`（フォルダ一式）
- **起動方法**：`SolarAnomalyMonitor.exe` をダブルクリックするとコンソールウィンドウが開き、既定ブラウザが自動起動します。
- **終了方法**：開いたコンソールウィンドウを閉じるか、コンソール上で `Ctrl+C` を押してください。

## 技術ブログ（Zenn）
1. [Lean UX × 異常検知：既存アプリに統計的異常検知UIを仕様駆動開発で統合](https://zenn.dev/is_rw/articles/5f2f1f25f719ff)
2. [Lean UX to Code：UX と仕様駆動開発（SDD）で UI をロジカルに素早く構築する](https://zenn.dev/is_rw/articles/3c25181082e029)

## 参考文献
### 異常検知（統計的工程管理（SPC：Statistical Process Control））
1. [Peihua Qiu, Introduction to Statistical Process Control, CRC Press, 2014](https://www.routledge.com/Introduction-to-Statistical-Process-Control/Qiu/p/book/9781439847992)

### 太陽光発電量のドメイン情報

#### 水平面・大気外全天日射量 $`H_0`$ と可照時間 $`N_0`$ の理論値計算
2. [NOAA Global Monitoring Laboratory, "General Solar Position Calculations" (solareqns.PDF)](https://gml.noaa.gov/grad/solcalc/solareqns.PDF)
    > 太陽赤緯 $`\delta`$ および年角 $`\Gamma`$ の式。ページ階層：[NOAA Solar Calculator](https://gml.noaa.gov/grad/solcalc/) → [Solar Calculator Links](https://gml.noaa.gov/grad/solcalc/sollinks.html) → Low Accuracy Equations in PDF format（[solareqns.PDF](https://gml.noaa.gov/grad/solcalc/solareqns.PDF)）。
3. [Bird, Richard E., and Carol Riordan. "Simple solar spectral model for direct and diffuse irradiance on horizontal and tilted planes at the earth's surface for cloudless atmospheres." Journal of climate and applied meteorology (1986): 87-97.](https://journals.ametsoc.org/view/journals/apme/25/1/1520-0450_1986_025_0087_sssmfd_2_0_co_2.xml)（NREL 技術レポート [SERI/TR-215-2436, 1984](https://digital.library.unt.edu/ark:/67531/metadc1101066/)）
    > 地心太陽距離補正係数 $`E_0 = (r_0 / r)^2`$ の式。
4. [Allen, Richard G., et al. "Crop evapotranspiration-Guidelines for computing crop water requirements-FAO Irrigation and drainage paper 56." Fao, rome 300.9 (1998): D05109.](https://www.fao.org/4/x0490e/x0490e00.htm#Contents)
    > 日次積分の解析解：[chapter 3 Eq.21](https://www.fao.org/4/x0490e/x0490e07.htm)

#### 日照率から水平面実日射量 $`H`$ への補正
5. [近藤純正, 中村亘, 山崎剛. "日射量および下向き大気放射量の推定." 天気 38.1 (1991): 41-48.](https://www.metsoc.jp/tenki/pdf/1991/1991_01_0041.pdf)

#### 太陽光パネル設置角度に対する斜面全天日射量 $`H_T`$ の計算
6. [Berrizbeitia, Saioa Etxebarria, Eulalia Jadraque Gago, and Tariq Muneer. "Empirical models for the estimation of solar sky-diffuse radiation. A review and experimental analysis." Energies 13.3 (2020): 701.](https://www.mdpi.com/1996-1073/13/3/701)
7. [Klein, S. A. Calculation of monthly average insolation on tilted surfaces. No. CONF-760842-15. Wisconsin Univ., Madison (USA). Solar Energy Lab., 1976.](https://www.osti.gov/biblio/7127276)
