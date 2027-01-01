# タイムチャート変化点表示・選択解除ボタン・永続ドキュメント同期 要求定義書（requirements.md）

> **作業単位**：`.steering/20270101-timeline-changepoint-clear-and-docs-sync/`  
> **参照正本**：`docs/functional-design.md`、`docs/development-guidelines.md`、`ux/design-mock_anomaly.html`

---

## 1. 今回の作業の目的・背景

実機確認でのフィードバック（タイムチャート上の CPD 変化点表示、選択解除ボタンの追加、選択解除時の下段ハイライト枠残存バグ修正）に対応し、あわせてこれまでの UI/UX 改善で生じた永続的ドキュメント（`docs/`）との差分を同期する。

---

## 2. 修正・変更要求一覧

| ID | 要件・課題内容 | 要求される振る舞い（受け入れ条件） |
|:---|:---|:---|
| **REQ-1** | 全体推移タイムチャート（C）上での CPD 変化点 $`\hat{\tau}`$ 表示 | ・下段「直近 1 年の水準変化」トラックに、表示中 CPD 確定イベントの推定変化点 $`\hat{\tau}`$ を **白抜きダイヤ（イベント色枠）** で表示すること（視認性を損なわないよう過密化を避ける）。<br>・上段グラフには、選択中イベントが CPD のときに推定変化点 $`\hat{\tau}`$ の縦破線（ラベル付き）を表示すること。 |
| **REQ-2** | 全体推移タイムチャート（C）への［選択解除］ボタン追加および解除時のハイライト残存バグ修正 | ・イベント選択中のみ C エリア上部に［選択解除］ボタンを表示し、クリックで即座に選択解除（D を閉じ、B2/C のハイライトを解除）できること。<br>・ECharts の `markArea` / `markLine` を空にする際も `"data": []` を明示指定し、選択解除後に前の青枠・網掛けが一切残らないこと。 |
| **REQ-3** | これまでのバグ修正・仕様改善に伴う永続的ドキュメント（`docs/`）の同期 | ・`docs/functional-design.md` の DTO（`AppliedThresholds`）、`DashboardState`（`list_show_upper`, `list_show_warn`, `drilldown_show_kwh`）、およびコンポーネント設計（B2 独立フィルタ・C 変化点表示＆選択解除＆インプレース更新・D/F しきい値開示）を最新実装へ同期すること。<br>・`docs/development-guidelines.md` の NiceGUI 固有規約へ、インプレース `chart.update()` および ECharts 空 `data: []` 指定の知見を追記すること。 |

---

## 3. 制約事項

- クリーンアーキテクチャの依存ルール（AST テスト）および既存テスト 63 件を維持し、REQ-1/REQ-2 に対応する単体テストを追加すること。
- 変更完了後は品質ゲート 4 コマンド（`ruff check` / `ruff format --check` / `mypy` / `pytest`）すべてエラー 0 件を確認すること。
- Git の書き込み操作は自動実行しないこと。
