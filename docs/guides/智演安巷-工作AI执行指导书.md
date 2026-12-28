# 智演安巷｜小区火灾巡检与 AI 推演工作指导书

**交给执行 AI**　打开 `D:\智演安巷\zhiyan-anxiang`，在现有工作台内完成下述开发、配置、Blender 建模、联调和验收。逐阶段提交可运行成果与验证证据。遇到单项依赖缺失，标记具体阻塞，继续独立工作。只有设计稿、模拟接口、开发计划或第三方服务的“已配置”提示都不能算交付。

**主验收问题**　做两场单点对照测试。固定车辆、路线、驻留规则和种子，只更换隐患位置。一个点可见，另一个点隔墙。用户应能从全区图、采样视线和回放中亲自验证为什么一个被发现、另一个到期起火。随后封一条路，指定高楼内需要协助的老人，比较推演方案，执行经批准的方案，再从 PDF 和 HTML 查到同一条证据。

随附 [巡检可视化交互样例](patrol-visibility-demo.html) 可离线查看。先切换“连续命中”和“隔墙遮挡”，将时间轴都放到第 26 秒，对照车位、视线和连续次数。另附 [五组测试输入](patrol-cases.json) 与 [145 条采样对照记录](patrol-expected.csv)。样例采用简化场地和模拟信号，只用于解释交互与判定。正式产品必须接入本项目的三维场景、后端仿真、路网、权限和事件流。

## 1　开工与交付顺序

本说明基于 `212e825` 及编写时工作区。开工先运行 `git status --short --branch`，核对当前版本和本地修改。保留未提交的首页、使用指南、样式、素材和文档。阅读 `CONTRIBUTING.md`、`DESIGN.md`、`docs/architecture/README.md`、`frontend/tools/blender.md`。下文代码路径相对仓库根目录，接口统一省略 `/api/v1`。标为“拟增”的接口、参数和文件由你实现。

| 顺序 | 交付内容 | 当场验证 |
|---|---|---|
| 0 | 记录原有两个案例、工作台和漫游对照图，准备隔离数据库、迁移回滚方案和依赖清单 | 原案例可运行，历史分数、回放和文件基线可核对 |
| 1 | 自定义隐患、全区盲巡、探测范围、发现或超时、事件回放 | 先跑通第 2 至 4 节，两条分支各有完整浏览器录像和原始事件 |
| 2 | 开源决策模型、道路封禁、高层人员、方案比较和审批 | 断开对话网关仍能规划，封路后旧方案失效，人员位置与岗位占用可核对 |
| 3 | MySQL、双模式对话、千问语音、救护车和两座门 | 数据库适配、语音和建模可与前两阶段并行。合并后用真实环境复验 |
| 4 | 单场和多场报告，联合验收 | 交一组同源 PDF、离线 HTML、JSON、验收矩阵和启动说明 |

**实施默认值**　参数可配置，开场后随场次冻结。 新建“自定义巡检”场次默认一个隐患，120 演练秒内确认即阻止本轮自动点火，随后等待人工核验。到期仍未确认才起火。默认 360°、半径 12 米、每 2 演练秒一次、连续 3 次有效采样。截止秒先判定当秒采样。所有数值只用于训练与自动化测试，不能作为现实传感器性能或消防处置依据。旧案例和旧场次保留原点火行为。

## 2　先让用户选位置、时间和特殊情况

1. 在导演工作台“准备演练”增加“自定义巡检”。支持在二维全区图和三维场景选点、移动、撤销、清除、重新选点。选点后显示位置、关联对象、室内楼层和房间、可观测位置、预计巡检可达性、倒计时和预览。选中标记为琥珀色虚线“潜在隐患”，不出现明火、烟柱、火光或告警音。用户能从现有工作台直接进入，无需进后台改数据。
2. 沿用充电棚、住宅厨房，新增室外合法地面自由选点。点击建筑进入真实楼层和房间列表。服务端按底图版本复核对象、房间、容量、有限坐标、占地、地图边界、距离单位和遮挡体。禁止把室外点静默挪到最近充电棚。无照面或无可达观察位时标出原因，允许导演明确选择“用于漏检训练”。场外、穿楼、失效对象、非法楼层或跨社区数据直接拒绝。
3. 同屏可调发现时限、巡检车起点、自动巡线或自定巡检点、是否显示教员对照层、初始封路和指定住户。发布前以实际路网预览可达区域和盲区。运行后编辑隐患需另存新场次，临时封路走场内事件，不能改写已冻结底图。
4. 复用 `frontend/src/components/ProjectHome.vue`、`SceneWorkspace.vue`、`SceneLivePreview.vue`、`DigitalTwinArena.vue` 的选点流程及 `fireSourcePick`、`fireRoomPick`。继续使用 `GET /scenes/{id}/fire-sources`、`PATCH /scenes/{id}/parameters`、`POST /scenes/{id}/preview`、`/validate`、`/publish` 和 `POST /scenes/{id}/drills`。
5. 后端从 `backend/app/schemas/scene.py`、`api/routes/scenes.py` 与 `services/` 下的 `scenes.py`、`scene_parameters.py`、`scenario_contracts.py`、`scene_validation.py`、`scenario_tasks.py`、`fire_sources.py` 贯通处理。现有逻辑常将非厨房默认为充电棚，需显式分支。地面点配通用隐患核查任务，不能误派燃气切断或充电棚断电。支持旧请求无新字段。

**拟增请求片段**　下面只展示新增或相关字段。原有必填项继续随完整表单提交。坐标示例仅供说明，测试时要在当前地图验证合法性。

```json
{
  "fire_source_type": "outdoor_point",
  "ground_point": {"x": 52.5, "y": 62.0},
  "ignition_mode": "patrol_timeout",
  "detection_deadline_s": 120,
  "simulation_seed": 2026,
  "patrol": {
    "strategy": "coverage",
    "radius_m": 12,
    "fov_deg": 360,
    "sample_period_s": 2,
    "required_hits": 3
  },
  "initial_blocked_edge_ids": [],
  "priority_residents": []
}
```

在 `exercise_world.capture_world` 中将选点、传感器、环境、信号来源、巡检计划、固定人员、道路初态和算法版本冻结进 `drill.created.payload.world`。区分隐患坐标、观察目标、车辆可达接近点，不得混用。`model_manifest.py`、`simulation_checkpoints.py` 随新契约修订，禁止旧缓存混入。

