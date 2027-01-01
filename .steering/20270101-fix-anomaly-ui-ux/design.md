# 異常モニタリング UI/UX 改善・不具合修正 設計書（design.md）

> **作業単位**：`.steering/20270101-fix-anomaly-ui-ux/`  
> **参照**：`requirements.md`、`docs/functional-design.md`、`ux/design-mock_anomaly.html`

---

## 1. 変更アプローチ

Presentation 層（`state.py`, `presenters/anomaly_chart_options.py`, `components/`, `pages/dashboard.py`）のみの変更で完結させ、Domain / Application / Infrastructure 層には一切手を加えない。

### 1.1 FIX-1：気象データ先行アップロード時の操作ロック解消
- **原因**：`handle_begin_upload` が `state.is_loading = True` を設定した後、`_execute_analysis` が `if not power_files:` で早期 `return` し、`is_loading = False` と `weather_upload.reset()` を実行していなかった。
- **対策**：`if not power_files:` 分岐内で `state.is_loading = False`・`weather_upload.reset()`・`upload_section.refresh()` を確実に実行する。

### 1.2 FIX-2：ボタン操作・季節調整切替時の画面全体リフレッシュ・スクロール飛び解消
- **原因**：`anomaly_section` 1 つの `@ui.refreshable` で `B1 + B2 + C + D` を丸ごと再構築していたため、ボタンを押すたびに DOM 全体が一瞬破棄されてページ高さが縮み、ブラウザが最上部へスクロールしていた。
- **対策（2 段階の最適化）**：
  1. `dashboard.py` の `@ui.refreshable` をエリア単位（`summary_section` [B1] / `event_list_section` [B2] / `timeline_section` [C] / `drilldown_section` [D]）へ分割し、不要なエリアを一切再構築しない。
  2. さらに **C（全体俯瞰）の指標切替・上振れ／注意／3 種別トグル** および **D（詳細診断）の季節調整後／未調整・実発電量重ねトグル** では、コンテナごと `.refresh()` するのではなく、**生成済み `ui.echart` インスタンスの `options` を差し替えて `chart.update()` する（インプレース更新）**＋ボタンの active クラスのみ切り替えることで、DOM 高さを一切変化させずスクロール位置を 100% 維持する。

### 1.3 FIX-3 / FIX-4 / FIX-5：ECharts 色・網掛け・バー選択・ラベル重なり修正
- `src/presentation/presenters/anomaly_chart_options.py` を以下へ改修：
  - **方向・レベル連動色**：下側確定＝赤 `#DC2626`、上側確定＝青 `#2563EB`、注意＝アンバー `#D97706`。D の 2 水準線・変化点 `markLine`・選択区間 `markArea` をすべてイベント色へ統一。
  - **1 週イベント網掛け（FIX-4）**：カテゴリ軸で同一点 `start_date == end_date` を指定すると幅 0px になるため、数値インデックス幅 `max(0.0, idx - 0.45)` 〜 `idx + 0.45` の `markArea` で 1 週イベントも確実に網掛け表示する。
  - **バー黒化＆デフォルト色混入防止（FIX-5）**：全系列に `itemStyle.color`・`lineStyle.color` を明示し、バーには `emphasis: {"disabled": True}`・`select: {"disabled": True}` を設定。週次実発電量バーはモック準拠で `show_kwh: bool = False`（チェックボックス切替・既定 OFF）とする。
  - **ラベル重なり解消**：`grid.top = 48`、`legend` を上部中央寄せ、`markArea.label.show = False` とする。

### 1.4 FIX-6：B2 検知一覧の「上振れ」「注意（軽微）」独立フィルタ
- `DashboardState` の `event_list_filter` を廃止し、`list_show_upper: bool = False` と `list_show_warn: bool = False` の独立 2 フラグへ変更する。
- B2 では「効率低下（確定）」を常に基本表示とし、ヘッダー部に「＋上振れ」「＋軽微(注意)」の独立トグルを配置する。

### 1.5 FIX-7：デザインモック（`ux/design-mock_anomaly.html`）準拠の表層統一
- **ヘッダー**：モック準拠の「? 使い方」ダイアログボタン＋「⚙ 詳細設定」ボタンを配置。
- **2 ビュー切替タブ**：下線タブスタイル（`異常モニタリング`＋赤件数バッジ／`月次経年比較（既存ベース機能）`）＋右端カスタム設定ピル。
- **B1（健全性サマリー）**：4 枚独立 KPI カード（①現在の状態：状態別の背景色＋ドット＋補足、②異常検知件数（低下側）、③最新週の発電効率、④監視対象期間）。
- **B2（検知一覧）**：選択カードの枠色をイベント方向・レベル（赤／青／黄）に合わせる。
- **D（詳細診断）**：モック準拠の定量影響カード（実発電量合計・期待発電量合計・差分 kWh・平均効率変化＋計算定義の折りたたみ）＋「この期間に合流している検知結果」＋「統計的根拠・専門指標を見る」。

---

## 2. 影響範囲

| 対象ファイル | 変更内容 |
|:---|:---|
| `src/presentation/state.py` | `drilldown_show_kwh`, `list_show_upper`, `list_show_warn` 追加（`event_list_filter` 置換） |
| `src/presentation/presenters/anomaly_chart_options.py` | 方向別色統一、`idx ± 0.45` 網掛け、バー強調無効化、`show_kwh` 切替、凡例・余白調整 |
| `src/presentation/components/health_summary.py` | モック準拠の 4 枚独立 KPI カード化 |
| `src/presentation/components/anomaly_event_list.py` | 「上振れ」「注意(軽微)」独立チェックボックス化、方向別選択枠色 |
| `src/presentation/components/efficiency_timeline.py` | 指標・フィルタ操作時の `chart.update()` インプレース更新（スクロール維持） |
| `src/presentation/components/anomaly_drilldown.py` | 指標・実発電量重ね操作時の `chart.update()` インプレース更新、モック準拠定量影響カード |
| `src/presentation/pages/dashboard.py` | FIX-1 解消、エリア別 `@ui.refreshable` 分割、モック準拠下線タブ＆「? 使い方」ダイアログ |
| `tests/presentation/test_anomaly_presenters.py` | 上振れ青色・1 週網掛け・`show_kwh` 切替の単体テスト追加 |
