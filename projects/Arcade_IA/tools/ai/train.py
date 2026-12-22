# Python: ../../../../environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Entrena NAVIA sin graficos, evalua candidatos y exporta el mejor a ARCADE."""
from __future__ import annotations
import argparse
from contextlib import contextmanager, redirect_stdout, redirect_stderr
import configparser
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
WORKSPACE=ROOT.parents[1]  # Python y toolchain compartidos con los otros proyectos.
# Estas matrices pequenas no necesitan que BLAS ocupe todos los nucleos.
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
# -I de los lanzadores locales excluye sys.path del proyecto por diseno.
sys.path.insert(0,str(WORKSPACE))


def dependencies():
    """Instala la dependencia fijada exclusivamente en el venv local existente."""
    try:
        import numpy
        if numpy.__version__=='2.3.5': return
        imported=True
    except ImportError: imported=False
    system='windows' if os.name=='nt' else 'linux'
    local=WORKSPACE/f'environments/{system}/venv'
    if Path(sys.prefix).resolve()!=local.resolve():
        raise RuntimeError('Usa tools/windows/run_python.ps1 o tools/linux/run_python.sh.')
    uv=WORKSPACE/f'environments/{system}/uv'/('uv.exe' if os.name=='nt' else 'uv')
    subprocess.run([str(uv),'pip','install','--python',sys.executable,'-r',str(ROOT/'tools/ai/requirements.txt')],check=True)
    if imported:
        # Una DLL ya importada sigue en memoria aunque uv haya cambiado el disco.
        os.execv(sys.executable,[sys.executable,'-I','-B',*sys.argv])


class ConsoleLog:
    """Conserva tambien stdout/stderr de ejecuciones en primer plano."""
    def __init__(self, console, log): self.console=console; self.log=log
    def write(self, value):
        self.console.write(value); self.log.write(value); return len(value)
    def flush(self): self.console.flush(); self.log.flush()


def write_json(path, value):
    from projects.Arcade_IA.tools.ai.network import atomic_bytes
    atomic_bytes(path,(json.dumps(value,indent=2)+'\n').encode())


@contextmanager
def writer(folder):
    """Bloqueo del SO liberado al morir el proceso: un solo aprendiz nativo."""
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/'TRAIN.LCK').open('a+b') as stream:
        if not stream.tell(): stream.write(b'1'); stream.flush()
        stream.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError('Ya hay un entrenamiento NAVIA activo. Usa --status; no necesitas seis ventanas.') from exc
        try: yield
        finally:
            stream.seek(0)
            if os.name=='nt': msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(stream,fcntl.LOCK_UN)


@contextmanager
def orderly_interrupts():
    """Ctrl+C solicita parada entre lotes, sin interrumpir pesos/replay a medias."""
    requested=[False]
    previous=signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT,lambda signum,frame: requested.__setitem__(0,True))
    try: yield requested
    finally: signal.signal(signal.SIGINT,previous)


def evaluate(learner, count=32, first=100000, policy='network'):
    """Semillas emparejadas, cero aprendizaje y partidas normales de tres vidas."""
    import numpy as np
    from projects.Arcade_IA.tools.ai.environment import Batch
    # Cada partida tiene un RNG propio: el lote no altera sus siguientes rocas.
    env=Batch(count,seed=first,independent=True,version=learner.version)
    finished=np.zeros(count,bool); changes=np.zeros(count,int); decisions=np.zeros(count,int)
    movements=np.zeros(count,int); reversals=np.zeros(count,int)
    rng=np.random.default_rng(first+4000000)
    while not finished.all():
        rows=np.flatnonzero(~finished)
        obs=env.inputs()
        actions=(np.ones(count,int) if policy=='constant' else
                 rng.integers(0,10,count) if policy=='random' else learner.actions_for(obs))
        changes[rows]+=(actions[rows]!=env.last[rows]); decisions[rows]+=1
        prior=env.last//2; current=actions//2
        movements[rows]+=(prior[rows]!=current[rows])
        reverse=((prior==1)&(current==2))|((prior==2)&(current==1))|((prior==3)&(current==4))|((prior==4)&(current==3))
        reversals[rows]+=reverse[rows]
        _,_,done=env.step(actions); finished |= done
    seconds=env.seconds
    points=env.score; dead=env.lives==0
    utility=points/100+seconds*.2-dead*5
    return dict(n=count,first_seed=first,policy=policy,seconds=float(seconds.mean()),
                points=float(points.mean()),rocks=float(env.kills.mean()),
                death_rate=float(dead.mean()),shots=float(env.shots.mean()),
                empty=float(env.empty.mean()),
                action_changes=float(changes.sum()/max(1,decisions.sum())),
                movement_changes=float(movements.sum()/max(1,decisions.sum())),
                reversals=float(reversals.sum()/max(1,decisions.sum())),
                utility=float(utility.mean()),utilities=utility.tolist())


