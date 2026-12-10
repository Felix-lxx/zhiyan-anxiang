# 全功能检查与缺陷复验

日期：2026-12-11。使用独立SQLite数据库、实际HTTP后端和本机Edge浏览器检查当前工作区；保留已有业务改动，未操作日常数据库；提交版本的远端CI状态单独核对。本文记录实际执行范围，不能由脚本通过推导出所有输入、设备和外部服务均无缺陷。

## 结果

| 检查 | 实际结果与证据 |
| --- | --- |
| 后端全量 | 首轮434/440通过，6项失败；650.71秒。`output/full-inspection-dec11/backend-all.txt` |
| 失败复验 | 6项定位修复或更正测试条件后通过，89.00秒；没有重新跑整套440项。`backend-recheck.txt` |
| 最终后端专项 | 房间契约、交付、厨房、同条件比较与预览等23项通过，22.20秒；与前面重叠，不累加。`backend-final.txt` |
| 前端 | 最终102项通过；类型检查和生产构建通过，构建5.38秒，不作为性能提升指标。`frontend-final.txt`、`build-final.txt` |
| 浏览器 | 全部40个现有端到端脚本均已执行，经必要复验后通过。`final-browser-results.json`保留全部尝试及最终结果 |
| 页面 | 按页面脚本覆盖360、390、768、1024、1366×650、1440等代表性尺寸；检查溢出、控制入口和页面异常，另人工查看12张核心页面拼图 |
| 两案例 | 充电棚92分、夜班厨房96分，均全员到场、清点、任务按时核验、计划完成及归档。`exercises/results.json` |
| 检索与导出 | 本地BGE真实索引/混合检索通过；实际JSON报告及CSV下载，CSV包含本次厨房96分记录 |

浏览器脚本包含实际服务端业务流程和受控布局/协议夹具。收费文本模型、真实讯飞识别、本机真实麦克风本轮未调用；夹具不冒充外部服务成功。12月10日限量真实模型流式验证是历史专项，见[交付记录](current-release.md)。

## 功能、页面与联动覆盖

| 功能 | 实际覆盖 | 验证入口与状态 |
| --- | --- | --- |
| 身份与账号 | 登录、密码显示、个人资料、偏好、会话撤销、授权隔离 | 后端全量；`entry-pages`、`account-layout`、`account-security-layout`通过 |
| 社区管理 | 创建、编辑、搜索、无结果、准备检查、并发冲突与保存 | `community-management`通过；保留输入、加载最新及合并后刷新 |
| 地图与设施 | 二维选择、坐标、道路/设施编辑、缩放、保存与约束 | `map-precision`、`community-plan`、`community-site`及后端几何检查通过 |
| 场景准备 | 两案例、火点、房间/楼层、人数与画像、校验、发布和冻结 | `scenario-preparation`、`fire-source-selection`、`scene-preview-geometry`、`training-entry`通过 |
| 训练与导演台 | 简报、开始、暂停、继续、倍率、封路、门控、回放、面板互斥 | `training-journey`、`core-workspace`、`director-overlays`、`realtime-flow`通过 |
| 住户与接应 | 通知状态、到户核查、待接应人员、岗位竞争、会合护送 | 通知/资源/运动后端测试、`household-order`及两案例完整演练通过 |
| 智能体编排 | 目标确认、责任顺序、知识依据、方案差异、批准、等待、接管与修订 | `agent-knowledge-planning`、`agent-revision-flow`、`agent-plan-layout`、`staged-preview`通过；不代表真实模型效果评估 |
| 参演端与任务 | 邀请、固定场次、接收、到位、动作报告、证据、异常反馈、清点与刷新恢复 | `action-report`、`participant-context`、`task-guidance`、`atlas-pages`通过；输入刷新回归通过 |
| 车辆与医疗 | 调度、道路移动、到场供水/喷水、医疗装载与回退资源 | 后端车辆/医疗测试；`road-motion`、`vehicle-assets`、`vehicle-rescue-layout`通过 |
| 三维场景 | 道路接续、楼梯、房间/门、车辆及资产加载失败回退 | `floor-connections`、`kitchen-scene`、`arena-recovery`等通过；新增自定义房间真实射线点击并保存回归 |
| 知识与问答 | 上传、提取、审核、发布、权限检索、原文引用、经验、流式取消与保存 | `knowledge-workflow`、`knowledge-reader`、`knowledge-quality`、`knowledge-experience-flow`、`rag-repair`、`assistant-stream`通过 |
| 语音 | 录音界面、文本草稿、停止、取消、错误与降级状态 | `speech-input`及后端协议测试通过；真实声音识别本轮未执行 |
| 评分、比较与归档 | 冻结评分、证据口径、决策分支、原预估/更新预报/实际值、档案及经验 | `outcome-comparison`、`semantic-forecast`、两案例实跑通过 |
| 历史与导出 | 搜索、筛选、分页、CSV与JSON、跨页状态及帮助入口 | `account-layout`、`atlas-pages`及额外真实CSV下载检查通过 |

