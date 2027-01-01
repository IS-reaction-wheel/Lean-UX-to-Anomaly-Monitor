"""Infrastructure 層（気象 CSV 検証・結合・誤スロット検知）の単体テスト."""

from __future__ import annotations

from datetime import date

from src.application.dto import RawFileInput
from src.infrastructure.ingestion.csv_parser import PandasCsvParser
from src.infrastructure.ingestion.weather_csv_parser import PandasWeatherCsvParser
from src.infrastructure.ingestion.weather_series_merger import LastWinsWeatherSeriesMerger
from tests.conftest import make_month_records, make_weather_csv_bytes, records_to_csv_bytes


def test_weather_parser_reads_cp932_and_excludes_partial_nan_rows() -> None:
    """cp932 先頭 6 行スキップおよび片側列のみ NaN の行除外を検証する."""
    csv_bytes = make_weather_csv_bytes(
        [
            ("2026/12/14", "10.5", "7.2"),
            ("2026/12/15", "", ""),  # 両方欠損
            ("2026/12/16", "", "0.0"),  # 平均気温のみ欠損（実データ再現パターン）
            ("2026/12/17", "8.4", "6.1"),
        ]
    )
    parser = PandasWeatherCsvParser()
    parsed = parser.parse(RawFileInput(name="data_2026.csv", content=csv_bytes))

    assert parsed.validation.status == "ok"
    assert parsed.excluded_missing_days == 2
    assert len(parsed.records) == 2
    assert parsed.records[0].target_date == date(2026, 12, 14)
    assert parsed.records[1].target_date == date(2026, 12, 17)


def test_weather_parser_rejects_power_csv_in_weather_slot() -> None:
    """発電量 CSV を気象スロットへ誤投入した場合にスロット種別不一致として除外する."""
    power_bytes = records_to_csv_bytes(make_month_records(2025, 1, end_day=2))
    parser = PandasWeatherCsvParser()
    parsed = parser.parse(RawFileInput(name="dataOutput_2025.csv", content=power_bytes))

    assert parsed.validation.status == "excluded"
    assert parsed.validation.cause is not None
    assert "スロット種別不一致" in parsed.validation.cause


def test_power_parser_rejects_weather_csv_in_power_slot() -> None:
    """気象庁 CSV を発電量スロットへ誤投入した場合にスロット種別不一致として除外する."""
    weather_bytes = make_weather_csv_bytes([("2025/1/1", "8.0", "6.0")])
    parser = PandasCsvParser()
    parsed = parser.parse(RawFileInput(name="data_2025.csv", content=weather_bytes))

    assert parsed.validation.status == "excluded"
    assert parsed.validation.cause is not None
    assert "スロット種別不一致" in parsed.validation.cause


def test_weather_merger_is_order_independent_and_last_wins() -> None:
    """ファイル名昇順＋同一日付後勝ちで投入順に依存しない結合結果を返す."""
    parser = PandasWeatherCsvParser()
    f1 = parser.parse(
        RawFileInput(
            name="data_2025_a.csv",
            content=make_weather_csv_bytes([("2025/1/1", "5.0", "3.0")]),
        )
    )
    f2 = parser.parse(
        RawFileInput(
            name="data_2025_b.csv",
            content=make_weather_csv_bytes(
                [("2025/1/1", "9.0", "7.0"), ("2025/1/2", "10.0", "8.0")]
            ),
        )
    )
    merger = LastWinsWeatherSeriesMerger()
    merged_ab = merger.merge([f1, f2])
    merged_ba = merger.merge([f2, f1])

    assert merged_ab == merged_ba
    assert len(merged_ab) == 2
    assert merged_ab[0].mean_temp_c == 9.0
    assert merged_ab[1].target_date == date(2025, 1, 2)
