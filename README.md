# 农田涝渍与作物病害风险决策支持系统

面向多区域和多作物情景，整理涝渍暴露、作物状态、病害证据与干预窗口。当前版本包含参数先验、风险计算核心、不确定性区间与决策稳健性分析、可切换案例包、本地 SQLite 持久化、物理对照与时序特征 LWD 代理校准（含可靠性校准曲线）、三事件历史 SAR/气象回放（社旗 2024 / 浚县 2021 / 涿州 2023）、双轨验证规程以及 Streamlit 七页原型。

当前案例包：

- `henan_maize_2026`：唯一完成本地定量规则封装的默认案例；
- `us_corn_belt_cscap_2011_2015`：美国玉米带CC0公开观测案例，只提供监测框架，不输出本地定量风险。

## 当前文件

- `data/model_parameter_priors_v0.2.csv`、`data/decision_rules_v0.3.csv`、`data/gap_availability_v0.1.csv`：v0.5历史输入，保留用于审计。
- `case_packs/henan_maize_2026/case.json`：河南夏玉米案例的元数据、标签、品种、病害和预设。
- `case_packs/henan_maize_2026/`：案例包独占的参数、规则和缺口表。
- `case_packs/us_corn_belt_cscap_2011_2015/`：美国玉米带公开数据、处理结果和监测案例。
- `case_pack.py`：案例包发现、读取和路径校验。
- `storage.py`：本地 SQLite 观测批次、田块记录和计算历史。
- `data_integration.py`：公开数据导入、ICASA 映射、GeoJSON 与 SAR 指标校验。
- `data/icasa_field_mapping_v0.1.csv`：本项目字段与 ICASA 标准变量子集的映射。
- `tools/import_public_data.py`：把美国 CSCAP、公开证据和缺口表写入 `app.db`。
- `data/public_dataset_register_v0.2.csv`：公开数据来源、许可、字段边界和本地状态。
- `data/public_data_gap_matrix_v0.2.csv`：项目级P0—P2数据缺口矩阵。
- `data/all_missing_data_v0.3.csv`：50项逐字段缺失数据总表。
- `data/public_evidence_v0.2/`：One Acre Fund、受淹玉米试验、DIVINE、意大利 LWD 及多要素 LWD 校准模型与交叉验证结果。
- `lwd_calibration.py`：露点差/VPD 物理特征、Gleason CART 与 RH 滞回零参数物理基线、时序特征多要素 LWD 代理概率估算、可靠性校准分箱与缺失值安全边界。
- `tools/build_public_evidence_v0_2.py`：公开证据文件重建脚本。
- `tools/build_lwd_calibration.py`：意大利 7 站点留一交叉验证与西班牙 DIVINE 跨国检验脚本（含 20% 分箱 ECE 校准曲线）。
- `tools/build_sheqi_2024_replay.py`：社旗 2024 Sentinel-1A RTC（Planetary Computer 免登录接口）与 Open-Meteo/NASA POWER 历史回放脚本。
- `tools/build_multi_event_replay.py`：新增 2021 河南浚县蓄滞洪区与 2023 河北涿州行洪分洪 Sentinel-1A RTC/气象回放及三案例对比汇总脚本。
- `tools/gee_sentinel1_sheqi_2024.js`：Google Earth Engine 配套 Sentinel-1 淹没指标导出脚本。
- `data/historical_replay/`：社旗 2024、浚县 2021 与涿州 2023 样本网格 GeoJSON、SAR 淹没指标、逐日气象与 LWD 对比、`risk_engine.py` 回放时间轴及三案例对比表。
- `robustness.py`：围绕遥感/再分析误差边界执行对称联合扰动与单因子归因（OAT），识别稳健不变窗口与优先核查驱动因子。
- `docs/dual_track_validation_plan_v0.1.md`：双轨验证方案与上海本地小规模模拟渍水试验规程。
- `data/local_trial_observation_template_v0.1.csv`：本地模拟渍水试验专用空白采集模板。
- `docs/source_selection_v0.2.md`：来源取舍和证据边界。
- `docs/ae_integration_v0.3.md`：A—E专项调研的选择性整合说明。
- `risk_engine.py`：规则型风险与干预窗口计算核心。
- `app.py`：Streamlit 导航入口。
- `ui_common.py`：共享标签、情景状态、结果卡片和安全提示。
- `pages/`：项目总览、风险筛查、干预窗口、田块数据、APSIM 虚拟实验、科研依据、数据拼接七个页面。
- `simulation_evidence.py`：读取明确标记为 `simulated_validation` 的 APSIM 汇总和逐日输出。
- `pages/7_simulation.py`：展示 APSIM 官方玉米涝渍验证情景及使用边界。
- `scripts/export_apsim_lizaso.py`：从本地 APSIM 输出重建网页使用的仿真汇总和逐日数据。
- `data/simulation/`：1991年5个APSIM验证情景，以及2021年漯河边界的18个代理情景、来源和限制清单。
- `batch_io.py`：田块观测CSV模板、校验、批量计算和结果导出。
- `tests/test_risk_engine.py`：典型情景自检。
- `tests/test_app.py`：页面冒烟测试。
- `tests/test_batch_io.py`：CSV导入与逐行校验测试。
- `tests/test_case_pack.py`：案例包发现、元数据和作用域测试。
- `tests/test_storage.py`：SQLite导入、去重、计算历史和备份测试。
- `data/field_observation_template_v0.6.csv`：带案例、地区和统一单位字段的空白田块观测模板。
- `data/demo_scenarios_v0.4.csv`：明确标注为逻辑测试的合成情景。
- `data/supplementary_source_assessment_v0.1.csv`：补充资料逐项可用性判断。
- `data/public_evidence_catalog_v0.1.csv`：公开数据集来源、许可证、用途和限制。
- `data/public_flood_case_maize_v0.1.csv`：真实淹水田与未淹对照的NDVI时序摘要。
- `data/public_waterlogging_survival_maize_v0.1.csv`：80个玉米基因型的9天涝渍存活率。
- `data/public_disease_progress_maize_v0.1.csv`：两季玉米病害时间进展模型参数。
- `data/public_evidence_v0.1.sqlite`：页面实际读取的只读公开证据数据库。
- `public_evidence_db.py`：只读证据库访问接口。
- `scripts/build_public_evidence_db.py`：从公开证据CSV重建SQLite数据库。
- `docs/v0.4_acceptance_freeze.md`：v0.4验收、哈希和冻结边界。
- `docs/v0.6_case_pack_and_sqlite.md`：案例包、SQLite结构和单用户边界。
- `docs/v0.7_data_integration.md`：ICASA、FTW、SAR 和公开数据的拼接边界。
- `docs/public_data_expansion_v0.2.md`：2026-11-13公开数据扩展和缺口判断。
- `docs/all_missing_data_v0.3.md`：全部缺失字段的分组说明和优先级。
- `docs/demo_scenarios_v0.4.md`：逻辑测试情景及预期结果。
- `docs/field_data_request_packet_v0.4.md`：合作方数据请求说明。