## 本版本规则升级

以下为本轮巡检纳入的12月10日至11日社区契约整改，合并原独立阶段记录；当前操作与代码边界分别维护在[社区训练](../guides/community-training.md)、[场景与仿真](../guides/scenarios-and-simulation.md)及[架构](../architecture/README.md)。此前74/51/39/36项专项与本轮全量存在重叠，不累计为新的总数，原始专项证据保存在本地`output/contract-upgrades/`。

| 项 | 当前核对与实际修改 | 主要代码 |
| --- | --- | --- |
| 1 校验时机 | 发布原本已有火点校验。本次补底图创建、更新时的坐标、楼层、尺寸及显式房间表校验，失败不提交 | `map_validation.py`、`map_objects.py`、`scene_validation.py` |
| 2 房间容量 | 底图`properties.room_layout`保存编号、名称、相对位置、尺寸、容量；火点候选、参数、空间、站位和烟气读取同一表，默认双房保持兼容 | `indoor_layout.py`、`spatial_world.py`、`fire_sources.py`、`MapEditor.vue`、`SceneWorkspace.vue` |
| 3 通知三态 | 原界面已有三态。本次增加结构化电话无人应答，保持`sent`且不确认收到；计划显示已尝试联系的进度与等待原因 | `community_training.py`、`agent_notifications.py`、`CommunityOperations.vue` |
| 4 一户拖住整组 | 原智能体已有按户拆组；新版前批检查跳过未确认且未执行的户。人工混合指令也逐人等待：已确认者行动，未确认者等回执；未确认重点人员不预占岗位，确认后仍须安排接应。收到回执的对象仍为住户，没有引入家庭成员代签 | `movement_commands.py`、`spatial_simulation.py`、`agent_notifications.py` |
| 5 批次负载 | 按最小路线容量预算拆小组；条件放行再比较当前占用、同计划在途预留与本批新增人数，同一居民不重复计数，容量未知则等待复核 | `agent_notifications.py`、`release_conditions.py` |
| 6 受理与到场 | 新放行版本2对共享通道等前批实际到场，不共享路径保留并行核对；续喷时机同步调整。版本1仍保留原受理语义 | `release_conditions.py`、`agent_release.py`、`ReleaseWaveList.vue` |
| 7 优先级 | 直接联系需求后加入接应需求、楼层、距空闲岗位起点的平面距离和稳定编号；是启发式排序，不是最优通知或实际行走时间算法 | `community_priorities.py` |
| 8 回执交叉核验 | 原接口已有身份、前置条件、处置计时、文字证据检查。评分5另查接收、到位、报告、完成的责任人、对象、时间顺序，孤立完成事件不能证明完成。照片、可信定位与现场防代点尚未实现 | `operations.py`、`scoring_policy.py` |
| 9 身份失效 | 加稳定码`participant_rejoin_required`，心跳明确提示重新登记；普通网络错误不再错误推荐更换身份 | `operations.py`、`ParticipantConsole.vue` |
| 10 规模口径 | 新场次原本已有冻结路网自由流参考；评分5参考无效时不退回按人数放宽的时长，速度部分暂不评定。不同场景仍不能仅凭总分比较 | `scoring_reference.py`、`scoring_policy.py` |
| 11 无重点对象 | 评分5将该项设为不适用、原始满分0，其余适用项归一至100；页面解释原始满分与归一总分 | `scoring_policy.py`、`ScoreBasis.vue` |
| 12 响应覆盖 | 按冻结任务所需责任角色统计30演练秒内的去重覆盖，同一角色重复点击不加分；不冒充每位参演者覆盖 | `scoring_policy.py` |
| 13 排队尾部 | 记录均值、最长和P95，排队分按最长等待计算 | `scoring_policy.py` |
| 14 倍速 | 继续使用演练秒，冻结初始倍率并在明细、页面标注；比较须共同核对模式、倍率与版本，不宣称不同倍率操作体验等价 | `exercise_world.py`、`ScoreBasis.vue` |
| 15 没做与没记 | 未证实项显示证据待补核，分值为已证实结果下界，不据缺记录断言没做；也不通过删除缺项或赠分制造满分 | `scoring_policy.py`、`ScoreBasis.vue` |
| 16 断网 | 按场次、身份隔离本机队列，24小时、最多20条，用户核对后手动重试；服务端按编号与内容指纹去重，复用编号改内容返回409。队列不存令牌、邀请链接；报告和任务证据有草稿 | `participant-outbox.ts`、`ParticipantConsole.vue`、`TaskWorkflow.vue`、`participant_receipts.py` |
| 17 能力提示 | 原对话、语音已有离线和未配置提示；本次默认计划标题也显示离线规划或模型已配置，继续保留真实降级信息 | `SceneAssistant.vue`、`SpeechInput.vue` |
| 18 整体画质 | 原分级已涉及人物、LOD、材质与静态细节。本次低档固定建筑简模、限制扫描树数量、停放车改轻量轮廓，异步加载后仍应用画质。未重测旧1061调用基线，不提供虚构性能百分比 | `DigitalTwinArena.vue`、`communitySiteVisuals.ts` |

