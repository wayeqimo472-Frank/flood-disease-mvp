import sqlite3
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import pandas as pd
import streamlit as st

from batch_io import (
    assess_csv,
    build_round1_remote_screening_csv,
    list_remote_screening_dates,
    list_remote_screening_events,
    result_csv,
    sort_results_by_priority,
    template_csv,
)
from storage import (
    DEFAULT_DB_PATH,
    create_backup,
    initialize_database,
    list_import_batches,
    load_batch_results,
    load_raw_batch,
    save_import_batch,
)
from ui_components import page_header, render_supporting_media
from ui_common import (
    CASE_CONFIG,
    CASE_PACK,
    DISEASE_LABELS,
    PRESSURE_LABELS,
    STAGE_LABELS,
    WINDOW_STATUS_LABELS,
    load_field_record_into_risk_page,
    render_assessment_status,
)


initialize_database()
page_header(
    "田块数据管理",
    "逐行记录田块观测，保留缺失值，并将有效结果写入本地数据库。",
    meta=[CASE_PACK.name, "CSV / SQLite"],
)
render_assessment_status()
st.caption(
    "每行代表一个田块在某次观测时点的记录。空单元格保留为未知，不按0处理；"
    "同一田块可提交多行表示重复观测。"
)
st.info(
    f"CSV计算完成后写入本地SQLite数据库：{DEFAULT_DB_PATH}。"
    "刷新页面或重启应用后，导入批次仍可重新载入。"
)
st.caption(
    "当前仍是单用户、无登录模式；页面切换保留当前上传，数据库保存每次不同内容的导入批次。"
    "相同文件按SHA256自动去重，不重复入库。"
)
render_supporting_media()
if st.button("创建本地数据库备份"):
    try:
        backup_path = create_backup()
    except (OSError, sqlite3.Error, ValueError) as error:
        st.error(f"备份失败：{error}")
    else:
        st.success(f"备份已创建：{backup_path}")


def _clear_field_upload() -> None:
    st.session_state.pop("field_upload", None)
    st.session_state.pop("field_uploader", None)


def _ingest_csv_into_session(file_name: str, content: bytes) -> None:
    signature = sha256(content).hexdigest()
    current_upload = st.session_state.get("field_upload")
    if current_upload is not None and current_upload["signature"] == signature:
        return
    try:
        batch_results, batch_errors = assess_csv(content)
    except ValueError as error:
        st.error(f"新上传文件未应用：{error}")
        return
    version = 1 if current_upload is None else current_upload["version"] + 1
    try:
        batch_id = save_import_batch(
            file_name,
            content,
            batch_results,
            batch_errors,
        )
    except (OSError, sqlite3.Error, ValueError) as error:
        batch_id = None
        st.error(f"文件已计算，但写入数据库失败：{error}")
    st.session_state.field_upload = {
        "file_name": file_name,
        "content": content,
        "size": len(content),
        "uploaded_at": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
        "signature": signature,
        "version": version,
        "results": batch_results,
        "errors": batch_errors,
        "batch_id": batch_id,
    }


def _render_triage_summary_and_handoff(
    raw_results: pd.DataFrame,
    key_prefix: str,
) -> pd.DataFrame:
    sorted_df = sort_results_by_priority(raw_results)
    summary_cols = [
        ("priority_order", "排查序号"),
        ("field_id", "田块编号"),
        ("risk_label", "处置优先级"),
        ("drainage_status", "第一步·排水"),
        ("scouting_status", "第二步·巡田"),
        ("diagnosis_window_status", "第三步·查病因"),
        ("treatment_status", "第四步·防控"),
        ("missing_inputs", "待现场核查缺项"),
    ]
    summary_rows: list[dict[str, object]] = []
    for _, row in sorted_df.iterrows():
        entry: dict[str, object] = {}
        for col, label in summary_cols:
            val = row.get(col, "")
            if col.endswith("_status") and str(val) in WINDOW_STATUS_LABELS:
                entry[label] = WINDOW_STATUS_LABELS[str(val)]
            else:
                entry[label] = "" if pd.isna(val) else val
        summary_rows.append(entry)
    st.caption("已按处置优先级从高到低自动排序，每块田同步给出四段窗口状态：")
    st.dataframe(
        pd.DataFrame(summary_rows),
        hide_index=True,
        width="stretch",
        height=min(280, 44 + 35 * len(summary_rows)),
    )

    options = list(range(len(sorted_df)))

    def _fmt_option(idx: int) -> str:
        r = sorted_df.iloc[idx]
        missing = str(r.get("missing_inputs") or "").strip()
        miss_hint = f" | 待补：{missing[:24]}" if missing else ""
        return f"第 {r['priority_order']} 位 · {r['field_id']}（{r['risk_label']}）{miss_hint}"

    pick_col, btn_col = st.columns([1.4, 0.8], vertical_alignment="bottom")
    with pick_col:
        selected_idx = st.selectbox(
            "选择地块进入第二轮现场回填与四窗口/抗抖动细查",
            options=options,
            format_func=_fmt_option,
            key=f"{key_prefix}_handoff_select",
        )
    with btn_col:
        if st.button(
            "一键带入风险情景筛查页",
            key=f"{key_prefix}_handoff_btn",
            type="primary",
            width="stretch",
        ):
            load_field_record_into_risk_page(sorted_df.iloc[selected_idx].to_dict())
            st.switch_page("pages/2_risk.py")

    return sorted_df


