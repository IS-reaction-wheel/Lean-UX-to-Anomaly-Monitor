"""Composition Root（app/main.py）経由の E2E 統合テスト."""

from __future__ import annotations

import time
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.main import create_use_case
from src.application.dto import AnalysisConfig, RawFileInput
from tests.conftest import (
    make_month_records,
    make_weather_csv_bytes,
    make_year_records,
    records_to_csv_bytes,
)

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
POWER_DATA_DIR = DATA_DIR / "power_generation"
WEATHER_DATA_DIR = DATA_DIR / "weather_yokohama"


def test_e2e_synthetic_multi_year_with_partial_invalid_file() -> None:
    """人工複数年 CSV＋1 件の不正ファイルで E2E 解析が一貫して動作する."""
    use_case = create_use_case()

    recs_2023 = make_year_records(2023, hourly_kwh=1.0)
    recs_2024 = make_year_records(2024, hourly_kwh=1.1)
    recs_2025_partial = make_month_records(2025, 1, end_day=15, hourly_kwh=1.2)

    raw_files = [
        RawFileInput("dataOutput_2024.csv", records_to_csv_bytes(recs_2024)),
        RawFileInput("dataOutput_2023.csv", records_to_csv_bytes(recs_2023)),
        RawFileInput("dataOutput_2025.csv", records_to_csv_bytes(recs_2025_partial)),
        RawFileInput("readme.txt", b"not a csv"),
    ]
    result = use_case.execute(raw_files)

    assert result.status == "partial"
    assert result.meta is not None
    assert result.meta.file_count == 4
    assert result.meta.valid_file_count == 3
    assert result.meta.excluded_file_count == 1
    assert result.years == [2023, 2024, 2025]
    assert len(result.excluded_months) == 1
    assert (result.excluded_months[0].year, result.excluded_months[0].month) == (2025, 1)
    assert all(b.has_baseline for b in result.baseline)
    assert any(pt.rolling_12m_kwh is not None for pt in result.continuous)


def test_e2e_real_data_if_present() -> None:
    """ローカルに実データ CSV（9 ファイル）が存在する場合、検証レポートと一致することを確認する."""
    csv_paths = sorted(POWER_DATA_DIR.glob("dataOutput_*.csv"))
    if len(csv_paths) < 9:
        pytest.skip(
            "ローカル実データ（data/power_generation/dataOutput_*.csv）が存在しないためスキップ"
        )

    raw_files = [RawFileInput(name=p.name, content=p.read_bytes()) for p in csv_paths]
    use_case = create_use_case()

    started = time.perf_counter()
    result = use_case.execute(raw_files)
    elapsed_sec = time.perf_counter() - started

    assert result.status == "ok"
    assert result.meta is not None
    assert result.meta.valid_file_count == 9
    assert result.meta.record_count == 72093
    assert elapsed_sec < 1.0, f"目標 1.0 秒を超過: {elapsed_sec:.3f}s"

    complete_months = [m for m in result.monthly if m.complete]
    assert len(complete_months) == 97
    assert [(e.year, e.month) for e in result.excluded_months] == [(2018, 10), (2026, 12)]

    rolling_valid = [pt for pt in result.continuous if pt.rolling_12m_kwh is not None]
    assert len(rolling_valid) == 86
    # 不完全日 2018-10-04 と 2026-12-25 が欠損・不完全日として扱われること
    assert result.daily["2018-10"].values[3] is None
    assert 4 in result.daily["2018-10"].missing_days
    assert result.daily["2026-12"].values[24] is None
    assert 25 in result.daily["2026-12"].missing_days


def _make_year_weather_csv(year: int) -> bytes:
    """指定年 1 年分の人工気象庁 CSV バイト列を生成する."""
    d = date(year, 1, 1)
    end = date(year + 1, 1, 1)
    rows: list[tuple[str, str, str]] = []
    while d < end:
        rows.append((d.strftime("%Y/%m/%d"), "15.0", "6.0"))
        d += timedelta(days=1)
    return make_weather_csv_bytes(rows)


def test_e2e_synthetic_power_and_weather_anomaly_detection() -> None:
    """人工複数年（2019–2022）の発電量＋気象 CSV で E2E 異常検知が完走する."""
    use_case = create_use_case()
    power_files = [
        RawFileInput(
            f"dataOutput_{yr}.csv",
            records_to_csv_bytes(make_year_records(yr, hourly_kwh=0.60 if yr < 2022 else 0.48)),
        )
        for yr in (2019, 2020, 2021, 2022)
    ]
    weather_files = [
        RawFileInput(f"data_{yr}.csv", _make_year_weather_csv(yr))
        for yr in (2019, 2020, 2021, 2022)
    ]

    result = use_case.execute(
        power_files,
        weather_files=weather_files,
        config=AnalysisConfig(phase1_start_year=2019, phase1_end_year=2021),
    )
    assert result.status == "ok"
    assert result.anomaly is not None
    assert result.anomaly.status == "ok"
    assert result.anomaly.summary.lower_alarm_count >= 1
    assert any(ev.direction == "lower" and ev.level == "alarm" for ev in result.anomaly.events)


def test_e2e_real_power_and_weather_data_if_present() -> None:
    """ローカルに発電量＋気象実データ（各 9 ファイル）がある場合、検証レポートと整合する."""
    power_paths = sorted(POWER_DATA_DIR.glob("dataOutput_*.csv"))
    weather_paths = sorted(WEATHER_DATA_DIR.glob("data_*.csv"))
    if len(power_paths) < 9 or len(weather_paths) < 9:
        pytest.skip("ローカル実データ（power_generation / weather_yokohama）不在のためスキップ")

    power_files = [RawFileInput(name=p.name, content=p.read_bytes()) for p in power_paths]
    weather_files = [RawFileInput(name=p.name, content=p.read_bytes()) for p in weather_paths]
    use_case = create_use_case()

    started = time.perf_counter()
    result = use_case.execute(power_files, weather_files=weather_files)
    elapsed_sec = time.perf_counter() - started

    assert result.status == "ok"
    assert elapsed_sec < 3.0, f"目標 3.0 秒を超過: {elapsed_sec:.3f}s"
    assert result.anomaly is not None
    assert result.anomaly.status == "ok"
    # 検証レポート確定値との整合確認
    assert result.anomaly.joined_days == 3001
    assert result.anomaly.excluded_power_incomplete_days == 2
    assert result.anomaly.excluded_weather_missing_days == 2
    assert len(result.anomaly.weekly) == 415  # 2019-2026 年監視対象週数
    t2_excluded_count = sum(1 for pt in result.anomaly.weekly if pt.is_t2_excluded)
    assert t2_excluded_count == 5  # 逐次 T² 単発外れ値 5 点
    assert result.anomaly.summary.lower_ewma_count >= 1
    assert result.anomaly.summary.lower_cpd_count >= 1
