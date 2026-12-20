# 文档导航

文档按当前用途组织，功能与范围以代码、现行说明和最新验收为准。被替代的阶段日志通过 Git 历史查询。

| 入口 | 内容 |
| --- | --- |
| [联合演练使用手册](guides/联合演练使用手册.md) | 一键启动、巡检、方案、车辆与 AI 复盘 |
| [联合演练验收与修复记录](reports/联合演练验收与修复记录.md) | 五场实测、接运分支、报告和回归 |
| [项目 README](../README.md) | 能力、案例、实跑、启动与结构 |
| [项目特色介绍](../项目特色介绍.md) | 两类火灾案例、三维推演、智能决策、双端协同与复盘截图 |
| [操作指南](../使用指南.md) | 两个角色端的完整流程 |
| [产品定位](../PRODUCT.md) | 用户、使用场景及原则 |
| [术语](glossary.md) | 冻结世界、到场/清点、预演及证据 |

## 架构与工程

- [系统架构](architecture/README.md)与[ADR-0001](architecture/adr/0001-modular-monolith.md)：分层、命令事务、任务编排、仿真、实时与数据闭环。
- [贡献指南](../CONTRIBUTING.md)：分支、依赖方向、检查与 PR。
- [界面规范](../DESIGN.md)与[助手工作区](scene-assistant/DESIGN.md)：字号、单工作区、短屏和移动端。

## 功能

- [社区夜班训练](guides/community-training.md)：分户通知、居民画像、有限人手及两端回执。
- [场景与仿真](guides/scenarios-and-simulation.md)：火点、运动、供水与模型。
- [知识与智能体](guides/knowledge-and-agent.md)：资料、RAG、规划、工具、批准和修订。
- [助手配置](guides/assistant.md)：离线、兼容模型、Ollama 及授权。
- [语音输入](guides/speech.md)：讯飞、采集、限制及验证范围。
- [训练记录](guides/training-records.md)：档案、对话留存、经验审核和接口。

## 运维

- [部署与升级](operations/deployment.md)：本地、Compose、配置、迁移与回滚。
- [维护与仓库检查](operations/maintenance.md)：快照压缩、编码回退及交付检查。

## 最新证据

- [全功能检查与缺陷复验](reports/functional-acceptance.md)：2026-12-11后端全量与失败复验、40个端到端脚本、两案例完整实跑、页面与三维选点修复。
- [当前交付与验证](reports/current-release.md)：2026-12-11交付摘要、两案例成绩、本地语义检索与预测核对；保留12月10日流式问答专项并区分外部服务证据。
- [三维材质与资源](reports/model-assets.md)：资源来源、许可及材质落地记录。

界面以[现行设计规范](../DESIGN.md)、[助手职责](scene-assistant/DESIGN.md)及[实际运行证据](reports/current-release.md)为准。旧ImageGen图稿已由真实页面截图替代，不再随当前版本交付。

被替代的阶段验收与设计图可用`git log --all -- docs`查询；上次发布记录可用`git show ec224c3:docs/reports/current-release.md`读取。整理不重写历史，不删除运行数据库、第三方许可、历史兼容代码或有效回归测试。
