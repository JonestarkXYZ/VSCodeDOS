# Python: Windows=../../../../environments/windows/venv/Scripts/python.exe | Linux=../../../../environments/linux/venv/bin/python
"""Supervisa NAVIA, experiencias auditadas y observadores ARCADE por sesion."""
from __future__ import annotations

import os
import ctypes
from ctypes import wintypes
import json
import runpy
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import time
from contextlib import contextmanager


@contextmanager
def compilation_guard(root):
    """Serializa solo Turbo C y sus alias; el bloqueo termina antes de jugar."""
    import msvcrt
    folder = Path(root)/'logs/build'
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/'NAVBUILD.LCK').open('a+b') as file:
        if not file.tell():
            file.write(b'1'); file.flush()
        while True:
            file.seek(0)
            try:
                msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
                break
            except OSError:
                time.sleep(.05)
        try:
            yield
        finally:
            file.seek(0); msvcrt.locking(file.fileno(),msvcrt.LK_UNLCK,1)


def run_navia_build(namespace, args, settings, dosbox):
    """Compila con el flujo existente y ejecuta una copia privada del EXE."""
    workspace = namespace['PROJECT_ROOT']
    root = workspace/'projects/Arcade_IA'
    source = (workspace/args.source).resolve()
    with tempfile.TemporaryDirectory(prefix='vsbox-navia-run-') as temporary:
        private = Path(temporary)/'NAVIA.EXE'
        with compilation_guard(workspace):
            staged = namespace['prepare_source'](args.source)
            fullscreen = args.fullscreen
            if not (args.compile_only or args.fullscreen or args.windowed):
                fullscreen = (namespace['select_screen'](dosbox,settings['countdown_seconds'])
                              if settings['selector_enabled'] else namespace['saved_screen'](workspace))
            print(f'DOSBox: {source}',flush=True)
            command = namespace['build_command'](dosbox,source,staged,True,False,
                                                  settings['machine'],settings['cycles'])
            namespace['run_dosbox'](command)
            result = workspace/'TURBOC3/BUILD/RESULT.DAT'
            output = workspace/'logs/OUTPUT.LOG'
            print(f'Log: {output}',flush=True)
            if not result.is_file() or result.read_text(encoding='ascii').strip() != 'OK':
                if output.is_file():
                    print(output.read_text(encoding='cp437',errors='replace'))
                raise RuntimeError('No se completo la compilacion de NAVIA.')
            shutil.copy2(workspace/'logs/build/ACTIVE.EXE',private)
            (root/'logs/ai').mkdir(parents=True,exist_ok=True)
            shutil.copy2(private,root/'logs/ai/NAVIA.EXE')
        if args.compile_only:
            return 0
        namespace['recover_training_lock'](root)
        command = [dosbox,'-noconsole','-machine',settings['machine']]
        if fullscreen:
            command.extend(['-conf',str(workspace/'config/fullscreen.conf'),'-fullscreen'])
        for value in ('config -set "cpu core=dynamic"',
                      f'config -set "cpu cycles={max(settings["cycles"],1000000)}"',
                      f'mount a "{root}"', f'mount c "{root}"',f'mount t "{workspace / "TURBOC3"}"',
                      f'mount e "{private.parent}"','t:','E:\\NAVIA.EXE','exit'):
            command.extend(['-c',value])
        with (root/'logs/navia-host.log').open('ab') as output:
            run_with_live(command,root=root,executable=private,stdout=output,stderr=output)
        return 0


def process_alive(pid):
    """Consultar identidad Windows sin enviar senales a un proceso ajeno."""
    if not pid:
        return False
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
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


