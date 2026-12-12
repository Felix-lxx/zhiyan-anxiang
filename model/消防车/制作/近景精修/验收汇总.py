from pathlib import Path
import json,struct,math,hashlib
D=Path(__file__).resolve().parent
a,b=[json.loads((D/(f+'检查.json')).read_text(encoding='utf-8-sig')) for f in ['工程','重导']]
with (D.parents[1]/'消防车精修.glb').open('rb') as f:
 magic,ver,sz,n,typ=struct.unpack('<4sIII4s',f.read(20))
 assert magic==b'glTF' and ver==2 and typ==b'JSON'
 j=json.loads(f.read(n))
 assert sz==f.seek(0,2)
assert len(j['images'])==111 and all('bufferView' in i and 'uri' not in i for i in j['images'])
assert not any('uri' in i for i in j['buffers'])
mats={m['name']:m for m in j['materials']}
for item in json.loads((D.parents[1]/'贴图'/'近景精修'/'表面配置.json').read_text(encoding='utf8')):
 m=mats[item[0]]
 assert 'normalTexture' in m and all(k in m['pbrMetallicRoughness'] for k in ['baseColorTexture','metallicRoughnessTexture'])
for item in ('风挡','灯罩'):assert mats[item]['extensions']['KHR_materials_transmission']['transmissionFactor']>.9
for k in ('几何物件','三角面','动画节点'):assert a[k]==b[k],k
assert max(abs(x-y) for x,y in zip(a['尺寸'],b['尺寸']))<.0001
assert not any(a[k] for k in ('非流形边','异常体积','退化三角','无展开','缺图'))
assert not b['缺图'] and not b['无展开']
an=j['animations'][0]
end=max(j['accessors'][s['input']]['max'][0] for s in an['samplers'])
assert abs(end-40)<.001
head=f"""# 四轴云梯消防车交付核对

Blender {a['版本']}。重新打开工程，并在空场景导入 GLB。尺寸包含前伸吊篮及外伸后视镜，按参考比例估算。

| 项目 | 原工程 | GLB 重导 |
|---|---|---|
| 长 × 宽 × 高（米） | {' × '.join(f'{x:.4f}' for x in a['尺寸'])} | {' × '.join(f'{x:.4f}' for x in b['尺寸'])} |
| 车辆网格物件 | {a['几何物件']} | {b['几何物件']} |
| 三角面 | {a['三角面']:,} | {b['三角面']:,} |
| 动画节点 | {a['动画节点']} | {b['动画节点']} |
| 图像 | {a['贴图数']}，含环境光和地面遮蔽 | {len(j['images'])}，均内嵌 |
| 缺失贴图 | {len(a['缺图'])} | {len(b['缺图'])} |

37 组材质的底色、粗糙度与金属度、法线通道都已接入 GLB，风挡和灯罩保留物理透射。工程网格未检出非流形边、非正有向体积或退化三角面。最低点离地约 {a['最低最高点'][0][2]*1000:.3f} 毫米。未对每片法线或每个零件的连接单独认证。

## 动画

共 {end:g} 秒，60 帧每秒。原工程第 1 帧对应重导第 0 帧。比较 {len(a['采样']['1'])} 个节点的世界位置和欧拉角，各分量以五位小数记录。第 1914 帧吊篮枢轴高 {a['采样']['1914']['救援吊篮调平'][2]:.3f} 米。

抽查对象包括{'、'.join(a['采样']['1'])}。

| 工程帧 | 最大位置分量差（米） | 最大旋转分量差（弧度） |
|---|---|---|
"""
for t,obs in a['采样'].items():
 assert obs.keys()==b['采样'][t].keys() and len(obs)==9
 dif=[max(abs(v[i]-b['采样'][t][name][i]) for name,v in obs.items() for i in group) for group in (range(3),range(3,6))]
 assert max(dif)<.0001
 head+=f'| {t} | {dif[0]:.5f} | {dif[1]:.5f} |\n'
head+='\n## 选定部件的三角网格相交测试\n\n'
for key in ['前轮抽查','帘片与舱内抽查','梯架抽查']:
 head+=f"- {key}涉及第 {'、'.join(a[key])} 帧，检出 {sum(map(len,a[key].values()))} 对相交。\n"
head+="""
本次只核对上述帧中预选的轮胎与轮眉等周边件、卷帘与舱内件、梯架和吊篮与驾驶室等周边件。抽查无法覆盖所有组合、整段连续运动或手动操作的任意姿态。

GLB 仅含车辆。普通实时查看器的反射能力取决于运行环境。

## 文件指纹（SHA-256）

"""
for ext in ['blend','glb']:
 p=D.parents[1]/('消防车精修.'+ext)
 head+='- '+p.name+'  '+hashlib.sha256(p.read_bytes()).hexdigest()+'\n'
(D/'验收报告.md').write_text(head,encoding='utf-8')
print(head)
