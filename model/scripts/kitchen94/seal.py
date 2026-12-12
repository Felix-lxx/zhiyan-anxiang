from pathlib import Path
p=Path('orchard.py');s=p.read_text(encoding='utf-8-sig')
s=s.replace("    settle('白蒜',.006,-.309,.62,1.58,.43,bulb)","    settle('土豆',.046,-.29,.774,.19,-.43,lambda g:tuber(g,.0298,.035))\n    settle('白蒜',-.004,-.305,.62,1.58,.43,bulb)")
i=s.index("    film=mesh(");j=s.index("    # Flat self-folded",i)
s=s[:i]+'''    # Fold both faces of the actual bag underneath the load into a pressed seam.
    # Reuse the original boundary vertices. There is no loose skirt, rim or overlapping disk.
    faces=grid(n,nz,True)
    mid=n//2
    columns=20
    patch={}
    for i in range(mid+1):
        a,b=i,(-i)%n
        v,w=V(vs[a]),V(vs[b])
        for j in range(columns+1):
            if a==b or j==0:
                patch[i,j]=a
            elif j==columns:
                patch[i,j]=b
            else:
                u=i/mid;t=j/columns;e=sin(pi*u)
                pos=v.lerp(w,t)
                # The heat seam is a short crease through the middle of the closed base
                pos.z-=e**.8*(.00134*sin(pi*t)+.00175*exp(-((t-.5)/.065)**2)+.00041*sin(33*u+6*t)*sin(pi*t))
                pos.y+=.00126*e*sin(11*u+1.78)*sin(t*pi)
                patch[i,j]=len(vs);vs.append(tuple(pos));uv.append((.5+.42*(1-2*u),-.086*sin(t*pi)))
    for i in range(mid):
        for j in range(columns):
            face=tuple(dict.fromkeys([patch[i+1,j],patch[i,j],patch[i,j+1],patch[i+1,j+1]]))
            faces.append(face)
    # Neck is crimped inside the knot, with all free edges folded inward.
    tip=len(vs);vs.append((0,-.202,.3652));uv.append((.5,1.014))
    for i in range(n):
        faces.append(((nz-1)*n+i,(nz-1)*n+(i+1)%n,tip))
    film=mesh('袋身',slot,vs,faces,'半透聚乙烯',uv=uv,sm=True)
    import bmesh
    bm=bmesh.new();bm.from_mesh(film.data)
    boundary=sum(e.is_boundary for e in bm.edges)
    bad=sum(not e.is_manifold or not e.is_contiguous for e in bm.edges)
    chi=len(bm.verts)-len(bm.edges)+len(bm.faces)
    print('SEAL CHECK',len(bm.verts),'points',boundary,'boundary edges',bad,'nonmanifold or inconsistent',chi,'Euler',bm.calc_volume(signed=True),'m3',flush=True)
    assert boundary==0 and bad==0 and chi==2 and bm.calc_volume(signed=True)>0
    bm.free()
    # Narrow embossed longitudinal welds stop above the folded base.
    for i in [8,n//2+8]:
        strip=[]
        for j in range(3,nz):
            x,y,z=vs[j*n+i];fade=min(1.,(j-2)*.0625)
            for k in range(4):
                f=k/3*fade
                strip.append((x+cos(az[i])*.0027*f,y+sin(az[i])*.0027*f+.0012*f*sin(18*z),z))
        mesh('封口压线',slot,strip,grid(4,nz-3),'内折',thin=True,sm=True)
''' +s[j:]
s=s.replace('(.048*cos(i*.49),-.27+.041*sin(i*.49),.10396)','(.025*cos(i*.49),-.27+.023*sin(i*.49),.10396)').replace('(-.061,-.309,.106),(.054,-.236,.106),(.002,-.27,.105)','(-.044,-.279,.1058),(.048,-.283,.1058),(.002,-.27,.105)')
p.write_text(s,encoding='utf8')
p=Path('view.py');s=p.read_text(encoding='utf-8-sig')
s+="""
if 'under' in sys.argv:
    trial=cam('封口验收',(.65,-3.015,.017),(.998,-2.664,.143),54)
    preview('袋底检查',trial,780,17);S.camera=main
"""
p.write_text(s,encoding='utf8')
