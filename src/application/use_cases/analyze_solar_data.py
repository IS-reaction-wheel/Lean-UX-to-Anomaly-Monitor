"""太陽光発電データ解析ユースケース（フロントエンドとの単一境界）."""

from __future__ import annotations

from collections.abc import Sequence

from src.application.dto import (
    AnalysisConfig,
    AnalysisResult,
    AnnualSummary,
    AnomalyAnalysisResult,
    AnomalyEvent,
    AppliedThresholds,
    AuxMetricPoint,
    ContinuousPoint,
    DailyMonthDetail,
    ExcludedMonth,
    FileValidationResult,
    HealthSummary,
    MonthlyBaseline,
    MonthlyRecord,
    PeriodMeta,
    RawFileInput,
    WeatherPeriodMeta,
    WeeklyEfficiencyPoint,
)
from src.application.ports import (
    CsvParserPort,
    TimeSeriesMergerPort,
    WeatherCsvParserPort,
    WeatherSeriesMergerPort,
)
from src.domain.models import DailyWeatherRecord, HourlyRecord, PhysicalModelParams, SpcParams
from src.domain.services.annual_calculator import (
    calculate_annual_summaries,
    calculate_monthly_yoy,
)
from src.domain.services.baseline_calculator import (
    calculate_baselines,
    calculate_diff_ratios,
)
from src.domain.services.continuous_calculator import calculate_continuous_series
from src.domain.services.daily_calculator import calculate_daily_and_aux
from src.domain.services.event_aggregator import (
    aggregate_anomaly_events,
    evaluate_health_summary,
)
from src.domain.services.monthly_aggregator import aggregate_monthly
from src.domain.services.seasonal_adjuster import (
    apply_multiplicative_seasonal_adjustment,
    fit_harmonic_seasonal_model,
)
from src.domain.services.spc_detector import run_spc_detection
from src.domain.services.stat_distributions import get_cpd_limits, get_ewma_limit
from src.domain.services.weather_normalizer import build_weekly_efficiency_series


