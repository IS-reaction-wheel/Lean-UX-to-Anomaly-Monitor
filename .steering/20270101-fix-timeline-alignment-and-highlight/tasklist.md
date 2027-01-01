# 全体推移の軸揃え・選択強調改善・シェード精度・しきい値開示 タスクリスト（tasklist.md）

> **作業単位**：`.steering/20270101-fix-timeline-alignment-and-highlight/`

---

## タスク一覧

- [x] **T-1**：`src/application/dto.py` に `AppliedThresholds` を追加し、`AnomalyAnalysisResult.thresholds` を後方互換で拡張する
- [x] **T-2**：`src/application/use_cases/analyze_solar_data.py` で現在の設定に基づく適用しきい値（SS-EWMA・CPD 窓端）を算出し `thresholds` へ格納する
- [x] **T-3**：`src/presentation/presenters/anomaly_chart_options.py` を改修する（上下 `grid` 左余白 `112` 統一、`ev.week_dates` の連続サブ区間ごとのシェード分割、下段イベント帯の選択区間 `markArea` ハイライト枠追加）
- [x] **T-4**：`src/presentation/presenters/anomaly_formatters.py`、`anomaly_drilldown.py`、`settings_drawer.py` で適用しきい値を段階開示（統計的根拠・詳細設定補足欄）へ表示する
- [x] **T-5**：単体テストを追加する（上下 `grid` の `left`/`right` 一致、離れた `week_dates` のサブ区間分割シェード＆下段選択 `markArea`、`AppliedThresholds` の DTO 設定・統計的根拠文言への反映）
- [x] **T-6**：品質ゲート 4 コマンド（`ruff check` / `ruff format --check` / `mypy` / `pytest`）を実行し全通過を確認する
