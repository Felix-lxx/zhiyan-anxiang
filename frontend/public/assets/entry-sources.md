# 页面素材来源

- `community-stage-current.png` 来自项目的社区三维场景截图。
- `atlas-community-night.png`、`atlas-patrol.png`、厨房封面和操作步骤配图由 ImageGen 生成。`exhibits/responder.webp`、`drawing-table.webp` 和 `identity.webp` 用于参演登录、地图布置和账号页面。这些图片只用于界面展示。
- 场景选择器的充电棚、住宅厨房、巡逻车来自项目模型和 Blender 渲染。用 [render-case-icons.py](../../tools/render-case-icons.py) 生成三组转台帧，随后运行 `node frontend/tools/render-exhibits.mjs --icons` 打包为 WebP。渲染需要 Blender，打包需要 Playwright 和 Chromium。
- 功能画布的模型及视角定义见 [exhibits](../../src/three/exhibits)。静态封面生成见 [render-exhibits.mjs](../../tools/render-exhibits.mjs)。背景图案存放在 [patterns](patterns/)。

三维场景使用的第三方资源分别保留[人物与机器人来源](actors/SOURCES.md)、[车辆许可](kenney-car-kit/SOURCE.md)、[扫描模型许可](community-real/SOURCES.md)和[地表材质来源](surfaces/SOURCES.md)。
