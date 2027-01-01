"""pandas を用いた気象庁 CSV（横浜地方気象台）の検証・パース実装."""

from __future__ import annotations

import io

import pandas as pd

from src.application.dto import FileValidationResult, RawFileInput
from src.application.ports import ParsedWeatherFileData, WeatherCsvSchemaConfig
from src.domain.models import DailyWeatherRecord


class PandasWeatherCsvParser:
    """スキーマ設定に基づき気象庁日別 CSV ファイルを検証・パースする実装.

    `WeatherCsvParserPort` を満たす。先頭 6 行のメタ情報スキップ・`cp932` デコード・
    片側列欠損日の除外・発電量 CSV の誤投入検知を行う。
    """

    def __init__(self, schema: WeatherCsvSchemaConfig | None = None) -> None:
        """スキーマ設定を指定してパーサを初期化する.

        Args:
            schema: 気象庁 CSV スキーマ設定。省略時はデフォルト設定を使用する。
        """
        self._schema = schema or WeatherCsvSchemaConfig()

    @staticmethod
    def _excluded(name: str, cause: str, fix: str) -> ParsedWeatherFileData:
        """除外結果の `ParsedWeatherFileData` を生成する."""
        return ParsedWeatherFileData(
            validation=FileValidationResult(
                name=name,
                status="excluded",
                cause=cause,
                fix=fix,
            ),
            records=[],
            excluded_missing_days=0,
        )

    def parse(self, raw_file: RawFileInput) -> ParsedWeatherFileData:
        """1 ファイル分の生バイト列を検証し、`DailyWeatherRecord` リストへ変換する.

        Args:
            raw_file: ファイル名と生バイト列。

        Returns:
            検証結果・有効気象日レコード一覧・欠損除外日数を含む `ParsedWeatherFileData`。
        """
        name = raw_file.name
        if not name.lower().endswith(".csv"):
            return self._excluded(
                name=name,
                cause="CSV 以外のファイル形式です",
                fix="拡張子が .csv の気象庁データファイルを選択してください",
            )

        if not raw_file.content:
            return self._excluded(
                name=name,
                cause="データが存在しない空のファイルです（0 バイト）",
                fix="データが含まれる気象庁 CSV ファイルを指定してください",
            )

        # 発電量 CSV（UTF-8 / BOM 付き）が気象スロットへ誤投入されたケースを先に検知
        utf8_head = raw_file.content[:400].decode("utf-8-sig", errors="ignore")
        if "データ日時" in utf8_head and "発電量" in utf8_head:
            return self._excluded(
                name=name,
                cause="発電量 CSV が気象データスロットへ投入されています（スロット種別不一致）",
                fix="発電量 CSV は左側の「発電量 CSV」スロットへ投入してください",
            )

        try:
            text = raw_file.content.decode(self._schema.encoding)
        except UnicodeDecodeError:
            return self._excluded(
                name=name,
                cause="文字コードが不正です（Shift_JIS / CP932 として読み込めません）",
                fix="気象庁サイトからダウンロードした元の CSV（Shift_JIS）を使用してください",
            )

        lines = text.splitlines()
        if len(lines) <= self._schema.skip_rows:
            return self._excluded(
                name=name,
                cause="気象庁 CSV のヘッダ（先頭 6 行）以降にデータ行が存在しません",
                fix="横浜地方気象台の日別データ CSV（先頭 6 行ヘッダ形式）か確認してください",
            )

        expected_cols = list(self._schema.expected_columns)
        try:
            df = pd.read_csv(
                io.StringIO(text),
                skiprows=self._schema.skip_rows,
                header=None,
                dtype=str,
                keep_default_na=True,
            )
        except (pd.errors.EmptyDataError, pd.errors.ParserError, ValueError):
            return self._excluded(
                name=name,
                cause="気象 CSV 形式が不正で解析できません",
                fix="破損や手動編集のない元の気象庁 CSV ファイルを指定してください",
            )

        if df.shape[1] < 5:
            return self._excluded(
                name=name,
                cause=(
                    "必須列（年月日, 平均気温(℃), 日照時間(時間)）が見つかりません"
                    f"（列数: {df.shape[1]}）"
                ),
                fix="横浜地方気象台の日別データ CSV（先頭 6 行ヘッダ形式）か確認してください",
            )

        # 列数が 6 以上あれば先頭 6 列を使用、5 列なら先頭 5 列を使用
        use_n = min(df.shape[1], len(expected_cols))
        df = df.iloc[:, :use_n].copy()
        df.columns = pd.Index(expected_cols[:use_n])

        dates = pd.to_datetime(
            df[self._schema.date_col].astype(str).str.strip(),
            errors="coerce",
        )
        valid_date_mask = dates.notna()
        if not bool(valid_date_mask.any()):
            return self._excluded(
                name=name,
                cause="有効な年月日データが含まれていません",
                fix="横浜地方気象台の日別データ CSV か確認してください",
            )

        df_valid_dates = df.loc[valid_date_mask].copy()
        dates_valid = dates.loc[valid_date_mask]
        mean_temp = pd.to_numeric(
            df_valid_dates[self._schema.mean_temp_col].astype(str).str.strip(),
            errors="coerce",
        )
        sunshine = pd.to_numeric(
            df_valid_dates[self._schema.sunshine_col].astype(str).str.strip(),
            errors="coerce",
        )

        # 平均気温または日照時間のいずれか一方でも欠損（NaN）の行は除外する
        valid_val_mask = mean_temp.notna() & sunshine.notna()
        excluded_missing = int((~valid_val_mask).sum())

        if not bool(valid_val_mask.any()):
            return self._excluded(
                name=name,
                cause="平均気温および日照時間が有効なデータ行が 0 件です",
                fix="欠損のみでない気象庁 CSV ファイルを指定してください",
            )

        records = [
            DailyWeatherRecord(
                target_date=ts.date(),
                mean_temp_c=float(t_val),
                sunshine_hours=float(s_val),
            )
            for ts, t_val, s_val in zip(
                dates_valid.loc[valid_val_mask],
                mean_temp.loc[valid_val_mask].tolist(),
                sunshine.loc[valid_val_mask].tolist(),
                strict=True,
            )
        ]

        return ParsedWeatherFileData(
            validation=FileValidationResult(name=name, status="ok"),
            records=records,
            excluded_missing_days=excluded_missing,
        )