class ParallelSession:
    """Una carpeta por ventana; los lotes pendientes sobreviven a su cierre."""

    def __init__(self, root):
        self.root = Path(root)
        self.slot = 0
        self.token = (time.time_ns() ^ os.getpid()) & 0xFFFFFFFF or 1
        self.folder = None

    def __enter__(self):
        for slot in range(1,17):
            folder = self.root/f'logs/ai/W{slot:02d}'
            folder.mkdir(parents=True,exist_ok=True)
            lock = folder/'HOST.LCK'
            if lock.exists():
                try:
                    before = lock.stat()
                    owner = json.loads(lock.read_text(encoding='ascii'))
                    if process_alive(owner['pid']):
                        continue
                    after = lock.stat()
                    if (before.st_ino,before.st_mtime_ns) != (after.st_ino,after.st_mtime_ns):
                        continue
                    lock.unlink()
                    (folder/'ACTOR.ON').unlink(missing_ok=True)
                except (OSError,ValueError,KeyError):
                    continue
            if (folder/'READY.DAT').exists() or (folder/'NEXT.DAT').exists():
                continue  # Nunca reutilizar una cola aun no confirmada.
            try:
                with lock.open('x',encoding='ascii') as output:
                    json.dump(dict(pid=os.getpid(),parent_pid=os.getppid(),token=self.token),output)
            except FileExistsError:
                continue
            self.slot, self.folder = slot, folder
            return self
        raise RuntimeError('No quedan sesiones W01..W16 libres; cierre una ventana o procese las colas pendientes.')

    def command(self, command):
        """Las variables pertenecen al DOS invitado, no al entorno global Windows."""
        return [command[0],'-c',f'set NAVIA_SLOT={self.slot}',
                '-c',f'set NAVIA_TOKEN={self.token}',*command[1:]]

    def attach(self, process):
        """Permite consultar la ventana concreta sin confundir otras sesiones."""
        (self.folder/'HOST.LCK').write_text(json.dumps(dict(
            pid=os.getpid(),parent_pid=os.getppid(),token=self.token,dosbox_pid=process.pid)),encoding='ascii')

    def __exit__(self, kind, value, traceback):
        if self.folder is None:
            return
        # Si DOSBox fue cerrado por X, liberar solo su bloqueo central conocido.
        lock = self.root/'logs/ai/NAVIA.LCK'
        try:
            before = lock.stat()
            data = lock.read_bytes()
            if data == struct.pack('<8sII',b'NAVLOCK1',self.slot,self.token):
                after = lock.stat()
                if (before.st_ino,before.st_mtime_ns) == (after.st_ino,after.st_mtime_ns):
                    lock.unlink()
        except FileNotFoundError:
            pass
        host = self.folder/'HOST.LCK'
        try:
            owner = json.loads(host.read_text(encoding='ascii'))
            if owner.get('token') == self.token and owner.get('pid') == os.getpid():
                (self.folder/'ACTOR.ON').unlink(missing_ok=True)
                host.unlink()
        except FileNotFoundError:
            pass


