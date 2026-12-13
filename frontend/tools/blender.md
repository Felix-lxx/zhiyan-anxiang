# Blender 模型预览

在 frontend 目录运行 `npm run dev` 后访问 `/tour`。三维预览无需登录或连接演练服务。

| 地址 | 画面 |
| --- | --- |
| `/tour` | 入口鸟瞰，实时巡检，可旋转与缩放 |
| `/tour#extended`、`/tour#west-extended` | 南、西两个车位的云梯全伸，停在第 32 秒 |
| `/tour#ladder` | 从支腿展开开始连续播放 |
| `/tour#patrol`、`/tour#kitchen` | 巡检跟车、厨房烟火动画 |
| `/tour#renders` | Blender 输出的固定机位 PNG |

点“自由漫游”或按 F 进入自由视角，再按 F 回到当前预设机位。WASD 移动，Q / E 升降，Shift 加速，鼠标左键拖动转头，右键拖动平移，中键上下拖动或滚轮缩放。固定机位的餐桌、灶台也可直接访问 `/tour#table` 和 `/tour#stove`。

厨房采用“南巷厨房_1994_餐区降噪.blend”。固定机位使用 EEVEE 色彩和 glTF 几何深度，烟火实时渲染。拖动后使用实时灯光和材质，亮度和反射会有差别。导出脚本保留绿萝的 EEVEE 材质，以及红木纹和掉漆的两套 UV。掉漆颜色和遮罩通过自发光贴图和粗糙度贴图传递，在前端按 Blender 中的比例混合。

工作台沿演练地图的路网铺设路面，路缘取道路并集轮廓。贴图取自小区 GLB 的 cx-finished-street。若修改小区材质的 UV 图集布局，请同步检查 roadFinish.ts 中的取样区。

入口机位使用空场地的 Cycles 色彩图 site.png，深度由同机位的小区模型生成，车辆及其投影实时渲染。旋转或放大超过 2.2 倍时切换到整个小区的 WebGL 渲染。点“小区全景”可复位。支持大纹理的桌面端在首帧之后加载原始贴图，移动端使用压缩贴图。

小区内的两辆消防车沿用 GLB 中的伸梯行程，转台回转限制在 42°。原版动画保留所有原始关键帧。更新车位或楼栋后，需同步核对 tour.ts、render-tour.py 和 tests/three-models.test.mjs 的车位、屋檐坐标与净距。演练地图按服务端布局和状态放置单体。

## 从工程文件生成资源

脚本读取仓库的 model 和 images 目录，写入 frontend/public/assets/blender。准备 Python 3.10 以上版本、Pillow、NumPy、支持 WebP 的 gltfpack 1.3 和 Blender 5.3。gltfpack 可由 GLTFPACK 环境变量指定路径。以下命令在 frontend 目录执行。

```powershell
blender -b --disable-autoexec -P tools/export-kitchen.py
blender -b --disable-autoexec -P tools/export-kitchen.py -- --render
blender -b --disable-autoexec -P tools/export-kitchen.py -- --plates
python tools/pack-blender.py
blender -b --disable-autoexec -P tools/render-tour.py
npm test
npm run build
```

只更新单项时可用 `python tools/pack-blender.py truck originals`。重新渲染不会保存源 .blend。岗亭机位取自 images 中的验收图。厨房固定机位由 export-kitchen.py 渲染，重新导出后可单独运行 `python tools/pack-blender.py kitchen stove kitchen-maps`。渲染脚本会覆盖同名输出，调整相机时还应更新 entryProjection.ts 的正交相机参数。

导演台按户型摆放 `stove.glb` 中的独立组件。运行 `python tools/pack-blender.py stove` 时，`kitchen_lod.py` 会合并同一组件的零件，把主要底色烘焙到顶点，并保留日历、年画和布料等处的纹理。调整厨房工程的对象名后请核对 `kitchen_modules` 的分组和 `kitchenLayout.ts` 的锅心坐标。完整漫游继续读取 `kitchen.glb`。

更新 `kitchen.glb` 时，打包脚本会从墙灰、墙砖、水磨陶砖和红木材质中提取底色，生成四张最长边为 512 像素的 `drill-*.webp`。单独刷新工作台贴图时，在 `frontend` 目录运行 `python tools/pack-blender.py kitchen-finishes`，无需重新导出 Blender 工程。
