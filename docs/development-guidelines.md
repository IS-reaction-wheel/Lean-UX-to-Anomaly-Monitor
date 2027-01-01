# 開発ガイドライン（Development Guidelines）

> **ドキュメントの位置づけ（SSOT）**  
> 本書は、本プロジェクト（Anomaly Monitor）における「**コーディング規約・命名規則・スタイリング規約・ボトムアップ実装方針・テスト規約（AST 検証・事前検証からの委譲テストケース含む）・品質ゲート・Git 規約**」を定義する正本（Single Source of Truth）である。  
> クリーンアーキテクチャの層構造と依存ルールは `docs/architecture.md`、ファイル配置は `docs/repository-structure.md`、ドメイン用語の対訳は `docs/glossary.md` を参照すること。

---

## 1. コーディング規約

### 1.1 Python 基本規約
- **Python 3.12+ 記法**：`from __future__ import annotations` を先頭に置き、ユニオン型は `X | None`、組み込みジェネリクス（`list[T]`, `dict[K, V]`, `tuple[...]`）を使用する。
- **型ヒント必須**：すべての関数・メソッドの引数・戻り値、およびクラス属性に型ヒントを付与する。`Any` の使用は ECharts オプション辞書（`dict[str, Any]`）など外部ライブラリ境界のみに限定する。
- **Google スタイル Docstring 標準**：すべての公開モジュール・クラス・関数・メソッドに、Google スタイルの Docstring（要約・`Args:`・`Returns:`・必要に応じて `Raises:` / `Attributes:`）を日本語で記述する。
- **不変データ契約**：DTO（`src/application/dto.py`）およびドメイン値オブジェクト（`src/domain/models.py`）は `@dataclass(frozen=True)` を標準とし、副作用による状態破壊を防ぐ。

### 1.2 クリーンアーキテクチャ・疎結合・ボトムアップ実装ルール
- **依存方向の厳守（AST 自動検証）**：`docs/architecture.md` §1.2 の禁止 `import`（`domain` の外部依存ゼロ＝`pandas`/`nicegui`/`scipy`/`numpy`/`statsmodels` 禁止、`application` の `infrastructure`/`presentation`/`pandas` 禁止、`presentation` の `infrastructure`/`pandas` 禁止）は `tests/test_architecture_boundaries.py` の AST 解析テストで機械検証する。
- **ボトムアップ実装・層別テストの原則**：
  - 依存方向の内側から順に実装する：**Domain → Application → Infrastructure → Presentation 純粋関数（`presenters/`）→ UI コンポーネント・統合（Composition Root）**。
  - 全層を書き切ってから最後にまとめてテストするのではなく、**各層ごとに単体テスト・リント・型チェックを通過させてから次の層へ進む**。
- **事前検証コードの流用ルール**：`notebook/` 配下の検証コードおよび `ux/design-mock_anomaly.html` の知見・実装を流用する際は、必ず責務に対応する層・モジュールへ分解し、標準ライブラリ完結（`domain`）・型ヒント・Google スタイル Docstring を整えたうえで移植する。層をまたぐ密結合なコピー、`notebook/` からの直接 `import`、スコープ外ロジック（分散監視等）の持ち込みは禁止する。
- **ライブラリ追加ルール**：`pyproject.toml` に未登録のライブラリを追加したい場合は、勝手にインストールせず必ずユーザーへ目的と候補を提案して承認を得る。

### 1.3 NiceGUI（Presentation 層）固有のコーディング規約
事前検証（`notebook/frontend-validation-report.md`）および 2 スロット拡張設計を踏まえ、以下を厳守する。

