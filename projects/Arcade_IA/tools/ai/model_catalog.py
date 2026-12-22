# Python local: environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Publicar checkpoints L/M/N/P/R por fecha para ARCADE, sin entrenarlos."""
from __future__ import annotations
from datetime import datetime
import hashlib
import json
from pathlib import Path
import struct
import numpy as np
from projects.Arcade_IA.tools.ai.network import atomic_bytes, checksum
from projects.Arcade_IA.tools.ai.sector_network import KEY_HEADER, decode_keys

ROOT=Path(__file__).resolve().parents[2]


def checkpoint_bytes(path):
    """Leer solo metadatos/pesos; nunca cargar ni modificar el replay del aprendiz."""
    with np.load(path,allow_pickle=False) as data:
        meta=json.loads(str(data['meta']))
        hidden,width=meta['hidden'],meta['width']
        version=meta['format']; input_count={11:21,12:25,13:19,14:48,15:51}.get(version)
        if version not in (11,12,13,14,15) or not 1<=hidden<=3 or not 4<=width<=16:
            raise ValueError(f'Checkpoint incompatible con L/v11: {path}')
        sizes=[input_count]+[width]*hidden+[7 if version in (14,15) else 6]
        weights=[]
        for index,(inputs,outputs) in enumerate(zip(sizes,sizes[1:])):
            value=data[f'weights_{index}']
            if value.shape!=(outputs,inputs+1) or not np.isfinite(value).all() or (np.abs(value)>1).any():
                raise ValueError(f'Pesos invalidos: {path}')
            weights.append(value.astype('<f4').ravel())
        values=np.concatenate(weights)
        counters=[min(max(0,int(meta[key])),0xffffffff) for key in ('episodes','decisions','best_kills')]
        rng=int(meta.get('extra',{}).get('dos_rng',123456789))
        encoded=bytearray(KEY_HEADER.pack({11:b'NAVNN09\0',12:b'NAVNN10\0',13:b'NAVNN11\0',14:b'NAVNN12\0',15:b'NAVNN13\0'}[version],version,input_count,6 if version in (14,15) else 5,counters[0],counters[1],rng,
                                         counters[2],0,hidden,width,len(values))+values.tobytes())
    struct.pack_into('<I',encoded,36,checksum(encoded))
    decode_keys(encoded)
    return bytes(encoded)


def publish_catalog(folder,archives=False,complete=False,session=None):
    """Publicar solo LAST por tanda; nombres visibles exclusivamente por fecha y hora."""
    from projects.Arcade_IA.tools.ai.train import writer,write_json
    folder=Path(folder).resolve(); ai=ROOT/'logs/ai'; models=ai/'MODELS'
    with writer(ai):
        models.mkdir(parents=True,exist_ok=True); registry=ai/'MODELS.json'
        saved=json.loads(registry.read_text(encoding='utf-8')) if registry.exists() else dict(
            format=2,next_id=1,history=[])
        if saved.get('format')==1:
            # Migrar presentacion sin borrar ni sobrescribir las copias antiguas del disco.
            saved=dict(format=2,next_id=saved.get('next_id',1),history=[])
        if saved.get('format')!=2: raise ValueError('Formato de catalogo no admitido')
        history=saved['history']

        def register(source,identity,finished):
            """Una copia mutable por tanda activa; las anteriores conservan su identidad."""
            stat=source.stat(); signature=[stat.st_mtime_ns,stat.st_size]
            prior=next((entry for entry in history if entry.get('session')==identity),None)
            if (prior and prior.get('signature')==signature and prior.get('checkpoint')==str(source)
                    and (models/prior['name']).is_file()):
                if finished: prior['finished']=True
                return
            encoded=checkpoint_bytes(source); digest=hashlib.sha256(encoded).hexdigest()
            same=next((entry for entry in history if entry['digest']==digest and
                       (models/entry['name']).is_file()),None)
            if same is not None:
                if finished: same['finished']=True
                return
            if prior is None:
                number=saved['next_id']
                while (models/f'N{number:07d}.Q').exists(): number+=1
                if number>9999999: raise ValueError('Se agotaron los nombres DOS del catalogo')
                prior=dict(name=f'N{number:07d}.Q',session=identity)
                saved['next_id']=number+1; history.append(prior)
            atomic_bytes(models/prior['name'],encoded)
            prior.update(label=datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
                         checkpoint=str(source),signature=signature,digest=digest,
                         mtime=stat.st_mtime,finished=finished)

        if archives:
            # Respaldos explicitamente conservados; no importar BEST/SKILLS ni ramas.
            for source in sorted((ai.parent/'backups').glob('IA-*/LAST.npz')):
                register(source,str(source.resolve()),True)
        source=folder/'LAST.npz'
        if source.exists():
            identity=session
            if identity is None and (folder/'STATUS.json').exists():
                status=json.loads((folder/'STATUS.json').read_text(encoding='utf-8'))
                identity=status.get('started_utc')
            register(source,f'{folder}:{identity or source.stat().st_mtime_ns}',complete)
        rows=sorted((entry for entry in history if (models/entry['name']).is_file()),
                    key=lambda entry:entry['mtime'],reverse=True)[:512]
        write_json(registry,saved)
        atomic_bytes(ai/'MODELS.IDX',''.join(f"{row['name']}|{row['label']}\n" for row in rows).encode('ascii'))
        return len(rows)