## 运行

```powershell
.\.venv\Scripts\python.exe risk_engine.py
.\.venv\Scripts\python.exe tools\import_public_data.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\streamlit.exe run app.py --server.address 127.0.0.1
```

## 当前输出

- 明确区分默认预设在载入时的“情景假设值”和用户已提交输入；
- 显示数据完整性、缺失字段，以及空值不按0处理的限制；
- 涝渍暴露事实与“已定量/未分级”状态；
- 区域淹水分级；
- 南方锈病环境适宜度；
- 田间症状与诊断证据状态；
- 综合“处置优先级”，并明确它不是病害发生概率；
- 当前可判断和因基线、LWD、诊断缺失而不能判断的内容；
- 症状观察与专业诊断保持独立；排除真菌后关闭杀菌剂防治路径；
- 品种只按已知身份做文字说明，不用无证据的“品种抗性”调整风险；
- 排水、巡查、诊断、病害防治四段窗口；
- 诊断前置和气象/积水作业限制；
- 洪涝前病情基线、主导品种和缺口数据说明；
- 按实际执行路径展示参数用途、使用字段、时间阈值、数值区间和限制说明。
- 下载空白田块观测模板，上传CSV进行逐行校验和批量计算，并导出结果。
- 七个页面通过侧边栏导航，当前评估状态始终可见；
- CSV上传在当前浏览器会话中保留，并写入 `data/app.db`；相同文件按 SHA256 去重；
- 田块数据页可重新载入数据库中的历史批次，并下载原始文件和计算结果；
- 总览页显示最近计算历史，计算结果与案例包版本可追溯。
- 数据拼接页展示美国 CSCAP、公开案例、ICASA 字段映射、田块 GeoJSON 和 SAR 地块指标接口。
- APSIM 虚拟实验页展示4天和8天、早期和后期淹水情景下的积水、胁迫、LAI、生物量、模拟产量和验证试验观测产量。
- 漯河2021边界情景使用论文报告的站点、砂壤土、密度和“水深超过10 cm”下限；两品种仅使用APSIM代理参数，定性方向通过但定量未校准。
- 支持可选接入多要素 LWD 代理湿润时长（补偿 `RH<90%` 漏报）与独立 SAR 区域连续淹没天数（激活 E14 区域受淹分级），并在三案例历史回放中由 Sentinel-1 时序自动推算淹没与退水暴露；
- 为茎基腐病（涝渍根系缺氧）、小斑/弯孢叶斑类（暖湿参考）与穗腐病（灌浆期暖湿）补齐非锈病机理/环境筛查规则，维持不自动开具药剂处方边界；
- 在干预窗口页新增 H 级启发式加分与升档阈值敏感性审计（6 种替代权重方案对比），显式区分“A/B 级暴露锚点”与“H 级启发式升档”；
- 在诊断状态中新增南方锈病“农技田间典型特征初判”分级门控，允许有可见症状时开启应急抢防并要求留样备核，复合病原病害仍强制送检。

