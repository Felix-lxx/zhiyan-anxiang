# 智演安巷

**面向老旧小区消防治理的数字孪生与智能决策平台**

在同一张社区地图上布置火情、调度车辆、接应老人和清点居民。演练结束后，教员可以沿时间轴找到每次改派和处置的依据，从关键时刻尝试另一种方案，比较两次演练的结果。

[使用指南](使用指南.md) · [联合演练实录](docs/reports/联合演练样本/E-replay.mp4) · [复盘报告样本](docs/reports/联合演练样本/ZA-2330E3F892E187B3.pdf) · [系统架构](docs/architecture/README.md) · [文档导航](docs/README.md)

![小区三维漫游中的消防车车位和环岛巡检路线](docs/images/blender-tour.jpg)

## 快速启动

已配置好本机环境时，在 Windows 上**双击仓库根目录的 [start.cmd](start.cmd)** 即可启动。启动窗口依次检查环境、连接数据库、加载工作台并打开浏览器。同一配置下重复双击会优先打开正在运行的工作台。演示期间保留窗口，结束后按 `Ctrl+C` 停止工作台。

### 首次在本机运行

1. 安装 Python 3.11 或更高版本、Node.js 22 和 npm。在仓库根目录将 [.env.example](.env.example) 复制为 `.env`。已有配置请保留。
2. 选择下面一种数据库配置，写入 `.env`。设置 `BOOTSTRAP_ADMIN_USERNAME`、`BOOTSTRAP_ADMIN_PASSWORD` 和独立的 `JWT_SECRET`，本机启动保留 `APP_ENV=development`。
3. 双击 `start.cmd`。首次启动会按需建立 Python 虚拟环境、安装后端依赖和前端依赖，下载时需要联网。其他平台可在仓库根目录运行 `python scripts/start.py`。
4. 选择「总控导演」，首次登录使用第 2 步配置的账号。已有账号继续使用原密码。登录后在左侧导航打开[使用说明](http://127.0.0.1:5173/projects?section=guide)。

| 存储方式 | 配置方法 |
| --- | --- |
| 本机 MySQL 8.4 | 启动 MySQL，创建数据库并授权应用账号。填写 `MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_DATABASE`、`MYSQL_USER` 和 `MYSQL_PASSWORD`。 |
| 本机 SQLite | 需要快速体验时，添加一行 `DATABASE_URL=sqlite+pysqlite:///./zhiyan-local.db`。 |

`DATABASE_URL` 优先于 `MYSQL_*`。**继续已有存档时，请保持原数据库配置。**

[演练工作台](http://127.0.0.1:5173/)默认使用 5173 端口，后端提供[健康检查](http://127.0.0.1:8000/api/v1/health)和[接口文档](http://127.0.0.1:8000/docs)。默认端口已占用时，以脚本打印的地址为准。

## 三种演练

| 工作台入口 | 训练重点 | 核对结果 |
| --- | --- | --- |
| 充电棚火灾 | 夜间巡检、多楼栋通知、通道受阻与消防车供水 | 车到哪里、火情是否受控、重点人员是否到场 |
| 住宅厨房火灾 | 识别起火楼层，查看烟气、厨房门和入户门，组织逐户核查与护送 | 哪些住户仍未确认、哪些处置已报告或核验 |
| 自定义巡检 | 设计小区与疏散路线，设置火点、封路、定时事件和限时任务。也可从「盲巡训练」进入隐患探测 | 是否按时发现隐患、封路后如何改派、任务有无证据 |

两个固定场景按「社区底图 → 人员与出口 → 火源与烟气 → 处置任务 → 校验与发布」准备。已有发布版本时，可从首页直接进入演练。

### 建立自己的演练存档

从「演练首页」进入「自定义巡检」。已有存档可在「继续编辑」中打开。新建时填写名称，选「沿用社区底图」或「空白地图」，再点「新建存档」。**每份存档都有独立地图**。复制底图后可以修改楼栋和路网，其他存档、社区底图及已创建的演练场次保持原样。

| 步骤 | 操作 |
| --- | --- |
| 1　社区地图 | 拖入住宅楼、充电棚、消火栓和消防站。「连放路口」连续落点并自动连路，「画道路」按住拖绘，「连接两点」依次点选已有路口。拖动路口调整走向。 |
| 2　人员与疏散 | 设置居民人数，把老人放进住宅或室外。在道路上设置出口，把集合点放在出口附近。选择全区或单栋住宅，依次点途经路口，最后点出口完成路线。 |
| 3　火情与封路 | 室外可布置堆积物起火，住宅可选楼层及电路或厨房起火，也可选择充电棚。点选道路设置初始封路。 |
| 4　任务与突发 | 指定巡检内容、检查位置及限时。将突发事件拖到地图，设置触发时间。 |
| 5　校验与发布 | 核对人数、出口、火点和任务。按提示回到对应步骤修正，点击「校验并发布」，然后「开始演练」。 |

- **保存**　拖放地图对象和修改路网会即时写入。人员、险情和任务用「保存」写入存档。布置好住宅、道路和出口后，可点击「查看三维场景」核对位置。
- **改错**　选中对象后点「删除」或按 `Delete`，也可以用「擦除」点选地图内容。当前编辑期间支持 `Ctrl+Z` 撤销、`Ctrl+Y` 重做、`Esc` 退出当前工具。
- **通行**　车辆沿路网行驶，居民经楼门和连接通道进入道路。多于两个出口时，使用最北、最南的连通出口对应两个集合区。演练中遇到封路或火情，观察绕行、等待和受阻原因。

### 从开始演练到复训

1. **读简报**　总控导演核对人员、资源与任务，确认演练目标。参演人员选择「参演处置」，使用导演分享的加入码或参演链接。
2. **看现场**　在三维和平面视图中定位火点、居民及车辆。查看可用资源和通行条件，确认处置方案后下令。
3. **跟进处置**　检查派车受理、出发、到场和作业进度。道路受阻时检查替代线路。参演人员回执到位，按任务要求报告动作并提交核验证据。
4. **结束前核对**　分别查看人员撤离、集合清点、任务核验和火情控制。居民到场后仍需清点，报告动作后仍可能需要核验。提前结束会保留未完成事项。
5. **查证和复训**　从「复盘记录」按场景、日期和状态筛选，定位失分相关事件。可从关键时刻建立分支，或调整配置后再次训练，比较处置过程和结果。

![联合演练 E 场第 34 秒的车辆、路网与任务状态](docs/reports/联合演练样本/E-workbench.png)

[联合演练样本](docs/reports/联合演练验收与修复记录.md)中的 E 场与 F 分支都得了 89 分。F 从 E 的第 592 秒分出，先装载，再复通道路，第 695 秒完成移交。比较时间轴，就能查到同分之下的处置差异。

「导出本页报表」保留当前排序，每次最多导出 20 场，支持 [PDF](docs/reports/联合演练样本/ZA-2330E3F892E187B3.pdf)、[Word](docs/reports/联合演练样本/ZA-2330E3F892E187B3.docx)、[网页](docs/reports/联合演练样本/ZA-2330E3F892E187B3.html)、[Markdown](docs/reports/联合演练样本/ZA-2330E3F892E187B3.md) 和 [JSON](docs/reports/联合演练样本/ZA-2330E3F892E187B3.json)。未结束场次只展示导出时已有的记录。

## 三维场景与资源

| 社区与车辆 | 室内与人员 |
| --- | --- |
| ![消防车云梯展开](docs/images/blender-ladder.jpg) | ![厨房火灾工作台与楼层剖面](docs/images/kitchen-workbench.jpg) |
| [路口与路缘](docs/images/director-streets.jpg) · [消防车近景](images/消防车/近景精修/实时整车.png) · [住户接应](docs/images/population-operations-1440.png) | [南巷厨房](docs/images/blender-kitchen.jpg) · [西户](docs/images/kitchen-west.jpg) · [东户](docs/images/kitchen-east.jpg) · [居民视角](docs/images/kitchen-first-person.jpg) · [首层出口](docs/images/kitchen-exit.jpg) |

打开[三维漫游](http://127.0.0.1:5173/tour)，在右下角切换「小区场景」和「厨房火灾」。点击左上角「操作说明」查看控制方式、重置视角或返回工作台。点「×」、再次点「操作说明」或按 `Esc` 收起面板。在场景中按 `Esc` 退出漫游。

浏览器直接加载随仓库交付的三维资源，日常演练无需安装 Blender。编辑或重新导出 Blender 源模型时，先安装 Git LFS，在根目录执行 `git lfs install --local` 和 `git lfs pull`。参见[源模型清单](model/README.md)、[云梯消防车](model/消防车/使用说明.md)、[事故模型](model/scripts/incidents/README.md)和[导出与核验](frontend/tools/blender.md)。第三方资源的来源、许可和适用范围见[三维资源记录](docs/reports/model-assets.md)。

## 开发与部署

后端采用 FastAPI 和 SQLAlchemy，负责演练时钟、命令受理、通行计算、证据评分及回放。前端采用 Vue 3、TypeScript 和 Three.js，通过 REST 与 WebSocket 同步场次状态。已发布配置再编辑时生成草稿，已创建场次按开场时记录的地图、参数和任务回放。

| 位置 | 用途 |
| --- | --- |
| [backend/app](backend/app) | 接口、命令事务、仿真服务及存储模型 |
| [frontend/src](frontend/src) | 页面组件、地图编辑、三维表现及实时状态 |
| [scripts](scripts) | 本机启动、仓库检查及资源维护 |
| [docs](docs/README.md) | 架构、配置、操作和验收记录 |

### 本机检查

完成快速启动的依赖安装后，在仓库根目录打开 Windows PowerShell 运行以下检查。

```powershell
python scripts/check_repository.py
.\start.cmd --smoke --no-open --no-models
Push-Location backend
.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider
Pop-Location
Push-Location frontend
npm.cmd test
npm.cmd run build
Pop-Location
```

浏览器联测另需 Playwright 和 Chromium。`frontend` 下的 `npm run test:e2e:workshop` 会在指定服务中创建验收社区、存档和演练记录。运行前配置 `QA_USER`、`QA_PASSWORD`，使用非默认端口时还需指定 `QA_BASE_URL` 和 `QA_API_URL`。详见[五步编辑与演练联测](frontend/tests/map-workshop.e2e.mjs)。

### 部署和扩展

- **多人接入**　本机脚本只监听 `127.0.0.1`。使用其他设备参演时，需要让设备能访问前后端服务。Compose 使用 MySQL 8.4 和前端代理，填写 `MYSQL_APP_PASSWORD`、`MYSQL_ROOT_PASSWORD` 后可运行 `docker compose up --build`。共享环境的 HTTPS、账号、密钥、备份和回滚见[部署与升级](docs/operations/deployment.md)。
- **可选服务**　基础演练与事件评分可离线使用。按需配置[助手与模型](docs/guides/assistant.md)、[知识检索](docs/guides/knowledge-and-agent.md)或[语音输入](docs/guides/speech.md)。方案需人工确认，专业分析取决于深度模型配置。
- **中文报表**　Linux 可安装 `fonts-wqy-zenhei`，也可通过 `REPORT_FONT_PATH` 指定支持中文的 TrueType 字体。升级时沿用原数据库配置，按依赖清单更新后端并在前端执行 `npm ci`。

## 延伸阅读

- **项目与验收**　[项目特色介绍](项目特色介绍.md) · [联合演练手册](docs/guides/联合演练使用手册.md) · [自定义演练验收清单](docs/guides/自定义演练-操作与验收清单.md) · [历史交付记录](docs/reports/current-release.md) · [功能验收与边界](docs/reports/functional-acceptance.md)
- **界面与训练**　[场景准备](docs/images/scene-preparation-steps.png) · [人员配置](docs/images/population-preparation-1440.png) · [个人中心](docs/images/account-work-profile.png) · [知识与预案](docs/images/knowledge-topic-menu.png) · [社区夜班](docs/guides/community-training.md) · [训练档案](docs/guides/training-records.md)
- **工程与维护**　[架构与模块职责](docs/architecture/README.md) · [场景与仿真](docs/guides/scenarios-and-simulation.md) · [维护说明](docs/operations/maintenance.md) · [贡献指南](CONTRIBUTING.md)

本项目供消防教学、情景推演和复盘训练使用。火情、烟气与人员移动由训练模型计算，结果不应用于真实火场预测或现场指挥。