def promote(folder, root, holdout_count):
    """Holdout nuevo reservado a promocion; fallo queda registrado por checksum."""
    import numpy as np
    from projects.Arcade_IA.tools.ai.network import Learner, atomic_bytes
    best,meta=Learner.load(folder/'BEST.npz')
    if not meta.get('eligible'): raise RuntimeError('El mejor candidato aun no supera las referencias de validacion.')
    best.export(folder/'BEST.Q')
    import hashlib
    digest=hashlib.sha256((folder/'BEST.Q').read_bytes()).hexdigest()
    path=folder/f'HOLDOUT-{digest[:16]}.json'
    if path.exists(): result=json.loads(path.read_text())
    else:
        quality=evaluate(best,holdout_count,first=900000)
        constant=evaluate(best,holdout_count,first=900000,policy='constant')
        random=evaluate(best,holdout_count,first=900000,policy='random')
        accepted=all(quality['utility']>reference['utility'] and quality['seconds']>=.9*reference['seconds']
                     for reference in (constant,random))
        result=dict(sha256=digest,accepted=accepted,quality=quality,constant=constant,random=random)
        write_json(path,result)
    if not result['accepted']: raise RuntimeError('Holdout no superado; modelo desplegado conservado.')
    ai=root/'logs/ai'; target=ai/f'NAVIA{best.version}.Q'
    backup=ai/'archive'/datetime.now().strftime('%Y%m%d-%H%M%S-before-native')
    backup.mkdir(parents=True,exist_ok=True)
    for p in (target,root/'config/NAVIA.CFG',ai/'NET.CFG'):
        if p.exists(): shutil.copy2(p,backup/p.name)
    atomic_bytes(target,(folder/'BEST.Q').read_bytes())
    # El marcador se escribe al final; NET.CFG y S*.Q no se modifican.
    atomic_bytes(root/'config/NAVIA.CFG',f'{best.version}\n'.encode('ascii'))
    write_json(ai/f'NAVIA{best.version}.VAL',result)
    print('Modelo validado desplegado. En ARCADE: Configuracion > IA > Cargar modelo.',flush=True)
    return result


