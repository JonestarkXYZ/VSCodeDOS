# Python: ../../../../environments/windows/venv/Scripts/python.exe
"""Compila NAVIA, entrena con DOSBox y consulta o detiene el trabajo local."""
from __future__ import annotations
import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import importlib.util
import json
import os
import runpy
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT.parents[1]  # Servicios compartidos, separados de los datos del juego.
FOLDER = ROOT/'logs/ai'
JOB = FOLDER/'JOB.JSON'
HEADER = struct.Struct('<8s8I')


def load_builder():
    spec = importlib.util.spec_from_file_location('navia_builder',WORKSPACE/'tools/build.py')
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def read_job(path=None):
    try:
        return json.loads((path or JOB).read_text(encoding='utf-8'))
    except (OSError,ValueError):
        return {}


def write_job(job, path=None):
    path = path or JOB
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary = path.with_suffix('.TMP')
    temporary.write_text(json.dumps(job,indent=2)+'\n',encoding='utf-8')
    os.replace(temporary,path)


def alive(pid):
    """Consulta el proceso sin enviar senales ni modificar su estado."""
    if not pid:
        return False
    kernel = ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000,False,int(pid))
    if not handle:
        return False
    try:
        code = wintypes.DWORD()
        return bool(kernel.GetExitCodeProcess(handle,ctypes.byref(code))) and code.value == 259
    finally:
        kernel.CloseHandle(handle)


def running(job):
    return job.get('state') in {'starting','running'} and (
        alive(job.get('worker_pid')) or alive(job.get('dosbox_pid')))


def checkpoint(path=None):
    """Verifica el mismo FNV-1a y formato float32 del ejecutable Turbo C."""
    path = path or checkpoint_candidates(FOLDER)[0]
    data = path.read_bytes()
    if len(data) < HEADER.size:
        raise ValueError('Tamano de checkpoint incorrecto')
    magic,version,states,actions,episodes,decisions,rng,best,checksum = HEADER.unpack_from(data)
    # V1 se admite solo para inspeccionar respaldos; los ejecutables nuevos usan V2.
    formats = {b'NAVIA01\0': (1,576,10), b'NAVIA02\0': (2,504,10),
               b'NAVNN01\0': (3,504,10), b'NAVNN02\0': (4,27648,10),
               b'NAVNN03\0': (5,32,10), b'NAVNN04\0': (6,27648,10), b'NAVNN05\0': (7,32,10), b'NAVNN06\0': (8,27648,10), b'NAVNN07\0': (9,32,10), b'NAVNN08\0': (10,21,5), b'NAVNN09\0': (11,21,5)}
    if formats.get(magic) != (version,states,actions):
        raise ValueError('Version o dimensiones de checkpoint incorrectas')
    offset = HEADER.size
    count = states*actions
    shape = {}
    bound = 1000
    if version in (3,4,5,6,7,8,9,10,11):
        extra = 8 if version in (5,7,9) else 6
        if len(data) < HEADER.size+extra:
            raise ValueError('Cabecera neuronal incompleta')
        hidden,width,count = struct.unpack_from('<3H',data,HEADER.size)
        inputs = 21 if version in (10,11) else (32 if version in (5,7,9) else (16 if version in (4,6,8) else 12))
        expected = (inputs+1)*width+(hidden-1)*(width+1)*width+(width+1)*(6 if version in (10,11) else 10)
        if not (1 <= hidden <= 3 and 4 <= width <= 16 and count == expected):
            raise ValueError('Arquitectura neuronal invalida')
        shape = dict(hidden_layers=hidden,width=width,parameters=count)
        if version in (10,11):
            shape.update(inputs=21,policy_outputs=5,internal_value_head=True)
        if version in (5,7,9):
            margin = struct.unpack_from('<H',data,HEADER.size+6)[0]
            if margin > 1000: raise ValueError('Margen de accion invalido')
            shape.update(inputs=32,action_margin=margin/1000)
        offset += extra
        bound = 1 if version in (6,7,8,9,10,11) else 8
    if len(data) != offset+count*4:
        raise ValueError('Tamano de checkpoint incorrecto')
    checked = bytearray(data)
    checked[HEADER.size-4:HEADER.size] = b'\0'*4
    value = 2166136261
    for byte in checked:
        value = ((value ^ byte)*16777619)&0xFFFFFFFF
    if value != checksum:
        raise ValueError('Checksum de checkpoint incorrecto')
    values = struct.unpack_from(f'<{count}f',data,offset)
    if not all(-bound <= value <= bound for value in values):
        raise ValueError('Valores Q invalidos')
    return dict(version=version,states=states,episodes=episodes,decisions=decisions,best_kills=best,
                nonzero_values=sum(value != 0 for value in values),bytes=len(data),checksum_ok=True,**shape)


