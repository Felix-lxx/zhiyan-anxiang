# 全功能检查与缺陷复验

日期：2026-12-03。本次交付统一纳入此前工作区中的有效升级；本记录说明本地实际检查，远端CI以对应提交为准。本轮使用独立SQLite数据库、实际HTTP服务和本机Edge浏览器，检查现有功能，发现问题后修复并复验。

## 结果与适用范围

- 修复前全量后端418项通过，耗时786.77秒；后续来源修复回归11项、检索修复回归32项、问答/经验/工具/本地语义回归39项通过。后续用例与全量集有重叠，不累加为总用例数。
- 前端98项通过；类型检查、生产构建通过，Vite构建20.86秒。构建耗时与并行测试负载有关，不作为性能提升指标。
- 原有39个端到端脚本与新增社区管理脚本均已执行。初轮真实业务批次23/24通过、视觉批次14/14通过；知识引用脚本修正等待条件后通过，特殊条件的语义/预测脚本及新增社区管理脚本通过。检索代码调整后又复验4个相关浏览器脚本，均通过。
- 另实查CSV导出、人物资源/骨骼/动画及当前用户入口。页面覆盖360、390、768、1024、1366×650和1440等代表性尺寸；不同页面按各自脚本选择尺寸，未将一张截图外推为全部页面正常。
- 日常入口恢复为前端`http://127.0.0.1:5174`、后端`http://127.0.0.1:8000`。实际健康、配置账号登录、社区读取、令牌刷新和退出通过。

本轮没有重新调用收费文本模型或讯飞服务。模型工具、语音协议与失败路径有本地测试，外部服务连通沿用此前授权的历史证据，不能替代当前账户余额、麦克风权限和外部服务可用性检查。

## 功能、页面与数据闭环

| 功能 | 页面与操作 | 接口/数据及权限 | 本轮证据 |
| --- | --- | --- | --- |
| 身份与账号 | 登录、显示密码、个人资料、阅读偏好、会话撤销 | `/auth/*`、`/account/*`；HttpOnly会话、版本冲突与账号隔离 | 后端全量与来源专项；`entry-pages`、`account-layout`、`account-security-layout` |
| 社区管理 | 新建、编辑、搜索、准备检查、无结果提示 | `/communities`；归属检查、`expected_updated_at`冲突与真实保存 | `community-management`实际创建、并发修改、保留输入、载入最新、合并与刷新 |
| 地图与设施 | 坐标编辑、道路与设施选择、地图缩放、保存 | 地图对象、路网、版本及通行约束 | 后端地图/路网/几何测试；`map-precision`、`community-plan` |
| 场景准备 | 两案例、火点、楼层房间、人员需求、校验、发布 | 模板契约、场景版本、冻结世界与权限 | `atlas-pages`、`training-entry`、`scenario-preparation`、`fire-source-selection`、`scene-preview-geometry` |
| 导演台与环境 | 简报、开始、暂停、继续、倍率、封路、门控、历史时刻 | `/drills/*`、`/commands`；权威时钟、命令回执、事件与冻结版本 | 全量环境/门控/命令回归；`training-journey`、`core-workspace`、`director-overlays`、`realtime-flow` |
| 住户与接应 | 电话/广播/到户状态、重点人员、会合与护送 | 住户ID、通知回执、有限岗位与连续移动 | 全量通知/核查/护送/资源测试；`household-order`及两案例完整实跑 |
| 计划编排 | 目标核对、候选比较、人工批准、等待、接管和修订 | `/agent/*`；确认指纹、依赖、资源归属、观察版本与幂等 | `agent-knowledge-planning`、`agent-revision-flow`、`agent-plan-layout`、`staged-preview`；本轮不代表真实外部模型效果评估 |
| 责任任务与参演端 | 邀请加入、接收、到位、动作报告、证据核验、异常反馈、清点 | 公开参演令牌/角色边界；岗位占用、动作结果与核验分开 | `action-report`、`participant-context`、`task-guidance`、`atlas-pages`、两案例实跑 |
| 车辆与设备 | 调度、道路避让、到场供水、喷水、医疗接运 | 实际车辆路径、服务动作、供水有效性、医疗转运状态 | 全量车辆/水源/医疗测试；`road-motion`、`vehicle-assets`、`vehicle-rescue-layout` |
| 三维表现 | 社区资产、人物动画、楼梯通行、厨房双门、失败回退 | 消费权威位置；冻结几何、资产边界、骨骼与生命周期 | 14个视觉脚本；`inspect-actors`四模型就绪、三套各62骨骼；不宣称任意自定义地图均不存在穿模 |
| 知识库与问答 | 上传提取、审核发布、检索、版本原文、经验来源、流式取消 | 权限/有效期/案例过滤、索引、检索记录、对话保存及引用校验 | `knowledge-workflow`、`knowledge-reader`、`knowledge-experience-flow`、`knowledge-quality`、`rag-repair`、`assistant-stream`、真实本地Embedding |
| 语音输入 | 录音状态、转写草稿、错误反馈及取消 | 语音协议、输入大小、授权与文本草稿；不直接执行命令 | `speech-input`和后端语音测试；本轮未重新发送真实讯飞请求 |
| 评分与复盘 | 结束、冻结评分、回放、决策分支、结果比较、经验草稿 | 事件证据、原预估/更新预报/实际值、档案与来源版本 | `outcome-comparison`、`knowledge-experience-flow`、`semantic-forecast`、两案例实跑 |
| 历史与导出 | 搜索、状态/场景筛选、分页、CSV、JSON报告 | 跨场次历史只读查询、权限、冻结报告 | 后端历史测试；`account-layout`、`atlas-pages`真实JSON下载；补查真实CSV含本次95分记录 |

