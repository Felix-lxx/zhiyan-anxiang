from pathlib import Path
p=Path('orchard.py')
s=p.read_text(encoding='utf-8-sig').replace('-.044,-.308,.82,1.253,.39','-.048,-.309,.583,1.08,.14').replace('.042,-.302,-.765,-.16,.59','.041,-.312,.484,-.26,.487').replace('-.001,-.309,.87,1.14,.33','.006,-.309,.62,1.58,.43').replace('.009,-.243,1.323,-.921,.124','.013,-.244,1.404,-.86,-.24')
s=s.replace('        g.location.z=off\n        placed.append((vs,BVHTree.FromPolygons(vs,fs)))','''        newtree=BVHTree.FromPolygons(vs,fs)
        guard=0
        while any(newtree.overlap(t) for _,t in placed):
            guard+=1
            assert guard<330
            off+=.000115
            for v in vs:v.z+=.000115
            newtree=BVHTree.FromPolygons(vs,fs)
        g.location.z=off
        placed.append((vs,newtree))''')
s=s.replace('(-.081,-.325,.105),(.062,-.214,.105),(.002,-.27,.105)','(-.061,-.309,.106),(.054,-.236,.106),(.002,-.27,.105)').replace('.041*cos(i*.49),-.27+.026*sin(i*.49)','.048*cos(i*.49),-.27+.041*sin(i*.49)')
s=s.replace('    for seed in (0,1):','    for seed in (0,):').replace('dd=.0028*t','dd=.0012*t').replace("-.003*sin(a*6+3*t)", "-.002*sin(a*6+3*t)").replace("mesh('袋底熔边',slot,ribs,grid(5,n),'封口边'", "mesh('袋底熔边',slot,ribs,grid(5,n),'半透聚乙烯'")
s=s.replace('(.011*cos(i*.4),-.202+.009*sin(i*.4),.362)','(.011*cos(i*.4),-.202+.009*sin(i*.4),.362)').replace('(.0039+.003*sin(a*6+3*t)+.003*f+.001*sin(19*a+t))','(.0021+.0015*sin(a*6+3*t)+.002*f+.00057*sin(19*a+t))')
p.write_text(s,encoding='utf8')
