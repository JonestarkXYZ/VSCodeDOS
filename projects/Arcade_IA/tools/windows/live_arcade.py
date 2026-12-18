# Python: Windows=../../../../environments/windows/venv/Scripts/python.exe | Linux=../../../../environments/linux/venv/bin/python
"""Supervisa el observador ARCADE de una instancia NAVIA, sin tocar aprendizaje."""
from __future__ import annotations

import os
import ctypes
from ctypes import wintypes
import json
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
        for value in (f'config -set "cpu cycles={max(settings["cycles"],100000)}"',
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
