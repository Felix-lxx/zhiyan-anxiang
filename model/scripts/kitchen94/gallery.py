from pathlib import Path
p=Path('show_final.py');s=p.read_text('utf-8-sig')
s=s.replace('            state.update(step=1, win=win, review=review, original=win.screen.as_pointer())\n            win.workspace = review', '''            sequence = []
            options = [w for w in alternatives if w!=review and w.screens and any(a.type=='VIEW_3D' for a in w.screens[0].areas)]
            for names,title,pic in [(('Modeling','建模'),'挂具验收','挂具斜看'),(('Sculpting','雕刻'),'灶墙验收','锅灶近景'),(('Animation','动画'),'菜袋验收','菜袋')]:
                if not options or not (folder/(pic+'.png')).is_file():continue
                chosen=next((w for w in options if w.name in names),options[0])
                options.remove(chosen)
                chosen.name=title
                sequence.append((chosen,pic))
            sequence.append((review,hero))
            first,picture=sequence.pop(0)
            state.update(step=1, win=win, review=first, picture=picture, sequence=sequence, original=win.screen.as_pointer())
            win.workspace = first''')
s=s.replace('str(folder / (hero + ".png")), check_existing=True','str(folder / (state["picture"] + ".png")), check_existing=True')
s=s.replace('        return None\n\n    def tick():','''        if state["sequence"]:
            nex,picture=state["sequence"].pop(0)
            state.update(step=1, review=nex, picture=picture, wait=0, original=win.screen.as_pointer())
            win.workspace=nex
            return 0.56
        return None

    def tick():''')
p.write_text(s,encoding='utf8')