## 3　全区可见，任何一次发现都能复核

这是第一阶段必交功能。默认打开“全区巡检”，一次看完整个小区。跟车时保留全区小地图，支持一键回到全区、暂停观察和逐次采样回看。观察相机不能改变仿真。

### 3.1 画面与证据

| 图层 | 画面规范 | 取数和判定 |
|---|---|---|
| 整个小区 | 同屏呈现全部楼栋、南北门、道路、巡检车、当前方向、封路、待巡点和倒计时 | 取冻结边界自动取景，留出侧栏边距，手动缩放时避免相机跳回 |
| 巡逻线路 | 已走实线，未来虚线，停车采样点有序号，改道处有标注 | 来自实际轨迹、当前队列及路线修订。预定路线不累计覆盖 |
| 探测包络 | 以传感器为中心显示完整理论半径虚线圈、米制刻度和半透明青色实际可见区。墙后用斜纹阴影标注盲区 | 360° 要画完整周界。车头方向仅作姿态标识。定向设备按视轴裁剪。圈内隔墙仍不可见 |
| 累计覆盖 | 已有效扫过淡色填充，未扫区域留底色，图例可开关。列出已扫面积、覆盖率、未到点和无法到达原因 | 仅合并已发生的有效扫描，重叠只算一次。可见区、已覆盖区和已确认隐患分开表达 |
| 发现过程 | 教员对照层显示隐患空心菱形。可见时连接车与目标，遮挡时连接线止于第一处遮挡并标出遮挡物 | 展示采样时刻、距离、视角、信号、遮挡、连续次数及失败原因。按“未命中 → 1/3 → 2/3 → 已确认”变化，中断回零 |
| 命中与漏检 | 确认后定位隐患并弹出可关闭证据卡。到期未确认，才出现红色火情及“超时起火”记录 | “查看发现依据”回放确认前 10 秒到后 5 秒，受已发生范围限制。漏检可跳到最近接近时刻，逐帧看为何未确认 |

教员可随时切换“显示预设隐患”核对真值，明确标注“教员对照 · 尚未被车发现”。关闭时隐藏隐患位置、指向线与泄密读数。普通参演端、自动巡线、助手和规划器只接收当时已知信息。对照层须经服务端鉴权单独投影。确认前可显示“有疑似信号，正在复核”，不得把三次采样伪装成三次发现。信号来自楼宇设备时标明设备及楼栋，不能画出穿墙命中厨房的射线。

### 3.2 让画面与判定共用同一份数据

- `DigitalTwinArena.vue` 现有 `robotGroup.userData.scan` 只按状态开关。新增独立 `frontend/src/three/patrolCoverage.ts` 处理地面覆盖、射线、遮挡和释放资源。复用 `worldPoint` 变换和地面高度，与 `frontend/src/domain/drill.ts`、组件内局部接口、`OperationsCenter.vue`、`ReplayWorkspace.vue` 同步。无法加载三维资源时二维证据依然可读。
- 后端从冻结建筑轮廓、墙体高度与传感器位置计算首个遮挡交点。推荐对静态障碍顶点及其两侧加射线并裁切至量程，服务端输出可见多边形、采样序号和增量覆盖格。单目标命中用精确线段相交复核。前端使用同一采样时刻的车姿和多边形，不能让平滑插值的车身拖着旧命中线跑。持续动画只作辅助，明确标明最近实际采样时刻。
- 约定米制网格，例如每格 1 米，固定原点和尺度。以小区边界内可观测室外区域为分母，扣除实体建筑占地，保留未巡及遮挡区域。覆盖率等于历次可见格并集大小除以该分母。以格中心判定，空分母显示“不适用”。楼宇设备另列已读数/总数。不得把覆盖率写作发现概率。
- `services/realtime.py` 与 `api/routes/operations.py:drill_socket` 同步调整。`read_live` 可复用内部快照，但必须先按连接权限投影再做差分，`read_catchup` 同样过滤事件。禁止教员数据包命中参演端缓存。全量快照、增量补帧和重连都传同一版次。网格用位图或行程编码，只更新变化格。拖回过去从最近检查点和当时事件还原，后续覆盖不得留在图上。断流提示“等待同步”，同一事件只通知一次。禁用纯展示层的射线拾取，保证能继续点选道路和楼栋。
- 逐次保存或可无损还原下列审计字段。隐患真值、失败时指向目标的距离和遮挡详情仅供获准教员及授权复盘。地图、回放、PDF、HTML 应能定位同一场次与事件序号。

```json
{
  "event_type": "patrol.sampled",
  "sequence": 37,
  "elapsed_seconds": 14,
  "robot_id": "R-01",
  "sensor_xy_m": [10, 10],
  "target_xy_m": [18, 10],
  "distance_m": 8,
  "radius_m": 12,
  "in_fov": true,
  "first_blocker_id": "wall-A",
  "first_intersection_xy_m": [14, 10],
  "signal_present": true,
  "hit": false,
  "reason": "occluded",
  "consecutive_hits": 0,
  "required_hits": 3
}
```

这是一条合成反例。车与点只差 8 米，视线在第 4 米被挡，应当显示“在量程内，受墙体遮挡，未命中”。删除遮挡后才可能开始连续计数。正式记录另含场次、隐患和路线版本、地图版本、信号来源、传感器高度/朝向与算法版本。

## 4　让巡检车自己找，按演练时钟结算

### 4.1 路线与火情

`backend/app/api/routes/operations.py:advance_engine` 现在会读取 `world.inspection_target`，直接派车前往火点，并用近场温度连续三次确认。新模式必须拆开巡逻规划、传感器判定和火情发展。把新增规则放进 `backend/app/services/`，路由只编排事务。