class LiveArcadeBridge:
    """Consume Ctrl+V via LIVE.REQ; solo administra el proceso que crea."""

    def __init__(self, root, dosbox, executable, slot=0):
        self.root = Path(root)
        self.slot = slot
        self.folder = self.root/'logs/ai' / (f'W{slot:02d}' if slot else '')
        self.folder.mkdir(parents=True, exist_ok=True)
        self.dosbox = str(dosbox)
        self.executable = Path(executable)
        self.process = None
        self.temporary = None
        self.output = None
        self.owns_flag = False
        self.last_request = self._request_stamp()
        self.experiences = ExperienceManager(root,dosbox,executable,slot)

    def _request_stamp(self):
        try:
            stat = (self.folder/'LIVE.REQ').stat()
            return stat.st_mtime_ns, stat.st_size
        except FileNotFoundError:
            return None

    def __enter__(self):
        return self

    def __exit__(self, kind, value, traceback):
        self.close_viewer()
        self.experiences.close()

    def close_viewer(self):
        """Retirar la senal libera el bucle DOS; terminar solo si no responde."""
        if self.owns_flag:
            (self.folder/'LIVE.ON').unlink(missing_ok=True)
            self.owns_flag = False
        if self.process is not None:
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                self.process.wait(timeout=5)
            self.process = None
        if self.output is not None:
            self.output.close()
            self.output = None
        if self.temporary is not None:
            self.temporary.cleanup()
            self.temporary = None

    def open_viewer(self):
        """Usa el renderer ARCADE incluido en el mismo EXE y ABI del entrenador."""
        if self.process is not None and self.process.poll() is None:
            return
        self.close_viewer()
        self.temporary = tempfile.TemporaryDirectory(prefix='vsbox-arcade-live-')
        work = Path(self.temporary.name)
        shutil.copy2(self.executable, work/'VIEW.EXE')
        # El lector comienza con serial cero; no presentar restos de otra sesion.
        for name in ('LIVE0.BIN', 'LIVE1.BIN'):
            (self.folder/name).unlink(missing_ok=True)
        config = work/'LIVE.CONF'
        config.write_text('[sdl]\nfullscreen=false\nautolock=false\noutput=surface\n'
                          '[dosbox]\nmachine=vgaonly\n[cpu]\ncycles=fixed 100000\n', encoding='ascii')
        command = [self.dosbox, '-noconsole', '-conf', str(config)]
        # El observador comparte los datos del juego y el toolchain del workspace.
        workspace = Path(__file__).resolve().parents[4]
        for value in (f'mount a "{self.root}"', f'mount c "{self.root}"', f'mount t "{workspace / "TURBOC3"}"',
                      f'mount e "{work}"', 't:',
                      'E:\\VIEW.EXE --live'+(f' {self.slot}' if self.slot else ''), 'exit'):
            command.extend(['-c', value])
        (self.folder/'LIVE.ON').write_text('ARCADE observador\n', encoding='ascii')
        self.owns_flag = True
        self.output = (self.folder/'LIVEHOST.LOG').open('ab')
        environment = dict(os.environ, SDL_VIDEODRIVER='windib')
        self.process = subprocess.Popen(command, cwd=work, env=environment,
                                        stdout=self.output, stderr=self.output)
        (self.folder/'LIVE.ON').write_text(str(self.process.pid)+'\n',encoding='ascii')

    def tick(self):
        """Las solicitudes previas al inicio del supervisor no abren ventanas."""
        self.experiences.tick()
        try:
            if self.process is not None and self.process.poll() is not None:
                self.close_viewer()
            stamp = self._request_stamp()
            if stamp is None or stamp == self.last_request:
                return
            request = (self.folder/'LIVE.REQ').read_text(encoding='ascii').strip()
            if request not in {'open', 'close'}:
                return  # El escritor podria estar completando el archivo.
            self.last_request = stamp
            if request == 'open':
                self.open_viewer()
            else:
                self.close_viewer()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            self.close_viewer()
            with (self.folder/'LIVEHOST.LOG').open('a', encoding='utf-8') as output:
                output.write(f'No se pudo abrir el observador: {error}\n')


def protocol_packet(magic, *values):
    """FNV-1a del protocolo DOS: el ultimo ulong no participa en el hash."""
    data = struct.pack('<8s'+'I'*(len(values)+1),magic,*values,0)
    checksum = 2166136261
    for byte in data[:-4]:
        checksum = ((checksum ^ byte)*16777619) & 0xFFFFFFFF
    return data[:-4]+struct.pack('<I',checksum)


def read_packet(path, magic, fields):
    """Rechaza truncados, cambios de identidad y escrituras incompletas."""
    data = Path(path).read_bytes()
    if len(data) != 8+4*(fields+1):
        raise ValueError(f'{Path(path).name}: tamano incorrecto')
    values = struct.unpack('<8s'+'I'*(fields+1),data)
    if values[0] != magic or protocol_packet(magic,*values[1:-1]) != data:
        raise ValueError(f'{Path(path).name}: cabecera/checksum incorrecto')
    return values[1:-1]


def audit_experience(folder, token, samples):
    """Un proceso cerrado no prueba aprendizaje: exige DONE, IMPORT y ACK."""
    folder = Path(folder)
    result = dict(token=token,requested=samples,verified=False,imported=0,decisions=0)
    try:
        receipt = read_packet(folder/'IMPORT.DAT',b'NAVAUD01',4)
        if receipt[0] == token:
            result.update(imported=receipt[2],decisions=receipt[3])
        done = read_packet(folder/'DONE.DAT',b'NAVDONE1',4)
        result.update(produced=done[2],produced_decisions=done[3])
        ack = read_packet(folder/'ACK.DAT',b'NAVACK01',2)
        if done != receipt or done[0] != token or done[2] != samples or not done[1] or ack != done[:2]:
            raise ValueError('Identidad, muestras, decisiones o secuencia no coinciden')
        if any((folder/name).exists() for name in ('READY.DAT','NEXT.DAT')):
            raise ValueError('Quedan lotes sin confirmar')
        result.update(verified=True,sequence=done[1])
    except (OSError,ValueError) as error:
        result['error'] = str(error)
    return result