def checkpoint_candidates(folder):
    """La seleccion comparte arquitectura con ARCADE y conserva la tabla anterior."""
    try:
        selection=list(map(int,(folder/'NET.CFG').read_text(encoding='ascii').split()))
        hidden,width=selection[:2]
        version=selection[2] if len(selection)==3 else 4
        if version not in (4,6,8,10,11) or len(selection) not in (2,3): raise ValueError('Seleccion neuronal invalida')
        if 1 <= hidden <= 3 and 4 <= width <= 16:
            name = f'{"L" if version==11 else "K" if version==10 else "C" if version==8 else "B" if version==6 else "S"}{hidden}{width:02d}'
            return [folder/f'{name}.Q',folder/f'{name}.BAK']
    except (OSError,ValueError):
        pass
    return [folder/'NAVIA.Q',folder/'NAVIA.BAK']


def status():
    job = read_job()
    result = dict(job=job,running=running(job),writer_lock=(FOLDER/'NAVIA.LCK').exists())
    jobs = [read_job(path) for path in sorted((FOLDER/'jobs').glob('*.json'))]
    result['jobs'] = [entry for entry in jobs if running(entry)]
    result['running'] = result['running'] or bool(result['jobs'])
    result['windows'] = []
    owner_slot = owner_token = None
    try:
        magic,owner_slot,owner_token = struct.unpack('<8sII',(FOLDER/'NAVIA.LCK').read_bytes())
        if magic != b'NAVLOCK1':
            owner_slot = owner_token = None
    except (OSError,struct.error):
        pass
    for path in sorted(FOLDER.glob('W??/HOST.LCK')):
        try:
            owner = json.loads(path.read_text(encoding='ascii'))
            if alive(owner.get('pid')):
                role = ('COORDINADOR' if int(path.parent.name[1:]) == owner_slot and owner.get('token') == owner_token else
                        ('ACTOR' if (path.parent/'ACTOR.ON').exists() else 'CONFIGURACION/RESUMEN'))
                result['windows'].append(dict(session=path.parent.name,role=role,**owner))
        except (OSError,ValueError):
            continue
    result['running'] = result['running'] or bool(result['writer_lock'] and result['windows'])
    for source in checkpoint_candidates(FOLDER):
        try:
            result['learning'] = checkpoint(source)
            result['checkpoint'] = source.name
            break
        except (OSError,ValueError):
            continue
    log = checkpoint_candidates(FOLDER)[0].with_suffix('.LOG')
    if log.exists():
        # Leer solo las ultimas lineas de un historial que puede seguir creciendo.
        with log.open('rb') as source:
            source.seek(max(0,log.stat().st_size-4096))
            lines = source.read().decode('ascii',errors='replace').splitlines()
        result['last_episodes'] = lines[-5:]
    print(json.dumps(result,indent=2,ensure_ascii=False))


def compile_trainer():
    # Reutilizar el build normal; los datos aprendidos no dependen del EXE archivado.
    runner = WORKSPACE/'tools/windows/run_python.ps1'
    subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',str(runner),
                    'tools/windows/build.py','projects/Arcade_IA/src/NAVIA.CPP','--compile-only'],
                   cwd=WORKSPACE,check=True)
    # El build archiva NAVIA.EXE dentro del bloqueo de compilacion.
    if not (FOLDER/'NAVIA.EXE').is_file():
        raise RuntimeError('No se archivo el ejecutable de NAVIA.')


