"""Entrenamiento R/v15 sin ventanas; --native-v14 conserva P anterior."""
import argparse
import configparser
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from contextlib import redirect_stdout, redirect_stderr
import numpy as np
from projects.Arcade_IA.tools.ai.flight_environment import FlightBatch
from projects.Arcade_IA.tools.ai.flight_network import FlightLearner, LEGAL_MASKS
from projects.Arcade_IA.tools.ai.network import atomic_bytes
from projects.Arcade_IA.tools.ai.sector_environment import Lessons
from projects.Arcade_IA.tools.ai.train import ROOT, WORKSPACE, writer, write_json, orderly_interrupts, ConsoleLog
from projects.Arcade_IA.tools.ai.train_sectors import ProgressDisplay, duration
from projects.Arcade_IA.tools.ai.model_catalog import publish_catalog
from projects.Arcade_IA.tools.ai.training_start import choose_start

PROFILES={14:'P14-flight-xz-y-depth-17-rays-six-keys',15:'R15-flight-proximity3-relative-xyz-causal-reward'}
PROFILE=PROFILES[14]  # Compatibilidad de metadatos del entrenamiento anterior.


def evaluate(learner,count=16,first=600000,random=False,lesson=0,cancel=lambda:False):
    """Semillas reservadas, sin exploracion ni actualizaciones; referencia aleatoria legal."""
    env=FlightBatch(count,seed=first,independent=True,version=learner.version)
    if lesson: env.reset(np.arange(count),lessons=np.full(count,lesson,np.int8))
    finished=np.zeros(count,bool); histogram=np.zeros(64,np.int64)
    rng=np.random.default_rng(first+4000000)
    while not finished.all():
        if cancel(): return None
        actions=rng.choice(LEGAL_MASKS,count) if random else learner.actions_for(env.inputs())
        histogram+=np.bincount(actions[~finished],minlength=64)
        _,_,done=env.step(actions); finished|=done
    seconds=float(env.seconds.sum())
    return dict(episodes=count,first_seed=first,points=float(env.score.mean()),points_max=int(env.score.max()),
                seconds=float(env.seconds.mean()),death_rate=float((env.lives==0).mean()),
                hits=float(env.hits.mean()),gains=float(env.gains.mean()),shield_absorbed=float(env.absorbed.mean()),
                edge_fraction=float(env.near_edge_seconds.sum()/max(seconds,.001)),
                blocked_fraction=float(env.blocked_seconds.sum()/max(seconds,.001)),
                success_rate=float(env.success.mean()),action_histogram=histogram.tolist(),
                utility=float((env.score/100+env.seconds*.2-env.hits*2-(env.lives==0)*5).mean()))


