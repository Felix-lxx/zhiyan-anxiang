from pathlib import Path
p=Path('orchard.py');s=p.read_text(encoding='utf-8-sig')
s=s.replace("            vs.append((cen[0]+rr*cos(a),cen[1]+rr*sin(a),z))",'''            if j==0:
                vs.append((.052*cos(a),-.27+.038*sin(a)+.007*cos(a),z))
            else:
                vs.append((cen[0]+rr*cos(a),cen[1]+rr*sin(a),z))''').replace('(.085,.084,.081,1)','(.055,.054,.052,1)').replace("=.154\n","=.207\n")
s=s.replace('.00041*sin(33*u+6*t)*sin(pi*t)', '.00057*sin(33*u+6*t)*sin(pi*t)+.0003*sin(59*u-13*t)*sin(pi*t)')
s=s.replace("'.128,'ccc9c2'", "'.145,'ccc9c2'")
p.write_text(s,encoding='utf8')
p=Path('flame.py');s=p.read_text(encoding='utf-8-sig').replace('(.438,.438,.374),829','(.414,.418,.417),837').replace('(.0,.0,.148)','(.0,.0,.171)').replace('1.84,.728),10,4','1.84,.728),8.7,4').replace('1.3,1.39),9.6,3','1.3,1.39),8.3,3')
p.write_text(s,encoding='utf8')
p=Path('keys.py');p.write_text(p.read_text(encoding='utf-8-sig').replace('=7.5+1.25','=9.6+1.58'),encoding='utf8')
p=Path('render.py');p.write_text(p.read_text(encoding='utf-8-sig').replace("frame('椅背结','04',1000,14,1)","frame('菜袋','12',1192,48,1)\n    frame('椅背结','04',1000,14,1)").replace("        frame(n,'%02d'%i,1056,22 if i!=12 else 48,1)","        if i!=12:frame(n,'%02d'%i,976,15,1)"),encoding='utf8')