def watch_snapshot():
    """Muestra una copia verificada; el entrenador activo conserva sus archivos."""
    if not (FOLDER/'NAVIA.EXE').is_file():
        compile_trainer()
    builder = load_builder()
    with tempfile.TemporaryDirectory(prefix='vsbox-ai-watch-') as temporary:
        snapshot = Path(temporary)
        (snapshot/'models').mkdir()
        (snapshot/'logs/ai').mkdir(parents=True)
        shutil.copytree(WORKSPACE/'TURBOC3/BGI',snapshot/'TURBOC3/BGI')
        for model in ('nave','bala','roca','vida'):
            shutil.copy2(ROOT/f'models/{model}.obj',snapshot/f'models/{model}.obj')
        destination = snapshot/'logs/ai'/checkpoint_candidates(FOLDER)[0].name
        for source in checkpoint_candidates(FOLDER):
            try:
                shutil.copy2(source,destination)
                info = checkpoint(destination)
                break
            except (OSError,ValueError):
                continue
        else:
            raise RuntimeError('Todavia no hay checkpoint valido para observar.')
        if info['version'] in (3,4,6,8,10,11):
            (snapshot/'logs/ai/NET.CFG').write_text(f"{info['hidden_layers']} {info['width']} {info['version']}\n",encoding='ascii')
        print(f"Copia de {info['episodes']} episodios; Ctrl+V abre ARCADE, ESC cierra.",flush=True)
        command = [builder.find_dosbox(),'-noconsole','-machine','vgaonly']
        for value in ('config -set "cpu cycles=30000"',f'mount a "{snapshot}"', f'mount c "{snapshot}"',
                      f'mount t "{WORKSPACE / "TURBOC3"}"',f'mount e "{FOLDER}"',
                      't:','E:\\NAVIA.EXE --watch','exit'):
            command.extend(['-c',value])
        adapter = runpy.run_path(str(ROOT/'tools/windows/live_arcade.py'))
        adapter['run_with_live'](command,root=snapshot,executable=FOLDER/'NAVIA.EXE',cwd=snapshot/'logs')