LOCAL_TRIAL_TEMPLATE_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "local_trial_observation_template_v0.1.csv"
)

remote_events = list_remote_screening_events()
if remote_events and CASE_PACK.case_id == "henan_maize_2026":
    with st.expander(
        "第一轮：无需下田，一键生成远程粗排表（雷达卫星 + 开放气象）",
        expanded=False,
    ):
        st.caption(
            "基于已校验的 Sentinel-1 雷达淹没时序与逐日气象网格，按播期台账批量生成第一轮粗排表。"
            "症状、诊断与现场作业风速保持留空，排清先后顺序后再带清单精准下田。"
        )
        ev_map = {item["slug"]: item for item in remote_events}
        c1, c2, c3, c4 = st.columns([1.3, 1.0, 0.9, 0.9])
        with c1:
            selected_slug = st.selectbox(
                "受灾区域事件",
                options=list(ev_map),
                format_func=lambda slug: ev_map[slug]["label"],
                key="round1_event_slug",
            )
        dates = list_remote_screening_dates(selected_slug)
        default_date = ev_map[selected_slug]["default_date"]
        date_idx = dates.index(default_date) if default_date in dates else max(len(dates) - 1, 0)
        with c2:
            selected_date = st.selectbox(
                "粗排日期",
                options=dates,
                index=date_idx,
                key=f"round1_date::{selected_slug}",
            )
        stage_keys = list(STAGE_LABELS)
        default_stage = ev_map[selected_slug]["default_stage"]
        stage_idx = stage_keys.index(default_stage) if default_stage in stage_keys else 0
        with c3:
            selected_stage = st.selectbox(
                "区域玉米生育期（按播期）",
                options=stage_keys,
                index=stage_idx,
                format_func=STAGE_LABELS.get,
                key="round1_crop_stage",
            )
        pressure_keys = list(PRESSURE_LABELS)
        pressure_idx = pressure_keys.index("high") if "high" in pressure_keys else 0
        with c4:
            selected_pressure = st.selectbox(
                "区域病害预警压力",
                options=pressure_keys,
                index=pressure_idx,
                format_func=PRESSURE_LABELS.get,
                key="round1_disease_pressure",
            )
        if st.button(
            "一键生成第一轮远程粗排表并排序",
            key="round1_generate_btn",
            type="primary",
        ):
            r1_name, r1_bytes = build_round1_remote_screening_csv(
                event_slug=selected_slug,
                obs_date=selected_date,
                crop_stage=selected_stage,
                disease_pressure=selected_pressure,
                case_id=CASE_PACK.case_id,
            )
            _ingest_csv_into_session(r1_name, r1_bytes)
            st.success(f"已生成并计算第一轮远程粗排表：{r1_name}")

template_col, upload_col = st.columns([0.7, 1.3], gap="large")
with template_col:
    st.download_button(
        "下载空白CSV模板",
        data=template_csv(),
        file_name="field_observation_template_v0.6.csv",
        mime="text/csv",
        width="stretch",
    )
    if LOCAL_TRIAL_TEMPLATE_PATH.is_file():
        st.download_button(
            "下载本地模拟渍水试验模板",
            data=LOCAL_TRIAL_TEMPLATE_PATH.read_bytes(),
            file_name=LOCAL_TRIAL_TEMPLATE_PATH.name,
            mime="text/csv",
            width="stretch",
        )
        st.caption("本地对照/渍水处理试验流程详见 `docs/dual_track_validation_plan_v0.1.md`。")
    with st.expander("CSV字段与取值说明", expanded=False):
        disease_codes = "、".join(f"`{key}`" for key in DISEASE_LABELS)
        st.markdown(
            f"""
            - `case_id`：当前默认 `{CASE_PACK.case_id}`；留空时使用当前案例包
            - 地区与作物：`region_code`、`country_code`、`crop_code`
            - 行政层级：`admin_level_1`、`admin_level_2`，可保留原 `county`、`village`
            - 当前案例疾病输入代码：{disease_codes}
            - 症状：`none`、`sparse`、`obvious`
            - 诊断：`not_assessed`、`suspected`、`confirmed_fungal`、`confirmed_nonfungal`
            - 基线：`unknown`、`none`、`sporadic`、`established`
            - 水状态：`yes`、`no`、`unknown`
            - 病害压力：`low`、`moderate`、`high`、`unknown`
            - 统一产量单位：`yield_kg_ha`；统一成本单位：`intervention_cost_per_ha`
            - 货币：`currency_code`，当前案例默认 `{CASE_CONFIG.get("currency_code", "")}`
            - `field_id`为必填；数值缺失可留空
            """
        )