## 发现的问题与修复

### 本机5174工作台被开发来源策略阻断

触发条件：前端运行在5174，后端使用默认开发来源规则。即便8000健康接口直接访问正常，浏览器也会阻止健康检查和登录/刷新。本轮开始时用户后端还未运行。

修复：恢复用户原数据库对应的本地服务；`backend/app/core/origins.py`将本机`localhost`和`127.0.0.1`的5174加入开发规则。局域网自动允许范围仍只包含5173，生产环境仍只使用明确配置的来源，不接受任意端口或域名。

验证：新增用例同时检查健康CORS、登录和刷新，拒绝5999端口、伪造本机域名、外部域名及未配置的局域网5174；来源/账号11项回归通过。用户真实服务登录200、社区读取200、刷新200、退出204；真实浏览器健康200，页面异常为空。

### 社区口语问题漏检

实际评估发现：集合点缺员、小车尚未播放广播、封路后继续处理任务等口语表达，原有二元词匹配与语义召回未充分识别。不是外部Embedding未配置，也没有通过调低语义门槛放开所有问题。

修复：`knowledge_ranking.py`增加需要成组语境线索的社区责任概念，区分直接联系、行动协助、集合核验、机器人广播与剩余任务接续；只有识别明确语境时使用对应扩展。匹配记录继续显示原词、扩展词和算法版本`lexical-v3`，不会据此确认住户收到通知或代签任务。未修改模型权重、资料原文、权限或有效期规则。

相同语料、相同34题、相同本地BGE模型的实际对照：

| 检索方式 | 修复前正例Hit@3 | 修复后正例Hit@3 | 修复前/后负例空结果 |
| --- | --- | --- | --- |
| 关键词 | 18/22（81.82%） | 22/22 | 12/12、12/12 |
| 本地语义与关键词混合 | 19/22（86.36%） | 22/22 | 12/12、12/12 |

另用5种新同义问法和3个无关问题回归；知识、长文档、权限、计划引用32项，以及问答、流式、经验、工具和本地语义39项通过。受影响的4个浏览器脚本重新通过。这是固定语料的检索回归，不是独立盲测或生成正确率，不能宣传为RAG整体准确率100%。

### 验收时序与预测口径

