# イベント帯選択色・監視窓幅反映・注意レベル既定値変更 設計書（design.md）

> **作業単位**：`.steering/20270101-fix-band-color-window-and-warn-alpha/`  
> **参照**：`requirements.md`、`docs/functional-design.md`、`docs/architecture.md`

---

## 1. 詳細設計

### 1.1 REQ-1：下段イベント帯の選択バー黒潰れ解消
- **対象**：`src/presentation/presenters/anomaly_chart_options.py`（`build_timeline_options`）
- **原因**：`is_selected` 時の `band_points` マーカーに `"borderColor": "#111827", "borderWidth": 2` を設定していたため、連続する週（例：27 週連続）の `roundRect` が密集した際に黒枠同士が重なってバー全体が真っ黒に見えていた。
- **対策**：
  - 選択時も `borderWidth: 0`（黒枠を付けない）とし、マーカー本体の色（赤 `#DC2626`／青 `#2563EB`／黄 `#D97706`）をそのまま維持する。
  - 選択中の識別は ① マーカーサイズを縦方向に強調（`[9, 13]` vs 非選択 `[7, 8]`）、② 非選択イベントをやや控えめな不透明度（`0.65`、選択中は `1.0`）に下げて選択イベントを浮き立たせる、③ 上段グラフの濃い網掛け（`alpha=0.22`）で行う。

### 1.2 REQ-2：詳細設定（監視窓幅・その他パラメータ）の確実な再計算反映
- **対象**：`src/presentation/components/settings_drawer.py`、`src/presentation/pages/dashboard.py`
- **原因**：`dashboard.py` の `open_settings()` で、`async def _execute_analysis(...)` を `ui.timer(0.01, lambda: _execute_analysis(...), once=True)` に渡していたため、コルーチンオブジェクトが生成されるだけで `await` されず、設定変更（監視窓幅 26/52/104 週を含むすべての詳細設定適用・リセット）が一切実行されていなかった。
- **対策**：
  - `render_settings_dialog` の `on_apply` / `on_reset` コールバック型を `Callable[[AnalysisConfig], Awaitable[None] | None]` / `Callable[[], Awaitable[None] | None]`（または `dashboard.py` 側で `async def _apply` / `async def _reset` を直接 `ui.button(..., on_click=...)` へ渡す形）に変更し、`await _execute_analysis(...)` を確実に実行する。
  - さらに `settings_drawer.py` で `cpd_win_in.value` が整数（`26`, `52`, `104`）として確実に受け渡されることを明示検証する。
  - E2E / ユースケース単体テストで `cpd_window_weeks` を `52` → `104` や `26` に変更した際に結果の `config.cpd_window_weeks` および検知結果が変化することを自動テストで担保する。

### 1.3 REQ-3：注意レベル $`\alpha_{\mathrm{warn}}`$ 選択肢（`0.05`, `0.03`, `0.01`）・既定値 `0.01` 化と較正テーブル整備
- **対象**：
  - `src/domain/models.py`：`SpcParams.alpha_warn: float = 0.01`
  - `src/application/dto.py`：`AnalysisConfig.alpha_warn: float = 0.01`
  - `src/domain/services/stat_distributions.py`：
    - `_EWMA_STATIC_LIMITS` に `(lam, 0.01)` と `(lam, 0.03)`（$`\lambda \in \{0.05, 0.10, 0.20\}`$）のモンテカルロ較正済み静的限界値を追加。
    - `_CPD_MEAN_SMC_WARN_001`（$`\alpha = 0.01, n = 10 \dots 104`$）と `_CPD_MEAN_SMC_WARN_003`（$`\alpha = 0.03, n = 10 \dots 104`$）の SMC 事前較正済みテーブルを追加し、`get_cpd_limits(window_weeks, alpha)` で `0.005` / `0.01` / `0.03` / `0.05` すべてを正確な固定テーブルから返す。
  - `src/presentation/components/settings_drawer.py`：
    - 注意レベル選択肢を `{0.01: "0.01（既定：ARL0=100週）", 0.03: "0.03（やや敏感：ARL0=33週）", 0.05: "0.05（敏感：ARL0=20週）"}` に更新。
  - `docs/`（`product-requirements.md`, `functional-design.md`, `architecture.md`, `glossary.md`）：注意レベル既定値の記載を `0.01`（選択肢 `0.01 / 0.03 / 0.05`）へ整合更新。

---

## 2. 影響範囲

| 層 / 対象 | ファイル |
|:---|:---|
| Domain 層 | `src/domain/models.py`, `src/domain/services/stat_distributions.py` |
| Application 層 | `src/application/dto.py` |
| Presentation 層 | `src/presentation/presenters/anomaly_chart_options.py`, `src/presentation/components/settings_drawer.py`, `src/presentation/pages/dashboard.py` |
| Tests | `tests/domain/test_anomaly_domain.py`, `tests/application/test_analyze_solar_data.py`, `tests/presentation/test_anomaly_presenters.py` |
| 永続ドキュメント | `docs/product-requirements.md`, `docs/functional-design.md`, `docs/architecture.md`, `docs/glossary.md` |