def train(args,settings,folder):
    """Guardar pesos, replay, escenas y curriculum, incluso al recibir Ctrl+C."""
    version=args.model_version; profile=PROFILES[version]; label='R/v15' if version==15 else 'P/v14'
    with writer(folder), orderly_interrupts() as interrupted:
        stop=folder/'STOP'; stop.unlink(missing_ok=True)
        if args.new and (folder/'LAST.npz').exists():
            backup=folder/'archive'/datetime.now().strftime('%Y%m%d-%H%M%S')
            backup.mkdir(parents=True)
            for name in ('LAST.npz','LAST.Q','STATUS.json','REPORT.json','REPORT.txt'):
                if (folder/name).exists(): shutil.copy2(folder/name,backup/name)
        kwargs=dict(capacity=settings.getint('replay_capacity'),rate=settings.getfloat('learning_rate'))
        meta={}; converted=False
        if args.import_model: learner=FlightLearner.import_dos(args.import_model,**kwargs)
        elif args.resume_from or (args.resume and (folder/'LAST.npz').exists()):
            learner,meta=FlightLearner.load(args.resume_from or folder/'LAST.npz')
            if meta.get('profile')!=PROFILES.get(learner.version): raise ValueError('Checkpoint de otro contrato de vuelo')
        else:
            learner=FlightLearner(seed=settings.getint('seed'),hidden=settings.getint('hidden_layers'),
                                  width=settings.getint('width'),version=version,**kwargs)
        if version==15 and learner.version==14:
            source_version=learner.version
            learner=FlightLearner.from_flight(learner,**kwargs); converted=True
            meta=dict(profile=profile,transfer=dict(version=source_version,decisions=learner.decisions,
                      source=str(args.resume_from or args.import_model)))
        if learner.version!=version: raise ValueError('Modelo de otro perfil: P14 o R15')
        count=args.environments or settings.getint('environments')
        env=FlightBatch(count,seed=settings.getint('seed'),shaping=True,version=version)
        lessons=Lessons(settings.getint('lesson_min_decisions'),settings.getfloat('lesson_success'),
                        settings.getfloat('normal_fraction'),saved=meta.get('lessons'))
        if meta.get('environment'): env.restore(meta['environment'])
        else: lessons.reset(env,np.arange(count))
        steps=settings.getint('steps') if args.steps is None else args.steps
        hours=settings.getfloat('time_hours'); started=time.perf_counter()
        deadline=started+hours*3600 if hours else float('inf')
        first=learner.decisions; first_episodes=learner.episodes
        session=datetime.now(timezone.utc).isoformat()
        next_save=started; next_show=started; next_eval=learner.decisions+settings.getint('evaluate_every')
        quality=meta.get('quality'); skills=meta.get('skills',{}); baseline=meta.get('baseline')
        measured=meta.get('evaluated_decisions'); loss=None; reason='limite de muestras'; state='running'
        start_origin='P14 ampliada: memoria nueva' if converted else 'continuacion' if meta else 'pesos importados' if args.import_model else 'desde cero'

        def cancelled():
            return interrupted[0] or stop.exists() or time.perf_counter()>=deadline

        def save(complete=False):
            extra=dict(profile=profile,transfer=meta.get('transfer'),lessons=lessons.snapshot(),environment=env.snapshot(),
                       quality=quality,skills=skills,baseline=baseline,evaluated_decisions=measured)
            learner.save(folder/'LAST.npz',extra); learner.export(folder/'LAST.Q')
            status=dict(state=state,pid=os.getpid(),version=version,profile=profile,started_utc=session,
                        decisions=learner.decisions,session_decisions=learner.decisions-first,
                        episodes=learner.episodes,elapsed_seconds=time.perf_counter()-started,
                        remaining_seconds=max(0,deadline-time.perf_counter()) if hours else None,
                        reason=reason,origin=start_origin,quality=quality,evaluated_decisions=measured)
            write_json(folder/'STATUS.json',status)
            if folder==(ROOT/f'logs/ai/native{version}').resolve():
                publish_catalog(folder,complete=complete,session=session)
                if settings.getboolean('auto_deploy') and not args.no_deploy:
                    # Publicar la ultima tanda por fecha; no cambiar sus pesos por BEST.
                    ai=ROOT/'logs/ai'
                    with writer(ai):
                        atomic_bytes(ai/f'{"R" if version==15 else "P"}{learner.hidden}{learner.width:02d}.Q',(folder/'LAST.Q').read_bytes())
                        atomic_bytes(ai/'NET.CFG',f'{learner.hidden} {learner.width} {version}\n'.encode())
                        atomic_bytes(ROOT/'config/NAVIA.CFG',f'{version}\n'.encode())
                        catalog=json.loads((ai/'MODELS.json').read_text())
                        row=next((r for r in catalog['history'] if r.get('session')==f'{folder}:{session}'),None)
                        if row: atomic_bytes(ai/'PLAY.CFG',(row['name']+'\n').encode('ascii'))

        print(f'NAVIA {label} {start_origin}: {count} simulaciones X/Z, sin ventanas. Ctrl+C guarda.',flush=True)
        states=env.inputs()
        with ProgressDisplay() as display:
            try:
                while not steps or learner.decisions-first<steps:
                    if cancelled():
                        reason='Ctrl+C' if interrupted[0] else 'parada solicitada' if stop.exists() else 'tiempo cumplido'
                        break
                    if args.episodes and learner.episodes-first_episodes>=args.episodes:
                        reason='limite de episodios'; break
                    epsilon=max(settings.getfloat('exploration_end'),settings.getfloat('exploration_start')*(1-learner.decisions/settings.getint('exploration_steps')))
                    actions=learner.actions_for(states,epsilon)
                    future,reward,done=env.step(actions); learner.remember(states,actions,reward,future,done)
                    if learner.decisions-first>=settings.getint('warmup_decisions'):
                        for unused in range(settings.getint('updates_per_train')): loss=learner.fit(settings.getint('batch_size'))
                    rows=np.flatnonzero(done); learner.episodes+=len(rows)
                    if len(rows):
                        learner.best_kills=max(learner.best_kills,int(env.kills[rows].max()))
                        lessons.reset(env,rows)
                        future[rows]=env.inputs(rows)
                    states=future
                    lessons.decisions+=count
                    now=time.perf_counter()
                    if learner.decisions>=next_eval:
                        candidate=evaluate(learner,settings.getint('validation_episodes'),cancel=cancelled)
                        if candidate is not None:
                            quality=candidate; measured=learner.decisions
                            for label,name in enumerate(('paredes','esquiva','punteria','recuperacion'),1):
                                result=evaluate(learner,settings.getint('skill_episodes'),first=700000+label*1000,lesson=label,cancel=cancelled)
                                if result is None: break
                                skills[name]=result
                            if len(skills)==4: lessons.consider(skills)
                            if baseline is None: baseline=evaluate(learner,settings.getint('validation_episodes'),random=True,cancel=cancelled)
                        next_eval=learner.decisions+settings.getint('evaluate_every')
                    now=time.perf_counter()
                    if now>=next_save:
                        save(); next_save=time.perf_counter()+settings.getfloat('save_seconds')
                    if now>=next_show:
                        elapsed=now-started; remaining=duration(max(0,deadline-now)) if hours else 'sin limite'
                        q=quality or {}; names=('paredes','esquiva','punteria','recuperacion')
                        display.update([f'Transcurrido: {duration(elapsed)} | Restante: {remaining}',
                            f'NAVIA {label} | step {learner.decisions-first} / {steps or "sin limite"} | {start_origin}',
                            f'{(learner.decisions-first)/max(elapsed,.001):.0f} muestras/s | replay {learner.count}/{learner.capacity} | perdida {loss}',
                            ('17 rayos + esfera 3X | 51 entradas | incentivo de separacion' if version==15 else '17 rayos 3D | 6 controles | feedback fijo | repaso por deficit'),
                            f'Puntos medios: {q.get("points","pendiente")} | borde: {q.get("edge_fraction","pendiente")}',
                            'Habilidades: '+', '.join(f'{name} {skills.get(name,{}).get("success_rate",0):.0%}' for name in names)])
                        next_show=now+1
            except BaseException:
                state='error'; reason='error de ejecucion'
                raise
            finally:
                # La parada nunca inicia una evaluacion ilimitada ni restaura otros pesos.
                if state!='error': state='finished'
                save(complete=state=='finished')
        report=dict(reason=reason,version=version,decisions=learner.decisions,quality=quality,
                    evaluated_decisions=measured,baseline=baseline,skills=skills)
        write_json(folder/'REPORT.json',report)
        text=f'Fin: {reason}. Pesos/replay guardados en {folder / "LAST.npz"}.\n'
        if quality:
            text+=f'Ultima evaluacion (step {measured}): media {quality["points"]:.0f} puntos, maximo observado {quality["points_max"]}, vida {quality["seconds"]:.1f} s, borde {quality["edge_fraction"]:.1%}.\n'
            text+='Medicion en episodios de 60 s; no garantiza un puntaje futuro.\n'
        else: text+='Evaluacion pendiente; aun no hay datos para juzgar la politica.\n'
        atomic_bytes(folder/'REPORT.txt',text.encode('utf-8')); print(text,flush=True)
        return 0


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_mutually_exclusive_group()
    for name in ('status','stop','background','catalog'): actions.add_argument('--'+name,action='store_true')
    actions.add_argument('--evaluate',type=int); actions.add_argument('--random',type=int); actions.add_argument('--skills',action='store_true')
    start=parser.add_mutually_exclusive_group(); start.add_argument('--new',action='store_true'); start.add_argument('--resume',action='store_true')
    parser.add_argument('--steps',type=int); parser.add_argument('--episodes',type=int); parser.add_argument('--environments',type=int)
    versions=parser.add_mutually_exclusive_group()
    versions.add_argument('--native-v14',action='store_true',help='Conservar P/v14 de 48 entradas')
    versions.add_argument('--native-v15',action='store_true',help='R/v15 de proximidad, perfil habitual')
    parser.add_argument('--folder',type=Path)
    parser.add_argument('--config',type=Path,default=ROOT/'config/navia.ini')
    parser.add_argument('--resume-from',type=Path); parser.add_argument('--import-model',type=Path)
    parser.add_argument('--no-deploy',action='store_true'); parser.add_argument('--log-redirected',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args(argv); args.model_version=14 if args.native_v14 else 15
    version=args.model_version; section=f'native{version}'
    folder=(args.folder or ROOT/f'logs/ai/{section}').resolve()
    if args.status:
        print((folder/'STATUS.json').read_text() if (folder/'STATUS.json').exists() else 'Sin entrenamiento de este perfil guardado.'); return 0
    if args.stop:
        folder.mkdir(parents=True,exist_ok=True); (folder/'STOP').write_text('stop\n'); print('Parada solicitada; se guardara el aprendizaje.'); return 0
    config=configparser.ConfigParser(); config.read(args.config,encoding='utf-8')
    if section not in config: parser.error(f'Falta [{section}] en navia.ini')
    settings=config[section]
    for name,lo,hi in (('environments',1,512),('hidden_layers',1,3),('width',4,16),('batch_size',4,4096),
                       ('replay_capacity',128,1000000),('updates_per_train',1,64),('warmup_decisions',128,1000000),
                       ('evaluate_every',128,100000000),('validation_episodes',2,128),('skill_episodes',2,128),
                       ('exploration_steps',1,1000000000),('lesson_min_decisions',1,100000000),('steps',0,1000000000),('seed',0,0xffffffff)):
        if not lo<=settings.getint(name)<=hi: parser.error(f'{name}: {lo}..{hi}')
    if not (0<settings.getfloat('learning_rate')<=.1 and 0<=settings.getfloat('time_hours')<=8760 and
            5<=settings.getfloat('save_seconds')<=3600 and 0<settings.getfloat('lesson_success')<=1 and
            .1<=settings.getfloat('normal_fraction')<=.9 and
            0<=settings.getfloat('exploration_end')<=settings.getfloat('exploration_start')<=1): parser.error('Tasa, tiempo o curriculum invalidos')
    if max(settings.getint('batch_size'),settings.getint('warmup_decisions'))>settings.getint('replay_capacity'): parser.error('Replay insuficiente')
    if args.steps is not None and args.steps<0: parser.error('--steps >= 0')
    if args.episodes is not None and args.episodes<0: parser.error('--episodes >= 0')
    if args.environments is not None and not 1<=args.environments<=512: parser.error('--environments 1..512')
    if args.catalog:
        with writer(folder): print(f'{publish_catalog(folder)} modelos publicados.'); return 0
    if args.evaluate is not None or args.random is not None or args.skills:
        learner=FlightLearner.import_dos(args.import_model) if args.import_model else FlightLearner.load(folder/'LAST.npz')[0]
        count=args.evaluate if args.evaluate is not None else args.random if args.random is not None else settings.getint('skill_episodes')
        if not 1<=count<=128: parser.error('Evaluacion: 1..128')
        result={str(label):evaluate(learner,count,lesson=label) for label in range(1,5)} if args.skills else evaluate(learner,count,random=args.random is not None)
        print(json.dumps(result,indent=2)); return 0
    choose_start(args,settings,folder)
    if args.background:
        folder.mkdir(parents=True,exist_ok=True)
        actual=list(sys.argv[1:] if argv is None else argv)
        command=[sys.executable,'-I','-B',str(ROOT/'tools/ai/train.py'),*[v for v in actual if v!='--background'],
                 '--log-redirected','--folder',str(folder),'--new' if args.new else '--resume']
        if args.resume_from: command+=['--resume-from',str(args.resume_from)]
        if args.import_model: command+=['--import-model',str(args.import_model)]
        options={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {'start_new_session':True}
        with (folder/'stdout.log').open('ab') as out,(folder/'stderr.log').open('ab') as err:
            process=subprocess.Popen(command,cwd=WORKSPACE,stdout=out,stderr=err,**options)
        print(f'NAVIA v{version} iniciado: PID {process.pid}.'); return 0
    folder.mkdir(parents=True,exist_ok=True)
    if args.log_redirected: return train(args,settings,folder)
    with (folder/'stdout.log').open('a',encoding='utf-8') as out,(folder/'stderr.log').open('a',encoding='utf-8') as err:
        with redirect_stdout(ConsoleLog(sys.stdout,out)),redirect_stderr(ConsoleLog(sys.stderr,err)):
            return train(args,settings,folder)