class Curriculum:
    """Tandas globales y persistentes; todas las naves entrenan la misma fase."""
    names=('empty','only_green','only_red','only_armored','random')
    labels=('vacio','solo amarillos','solo rojos','solo indestructibles','mixto aleatorio')

    def __init__(self, stage_steps=4096, empty_seconds=2.0, saved=None):
        if (type(stage_steps) is not int or not 1<=stage_steps<=10000000 or
                not .6<=empty_seconds<=5):
            raise ValueError('Curriculum: pasos 1..10000000 y episodio vacio 0.6..5 segundos')
        self.stage_steps=stage_steps; self.empty_seconds=empty_seconds
        self.stage=0; self.decisions=0; self.random_seed=None
        if saved is not None:
            if (saved.get('format')!=1 or saved.get('stage_steps')!=stage_steps or
                    saved.get('empty_seconds')!=empty_seconds):
                raise ValueError('Configuracion del curriculum distinta del checkpoint; usa otra --folder.')
            self.stage=saved['stage']; self.decisions=saved['decisions']; self.random_seed=saved['random_seed']
            if (type(self.stage) is not int or not 0<=self.stage<5 or
                    type(self.decisions) is not int or self.decisions<0 or
                    (self.stage<4 and self.decisions>=stage_steps) or
                    (self.stage<4 and self.random_seed is not None) or
                    (self.stage==4 and (type(self.random_seed) is not int or
                                       not 0<=self.random_seed<2**63))):
                raise ValueError('Progreso del curriculum invalido')

    @property
    def complete(self):
        return self.stage==4

    def reset(self, env, rows):
        """La misma condicion se mantiene al terminar cada episodio de la tanda."""
        from projects.Arcade_IA.tools.ai.environment import EMPTY, ONLY_GREEN, ONLY_RED, ONLY_ARMORED
        mode=(EMPTY,ONLY_GREEN,ONLY_RED,ONLY_ARMORED,0)[self.stage]
        env.reset(rows,[mode]*len(rows),episode_seconds=self.empty_seconds if self.stage==0 else None)

    def enter(self, env):
        """Cortar escenas al cambiar de fase es truncamiento; no una muerte ficticia."""
        if self.complete:
            import numpy as np
            if self.random_seed is None: self.random_seed=secrets.randbits(63)
            env.rng=np.random.default_rng(self.random_seed)
        self.reset(env,range(env.n))

    def advance(self, decisions):
        self.decisions+=decisions
        if not self.complete and self.decisions>=self.stage_steps:
            self.stage+=1; self.decisions=0
            return True
        return False

    def snapshot(self):
        return dict(format=1,stage_steps=self.stage_steps,empty_seconds=self.empty_seconds,
                    stage=self.stage,name=self.names[self.stage],decisions=self.decisions,
                    random_seed=self.random_seed)


