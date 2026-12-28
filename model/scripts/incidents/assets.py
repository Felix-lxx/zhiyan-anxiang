"""Outdoor exercise props. Right-handed, +Z up, +X along the width of the road."""
from math import pi, tau, cos, sin
from random import Random

from geometry import Shapes, material

HALF = pi/2


def rubble(s, rng, centre, size, finish):
    x, y, z = centre
    a, b, h = size
    n = rng.randrange(5, 9)
    outline = [(a*cos(tau*i/n)*rng.uniform(.58, 1), b*sin(tau*i/n)*rng.uniform(.65, 1)) for i in range(n)]
    pts = [(x+u, y+v, z) for u, v in outline]
    pts += [(x+u*.73, y+v*.72, z+h*rng.uniform(.45, 1.23)) for u, v in outline]
    f = [list(reversed(range(n))), list(range(n, n*2))]
    f += [(i, (i+1)%n, n+(i+1)%n, i+n) for i in range(n)]
    s.geometry(pts, f, finish)


def collapse():
    rng = Random(6219)
    s = Shapes('collapse')
    crete = material('Fractured concrete', (.88, .84, .79), surface='concrete_pavement', metres=3.45)
    dusty = material('Dust and fines', (.49, .435, .4), surface='concrete_pavement', metres=2.1)
    plaster = material('Damaged render', (.83, .75, .61), surface='plastered_wall_02', metres=3.65)
    brick = material('Fired clay', (.82, .74, .68), surface='brick_wall_001', metres=3)
    rust = material('Exposed rebar', (.184, .07, .032), .78, .55)
    steel = material('Bent window frame', (.113, .134, .13), .44, .69)
    pane = material('Remaining dark pane', (.028, .055, .068), .22, .43)
    s.part = 'Foundation'
    # Low debris mound, plus brick and concrete spilling outside the footprint.
    s.box((0, 0, .11), (15.3, 8.5, .22), dusty, bevel=.022)
    for i in range(230):
        x, y = rng.uniform(-8.9, 8.9), rng.uniform(-5.45, 5.45)
        interior = max(0, 1-((x/8.5)**2+(y/5.1)**2))
        r = (rng.random()*.45+.11)*(1+1.75*interior)
        rubble(s, rng, (x, y, .018), (r, r*rng.uniform(.51, 1.34), r*.78+interior*1.27), [dusty, crete, brick, dusty][i%4])
    for i in range(108):
        x, y = rng.uniform(-8.5, 8.5), rng.uniform(-5.2, 5.2)
        z = .11 + max(0, 1 - (x/8)**2-(y/5)**2)*rng.uniform(.85, 2.05)
        s.box((x, y, z), (.45, .22, .17), brick if i%3 else crete,
              (rng.uniform(-.46, .46), rng.uniform(-.4, .44), rng.uniform(-pi, pi)), 0)
    # Jagged retaining wall with exposed masonry behind the outer coating.
    def wall(length, height, n, intact):
        x0 = -length/2
        outline = [(x0, 0), (-x0, 0), (-x0, height*.43)]
        outline += [(-x0-(i+1)*length/n, height*(.43+.57*(i+1)/n)*rng.uniform(.68, 1.09)) for i in range(n)]
        s.extrude(outline, -.125, .125, brick, angles=(HALF, 0, 0))
        s.extrude([(u, v*.84) for u, v in outline], .125, .16, plaster, angles=(HALF, 0, 0))
        if intact:
            s.box((-.5, -.17, 1.68), (1.72, .042, 1.94), pane)
            for x in [-1.38, -.64, .38]:
                s.box((x, -.205, 1.69), (.064, .075, 2.05), steel)
            for z in [.695, 2.2, 2.68]:
                s.box((-.5, -.205, z), (1.84, .075, .07), steel)
            s.box((-.5, -.22, .65), (2.07, .38, .12), crete)
    s.part = 'Wall-ends'
    s.frame((-4.72, 3.88, .1), (.167, -.037, .01))
    wall(5.88, 6.17, 25, True)
    s.frame((-7.51, 1.47, .13), (-.06, .08, -HALF))
    wall(5.4, 5.73, 20, True)
    s.frame((5.68, -3.82, .05), (-.31, .04, pi+.21))
    wall(4.35, 2.66, 19, False)
    s.frame((6.97, .31, .08), (.34, .1, HALF))
    wall(5.68, 3.2, 20, False)
    s.frame()
    # Broken-off columns and bent rebar cages.
    for x, y, height in [(-7.41,-2.6,2.32),(-7.35,3.64,5.47),(-1.9,3.68,3.51),(5.87,3.39,2.8),(7,-3.41,1.7)]:
        s.box((x, y, height/2), (.46, .46, height), crete, bevel=.026)
        for dx in [-.16, .16]:
            for dy in [-.16, .16]:
                a, b = x+dx, y+dy
                s.wire([(a,b,height-.06),(a,b,height+.29),(a+dx*1.5,b+dy*.6,height+.62),
                        (a+dx*3,b+dy*2,height+rng.uniform(.76,1.18))], .025, rust)
        for i in (0, 1):
            s.wire([(x+a,y+b,height+.07+i*.17) for a,b in [(-.19,-.19),(.19,-.19),(.19,.19),(-.19,.19),(-.19,-.19)]], .016, rust)
    layers = [
        ((-2.8, -1.79, 1.12), (.164,-.123,-.06), 8.49, 4.38),
        ((3.44, 1.17, 1.39), (-.25,.194,-.126), 7.66, 5.22),
        ((-3.3, 1.37, 2.31), (.13,.238,.17), 7.18, 4.82),
        ((3.11, -1.76, 1.8), (.346,.135,-.28), 7.28, 4.17),
        ((-.21, .5, 2.86), (-.15,.33,.016), 7.92, 3.67),
        ((-4.77, .79, 3.17), (.626,-.117,-.45), 4.64, 3.9),
        ((2.4, 1.34, 3.11), (-.42,.45,-.33), 5.2, 3.28),
    ]
    for i, (c, angles, length, depth) in enumerate(layers):
        s.part = f'Plate-{i}'
        s.frame(c, angles)
        a, b = length/2, depth/2
        out = [(-a,-b),(a-.53,-b)]
        out += [(a-rng.uniform(0,.73), -b+(k+1)*depth/16) for k in range(16)]
        out += [(-a+.22,b),(-a,b-.36)]
        out += [(-a+rng.uniform(0,.45), b-.36-(k+1)*(depth-.56)/13) for k in range(13)]
        s.extrude(out, -.165, .165, crete, bevel=.016)
        # Edge beams, shear breaks, curled reinforcement and residual rubble.
        s.box((-.25, -b+.25, -.235), (length-1.1, .335, .29), dusty)
        if i in (2,4,6):
            s.box((-.25, b-.34, .375), (length-1.3, .23, .42), plaster, bevel=.018)
        for k in range(9):
            base = -b+.32+k*(depth-.64)/8
            extent = rng.uniform(.16,.73)
            s.wire([(a-.79,base,0),(a-.12,base,.025),(a+.11,base,.043),
                    (a+extent,base+rng.uniform(-.18,.18),rng.uniform(-.53,.35))],.024,rust)
        for _ in range(24):
            x, y = rng.uniform(-a+.81,a-.83), rng.uniform(-b+.26,b-.21)
            r = rng.uniform(.11,.39)
            rubble(s,rng,(x,y,.15),(r*1.36,r*.88,r*.89),brick if rng.random()<.2 else dusty)
    s.frame()
    return s.finish()

