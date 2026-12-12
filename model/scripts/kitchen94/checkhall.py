# Spatial separation tests in world space
import bpy as b
from pathlib import Path
source=(Path(__file__).parent/'gapcheck.py').read_text('utf-8-sig')
exec(source[:source.index("flush=True)")+11])
sets=[subtree(t) for t in ('砖红开衫','旧格衬衣','蓝工作服')]
check("garments",combinations(sets,2))
check("clothing vs wall and furnishing",product(sets,[stems(objects,'过道','侧桌','盆','托架座','横托','斜撑','窗台','小柜')]))
check("doors vs wall switch",product([subtree('通廊门扇'),subtree('入户门扇')],[stems(objects,'墙段','踢脚','电灯开关','电键','线','卡')]))
check("door latch",product([subtree('入户门扇')],[stems(objects,'锁扣片','厚樘子板','止口')]))
for s in sets:
    a=next(i for i in s if i.name.startswith('连肩棉衣'))
    hits=tree(a).overlap(tree(a))
    d=a.evaluated_get(dg).data
    hit=[(i,j) for i,j in hits if i<j and not set(d.loop_triangles[i].vertices)&set(d.loop_triangles[j].vertices)]
    print("SELF",a.name,len(hit),hit[:3])
    check("shoulder wire", [([a],stems(s,'包胶衣撑'))])
