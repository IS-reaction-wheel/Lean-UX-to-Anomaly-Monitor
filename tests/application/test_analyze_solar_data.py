"""Application 層ユースケースの単体テスト（モックポート使用）."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta

from src.application.dto import AnalysisConfig, FileValidationResult, RawFileInput
from src.application.ports import ParsedFileData, ParsedWeatherFileData
from src.application.use_cases.analyze_solar_data import AnalyzeSolarDataUseCase
from src.domain.models import DailyWeatherRecord, HourlyRecord
from tests.conftest import make_year_records


class _StubParser:
    """テスト用のスタブ CSV パーサ."""

    def __init__(self, mapping: dict[str, ParsedFileData]) -> None:
        self._mapping = mapping

    def parse(self, raw_file: RawFileInput) -> ParsedFileData:
        return self._mapping[raw_file.name]


class _StubMerger:
    """テスト用のスタブ結合器."""

    def merge(self, parsed_files: Sequence[ParsedFileData]) -> list[HourlyRecord]:
        all_recs: list[HourlyRecord] = []
        for parsed in parsed_files:
            all_recs.extend(parsed.records)
        return sorted(all_recs, key=lambda r: r.timestamp)


def test_use_case_empty_input_returns_error() -> None:
    """入力ファイルが 0 件の場合、status='error' を返す."""
    use_case = AnalyzeSolarDataUseCase(parser=_StubParser({}), merger=_StubMerger())
    result = use_case.execute([])

    assert result.status == "error"
    assert result.meta is None
    assert result.error_summary is not None


def test_use_case_all_excluded_returns_error() -> None:
    """全ファイルが除外された場合、status='error' と除外理由一覧を返す."""
    parser = _StubParser(
        {
            "bad.csv": ParsedFileData(
                validation=FileValidationResult(
                    name="bad.csv",
                    status="excluded",
                    cause="列不足",
                    fix="確認してください",
                ),
                records=[],
            )
        }
    )
    use_case = AnalyzeSolarDataUseCase(parser=parser, merger=_StubMerger())
    result = use_case.execute([RawFileInput(name="bad.csv", content=b"invalid")])

    assert result.status == "error"
    assert result.meta is None
    assert len(result.files) == 1
    assert result.files[0].status == "excluded"


def test_use_case_partial_excluded_continues_with_valid_files() -> None:
    """一部ファイルのみ不正な場合、正常ファイルで集計続行し status='partial' を返す."""
    parser = _StubParser(
        {
            "2023.csv": ParsedFileData(
                validation=FileValidationResult(name="2023.csv", status="ok"),
                records=make_year_records(2023, hourly_kwh=1.0),
            ),
            "broken.txt": ParsedFileData(
                validation=FileValidationResult(
                    name="broken.txt",
                    status="excluded",
                    cause="CSV 以外",
                    fix=".csv を指定",
                ),
                records=[],
            ),
        }
    )
    use_case = AnalyzeSolarDataUseCase(parser=parser, merger=_StubMerger())
    result = use_case.execute(
        [
            RawFileInput(name="2023.csv", content=b"ok"),
            RawFileInput(name="broken.txt", content=b"ng"),
        ]
    )

    assert result.status == "partial"
    assert result.meta is not None
    assert result.meta.file_count == 2
    assert result.meta.valid_file_count == 1
    assert result.meta.excluded_file_count == 1
    assert result.years == [2023]


class _StubWeatherParser:
    """テスト用のスタブ気象 CSV パーサ."""

    def __init__(self, mapping: dict[str, ParsedWeatherFileData]) -> None:
        self._mapping = mapping

    def parse(self, raw_file: RawFileInput) -> ParsedWeatherFileData:
        return self._mapping[raw_file.name]


class _StubWeatherMerger:
    """テスト用のスタブ気象結合器."""

    def merge(self, parsed_files: Sequence[ParsedWeatherFileData]) -> list[DailyWeatherRecord]:
        by_date: dict[date, DailyWeatherRecord] = {}
        for parsed in parsed_files:
            for rec in parsed.records:
                by_date[rec.target_date] = rec
        return [by_date[d] for d in sorted(by_date)]


def _make_year_weather(year: int) -> list[DailyWeatherRecord]:
    """指定年の全日有効気象レコードを生成する."""
    d = date(year, 1, 1)
    end = date(year + 1, 1, 1)
    records: list[DailyWeatherRecord] = []
    while d < end:
        records.append(DailyWeatherRecord(target_date=d, mean_temp_c=15.0, sunshine_hours=6.0))
        d += timedelta(days=1)
    return records


def test_use_case_power_only_leaves_anomaly_none() -> None:
    """気象 CSV 未投入時は既存月次結果のみ返却し anomaly=None となる."""
    parser = _StubParser(
        {
            "2023.csv": ParsedFileData(
                validation=FileValidationResult(name="2023.csv", status="ok"),
                records=make_year_records(2023, hourly_kwh=1.0),
            )
        }
    )
    use_case = AnalyzeSolarDataUseCase(
        parser=parser,
        merger=_StubMerger(),
        weather_parser=_StubWeatherParser({}),
        weather_merger=_StubWeatherMerger(),
    )
    result = use_case.execute([RawFileInput(name="2023.csv", content=b"ok")])
    assert result.status == "ok"
    assert result.anomaly is None
    assert result.weather_meta is None


def test_use_case_no_date_overlap_returns_no_overlap_anomaly() -> None:
    """発電量と気象の日付が一切重複しない場合、anomaly.status='no_overlap' を返す."""
    parser = _StubParser(
        {
            "2023.csv": ParsedFileData(
                validation=FileValidationResult(name="2023.csv", status="ok"),
                records=make_year_records(2023, hourly_kwh=1.0),
            )
        }
    )
    w_parser = _StubWeatherParser(
        {
            "w2020.csv": ParsedWeatherFileData(
                validation=FileValidationResult(name="w2020.csv", status="ok"),
                records=_make_year_weather(2020),
            )
        }
    )
    use_case = AnalyzeSolarDataUseCase(
        parser=parser,
        merger=_StubMerger(),
        weather_parser=w_parser,
        weather_merger=_StubWeatherMerger(),
    )
    result = use_case.execute(
        [RawFileInput(name="2023.csv", content=b"ok")],
        weather_files=[RawFileInput(name="w2020.csv", content=b"ok")],
    )
    assert result.status == "ok"
    assert result.anomaly is not None
    assert result.anomaly.status == "no_overlap"
    assert result.anomaly.joined_days == 0


def test_use_case_full_anomaly_pipeline_and_partial_weather_file() -> None:
    """発電量＋気象 2 年分と不正気象 1 件で status='partial' かつ異常検知パイプラインが完走する."""
    parser = _StubParser(
        {
            "2019.csv": ParsedFileData(
                validation=FileValidationResult(name="2019.csv", status="ok"),
                records=make_year_records(2019, hourly_kwh=0.6),
            ),
            "2020.csv": ParsedFileData(
                validation=FileValidationResult(name="2020.csv", status="ok"),
                records=make_year_records(2020, hourly_kwh=0.6),
            ),
        }
    )
    w_parser = _StubWeatherParser(
        {
            "w2019.csv": ParsedWeatherFileData(
                validation=FileValidationResult(name="w2019.csv", status="ok"),
                records=_make_year_weather(2019),
                excluded_missing_days=1,
            ),
            "w2020.csv": ParsedWeatherFileData(
                validation=FileValidationResult(name="w2020.csv", status="ok"),
                records=_make_year_weather(2020),
                excluded_missing_days=0,
            ),
            "bad_w.csv": ParsedWeatherFileData(
                validation=FileValidationResult(
                    name="bad_w.csv",
                    status="excluded",
                    cause="文字コード不正",
                    fix="Shift_JIS CSV を指定",
                ),
                records=[],
            ),
        }
    )
    use_case = AnalyzeSolarDataUseCase(
        parser=parser,
        merger=_StubMerger(),
        weather_parser=w_parser,
        weather_merger=_StubWeatherMerger(),
    )
    cfg = AnalysisConfig(phase1_start_year=2019, phase1_end_year=2020)
    result = use_case.execute(
        [
            RawFileInput(name="2019.csv", content=b"ok"),
            RawFileInput(name="2020.csv", content=b"ok"),
        ],
        weather_files=[
            RawFileInput(name="w2019.csv", content=b"ok"),
            RawFileInput(name="w2020.csv", content=b"ok"),
            RawFileInput(name="bad_w.csv", content=b"ng"),
        ],
        config=cfg,
    )
    assert result.status == "partial"
    assert result.weather_meta is not None
    assert result.weather_meta.excluded_file_count == 1
    assert result.weather_meta.excluded_missing_days == 1
    assert result.anomaly is not None
    assert result.anomaly.status == "ok"
    assert len(result.anomaly.weekly) >= 100
    assert result.anomaly.config == cfg


def test_use_case_cpd_window_weeks_change_reflects_in_result() -> None:
    """監視窓幅 cpd_window_weeks を変更して再計算すると結果の設定へ反映される."""
    parser = _StubParser(
        {
            "2019.csv": ParsedFileData(
                validation=FileValidationResult(name="2019.csv", status="ok"),
                records=make_year_records(2019, hourly_kwh=0.6),
            ),
            "2020.csv": ParsedFileData(
                validation=FileValidationResult(name="2020.csv", status="ok"),
                records=make_year_records(2020, hourly_kwh=0.5),
            ),
        }
    )
    w_parser = _StubWeatherParser(
        {
            "w2019.csv": ParsedWeatherFileData(
                validation=FileValidationResult(name="w2019.csv", status="ok"),
                records=_make_year_weather(2019),
            ),
            "w2020.csv": ParsedWeatherFileData(
                validation=FileValidationResult(name="w2020.csv", status="ok"),
                records=_make_year_weather(2020),
            ),
        }
    )
    use_case = AnalyzeSolarDataUseCase(
        parser=parser,
        merger=_StubMerger(),
        weather_parser=w_parser,
        weather_merger=_StubWeatherMerger(),
    )
    cfg_26 = AnalysisConfig(phase1_start_year=2019, phase1_end_year=2020, cpd_window_weeks=26)
    cfg_104 = AnalysisConfig(phase1_start_year=2019, phase1_end_year=2020, cpd_window_weeks=104)
    p_files = [
        RawFileInput(name="2019.csv", content=b"ok"),
        RawFileInput(name="2020.csv", content=b"ok"),
    ]
    w_files = [
        RawFileInput(name="w2019.csv", content=b"ok"),
        RawFileInput(name="w2020.csv", content=b"ok"),
    ]
    res_26 = use_case.execute(p_files, weather_files=w_files, config=cfg_26)
    res_104 = use_case.execute(p_files, weather_files=w_files, config=cfg_104)

    assert res_26.anomaly is not None and res_104.anomaly is not None
    assert res_26.anomaly.config.cpd_window_weeks == 26
    assert res_104.anomaly.config.cpd_window_weeks == 104
    assert res_26.anomaly.thresholds is not None
    assert res_104.anomaly.thresholds is not None
    assert res_26.anomaly.thresholds.cpd_alarm_limit_at_window != (
        res_104.anomaly.thresholds.cpd_alarm_limit_at_window
    )
    assert AnalysisConfig().alpha_warn == 0.01
