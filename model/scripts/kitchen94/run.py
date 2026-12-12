import os,sys
from pathlib import Path
folder=Path(__file__).parent
for src in ('build','age','ware','fenestration','lush','lived','drape_fix','orchard','masonry','view','motion','flame','keys','finish'):
    path=folder/(src+'.py')
    if path.exists():exec(compile(path.read_text(encoding='utf-8-sig'),str(path),'exec'))