房间表是走廊式厨房拓扑，不是任意CAD住宅；每层1–12房间、单间最多4人仍受尺寸和站位净距约束。新增配置保存于既有JSON属性、事件与冻结世界，无新增表迁移；新评分与放行版本只对新场次生效，历史世界和冻结成绩不重算。当前完整功能验收以前后两节实际结果为准。

## 发现与修复

### 实时快照清空尚未提交的任务证据

`frontend/src/components/TaskWorkflow.vue`原监听器返回新数组；实时状态替换任务对象时再次初始化表单，组织者输入可能被覆盖。改为分别监听任务ID与草稿作用域，只有切换任务/作用域才恢复草稿。实际动作报告与完整训练脚本复验通过，输入可跨实时更新和工作区切换保留。

### 自定义房间在三维中错误指向西侧厨房

`frontend/src/three/indoorFireVisuals.ts`两个选择注册点仍以东/西后缀二选一，导致自定义厨房ID被误映射。冻结空间节点增加稳定`room_key`，`indoorGeometry.ts`统一生成房间选择信息；房间和燃气设备点击共用此逻辑，兼容历史东/西ID。同步`domain/indoor.ts`类型。

前端回归覆盖明确room_key、自定义节点及旧东/西；后端验证自定义房间身份；真实浏览器射线点击`kitchen_north`并保存，选中值保持该ID。该浏览器步骤使用独立场景夹具，后端契约另经实际服务测试；不外推为任意自定义模型均无碰撞。

### 预览与新场次默认倍率不一致

`backend/app/services/exercise_world.py`将缺失初始倍率统一冻结为浮点`1.0`。此前预览缺字段/空值，而新场次为1.0，同一配置可能产生不同世界、被比较服务判为条件不一致。交付、预览不变性及同条件比较失败项复验通过，保留旧场次冻结内容。

### 证据提示错误宣称已存在动作报告

`frontend/src/components/ScoreBasis.vue`改为“部分任务证据尚不完整，需要补核”，说明当前分数为已证实结果下界，缺记录不等于未行动。避免初始状态被描述为已有报告。

### 验收前置条件与旧断言

以下属于测试修正，未用放松业务校验掩盖缺陷：

- 训练入口脚本先通过真实接口准备可恢复场次，不再依赖数据库残留；保留恢复、刷新不重复创建和切换案例校验。
- 全流程评分测试补齐实际责任角色响应，保留角色覆盖评分要求。
- 模型顺序测试使用确实需要竞争岗位的三个待接应对象；普通独立动作换序仍被等价计划校验拒绝。
- 分批预演允许预算内尚有待执行批次，要求其等待原因、未完成标记及空完成时刻一致，不谎报全批完成。
- 厨房视觉夹具补齐房间表，并增加自定义房间真实点击验证。
- 本地完整演练脚本禁用环境代理后直连localhost；初次502保留在日志，未据此改动产品代理策略。

## 两案例完整演练

真实HTTP、服务端时钟、教学4倍速；虚拟参演角色通过接口提交回执，不代表真实人员现场操作。

