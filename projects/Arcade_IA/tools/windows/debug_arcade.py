"""Laboratorio DOSBox de ARCADE y capturas BGI con contraste geometrico independiente."""
from __future__ import annotations

import argparse
from datetime import datetime
import importlib.util
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
import zlib

ROOT=Path(__file__).resolve().parents[2]
WORKSPACE=ROOT.parents[1]


def builder_module():
    """Reutilizar montaje y deteccion locales; no buscar un DOSBox distinto."""
    spec=importlib.util.spec_from_file_location('arcade_builder',WORKSPACE/'tools/build.py')
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def bmp_to_png(source):
    """Convertir sin dependencias el BMP 24-bit producido por el rasterizador BGI real."""
    data=source.read_bytes()
    offset=struct.unpack_from('<I',data,10)[0]
    width,height=struct.unpack_from('<ii',data,18)
    if data[:2]!=b'BM' or width!=640 or height!=350 or struct.unpack_from('<H',data,28)[0]!=24:
        raise ValueError(f'Captura BGI inesperada: {source}')
    stride=(width*3+3)&~3
    if len(data)<offset+stride*height: raise ValueError(f'BMP incompleto: {source}')
    rows=bytearray()
    for y in range(height-1,-1,-1):
        bgr=data[offset+y*stride:offset+y*stride+width*3]; rgb=bytearray(width*3)
        rgb[0::3],rgb[1::3],rgb[2::3]=bgr[2::3],bgr[1::3],bgr[0::3]
        rows.extend(b'\0'); rows.extend(rgb)
    def chunk(kind,payload):
        return struct.pack('>I',len(payload))+kind+payload+struct.pack('>I',zlib.crc32(kind+payload))
    target=source.with_suffix('.png')
    target.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+
                       chunk(b'IDAT',zlib.compress(rows,6))+chunk(b'IEND',b''))
    return target


def reference_ray(origin,direction,objects,inflate):
    """Referencia float64: resolver la cuadratica general, independiente del calculo DOS por ejes."""
    a=sum(value*value for value in direction); nearest=180.; target=-1
    for slot,(x,y,z,radius,kind) in enumerate(objects):
        delta=[origin[0]-x,origin[1]-y,origin[2]-z]
        b=2*sum(value*axis for value,axis in zip(delta,direction))
        c=sum(value*value for value in delta)-(radius+inflate)**2
        discriminant=b*b-4*a*c
        if discriminant<0: continue
        far=(-b+math.sqrt(discriminant))/(2*a)
        if far<0: continue
        entry=max(0.,(-b-math.sqrt(discriminant))/(2*a))
        if entry<nearest: nearest=entry; target=17+slot
    return nearest,target


