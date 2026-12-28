# Lean-UX-to-Anomaly-Monitor
[Lean-UX-to-Code](https://github.com/IS-reaction-wheel/Lean-UX-to-Code)の続編です。
- 引き続き、太陽光発電データ（1時間間隔）を題材に利用。
- 経年劣化に対し、統計的工程管理（SPC）ベースの異常検知機能を追加。
- 発電量の経年劣化の定量化を行うには、天候の影響を取り除く必要があり、これに伴うコアロジックを追加。
- 前回同様、Lean UX キャンバス起点でソフトウェアの機能追加を実施。

**デザインモック：TBD（クリックで操作可能なモックを開く）**

[![デザインモック（クリックで操作可能なモックを開く）](ux/design-mock.png)](https://is-reaction-wheel.github.io/Lean-UX-to-Code/ux/design-mock.html)

## 開発の進め方
- [前リポジトリ](https://github.com/IS-reaction-wheel/Lean-UX-to-Code)に対する機能追加として、異常検知を実装する。
    > 仕様駆動開発のドキュメント一式（永続的ドキュメント、ステアリングファイル, UX など設計書、バックエンド確認用 `notebook` など）、`src`/`test` コードを引き継いで実装を行う。

## 目標と実行結果
1. `notebook` による発電量の理論値算出のコアロジック確認。
    - TBD。
1. `notebook` による異常検知アルゴリズムの動作確認。
    - TBD。
3. VS Code 内での Lean UX キャンバスの作成。
    - TBD。
4. UI の要件定義と情報設計。
    - TBD
5. VS Code 内での[デザインモック](https://is-reaction-wheel.github.io/Lean-UX-to-Code/ux/design-mock.html)の作成。
    - TBD
6. フロントエンド部分の事前検証。
   - TBD
7. 仕様駆動開発（SDD）によるフロントエンド + バックエンドの実装。
   - TBD
8. `PyInstaller` によるパッケージ化。
   - TBD

## フォルダ・ファイル構成
|フォルダ・ファイル|説明|備考|
|:---|:---|:---|
|app/|アプリを起動するスクリプト|-|
|data/|太陽光発電データ（csv）|GitHubには未アップロード|
|docs/|永続的ドキュメント（仕様書）|-|
|dummy_data/|動作確認用のダミー太陽光発電データ（csv）|2022〜2025年のサンプル4ファイル|
|notebook/|各実装要素の確認、兼、仕様駆動開発の仕様書|-|
|prompts_SDD/|UX/UI 検討・仕様駆動開発のドキュメント作成指示プロンプト|-|
|src/|主要な実装コード（Clean Architecture）|-|
|tests/|単体テスト・統合テストコード|-|
|ux/|Lean UX, 要件定義, 情報設計, デザインモック|-|
|README.md|本リポジトリの概要|-|

> `dummy_data/` には、アプリの動作をお試し頂くためのサンプルデータを置いています。本アプリでは `発電量(kwh)` のみを使用するため、`消費量(kwh)`・`売電量(kwh)`・`買電量(kwh)` は一律 `0.00` としています。

## 環境
- 開発環境：Windows / Python / VS Code / Antigravity

## アプリの起動・Windows 実行ファイル（`.exe`）ビルド手順：TBD

### 開発環境での起動
```powershell
uv run python app/main.py
```
空きポート（既定開始ポート `8080`）を自動取得し、ローカル URL と終了方法をコンソールへ表示したうえで既定ブラウザ（Microsoft Edge）を自動起動します。

### Windows 実行ファイル（`.exe`）のビルド
`.venv` 内の `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `pytest`, `mypy` 等）を巻き込まないよう、`uv run --isolated --no-dev --with pyinstaller` を使用して `--onedir` 形式でビルドします。

```powershell
uv run --isolated --no-dev --with pyinstaller pyinstaller `
  --noconfirm `
  --clean `
  --onedir `
  --console `
  --name SolarPowerChecker `
  --paths . `
  --collect-all nicegui `
  app/main.py
```

- **出力先**：`dist/SolarPowerChecker/SolarPowerChecker.exe`（フォルダ一式）
- **起動方法**：`SolarPowerChecker.exe` をダブルクリックするとコンソールウィンドウが開き、既定ブラウザが自動起動します。
- **終了方法**：開いたコンソールウィンドウを閉じるか、コンソール上で `Ctrl+C` を押してください。

## 技術ブログ（Zenn）
1. [TBD](https://zenn.dev/is_rw/articles/TBD)
2. [Lean UX to Code：UX と仕様駆動開発（SDD）で UI をロジカルに素早く構築する](https://zenn.dev/is_rw/articles/3c25181082e029)

## 参考文献
1. [Peihua Qiu, Introduction to Statistical Process Control, CRC Press, 2014](https://www.routledge.com/Introduction-to-Statistical-Process-Control/Qiu/p/book/9781439847992)