1. **グローバル状態禁止**：画面状態（`DashboardState`）は必ず `@ui.page('/')` 関数内で生成し、モジュール直下に保持しない。
2. **ループ内 `lambda` の値束縛**：イベント一覧行・ヒートマップセル・ボタン等のイベントバインドをループ内で生成する際は、`lambda _, eid=ev.event_id: handler(eid)` のようにデフォルト引数で値を束縛する。
3. **2 スロット `ui.upload` と非同期ハンドラの安全制御**：
   - 発電量・気象それぞれ独立した非表示 `ui.upload`（`max_file_size=10MB`）を配置し、片側投入時は `DashboardState` に保持したもう片側のファイル群と合わせて再解析する。
   - 重い処理（CSV 投入・設定変更再計算）は必ず `await run.io_bound(...)` で実行し、`try / finally` で `is_loading` を確実に解除する。
   - `await` 後のすべての UI 操作（`ui.notify`, `.refresh()`, `.update()`, `upload.reset()`）は、`if not client.is_deleted: with client:` の中で実行する（スロット削除例外・処理中リロード例外の防止）。
   - `on_multi_upload` の先頭で `if state.is_loading: return` と書いて自前スキップしない（`on_begin_upload` 発火順との競合回避）。二重投入防止は Loading 中の UI 無効化で行う。
4. **XSS 防御**：`ui.html()` での生 HTML 組み立て（特にファイル名・ユーザー入力の埋め込み）は原則禁止とし、`ui.element(...)`＋Tailwind＋`.on('click', ...)` を使用する。
5. **スクロール維持と ECharts インプレース更新**：
   - 指標切替やフィルタ操作などチャート表示のみの変化では、`@ui.refreshable` で画面全体を再構築せず、既存 `ui.echart` インスタンスの `options` を更新して `chart.update()` する（DOM 高さ消失によるページ最上部へのスクロール飛びを防止）。
   - `chart.update()` で `markArea` / `markLine` を消去する際は空辞書 `{}` ではなく明示的に `{"silent": True, "data": []}` を渡す（ECharts のデフォルトマージ動作による前回ハイライトの残存防止）。
   - 非同期処理を呼び出すボタンハンドラは `ui.timer(lambda: async_fn())` ではなく `async def` コールバックで直接 `await` する。

---

## 2. 命名規則

詳細なドメイン用語の英語・日本語対応は `docs/glossary.md` に従う。

| 対象 | 規則 | 例 |
|:---|:---|:---|
| パッケージ・モジュール | `snake_case` | `weather_normalizer.py`, `spc_detector.py`, `anomaly_chart_options.py` |
| クラス・Protocol・DTO | `PascalCase` | `AnalyzeSolarDataUseCase`, `AnomalyEvent`, `WeatherCsvParserPort` |
| 関数・メソッド・変数 | `snake_case` | `detect_sequential_t2`, `build_timeline_options`, `selected_event_id` |
| 定数 | `UPPER_SNAKE_CASE` | `HEATMAP_SATURATION_RATIO`, `DEFAULT_CPD_WINDOW_WEEKS`, `MAX_UPLOAD_FILE_SIZE_BYTES` |
| プライベート要素 | 先頭アンダースコア `_` | `_solve_linear_system_5x5`, `_classify_exclude_reason` |
| テストファイル・関数 | `test_<対象>.py` / `test_<対象>_<条件>_<期待結果>` | `test_spc_detector.py`, `test_t2_excludes_single_outlier_from_parameters` |

---

## 3. スタイリング規約（UI / Tailwind CSS / 表現品質）

- **デザインシステム統一**：レイアウト・余白・タイポグラフィ・配色は NiceGUI 標準の Tailwind CSS クラスを使用し、`ux/design-mock_anomaly.html` の表層デザイン（PC 固定・標準幅 1280〜1440px・最小幅 1024px・2 タブ構成）を踏襲する。
- **カスタム CSS の最小化**：Tailwind で表現しにくい補助スタイル（斜線背景 `.hatch`、等幅数字 `.num` 等）のみ `src/presentation/components/styles.py` に集約し、`ui.add_head_html` で最小限だけ注入する。
- **配色ルール**：
  - **異常モニタリング（`B1/B2/C/D`）**：赤系＝効率低下（下側・確定、最優先強調）、黄／アンバー系＝注意レベル（既定 $`\alpha = 0.01`$、控えめ表示）、青系＝上振れ（上側、参考情報・初期 OFF）。
  - **月次比較ヒートマップ（`E`）**：低値＝オレンジ系 `rgb(213, 94, 0)`／高値＝ブルー系 `rgb(0, 114, 178)`、飽和レンジ **±20%**（`HEATMAP_SATURATION_RATIO = 0.20`）。
  - 数値セル・KPI 数値には `tabular-nums` を適用し、桁揃えと視認性を保つ。