def power():
    s = Shapes('power')
    concrete = material('Spun concrete', (.7,.69,.66), surface='concrete_pavement', metres=3.6)
    steel = material('Pole rings', (.198,.22,.214), .53,.8)
    black = material('Charred sheath', (.017,.019,.023), .77)
    ceramic = material('Glazed ceramic', (.59,.64,.6), .29,.03)
    copper = material('Fractured copper', (.54,.2,.056), .37,.85)
    caution = material('Weathered marker', (.86,.46,.055), .68)
    s.frame((0,0,0),(.027,-.093,0))
    s.bar((0,0,-.02),(0,0,6.31),.185,concrete,.104,20)
    for i in range(6):
        s.bar((0,0,.24+i*.135),(0,0,.376+i*.135),.189-i*.0017,caution if i%2 else black,.188-i*.0017,18)
    for i in range(6):
        z=5.43+i*.142
        s.bar((0,0,z),(0,0,z+.05),.137,steel,n=16)
    for y in [-.14,.14]:
        s.box((0,y,5.96),(2.68,.071,.114),steel,bevel=.007)
        s.box((0,y,5.53),(1.55,.061,.096),steel)
        for x in [-1,1]:
            s.bar((0,y,5.44),(x*1.05,y,5.95),.031,steel,n=6)
        for x in [-1.14,0,1.14]:
            s.bar((x,y-.054,5.95),(x,y+.054,5.95),.039,steel,n=6)
    def insulator(x,y,z):
        s.bar((x,y,z-.12),(x,y,z+.265),.036,steel)
        for i in range(3):
            a = z+.042+i*.071
            s.bar((x,y,a),(x,y,a+.06),.095-i*.006,ceramic,.054,14)
        s.bar((x,y,z+.241),(x,y,z+.287),.072,ceramic,.065,14)
    for x in [-1.12,0,1.12]:
        insulator(x,-.14,6)
    for x in [-.68,.68]:
        insulator(x,.14,5.57)
    s.box((0,-.223,2.17),(.45,.27,.58),steel,bevel=.026)
    s.box((0,-.37,2.2),(.37,.033,.46),ceramic)
    for x in [-.12,0,.12]:
        s.wire([(x,-.23,1.93),(x,-.23,1.8),(x,-.163,1.63),(x,-.167,1.01)],.019,black)
    for side in [-1,1]:
        s.wire([(side*.65,.14,5.86),(side*.42,.31,5.68),(side*.21,.33,5.14),(side*.16,.2,3.23),
                (side*.12,.18,2.8),(side*.12,-.2,2.46)],.021,black)
    s.part='Conductors'
    # Break ends trail to different lengths, the longest conductor reaches the ground.
    cables = [
        [(-1.12,-.14,6.27),(-1.16,-.62,6.18),(-1.21,-.99,5.83),(-1.24,-1.26,5.03),
         (-1.25,-1.32,3.7),(-1.27,-1.64,1.19),(-1.32,-1.81,.26),(-1.68,-2.13,.255),(-1.96,-2.16,.301)],
        [(0,-.14,6.27),(.15,-.86,6.11),(.34,-1.54,5.66),(.56,-2.04,4.82),(.71,-2.27,3.01),(.74,-2.13,2.65)],
        [(1.12,-.14,6.27),(1.14,-.68,6.19),(1.33,-.94,5.85),(1.49,-1.26,5.04),
         (1.59,-1.51,2.2),(1.57,-1.83,.31),(1.72,-1.94,.06),(2.08,-2.11,.06)],
        [(-1.12,-.14,6.27),(-1.18,.62,6.19),(-1.43,1.03,5.81),(-1.64,1.37,4.96),(-1.73,1.4,3.73)],
        [(1.12,-.14,6.27),(1.15,.71,6.08),(1.07,1.51,5.56),(.67,1.69,4.37),(.58,1.84,2.66)]]
    for path in cables:
        for _ in range(2):
            path = [path[0]] + [tuple((1-t)*a+t*b for a,b in zip(u,v)) for u,v in zip(path,path[1:]) for t in (.25,.75)] + [path[-1]]
        s.wire(path,.029,black)
        x,y,z = path[-1]
        direction = 1 if x>0 else -1
        for i in range(5):
            s.wire([(x,y,z),(x+.044*direction,y+i*.007,z-.016),
                    (x+direction*(.12+.018*i),y+.014*i,z+.027*(i-2))],.006,copper,n=5)
    return s.finish()