def verify_scene(path,ship_x,objects,version=13):
    """Comparar los siete sensores DOS con geometria independiente y con las entradas NumPy."""
    import numpy as np
    sys.path.insert(0,str(WORKSPACE))
    from projects.Arcade_IA.tools.ai.sector_environment import SectorBatch
    reports=path.with_suffix('.LOG').read_text(encoding='ascii')
    rays=re.findall(r'ray=(\d+) predictive=([\d.]+) target=(-?\d+) physical=([\d.]+) physical_target=(-?\d+)',reports)
    if len(rays)!=(7 if version==13 else 10): raise ValueError(f'Mediciones DOS incompletas: {path}')
    ship_x=max(-108.,min(108.,ship_x)); errors=[]; maximum_error=0.
    env=SectorBatch(1,version=version); env.active[:]=False; env.life_active[:]=False
    env.ship[0]=(ship_x,5,0)
    for slot,(x,y,z,radius,kind) in enumerate(objects):
        env.active[0,slot]=True; env.rock[0,slot]=(x,y,z); env.radius[0,slot]=radius; env.kind[0,slot]=kind
    observation=env.inputs()[0]
    diagonal=math.sqrt(.5)
    directions=[(-diagonal,0,diagonal),(0,0,1),(diagonal,0,diagonal),(-1,0,0),(1,0,0),(0,0,1),(0,0,1)]
    if version==12:
        # Los ocho sectores originales no son rayos finos; contrastar aqui solo las dos alas M.
        rays=rays[8:]; directions=[(0,0,1),(0,0,1)]
    for values,direction in zip(rays,directions):
        ray,predictive,target,physical,physical_target=values; ray=int(ray)
        first_wing=5 if version==13 else 8
        origin=(ship_x+(-14.56 if ray==first_wing else 14.56 if ray==first_wing+1 else 0),5,-9.36 if ray>=first_wing else 0)
        predicted=reference_ray(origin,direction,objects,11 if version==13 else 19)
        thin=reference_ray(origin,direction,objects,0)
        difference=max(abs(float(predictive)-predicted[0]),abs(float(physical)-thin[0]),
                       abs(float(predictive)-(1-float(observation[2*ray]))*90))
        maximum_error=max(maximum_error,difference)
        if difference>.002 or int(target)!=predicted[1] or int(physical_target)!=thin[1]:
            errors.append(dict(ray=ray,difference=difference,actual=values,expected=[predicted,thin]))
    contacts=[int(x) for x in re.findall(r'rock=\d+ .* contact=(\d+)',reports)]
    expected=[int((x-ship_x)**2+(y-5)**2+z*z<=(radius+11)**2) for x,y,z,radius,kind in objects]
    if contacts!=expected: errors.append(dict(contacts=contacts,expected=expected))
    return dict(scene=path.stem,contacts=contacts,errors=errors,maximum_error=maximum_error,
                png=str(bmp_to_png(path.with_suffix('.BMP'))))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--suite',action='store_true',help='Capturar y contrastar escenas reservadas; despues salir.')
    parser.add_argument('--case',action='append',help='Con --suite, capturar solo este caso (repetible, p.ej. OFFSET).')
    parser.add_argument('--no-build',action='store_true',help='Reutilizar logs/build/ACTIVE.EXE ya compilado como ARCADE.')
    parser.add_argument('--scene',type=Path,default=ROOT/'config/DEBUG.INI')
    args=parser.parse_args()
    if args.case and not args.suite: parser.error('--case requiere --suite')
    if not args.no_build:
        subprocess.run([str(WORKSPACE/'environments/windows/venv/Scripts/python.exe'),'-I','-B',
                        str(WORKSPACE/'tools/windows/build.py'),str(ROOT/'src/ARCADE.CPP'),'--compile-only'],
                       cwd=WORKSPACE,check=True)
    executable=WORKSPACE/'logs/build/ACTIVE.EXE'
    if not executable.is_file(): raise FileNotFoundError('Compila primero ARCADE.CPP.')
    staged=WORKSPACE/'TURBOC3/BUILD/ACTIVE.CPP'
    if not staged.is_file() or staged.read_bytes()!=(ROOT/'src/ARCADE.CPP').read_bytes():
        raise ValueError('ACTIVE no procede del ARCADE actual; ejecuta sin --no-build.')
    if (WORKSPACE/'TURBOC3/BUILD/RESULT.DAT').read_text(encoding='ascii').strip()!='OK':
        raise ValueError('La ultima compilacion no termino correctamente.')
    folder=ROOT/'logs/diagnostics'/('geometry-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    folder.mkdir(parents=True)
    cases={
        'FAR':(0,[(14.56,5,160,15,2)],1),
        'OFFSET':(0,[(35,5,70,15,2)],1),
        'MESH':(0,[(35,5,70,15,2)],0),
        'CONTACT':(0,[(0,5,25,15,2)],1),
        'TANGENT':(0,[(26,5,0,15,2)],1),
        'SEPARATE':(0,[(26.1,5,0,15,2)],1),
        'HEIGHT':(0,[(14.56,50,70,15,2)],1),
        'LIMIT':(999,[(140,5,70,15,2)],1),
        'INSIDE':(0,[(0,5,0,15,2)],1),
        'RAYTAN':(0,[(15,5,70,15,2)],1),
        'BEHIND':(0,[(0,5,-80,15,2)],1),
        'NEAREST':(0,[(14.56,5,140,12,2),(14.56,5,80,15,0)],1),
    }
    cases={name:(*values,13) for name,values in cases.items()}
    cases['M12WING']=(0,[(35,5,70,15,2)],1,12)
    cases['M12MESH']=(0,[(35,5,70,15,2)],0,12)
    if args.case:
        unknown=set(args.case)-set(cases)
        if unknown: parser.error('Casos desconocidos: '+', '.join(sorted(unknown)))
        cases={name:values for name,values in cases.items() if name in args.case}
    if args.suite:
        for name,(ship,objects,geometry,version) in cases.items():
            text=f'ship = {ship}\ngeometry_only = {geometry}\nprofile = {version}\n'
            text+=''.join(f'rock = {index} '+ ' '.join(map(str,rock))+'\n' for index,rock in enumerate(objects))
            (folder/(name+'.INI')).write_text(text,encoding='ascii')
        runs=[f'C:\\logs\\build\\ACTIVE.EXE --debug-capture E:\\{name}.INI' for name in cases]
    else:
        (folder/'SCENE.INI').write_bytes(args.scene.read_bytes())
        runs=['C:\\logs\\build\\ACTIVE.EXE --debug E:\\SCENE.INI']
    # Una BAT evita el limite de argumentos -c de DOSBox clasico.
    (folder/'RUN.BAT').write_bytes(('C:\r\ncd \\TURBOC3\r\n'+'\r\n'.join(runs)+'\r\nexit\r\n').encode('ascii'))
    config=folder/'dosbox.conf'
    config.write_text('[sdl]\nfullscreen=false\nautolock=false\noutput=surface\n'
                      '[dosbox]\nmachine=vgaonly\n[cpu]\ncycles=fixed 100000\n',encoding='ascii')
    builder=builder_module(); settings=builder.load_settings(WORKSPACE)
    command=[builder.find_dosbox(settings['dosbox'] or None),'-noconsole','-conf',str(config)]
    for value in (f'mount c "{WORKSPACE}"',f'mount a "{ROOT}"',f'mount e "{folder}"','E:\\RUN.BAT'):
        command+=['-c',value]
    with (folder/'HOST.LOG').open('wb') as output:
        if not args.suite:
            process=subprocess.Popen(command,cwd=folder,stdout=output,stderr=output)
            print(f'Laboratorio ARCADE iniciado: PID {process.pid}. Escena/capturas: {folder}')
            return 0
        subprocess.run(command,cwd=folder,stdout=output,stderr=output,check=True,timeout=180)
    results=[verify_scene(folder/(name+'.INI'),ship,objects,version) for name,(ship,objects,_,version) in cases.items()]
    report=dict(scope='Rasterizado BGI DOS real; no demuestra aprendizaje ni fluidez de juego.',scenes=results)
    (folder/'RESULTADO.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    failures=sum(bool(result['errors']) for result in results)
    print(f'Escenas verificadas: {len(results)}; discrepancias: {failures}. Capturas: {folder}')
    return int(failures>0)


if __name__=='__main__':
    raise SystemExit(main())
