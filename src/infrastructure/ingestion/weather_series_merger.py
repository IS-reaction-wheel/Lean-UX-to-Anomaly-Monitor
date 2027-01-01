"""ファイル名昇順＋同一日付後勝ちによる気象時系列結合実装."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from src.application.ports import ParsedWeatherFileData
from src.domain.models import DailyWeatherRecord


class LastWinsWeatherSeriesMerger:
    """複数気象 CSV のパース済みレコードを結合・重複排除する実装.

    `WeatherSeriesMergerPort` を満たす。ブラウザ投入順に依存しないよう、
    ファイル名昇順に処理し、同一日付の重複は後勝ちで上書きする。
    """

    def merge(self, parsed_files: Sequence[ParsedWeatherFileData]) -> list[DailyWeatherRecord]:
        """正常ファイル群の気象レコードをファイル名昇順・後勝ちで結合する.

        Args:
            parsed_files: パース済みの正常気象ファイル一覧。

        Returns:
            重複排除・日付昇順整列済みの `DailyWeatherRecord` リスト。
        """
        sorted_files = sorted(parsed_files, key=lambda item: item.validation.name)
        by_date: dict[date, DailyWeatherRecord] = {}
        for parsed in sorted_files:
            for rec in parsed.records:
                by_date[rec.target_date] = rec
        return [by_date[d] for d in sorted(by_date)]
