# 启动、配置与升级

## 本地开发

依赖 Python 3.11+、Node.js 22 和 npm。从仓库根目录复制 `.env.example` 为本地 `.env`，保留已有配置时不要覆盖。后端示例：

```powershell
Set-Location backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

另开终端：

```powershell
Set-Location frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

访问 `http://127.0.0.1:5173`；健康检查为 `http://127.0.0.1:8000/api/v1/health`，接口说明为 `/docs`。开发账号取本地配置的 `BOOTSTRAP_ADMIN_USERNAME`、`BOOTSTRAP_ADMIN_PASSWORD`。

本机 MySQL 需要一个已创建的数据库。使用 InnoDB、`utf8mb4` 与 `utf8mb4_0900_bin`，将 `MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_DATABASE`、`MYSQL_USER` 和 `MYSQL_PASSWORD` 写入 Git 忽略的根目录 `.env`。后端以 UTC 和 READ COMMITTED 运行，保留时间戳微秒和地图坐标精度。`DATABASE_URL` 显式设置后优先，可用 `sqlite+pysqlite:///./zhiyan-local.db` 启动 SQLite 开发库。［[SQLAlchemy MySQL 方言](https://docs.sqlalchemy.org/en/20/dialects/mysql.html)］

## Compose

安装 Docker Compose 后，在根目录运行 `docker compose up --build`。前端容器通过相对 `/api/v1` 代理到后端，数据库使用独立的 MySQL 8.4 容器和 `mysql-data` 卷。宿主机默认通过 `127.0.0.1:3307` 访问数据库，容器内后端通过 `db:3306` 访问。助手、语音和 Embedding 的后端设置由 Compose 显式传入。生产构建时的 `VITE_API_BASE_URL` 决定浏览器接口地址。

默认镜像只安装基础依赖，Compose当前转发的是远程Embedding地址、模型及密钥；本机已准备的BGE缓存与索引不会自动进入容器。使用本地中文语义检索时，按[知识指南](../guides/knowledge-and-agent.md)安装`requirements-semantic.txt`，在目标运行环境显式准备模型，设置`KNOWLEDGE_EMBEDDING_PROVIDER=local`与持久化缓存目录，再重建已发布资料索引。自建镜像需同时配置该依赖、缓存挂载及对应环境变量；原始Compose不作为本地ONNX容器验收通过的证据。迁移Windows缓存到Linux时应重新运行准备命令，生成目标平台路径清单。

## 配置责任

| 配置 | 作用 |
| --- | --- |
| `DATABASE_URL` | 显式连接串，优先于 `MYSQL_*` |
| `MYSQL_*` | 本机 MySQL 连接。Compose 的应用账号和容器管理员使用 `MYSQL_APP_USER`、`MYSQL_APP_PASSWORD` 和 `MYSQL_ROOT_PASSWORD` |
| `APP_ENV`、`JWT_SECRET`、初始管理员密码 | 环境与认证；非开发环境拒绝默认或不合要求的值 |
| `CORS_ORIGINS` | 明确允许的前端地址；生产需 HTTPS，不能使用通配地址 |
| `ACCESS_TOKEN_EXPIRE_MINUTES`、`REFRESH_TOKEN_EXPIRE_DAYS` | 访问及刷新会话有效期 |
| `PARTICIPANT_INVITE_HOURS` | 参演邀请码有效期 |
| `ASSISTANT_MODEL`、`ASSISTANT_DEEP_MODEL` | 普通和深度模型标识，服务端按请求选择，授权后调用 |
| `SPEECH_*`、`KNOWLEDGE_EMBEDDING_*` | 独立外部能力，未配置时仍可文字输入与关键词检索 |

手机参演要求可访问的地址与 CORS；麦克风需要可信 HTTPS 或本机地址。局域网 HTTP 能打开页面不代表可以录音。具体接入见 [助手](../guides/assistant.md)、[语音](../guides/speech.md) 和 [知识库](../guides/knowledge-and-agent.md)。

## 升级与回滚

从 SQLite 切到 MySQL 时，暂停旧进程写入，使用 SQLite 备份工具生成一致的只读备份，再在 MySQL 创建空目标库。在 `backend` 运行预检和迁移：

```powershell
.venv/Scripts/python.exe -m app.maintenance.copy_sqlite_to_mysql <SQLite备份文件>
.venv/Scripts/python.exe -m app.maintenance.copy_sqlite_to_mysql <SQLite备份文件> --apply --evidence ../output/mysql-migration.json
```

迁移按外键顺序复制并在同一事务比较业务字段，包括事件与快照。再次运行会核对已经匹配的数据。MySQL 的条件唯一约束使用可空生成列，允许同一资料保留多份草稿及历史版本。切换后核对登录、回放、问答及导出。若要切回旧库，先停止写入并备份迁移后的增量，再将 `DATABASE_URL` 指向原库。［[MySQL 生成列与索引](https://dev.mysql.com/doc/refman/8.4/en/create-index.html)］

1. 备份数据库及本地 `.env`，停止旧进程或安排维护窗口。
2. 安装当前后端依赖、前端 `npm ci` 和 `npm run build`，再启动后端。
3. `initialize_schema()` 创建新增表并运行幂等字段/索引迁移；确认健康检查的数据库状态正常。
4. 当前刷新恢复迁移 `20261110_refresh_retry` 为 `auth_sessions` 添加两个可空字段：`previous_refresh_hash`、`previous_refresh_until`。旧会话可继续使用；短时重试不延长会话绝对期限。
   社区训练升级增加 `20261113_task_kind`，为 `decision_tasks` 添加可空 `kind`。旧任务通过兼容读取，保存可编辑草稿时固定语义；回滚应用可保留该可空列，不需要删除任务或冻结事件。
5. 既有场次、成绩和已发布引用保持原样。档案补建由组织者显式执行，不后台重算历史。
6. 回滚旧应用时可保留新增可空字段。回退到不识别压缩快照的旧版前，按 [维护说明](maintenance.md) 恢复旧 JSON 编码。
7. 社区契约v6、环境v2、责任作业v2和引擎修订15分别保存在新世界、事件或派生缓存中；回滚到不识别新社区事件的旧应用时，同步恢复该版本数据库备份，不在旧引擎上继续运行新契约场次。
8. 本次目标确认、任务草案及执行预报扩展保存到既有JSON和计划记录，无新增DDL。旧候选与历史误差不回填，原批准范围仍需重新校验；本地向量模型文件、运行库或处理算法变化后重建索引，不借用旧模型身份。

`.env`、数据库、日志、缓存和构建产物不提交。第三方模型许可随运行资产保留。生产备份与 PostgreSQL 多进程部署需在具体环境验证，当前验证记录见 [验收报告](../reports/current-release.md)。