- `knowledge-quality.e2e.mjs`第二轮提问曾在新回答完成前命中旧回答。修正为等待本次助手消息增加且流式结束，再展开本次引用；不将测试时序修正包装成产品引用故障修复。
- `semantic-forecast.e2e.mjs`保留默认零误差基线检查，额外允许显式`QA_EXPECT_ZERO_FORECAST=0`验证一般场景的真实差值和带符号显示；始终核对差值等于实际减对应预测，不把非零误差强行当作零。
- 完整实跑脚本按“批准后可能已恢复时钟”的实际契约检查状态后再继续，不重复恢复已运行场次。临时服务检查脚本的结果字段读取也已修正；这些是验收脚本问题。

## 两案例完整实跑

方法：真实HTTP、服务器时钟、教学模式4倍速；脚本为虚拟参演角色提交通知、到位、动作及核验回执，未伪称真实人员现场操作。实跑数据保存在独立验收库，没有向用户演练记录注入测试动作。

| 案例 | 到场/清点 | 任务 | 计划 | 演练结束时刻 | 冻结得分 |
| --- | --- | --- | --- | --- | --- |
| 充电棚18人 | 18/18、18/18 | 3/3按时核验 | completed | 175秒 | 92 |
| 夜班厨房12人、2岗位 | 12/12、12/12 | 4/4按时核验 | completed | 306秒 | 95 |

两场均保存档案。充电棚7人暴露扣8分；厨房1人暴露扣2分，全员272秒到场相对冻结参考230秒扣3分。及时报警回执通过。成绩说明当前操作顺序与模型结果，不代表首次用户均可取得相同成绩。

厨房147秒观察窗：决策时预估为10人到场、1人暴露、51人秒排队；实际为10人、1人、56人秒，原排队误差+5人秒。87秒取得已受理回执后的更新预报为10人、1人、56人秒，三项差值为0。两张表均保留；该窗口一致不能证明全程或真实火场预测精确。

## 复现与证据

在后端目录运行：

```powershell
.venv/Scripts/python.exe -m pytest tests -q -p no:cacheprovider
.venv/Scripts/python.exe -m pytest tests/test_connection_security.py tests/test_account.py -q -p no:cacheprovider
.venv/Scripts/python.exe -m pytest tests/test_knowledge_quality.py tests/test_knowledge.py tests/test_knowledge_applicability.py tests/test_knowledge_long_documents.py tests/test_agent_knowledge.py tests/test_retrieval_evaluation.py -q -p no:cacheprovider
.venv/Scripts/python.exe -m pytest tests/test_scene_assistant.py tests/test_assistant_stream.py tests/test_knowledge_experience.py tests/test_agent_tool_planning.py tests/test_local_semantic.py -q -p no:cacheprovider
.venv/Scripts/python.exe -m app.evaluation.knowledge --mode compare --cases evaluation/knowledge_cases.json evaluation/semantic_cases.json --output ../output/retrieval-comparison.json
```

前端运行`npm test`、`npm run build`。端到端脚本使用已安装的Playwright和Edge，环境变量`QA_BASE_URL`、`QA_API_URL`、`QA_PASSWORD`必须指向独立验收服务；本地验收模型/语音关闭。不要对生产数据库执行创建、编辑或结束演练的脚本。

日志与可复查文件在Git忽略目录：

- `output/full-acceptance-backend.txt`、`full-acceptance-frontend.txt`、`full-acceptance-build.txt`。
- `output/full-acceptance/runtime/`、`visual/`和`rag-final/`保留各脚本原始日志与结果；初轮失败记录没有覆盖。
- `output/full-acceptance/exercises/results.json`保留两个案例的分数、证据、任务动作和请求耗时。
- `output/full-acceptance/retrieval-comparison.json`、`retrieval-comparison-fixed.json`保留同语料/题集哈希、检索版本和逐题结果。
- `output/playwright/`中的`training-journey`、`participant-context`、`semantic-forecast`、`community-management`、`history-export`、`current-service`等目录保留截图。

## 尚未证明的范围

外部付费服务本次未重新验证；真人语音质量、真实社区首次使用、1000人低配设备流畅性、长时间多人高并发和现实火场校准未在本轮执行。新增责任任意分工、完整住宅空间、结构化整改闭环仍遵循原升级边界，不能因本轮回归通过称为已实现。自定义地图仍需通过发布几何检查；本轮模型样本不能证明所有资产与所有组合都无穿模。
