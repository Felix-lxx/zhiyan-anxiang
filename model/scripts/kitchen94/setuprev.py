from pathlib import Path
def edit(n):return Path(n+'.py').read_text(encoding='utf-8-sig')
def save(n,s):Path(n+'.py').write_text(s,encoding='utf8')
save('lived',edit('lived').split('# A tied, partly')[0].replace('if a.parent.location.x<a.location.x+a.parent.location.x and not a.name.startswith(\'屉面\'):pass\n            elif a.location.x<0:', 'if a.location.x<0:').replace('*bring if (bring:=bend) else 0','*bend'))
save('run',edit('run').replace("'lived','view'","'lived','drape_fix','orchard','view'"))
save('view',edit('view').replace("('年历',newyear)","('挂历',newyear)")+"\nif 'market' in sys.argv:\n    preview('菜袋测试',groceries,840,16); S.camera=main\n")
