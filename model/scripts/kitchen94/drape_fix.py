# Two lengths of cotton supported by a rounded rectangular rail and a steel lip.
clear_parts(*[a for a in list(D.objects) if a.type=='EMPTY' and a.name.startswith(('灶下棉巾','洗碗巾'))])
def drape(parent,loc,kind):
    g=group('灶下棉巾' if kind else '洗碗巾',parent,loc)
    nx=93;vs=[];uv=[]
    # A y,z section in real units, traversed from the inner hem to the front.
    # Path entries hold the support surface coordinates and its outward normal.
    path=[]
    if kind:
        # Half extents of rail 18.5 x 14.5 mm. Top and both 5 mm quarter rounds.
        for j in range(42):path.append((0,1-j/42,.0185,.0095,1,0))
        for j in range(13):
            a=Q*j/12
            path.append((1,0,.0135+.005*cos(a),.0095+.005*sin(a),cos(a),sin(a)))
        for j in range(1,16):path.append((1,0,.0135-.027*j/16,.0145,0,1))
        cy0,cz0,be=-.0135,.0095,.005
        inside=.244;outside=.293;around=.027+pi*.0057
    else:
        # Sheet rests on the sink. Turn down around its 1 mm rolled lip.
        cy0,cz0,be=-.008,.008,.001
        for j in range(28):path.append((0,1-j/28,cy0,.009,0,1))
        inside=.110;outside=.312;around=Q*.0017
    for j in range(13):
        a=Q*j/12
        path.append((1,0,cy0-be*sin(a),cz0+be*cos(a),-sin(a),cos(a)))
    for j in range(1,65):path.append((2,j/64,cy0-be,cz0,-1,0))
    # Keep the weave at an even scale over curved and flat parts of the path.
    length=inside+outside+around
    vlen=0
    for j,(part,d,y0,z0,ny,nz) in enumerate(path):
        if part==0:vlen=inside*(1-d)
        elif j and path[j-1][0]==0:vlen=inside
        elif part==1:vlen+=hypot(y0-path[j-1][2],z0-path[j-1][3])*(1 if abs(ny)<1e-6 and abs(path[j-1][4])<1e-6 else (be+.0007)/be)
        else:vlen=inside+around+outside*d
        for i in range(nx):
            u=i/(nx-1);q=2*u-1;side=q**8
            variant=kind*1.74
            inner=part==0
            # Unequal widths and lengthwise bends keep the lower folds staggered.
            hang=d if kind or not inner else 0
            f=hang*hang*(3-2*hang)
            width=(.148 if kind else .124)+(.044 if kind else .081)*hang+.016*d*(1-kind)*inner
            bias=(.014 if kind else -.013)*hang+(.008 if inner else -.004)*f*q
            x=q*width*.5+bias+.0039*sin(8.1*u+variant+.9*hang)+.0028*hang*sin(11*u+1.5*d)
            phase=15.9*u+variant+.94*sin(7.2*u+.3)+.23*cos(18*u)
            ripple=phase+d*(1.35*q+.86*kind)+.62*sin(3.9*d+5*u)*d+.39*inner*d
            flow=.62*cos(ripple)+.28*sin(1.72*ripple+1.3*d)+.19*sin(31*u+3.1*d+variant)
            roll=.5+.5*cos(phase+.12)
            off=.00047+.00071*roll+.00111*side
            # Keep a soft contact line on top. The doubled hem has a thicker seam.
            if inner and not kind:
                off+=d**6*.00127+d*(.0012+.0011*cos(ripple))+d**5*.005*max(0,q)**4
                y=y0+d*(inside+.011*sin(3*u-.4)+.005*q)
                z=z0+off
            else:
                amp=(.010+.0045*kind)*sin(min(1,d*2.5)*Q)**1.6
                bow=(.006+.004*kind)*hang+.008*side*hang
                offset=off+bow+amp*(.94*exp(-(d/.32)**2)+flow)+.0027*f*sin(6.6*d+5*u)
                edge=.017*sin(3.6*u+.75+variant)+(.018 if kind else -.021)*q+.005*sin(11*u+variant)+.011*max(0,-q)**4
                if inner:edge=.58*edge-.015*q+.008*sin(8*u)
                y=y0+ny*offset
                z=z0+nz*offset-(inside if inner else outside)*d-edge*d+.005*d*sin(6*d+4*u)
            vs.append((x,y,z));uv.append((u,1-vlen/length))
    mesh('重力褶边',g,vs,[f[::-1] for f in grid(nx,len(path))],'抹布'+str(kind),sm=True,uv=uv,thin=True)
    for i in (0,nx-1):line(g,'包边',vs[i::nx],.00095,'包边线',7)
    for row in (0,-1):line(g,'折缝',[vs[row*nx+i] for i in range(nx)],.00105,'包边线',7)
drape(right,(1.645,-.656,.692),1)
drape(back,(.902,-.611,.822),0)