class AnalyzeSolarDataUseCase:
    """複数年 CSV を検証・結合し、月次比較および異常検知の全指標を算出するユースケース."""

    def __init__(
        self,
        parser: CsvParserPort,
        merger: TimeSeriesMergerPort,
        weather_parser: WeatherCsvParserPort | None = None,
        weather_merger: WeatherSeriesMergerPort | None = None,
    ) -> None:
        """依存ポートを注入してユースケースを初期化する.

        Args:
            parser: 汎用発電量 CSV 検証・パースポートの実装。
            merger: 汎用発電量時系列結合ポートの実装。
            weather_parser: 気象庁 CSV 検証・パースポートの実装（任意）。
            weather_merger: 気象時系列結合ポートの実装（任意）。
        """
        self._parser = parser
        self._merger = merger
        self._weather_parser = weather_parser
        self._weather_merger = weather_merger

    @staticmethod
    def _build_error_result(
        files: list[FileValidationResult],
        error_summary: str,
        weather_files: list[FileValidationResult] | None = None,
    ) -> AnalysisResult:
        """全件失敗時の `AnalysisResult` を構築する."""
        return AnalysisResult(
            status="error",
            files=files,
            meta=None,
            years=[],
            monthly=[],
            baseline=[],
            excluded_months=[],
            continuous=[],
            daily={},
            aux_metric=[],
            annual=[],
            error_summary=error_summary,
            weather_files=weather_files or [],
            weather_meta=None,
            anomaly=None,
        )

    @staticmethod
    def _run_anomaly_pipeline(
        hourly_records: Sequence[HourlyRecord],
        weather_records: Sequence[DailyWeatherRecord],
        config: AnalysisConfig,
        excluded_weather_missing_days: int,
    ) -> AnomalyAnalysisResult:
        """物理モデル・季節調整・SPC 3 手法・イベント集約を実行し DTO を構築する."""
        phase1_label = f"{config.phase1_start_year}–{config.phase1_end_year}"
        phys_params = PhysicalModelParams(
            latitude_deg=config.latitude_deg,
            roof_slope=config.roof_slope,
            rated_capacity_kw=config.rated_capacity_kw,
        )
        norm = build_weekly_efficiency_series(hourly_records, weather_records, params=phys_params)

        if not norm.joined_daily:
            empty_summary = HealthSummary(
                health_state="normal",
                period_label="—",
                complete_weeks=0,
                phase1_label=phase1_label,
                latest_efficiency=None,
                latest_baseline_efficiency=None,
                latest_diff_pt=None,
                lower_alarm_count=0,
                lower_t2_count=0,
                lower_ewma_count=0,
                lower_cpd_count=0,
            )
            return AnomalyAnalysisResult(
                status="no_overlap",
                status_message=(
                    "発電量データと気象データで重複する日付がありません。"
                    "同じ年の発電量 CSV と気象データ CSV を組み合わせて読み込んでください。"
                ),
                config=config,
                summary=empty_summary,
                weekly=[],
                events=[],
                excluded_incomplete_weeks=norm.excluded_incomplete_weeks,
                joined_days=0,
                excluded_power_incomplete_days=norm.excluded_power_incomplete_days,
                excluded_weather_missing_days=excluded_weather_missing_days,
            )

        seasonal_model = fit_harmonic_seasonal_model(
            norm.weekly,
            phase1_start_year=config.phase1_start_year,
            phase1_end_year=config.phase1_end_year,
        )
        if seasonal_model is None:
            raw_weekly_dtos = [
                WeeklyEfficiencyPoint(
                    week_mid_date=w.week_mid_date.isoformat(),
                    week_start_date=w.week_start_date.isoformat(),
                    actual_kwh=w.actual_kwh,
                    theoretical_kwh=w.theoretical_kwh,
                    efficiency=w.efficiency,
                    seasonal_index=None,
                    sa_efficiency=None,
                    baseline_sa_efficiency=None,
                    baseline_restored_efficiency=None,
                    expected_kwh=None,
                    is_phase1=False,
                    is_t2_excluded=False,
                )
                for w in norm.weekly
            ]
            period_label = (
                f"{norm.weekly[0].week_mid_date.strftime('%Y/%m/%d')} 〜 "
                f"{norm.weekly[-1].week_mid_date.strftime('%Y/%m/%d')}"
                if norm.weekly
                else "—"
            )
            insufficient_summary = HealthSummary(
                health_state="normal",
                period_label=period_label,
                complete_weeks=len(norm.weekly),
                phase1_label=phase1_label,
                latest_efficiency=norm.weekly[-1].efficiency if norm.weekly else None,
                latest_baseline_efficiency=None,
                latest_diff_pt=None,
                lower_alarm_count=0,
                lower_t2_count=0,
                lower_ewma_count=0,
                lower_cpd_count=0,
            )
            return AnomalyAnalysisResult(
                status="insufficient_data",
                status_message=(
                    f"季節調整の基準期間（{phase1_label}）の完全週データが不足しているため、"
                    "異常検知を実行できません。基準期間の CSV を追加するか、"
                    "詳細設定で基準期間を調整してください。"
                ),
                config=config,
                summary=insufficient_summary,
                weekly=raw_weekly_dtos,
                events=[],
                excluded_incomplete_weeks=norm.excluded_incomplete_weeks,
                joined_days=len(norm.joined_daily),
                excluded_power_incomplete_days=norm.excluded_power_incomplete_days,
                excluded_weather_missing_days=excluded_weather_missing_days,
            )

        weekly_sa = apply_multiplicative_seasonal_adjustment(
            norm.weekly,
            seasonal_model,
            filter_from_phase1_start=True,
        )
        spc_params = SpcParams(
            alpha_alarm=config.alpha_alarm,
            alpha_warn=config.alpha_warn,
            ewma_lambda=config.ewma_lambda,
            cpd_window_weeks=config.cpd_window_weeks,
        )
        spc_points = run_spc_detection(weekly_sa, params=spc_params)
        agg_events = aggregate_anomaly_events(
            spc_points,
            max_gap_weeks=spc_params.event_max_gap_weeks,
            cpd_max_tau_diff_weeks=spc_params.cpd_max_tau_diff_weeks,
        )
        summary_info = evaluate_health_summary(
            spc_points,
            agg_events,
            phase1_label=phase1_label,
        )

        weekly_dtos = [
            WeeklyEfficiencyPoint(
                week_mid_date=pt.week.record.week_mid_date.isoformat(),
                week_start_date=pt.week.record.week_start_date.isoformat(),
                actual_kwh=pt.week.record.actual_kwh,
                theoretical_kwh=pt.week.record.theoretical_kwh,
                efficiency=pt.week.record.efficiency,
                seasonal_index=pt.week.seasonal_index,
                sa_efficiency=pt.week.sa_efficiency,
                baseline_sa_efficiency=pt.baseline_sa_efficiency,
                baseline_restored_efficiency=pt.baseline_restored_efficiency,
                expected_kwh=pt.expected_kwh,
                is_phase1=pt.week.is_phase1,
                is_t2_excluded=pt.is_t2_excluded,
            )
            for pt in spc_points
        ]
        event_dtos = [
            AnomalyEvent(
                event_id=ev.event_id,
                method=ev.method,
                direction=ev.direction,
                level=ev.level,
                start_date=ev.start_date,
                end_date=ev.end_date,
                span_weeks=ev.span_weeks,
                tau_date=ev.tau_date,
                pre_level_sa=ev.pre_level_sa,
                post_level_sa=ev.post_level_sa,
                diff_pt=ev.diff_pt,
                diff_kwh=ev.diff_kwh,
                week_dates=ev.week_dates,
            )
            for ev in agg_events
        ]
        summary_dto = HealthSummary(
            health_state=summary_info.health_state,
            period_label=summary_info.period_label,
            complete_weeks=summary_info.complete_weeks,
            phase1_label=summary_info.phase1_label,
            latest_efficiency=summary_info.latest_efficiency,
            latest_baseline_efficiency=summary_info.latest_baseline_efficiency,
            latest_diff_pt=summary_info.latest_diff_pt,
            lower_alarm_count=summary_info.lower_alarm_count,
            lower_t2_count=summary_info.lower_t2_count,
            lower_ewma_count=summary_info.lower_ewma_count,
            lower_cpd_count=summary_info.lower_cpd_count,
        )

        status_msg: str | None = None
        result_status: str = "ok"
        if len(spc_points) < spc_params.t2_start_i:
            result_status = "insufficient_data"
            status_msg = (
                f"監視対象週数（{len(spc_points)} 週）が最小必要点数（{spc_params.t2_start_i} 週）"
                "未満のため、異常判定は算出対象外です。"
            )

        cpd_alarm_tbl = get_cpd_limits(
            spc_params.cpd_window_weeks,
            spc_params.alpha_alarm,
            m0=spc_params.cpd_m0,
        )
        cpd_warn_tbl = get_cpd_limits(
            spc_params.cpd_window_weeks,
            spc_params.alpha_warn,
            m0=spc_params.cpd_m0,
        )
        applied_thresholds = AppliedThresholds(
            ewma_alarm_limit=get_ewma_limit(spc_params.ewma_lambda, spc_params.alpha_alarm),
            ewma_warn_limit=get_ewma_limit(spc_params.ewma_lambda, spc_params.alpha_warn),
            cpd_alarm_limit_at_window=cpd_alarm_tbl[max(cpd_alarm_tbl)],
            cpd_warn_limit_at_window=cpd_warn_tbl[max(cpd_warn_tbl)],
        )

        return AnomalyAnalysisResult(
            status="insufficient_data" if result_status == "insufficient_data" else "ok",
            status_message=status_msg,
            config=config,
            summary=summary_dto,
            weekly=weekly_dtos,
            events=event_dtos,
            excluded_incomplete_weeks=norm.excluded_incomplete_weeks,
            joined_days=len(norm.joined_daily),
            excluded_power_incomplete_days=norm.excluded_power_incomplete_days,
            excluded_weather_missing_days=excluded_weather_missing_days,
            thresholds=applied_thresholds,
        )

    def execute(
        self,
        raw_files: Sequence[RawFileInput],
        *,
        weather_files: Sequence[RawFileInput] = (),
        config: AnalysisConfig | None = None,
        top_n_days: int = 5,
    ) -> AnalysisResult:
        """生ファイル群から月次比較および異常検知の全指標を算出し不変 DTO で返却する.

        Args:
            raw_files: アップロードされた発電量生ファイル一覧。
            weather_files: アップロードされた気象データ生ファイル一覧（省略時は月次比較のみ）。
            config: 解析設定プロファイル（省略時は既定値）。
            top_n_days: 補助指標（月内上位 N 日平均）の日数（既定 5）。

        Returns:
            集計・異常検知・検証結果を含む `AnalysisResult`。
        """
        effective_config = config or AnalysisConfig(top_n_days=top_n_days)
        effective_top_n = config.top_n_days if config is not None else top_n_days

        if not raw_files:
            return self._build_error_result(
                files=[],
                error_summary=(
                    "読み込み対象の発電量 CSV ファイルが見つかりません。"
                    "CSV が保存されたフォルダまたはファイルを選択してください。"
                ),
            )

        parsed_list = [self._parser.parse(raw_file) for raw_file in raw_files]
        validations = [parsed.validation for parsed in parsed_list]
        valid_parsed = [parsed for parsed in parsed_list if parsed.validation.status == "ok"]

        if not valid_parsed:
            return self._build_error_result(
                files=validations,
                error_summary=(
                    "読み込める発電量 CSV ファイルが 1 件もありませんでした。"
                    "各ファイルの原因と対処を確認のうえ、正しい CSV を渡し直してください。"
                ),
            )

        records = self._merger.merge(valid_parsed)
        if not records:
            return self._build_error_result(
                files=validations,
                error_summary=(
                    "結合後の有効な発電量データ行が 0 件でした。CSV の内容を確認してください。"
                ),
            )

        # --- 既存ベース機能：月次比較・連続時系列・日次詳細・年別集計 ---
        monthly_raw, excluded_info = aggregate_monthly(records)
        baseline_info = calculate_baselines(monthly_raw)
        diff_ratios = calculate_diff_ratios(monthly_raw, baseline_info)
        monthly_yoy = calculate_monthly_yoy(monthly_raw)
        continuous_info = calculate_continuous_series(monthly_raw)

        start_date = records[0].timestamp.date()
        end_date = records[-1].timestamp.date()
        daily_info, aux_info = calculate_daily_and_aux(
            records,
            monthly_raw,
            start_date=start_date,
            end_date=end_date,
            top_n_days=effective_top_n,
        )
        annual_info = calculate_annual_summaries(monthly_raw)

        excluded_power_files = len(validations) - len(valid_parsed)
        meta = PeriodMeta(
            period_label=f"{start_date.strftime('%Y/%m/%d')} 〜 {end_date.strftime('%Y/%m/%d')}",
            start_date=(start_date.year, start_date.month, start_date.day),
            end_date=(end_date.year, end_date.month, end_date.day),
            file_count=len(validations),
            valid_file_count=len(valid_parsed),
            excluded_file_count=excluded_power_files,
            record_count=len(records),
        )

        # --- 新規：気象データ検証・結合および異常検知パイプライン ---
        weather_validations: list[FileValidationResult] = []
        weather_meta: WeatherPeriodMeta | None = None
        anomaly_result: AnomalyAnalysisResult | None = None
        excluded_weather_files = 0

        if weather_files and self._weather_parser is not None and self._weather_merger is not None:
            parsed_weather = [self._weather_parser.parse(wf) for wf in weather_files]
            weather_validations = [pw.validation for pw in parsed_weather]
            valid_weather = [pw for pw in parsed_weather if pw.validation.status == "ok"]
            excluded_weather_files = len(weather_validations) - len(valid_weather)
            total_missing_days = sum(pw.excluded_missing_days for pw in valid_weather)

            if valid_weather:
                weather_records = self._weather_merger.merge(valid_weather)
                if weather_records:
                    w_start = weather_records[0].target_date
                    w_end = weather_records[-1].target_date
                    weather_meta = WeatherPeriodMeta(
                        period_label=(
                            f"{w_start.strftime('%Y/%m/%d')} 〜 {w_end.strftime('%Y/%m/%d')}"
                        ),
                        start_date=(w_start.year, w_start.month, w_start.day),
                        end_date=(w_end.year, w_end.month, w_end.day),
                        file_count=len(weather_validations),
                        valid_file_count=len(valid_weather),
                        excluded_file_count=excluded_weather_files,
                        valid_days=len(weather_records),
                        excluded_missing_days=total_missing_days,
                    )
                    anomaly_result = self._run_anomaly_pipeline(
                        records,
                        weather_records,
                        effective_config,
                        excluded_weather_missing_days=total_missing_days,
                    )

        years = sorted({rec.year for rec in monthly_raw})
        monthly_dtos = [
            MonthlyRecord(
                year=rec.year,
                month=rec.month,
                kwh=rec.kwh,
                complete=rec.complete,
                diff_ratio=diff_ratios.get((rec.year, rec.month)),
                yoy_ratio=monthly_yoy.get((rec.year, rec.month)),
            )
            for rec in monthly_raw
        ]
        baseline_dtos = [
            MonthlyBaseline(
                month=b.month,
                min_kwh=b.min_kwh,
                med_kwh=b.med_kwh,
                max_kwh=b.max_kwh,
                n_years=b.n_years,
                has_baseline=b.has_baseline,
            )
            for b in baseline_info
        ]
        excluded_dtos = [
            ExcludedMonth(
                year=e.year,
                month=e.month,
                kwh=e.kwh,
                exclude_reason=e.exclude_reason,
            )
            for e in excluded_info
        ]
        continuous_dtos = [
            ContinuousPoint(
                ym=c.ym,
                kwh=c.kwh,
                complete=c.complete,
                rolling_12m_kwh=c.rolling_12m_kwh,
            )
            for c in continuous_info
        ]
        daily_dtos = {
            ym: DailyMonthDetail(
                values=detail.values,
                missing_days=detail.missing_days,
                top_n=detail.top_n,
            )
            for ym, detail in daily_info.items()
        }
        aux_dtos = [
            AuxMetricPoint(
                year=a.year,
                month=a.month,
                top_n_avg=a.top_n_avg,
                valid_days=a.valid_days,
            )
            for a in aux_info
        ]
        annual_dtos = [
            AnnualSummary(
                year=a.year,
                complete_months=a.complete_months,
                annual_kwh=a.annual_kwh,
                yoy_ratio=a.yoy_ratio,
            )
            for a in annual_info
        ]

        has_partial = (excluded_power_files > 0) or (excluded_weather_files > 0)
        return AnalysisResult(
            status="partial" if has_partial else "ok",
            files=validations,
            meta=meta,
            years=years,
            monthly=monthly_dtos,
            baseline=baseline_dtos,
            excluded_months=excluded_dtos,
            continuous=continuous_dtos,
            daily=daily_dtos,
            aux_metric=aux_dtos,
            annual=annual_dtos,
            error_summary=None,
            weather_files=weather_validations,
            weather_meta=weather_meta,
            anomaly=anomaly_result,
        )