## 案例包与数据库

默认案例包为：

```text
henan_maize_2026
```

页面侧边栏可以直接切换案例包。也可通过环境变量指定启动时默认案例：

```powershell
$env:FLOOD_APP_CASE_ID="henan_maize_2026"
```

切换到美国监测案例：

```powershell
$env:FLOOD_APP_CASE_ID="us_corn_belt_cscap_2011_2015"
```

美国案例的 `risk_model` 为 `monitoring_only`，页面会明确显示“仅监测（无本地定量校准）”，不会借用河南参数生成风险分级。

数据库默认位置（随项目目录，由 `storage.py` 的 `DATA_DIR` 解析）：

```text
data/app.db
```

如需把数据库放到其他位置，可在启动前设置（示例为自定义目录）：

```powershell
$env:FLOOD_APP_DB_PATH="D:\flood_disease_data\app.db"
```

数据库包含：

- `import_batches`：CSV文件、哈希、导入时间和错误摘要；
- `field_observations`：逐田块原始字段与计算结果；
- `assessment_runs`：单次风险计算的输入、案例版本和结果。
- `external_datasets`、`external_records`：公开数据的来源、许可、哈希和逐行记录。
- `plot_geometries`：FTW 预测或现场测绘的地块几何。
- `plot_flood_metrics`：遥感推算的地块淹没比例、洪水起止和退水日。

本仓库 `data/app.db` 当前的实际状态（随是否运行导入脚本而变）：

- 本仓库不提交 `data/app.db`：数据库首次启动时自动创建，初始为空。是否已有田块、外部观测或计算记录取决于本机实际使用；旧版 README 写的“已预载 168 条”指的是另一份 20.7 MB 的数据库副本，与本仓库默认库不是同一个文件。
- 预载方式：先运行 `tools/import_public_data.py`（写入 `external_datasets`/`external_records`），再在“田块数据”页上传 `case_packs/us_corn_belt_cscap_2011_2015/processed/observations_v0.6.csv`（168 条美国案例田块观测，写入 `import_batches`/`field_observations`）。
- `assessment_runs` 不是固定值：从空库开始，随本机提交的风险计算增长。

美国案例数据由 [tools/build_us_cscap_case.py](tools/build_us_cscap_case.py) 从USDA原始工作簿重建。原始工作簿MD5已核验，处理结果包含：

- 30个试验点；
- 1618条玉米产量记录；
- 4536条玉米病害数值评级；
- 168条规范化病害观测；
- 25518条逐日地下水位；
- 22293条逐日排水流量；
- 2175条田间作业记录；
- 8个州的站点元数据。

## 当前限制

- 处置优先级是管理关注分类，不是病害发生概率；
- 少于5天的渍水表示“存在胁迫但未达到定量锚点”，不标为低风险；
- E04只用于生育期×淹水历时的粗略关注分级；
- E14的3/5/7天需要独立的区域遥感像元数据；当前没有该输入，不用田块明水天数替代；
- E02 的精确早晚期施药天数仍未知；
- E20 不能提供可靠的严重度—产量斜率；
- 南方锈病以外的病害暂不输出数值风险；
- 不建立“洪涝后第 N 天”风险曲线；
- 不自动提供农药名称、剂量或处方；
- 区域或推算值不会替代田块级缺失数据；
- 当前为单用户本地数据库，没有登录、多用户权限或并发协作；
- SQLite数据库没有自动备份，重要数据需要定期复制 `app.db`；
- 田块数据页提供“创建本地数据库备份”按钮，备份写入 `data/backups/`；
- 当前仍不接云数据库；需要多人协作时再迁移 PostgreSQL；
- 核心涝渍暴露缺失时处置优先级显示“数据不足”，但环境等可判断维度仍独立输出；
- 温度或湿度缺失时，南方锈病环境适宜度显示“数据不足”；
- 当前不输出病害导致的精确产量损失；
- 所有结果都必须保留“文献先验/情景规则”标签。
- 美国案例不输出定量风险，原因是公开数据没有形成同一田块的洪涝—病害连续时序。
- FTW 和 SAR 当前以独立数据接口接入，不把大型模型、遥感瓦片或 PyTorch 依赖打包进 Streamlit。
- 遥感边界和淹没比例统一标记为 `remote_sensed`，不能替代现场水深、实际退水时间或田间病情。
- APSIM 输出统一标记为 `simulated_validation`，不能自动填补河南田块缺失值，也不能预测南方锈病发生或严重度。
- 漯河代理情景只用于验证排水延误的方向，不进入本地风险算法，也不代表ZYY432或DK517的真实品种参数。
