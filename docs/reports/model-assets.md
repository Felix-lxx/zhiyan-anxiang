# 三维资源与许可

浏览器直接读取 [frontend/public/assets](../../frontend/public/assets)。制作和导出模型时，先按[源模型说明](../../model/README.md)获取 Git LFS 中的工程，再查阅[导出与预览](../../frontend/tools/blender.md)。

| 资源 | 来源和使用说明 |
| --- | --- |
| 小区、住宅与道路 | [社区引用清单](../../model/引用模型_来源清单.md) · [地表纹理](../../frontend/public/assets/surfaces/SOURCES.md) · [扫描模型和许可](../../frontend/public/assets/community-real/SOURCES.md) |
| 厨房及居民 | [厨房工程导出](../../frontend/tools/blender.md) · [居民和机器人](../../frontend/public/assets/actors/SOURCES.md) |
| 消防车和其他车辆 | [云梯消防车](../../model/消防车/使用说明.md) · [模型来源与许可](../../model/消防车/引用模型/来源与许可.md) · [Kenney Car Kit](../../frontend/public/assets/kenney-car-kit/SOURCE.md) |
| 封路和突发事件 | [险情模型与重建流程](../../model/scripts/incidents/README.md) |
| 界面插画、转台与背景 | [页面素材来源](../../frontend/public/assets/entry-sources.md) |

社区中的木凳、灌木和地面材质按场景空间放置，避让通道、楼门、火点和集合点。厨房布局与火点位置由场次数据确定，渲染层只负责显示。用 [社区资源脚本](../../scripts/fetch-community-assets.py) 更新扫描素材时保留逐文件来源和校验记录。

## 检查模型

在 `frontend` 目录运行 `npm test`，检查模型组成、几何范围和通行净空。启动前端并配置 Playwright 后，可以运行 `node tests/kitchen-scene.e2e.mjs` 和 `node tools/inspect-clearance.mjs` 检查不同视角。

[厨房全景](../images/kitchen-workbench.jpg) · [首层出口](../images/kitchen-exit.jpg) · [西户](../images/kitchen-west.jpg) · [东户](../images/kitchen-east.jpg) · [居民视角](../images/kitchen-first-person.jpg)