def train(args, settings, folder):
    import numpy as np
    from projects.Arcade_IA.tools.ai.environment import Batch
    from projects.Arcade_IA.tools.ai.network import Learner
    started=time.perf_counter()
    with writer(folder),orderly_interrupts() as stop_requested:
        (folder/'STOP').unlink(missing_ok=True)
        learner,meta=(Learner.load(folder/'LAST.npz') if (folder/'LAST.npz').exists() else
                      (Learner(seed=settings.getint('seed'),capacity=settings.getint('replay_capacity'),
                               rate=settings.getfloat('learning_rate')),{}))
        if learner.version!=9:
            raise ValueError('Modelo antiguo sin normalizar o con sensores de 360; usa native9. Se conserva el anterior.')
        seed=settings.getint('seed')+learner.decisions
        if learner.capacity!=settings.getint('replay_capacity') or learner.rate!=settings.getfloat('learning_rate'):
            raise ValueError('Replay/tasa distintos del checkpoint; usa otra --folder para un experimento nuevo.')
        env=Batch(args.environments or settings.getint('environments'),seed=seed,version=learner.version)
        if meta.get('environment'): env.restore(meta['environment'])
        curriculum=Curriculum(settings.getint('curriculum_steps',fallback=4096),
                              settings.getfloat('empty_episode_seconds',fallback=2),meta.get('curriculum'))
        if meta.get('curriculum') is not None and not meta.get('environment'):
            raise ValueError('El curriculum guardado requiere sus escenas para reanudar.')
        if meta.get('curriculum') is None:
            # Migrar conserva pesos/replay, pero inicia la secuencia solicitada una sola vez.
            curriculum.enter(env)
        if curriculum.complete:
            print(f'Curriculum: mixto aleatorio; semilla={curriculum.random_seed}; '
                  f'{curriculum.decisions} decisiones mixtas.',flush=True)
        else:
            print(f'Curriculum: {curriculum.labels[curriculum.stage]} '
                  f'({curriculum.decisions}/{curriculum.stage_steps} decisiones por tanda).',flush=True)
        n=env.n; start=learner.decisions; initial_episodes=learner.episodes
        requested=args.steps if args.steps is not None else settings.getint('steps')
        if args.episodes is not None: requested=10**15
        limit=start+requested
        interval=settings.getint('evaluate_every'); next_eval=learner.decisions+interval
        validation_count=settings.getint('validation_episodes')
        if meta.get('validation_count')!=validation_count and meta:
            raise ValueError('No cambiar semillas/cantidad de validacion dentro de una misma ejecucion guardada.')
        baselines=meta.get('baselines')
        if not baselines:
            print('Midiendo referencias en partidas normales...',flush=True)
            baselines=[evaluate(learner,validation_count,policy=p) for p in ('constant','random')]
        champion=meta.get('champion'); stale=meta.get('stale',0)
        profile=f'navia{learner.version}:{learner.margin:.3f}:softsign1'
        if meta.get('profile')!=profile and (folder/'BEST.npz').exists():
            # Una politica de seleccion distinta exige medir de nuevo el mejor,
            # aunque los pesos y sensores sigan siendo compatibles.
            previous_best,_=Learner.load(folder/'BEST.npz'); previous_best.margin=learner.margin
            champion=evaluate(previous_best,validation_count); stale=0
            eligible=all(champion['utility']>b['utility'] and champion['seconds']>=.9*b['seconds'] for b in baselines)
            shutil.copy2(folder/'BEST.npz',folder/'BEST.PREV.npz')
            previous_best.save(folder/'BEST.npz',dict(quality=champion,eligible=eligible))
            previous_best.export(folder/'BEST.Q')
        t0=started; eval_seconds=0; compute_seconds=0; loss=None; interrupted=False
        job=dict(pid=os.getpid(),state='running',started_utc=datetime.now(timezone.utc).isoformat(),
                 curriculum=curriculum.snapshot())
        write_json(folder/'STATUS.json',job)
        obs=env.inputs()
        def save():
            extra=dict(baselines=baselines,champion=champion,stale=stale,validation_count=validation_count,profile=profile,
                       environment=env.snapshot(),curriculum=curriculum.snapshot())
            learner.save(folder/'LAST.npz',extra)
            learner.export(folder/'CANDIDATE.Q')
            job.update(decisions=learner.decisions,episodes=learner.episodes,updates=learner.updates,
                       replay=learner.count,decisions_per_second=(learner.decisions-start)/max(.000001,compute_seconds),
                       wall_decisions_per_second=(learner.decisions-start)/max(.000001,time.perf_counter()-t0),
                       validation_seconds=eval_seconds,
                       decisions_this_run=learner.decisions-start,
                       champion=champion,last_loss=loss,curriculum=curriculum.snapshot())
            write_json(folder/'STATUS.json',job)
        try:
            while learner.decisions<limit:
                if stop_requested[0] or (folder/'STOP').exists(): interrupted=True; break
                if args.episodes is not None and args.episodes and learner.episodes-initial_episodes>=args.episodes: break
                compute_started=time.perf_counter()
                epsilon=max(.05,.8-.75*min(learner.decisions/200000,1))
                actions=learner.actions_for(obs,epsilon)
                nxt,reward,done=env.step(actions)
                # El limite temporal es truncamiento, no muerte: bootstrap sigue valido.
                learner.remember(obs,actions,reward,nxt,env.lives==0)
                if learner.count>=1024: loss=learner.fit(settings.getint('batch_size'))
                learner.episodes+=int(done.sum())
                learner.best_kills=max(learner.best_kills,int(env.kills.max()))
                rows=np.flatnonzero(done)
                if curriculum.advance(n):
                    curriculum.enter(env); stale=0
                    print(f'Curriculum: {curriculum.labels[curriculum.stage]}' +
                          (f"; semilla={curriculum.random_seed}" if curriculum.complete else ''),flush=True)
                elif len(rows): curriculum.reset(env,rows)
                obs=env.inputs()
                compute_seconds+=time.perf_counter()-compute_started
                episodes_finished=(args.episodes is not None and args.episodes>0 and
                                   learner.episodes-initial_episodes>=args.episodes)
                if learner.decisions>=next_eval or learner.decisions>=limit or episodes_finished:
                    begun=time.perf_counter(); quality=evaluate(learner,validation_count)
                    references=baselines if champion is None else [champion]
                    # Mejora emparejada con margen estadistico; no promover ruido marginal.
                    diffs=np.array(quality['utilities'])-np.array(references[-1]['utilities'])
                    margin=1.96*float(diffs.std(ddof=1))/np.sqrt(len(diffs)) if len(diffs)>1 else 0
                    quality_gain=diffs.mean()>margin
                    # Una alternativa mas estable puede ganar con calidad media
                    # equivalente (perdida maxima 5 %), sin exigir mas zigzags.
                    stable_gain=champion is not None and (
                        quality['movement_changes']<=.75*champion.get('movement_changes',1) and
                        quality['utility']>=champion['utility']-.05*abs(champion['utility']) and
                        quality['seconds']>=.95*champion['seconds'])
                    improved=bool(champion is None or ((quality_gain or stable_gain) and
                                  quality['seconds']>=.9*champion['seconds']))
                    eligible=all(quality['utility']>b['utility'] and quality['seconds']>=.9*b['seconds'] for b in baselines)
                    if improved:
                        champion=quality; stale=0
                        if (folder/'BEST.npz').exists(): shutil.copy2(folder/'BEST.npz',folder/'BEST.PREV.npz')
                        learner.save(folder/'BEST.npz',dict(quality=quality,eligible=eligible))
                        learner.export(folder/'BEST.Q')
                    else: stale+=1
                    eval_seconds+=time.perf_counter()-begun
                    with (folder/'METRICS.jsonl').open('a',encoding='utf-8') as log:
                        log.write(json.dumps(dict(decisions=learner.decisions,quality=quality,best=improved,
                                                  eligible=eligible,curriculum=curriculum.snapshot()))+'\n')
                    save(); next_eval=learner.decisions+interval
                    print(f"D={learner.decisions} EP={learner.episodes} R={learner.count} "
                          f"{job['decisions_per_second']:.0f} decisiones/s | "
                          f"puntos={quality['points']:.1f} tiempo={quality['seconds']:.2f}s "
                          f"muertes={quality['death_rate']:.1%} mejor={improved}",flush=True)
                    if curriculum.complete and stale>=settings.getint('patience'):
                        print('Parada por falta de mejora; mejor modelo conservado.',flush=True); break
        except KeyboardInterrupt: interrupted=True
        except Exception:
            job['state']='failed'
            raise
        finally:
            if job['state']!='failed': job['state']='stopped' if interrupted else 'finished'
            save()
        if not curriculum.complete:
            print('Curriculum pendiente: progreso guardado; al reanudar continua esta fase. '
                  'No se despliega automaticamente durante las tandas iniciales.',flush=True)
        if (curriculum.complete and settings.getboolean('auto_deploy') and not args.no_deploy and
            folder==(ROOT/'logs/ai/native9').resolve() and (folder/'BEST.npz').exists()):
            try: promote(folder,ROOT,settings.getint('holdout_episodes'))
            except RuntimeError as exc: print(str(exc),flush=True)
    return 0