- **専門用語と日常語の表現バランス（UX 規約）**：
  - メイン UI のラベルは日常語（`単発の突発値`／`長期傾向のずれ`／`直近 1 年の水準変化`）に統一する。
  - 統計手法名（`逐次 T²`・`SS-EWMA`・`CPD`・`母数保護`・`調和回帰`・`SMC 較正`）は読み方ガイド（展開式）・詳細診断の補足・裏の詳細設定パネル（`F`）にのみ配置する。

---

## 4. テスト規約

### 4.1 テスト戦略と対象範囲
| テスト層 | ツール | 対象 | 方針 |
|:---|:---|:---|:---|
| アーキテクチャ境界テスト | `pytest`（AST） | `src/` 全モジュール | クリーンアーキテクチャの層間依存ルール（禁止 `import`）を AST 解析で自動検証する（`tests/test_architecture_boundaries.py`）。 |
| 単体テスト（Backend） | `pytest` | `domain/`, `application/`, `infrastructure/` | 実データファイル（`data/`）に依存せず、合成入力・インメモリ生成データで高速・決定論的に全正常系・異常系・境界ケースを検証する。 |
| 単体テスト（Presenter） | `pytest` | `presentation/presenters/` | ECharts オプション構築（全体タイムライン・52 週詳細診断・月次 4 グラフ）、52 週スライス整形、日常語ラベル変換、ヒートマップ色計算を純粋関数として検証する。 |
| 統合テスト | `pytest` | `AnalyzeSolarDataUseCase` E2E | 複数年の発電量・気象 CSV バイト列から `AnalysisResult` 生成までの一貫性を検証する（`data/` 実データが存在する環境では実データ検証テストも実行、不在時は自動スキップ）。 |
| 実機 UI 確認（補完） | Microsoft Edge | NiceGUI 実画面 | 単体テストで検知できないブラウザ実機固有の挙動（2 スロット D&D・フォルダ選択・JS コールバック・2 タブ切替・52 週詳細診断展開・詳細設定再計算・レイアウト・タブ独立性・リロード初期化）を実機チェックリストで確認する。 |

### 4.2 事前検証から委譲された必須テストケース

#### (a) 既存ベース機能（`backend-validation-report.md` §5）
- ファイル入力・フォーマット・値/日時異常（CSV 以外、必須列不足、文字コード不正、空ファイル、日時/数値不正）、一部除外／全件失敗、同一日時重複（順序不変性）、中間年丸ごと欠損時の 12 か月合計・前年比 `None`、1 年分のみ（基準不成立）、12 か月未満（右軸非表示）、うるう年 2 月完全月判定、月内欠損・不完全日・補助指標不足、±20% 色クランプ。

