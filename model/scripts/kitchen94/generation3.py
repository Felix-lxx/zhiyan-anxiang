from pathlib import Path
def get(n):return Path(n+'.py').read_text(encoding='utf-8-sig')
def put(n,s):Path(n+'.py').write_text(s,encoding='utf8')
put('ware',get('ware').replace('-.329,-.002,-.41,.014','-.329,-.002,.076,.014'))
put('view',get('view').replace("(.854,-3.194,1.332),(1.549,-2.188,1.305),56","(.805,-3.215,1.352),(1.55,-2.237,1.345),52"))
put('ceramic',get('ceramic').replace('range(12550)','range(10540)').replace('dots*.628','dots*.59').replace("*.369(","*.369(").replace('Z=rand(1.531,1.611)','Z=rand(1.579,1.613)').replace("0,0,360,.69,-1","0,0,360,.53,-1").replace('lip*(.443','lip*(.39').replace('tear*.77','tear*.64'))
put('gapcheck',get('gapcheck').replace('round(min(x),2),round(max(x),2)','round(float(min(x)),2),round(float(max(x)),2)'))
put('show_final',get('show_final').replace(' / "厨房火灾"',' / "厨房火灾" / "终版验收"').replace('details = ("日常全景"','details = ("挂具斜看","挂具正面","袋底检查","日常全景"'))
put('render',get('render').replace("pic=src.parents[2]/'images'/'厨房火灾'", """pic=src.parents[2]/'images'/'厨房火灾'/'终版验收'
pic.mkdir(parents=True,exist_ok=True)
(pic/'sequence').mkdir(exist_ok=True)""") + """
if 'inspect' in sys.argv:
    frame('起火全景','01',1440,16,1)
    frame('锅灶近景','02',1120,14,76)
    for c in b.data.collections:
        if c.name.startswith(('08','09')):c.hide_render=True
    frame('灶墙无烟','05',976,11,1)
    frame('日常全景','01',1216,12,1)
    frame('壶与饭锅','07',900,10,1)
    frame('柜脚毛巾','11',976,12,1)
    frame('调料特写','06',912,10,1)
if 'rail' in sys.argv:
    for c in b.data.collections:
        if c.name.startswith(('08','09')):c.hide_render=True
    frame('挂具斜看','14',1056,16,1)
    frame('挂具正面','15',1056,15,1)
""")
put('encode',get('encode').replace("/'厨房火灾'","/'厨房火灾'/'终版验收'"))
put('audit',get('audit').replace("'厨房火灾'/'GLB重导.png'","'厨房火灾'/'终版验收'/'GLB重导.png'"))
