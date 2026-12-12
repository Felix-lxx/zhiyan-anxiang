from pathlib import Path
p=Path('gapcheck.py');s=p.read_text(encoding='utf-8-sig')
i=s.index('    for a in produce:\n        # The body')
j=s.index("check('bag x produce'",i)
s=s[:i]+'''    from mathutils import Vector
    # A single nearest normal has an ambiguous sign at a sharp crease; cast three distinct rays.
    dirs=[Vector(q).normalized() for q in [(0.289,0.072,1),(-.654,.74,-.381),(.483,-.815,-.212)]]
    def inside(p,dir0):
        origin=p
        crossings=0
        for _ in range(64):
            hit=shell.ray_cast(origin,dir0,.65)[0]
            if hit is None:return crossings%2
            crossings+=1
            origin=hit+dir0*.000002
        return -1
    fails=0;cnt=0
    for a in produce:
        outside=[q for q in points(a) if sum(inside(q,d) for d in dirs)<2]
        cnt+=len(points(a));fails+=len(outside)
        if outside:print('GAP outside film',owner(a),len(outside),'verts',tuple(outside[0]))
    print('GAP film inside',cnt-fails,'of',cnt,'outside',fails)
''' +s[j:]
p.write_text(s,encoding='utf8')