1. **巡线器只读公开状态。** 从微型消防站或合法起点出发，利用 `plan_robot_route`、`robot_runtime`、`replan_robot_queue`，以路口、建筑外侧观察位、公共设施和未覆盖路段生成巡检队列。兼顾新增覆盖、到达成本、重复巡查和道路状态。固定种子、稳定排序。初始路线、停靠和驻留规则不得使用隐藏点、隐患 ID、距隐患距离或火点派生的居民分布。允许针对真实已接收的疑似信号停车复核。封路从车的实际位置重算，死路记未覆盖原因。
2. **传感器独立判定。** 按服务端模拟秒取传感器位置。冻结坐标与米制比例，按水平距离和水平视场判断量程，沿传感器至观测目标的三维线段判断遮挡。户外训练默认有持续可观测的模拟异常信号，允许另设信号中断。计算目标距离、视场、遮挡和信号可用性。四项均有效才计数，半径边界采用 `distance <= radius`，相切按遮挡处理并固定数值容差。设备掉线、漏采、超距、遮挡或目标改变打断连续命中。充电棚的观测面设在外露设备或可见侧面，避免将目标放进自身实体后永远无法命中。室内隐患通过预置的楼外设备读数或可见入口信号复核，记录车读到的设备、设备关联区域及可信精度。不能凭车辆经过就认定具体楼层。所有信号标记为仿真数据。
3. **隐患期无燃烧影响。** `fire_environment.EnvironmentTimeline` 原初值为强度 18、烟半径 7，`indoor_fire.KitchenSmokeTimeline` 的源区原初值为 0.08。新模式起火前这些火灾增量为 0，保留正常环境背景。排查 `drill_simulation.plan_route` 中的默认火源 `(66,43)` 与 `7 + elapsed × 0.34` 烟罚，以及 `spatial_simulation.py`、`vehicle_rescue.py`、`training_journey.py`、`DigitalTwinArena.vue:showFireSource` 的风险、烟感、自动任务、提示、镜头、拾取、灯光、粒子及音效。起火后按 `fire_age = elapsed_seconds - ignited_at` 计算火龄，路线和人物仍沿用全场时间。
4. **避免意外泄题。** 在服务端按角色、时刻和用途构造白名单投影，覆盖 REST、WebSocket、重连、回放、分支、训练简报、任务目标、知识检索、对话入参和语音。排查 `world.parameters`、`fire_origin`、`fire_source`、`inspection_target`、`training_briefing.fire_location` 及自动生成的场次名称。厨房案例中人员初始楼栋和楼层也不能随隐藏点暗变。用两套仅隐患位置不同的场次核对首个有效信号前的路线和公开信息。

### 4.2 状态、事件与时间一致性

下列为拟增领域事件名。保留现有场次的 ready/running/paused/ended 等状态语义，隐患状态单独管理。

| 时点 | 记录 | 系统表现 |
|---|---|---|
| 配置与准备 | 冻结参数，尚未启动计时 | 允许教员看点位，无火、无烟、无任务逾期 |
| 开始 | `patrol.started` | 记录演练起点、截止秒和巡逻策略 |
| 采样 | `patrol.sampled` | 每轮给出命中与否、原因和连续数 |
| 限时内首次达标 | `hazard.detected` | 一次定位提示，取消该隐患自动点火，生成核查任务。发现不等于核验完成 |
| 人工完成核验 | `hazard.resolved` | 保存责任人、回执、证据与核验时间，可正常结束无火场次 |
| 截止仍不达标 | `fire.ignited`，原因为 `patrol_timeout` | 只起火一次，记录最近距离、遮挡或缺失原因，启动火情与后续处置。告警另记事实来源 |
| 起火后报警 | `fire.alarm_confirmed` 或复用兼容适配器 | 区分巡检车、室内烟感、演练系统、人工。迟报不得改写漏检 |
| 提前结束 | 保存未完成阶段 | 标“提前结束，结果未定”，不记为漏检或成功。暂停时不推进 |

**结算顺序**　使用 `engine_scheduler.py` 的租约和 `effective_elapsed`。浏览器关闭、倍速或多标签页不改变判定，后台持续推进。按场次加锁后重新读取最新状态，将尚未结算的采样、截止与已生效的路线变更按逻辑时间合并。演练开始时在第 0 秒首次采样，之后每隔 `sample_period_s` 秒采一次。每个时刻先处理当时已生效的外部事实，再采样、确认、检查超时。无采样的截止秒也必须触发判断。以事件序号消解同秒并列，迟到命令不回改已提交事实。

```text
对每个待结算时刻 t，按时间递增
  若状态为待发现且 t 是应采样时刻
    取 t 时刻真实车姿、设备状态和冻结场景，写入本次判定
    连续次数 = 命中同一目标且采样相邻时累加，否则按本次结果取 1 或 0
    连续次数达标时，原子写入一次发现并切换为待核验
  若状态仍为待发现且 t 为截止时刻
    原子写入一次超时起火，切换为已起火
  同步保存结算游标、采样计数与事件序号
```

- 现有 `append_event` 默认取调用当下的演练秒。新增仅后台引擎可用的逻辑事件时间，跨帧补算时按原采样秒落库，禁止客户端指定事件发生时间。暂停、审阅暂停、结束和倍率变更前在同一事务结算到命令时刻。不得用浏览器定时器或大模型控制点火。
- 对每场每隐患只允许一个分支胜出。建议用 `(drill_id, hazard_id)` 唯一结算记录配合条件更新，采样按 `(drill_id, hazard_id, sample_index)` 去重。当前 `ix_drill_events_session_sequence` 是普通索引。行锁、版本校验、序号分配和幂等应联合验证，保证重启、并发调度和重试只出现一次结果。
- `api/routes/scenes.py:build_preview` 增加秒级只读预览并兼容 `minute`。预览、分支用内存中的同一规则，回放仅消费当时已记录事实。禁止生成正式事件、向未来偷看或改写已完成成绩。
- `exercise_world.projected_tasks`、`scoring.py`、`scoring_policy.py`、`training_journey.py`、`agent_schedule.py` 等依赖 `robot.alarm_confirmed`。统一解析告警来源和任务触发时点。发现后按发现时效、核验回执及证据完整度评价，无火时疏散、灭火项不适用，按适用项归一。漏检保留独立结果，实际报警后再计响应时限。`training_archive.py` 单独保留关键证据索引，不依赖最近若干条事件摘要。

## 5　开源决策模型与逃生推演

### 5.1 用户可以指定的约束

