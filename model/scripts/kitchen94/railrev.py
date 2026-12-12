from pathlib import Path
def rd(n):return Path(n+'.py').read_text(encoding='utf-8-sig')
def wr(n,s):Path(n+'.py').write_text(s,encoding='utf-8')
s=rd('ware').replace("right,(2.279,-.091,1.54)","right,(2.32,-.101,1.553)").replace('-.326,0,0),(.326','-.376,0,0),(.376').replace('x=.307*s','x=.36*s').replace('.324*s,0,0','.376*s,0,0').replace('x,.058,0','x,.0685,0').replace('(x,.054,0)','(x,.064,0)').replace('x,.051,z','x,.062,z')
i=s.index('   (-.261,-.002');j=s.index('    g.rotation_euler.y=slant',i)
s=s[:i]+'''   (-.329,-.002,-.41,.014,.34,.055,'朱漆','漏勺'),(-.143,.006,.098,-.016,.276,.043,'木柄','锅铲'),
   (.022,-.005,-.21,-.007,.321,.046,'胶木','汤勺'),(.171,.002,-.46,.013,.252,.038,'黄铜','小汤匙'),(.328,.001,.143,.023,.305,.042,'红木','宽铲')]):
    # A separate true S-bend over the rail. Tool eye lies within the lower crook.
    hz=.019+.002*cos(2.11*j);radius=.0162
    curve=[(x,.01091,-.009)]+[(x,.01091*cos(i*pi/24),.01091*sin(i*pi/24)) for i in range(25)]
    curve+=[(x,-.01091-radius+radius*cos(i*pi/32),-hz-radius*sin(i*pi/32)) for i in range(33)]+[(x,-.01091-2*radius,-hz+.004)]
    line(rail,'钢挂钩',curve,.00268,'旧铁',16)
    g=group(name,rail,(x,-.01091-radius,-hz-radius+.00522-.013),theta)
''' +s[j:]
s=s.replace("prof=[(.009,-.001)]+[(rad*i/18,depth*(1-sqrt(max(0,1-(i/18)**2*.985)))) for i in range(4,19)]","prof=[(.006 if not j else .0019,0)]+[(rad*i/24,depth*(1-sqrt(max(0,1-(i/24)**2*.985)))) for i in range(4 if not j else 2,25)]").replace("collar(hd,prof[15][1]","collar(hd,max(q[1] for q in prof)")
s=s.replace("rod(g,(0,0,-.155),(0,.002,hh*-.92),.0048,'钢','勺颈',20)","stemend=-h+rad+.023 if j in (0,2,3) else -h+.051\n    rod(g,(0,0,-.155),(0,.002,stemend),.0048,'钢','勺颈',20)")
s=s.replace("tubing(g,'勺背柄',[(0,.001,-hh*.905),(0,.002,-hh*.976),(0,.009,-h+rad*.74),(0,.01,-h+rad*.56)],.00445,'钢')","""tubing(g,'勺背柄',[(0,.002,stemend+.002),(0,.008,-h+rad+.012),(0,.014,-h+rad*.938),(0,.015,-h+rad*.71),(0,.010,-h+rad*.48)],.00412,'钢')
        for flag in (-1,1):
            cy(g,'接柄铆点',(.003*flag,.0134,-h+.569*rad),.00191,.0033,'锡箔',12,(Q,0,0))""")
wr('ware',s)
wr('run',rd('run').replace("'orchard','view'","'orchard','masonry','view'"))
s=rd('view')+"""
oblique=cam('14 • 漏勺与铲',(.854,-3.194,1.332),(1.549,-2.188,1.305),56)
straight=cam('15 • 挂具正面',(.626,-2.282,1.333),(1.559,-2.304,1.322),39)
if 'hooks' in sys.argv:
    for n,c in [('挂具斜看',oblique),('挂具正面',straight),('灶墙与挂具',spot)]:
        preview(n,c,820,8)
    S.camera=main
"""
wr('view',s)
wr('audit',rd('audit').replace("len(report['cameras'])==13","len(report['cameras'])==15"))
wr('finish',rd('finish').replace("13 六月挂历。","13 六月挂历、14 漏勺与铲斜视、15 挂具正视。"))
