# 智演安巷

面向老旧小区的消防演练平台。在社区地图上布置火情、安排疏散与接应，邀请参演人员通过手机回执，再从时间轴回看每次处置和关键决策。

[使用指南](使用指南.md) · [图解手册](docs/guides/联合演练使用手册.md) · [功能介绍](项目特色介绍.md) · [开发与部署](docs/README.md)

![智演安巷小区三维漫游](docs/images/blender-tour.jpg)

## 启动工作台

**已有环境**　双击根目录的 [start.cmd](start.cmd)。保留启动窗口，浏览器会自动打开。结束时按 `Ctrl+C`。继续已有存档时请保留原来的 `.env` 和数据库配置。

**首次运行**

1. 安装 Python 3.11+、Node.js 22 和 npm。将 [.env.example](.env.example) 复制为 `.env`，设置 `BOOTSTRAP_ADMIN_USERNAME`、`BOOTSTRAP_ADMIN_PASSWORD` 和独立的 `JWT_SECRET`。
2. 本机体验可在 `.env` 中添加 `DATABASE_URL=sqlite+pysqlite:///./zhiyan-local.db`。使用 MySQL 8.4 时，先建库并配置 `MYSQL_*`，移除覆盖它的 `DATABASE_URL`。详见[部署说明](docs/operations/deployment.md)。
3. Windows 双击 `start.cmd`，其他平台在根目录运行 `python scripts/start.py`。首次需要联网安装依赖。若只体验基础功能，可运行 `python scripts/start.py --no-models`。
4. 打开[本机工作台](http://127.0.0.1:5173/)，选择「总控导演」并使用配置的账号登录。端口占用时以启动窗口显示的地址为准。

## 常用入口

| 任务 | 从哪里开始 |
| --- | --- |
| 充电棚或住宅厨房火灾 | 在「演练首页」选择案例，进入演练或先到「场景准备」调整配置 |
| 自定义巡检 | 新建或继续编辑存档，设置地图、人员、火情和任务，校验后发布。开演后从「现场布置」追加事件 |
| 手机参演 | 在登录页选「参演处置」，输入导演分享的加入码或参演链接 |
| 三维漫游 | 从工作台侧栏进入。`0` 跟随消防车，`T` 展收云梯。`1` 跟随巡逻车，`G` 发射探测波 |
| 继续与复盘 | 打开「复盘记录」，继续未结束的场次，或从事件时间轴查看现场、比较决策分支 |
| 查阅资料 | 打开「知识与预案」检索资料，或从「使用说明」查找操作步骤 |

[系统架构](docs/architecture/README.md) · [开发检查](CONTRIBUTING.md) · [三维源模型与许可](model/README.md) · [接口文档](http://127.0.0.1:8000/docs)