#### (b) 新規：物理モデル・気象取り込み・季節調整・SPC 異常検知（各検証レポートより委譲）
| カテゴリ | 必須テストケース | 期待する振る舞い |
|:---|:---|:---|
| **気象 CSV 検証・結合** | `cp932` 先頭 6 行スキップ、片側列のみ NaN（平均気温のみ NaN 等）の行除外、重複日付の後勝ち、発電量 CSV の誤スロット投入（および逆方向） | 欠損行が確実に除外され `excluded_missing_days` に計上される。誤スロット投入は種別不一致の `cause`/`fix` で除外される。 |
| **物理モデル境界** | ① うるう年 2/29、② $`N / N_0 > 1.0`$ クランプ、③ $`N = 0`$ 分岐（近藤式 $`c = 0.118`$）、④ Erbs 冬側（$`\omega_s < 1.4208`$）/夏側および $`K_t`$ 閾値境界、⑤ JIS 基準温度 $`T_{AV} = 3.5^\circ\text{C} \rightarrow K_{PT} = 1.0`$ | 実測発電量に依存しない合成入力で、各物理式・境界分岐が検証仕様どおりの値を返すこと。 |
| **内部結合・完全週** | 発電量完全日だが気象側が欠損している日を含む週、月曜起算で 7 日揃う週／6 日以下の週 | 内部結合後に完全週判定が行われ、6 日以下の週は除外され `excluded_incomplete_weeks` に計上されること。 |
| **季節調整（調和回帰 $`K=2`$）** | Phase I 固定（`fit`/`transform` 分離）、365 日グリッド年平均 0 中心化、Phase II への $`-10\%`$ ステップ低下注入、Phase I 期間不足 | 年平均 0 中心化が成立し、$`-10\%`$ ステップ低下が 100% 保存されること。Phase I 不足時は適切に `insufficient_data` となること。 |
| **統計分布・SMC テーブル** | 標準ライブラリ $`t`$ 分布 CDF / 逆 CDF・標準正規逆 CDF の精度、SMC 較正テーブル参照・カスタム窓幅フォールバック | 検証値（および `dev` 環境の `scipy.stats` 参照値）と高精度に一致すること。 |
| **SPC 3 手法・母数保護** | $`i < 10`$ の $`T^2`$ 非発報、単発外れ値（$`+25\text{ pt}`$ 等）に対する $`T^2`$ 確定アラートと 1 点除外による後段母数・SS-EWMA/CPD 保護、持続ステップ低下に対する SS-EWMA / CPD 発報と $`\hat{\tau}`$ 推定 | 単発スパイク 1 点が母数と後段手法から除外され、持続低下が下側確定アラートとして検知・$`\hat{\tau}`$ 特定されること。 |
| **イベント集約・健全性** | 同一方向ギャップ 2 週以内の集約、ギャップ 3 週の分離、CPD $`\hat{\tau}`$ 差 2 週以内の統合、直近 4 週基準の 3 段階健全性ステータス | 仕様どおりイベント集約・統合され、直近 4 週以内の低下有無に応じた正しいステータスを返すこと。 |
| **ユースケース・Presenter 境界** | 発電量のみ投入（`weather_files=()`）、日付結合 0 件、詳細設定カスタム再計算、52 週詳細診断の横軸クリップ、CPD（2 水準線）vs SS-EWMA/$`T^2`$（逐次基準線）の描き分け | 発電量のみ時は既存月次結果が正常返却され `anomaly=None`。各 Presenter が安全に ECharts オプションを生成すること。 |

### 4.3 品質ゲート（コード変更後の必須チェック）
各層の実装完了時および最終完了報告前に、以下 4 コマンドをすべて実行しエラー 0 件を確認する。

```powershell
uv run ruff check src tests app
uv run ruff format --check src tests app
uv run mypy src tests app
uv run pytest
```

---

## 5. Git 規約

- **操作主体（ユーザー手動原則）**：`git commit`・`git push`・ブランチ作成などの Git 書き込み操作は**ユーザー自身が実施する**。AI エージェントはユーザーから明示的な指示がない限り自動コミットを行わない（必要に応じてコミットメッセージ案の提示のみ行う）。
- **コミットメッセージ（目安）**：変更意図が簡潔に分かる日本語または Conventional Commits 形式（例：`feat: 物理モデルと季節調整ドメインサービスを実装`、`test: SPC 異常検知と母数保護の境界テストを追加`、`docs: 機能追加に伴う仕様書を更新`）を用いる。
- **コミット粒度**：1 機能・1 層・1 ドキュメント更新など、論理的にまとまった単位を推奨する。
- **除外対象（`.gitignore`）**：`data/`（実データ CSV）、`.venv/`、`__pycache__/`、`.pytest_cache/`、`.mypy_cache/`、`.ruff_cache/`、および PyInstaller ビルド生成物（`build/`、`dist/`、`*.spec`）はコミットしない。
- **ブランチ運用**：個人開発のため `main` ベースを基本とし、大きな機能追加や実験的変更を行う場合は `feat/<概要>`・`fix/<概要>` ブランチを切って作業する。