def barricade():
    s = Shapes('barricade')
    polymer = material('Reflective white', (.87,.865,.82), .38,.04)
    red = material('Vermilion safety film', (.84,.065,.014), .39,.06)
    steel = material('Galvanised tube', (.25,.29,.3), .47,.7)
    foot = material('Moulded rubber', (.031,.03,.027), .82,.03)
    yellow = material('Reflector amber', (.96,.345,.009), .29,.15)
    for x in [-.973,.973]:
        for side in [-1,1]:
            s.box((x,side*.312,.061),(.42,.267,.118),foot,bevel=.024)
            s.box((x,side*.159,.526),(.079,.067,1),steel,(side*.32,0,0),.012)
            s.box((x,side*.245,.253),(.087,.084,.078),red,(side*.32,0,0))
        s.bar((x-.08,0,.995),(x+.081,0,.995),.044,steel,n=8)
        s.bar((x,0,1.01),(x,0,1.067),.066,foot)
        s.bar((x,0,1.064),(x,0,1.174),.062,yellow,.046,n=14)
    s.box((0,0,.36),(2.086,.066,.092),steel)
    s.box((0,0,.774),(2.65,.129,.334),polymer,bevel=.018)
    for side in [-1,1]:
        for k in range(9):
            x=-1.256+k*.28
            q=[(x,.621),(x+.146,.621),(x+.315,.926),(x+.17,.926)]
            s.extrude(q, .0649, .068, red, angles=(HALF,0,0),centre=(0,0 if side==1 else .133,0))
        for x in [-.97,.97]:
            s.box((x,side*.073,.776),(.069,.018,.337),steel,bevel=.005)
            for z in [.671,.882]:
                s.bar((x,side*.074,z),(x,side*.096,z),.025,steel,n=6)
    return s.finish()