with upload_col:
    uploaded_csv = st.file_uploader(
        "上传田块记录CSV",
        type=["csv"],
        accept_multiple_files=False,
        key="field_uploader",
    )

if uploaded_csv is not None:
    _ingest_csv_into_session(uploaded_csv.name, uploaded_csv.getvalue())

current_upload = st.session_state.get("field_upload")
if current_upload is None:
    st.caption("当前会话暂无上传记录。")
else:
    st.subheader("当前会话上传")
    st.write(
        f"**文件：** {current_upload['file_name']}  "
        f"**版本：** v{current_upload['version']}  "
        f"**大小：** {current_upload['size'] / 1024:.1f} KB  "
        f"**上传时间：** {current_upload['uploaded_at']}  "
        f"**数据库批次：** "
        f"{current_upload['batch_id'] if current_upload.get('batch_id') else '未写入'}"
    )
    st.button("清除当前会话上传", on_click=_clear_field_upload)
    batch_errors = current_upload["errors"]
    batch_results = current_upload["results"]
    if not batch_errors.empty:
        st.error(
            f"有 {len(batch_errors)} 行校验失败；其余 {len(batch_results)} 行已正常计算。"
        )
        st.dataframe(batch_errors, hide_index=True, width="stretch")
    if not batch_results.empty:
        st.success(f"当前版本包含 {len(batch_results)} 条有效记录。")
        sorted_results = _render_triage_summary_and_handoff(
            batch_results,
            key_prefix="current_batch",
        )
        with st.expander("展开全部原始字段与完整计算结果", expanded=False):
            st.dataframe(sorted_results, hide_index=True, width="stretch", height=320)
        stdownload, original_download = st.columns(2)
        with stdownload:
            st.download_button(
                "下载按优先级排序的完整计算结果CSV",
                data=result_csv(sorted_results),
                file_name="field_assessment_results_sorted.csv",
                mime="text/csv",
                width="stretch",
            )
        with original_download:
            st.download_button(
                "下载原始上传CSV",
                data=current_upload["content"],
                file_name=current_upload["file_name"],
                mime="text/csv",
                width="stretch",
            )
    elif batch_errors.empty:
        st.warning("CSV没有数据行。")

history = list_import_batches(limit=12)
if history:
    st.subheader("本地数据库导入历史")
    history_frame = pd.DataFrame(history)[
        [
            "batch_id",
            "file_name",
            "case_ids",
            "valid_rows",
            "invalid_rows",
            "size_bytes",
            "imported_at",
        ]
    ].rename(
        columns={
            "batch_id": "批次",
            "file_name": "文件",
            "case_ids": "案例包",
            "valid_rows": "有效行",
            "invalid_rows": "错误行",
            "size_bytes": "字节",
            "imported_at": "导入时间",
        }
    )
    st.dataframe(history_frame, hide_index=True, width="stretch")
    batch_ids = [item["batch_id"] for item in history]
    selected_batch_id = st.selectbox(
        "载入数据库批次",
        options=batch_ids,
        format_func=lambda value: f"批次 {value}",
        key="history_batch_id",
    )
    persisted_results = load_batch_results(selected_batch_id)
    if not persisted_results.empty:
        st.caption(f"批次 {selected_batch_id} 共 {len(persisted_results)} 条有效记录。")
        sorted_persisted = _render_triage_summary_and_handoff(
            persisted_results,
            key_prefix=f"history_batch_{selected_batch_id}",
        )
        with st.expander("展开数据库批次完整字段", expanded=False):
            st.dataframe(
                sorted_persisted,
                hide_index=True,
                width="stretch",
                height=280,
            )
        persisted_name, persisted_raw = load_raw_batch(selected_batch_id)
        result_download, raw_download = st.columns(2)
        with result_download:
            st.download_button(
                "下载数据库批次排序结果",
                data=result_csv(sorted_persisted),
                file_name=f"batch_{selected_batch_id}_results.csv",
                mime="text/csv",
                width="stretch",
            )
        with raw_download:
            st.download_button(
                "下载数据库原始CSV",
                data=persisted_raw,
                file_name=persisted_name,
                mime="text/csv",
                width="stretch",
            )