- 在工作台选择道路或在目标框输入“南门消防通道封禁，3 号楼 12 层两位老人，一位需要陪同，比较两套疏散方案”。区分“假设封路进行推演”和“实际注入封路”。同名道路或无对应楼层要提示选择。文本与语音先形成待核对的结构化条件。
- 演示社区 3 号楼默认只有 6 层。先用第 6 层验证，再在隔离测试底图复制并建立有真实楼梯、户门、房间容量和 12 层的楼栋。不得在原版 6 层楼直接生成 12 层住户。`resident_groups` 文本描述不能替代真实成员身份。
- 扩展 `PopulationProfileEditor.vue`、`schemas/scene.py`、`exercise_world.capture_world`、`spatial_world.add_spatial_layout`、`community_training.freeze_community` 和 `population_profiles.assign_profiles`。新增指定楼栋、楼层、住户或房间、人数和逐人需求的编辑器。年龄、独居、行动受限、需要上门联系、需要陪同分别设置。先预留具体住户名额和站位，再按种子分配剩余名额，固定人员计入总数，禁止重复计人或偷偷换层。校验最终 `start_zone_id`。现有画像依赖 `night_shift`，新入口要确保指定人员真正生效。
- 封路沿用 `GET /drills/{id}/roads/{edgeId}/preview-block`，再通过 `frontend/src/api/commands.ts` 向 `POST /drills/{id}/commands` 提交顶层 `command_id`、`kind=event.inject`、`expected_sequence`，在 `arguments` 中放 `event_type=channel_blocked` 和 `road_edge_id`。复通用 `kind=road.reopen` 和 `target_id`。明确作用对象、持续条件及原因。封禁段禁止新进入，已在段上的对象按原引擎校验可退路径，否则停下待处置。受限路段按通行条件计算。所有绕行均从实际位置重算。
- 普通采样每两秒发生一次。建议使用独立采样流水，保存 `sample_index` 和对应的场次事件序号，关键状态改变才进入主事件流。若采样也写入主流，需按相关变化复核并刷新预演。测试打开预演跨过两次无关采样仍可有效提交，实际道路变动则必须重新确认。禁止直接关掉版本检查。

### 5.2 可重现的本地决策

