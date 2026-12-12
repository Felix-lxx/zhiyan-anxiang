from pathlib import Path
source=Path(__file__).with_name('表面纹理.py')
exec(source.read_text(encoding='utf-8-sig').split('import runpy')[0])
finish('叉臂镀层',(101,99,95),.446,.67,(1024,1024),.35,'frame')
finish('深灰护底',(85,80,74),.442,.78,(1024,1024),.46,'frame')
finish('防撞管钢',(51,50,49),.296,.77,(1024,1024),.51,'frame')
