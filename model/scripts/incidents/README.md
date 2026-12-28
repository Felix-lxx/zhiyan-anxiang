# 自定义演练建模清单

所有尺寸以米为单位，Blender 原点为地面中心。前端沿道路切线或按建筑占地旋转及缩放。原有住宅、树木、车辆、充电棚和室内场景继续使用原项目资产。所有新资产独立生成。

| 缺口 | 制作内容 | 运行时用途 |
| --- | --- | --- |
| 楼体坍塌 | 原住宅的外墙、门窗洞口、屋顶、空调及有厚度的楼板，使用 Blender 刚体碰撞预计算 | block1、block2、block4、block5 对应的 -fall.glb 复用原楼材质，按演练时间播放。动画加载失败时使用 collapse.glb 静态残骸 |
| 道路烧断 | 不规则破损沥青、焦黑裂隙、翻起的边缘、碎石和弯折护栏 | burnout.glb，朝向匹配受损道路 |
| 电线烧断 | 有锥度的水泥电杆、抱箍横担、瓷瓶、断垂缆线和露铜端头 | power.glb，短时火花与断电反馈 |
| 路段封闭 | 可折叠支架、带反光斜纹的横板、配重底座和螺栓 | barricade.glb，封路时横放，解封时撤走 |
| 明火、浓烟 | 透明的实拍风格火焰与烟团素材 | fire.png、smoke.png，用于体积火焰、浮升烟羽和扬尘 |
| 工具配图 | 老人肖像、火焰和折叠路障近景 | elder.png、fire.png、barricade.png |

材质来自项目原有的 [地表纹理库](../../../frontend/public/assets/surfaces/SOURCES.md)。源文件单独保存到 model/incidents，预览保存到 model/images/incidents，浏览器资产放在 frontend/public/assets/incidents。禁止覆盖原始楼宇及车辆工程。

## 重建

在项目根目录执行 `blender --background --factory-startup --python-exit-code 1 --python model/scripts/incidents/build.py -- --render --verify`。使用固定种子。只更新某一项时增加 `--only collapse`、`--only burnout`、`--only power` 或 `--only barricade`。导出后重置空场景，单独导入并校验网格、尺寸、材质和贴图。预览灯光、相机和地台均不随 GLB 进入演练。

### 四种住宅的坍塌动画

在项目根目录用 `python model/scripts/incidents/bake_residences.py --blender "Blender 可执行文件的完整路径" --packer "gltfpack 可执行文件的完整路径"` 重建。只重建一种楼时追加 `--only block4`。制作环境使用 Blender 5.3.1、gltfpack 1.3、Python 3.13、NumPy、SciPy、Shapely 2.2 和已安装前端依赖的 Node.js。运行演练直接读取生成的 GLB。

脚本读取四种住宅的 Web 模型，保留门窗洞口、贴图坐标和材质名称。每个三角面的三个顶点绑定同一刚体。Blender 按每秒 60 步记录 7 秒的刚体姿态，按每秒 30 个关键帧输出，播放时按演练时钟插值。每种楼型使用固定的演示动作，影响半径由演练数据确定。模型用于演示，不用于结构安全评估。

## 纹理生成要求

明火需保留亮黄白焰心、橙色薄焰、卷曲撕裂边缘、自然透明度与无烟背景。烟团使用灰黑烟芯与自然半透明边缘。两张图都不含建筑、底座、人物、文字和图标，使用独立透明 PNG。原始输出保留在浏览器资产目录，不需要执行建模脚本重新生成。
