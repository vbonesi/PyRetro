"""Dependências do DAT local; nenhuma ROM/BIOS é enviada."""
import json
import re
import time
import xml.etree.ElementTree as ET
from core import arcade,cloud

# {destino: (carimbo dos DATs já publicado, quando conferiu o remoto)}. Só em memória: depois de reiniciar o
# serviço confere uma vez. Com os DATs iguais, o remoto é conferido de novo uma vez por dia, para repor um
# catalog/arcade.json apagado ou trocado no Drive (revisão da rodada 2, #3).
_PUBLISHED={}
RECONFERIR=24*3600

def _dat_stamp(folder):
    stats=[(str(path),path.stat()) for pattern in arcade.DAT_GLOBS for path in sorted(folder.glob(pattern))]
    return tuple((name,s.st_mtime_ns,s.st_size) for name,s in stats)

def publish_arcade(cfg,storage,clock=time.monotonic):
    if not cfg.get('pc',{}).get('roms_root'):return
    folder=arcade.dat_dir(cfg)
    destination=(getattr(storage,'base',None) or id(storage),str(folder))
    stamp=_dat_stamp(folder)
    # A rotina de 5 minutos reinterpretava 12,5 MB de XML e baixava o catálogo sem nada ter mudado.
    feito=_PUBLISHED.get(destination)
    if feito and feito[0]==stamp and clock()-feito[1]<RECONFERIR:return
    parents=arcade.load_dat(folder)
    if not parents:return
    safe=lambda value:isinstance(value,str) and (value=='' or bool(re.fullmatch(r'[A-Za-z0-9_-]+',value)))
    names={}
    for pattern in arcade.DAT_GLOBS:
        for path in sorted(folder.glob(pattern)):
            try:
                root=ET.parse(path).getroot()
            except (OSError,ET.ParseError):
                continue
            for game in root.iter('game'):
                name=game.get('name','');description=game.findtext('description','').strip()
                if name in parents and safe(name) and description and len(description)<=512:
                    names[name]=description
    data={'schema':1,'parents':{k:v for k,v in parents.items() if k and safe(k) and safe(v)},'names':names}
    try:previous=json.loads(storage.get('catalog/arcade.json'))
    except cloud.NotFound:previous=None
    if previous!=data:storage.put('catalog/arcade.json',json.dumps(data,sort_keys=True).encode(),overwrite=True)
    _PUBLISHED[destination]=(stamp,clock())