class ExperienceManager:
    """Lanza actores fijados al aprendiz y conserva auditorias por solicitud.

    No recompila ni mezcla redes: los actores reutilizan el EXE privado y
    refrescan el modelo central exclusivamente mediante el protocolo ACK.
    """

    def __init__(self, root, dosbox, executable, slot):
        self.root, self.dosbox, self.executable = Path(root),str(dosbox),Path(executable)
        self.slot = slot
        self.folder = self.root/'logs/ai'/f'W{slot:02d}'
        self.group = None
        self.history = []
        self.children = []
        self.last_poll = 0.
        self.owner = 0
        self.model_version = 10  # K sigue disponible; L usa otro protocolo de sensores.

    def _write_json(self, path, value):
        """Publicacion atomica, legible despues de cerrar DOSBox."""
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        os.replace(temporary,path)

    def _owner(self):
        owner = json.loads((self.folder/'HOST.LCK').read_text(encoding='ascii'))['token']
        lock = (self.root/'logs/ai/NAVIA.LCK').read_bytes()
        if lock != struct.pack('<8sII',b'NAVLOCK1',self.slot,owner):
            raise ValueError('La solicitud no pertenece al aprendiz activo')
        for attempt in range(100):
            try:
                data = (self.root/'logs/ai/COORD.DAT').read_bytes()
                break
            except FileNotFoundError:
                if attempt == 99:
                    raise
                time.sleep(.01)  # COORD rota por remove/rename en DOS.
        if len(data) != 26:
            raise ValueError('Coordinador incompatible')
        magic,token,slot,neural,hidden,width,stopping,checksum = struct.unpack('<8sI5hI',data)
        hashed = 2166136261
        for byte in data[:-4]:
            hashed = ((hashed ^ byte)*16777619)&0xFFFFFFFF
        if magic not in (b'NAVCOOR6',b'NAVCOOR7') or (token,slot,neural,stopping) != (owner,self.slot,1,0) or checksum != hashed:
            raise ValueError('El coordinador cambio, se detuvo o usa otro formato')
        self.model_version = 11 if magic == b'NAVCOOR7' else 10
        return owner,hidden,width

    def start(self):
        """Reserva el grupo completo antes de abrir el primer DOSBox."""
        request = self.folder/'SPAWN.REQ'
        owner,serial,workers,samples,hidden,width,model = read_packet(request,b'NAVREQ01',7)
        host_owner = json.loads((self.folder/'HOST.LCK').read_text(encoding='ascii'))['token']
        if owner != host_owner:
            # Una carpeta reutilizada puede conservar peticiones del proceso viejo.
            request.unlink(missing_ok=True)
            (self.folder/'SPAWN.ON').unlink(missing_ok=True)
            return
        if not 1 <= workers <= 15 or not 1 <= samples <= 1000000:
            raise ValueError('Cantidad de experiencias/muestras invalida')
        self.owner = owner
        self.group = dict(owner=owner,serial=serial,workers=workers,samples=samples,
                          hidden=hidden,width=width,requested_model_checksum=model,actors=[],errors=[])
        (self.folder/'SPAWN.ON').write_text(str(owner),encoding='ascii')
        try:
            if (owner,hidden,width) != self._owner():
                raise ValueError('Solicitud de otra red o sesion')
            # El checksum del snapshot puede avanzar mientras Windows arranca.
            # Verificar el formato/arquitectura actual, sin exigir pesos inmoviles.
            reader = runpy.run_path(str(Path(__file__).with_name('train_arcade_ai.py')))
            checkpoint = None
            for attempt in range(100):
                for extension in ('.Q','.BAK'):
                    try:
                        prefix = 'L' if self.model_version == 11 else 'K'
                        checkpoint = reader['checkpoint'](self.root/f'logs/ai/{prefix}{hidden}{width:02d}{extension}')
                        break
                    except (OSError,ValueError):
                        pass  # El aprendiz puede estar rotando Q/BAK en este instante.
                if checkpoint is not None:
                    break
                time.sleep(.01)
            if checkpoint is None:
                raise ValueError('No hay un checkpoint legible y verificado')
            if (checkpoint['version'],checkpoint['hidden_layers'],checkpoint['width']) != (self.model_version,hidden,width):
                raise ValueError('Modelo incompatible con la solicitud')
            for unused in range(workers):
                session = ParallelSession(self.root).__enter__()
                child = dict(session=session,process=None,bridge=None,output=None,exit_at=None)
                self.children.append(child)
                for name in ('DONE.DAT','IMPORT.DAT','ACK.DAT','SUMMARY.DAT','SPAWN.REQ','SPAWN.ON'):
                    (session.folder/name).unlink(missing_ok=True)
                (session.folder/'ACTOR.ON').write_text(str(session.token),encoding='ascii')
            workspace = Path(__file__).resolve().parents[4]
            for child in self.children:
                session = child['session']
                shutil.copy2(self.executable,session.folder/'NAVIA.EXE')
                config = session.folder/'ACTOR.CONF'
                config.write_text('[sdl]\nfullscreen=false\nautolock=false\noutput=surface\n'
                                  '[dosbox]\nmachine=vgaonly\n[cpu]\ncore=dynamic\ncycles=fixed 1000000\n',encoding='ascii')
                # BAT evita agotar el limite -c de DOSBox con las variables extra.
                batch = session.folder/'ACTOR.BAT'
                batch.write_bytes((f'set NAVIA_SLOT={session.slot}\r\nset NAVIA_TOKEN={session.token}\r\n'
                    f'set NAVIA_PARENT={owner}\r\nt:\r\n'
                    f'E:\\NAVIA.EXE --experience {samples} > E:\\RUN.LOG\r\nexit\r\n').encode('ascii'))
                command = [self.dosbox,'-noconsole','-conf',str(config)]
                for value in (f'mount a "{self.root}"',f'mount c "{self.root}"',
                              f'mount t "{workspace / "TURBOC3"}"',f'mount e "{session.folder}"','E:\\ACTOR.BAT'):
                    command.extend(['-c',value])
                child['output'] = (session.folder/'HOSTOUT.LOG').open('ab')
                child['bridge'] = LiveArcadeBridge(self.root,self.dosbox,session.folder/'NAVIA.EXE',session.slot)
                child['process'] = subprocess.Popen(command,cwd=session.folder,
                    env=dict(os.environ,SDL_VIDEODRIVER='windib'),stdout=child['output'],stderr=child['output'])
                session.attach(child['process'])
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as error:
            self.group['errors'].append(str(error))
            # Los actores ya lanzados siguen; las reservas restantes se liberan.
            for child in list(self.children):
                if child['process'] is None:
                    self._release(child)
        finally:
            request.unlink(missing_ok=True)
        self._publish_group()

    def _release(self, child):
        """Libera exclusivamente recursos creados por este supervisor."""
        if child['bridge'] is not None:
            child['bridge'].__exit__(None,None,None)
        if child['output'] is not None:
            child['output'].close()
        child['session'].__exit__(None,None,None)
        self.children.remove(child)

    def _publish_group(self):
        self._write_json(self.folder/f'GROUP{self.group["serial"]:03d}.json',self.group)

    def _finish_group(self):
        self.group['complete'] = (not self.group['errors'] and len(self.group['actors']) == self.group['workers']
                                  and all(actor['verified'] for actor in self.group['actors']))
        self._publish_group()
        self.history.append(self.group)
        actors = [actor for group in self.history for actor in group['actors']]
        values = (self.owner,len(self.history),sum(group['workers'] for group in self.history),
                  sum(actor['verified'] for actor in actors),
                  sum(group['workers']*group['samples'] for group in self.history),
                  sum(actor['imported'] for actor in actors),sum(actor['decisions'] for actor in actors),
                  sum(not group['complete'] for group in self.history))
        temporary = self.folder/'SUMMARY.TMP'
        temporary.write_bytes(protocol_packet(b'NAVSUM01',*values))
        os.replace(temporary,self.folder/'SUMMARY.DAT')
        self.group = None
        (self.folder/'SPAWN.ON').unlink(missing_ok=True)

    def tick(self):
        """No bloquear el observador mientras arrancan o terminan los actores."""
        if not self.slot or time.monotonic()-self.last_poll < .1:
            return
        self.last_poll = time.monotonic()
        if self.group is None and (self.folder/'SPAWN.REQ').exists():
            try:
                self.start()
            except (OSError,ValueError) as error:
                # Una peticion ilegible no se interpreta como un grupo exitoso.
                with (self.folder/'EXPHOST.LOG').open('a',encoding='utf-8') as output:
                    output.write(f'{error}\n')
                (self.folder/'SPAWN.REQ').unlink(missing_ok=True)
        for child in list(self.children):
            child['bridge'].tick()
            code = child['process'].poll()
            if code is None:
                continue
            child['exit_at'] = child['exit_at'] or time.monotonic()
            session = child['session']
            result = audit_experience(session.folder,session.token,self.group['samples'])
            # ACK se publica antes del recibo: tolerar la escritura final DOS.
            if not result['verified'] and time.monotonic()-child['exit_at'] < 2:
                continue
            result.update(slot=session.slot,exit_code=code)
            if not result['verified']:
                try:
                    result['console'] = (session.folder/'RUN.LOG').read_text(encoding='cp437',errors='replace')[-4000:]
                except OSError:
                    result['console'] = 'Sin RUN.LOG del actor'
            if code:
                result.update(verified=False,error=f'DOSBox termino con codigo {code}')
            self.group['actors'].append(result)
            self._release(child)
        if self.group is not None and not self.children:
            self._finish_group()

    def close(self):
        """Caida del padre: dar tiempo a persistir; no borrar colas pendientes."""
        if self.children:
            lock = self.root/'logs/ai/NAVIA.LCK'
            try:
                host = json.loads((self.folder/'HOST.LCK').read_text(encoding='ascii'))
                before = lock.stat()
                identity = struct.pack('<8sII',b'NAVLOCK1',self.slot,self.owner)
                if lock.read_bytes() == identity and host.get('dosbox_pid') and not process_alive(host['dosbox_pid']):
                    after = lock.stat()
                    if (before.st_ino,before.st_mtime_ns) == (after.st_ino,after.st_mtime_ns):
                        # Sin aprendiz, los actores publican el segundo buffer en NEXT.
                        lock.unlink()
            except (OSError,ValueError,KeyError):
                pass
        deadline = time.monotonic()+5
        for child in list(self.children):
            process = child['process']
            if process is not None:
                try:
                    process.wait(timeout=max(.01,deadline-time.monotonic()))
                except subprocess.TimeoutExpired:
                    process.terminate(); process.wait(timeout=3)
                result = audit_experience(child['session'].folder,child['session'].token,self.group['samples'])
                result.update(slot=child['session'].slot,verified=False,error='El supervisor principal termino antes de reunir el grupo')
                self.group['actors'].append(result)
            self._release(child)
        if self.group is not None:
            self.group['errors'].append('Cierre anticipado del supervisor principal')
            self._finish_group()


def run_with_live(command, *, root, executable, **options):
    """Mantiene el lanzador vivo para atender solicitudes de la ventana DOS."""
    with ParallelSession(root) as session, LiveArcadeBridge(root, command[0], executable,session.slot) as bridge:
        command = session.command(command)
        options['cwd'] = session.folder
        options.setdefault('env', dict(os.environ, SDL_VIDEODRIVER='windib'))
        with subprocess.Popen(command, **options) as process:
            session.attach(process)
            while process.poll() is None:
                bridge.tick()
                try:
                    process.wait(timeout=.05)
                except subprocess.TimeoutExpired:
                    pass
            if process.returncode:
                raise subprocess.CalledProcessError(process.returncode, command)
