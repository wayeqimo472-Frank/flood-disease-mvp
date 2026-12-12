from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path

import pandas as pd

from case_pack import DEFAULT_CASE_ID, get_case_pack
from risk_engine import FieldScenario, assess

HISTORICAL_REPLAY_DIR = Path(__file__).resolve().parent / "data" / "historical_replay"

RISK_PRIORITY_ORDER = {
    "很高": 0,
    "高—很高": 1,
    "高": 2,
    "中—高": 3,
    "中": 4,
    "低—中": 5,
    "低": 6,
    "仅监测（无本地定量校准）": 7,
    "数据不足": 8,
}

REMOTE_SCREENING_EVENTS: tuple[dict[str, str], ...] = (
    {
        "slug": "sheqi_2024",
        "label": "河南南阳社旗（2024 平原内涝）",
        "county": "社旗县",
        "admin_level_1": "河南省",
        "admin_level_2": "南阳市",
        "region_code": "CN-HA",
        "default_date": "2024-07-17",
        "default_stage": "VT",
    },
    {
        "slug": "xunxian_2021",
        "label": "河南鹤壁浚县（2021 蓄滞洪区长历时淹水）",
        "county": "浚县",
        "admin_level_1": "河南省",
        "admin_level_2": "鹤壁市",
        "region_code": "CN-HA",
        "default_date": "2021-07-28",
        "default_stage": "VT",
    },
    {
        "slug": "zhuozhou_2023",
        "label": "河北保定涿州（2023 超标准行洪）",
        "county": "涿州市",
        "admin_level_1": "河北省",
        "admin_level_2": "保定市",
        "region_code": "CN-HE",
        "default_date": "2023-08-05",
        "default_stage": "VT",
    },
)


SCOPE_COLUMNS = [
    "case_id",
    "region_code",
    "country_code",
    "admin_level_1",
    "admin_level_2",
    "crop_code",
]
UNIT_COLUMNS = [
    "yield_kg_ha",
    "intervention_cost_per_ha",
    "currency_code",
]
METADATA_COLUMNS = [
    "record_id",
    "field_id",
    *SCOPE_COLUMNS,
    "observation_date",
    "observer",
    "county",
    "village",
    "plot_code",
    "longitude",
    "latitude",
    "flood_start_date",
    "drainage_date",
    "max_water_depth_cm",
    "first_symptom_date",
    "weather_source",
    "flood_source",
    "disease_source",
    "intervention_summary",
    "intervention_cost_yuan_per_mu",
    "yield_kg_per_mu",
    "yield_loss_pct",
    *UNIT_COLUMNS,
    "evidence_level",
    "notes",
]
SCENARIO_COLUMNS = [
    "crop_stage",
    "flood_days",
    "waterlog_days",
    "drainage_delay_hours",
    "standing_water",
    "target_disease",
    "symptom_status",
    "diagnosis_status",
    "pre_flood_baseline",
    "cultivar_name",
    "disease_pressure",
    "temperature_c",
    "humidity_pct",
    "wind_speed_ms",
]
TEMPLATE_COLUMNS = METADATA_COLUMNS + SCENARIO_COLUMNS
REQUIRED_COLUMNS = ["field_id", *SCENARIO_COLUMNS]
RESULT_COLUMNS = [
    *METADATA_COLUMNS,
    *SCENARIO_COLUMNS,
    "lwd_proxy_wet_hours",
    "sar_continuous_flood_days",
    "data_completeness",
    "risk_label",
    "surface_water_status",
    "waterlogging_status",
    "environment_suitability",
    "field_evidence_status",
    "regional_flood_status",
    "drainage_status",
    "scouting_status",
    "diagnosis_window_status",
    "treatment_status",
    "missing_inputs",
]


def template_csv() -> bytes:
    return pd.DataFrame(columns=TEMPLATE_COLUMNS).to_csv(
        index=False,
        encoding="utf-8-sig",
    ).encode("utf-8-sig")


