from pathlib import Path
path=Path(__file__).with_name('render.py')
code=path.read_text('utf-8-sig').replace("        frame('sequence/loop", """        file=pic/'sequence'/('loop%04d.png'%i)
        if file.is_file() and file.stat().st_size>10000 and file.read_bytes()[-8:-4]==b'IEND':continue
        frame('sequence/loop""")
exec(compile(code,str(path),'exec'))