def execute(args):
    builder = load_builder()
    mode = '--eval' if args.evaluate is not None else ('--random' if args.random is not None else '--train')
    count = args.evaluate if args.evaluate is not None else (args.random if args.random is not None else args.episodes)
    console = 'EVAL.LOG' if mode == '--eval' else ('RANDOM.LOG' if mode == '--random' else 'CONSOLE.LOG')
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    env = dict(os.environ,SDL_VIDEODRIVER='windib')
    adapter = runpy.run_path(str(ROOT/'tools/windows/live_arcade.py'))
    token = args.job_token or str(time.time_ns())
    job_path = FOLDER/'jobs'/f'{token}.json'
    with adapter['ParallelSession'](ROOT) as session, tempfile.TemporaryDirectory(prefix='vsbox-navia-cli-') as temporary:
        private = Path(temporary)
        shutil.copy2(FOLDER/'NAVIA.EXE',private/'NAVIA.EXE')
        config = private/'TRAIN.CONF'
        config.write_text('[sdl]\nfullscreen=false\nautolock=false\noutput=surface\n'
                          f'[dosbox]\nmachine=vgaonly\n[cpu]\ncore=dynamic\ncycles=fixed {args.cycles}\n',encoding='ascii')
        command = [builder.find_dosbox(),'-noconsole','-conf',str(config)]
        for value in (f'mount a "{ROOT}"', f'mount c "{ROOT}"',f'mount t "{WORKSPACE / "TURBOC3"}"',f'mount e "{private}"','t:',
                      f'E:\\NAVIA.EXE {mode} {count} > C:\\logs\\ai\\W{session.slot:02d}\\{console}','exit'):
            command.extend(['-c',value])
        command = session.command(command)
        console_path = session.folder/console
        with (session.folder/'HOSTOUT.LOG').open('wb') as output:
            with adapter['LiveArcadeBridge'](ROOT,command[0],private/'NAVIA.EXE',session.slot) as bridge:
                process = subprocess.Popen(command,cwd=session.folder,env=env,stdout=output,stderr=output,startupinfo=startup)
                session.attach(process)
                if mode == '--train':
                    job = dict(state='running',worker_pid=os.getpid(),dosbox_pid=process.pid,
                               episodes_requested=count,started_utc=datetime.now(timezone.utc).isoformat(),
                               cycles=args.cycles,token=token,session=session.slot)
                    write_job(job,job_path)
                while process.poll() is None:
                    bridge.tick()
                    try:
                        process.wait(timeout=.05)
                    except subprocess.TimeoutExpired:
                        pass
                code = process.returncode
        result = console_path.read_text(encoding='cp437',errors='replace')
    expected = 'Guardados ' if mode == '--train' else ('RANDOM n=' if mode == '--random' else 'EVAL n=')
    failed = code != 0 or 'ERROR' in result or expected not in result
    if mode == '--train':
        job.update(state='failed' if failed else 'finished',finished_utc=datetime.now(timezone.utc).isoformat(),exit_code=code)
        write_job(job,job_path)
    print(result.strip())
    if failed:
        raise RuntimeError(f'DOSBox/NAVIA no completo la operacion. Revisar {console_path}.')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--status',action='store_true')
    actions.add_argument('--stop',action='store_true')
    actions.add_argument('--evaluate',type=int)
    actions.add_argument('--random',type=int)
    actions.add_argument('--watch',action='store_true')
    parser.add_argument('--episodes',type=int,default=5000,help='Partidas adicionales; 0 continua hasta parada.')
    parser.add_argument('--cycles',type=int,default=1000000)
    parser.add_argument('--background',action='store_true')
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--job-token',help=argparse.SUPPRESS)
    args = parser.parse_args()
    if os.name != 'nt':
        parser.error('Este lanzador requiere Windows; NAVIA.CPP sigue siendo ejecutable DOS.')
    FOLDER.mkdir(parents=True,exist_ok=True)
    if args.status:
        status(); return 0
    if args.stop:
        (FOLDER/'STOP.AI').write_text('Guardar y detener al finalizar el episodio.\n',encoding='ascii')
        print('Parada solicitada; el episodio actual termina y se guarda la tabla.')
        return 0
    if args.watch:
        watch_snapshot(); return 0
    if not 0 <= args.episodes <= 1000000 or not 1000 <= args.cycles <= 1000000:
        parser.error('Episodios: 0..1000000; ciclos: 1000..1000000.')
    if any(value is not None and not 1 <= value <= 1000000 for value in (args.evaluate,args.random)):
        parser.error('La evaluacion requiere 1..1000000 episodios.')
    if args.worker:
        return execute(args)
    # Con un escritor vivo, la nueva ventana se incorpora como actor.
    if (FOLDER/'NAVIA.LCK').exists():
        load_builder().recover_training_lock(ROOT)
    compile_trainer()
    if not (FOLDER/'NAVIA.LCK').exists():
        (FOLDER/'STOP.AI').unlink(missing_ok=True)
    if args.background:
        if args.evaluate is not None or args.random is not None:
            parser.error('--background se usa solo para entrenamiento.')
        token = str(time.time_ns())
        worker_output = FOLDER/'jobs'/f'{token}.OUT'
        worker_output.parent.mkdir(parents=True,exist_ok=True)
        command = [sys.executable,str(Path(__file__).resolve()),'--worker','--episodes',str(args.episodes),
                   '--cycles',str(args.cycles),'--job-token',token]
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW; startup.wShowWindow = 0
        with worker_output.open('wb') as output:
            process = subprocess.Popen(command,cwd=ROOT,stdout=output,stderr=output,startupinfo=startup,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
        # El worker escribe el estado; esperar brevemente evita carreras al consultarlo.
        deadline = time.monotonic()+5
        while time.monotonic() < deadline:
            if read_job(FOLDER/'jobs'/f'{token}.json').get('token') == token:
                break
            if process.poll() is not None:
                raise RuntimeError(worker_output.read_text(encoding='utf-8',errors='replace'))
            time.sleep(.05)
        supervisor = read_job(FOLDER/'jobs'/f'{token}.json').get('worker_pid',process.pid)
        print(f'Entrenamiento iniciado. PID supervisor: {supervisor}; episodios adicionales: {args.episodes}.')
        return 0
    return execute(args)


if __name__ == '__main__':
    try:
        if '--legacy' in sys.argv:
            sys.argv.remove('--legacy')
            raise SystemExit(main())
        # Entrada habitual compartida con Linux, sin ventanas DOSBox.
        native = runpy.run_path(str(ROOT/'tools/ai/train.py'))
        raise SystemExit(native['main']())
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as error:
        print(f'Error: {error}',file=sys.stderr)
        raise SystemExit(1)