def read_csv_bytes(data: bytes) -> pd.DataFrame:
    last_error: UnicodeDecodeError | None = None
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return pd.read_csv(
                BytesIO(data),
                dtype=str,
                keep_default_na=False,
                encoding=encoding,
            )
        except UnicodeDecodeError as error:
            last_error = error
    raise ValueError("CSV编码无法识别，请使用UTF-8或GB18030保存。") from last_error


def _text(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text or None


def _number(
    value: object,
    column: str,
    row_number: int,
    errors: list[dict[str, str]],
) -> float | None:
    text = _text(value)
    if text is None:
        return None
    try:
        return float(text)
    except ValueError:
        errors.append(
            {
                "行号": str(row_number),
                "字段": column,
                "错误": f"不是有效数值：{text}",
            }
        )
        return None


def _standing_water(
    value: object,
    row_number: int,
    errors: list[dict[str, str]],
) -> bool | None:
    text = (_text(value) or "unknown").lower()
    if text in {"unknown", "未知", ""}:
        return None
    if text in {"yes", "true", "1", "是", "有"}:
        return True
    if text in {"no", "false", "0", "否", "无"}:
        return False
    errors.append(
        {
            "行号": str(row_number),
            "字段": "standing_water",
            "错误": f"应为 yes/no/unknown，实际为：{text}",
        }
    )
    return None


def assess_csv(data: bytes) -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = read_csv_bytes(data)
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing_columns:
        errors = pd.DataFrame(
            [
                {
                    "行号": "文件",
                    "字段": column,
                    "错误": "缺少必需列",
                }
                for column in missing_columns
            ],
            columns=["行号", "字段", "错误"],
        )
        return pd.DataFrame(columns=RESULT_COLUMNS), errors

    results: list[dict[str, object]] = []
    errors: list[dict[str, str]] = []
    for index, row in frame.iterrows():
        row_number = index + 2
        row_error_count = len(errors)
        field_id = _text(row.get("field_id"))
        if field_id is None:
            errors.append(
                {
                    "行号": str(row_number),
                    "字段": "field_id",
                    "错误": "田块编号不能为空",
                }
            )
            continue

        try:
            case_id = _text(row.get("case_id")) or DEFAULT_CASE_ID
            pack = get_case_pack(case_id)
            scenario = FieldScenario(
                crop_stage=_text(row.get("crop_stage")),
                flood_days=_number(row.get("flood_days"), "flood_days", row_number, errors),
                waterlog_days=_number(
                    row.get("waterlog_days"), "waterlog_days", row_number, errors
                ),
                drainage_delay_hours=_number(
                    row.get("drainage_delay_hours"),
                    "drainage_delay_hours",
                    row_number,
                    errors,
                ),
                standing_water=_standing_water(
                    row.get("standing_water"), row_number, errors
                ),
                target_disease=_text(row.get("target_disease")),
                symptom_status=_text(row.get("symptom_status")),
                diagnosis_status=_text(row.get("diagnosis_status")) or "not_assessed",
                pre_flood_baseline=_text(row.get("pre_flood_baseline")) or "unknown",
                cultivar_name=_text(row.get("cultivar_name")) or "unknown",
                disease_pressure=_text(row.get("disease_pressure")) or "unknown",
                temperature_c=_number(
                    row.get("temperature_c"), "temperature_c", row_number, errors
                ),
                humidity_pct=_number(
                    row.get("humidity_pct"), "humidity_pct", row_number, errors
                ),
                wind_speed_ms=_number(
                    row.get("wind_speed_ms"), "wind_speed_ms", row_number, errors
                ),
                case_id=case_id,
                lwd_proxy_wet_hours=_number(
                    row.get("lwd_proxy_wet_hours"),
                    "lwd_proxy_wet_hours",
                    row_number,
                    errors,
                ),
                sar_continuous_flood_days=_number(
                    row.get("sar_continuous_flood_days"),
                    "sar_continuous_flood_days",
                    row_number,
                    errors,
                ),
            )
            if len(errors) > row_error_count:
                continue
            assessment = assess(scenario)
        except (TypeError, ValueError) as error:
            errors.append(
                {
                    "行号": str(row_number),
                    "字段": "scenario",
                    "错误": str(error),
                }
            )
            continue

        result = {column: row.get(column, "") for column in TEMPLATE_COLUMNS}
        result.update(
            {
                "case_id": scenario.case_id,
                "region_code": _text(row.get("region_code")) or pack.region_code,
                "country_code": _text(row.get("country_code")) or pack.country_code,
                "crop_code": _text(row.get("crop_code")) or pack.crop_code,
                "currency_code": (
                    _text(row.get("currency_code"))
                    or str(pack.config.get("currency_code") or "")
                ),
                "crop_stage": scenario.crop_stage or "",
                "flood_days": scenario.flood_days,
                "waterlog_days": scenario.waterlog_days,
                "drainage_delay_hours": scenario.drainage_delay_hours,
                "standing_water": (
                    "unknown"
                    if scenario.standing_water is None
                    else "yes"
                    if scenario.standing_water
                    else "no"
                ),
                "target_disease": scenario.target_disease or "",
                "symptom_status": scenario.symptom_status or "",
                "diagnosis_status": scenario.diagnosis_status,
                "pre_flood_baseline": scenario.pre_flood_baseline,
                "cultivar_name": scenario.cultivar_name,
                "disease_pressure": scenario.disease_pressure or "unknown",
                "temperature_c": scenario.temperature_c,
                "humidity_pct": scenario.humidity_pct,
                "wind_speed_ms": scenario.wind_speed_ms,
                "lwd_proxy_wet_hours": scenario.lwd_proxy_wet_hours,
                "sar_continuous_flood_days": scenario.sar_continuous_flood_days,
                "data_completeness": assessment.data_completeness,
                "risk_label": assessment.risk_label,
                "surface_water_status": assessment.surface_water_status,
                "waterlogging_status": assessment.waterlogging_status,
                "environment_suitability": assessment.environment_suitability,
                "field_evidence_status": assessment.field_evidence_status,
                "regional_flood_status": assessment.regional_flood_class,
                "drainage_status": assessment.windows[0].status,
                "scouting_status": assessment.windows[1].status,
                "diagnosis_window_status": assessment.windows[2].status,
                "treatment_status": assessment.windows[3].status,
                "missing_inputs": "、".join(assessment.missing_inputs),
            }
        )
        results.append(result)

    return (
        pd.DataFrame(results, columns=RESULT_COLUMNS),
        pd.DataFrame(errors, columns=["行号", "字段", "错误"]),
    )


def _numeric_sort_key(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(-1.0)


def sort_results_by_priority(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a copy sorted from highest operational priority to lowest with 1-based rank."""
    if frame.empty:
        return frame.copy()
    ordered = frame.copy()
    ordered["_prio_rank"] = (
        ordered.get("risk_label", pd.Series("", index=ordered.index))
        .astype(str)
        .map(lambda label: RISK_PRIORITY_ORDER.get(label, 99))
    )
    ordered["_flood_sort"] = -_numeric_sort_key(
        ordered.get("flood_days", pd.Series(None, index=ordered.index))
    )
    ordered["_waterlog_sort"] = -_numeric_sort_key(
        ordered.get("waterlog_days", pd.Series(None, index=ordered.index))
    )
    ordered["_sar_sort"] = -_numeric_sort_key(
        ordered.get("sar_continuous_flood_days", pd.Series(None, index=ordered.index))
    )
    ordered["_field_sort"] = ordered.get(
        "field_id", pd.Series("", index=ordered.index)
    ).astype(str)
    ordered = ordered.sort_values(
        by=["_prio_rank", "_flood_sort", "_waterlog_sort", "_sar_sort", "_field_sort"],
        kind="mergesort",
    ).drop(
        columns=["_prio_rank", "_flood_sort", "_waterlog_sort", "_sar_sort", "_field_sort"]
    ).reset_index(drop=True)
    if "priority_order" in ordered.columns:
        ordered["priority_order"] = range(1, len(ordered) + 1)
    else:
        ordered.insert(0, "priority_order", range(1, len(ordered) + 1))
    return ordered


def list_remote_screening_events() -> list[dict[str, str]]:
    available: list[dict[str, str]] = []
    for item in REMOTE_SCREENING_EVENTS:
        sar_path = HISTORICAL_REPLAY_DIR / f"{item['slug']}_sar_flood_metrics.csv"
        weather_path = HISTORICAL_REPLAY_DIR / f"{item['slug']}_weather_daily.csv"
        if sar_path.is_file() and weather_path.is_file():
            available.append(dict(item))
    return available


def list_remote_screening_dates(event_slug: str) -> list[str]:
    weather_path = HISTORICAL_REPLAY_DIR / f"{event_slug}_weather_daily.csv"
    if not weather_path.is_file():
        return []
    weather = pd.read_csv(weather_path, dtype=str)
    return [str(val).strip() for val in weather["date"].dropna().tolist() if str(val).strip()]


def _parse_iso_date(raw: object) -> date | None:
    text = _text(raw)
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def build_round1_remote_screening_csv(
    event_slug: str,
    obs_date: str,
    crop_stage: str = "VT",
    target_disease: str = "southern_rust",
    disease_pressure: str = "high",
    case_id: str = DEFAULT_CASE_ID,
) -> tuple[str, bytes]:
    """Build a Round-1 no-field-visit CSV from cached Sentinel-1 SAR + daily weather."""
    event = next((item for item in REMOTE_SCREENING_EVENTS if item["slug"] == event_slug), None)
    if event is None:
        raise ValueError(f"不支持的远程粗排事件：{event_slug}")

    sar_path = HISTORICAL_REPLAY_DIR / f"{event_slug}_sar_flood_metrics.csv"
    weather_path = HISTORICAL_REPLAY_DIR / f"{event_slug}_weather_daily.csv"
    if not sar_path.is_file() or not weather_path.is_file():
        raise ValueError(f"缺少遥感或气象回放文件：{event_slug}")

    target_dt = _parse_iso_date(obs_date)
    if target_dt is None:
        raise ValueError(f"观测日期无效：{obs_date}")

    weather_df = pd.read_csv(weather_path, dtype=str, keep_default_na=False)
    weather_match = weather_df.loc[weather_df["date"].str.strip() == obs_date]
    if weather_match.empty:
        raise ValueError(f"事件 {event_slug} 缺少 {obs_date} 的气象数据")
    wrow = weather_match.iloc[0]

    sar_df = pd.read_csv(sar_path, dtype=str, keep_default_na=False)
    if sar_df.empty:
        raise ValueError(f"事件 {event_slug} 缺少 SAR 样方记录")

    pack = get_case_pack(case_id)
    columns = [*TEMPLATE_COLUMNS, "lwd_proxy_wet_hours", "sar_continuous_flood_days"]
    rows: list[dict[str, object]] = []

    for idx, (field_id, group) in enumerate(sar_df.groupby("field_id", sort=False), start=1):
        pct_vals = pd.to_numeric(group["flooded_area_pct"], errors="coerce").dropna()
        peak_pct = float(pct_vals.max()) if not pct_vals.empty else 0.0
        flood_start = _parse_iso_date(group["flood_start_date"].iloc[0])
        flood_end = _parse_iso_date(group["flood_end_date"].iloc[0])
        recession = _parse_iso_date(group["recession_date"].iloc[0]) or flood_end

        # shortcut: estimates plot flood/waterlog days from regional SAR dates scaled by plot peak extent; replace once dense per-plot water-level telemetry exists
        is_flooded_plot = flood_start is not None and peak_pct >= 5.0
        if not is_flooded_plot or target_dt < flood_start:
            flood_days = 0.0
            waterlog_days = 0.0
            sar_days = 0.0
            standing = "no"
            drain_delay = 0.0
        else:
            effective_end = recession or flood_end or target_dt
            if target_dt <= effective_end:
                raw_days = float((target_dt - flood_start).days + 1)
                # Distinguish lightly flooded plots (<20% SAR area) from heavily flooded plots
                scale = 0.5 if peak_pct < 20.0 else 1.0
                flood_days = round(max(1.0, raw_days * scale), 1)
                sar_days = round(raw_days, 1)
                waterlog_days = 0.0
                standing = "yes"
                drain_delay = round(flood_days * 24.0, 1)
            else:
                total_flood = float(max(1, (effective_end - flood_start).days))
                scale = 0.5 if peak_pct < 20.0 else 1.0
                flood_days = round(max(1.0, total_flood * scale), 1)
                sar_days = round(total_flood, 1)
                days_after = (target_dt - effective_end).days
                waterlog_days = float(min(days_after, 10))
                standing = "no"
                drain_delay = round(min(total_flood * 24.0, 720.0), 1)

        temp_val = _text(wrow.get("mean_temp_c")) or ""
        rh_val = _text(wrow.get("mean_rh_pct")) or ""
        lwd_val = _text(wrow.get("dpd_physical_wet_hours")) or ""

        row: dict[str, object] = {col: "" for col in columns}
        row.update(
            {
                "record_id": f"R1-{event_slug.upper()}-{idx:03d}",
                "field_id": str(field_id),
                "case_id": case_id,
                "region_code": event["region_code"],
                "country_code": pack.country_code,
                "admin_level_1": event["admin_level_1"],
                "admin_level_2": event["admin_level_2"],
                "crop_code": pack.crop_code,
                "observation_date": obs_date,
                "observer": "远程遥感气象自动初筛",
                "county": event["county"],
                "plot_code": str(field_id),
                "flood_start_date": flood_start.isoformat() if (is_flooded_plot and flood_start) else "",
                "drainage_date": recession.isoformat() if (is_flooded_plot and recession) else "",
                "weather_source": "Open-Meteo/NASA POWER 网格气象（无需下田）",
                "flood_source": f"Sentinel-1A SAR 遥感初筛（峰值淹没 {peak_pct:.1f}%，待现场核实）",
                "disease_source": "尚未下田观测（待第二轮核实）",
                "evidence_level": "REMOTE_SCREENING",
                "notes": (
                    f"第一轮远程粗排（无需下田）；SAR峰值淹没比例 {peak_pct:.1f}%；"
                    "症状、诊断与现场作业风速保持留空，待第二轮精准下田回填。"
                ),
                "crop_stage": crop_stage,
                "flood_days": flood_days,
                "waterlog_days": waterlog_days,
                "drainage_delay_hours": drain_delay,
                "standing_water": standing,
                "target_disease": target_disease,
                "symptom_status": "",
                "diagnosis_status": "not_assessed",
                "pre_flood_baseline": "unknown",
                "cultivar_name": "unknown",
                "disease_pressure": disease_pressure,
                "temperature_c": temp_val,
                "humidity_pct": rh_val,
                "wind_speed_ms": "",
                "lwd_proxy_wet_hours": lwd_val,
                "sar_continuous_flood_days": sar_days,
            }
        )
        rows.append(row)

    file_name = f"round1_remote_{event_slug}_{obs_date}.csv"
    csv_bytes = pd.DataFrame(rows, columns=columns).to_csv(
        index=False, encoding="utf-8-sig"
    ).encode("utf-8-sig")
    return file_name, csv_bytes


def result_csv(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