def burnout():
    rng = Random(617)
    s = Shapes('burnout')
    scorch = material('Carbon deposits', (.058,.045,.04), surface='asphalt_02', metres=2.2)
    tar = material('Lifted asphalt edges', (.46,.43,.4), surface='asphalt_02', metres=1.5)
    chips = material('Exposed aggregate', (.33,.27,.22), surface='concrete_pavement', metres=1.35)
    steel = material('Oxidised guardrail', (.16,.12,.089), .7,.64)
    zinc = material('Galvanised hardware', (.285,.3,.31), .53,.77)
    # A transverse fault with a wandering centreline and two independently
    # lifted shoulders. The fissure tapers, splits and reaches both kerbs.
    fissure = material('Deep fissure',(.012,.009,.007),.97)
    def seam(x):
        return .24*sin(2.4*x)+.096*cos(6.3*x)-.11*x+.05*sin(15*x)
    columns = [-2.28] + sorted(-2.28+i*4.56/16+rng.uniform(-.08,.08) for i in range(1,16)) + [2.28]
    edges = {side:[(x,seam(x)+side*rng.uniform(.09,.27)) for x in columns] for side in (-1,1)}
    bed = [(x,seam(x)*.4-rng.uniform(.91,1.43)) for x in columns]
    bed += [(x,seam(x)*.4+rng.uniform(.87,1.38)) for x in reversed(columns)]
    s.extrude(bed,-.012,.027,scorch)
    s.extrude([(x,y-.08) for x,y in edges[-1]]+[(x,y+.08) for x,y in reversed(edges[1])],.018,.032,fissure)
    for side in (-1,1):
        last = edges[side]
        for row,dist in enumerate((.47,.8,1.23)):
            current = []
            for i,x in enumerate(columns):
                u = x+rng.uniform(-.093,.093) if 0<i<len(columns)-1 else x
                v = seam(x)*(1-dist*.59)+side*dist*rng.uniform(.85,1.24)
                current.append((u,v))
            for i in range(len(last)-1):
                # Interlocking, split faces. Leave dark joints and a few
                # eroded outer edges rather than an unbroken rectangular patch.
                if row==2 and rng.random()<.18:
                    continue
                q = [last[i],last[i+1],current[i+1],current[i]]
                chipsides = [q] if rng.random()>.42 else [q[:3],[q[0],q[2],q[3]]]
                for polygon in chipsides:
                    x,y = [sum(a)/len(a) for a in zip(*polygon)]
                    h = rng.uniform(.095,.206)*[1.12,.69,.34][row]
                    inset = rng.uniform(.88,.985)
                    s.extrude([((u-x)*inset,(v-y)*inset) for u,v in polygon],-h*.86,h*.39,
                              tar if rng.random()>.13 else chips,.003,(x,y,.022+h*.55),
                              (-side*rng.uniform(.12,.4)*(1-row*.3),rng.uniform(-.19,.19),0))
            last=current
        for k in range(5):
            x,y = rng.uniform(-1.86,1.86),side*rng.uniform(.64,.94)
            slope = rng.uniform(-.48,.48)
            pts = [(x,y,.049)]
            for i in range(10):
                x+=slope*.13+rng.uniform(-.095,.095)
                y+=side*rng.uniform(.046,.13)
                pts.append((x,y,.049))
            s.wire(pts,rng.uniform(.012,.024),fissure,n=4)
    for _ in range(198):
        x = rng.uniform(-2.24,2.24)
        y = seam(x)+rng.choice((-1,1))*rng.uniform(.1,1.38)
        d = rng.uniform(.021,.141)
        rubble(s,rng,(x,y,.02),(d,d*rng.uniform(.72,1.35),d*rng.uniform(.54,2.05)),
               chips if rng.random()<.28 else tar)
    # Bent double-wave steel strip along one verge.
    for i in [-1,1]:
        s.frame((i*2.01,0,.035),(i*.18,-i*.11,0))
        s.box((0,0,.38),(.12,.115,.81),steel)
        for z in (.11,.56,.69):
            s.bar((-.085,0,z),(.085,0,z),.03,zinc,n=6)
        s.frame()
    rail = [(1.94,-1.4,.76),(1.92,-.56,.65),(1.88,-.14,.64),(1.72,.18,.43),(1.82,.43,.31),(1.9,1.46,.17)]
    for a,b in zip(rail,rail[1:]):
        for d in [-.065,.065]:
            s.bar((a[0],a[1],a[2]+d),(b[0],b[1],b[2]+d),.068,steel,n=7)
    rail2 = [(-2.04,-1.43,.81),(-2,0,.64),(-2.12,.73,.61),(-2.22,1.28,.38)]
    s.wire(rail2,.071,steel)
    return s.finish()


ASSETS = {fn.__name__: fn for fn in (collapse, burnout, power, barricade)}