| 案例 | 最终得分 | 到场/清点 | 按时核验任务 | 计划/档案 | 结束仿真时刻 |
| --- | --- | --- | --- | --- | --- |
| 充电棚18人 | 92 | 18/18、18/18 | 3/3 | completed、已归档 | 171秒 |
| 夜班厨房12人/2岗位 | 96 | 12/12、12/12 | 4/4 | completed、已归档 | 280秒 |

充电棚7人超过训练暴露阈值扣8分，全员166秒到场；厨房1人超过阈值扣2分，全员260秒到场，相对230秒参考扣2分。两场最大/95分位等待分别3.5秒、8.5秒。得分依赖执行顺序、冻结条件与实际请求耗时，不是软件或AI作品评分。

另一个厨房预测窗口保留原候选到场10人、暴露1人、排队46人秒与实际9人、1人、52人秒：原差值-1人、0人、+6人秒。77秒时受理后更新预报与实际三项相同；两种预报信息时刻不同，不能互相替代，也不能证明真实火场精度。证据：`output/playwright/semantic-forecast/result.json`。

## 页面和可视化

本轮覆盖登录、首页、准备、简报、地图、导演台、助手、任务、参演端、知识阅读、账号、安全、历史及复盘。代表性页面未发现阻断操作的遮挡、重叠、横向溢出或页面异常；短屏保留场次控制，长内容滚动。不是每个页面穷举所有尺寸、缩放、长内容与浏览器组合。

代表性截图（本地证据，不随Git提交）：

- `output/full-inspection-dec11/contact-sheet.png`：12张核心页面人工复核拼图。
- `output/playwright/kitchen-scene/custom-room-picking.png`：自定义房间三维点击。
- `output/full-inspection-dec11/history-export/`：1440/390px历史与真实导出。
- `output/playwright/semantic-forecast/`：1440、1366、768、390px预测/实际双表。
- `output/full-inspection-dec11/atlas/`和`output/playwright/`其余脚本目录：页面与操作过程证据。

## 实际执行命令与复现

在配置好依赖的工作区，从backend运行：

```powershell
.venv/Scripts/python.exe -m pytest tests -q -p no:cacheprovider
.venv/Scripts/python.exe -m pytest tests/test_training_contract_upgrades.py tests/test_exercise_delivery.py tests/test_kitchen_fire.py tests/test_outcome_comparison.py tests/test_spatial_training.py::test_shared_preview_parameters_and_no_mutation -q -p no:cacheprovider
```

6项失败复验为`test_audit_fixes`的两条完整决策、`test_exercise_delivery`的保存准备/护送/清点/回放、`test_household_schedule`模型顺序，以及同条件比较与预览不变性；精确节点保留在`backend-all.txt`。

在frontend运行`npm test`、`npm run build`；通过`output/full-inspection-dec11/run-browsers.mjs`分批执行现有40个`frontend/tests/*.e2e.mjs`。脚本使用显式`QA_BASE_URL`、`QA_API_URL`、隔离账号与Edge路径；语义脚本显式启用本地BGE，`QA_EXPECT_ZERO_FORECAST=0`，验证真实偏差显示而非强求零误差。完整演练入口为`output/full-inspection-dec11/exercises.py`，历史下载为`check-history-export.mjs`。这些运行产物位于忽略目录，不能当作已提交的交付文件；仓库内保留实际功能测试。

验收结束后已关闭本轮8051/5211隔离服务，数据库、日志和截图保留。交付整理后仓库规范检查605个交付文件、0项问题，`git diff --check`通过。测试数据库`output/full-inspection-dec11/qa.db`，离线助手、语音禁用、缓存本地Embedding，不覆盖日常配置。正常启动、环境变量及生产部署继续依照[README](../../README.md)与[部署说明](../operations/deployment.md)，本次无新增数据库表迁移。

## 验证缺口与剩余范围

- 未重新发送收费文本/真实语音请求，未验证真实麦克风、实体机器人/车辆；12月10日模型提示语义修正后的真实回答仍缺复验。
- Nginx/Docker生产部署、生产多进程、长时间多人并发、千人低配性能和真实社区首次用户培训效果未执行。
- 任意自定义地图与所有资产/路径组合未穷举；几何检查通过不等于任意场景零穿模。
- 原候选预测仍有上述偏差，现实参数校准尚不足；不承诺现实火场预测精准。
- 完整住宅卧室/起居语义、任意责任分派和结构化整改复验仍是已知未交付范围，不能用本轮现有功能巡检声称实现。

在已执行场景、脚本与代表性页面范围内，阻断本轮流程的问题已修复并复验；其余限制如上保留。
