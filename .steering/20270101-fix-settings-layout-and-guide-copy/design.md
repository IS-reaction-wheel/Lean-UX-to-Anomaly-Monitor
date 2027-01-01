# 詳細設定レイアウト崩れ・読み方ガイド整合・計算定義文言改善 設計書（design.md）

> **作業単位**：`.steering/20270101-fix-settings-layout-and-guide-copy/`  
> **参照**：`requirements.md`

---

## 1. 詳細設計

### 1.1 BUG-1：詳細設定ドロワーの横スクロール解消（`settings_drawer.py`）
- `ui.card` に `w-[420px] max-w-[95vw] h-full bg-white p-5 flex flex-col flex-nowrap overflow-hidden` を適用する。
- 中央の入力コンテナ `ui.column` に `w-full flex-1 min-h-0 overflow-y-auto overflow-x-hidden pr-1 gap-3` を適用し、長文説明や数値欄が横へはみ出さないよう `break-words` を付与する。
- フッターのボタン行 `ui.row` に `w-full shrink-0 items-center justify-between pt-3 border-t border-slate-200` を適用し、常にドロワー下端へ固定する。
- `cpd_win_in` の `26` 選択肢ラベルを `"26 週（半年・SMC事前較正済み）"` へ修正する。

### 1.2 BUG-2：読み方ガイドからの数値パラメータ削除（`efficiency_timeline.py`）
- 読み方ガイド（展開式）の 3 行から個別パラメータ数値（`1 年内`・`26週`・`λ=0.10` 等）を排除し、設定値に依存しない簡潔な説明へ統一する：
  - `・水準変化（CPD 平均）：設定した監視期間内で、少し前と今の平均水準が一段変わったかを検知し変化点を示します。`
  - `・傾向ずれ（SS-EWMA 平均）：全期間の基準に対して、直近の傾向が持続的にずれていないかを検知します。`
  - `・突発値（逐次 T²・母数保護）：1 週だけ極端に外れた突発値を検知し、他手法の基準計算から自動除外します。`
- あわせて「現在の設定値は右上の「詳細設定」から確認・変更できます。」を 1 行添える。

### 1.3 BUG-3：「各指標の計算定義を見る」の平易化・1 行化（`anomaly_drilldown.py`）
- 340px 幅に各項目が 1 行で収まる平易な文言を、項目ごとの `ui.label`（`gap-0.5`）で配置する：
  - `・実発電量：この期間に実際に発電した合計`
  - `・期待発電量：天候・季節から見込まれる発電量`
  - `・差分：実発電量 − 期待発電量（マイナスがロス）`

---

## 2. 影響範囲

| 対象ファイル | 変更内容 |
|:---|:---|
| `src/presentation/components/settings_drawer.py` | 縦フレキシブル＋横スクロール禁止レイアウト、26 週ラベル修正 |
| `src/presentation/components/efficiency_timeline.py` | 読み方ガイドの数値を削除し設定非依存の簡潔文言へ統一 |
| `src/presentation/components/anomaly_drilldown.py` | 「各指標の計算定義を見る」を平易・各 1 行へ改善 |