def main(argv=None):
    # P/v14 usa vuelo X/Z; N/L/M y v9 quedan accesibles explicitamente.
    arguments=list(sys.argv[1:] if argv is None else argv)
    if not any(flag in arguments for flag in ('--native-v9','--native-v11','--native-v12','--native-v13')):
        dependencies()
        from projects.Arcade_IA.tools.ai.train_flight import main as flight_main
        return flight_main(arguments)
    if '--native-v13' in arguments: arguments.remove('--native-v13')
    if '--native-v9' not in arguments:
        from projects.Arcade_IA.tools.ai.train_sectors import main as sector_main
        return sector_main(arguments)
    arguments.remove('--native-v9')
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_mutually_exclusive_group()
    for name in ('status','stop','deploy','background'): actions.add_argument('--'+name,action='store_true')
    actions.add_argument('--evaluate',type=int)
    actions.add_argument('--random',type=int)
    parser.add_argument('--steps',type=int); parser.add_argument('--episodes',type=int)
    parser.add_argument('--environments',type=int)
    parser.add_argument('--folder',type=Path,default=ROOT/'logs/ai/native9')
    parser.add_argument('--config',type=Path,default=ROOT/'config/navia.ini')
    parser.add_argument('--no-deploy',action='store_true')
    parser.add_argument('--log-redirected',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args(arguments)
    folder=args.folder.resolve()
    if args.status:
        path=folder/'STATUS.json'; print(path.read_text() if path.exists() else 'Sin entrenamiento nativo guardado.'); return 0
    if args.stop:
        folder.mkdir(parents=True,exist_ok=True); (folder/'STOP').write_text('stop\n'); return 0
    dependencies()
    settings=configparser.ConfigParser(); settings.read(args.config,encoding='utf-8')
    training=settings['training']
    for name,lower,upper in [('environments',1,128),('replay_capacity',128,1000000),
                             ('batch_size',4,4096),('evaluate_every',128,10000000),
                             ('validation_episodes',2,1000),('holdout_episodes',2,1000),('patience',1,1000)]:
        if not lower<=training.getint(name)<=upper: parser.error(f'{name}: {lower}..{upper}')
    if training.getint('steps')<1 or not 0<training.getfloat('learning_rate')<=.01:
        parser.error('steps/tasa de aprendizaje invalidos')
    if training.getint('batch_size')>training.getint('replay_capacity'):
        parser.error('El lote no puede superar el replay')
    try:
        Curriculum(training.getint('curriculum_steps',fallback=4096),
                   training.getfloat('empty_episode_seconds',fallback=2))
    except ValueError as error: parser.error(str(error))
    if args.steps is not None and args.steps<1: parser.error('--steps debe ser positivo')
    if args.episodes is not None and args.episodes<0: parser.error('--episodes debe ser >=0')
    if args.environments is not None and not 1<=args.environments<=128: parser.error('--environments: 1..128')
    if args.deploy:
        with writer(folder): promote(folder,ROOT,training.getint('holdout_episodes'))
        return 0
    if args.evaluate is not None or args.random is not None:
        from projects.Arcade_IA.tools.ai.network import Learner
        count=args.evaluate if args.evaluate is not None else args.random
        if not 1<=count<=1000: parser.error('Evaluacion: 1..1000')
        learner,_=Learner.load(folder/'BEST.npz')
        print(json.dumps(evaluate(learner,count,first=500000,policy='random' if args.random else 'network'),indent=2)); return 0
    if args.background:
        folder.mkdir(parents=True,exist_ok=True)
        command=[sys.executable,'-I','-B',str(Path(__file__).resolve()),'--native-v9','--log-redirected',
                 *[v for v in arguments if v!='--background'],
                 '--folder',str(folder),'--config',str(args.config.resolve())]
        options={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {'start_new_session':True}
        with (folder/'stdout.log').open('ab') as stdout,(folder/'stderr.log').open('ab') as stderr:
            # Resolver rutas antes de separar el proceso conserva los argumentos relativos.
            process=subprocess.Popen(command,cwd=WORKSPACE,stdout=stdout,stderr=stderr,**options)
        print(f'Entrenador nativo iniciado: PID {process.pid}.'); return 0
    if args.log_redirected: return train(args,training,folder)
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/'stdout.log').open('a',encoding='utf-8') as stdout,(folder/'stderr.log').open('a',encoding='utf-8') as stderr:
        with redirect_stdout(ConsoleLog(sys.stdout,stdout)),redirect_stderr(ConsoleLog(sys.stderr,stderr)):
            return train(args,training,folder)


if __name__=='__main__':
    try: raise SystemExit(main())
    except (OSError,ValueError,RuntimeError,configparser.Error) as exc:
        print(f'Error: {exc}',file=sys.stderr); raise SystemExit(1)
