from pathlib import Path
def edit(n):return Path(n+'.py').read_text(encoding='utf-8-sig')
def save(n,s):Path(n+'.py').write_text(s,encoding='utf8')
s=edit('orchard').replace('-.047,-.309,.63,1.531,.22','-.044,-.308,.82,1.253,.39').replace('.045,-.299,-.43,-.35,-.432','.042,-.302,-.765,-.16,.59').replace('.031,-.301,.932,.463,.19','-.001,-.309,.87,1.14,.33').replace('-.011,-.24,-.71,1.375,.085','.009,-.243,1.323,-.921,.124').replace(',.024,.063,3)',',.023,.073,3)').replace("    settle('白蒜'", "    settle('土豆',-.052,-.223,-.92,-.814,.44,lambda g:tuber(g,.033,.041))\n    settle('白蒜'")
s=s.replace(".091,'cccad0'",".128,'ccc9c2'").replace('(.068,.066,.064,1)','(.085,.084,.081,1)').replace('=.196\n','=.154\n')
s=s.replace('            vs.append((cen[0]', '''            wrinkles=abs(sin(13*a+17*f+1.36*sin(5*a-31*f)+.19*cos(a*32+13*f)))**12
            rr+=.0028*wrinkles*max(0,1-1.83*f)+.00038*sin(a*60-11*f)
            vs.append((cen[0]''')
s=s.replace('    for i in [16,n//2+16]:','''    for i in [8,n//2+8]:''')
s=s.replace('    # Flat self-folded straps.', '''    # Welded lower gusset that catches the light on the side facing the entrance
    for seed in (0,1):
        ribs=[]
        for j in range(n):
            a=az[j];v=V(vs[j]);f=.5+.5*sin(2*a+.87)
            for i in range(5):
                t=i/4
                dd=.0028*t*(1+.17*sin(33*a+9*t))
                ribs.append(v+V((dd*cos(a),dd*sin(a),-t*(.0039+.003*sin(a*6+3*t)+.003*f+.001*sin(19*a+t))+.00125*seed)))
        mesh('袋底熔边',slot,ribs,grid(5,n),'封口边',thin=True,sm=True)
    for j in range(9):
        patch=[]
        for k in range(53):
            t=k/52
            idx=round((.023+j/9+.044*t+.011*cos(t*5))*n)%n
            v=V(vs[(k+1)*n+idx]);v1=V(vs[(k+1)*n+(idx+2)%n])
            outward=V((cos(az[idx]),sin(az[idx]),0))
            for q in range(5):
                patch.append(v.lerp(v1,q/4)+outward*(.00038+(.003+sin(21*t)*.0012)*sin(pi*q/4)*(1-t)))
        mesh('褶角',slot,patch,grid(5,53),'半透聚乙烯',thin=True,sm=True)
    # Flat self-folded straps.''')
save('orchard',s)
s=edit('view').replace('(-.012,-4.6,1.17),(-.012,0,1.17),25.8,-.015','(.052,-4.695,1.088),(.032,0,1.088),25.18,-.023').replace('(.396,-3.169,.714),(.992,-2.681,.309),48','(.311,-3.155,.555),(.994,-2.684,.295),49').replace('1.96),126','1.96),119').replace('2.537),24','2.537),19').replace('1.95),23','1.95),16').replace('1.93),3','1.93),6.7')
s=s.replace('if \'latest\' in sys.argv:', '''bounce=lamp('门口侧光',(.212,-3.842,1.18),6.3,(.81,.872,1),.237,(.95,-2.72,.26))
bounce.data.shape='RECTANGLE';bounce.data.size_y=1.1
groceries.data.dof.use_dof=True;groceries.data.dof.focus_distance=(V((.961,-2.684,.251))-groceries.location).length
groceries.data.dof.aperture_fstop=6.7
if 'latest' in sys.argv:''')
save('view',s)
