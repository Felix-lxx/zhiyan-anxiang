exec((__import__('pathlib').Path(__file__).parent/'机位.py').read_text(encoding='utf-8-sig'))
real='实时' in sys.argv;setup(real)
prefix='实时' if real else ''
n=20 if real else 32
shot(prefix+'车顶双灯',(-3.53,-.555,5.17),(.53,0,2.994),63,1480,543,1914,n)
shot(prefix+'左侧警灯',(-.423,-1.75,3.719),(.548,-.825,2.974),66,1110,681,1914,n)
shot(prefix+'收梯前围',(-4.751,-2.486,3.131),(.49,-.053,2.914),59,1310,695,1,n)