**指定技术方案**　用开源 [Google OR-Tools](https://github.com/google/or-tools) 的 [CP-SAT](https://developers.google.com/optimization/cp/cp_solver) 建立本项目可检查的约束优化模型，保留现有空间仿真。另接本地开放权重 [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) 解析中文条件、归纳已验证候选差异。两者均需有真实调用和版本记录。云端日常与深度对话单独路由。本地模型不可用时，结构化表单和求解器可单独运行。

1. **生成候选路线。** 在 `agent_workflow.build_candidates`、`agent_allocation.allocate_exits` 接入。居民复用 `spatial_simulation.py` 内 `route_core`，从住户经户门、走廊、楼梯、楼门、道路至出口与集合点。巡检车复用 `drill_simulation.plan_route`，救护车和消防车复用 `vehicle_dispatch.plan_vehicle`，分别核对宽度、转弯、停靠、接运和供水约束。所有节点、边、住户及资源必须属于本场冻结世界。
2. **建模。** 每人或同速小组用布尔变量 `x[g,r,b]` 表示选择候选路线和放行批次，另设未分配变量 `u[g]`，约束 `sum(x[g,*,*]) + u[g] = 1`。护送员用互斥时间区间表示到户、会合、同行和释放。在整数时间片核算共享边净容量、集合点余量、岗位数和已承诺资源。剔除封禁、不满足通行条件或缺少必要接应的路线，禁止一个岗位同时服务冲突任务。
3. **排序。** 分级最小化未覆盖的需协助人数、总未覆盖人数、预计烟气暴露与最长等待、最后到达时间及绕行成本。目标、整数缩放、时间片和预测窗口随候选保存。按“降低暴露优先”和“缓解拥堵优先”生成有实际差别的方案。只有一条可行路线就说明限制。全部无路时逐户列出受阻位置、阻塞边、需补资源和待人工确认项，不能输出虚构路线或完成时刻。
4. **验证。** `agent_preview.py`、`agent_staged_preview.py` 和 `release_conditions.py` 用正式引擎只读试跑，复核通知回执、路网、岗位、烟气和容量。丢弃不合规候选。区分 `OPTIMAL`、`FEASIBLE`、`INFEASIBLE`、`UNKNOWN`、`MODEL_INVALID`。有未分配者的可行解仍属部分覆盖。记录时限、耗时、种子、求解版本、信息时刻和覆盖范围。超时没有可用解时回退现有确定性候选并注明原因。局部时域可行不能表述为全场最优。
5. **界面。** 在 `AgentPlanWorkspace.vue` 的“目标计划”展示两条方案，图上分层对比居民、接应员、巡检车及应急车辆路径。点选楼层看住户、需协助人数、负责岗位、预计会合及等待原因。并列显示预计到达、不可达、暴露、排队和未覆盖项，标注观察截止秒。区分既有 `/branches/compare` 的 90 秒对照与智能体动态预演时域。
6. **执行。** 复用 `agent/goal-review`、`agent/runs`、`agent/runs/{run_id}/actions`，保留 `agent_draft.check_draft`、`relevant_changes`、`approve`、`agent_claims.py`、`DrillCommandApplication`。预演仅产生建议，原有审阅暂停需明确提示。正式行动经人员批准和版本复核，计划变化显示差异并重新确认。封路、复通、起火、岗位占用或人员变化使受影响步骤重新校验。显式人工接管后停止自动下令。
7. **跟踪。** 区分广播已发、住户确认、上门到达、护送会合、到达集合点、实际清点与移交。模型不得补造任何回执。用 `agent_outcomes.py` 的 `AgentDecisionCheck` 在同一观察时刻核对预测与实际，并将偏差原因带入复盘。

## 6　MySQL、双模式对话和千问语音

### 6.1 配置约定

本机编写指导书时观察到 Windows 服务 `MySQL84` 正在运行、显卡为 RTX 4060 Laptop 约 8 GiB 显存，Blender 路径 `E:\steam\steamapps\common\Blender\blender.exe` 存在。重新核验当前电脑环境。服务运行不代表登录或数据库迁移已成功。

`backend/app/core/config.py` 目前从仓库根目录 `.env` 读取，未知字段会被忽略。保留已有配置和其他服务的密钥。下列为**目标配置示意**，先实现新增字段与消费逻辑，再按实际环境安全合并。占位值不可直接启用。

```dotenv
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DATABASE=zhiyan_anxiang
MYSQL_USER=root
MYSQL_PASSWORD=<从本机私密配置注入>
ASSISTANT_PROVIDER=compatible
ASSISTANT_BASE_URL=https://sub.wanzhao.top
ASSISTANT_MODEL=gtp6.2sol
ASSISTANT_DEEP_MODEL=gtp6.3astra
ASSISTANT_API_KEY=<从本机私密配置注入>
ASSISTANT_TIMEOUT_SECONDS=60
DECISION_SOLVER=ortools_cp_sat
DECISION_INTENT_MODEL=Qwen/Qwen3-4B-Instruct-2507
SPEECH_PROVIDER=qwen_local
SPEECH_ASR_MODEL=Qwen/Qwen3-ASR-0.6B
TTS_PROVIDER=qwen_local
SPEECH_TTS_MODEL=Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice
SPEECH_TTS_SPEAKER=Vivian
```

本机开发按委托人指定的 `root` 和私下提供的密码接入，密码按字符串处理，保留前导零。仅使用授权的本机开发实例，不修改已有 root 口令或开放远程 root。部署另用最小权限应用账号。模型密钥单独通过后端环境或密钥管理器注入，使用轮换后的值。缺少凭据时继续实现和隔离测试，明确列出尚未验证的服务。严禁将秘密写入仓库、`VITE_*`、日志、示例、报告、命令行参数、截图或交付包。

### 6.2 数据库必须实际可用

1. 目前默认连接和 `docker-compose.yml` 指向 PostgreSQL，测试主要用 SQLite。为 `backend/requirements.txt` 增加经验证的 `PyMySQL[rsa]` 等兼容驱动并锁版本。显式 `DATABASE_URL` 优先，否则从完整 `MYSQL_*` 用 `URL.create("mysql+pymysql", …, query={"charset":"utf8mb4"})` 构造连接。旧 PostgreSQL 配置不得暗中覆盖 MySQL。更新 `core/database.py`、`core/migrations.py`、`.env.example`、Compose、运维文档及 CI。容器访问独立数据库用服务名，访问 Windows 宿主机须单独配置地址，不能把容器内 localhost 当宿主机。
2. 新建隔离的 MySQL 8.4 测试库，使用 InnoDB、utf8mb4、UTC。核查时间精度、时区恢复、中文与大小写敏感 ID、外键、长文本、JSON 路径、快照体积、锁顺序、事务隔离与断连重试。`initialize_schema()` 可能捕获失败继续启动，`/health` 的连通性检查不代表所有表已经就绪。验证迁移表、业务读写和重启二次初始化。
3. **已确认的索引差异。** 在原代码用 SQLAlchemy MySQL 方言离线编译，`models/knowledge.py` 中 `uq_knowledge_published_document` 会变成对 `document_id` 无条件唯一。必须限制原条件索引仅用于支持该写法的方言，同时修订建表和 `20261102_knowledge_published_version` 迁移。MySQL 可用可空生成列 `CASE WHEN status='published' THEN document_id ELSE NULL END` 配唯一索引，保留 `(document_id, number)` 唯一。实测同一文档能存多份草稿、旧版本和一份发布版，第二份同时发布被拒。参见 [MySQL 索引说明](https://dev.mysql.com/doc/refman/8.4/en/create-index.html)。
4. `agent_claims.py` 目前非 SQLite 走 PostgreSQL 插入，`connection_security.rate_limit` 的其他方言是先查再插。增加 [SQLAlchemy MySQL 原子插入分支](https://docs.sqlalchemy.org/en/20/dialects/mysql.html#insert-on-duplicate-key-update-upsert)，重复时保留原归属和计数，再作条件更新。双进程测试不能抢占他人岗位、重发命令或越过限流。验证获取场次锁后的读取不会沿用旧快照。
5. 有历史数据时先核实当前实际源库并备份。在新库按外键顺序导入，逐表核对行数、关键 ID、事件序号、JSON 语义、快照解压、历史分数和回放。迁移脚本支持预检和重跑。切换时暂停写入，核对增量数据与索引并验证登录、创建、开演、审批、结束、导出后恢复写入。失败退回原连接及匹配版本，保留新库用于诊断。切换后如已产生新记录，先保全并核对增量再回滚。禁止清空旧库、直接覆盖已有同名库或拿业务库跑测试。

### 6.3 双模式 AI 对话

- 保留用户给出的模型标识原拼写。普通问答用 `gtp6.2sol`，深度模式用 `gtp6.3astra`。专业入口如方案对比、封路影响、特殊人群、复盘分析默认选“深度”，允许用户看见并切换。保留现有是否授权向外部模型发送本次内容的选择。
- `api/routes/assistant.py:ChatRequest` 拟增 `answer_mode = standard | deep`，缺省普通。`SceneAssistant.vue`、`AgentPlanWorkspace.vue`、`scene_assistant.py`、`assistant_stream.py`、`agent_planner.py`、`assistant_conversations.py` 统一处理。客户端只传模式，服务端按请求映射模型，不能修改全局单例配置。把模式计入重试指纹，兼容旧请求。会话回执区分请求模式、请求模型、上游实际返回模型、成功/降级和信息时刻。
- [指定网关入口](https://sub.wanzhao.top) 的模型权限和兼容路径尚待联调。现有代码会追加 `/chat/completions`。先核验网关文档或该账号模型列表，若兼容前缀为 `/v1`，再设置 `ASSISTANT_BASE_URL=https://sub.wanzhao.top/v1`。避免重复拼接，不猜改为其他模型，不把密钥转发至其他主机。用无个人数据的短句分别验证非流式、SSE、取消、超时、授权失败和并发串模，工具调用另验。无法确认的能力须在界面和交付记录中明确。
- 对话引用场次时刻、可见事件及已发布知识版本。深度回答列出事实、假设、候选差异、适用条件与待核实项。外发前去除住户姓名、联系方式、精确住址、隐藏隐患及令牌。模型输出只解释或形成草案。模型不可用时保留本地计算和离线解读，不能把本地结果标成远程模型回复。

### 6.4 千问语音输入与播报
  
语音识别按 ASR 实施。使用 [Qwen3-ASR-0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B) 和 [Qwen3-TTS-12Hz-0.6B-CustomVoice](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice)。按 [ASR 官方实现](https://github.com/QwenLM/Qwen3-ASR) 与 [TTS 官方实现](https://github.com/QwenLM/Qwen3-TTS) 分离推理依赖，锁定版本、模型修订、文件校验和、许可及缓存位置。提供准备、启动、自检和停止脚本，支持预下载后断网运行。先实测本机显存，必要时分时加载、排队或转 CPU，避免语音与决策模型互相挤占导致演练停顿。

- 沿用 `audio/recorder.ts`、`SpeechInput.vue` 和 `GET /speech/status`、`POST /speech/transcribe`。保留 16 kHz、16 位小端单声道 PCM、30 秒上限。修改 `api/routes/speech.py` 中写死的 `xfyun_iat_v1` 回执。转写只填草稿，用户确认后才发送。道路名、楼层、人数及否定词高亮待核对，禁止语音直接批准、封路或派车。
- 拟增鉴权 `POST /speech/synthesize`，返回真实可播放音频与正确采样率。`SpeechPlayback.vue` 与 `OperationsCenter.vue` 的事件播报共用播放队列。朗读通过核对的最终答复、确认发现或超时事件，支持静音、打断、重播及切换场次清空。优先播报新告警，录音时暂停播报，同一事件不得重复自动朗读。降级使用设备朗读时明确标注，保留文字入口。
- 语音服务限定本机或受控内网，限制并发、请求体和超时。原始录音默认不落盘。实测真人普通话、带噪、静音、取消、无麦克风权限、模型未加载和连续播报。验证“封闭南门，不封北门”“三号楼十二层，两位老人，一位需要陪同”。记录真实转写、关键字段正确数、合成可听性、首音延迟、显存峰值和设备信息。浏览器替身通过不能算模型接通。

## 7　用 Blender 重做工作台救护车、北门与南门

**视觉参照**　先在 `/tour` 看自由漫游、保安亭和巡检车近景，对照 `frontend/public/assets/blender/renders/gate.png`、`truck.png`、`patrol.png`，打开 `model/小区场景_全区自由浏览_设施精修_岗亭玻璃与路面.blend`。参考岗亭的灰绿旧漆、薄檐压边、深色金属窗框、透光玻璃、浅色混凝土台基和门卫牌。新件与现实比例、材质细节、照明观感一致。门的风化集中在雨淋、接缝和基座处，救护车保留日常维护后的干净车漆。

| 资产 | 造型与细节 | 运行约束 |
|---|---|---|
| 救护车 `ambulance` | 高顶厢式车身，做出机盖与轮拱转折、车窗密封、灯罩内构、后视镜、轮胎轮毂、警灯、中文急救标识、反光腰线。双开后门有内衬、铰链、锁扣、踏板和可见的空心后舱与担架导轨 | 工作台车头朝 −Z，等比限长 5.2 米、限宽 `min(2.3, minimum_width - 0.2)`。轮轴节点 `wheel-front*`、`wheel-back*`，门叶 `door-left`、`door-right` 原点在外侧铰链 |
| 北门 `gatenorth` | 主入口风格。带薄檐门卫室、值班窗、搪瓷小区名牌、钢制门框、门灯和可收纳道闸。与围墙交接自然 | 对齐北门出口节点和真实道路朝向。岗亭、立柱、闸机退到路外。工作台状态牌可独立变色 |
| 南门 `gatesouth` | 消防通道风格。采用同系列窄门墩、收拢的金属伸缩门、反光条、编号牌和消防通道标识。轮廓与北门明显不同 | 保持消防车、救护车、人员通道可见。封禁、受限、恢复、未连接和排队状态以服务端为准 |

1. 依据 `frontend/tools/blender.md`，优先使用本机 `blender-industrial-hard-surface` 技能。按米制搭灰模、轮廓、净空和运动结构，确认后再做倒角、板厚、贴花、法线和 PBR 贴图。程序材质烘焙到可导出的贴图，保留命名枢轴。每件交可编辑 `.blend`、源 `.glb`、重建及核验脚本、贴图来源与许可。`model/` 下源模型按现有 Git LFS 规则管理。另开 Blender 进程重开并将 GLB 导入空场景，核对比例、轴向、贴图、反面、穿模和动作。
2. 扩展 `frontend/tools/pack-blender.py` 的 `jobs` 和命名节点保留规则，`src/three/blenderAssets.ts` 增加三个资源名。在 frontend 目录完成脚本改造后运行 `python tools/pack-blender.py ambulance gatenorth gatesouth`。运行版放 `frontend/public/assets/blender/`。工作台只按需加载单件，避免加载整个漫游大场景。
3. `vehicleVisuals.ts:VehicleVisuals.load` 原救护车使用 Kenney 模型，改为加载新 GLB。沿用 `vehicleModel.ts` 的轮轴、后门和贴地逻辑，检查 `rescueVisuals.ts` 及 `backend/app/services/vehicle_rescue.py` 的装载衔接。核对最后 12 秒开门、最后 8 秒担架入舱，测试不同停车朝向及暂停、回放。若接运节点指向侧板，按车尾朝向补齐后门对接点和净空校验，禁止担架穿车。
4. `DigitalTwinArena.vue:addExit` 与 `three/exitMarker.ts:createExitMarker` 原为程序化柱梁。保留动态道路对齐、围墙开口、点选、标签和空间不足时的无柱回退。沿用当前表现层净宽 `max(路宽 + 1.1, 8.2)` 米、横梁下净高 5.24 米，检查整件变换后包围盒与邻路、楼体和转弯轨迹。示例北门道路 4.5 米、南门 3.5 米，实际道路容量不随门架变宽。自建地图按出口身份与配置匹配，不写死坐标或数组顺序。
5. 新增网格与材质存在性断言，更新旧资源请求失败注入及仅查旧柱名的测试。两门同时显示不同状态不得串色。实测资源失败、重试、画质降级、反复进出与 GPU 释放。交付三件资产同机位改前/改后、全区俯视、地面近景、夜景、开门装载、车辆穿门截图。记录 GLB 体积、三角面、绘制调用、首载与同设备帧耗时对照，截图必须含真实工作台。

## 8　专业复盘报告

### 8.1 导出入口和一致性

- 单场在 `OperationsCenter.vue`、`ReplayWorkspace.vue` 的“本场复盘”提供 PDF、HTML、JSON。保留 `GET /drills/{id}/report` 的 JSON 契约，拟增同级 `report.pdf` 和 `report.html`。尚未结束的单场沿用 409 提示。
- 多场在 `ProjectHome.vue` 的历史页保留 `POST /communities/{id}/drill-history/report.pdf`，拟增同路径 `report.html`。传 `drill_ids`，每次 1 至 20 场，按请求顺序校验归属、重复和缺失。运行中场次只作截至指定秒的阶段分析。
- 扩展 `history_report.read_history_report`、`history_pdf.render_report`，新增共享报告数据结构和 HTML 渲染器。按每场最高事件序号、采样序号、演练秒和规则版本固定数据截面，生成报告编号与摘要哈希。成组导出多个格式复用同一份数据及同一版解读，不能各调一次模型。数值由后端计算，模型只对已核实证据组织语言，断网也要能输出完整报告。
- 合法访问、字段白名单、匿名人员编号、HTML 转义、下载文件名清理、`private, no-store` 贯穿所有格式。禁止把 `drill.created` 的整个 world、用户原文 HTML、令牌、原始音频或内部模型提示词原样嵌入文件。
- PDF 复用 ReportLab，配置 `REPORT_FONT_PATH` 指向可嵌入中文字体，A4 分页、重复表头、页码和可搜索正文。HTML 为单文件，内嵌样式与静态 SVG，离线可读、可打印、目录可跳转，无外部脚本和在线依赖。图表要有文字与数字替代。

### 8.2 报告必须回答的八个问题

| 章节 | 数据、图表与结论 |
|---|---|
| 指挥摘要 | 场景、结局、最大未解决风险、最值得改变的一项决策。首页展示发现/漏检、起火时间、疏散和清点人数、未覆盖的重点人员及证据编号 |
| 训练条件 | 底图与场景版本、种子、时钟倍率、隐患类型、截止规则、传感器范围、人口、岗位、封路初态、引擎及求解模型版本。区分模拟事实和假设 |
| 巡检取证 | 一张全区覆盖与盲区图，一张关键采样放大图，列第一次进入量程、首次有效、确认、超时、报警和核验时刻。逐次列距离、遮挡对象、连续次数及事件号。漏检区分未到达、隔挡、信号中断或时间不足 |
| 火情时间线 | 以演练秒标出起火、报警、道路变化、通知、资源调度、首人到达、重点人员会合和最后清点。对无火场次明确标记未发生与不适用 |
| 路径与特殊人群 | 展示改道前后路线、具体封禁边、可替代出口、排队瓶颈、逐楼层未撤人数、需协助人员的联系/会合/到达/清点、接运及交接记录。单列无法完成者与原因 |
| AI 方案核对 | 保留候选、约束、预计代价、批准人角色、修订原因、局限与真实结果。并排比较原预演、执行预报和同截止秒实际结果。`outcome_comparison.assess_comparability` 加入新隐患和传感器条件，条件不同只描述差异 |
| 评分与证据 | 逐项分值、适用性、扣分原因、事件序号和复盘秒。只统计可核验事实，明确区分事实、推断、建议、缺失资料与预演 |
| 整改与复训 | 每条写明现象、关键证据、影响对象、责任岗位、具体动作、建议时限、复测条件与通过标准。按影响排序，空泛的“加强管理”不能作为结论 |

**核心指标口径**

- 确认耗时 = 确认秒 − 巡检开始秒。提前量 = 截止秒 − 确认秒。未确认时两者显示“未确认”。漏检另列最小距离和最长连续命中数，不用截止秒冒充发现时刻。
- 覆盖率按第 3 节计算。报告给出分子、分母、单位及采样时间窗。多场按可比条件分组，提前结束单列，不能混入漏检率的分母。
- 清点率 = 已实际清点人数 / 本场应清点人数。重点人员接应率 = 已实际会合的需接应人数 / 需接应总人数。分母为零记不适用。最后到达时间仅在全体有实际到达记录时给出，另列最长和 P95 排队等待。未到达、未清点、未移交分别统计。
- 预测误差 = 同口径实际值 − 预测值。缺失时说明信息缺口，不能填零或用新算法补造历史。分支对照须冻结同一起点、人员、资源、时域和外部事件，只改变待比较的决策变量。

**可接受的分析写法，以下为合成示例。** “第 14 秒，巡检车距目标 8 米，视线在 4 米处被墙 A 截断，连续有效采样归零（采样 37）。本次接近未形成有效观测。建议巡检负责人在墙体另一侧增设可达观察位，以相同路况和时限复测。验收时须提交截止前连续三次无遮挡的记录及对应轨迹。” 实际导出必须替换为该场真实证据，不得复制示例数字。

## 9　可复现的验收用例

### 9.1 将随附演示转为自动化测试

复制下列小型夹具到后端几何单测和浏览器回放测试。每组为独立单隐患场次，路线固定，禁用疑似信号临停，其他条件一致。仅此夹具将时限缩至 56 秒以便快速验收。米制平面左上为原点，向右、向下为正。障碍为不透明矩形，四个数依次为 `x_min, y_min, x_max, y_max`。信号始终存在，车速恒定，车辆中心为传感器。正式地图另用实际引擎再跑两条分支。

```json
{
  "bounds_m": [88, 54],
  "route_m": [[10,9],[10,27],[76,27],[76,45],[66,45]],
  "speed_mps": 2,
  "radius_m": 12,
  "fov_deg": 360,
  "first_sample_s": 0,
  "sample_period_s": 2,
  "required_hits": 3,
  "deadline_s": 56,
  "occluders_m": {
    "1号楼": [17,11,34,22],
    "2号楼": [53,11,69,22],
    "3号楼": [17,33,31,42],
    "4号楼": [55,34,68,40],
    "充电棚": [35,31,53,34],
    "短墙": [48.7,21,49.3,22.3]
  },
  "cases": [
    {"id":"P1","target_m":[45,21],"detected_s":26,"ignited_s":null},
    {"id":"P2","target_m":[45,35],"detected_s":null,"ignited_s":56},
    {"id":"P3","target_m":[62,50],"detected_s":null,"ignited_s":56},
    {"id":"P4","target_m":[65,50],"detected_s":56,"ignited_s":null},
    {"id":"P5","target_m":[50,17],"detected_s":null,"ignited_s":56}
  ]
}
```

| 编号 | 必须在图上和记录中同时看到 |
|---|---|
| P1　正常发现 | 第 22、24、26 秒分别相距 10.82、7.81、6.08 米。计数 1、2、3。第 26 秒确认，第 56 秒仍无火 |
| P2　近距离被挡 | 第 26 秒车在 (44,27)，相距 8.06 米。交点 (44.5,31) 落在充电棚边界，视线终止，计数为 0。第 56 秒起火 |
| P3　命中不足 | 只有第 54、56 秒命中，最终 2/3，记录漏检和起火 |
| P4　截止确认 | 第 52、54、56 秒连续命中。截止秒确认，仅生成发现结果 |
| P5　中断清零 | 第 26 秒命中，第 28 秒被短墙挡住，第 30 秒命中，第 32 秒被 2 号楼挡住。非连续命中不能累加 |

**对照表读法**　按 `case_id` 与 `elapsed_s` 定位每一行。每场含第 0 秒起的 29 次采样。`visible_signal` 表示该秒几何和信号条件是否满足。`consecutive_hits` 在首次确认后冻结，车辆可继续巡行，后续记录不会重复触发发现。遮挡列记录目标方向上的首个实体，即使距离超出量程也可用于教员分析，判定原因优先标超距。统计范围扣除实体后共 4,131 个一平方米的可见性测试格。第 0、24、56 秒累计覆盖应分别为 375、1,141、2,284 平方米。拖回第 24 秒应显示 27.6%，不能保留结尾的 55.3%。

### 9.2 联合验收清单

- [ ] **A1 选点与兼容**　自由地面、充电棚、厨房各保存并发布一场。非法点位有原因，修改已发布场景产生新版本。旧场次分数和回放一致。
- [ ] **A2 真巡检**　复核 P1 至 P5。加测 12 米边界、12.01 米、障碍相切、信号中断、无路可达、设备读数和非采样秒截止。交换隐藏点不改变信号出现前的公开路线。累计覆盖没有重复叠加。
- [ ] **A3 时间与并发**　同场固定种子测试暂停、恢复、倍速、跨过截止、关浏览器、重启服务及双进程争抢。对比逐秒推进和大步推进的采样序列、分支及逻辑秒。任何时候一场只有一个结局。
- [ ] **A4 权限与回放**　教员、参演者双端并连，互换连接顺序，检查原始网络报文及助手上下文。发现前无位置泄露。回退时间后火焰、命中线和覆盖区均恢复，不重复播报。
- [ ] **A5 封路与高层**　自建 12 层场景，两名老人中一名需要陪同。分别验证单路封禁、双出口断开、仅一个值守岗位被占、复通、重算和人工接管。检查任务间无重复派遣，未会合不能显示护送完成。
- [ ] **A6 模型与语音**　提交求解器真实结果和本地模型调用记录。普通、深度并发测试核对实际路由，断网可降级。千问能把实际录音填入草稿并播报核对后的文字。模拟接口、离线模型、外部实测分别列证据。
- [ ] **A7 MySQL**　真实隔离实例通过空库建表、二次启动、历史迁移、回滚演练、同文档多版本、并发审批、限流、结束归档和导出。保留原测试库回归。
- [ ] **A8 模型与交互**　工作台实际加载三件新 GLB，救护车过两门、转弯、装载、转运、交接。对照漫游机位、回退和重试。检查 1440、1024、390 像素宽度下选点、图例、跟车、时间轴、证据和导出入口不互相遮挡。
- [ ] **A9 报告**　用发现未起火、漏检起火、封路重算、高层接应四类真实场次生成单场 PDF/HTML/JSON 和多场 PDF/HTML。跨格式逐项对照编号、时刻、人数、评分、建议和证据。测试长中文、换页、恶意标签、断网打开、旧场次缺项、越权导出和字体缺失。

### 9.3 工程验证与交接

根目录执行下列基线检查。真实端到端脚本要先启动可丢弃的隔离前后端，设置 `QA_BASE_URL`、`QA_API_URL`、`QA_PASSWORD`，按需设置 `PLAYWRIGHT_MODULE`、`QA_BROWSER_PATH`、`QA_PYTHON`。不要把凭据打印到验收日志。每条命令核对退出码，失败要记录、修复并复测。

```powershell
Set-Location -LiteralPath 'D:\智演安巷\zhiyan-anxiang'
python scripts/check_repository.py
Push-Location -LiteralPath backend
.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider
Pop-Location
Push-Location -LiteralPath frontend
npm run test
npm run build
npm run test:e2e:models
npm run test:e2e:motion
node tests/fire-source-selection.e2e.mjs
node tests/kitchen-scene.e2e.mjs
npm run test:e2e:realtime
npm run test:e2e:agent
npm run test:e2e:tasks
node tests/training-journey.e2e.mjs
Pop-Location
```

`backend/tests/conftest.py` 默认 SQLite 内存库，另建真实 MySQL 集成测试入口。新增 P1 至 P5、火龄/评分、角色隔离、并发、封路重算、千问实机、三维实装和报告一致性专项。`npm run test` 不会自动运行所有浏览器脚本，补齐命令并在交付记录中写明。重点复用 `test_fire_source_selection.py`、`test_kitchen_fire.py`、`test_incremental_world.py`、`test_training_journey.py`、`test_agent_allocation.py`、`test_agent_revision_impact.py`、`test_vehicle_rescue.py`、`test_speech.py`、`test_assistant_stream.py`、`test_history_pdf.py`。

**最后交给委托人**　给出可启动的工作台、真实入口及最短演示步骤，附改动清单、数据库迁移与回退命令、模型版本与许可、Blender 源件与压缩资产、两条完整巡检录像、匿名事件样本和报告文件。将运行证据放在 `output/`，维护 `docs/` 与配置示例。按 P1–P5、A1–A9 列出“通过 / 失败 / 未实测”、证据路径、失败原因和剩余影响。不得用演示页、截图或生成文案替代实际系统验收。
