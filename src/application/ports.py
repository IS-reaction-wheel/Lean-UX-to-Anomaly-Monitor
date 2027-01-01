"""汎用 CSV 解析・結合のための抽象ポート定義（依存性逆転境界）."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from src.application.dto import FileValidationResult, RawFileInput
from src.domain.models import DailyWeatherRecord, HourlyRecord


@dataclass(frozen=True)
class CsvSchemaConfig:
    """汎用発電量 CSV 解析器へ注入するスキーマ設定.

    別プロジェクトへ流用する際は、この設定オブジェクトを差し替えるだけで
    列名・日時書式・文字コードを変更できる。

    Attributes:
        datetime_col: 日時列のヘッダ名。
        value_col: 数値列のヘッダ名。
        datetime_format: 日時パース用の `strftime` 書式文字列。
        encoding: デコード文字コード（既定 `utf-8-sig`）。
        allow_negative: 負の値を許容するか（既定 `False`）。
    """

    datetime_col: str = "データ日時"
    value_col: str = "発電量(kwh)"
    datetime_format: str = "%Y/%m/%d %H:%M"
    encoding: str = "utf-8-sig"
    allow_negative: bool = False


@dataclass(frozen=True)
class WeatherCsvSchemaConfig:
    """気象庁 CSV 解析器へ注入するスキーマ設定.

    Attributes:
        encoding: デコード文字コード（既定 `cp932`）。
        skip_rows: 先頭から読み飛ばすメタ情報行数（既定 6）。
        expected_columns: データ行に割り当てる 6 列名タプル。
        date_col: 日付列名。
        mean_temp_col: 日平均気温列名。
        sunshine_col: 日照時間列名。
    """

    encoding: str = "cp932"
    skip_rows: int = 6
    expected_columns: tuple[str, ...] = (
        "年月日",
        "最高気温(℃)",
        "平均気温(℃)",
        "最低気温(℃)",
        "日照時間(時間)",
        "日照時間_現象なし情報",
    )
    date_col: str = "年月日"
    mean_temp_col: str = "平均気温(℃)"
    sunshine_col: str = "日照時間(時間)"


@dataclass(frozen=True)
class ParsedFileData:
    """1 ファイル分の発電量検証結果と抽出済みレコード.

    Attributes:
        validation: ファイル単位の検証結果。
        records: 検証正常時に抽出された 1 時間値レコード一覧（除外時は空リスト）。
    """

    validation: FileValidationResult
    records: list[HourlyRecord]


@dataclass(frozen=True)
class ParsedWeatherFileData:
    """1 ファイル分の気象データ検証結果と抽出済みレコード.

    Attributes:
        validation: ファイル単位の検証結果。
        records: 有効な日次気象レコード一覧（除外時は空リスト）。
        excluded_missing_days: 平均気温または日照時間の欠損により除外された日数。
    """

    validation: FileValidationResult
    records: list[DailyWeatherRecord]
    excluded_missing_days: int = 0


class CsvParserPort(Protocol):
    """1 ファイル分の生バイト列を検証・パースする抽象ポート（発電量用）."""

    def parse(self, raw_file: RawFileInput) -> ParsedFileData:
        """生ファイル入力を検証し、レコード一覧を返す.

        Args:
            raw_file: ファイル名と生バイト列。

        Returns:
            検証結果と抽出レコードを含む `ParsedFileData`。
        """
        ...


class TimeSeriesMergerPort(Protocol):
    """複数ファイルのパース済み発電量レコードを結合・重複排除する抽象ポート."""

    def merge(self, parsed_files: Sequence[ParsedFileData]) -> list[HourlyRecord]:
        """正常ファイル群のレコードを結合し、日時昇順に整列して返す.

        Args:
            parsed_files: パース済みの正常ファイル一覧。

        Returns:
            重複排除・日時昇順整列済みの 1 時間値レコード一覧。
        """
        ...


class WeatherCsvParserPort(Protocol):
    """1 ファイル分の気象庁 CSV バイト列を検証・パースする抽象ポート."""

    def parse(self, raw_file: RawFileInput) -> ParsedWeatherFileData:
        """生ファイル入力を検証し、有効気象日レコード一覧を返す.

        Args:
            raw_file: ファイル名と生バイト列。

        Returns:
            検証結果と有効気象日レコードを含む `ParsedWeatherFileData`。
        """
        ...


class WeatherSeriesMergerPort(Protocol):
    """複数ファイルのパース済み気象レコードを結合・重複排除する抽象ポート."""

    def merge(self, parsed_files: Sequence[ParsedWeatherFileData]) -> list[DailyWeatherRecord]:
        """正常ファイル群の気象レコードを結合し、日付昇順に整列して返す.

        Args:
            parsed_files: パース済みの正常気象ファイル一覧。

        Returns:
            重複排除・日付昇順整列済みの日次気象レコード一覧。
        """
        ...
