# Python local: environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Entrenamiento N/v13 horizontal; M/v12 y L/v11 explicitos y aislados."""
from __future__ import annotations
import argparse
import configparser
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[2]
WORKSPACE=ROOT.parents[1]
TRAINING_PROFILE='L11-lessons6-observable-guidance-sgd'


def start_hull(source,metadata,folder,settings):
    """Crear M en carpeta nueva, con politica/feedback L conservados y respaldo inicial."""
    import numpy as np
    from projects.Arcade_IA.tools.ai.sector_network import SectorLearner
    from projects.Arcade_IA.tools.ai.feedback import RewardFeedback
    source.export(folder/'INITIAL.Q')
    learner=SectorLearner.from_sectors(source,settings.getint('replay_capacity'),
                                       settings.getfloat('learning_rate'),settings.getint('seed'))
    meta=dict(initial_sha256=hashlib.sha256((folder/'INITIAL.Q').read_bytes()).hexdigest(),
              progress=metadata.get('progress',0),transfer=dict(source='L/v11',
              decisions=source.decisions,policy_only=True,old_evidence=False))
    if metadata.get('feedback'):
        saved=RewardFeedback.continue_saved(metadata['feedback'],source.decisions,learner.decisions,project=True)
        if saved.get('anchor'):
            for group in ('weights','target'):
                saved['anchor'][group][0]=SectorLearner.expand_front_inputs(
                    np.asarray(saved['anchor'][group][0],np.float32)).tolist()
        meta['feedback']=saved
    print('M/v12: transferencia explicita desde L; pesos/feedback conservados. '
          'Replay, escenas y evaluaciones nuevos; L original intacto.',flush=True)
    return learner,meta


def start_saved(source,metadata,folder,settings,version):
    """Continuar pesos elegidos fuera de la carpeta actual, con memoria y referencias nuevas."""
    from projects.Arcade_IA.tools.ai.feedback import RewardFeedback
    if source.version==11 and version==12: return start_hull(source,metadata,folder,settings)
    if source.version!=version: raise ValueError('La IA elegida usa otros sensores/acciones; N/v13 requiere --new')
    source.export(folder/'INITIAL.Q'); source.count=source.head=0
    source.rate=settings.getfloat('learning_rate')
    meta=dict(initial_sha256=hashlib.sha256((folder/'INITIAL.Q').read_bytes()).hexdigest(),
              progress=metadata.get('progress',0),transfer=dict(source='IA elegida',policy_only=True))
    if metadata.get('feedback'):
        meta['feedback']=RewardFeedback.continue_saved(metadata['feedback'],source.decisions,
                                                       source.decisions,project=True)
    return source,meta


class TrainingStopped(Exception):
    """Interrumpir una medicion incompleta y pasar al guardado ordenado."""


def duration(seconds):
    """Horas acumuladas, sin volver a cero al superar un dia."""
    hours,rest=divmod(max(0,int(seconds)),3600)
    minutes,seconds=divmod(rest,60)
    return f'{hours:02d}:{minutes:02d}:{seconds:02d}'


def backup_training(folder,label):
    """Respaldar el estado existente antes de actualizar un contrato de entrenamiento."""
    backup=folder/'archive'/(datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f-before-')+label)
    backup.mkdir(parents=True)
    for name in ('LAST.npz','BEST.npz','BEST.PREV.npz','BEST.Q','CANDIDATE.Q','INITIAL.Q',
                 'STATUS.json','METRICS.jsonl','RESULTADO.LOG','RESULTADO.json',
                 'FEEDBACK.jsonl','FEEDBACK_BEST.json','RECOVERY.jsonl','SKILLS.npz','SKILLS.Q','ADAPTIVE.jsonl'):
        path=folder/name
        if path.exists(): shutil.copy2(path,backup/name)
    for path in folder.glob('ADAPT-*.npz'):
        shutil.copy2(path,backup/path.name)
    return backup


def migrate_lessons(learner,meta,folder):
    """Conservar la red y respaldar lessons1 antes de cambiar sus recompensas."""
    backup=backup_training(folder,'lessons2')
    import numpy as np
    # Solo paredes/recuperacion cambian de recompensa. Las demas muestras siguen validas.
    keep=np.flatnonzero((learner.lessons[:learner.count]!=1)&(learner.lessons[:learner.count]!=4))
    removed=learner.count-len(keep)
    for name in learner.replay_fields:
        field=getattr(learner,name); field[:len(keep)]=field[keep]
    learner.count=len(keep); learner.head=learner.count%learner.capacity
    meta['best_complete']=False; meta['best_eligible']=False
    print(f'Reanudando con lessons2: pesos y contadores conservados; {removed} muestras de ejercicios '
          f'con recompensa anterior retiradas. Respaldo: {backup}',flush=True)


def migrate_stability(learner,meta,folder,contract):
    """Actualizar ejercicios conservando LAST/feedback; las mediciones antiguas no son comparables."""
    import numpy as np
    backup=backup_training(folder,'lessons6-observable')
    saved_feedback=meta.get('feedback')
    projection_changed=not learner.controls_projected()
    if projection_changed: learner.project_controls(include_target=True)
    # Solo cambian recompensas de ejercicios; conservar experiencias normales del mismo perfil.
    masks=learner.actions[:learner.count]
    keep=np.flatnonzero((learner.lessons[:learner.count]==0)&((masks&5)!=5)&((masks&10)!=10))
    removed=learner.count-len(keep)
    for name in learner.replay_fields:
        field=getattr(learner,name); field[:len(keep)]=field[keep]
    learner.count=len(keep); learner.head=learner.count%learner.capacity
    learner.rate=contract['rate']
    if saved_feedback is not None:
        from projects.Arcade_IA.tools.ai.feedback import RewardFeedback
        meta['feedback']=RewardFeedback.continue_saved(saved_feedback,learner.decisions,
                                                       learner.decisions,project=projection_changed)
    if meta.get('curriculum'):
        meta['curriculum']['scores']=[0.]*4; meta['curriculum']['passes']=[0]*4
        meta['curriculum']['practice_boost']=[0.]*4
    if meta.get('adaptive'):
        # Archivar una rama pendiente antes de invalidar sus ejercicios y referencia.
        meta['adaptive'].update(reference=None,stale=0,ready=False,boosted=False,trial=None,
                                focus=None,focus_cursor=0,rejection_streak=0,last_change=learner.decisions)
    if meta.get('recovery'):
        meta['recovery']['bad_evaluations']=0; meta['recovery']['profile_count']=0
    previous=meta.get('contract',{}).get('profile')
    meta.update(contract=contract,update_credit=0,champion=None,stale=0,skill_anchor=None,skill_pending=0,
                baselines=None,skills=None,last_quality=None,quality_decisions=None,
                best_complete=False,best_eligible=False,
                migration=dict(source='LAST',backup=str(backup),profile=TRAINING_PROFILE,previous_profile=previous,
                               feedback_preserved=True))
    print(f'Actualizando a lessons6 desde LAST: pesos, feedback, contadores/RNG conservados; '
          f'{removed} muestras obsoletas retiradas. Respaldo: {backup}',flush=True)


def recover_migrated_feedback(learner,meta,folder,settings):
    """Reparar una sola vez el reinicio de feedback de la primera migracion lessons4."""
    import numpy as np
    from projects.Arcade_IA.tools.ai.feedback import RewardFeedback
    migration=meta.get('migration')
    if not migration or 'feedback_preserved' in migration: return False
    current=meta.get('feedback',{})
    if current.get('phase')!='calibration':
        # Una busqueda nueva ya terminada tiene prioridad; no retroceder su aprendizaje.
        migration['feedback_preserved']=True
        return False
    original=Path(migration['backup']).resolve()
    if not original.is_relative_to((folder/'archive').resolve()):
        raise ValueError('El respaldo de migracion no pertenece al archivo de esta carpeta')
    with np.load(original/'LAST.npz',allow_pickle=False) as data:
        previous=json.loads(str(data['meta']))
    saved=previous.get('extra',{}).get('feedback')
    if saved is None or saved.get('phase')!='final':
        # Una calibracion parcial anterior no equivale a un perfil final elegido.
        migration['feedback_preserved']=True
        return False
    backup=backup_training(folder,'feedback-resume')
    controller=RewardFeedback(learner,settings,current)
    if controller.anchor is not None:
        # Conservar la ultima politica aceptada, descartando solo la prueba inconclusa.
        controller._restore(learner)
    learner.count=0; learner.head=0
    meta['feedback']=RewardFeedback.continue_saved(saved,previous['decisions'],learner.decisions,project=True)
    meta.update(update_credit=0,champion=None,stale=0,skills=None,last_quality=None,
                quality_decisions=None,best_complete=False,best_eligible=False)
    if meta.get('curriculum'):
        meta['curriculum']['scores']=[0.]*4; meta['curriculum']['passes']=[0]*4
    migration.update(feedback_preserved=True,feedback_source=str(original),feedback_repair_backup=str(backup))
    print('Feedback final anterior recuperado del respaldo: no se repite la calibracion. '
          f'Estado previo a la reparacion: {backup}',flush=True)
    return True


def regression(quality,champion):
    """Detectar caidas emparejadas relevantes, sin reaccionar a una fluctuacion aislada."""
    import numpy as np
    differences=np.asarray(champion['utilities'])-np.asarray(quality['utilities'])
    loss=float(differences.mean())
    margin=1.96*float(differences.std(ddof=1))/np.sqrt(len(differences))
    deterioration=(quality['points']<.8*champion['points'] or
                   quality['seconds']<.9*champion['seconds'] or
                   quality['blocked_fraction']>champion['blocked_fraction']+.08 or
                   quality.get('opposed_fraction',0)>.1)
    return dict(detected=bool(loss>max(margin,.5,.25*abs(champion['utility'])) and deterioration),
                utility_loss=loss,uncertainty_margin=float(margin))


def skill_rank(results,threshold):
    """Preferir cobertura de la habilidad mas debil antes de acumular puntaje del juego."""
    scores=[results[name]['success_rate'] for name in ('paredes','esquiva','punteria','recuperacion')]
    return (min(scores),sum(value>=threshold for value in scores),sum(scores)/len(scores))


def training_quality(quality,champion):
    """Permitir aprendizaje de habilidades con un margen acotado de deterioro en el juego."""
    return (quality['blocked_fraction']<=.35 and (champion is None or
            (quality['seconds']>=.75*champion['seconds'] and
             quality['utility']>=champion['utility']-max(2.,.4*abs(champion['utility'])))))


def retains_skills(results,anchor,threshold):
    """No sustituir el ancla por otra que pierde una habilidad ya dominada."""
    return anchor is None or all(previous['success_rate']<threshold or results[name]['success_rate']>=threshold
                                 for name,previous in anchor['skills'].items())


def skill_regression(quality,results,anchor,threshold,champion):
    """Recuperar por olvido de habilidades o regresion de juego sin progreso compensatorio."""
    evidence=regression(quality,anchor['quality'])
    progressing=(skill_rank(results,threshold)>tuple(anchor['rank']) and
                 retains_skills(results,anchor,threshold) and training_quality(quality,champion))
    lost={name:dict(before=previous['success_rate'],now=results[name]['success_rate'])
          for name,previous in anchor['skills'].items()
          if previous['success_rate']>=threshold and results[name]['success_rate']<previous['success_rate']-.25}
    quality_loss=evidence['detected'] and not progressing
    evidence.update(detected=bool(quality_loss or lost),quality_regression=bool(quality_loss),
                    skills_lost=lost,skills_progressing=bool(progressing))
    return evidence


class ProgressDisplay:
    """Redibujar solo el panel propio; guardar texto legible sin escapes ANSI."""
    def __init__(self):
        self.stream=sys.stdout
        self.console=getattr(self.stream,'console',self.stream)
        self.log=getattr(self.stream,'log',None)
        self.interactive=bool(getattr(self.console,'isatty',lambda:False)())
        self.ansi=self.interactive
        self.restore_mode=None
        self.rows=0; self.last_width=0; self.last_log=None
        if self.interactive and os.name=='nt':
            # Habilitar VT en Windows; si no esta disponible, usar una sola linea.
            import ctypes
            import msvcrt
            self.ansi=False
            try:
                kernel=ctypes.WinDLL('kernel32',use_last_error=True)
                kernel.GetConsoleMode.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ulong)]
                kernel.SetConsoleMode.argtypes=[ctypes.c_void_p,ctypes.c_ulong]
                handle=msvcrt.get_osfhandle(self.console.fileno()); mode=ctypes.c_ulong()
                if kernel.GetConsoleMode(handle,ctypes.byref(mode)):
                    self.ansi=bool(kernel.SetConsoleMode(handle,mode.value|4))
                    if self.ansi: self.restore_mode=(kernel,handle,mode.value)
            except (AttributeError,OSError,ValueError):
                pass

    def update(self,lines,force=False):
        """La llamada periodica ocurre cada segundo; el historial, cada cinco."""
        now=time.perf_counter()
        if self.interactive:
            size=shutil.get_terminal_size(fallback=(100,25))
            width=max(1,size.columns-1)
            # Reservar la fila del cursor evita que el final empuje fuera el tiempo.
            height=max(1,size.lines-1)
            if self.ansi:
                # Las filas estan ordenadas por prioridad; el log conserva todas.
                visible=[line[:width] for line in lines[:height]]
                # Colorear despues del recorte; restaurar cada fila sin afectar al log.
                colors=('33','1;36','35','35','35','32','36','37','37','33','37')
                visible=[f'\x1b[{colors[index%len(colors)]}m{line}\x1b[0m' if line else ''
                         for index,line in enumerate(visible)]
                # Al reducir la terminal, no intentar subir mas alla del area visible.
                previous=min(self.rows,height)
                visible+=['']*max(0,previous-len(visible))
                prefix=f'\x1b[{previous}A' if previous else ''
                self.console.write(prefix+''.join('\r\x1b[2K'+line+'\n' for line in visible))
                self.rows=len(visible)
            else:
                text=' | '.join(lines)[:width]
                self.console.write('\r'+text+' '*max(0,min(width,self.last_width)-len(text)))
                self.last_width=len(text)
            self.console.flush()
        if force or self.last_log is None or now-self.last_log>=5:
            # ConsoleLog duplica print; escribir al log directamente evita controles.
            target=self.log if self.interactive else self.stream
            if target is not None:
                target.write('\n'.join(lines)+'\n'); target.flush()
            self.last_log=now

    def __enter__(self):
        return self

    def finish(self):
        # Dejar el ultimo panel visible antes del informe o de un posible error.
        if self.interactive and not self.ansi and self.last_width:
            self.console.write('\n'); self.console.flush()
            self.last_width=0
        if self.restore_mode:
            kernel,handle,mode=self.restore_mode
            kernel.SetConsoleMode(handle,mode)
            self.restore_mode=None

    def __exit__(self,exc_type,exc_value,traceback):
        self.finish()


def evaluate(learner,count=32,first=100000,policy='network',lesson=0,cancel=None):
    """Epsilon cero; cada semilla conserva su RNG aunque se trocee la evaluacion."""
    import numpy as np
    from projects.Arcade_IA.tools.ai.sector_environment import SectorBatch
    reports=[]; histogram=np.zeros(32,np.int64)
    for offset in range(0,count,128):
        size=min(128,count-offset)
        env=SectorBatch(size,seed=first+offset,independent=True,version=learner.version)
        if lesson: env.reset(np.arange(size),lessons=np.full(size,lesson,np.int8))
        finished=np.zeros(size,bool)
        while not finished.all():
            if cancel is not None and cancel(): raise TrainingStopped()
            actions=(np.full(size,16,np.int16) if policy=='constant' else
                     (np.array([0,2,8,16,18,24],np.int16)[env.integers(np.arange(size),0,6)]
                      if learner.version==13 else env.integers(np.arange(size),0,32).astype(np.int16)) if policy=='random' else
                     learner.actions_for(env.inputs(),epsilon=0))
            histogram+=np.bincount(actions[~finished],minlength=32)
            _,_,done=env.step(actions); finished|=done
        for row in range(size):
            seconds=float(env.seconds[row]); blocked=float(env.blocked_seconds[row])
            # No premiar estar en el centro: medir insistencia bloqueada y dano real.
            utility=float(env.kills[row])+.2*seconds-5*(env.lives[row]==0)-.5*env.hits[row]-.2*blocked
            reports.append(dict(seconds=seconds,points=int(env.score[row]),rocks=int(env.kills[row]),
                                dead=bool(env.lives[row]==0),hits=int(env.hits[row]),gains=int(env.gains[row]),
                                reached_limit=bool(env.lives[row]>0 and env.ticks[row]>=round(env.max_seconds*50)),
                                blocked_seconds=blocked,edge_seconds=float(env.near_edge_seconds[row]),
                                changes=int(env.changes[row]),reversals=int(env.reversals[row]),
                                decisions=int(env.decisions[row]),success=bool(env.success[row]),
                                shots=int(env.shots[row]),empty=int(env.empty[row]),
                                keys=env.key_counts[row].tolist(),utility=float(utility)))
    total_seconds=max(.000001,sum(r['seconds'] for r in reports))
    decisions=max(1,sum(r['decisions'] for r in reports))
    mean=lambda key:float(np.mean([r[key] for r in reports]))
    return dict(n=count,first_seed=first,policy=policy,lesson=lesson,
                seconds=mean('seconds'),points=mean('points'),rocks=mean('rocks'),
                points_min=min(r['points'] for r in reports),points_max=max(r['points'] for r in reports),
                points_median=float(np.median([r['points'] for r in reports])),
                points_per_episode=[r['points'] for r in reports],
                time_limit_seconds=env.max_seconds,time_limit_rate=mean('reached_limit'),
                death_rate=mean('dead'),hits=mean('hits'),gains=mean('gains'),
                shots=mean('shots'),empty=mean('empty'),success_rate=mean('success'),
                successes=[r['success'] for r in reports],
                blocked_fraction=sum(r['blocked_seconds'] for r in reports)/total_seconds,
                edge_fraction=sum(r['edge_seconds'] for r in reports)/total_seconds,
                movement_changes=sum(r['changes'] for r in reports)/decisions,
                reversals=sum(r['reversals'] for r in reports)/decisions,
                key_fractions=(np.array([r['keys'] for r in reports]).sum(axis=0)/decisions).tolist(),
                action_histogram=histogram.tolist(),utility=mean('utility'),
                opposed_fraction=float(sum(value for mask,value in enumerate(histogram)
                                           if (mask&5)==5 or (mask&10)==10)/decisions),
                idle_fraction=float(sum(value for mask,value in enumerate(histogram)
                                        if (mask&5) in (0,5) and (mask&10) in (0,10))/decisions),
                utilities=[r['utility'] for r in reports])


def skills(learner,count,cancel=None):
    """Escenas reservadas por habilidad; nunca se insertan en el replay."""
    from projects.Arcade_IA.tools.ai.sector_environment import LESSONS
    return {LESSONS[label]:evaluate(learner,count,first=200000+label*10000,lesson=label,cancel=cancel)
            for label in range(1,5)}


def eligible(quality,baselines):
    """Exigir utilidad y supervivencia frente a quieto/disparo y azar."""
    return (quality['blocked_fraction']<=.25 and
            all(quality['utility']>b['utility'] and quality['seconds']>=.9*b['seconds'] for b in baselines))


def improves(quality,champion):
    """Seleccion emparejada; el contador de episodios no decide la promocion."""
    import numpy as np
    if champion is None: return True
    differences=np.array(quality['utilities'])-np.array(champion['utilities'])
    margin=1.96*float(differences.std(ddof=1))/np.sqrt(len(differences))
    gain=float(differences.mean())>margin
    stable=(quality['reversals']<.75*champion['reversals'] and
            quality['utility']>=champion['utility']-.05*abs(champion['utility']))
    # Una red casi inmovil no debe fijar para siempre un techo de bloqueo del 2 %.
    wall_limit=max(.25,champion['blocked_fraction']+.02) if gain else champion['blocked_fraction']+.02
    return bool((gain or stable) and quality['seconds']>=.95*champion['seconds'] and
                quality['blocked_fraction']<=wall_limit)


def final_report(folder,learner,quality,quality_decisions,curriculum,skill_results,baselines,settings,reason,deployment,feedback=None,recovery=None,skill_anchor=None,adaptive=None):
    """Explicar resultados medidos sin confundir LAST, BEST y la red seleccionada."""
    import numpy as np
    from projects.Arcade_IA.tools.ai.train import write_json
    from projects.Arcade_IA.tools.ai.network import atomic_bytes
    snapshot=curriculum.snapshot()
    current=bool(quality is not None and quality_decisions==learner.decisions)
    if not current:
        verdict='SIN EVALUACION DEL ULTIMO ESTADO'
    elif feedback is not None and feedback.phase!='final':
        verdict='CALIBRACION DE FEEDBACK PENDIENTE; ENTRENAMIENTO FINAL AUN NO INICIADO'
    elif not curriculum.complete:
        verdict=f"APRENDIZAJE PENDIENTE: fase {snapshot['name']}"
    elif not eligible(quality,baselines):
        verdict='NO SUPERA LAS REFERENCIAS DE VALIDACION'
    else:
        verdict='CUMPLE LOS CRITERIOS DE VALIDACION; VER EVALUACION FINAL DEL MEJOR CANDIDATO'
    best=None
    if (folder/'BEST.npz').exists():
        try:
            # Leer solo metadatos; no cargar otra vez los megabytes del replay.
            with np.load(folder/'BEST.npz',allow_pickle=False) as archive:
                meta=json.loads(str(archive['meta']))
            extra=meta.get('extra',{})
            best=dict(quality=extra.get('quality'),eligible=bool(extra.get('eligible')),
                      curriculum_complete=bool(extra.get('curriculum_complete')),decisions=meta['decisions'],
                      current_rules=extra.get('contract',{}).get('profile')==TRAINING_PROFILE,
                      model=f"{ {11:'L',12:'M',13:'N'}[meta['format']]}{meta['hidden']}{meta['width']:02d}.Q",holdout=None,selected=False)
            if (folder/'BEST.Q').exists():
                digest=hashlib.sha256((folder/'BEST.Q').read_bytes()).hexdigest()
                path=folder/f"HOLDOUT-{digest}-{settings.getint('holdout_episodes')}.json"
                if path.exists():
                    holdout=json.loads(path.read_text(encoding='utf-8'))
                    if holdout.get('sha256')==digest and holdout.get('profile')==TRAINING_PROFILE:
                        best['holdout']=holdout
                target=ROOT/'logs/ai'/best['model']; selection=ROOT/'logs/ai/NET.CFG'
                if target.exists() and selection.exists():
                    shape=selection.read_text(encoding='ascii').split()
                    best['selected']=(shape==[str(meta['hidden']),str(meta['width']),str(meta['format'])] and
                                      hashlib.sha256(target.read_bytes()).hexdigest()==digest)
        except (OSError,ValueError,KeyError) as exc:
            best=dict(read_error=str(exc))
    report=dict(format=1,finished_utc=datetime.now(timezone.utc).isoformat(),reason=reason,
                verdict=verdict,decisions=learner.decisions,episodes=learner.episodes,
                feedback=feedback.summary(learner.decisions) if feedback is not None else None,
                profile=TRAINING_PROFILE,learning_rate=learner.rate,recovery=recovery,skill_anchor=skill_anchor,
                adaptive=adaptive.summary() if adaptive is not None else None,
                current_evaluation=current,evaluated_decisions=quality_decisions,quality=quality,
                curriculum=snapshot,skills=skill_results,best=best,deployment=deployment,
                scope='Simulador numerico; partidas con limite de tiempo. No garantiza puntaje futuro en ARCADE.')
    lines=['',f'RESULTADO FINAL NAVIA v{learner.version}',f'Fin: {reason}',f'Red actual: {verdict}']
    if recovery is not None:
        lines.append(f"Recuperaciones del perfil: {recovery.get('profile_count',0)} "
                     f"(historicas: {recovery['count']}); tasa efectiva: {learner.rate:g}.")
    lines.append('Ancla de habilidades: '+(f"SKILLS, medida en D={skill_anchor['decisions']}."
                 if skill_anchor else 'pendiente; no se recupera desde un BEST sin paredes dominadas.'))
    if feedback is not None and not feedback.enabled:
        lines.append('Feedback fijo: busqueda y calibracion desactivadas; coeficientes base conservados.')
    elif feedback is not None:
        summary=report['feedback']
        lines.append(f"Feedback automatico: {summary['accepted']} cambios aceptados, "
                     f"{summary['rejected']} rechazados; ultima decision: {summary['last_outcome']}.")
        lines.append('Fase: '+('calibracion inicial terminada; feedback elegido conservado.'
                               if feedback.phase=='final' else 'calibracion de feedback.'))
        coverage=(f"{summary['factors_tested']}/{summary['factors_total']}"
                  if summary['factors_tested'] is not None else 'sin conteo historico por factor')
        lines.append(f"Factores explorados: {coverage}; "
                     'el elegido es el mejor probado, no un optimo demostrado.')
        if summary['trial'] is not None:
            lines.append('Prueba de feedback pendiente; puede continuarse desde LAST, sin declararla aprobada.')
    if adaptive is not None:
        tuning=report['adaptive']
        lines.append(f"Adaptacion: {tuning['accepted']} cambios aceptados, {tuning['rejected']} descartados; "
                     f"estado: {tuning['phase']}.")
        lines.append(f"Trabajo en comparaciones: {tuning['probe_steps']:,} transiciones; "
                     f"incorporadas a la trayectoria principal: {tuning['selected_steps']:,}.")
        if tuning['proposal'] is not None:
            lines.append('Comparacion adaptativa pendiente: ramas guardadas; LAST conserva la base hasta decidir.')

    def scores(label,metrics):
        if not metrics:
            lines.append(f'{label}: sin evaluacion disponible.'); return
        maximum=metrics.get('points_max')
        minimum=metrics.get('points_min'); median=metrics.get('points_median')
        limit=metrics.get('time_limit_seconds')
        limit_text=f'{limit:g} s' if limit is not None else 'limite no registrado'
        lines.append(f"{label}: {metrics['n']} partidas sin exploracion, hasta {limit_text} por partida.")
        lines.append(f"  Puntos medios: {metrics['points']:.1f}; maximo observado: "
                     f"{maximum if maximum is not None else 'no registrado en esta evaluacion antigua'}.")
        if minimum is not None and median is not None:
            lines.append(f'  Minimo: {minimum}; mediana: {median:g}.')
        lines.append(f"  Supervivencia media: {metrics['seconds']:.2f} s; muertes: {metrics['death_rate']:.1%}; "
                     f"tiempo bloqueado en paredes: {metrics['blocked_fraction']:.1%}.")
        if 'time_limit_rate' in metrics:
            lines.append(f"  Partidas que llegan vivas al limite: {metrics['time_limit_rate']:.1%}.")
        if 'opposed_fraction' in metrics:
            lines.append(f"  Decisiones con controles opuestos: {metrics['opposed_fraction']:.1%}.")
        if 'idle_fraction' in metrics:
            lines.append(f"  Decisiones sin desplazamiento: {metrics['idle_fraction']:.1%}.")

    scores('Ultima evaluacion de LAST' if current else 'Evaluacion anterior de LAST, no del estado final',quality)
    if skill_results:
        lines.append('Ultima medicion de habilidades (acierto sin exploracion): '+', '.join(
            f"{name} {result['success_rate']:.0%}" for name,result in skill_results.items())+'.')
    if best and 'read_error' not in best:
        holdout=best['holdout']
        if not best['current_rules']:
            best_verdict='PENDIENTE: candidato anterior al contrato de entrenamiento actual'
        elif not best['curriculum_complete']:
            best_verdict='PENDIENTE: no completo las habilidades'
        elif not best['eligible']:
            best_verdict='NO APROBADO EN VALIDACION'
        elif holdout is None:
            best_verdict='VALIDADO; EVALUACION FINAL RESERVADA PENDIENTE'
        elif not holdout.get('accepted'):
            best_verdict='NO APROBADO EN EVALUACION FINAL RESERVADA'
        else:
            best_verdict='APROBADO SEGUN LOS CRITERIOS DE VALIDACION Y EVALUACION FINAL'
        best['verdict']=best_verdict
        lines.append(f'Mejor candidato: {best_verdict}.')
        scores('BEST en evaluacion final reservada' if holdout else 'BEST en validacion',
               holdout.get('quality') if holdout else best['quality'])
        lines.append('ARCADE: '+(f"seleccionado este BEST ({best['model']}); reinicia o usa Configuracion > IA > Cargar modelo."
                                 if best['selected'] else 'este BEST no esta seleccionado; el juego conserva su otra red.'))
    elif best:
        lines.append('Mejor candidato: no se pudo leer su evidencia: '+best['read_error'])
    else:
        lines.append('Mejor candidato: todavia no existe; el juego conserva su red seleccionada.')
    lines.append('Despliegue: '+deployment['message'])
    lines.append('El maximo es el observado en estas partidas; no es un techo garantizado ni el puntaje de una partida ilimitada.')
    lines.append('Resultados del simulador numerico: confirmar el comportamiento en ARCADE.')
    lines.append(f"Informe guardado: {folder/'RESULTADO.LOG'}")
    text='\n'.join(lines)+'\n'
    write_json(folder/'RESULTADO.json',report)
    atomic_bytes(folder/'RESULTADO.LOG',text.encode('utf-8'))
    print(text,flush=True)
    return report


def deploy(folder,settings,cancel=None):
    """Holdout ligado al checksum y respaldo antes de seleccionar el modelo DOS."""
    from projects.Arcade_IA.tools.ai.sector_network import SectorLearner
    from projects.Arcade_IA.tools.ai.network import atomic_bytes
    from projects.Arcade_IA.tools.ai.train import writer,write_json
    if cancel is not None and cancel(): raise TrainingStopped()
    learner,meta=SectorLearner.load(folder/'BEST.npz')
    if meta.get('contract',{}).get('profile')!=TRAINING_PROFILE:
        raise RuntimeError('Reanuda el entrenamiento para medir un candidato con el contrato actual.')
    if not learner.controls_projected():
        raise RuntimeError('El candidato no conserva el contrato de controles vinculados.')
    confirmed=meta.get('curriculum',{})
    measurements=meta.get('skills',{})
    if (meta.get('feedback',{}).get('phase')!='final' or
            not meta.get('eligible') or not meta.get('curriculum_complete') or
            not confirmed.get('complete') or
            any(measurements.get(name,{}).get('success_rate',0)<settings.getfloat('lesson_success')
                for name in ('paredes','esquiva','punteria','recuperacion'))):
        raise RuntimeError('El candidato debe completar los ejercicios y superar la validacion normal.')
    learner.export(folder/'BEST.Q')
    data=(folder/'BEST.Q').read_bytes(); digest=hashlib.sha256(data).hexdigest()
    count=settings.getint('holdout_episodes')
    path=folder/f'HOLDOUT-{digest}-{count}.json'
    result=None
    if path.exists():
        result=json.loads(path.read_text(encoding='utf-8'))
        if result.get('sha256')!=digest: raise ValueError('Evidencia holdout no corresponde al modelo')
    if result is None or result.get('profile')!=TRAINING_PROFILE:
        quality=evaluate(learner,count,first=900000,cancel=cancel)
        baselines=[evaluate(learner,count,first=900000,policy=p,cancel=cancel) for p in ('constant','random')]
        if meta.get('initial_sha256'):
            initial=folder/'INITIAL.Q'
            if hashlib.sha256(initial.read_bytes()).hexdigest()!=meta['initial_sha256']:
                raise ValueError('El respaldo inicial importado cambio; se conserva el modelo seleccionado')
            original=SectorLearner.import_dos(initial)
            reference=evaluate(original,count,first=900000,cancel=cancel); reference['policy']='imported_initial'
            baselines.append(reference)
        result=dict(profile=TRAINING_PROFILE,sha256=digest,accepted=eligible(quality,baselines),
                    quality=quality,baselines=baselines)
        write_json(path,result)
    if not result['accepted']: raise RuntimeError('Holdout no superado; se conserva el modelo seleccionado.')
    if cancel is not None and cancel(): raise TrainingStopped()
    ai=ROOT/'logs/ai'
    with writer(ai):
        if (ai/'NAVIA.LCK').exists():
            raise RuntimeError('Cierra el entrenamiento DOS antes de desplegar; sus archivos siguen en uso.')
        name=f'{ {11:"L",12:"M",13:"N"}[learner.version]}{learner.hidden}{learner.width:02d}.Q'; target=ai/name
        backup=ai/'archive'/datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f-before-native11')
        backup.mkdir(parents=True)
        for old in (target,ai/'NET.CFG',ROOT/'config/NAVIA.CFG'):
            if old.exists(): shutil.copy2(old,backup/old.name)
        if target.exists(): atomic_bytes(target.with_suffix('.BAK'),target.read_bytes())
        atomic_bytes(target,data)
        atomic_bytes(ai/'NET.CFG',f'{learner.hidden} {learner.width} {learner.version}\n'.encode('ascii'))
        # ARCADE reconoce L/v11 por NET.CFG y no lo interpreta como NAVIA9.Q.
        atomic_bytes(ROOT/'config/NAVIA.CFG',f'{learner.version}\n'.encode('ascii'))
        write_json(ai/f'{target.stem}.VAL',result)
    print(f'Modelo v{learner.version} desplegado. ARCADE: Configuracion > IA > Elegir entrenamiento.',flush=True)


def train(args,settings,folder):
    import numpy as np
    from projects.Arcade_IA.tools.ai.sector_network import SectorLearner
    from projects.Arcade_IA.tools.ai.sector_environment import SectorBatch,Lessons
    from projects.Arcade_IA.tools.ai.feedback import RewardFeedback
    from projects.Arcade_IA.tools.ai.adaptive import AdaptiveTraining
    from projects.Arcade_IA.tools.ai.model_catalog import publish_catalog
    from projects.Arcade_IA.tools.ai.train import writer,orderly_interrupts,write_json
    with writer(folder),orderly_interrupts() as stop_requested,ProgressDisplay() as display:
        started=time.perf_counter()
        started_utc=datetime.now(timezone.utc).isoformat()
        requested_steps=args.steps if args.steps is not None else settings.getint('steps')
        time_limit=(settings.getfloat('time_hours',fallback=0)*3600
                    if requested_steps==0 and args.episodes is None else 0.)
        deadline=started+time_limit if time_limit else None
        # Reservar el cierre para medir LAST, sin superar el plazo real de la tanda.
        final_reserve=min(settings.getfloat('final_evaluation_seconds',fallback=30),time_limit*.05)
        final_window=lambda: deadline is not None and time.perf_counter()>=deadline-final_reserve
        mode=('episodes' if args.episodes is not None else 'time' if deadline is not None else
              'steps' if requested_steps else 'continuous')
        finish_reason='limite de episodios' if mode=='episodes' else 'limite de decisiones'
        last_stop_poll=started; stop_file=False
        (folder/'STOP').unlink(missing_ok=True)

        def cancelled():
            """Comprobar senal/tiempo en memoria y el archivo STOP como maximo a 4 Hz."""
            nonlocal last_stop_poll,stop_file,finish_reason,last_status
            now=time.perf_counter()
            if now-last_stop_poll>=.25:
                stop_file=(folder/'STOP').exists(); last_stop_poll=now
            if stop_requested[0] or stop_file:
                finish_reason='parada solicitada'; return True
            if deadline is not None and now>=deadline:
                finish_reason='limite de tiempo'; return True
            # Mantener tambien la cuenta regresiva durante evaluaciones largas.
            if job['state']=='running' and now-last_status>=1:
                show(job.get('phase','Entrenando')); last_status=time.perf_counter()
            return False

        meta={}; checkpoint=folder/'LAST.npz'
        start_description=('DESDE CERO' if args.new else 'CONTINUAR IA GUARDADA' if args.resume_from else
                           'CONTINUAR PESOS GUARDADOS' if args.import_model else 'CONTINUAR ENTRENAMIENTO')
        if checkpoint.exists() and (args.new or (args.resume_from is not None and args.resume_from!=checkpoint) or
                                    (args.resume and args.import_model is not None)):
            backup=backup_training(folder,'inicio-elegido')
            # Solo archivos ya copiados; no tocar el bloqueo ni los logs abiertos de consola.
            for path in backup.iterdir():
                if path.is_file(): (folder/path.name).unlink(missing_ok=True)
            print(f'Estado anterior conservado en: {backup}',flush=True)
        if args.resume_from is not None and args.resume_from!=checkpoint:
            source,source_meta=SectorLearner.load(args.resume_from)
            print(f'Inicio: CONTINUAR IA GUARDADA | {args.resume_from} | memoria nueva',flush=True)
            learner,meta=start_saved(source,source_meta,folder,settings,args.model_version)
        elif checkpoint.exists():
            if args.import_model: raise ValueError('--import-model solo se usa al iniciar una carpeta nueva')
            print(f'Inicio: CONTINUAR ENTRENAMIENTO | {checkpoint} | estado completo',flush=True)
            learner,meta=SectorLearner.load(checkpoint)
        elif args.import_model:
            print(f'Inicio: CONTINUAR PESOS GUARDADOS | {args.import_model}',flush=True)
            learner=SectorLearner.import_dos(args.import_model,capacity=settings.getint('replay_capacity'),
                                            rate=settings.getfloat('learning_rate'),seed=settings.getint('seed'))
            # Copia inmutable del punto de partida para impedir promover una regresion.
            learner.export(folder/'INITIAL.Q')
            meta['initial_sha256']=hashlib.sha256((folder/'INITIAL.Q').read_bytes()).hexdigest()
            if args.model_version==12 and learner.version==11:
                learner,meta=start_hull(learner,{},folder,settings)
        else:
            print('Inicio: DESDE CERO | pesos, memoria y calibracion nuevos',flush=True)
            learner=SectorLearner(seed=settings.getint('seed'),hidden=settings.getint('hidden_layers'),
                                  width=settings.getint('width'),capacity=settings.getint('replay_capacity'),
                                  rate=settings.getfloat('learning_rate'),version=args.model_version)
            # Incluso una red nueva debe competir contra la L actualmente seleccionada.
            selection=ROOT/'logs/ai/NET.CFG'
            if selection.exists():
                values=selection.read_text(encoding='ascii').split()
                if len(values)==3 and values[2] in ('11','12','13') and (args.model_version!=13 or values[2]=='13'):
                    hidden,width=map(int,values[:2])
                    if not 1<=hidden<=3 or not 4<=width<=16:
                        raise ValueError('NET.CFG selecciona una arquitectura L/v11 invalida')
                    previous=ROOT/'logs/ai'/f'{ {"11":"L","12":"M","13":"N"}[values[2]]}{hidden}{width:02d}.Q'
                    if previous.exists():
                        reference=SectorLearner.import_dos(previous)
                        reference.export(folder/'INITIAL.Q')
                        meta['initial_sha256']=hashlib.sha256((folder/'INITIAL.Q').read_bytes()).hexdigest()
        if learner.version!=args.model_version:
            raise ValueError('Checkpoint de otros sensores/acciones; usa --native-v11/--native-v12 o --new en native13')
        count=args.environments or settings.getint('environments')
        contract=dict(profile=TRAINING_PROFILE,environments=count,
                      capacity=settings.getint('replay_capacity'),rate=settings.getfloat('learning_rate'),
                      batch=settings.getint('batch_size'),train_every=settings.getint('train_every'),
                      updates_per_train=settings.getint('updates_per_train'),
                      validation=settings.getint('validation_episodes'),holdout=settings.getint('holdout_episodes'),
                      skill_episodes=settings.getint('skill_episodes'),
                      epsilon_start=settings.getfloat('exploration_start'),epsilon_end=settings.getfloat('exploration_end'),
                      epsilon_steps=settings.getint('exploration_steps'),
                      lesson_exploration=settings.getfloat('lesson_exploration',fallback=.15),
                      wall_guidance=settings.getfloat('wall_guidance',fallback=.25),
                      dodge_guidance=settings.getfloat('dodge_guidance',fallback=.25),
                      recovery_guidance=settings.getfloat('recovery_guidance',fallback=.25),
                      recovery_patience=settings.getint('recovery_patience',fallback=3),
                      recovery_min_rate=settings.getfloat('recovery_min_rate',fallback=.0005))
        if learner.version==13:
            contract.update(aim_guidance=settings.getfloat('aim_guidance',fallback=.25),
                            recovery_cooldown_steps=settings.getint('recovery_cooldown_steps',fallback=10000000),
                            recovery_max_per_anchor=settings.getint('recovery_max_per_anchor',fallback=2),
                            recovery_rate_decay=settings.getfloat('recovery_rate_decay',fallback=1.))
        old_profile=meta.get('contract',{}).get('profile')
        migrate=old_profile in ('L11-lessons1-sgd-batch','L11-lessons2-sgd-batch',
                               'L11-lessons3-feedback-sgd-batch','L11-lessons4-projected-stable-sgd',
                               'L11-lessons5-guided-skills-sgd')
        if meta.get('contract') is not None and meta['contract']!=contract and not migrate:
            raise ValueError('Configuracion distinta del checkpoint L/v11; usa otra --folder.')
        if learner.capacity!=contract['capacity']:
            raise ValueError('Capacidad distinta del checkpoint; usa otra --folder.')
        feedback_repaired=recover_migrated_feedback(learner,meta,folder,settings)
        if migrate:
            migrate_stability(learner,meta,folder,contract)
        elif not contract['recovery_min_rate']<=learner.rate<=contract['rate']:
            raise ValueError('Tasa efectiva del checkpoint fuera de los limites configurados.')
        elif not checkpoint.exists():
            # INITIAL.Q conserva el modelo original; solo la nueva politica se proyecta.
            learner.project_controls(include_target=True)
        learner.wall_guidance=contract['wall_guidance']
        learner.dodge_guidance=contract['dodge_guidance']
        learner.recovery_guidance=contract['recovery_guidance']
        learner.aim_guidance=contract.get('aim_guidance',0.)
        feedback=RewardFeedback(learner,settings,meta.get('feedback'))
        if not learner.controls_projected():
            raise ValueError('El checkpoint actual no conserva los controles vinculados.')
        env=SectorBatch(count,seed=settings.getint('seed'),shaping=True,version=learner.version)
        env.feedback=dict(feedback.factors)
        curriculum=Lessons(settings.getint('lesson_min_decisions'),settings.getfloat('lesson_success'),
                           settings.getfloat('normal_fraction'),meta.get('curriculum'))
        if checkpoint.exists():
            if not meta.get('environment'): raise ValueError('Faltan escenas para reanudar LAST.npz')
            env.restore(meta['environment'])
            if migrate or feedback_repaired: curriculum.reset(env,np.arange(count))
        else: curriculum.reset(env,np.arange(count))
        progress=int(meta.get('progress',0)); credit=int(meta.get('update_credit',0))
        champion=meta.get('champion'); stale=int(meta.get('stale',0))
        best_eligible=bool(meta.get('best_eligible',False))
        skill_anchor=meta.get('skill_anchor'); skill_pending=int(meta.get('skill_pending',0))
        recovery=dict(meta.get('recovery') or dict(count=0,bad_evaluations=0,last_event=None))
        recovery.setdefault('profile_count',0)
        baselines=meta.get('baselines')
        start=learner.decisions; episodes_start=learner.episodes
        limit=start+requested_steps if mode=='steps' else None
        interval=settings.getint('evaluate_every'); next_evaluation=progress+interval
        compute_seconds=0.; validation_seconds=0.; loss=None; skill_results=meta.get('skills')
        last_quality=meta.get('last_quality'); quality_decisions=meta.get('quality_decisions')
        adaptive=AdaptiveTraining(settings,folder,TRAINING_PROFILE,learner.decisions,time_limit,meta.get('adaptive'))
        adaptive.cleanup()  # Retomar una limpieza posterior a un LAST ya confirmado.
        if feedback.restored_on_load:
            last_quality=None; quality_decisions=None; skill_results=None
            curriculum.passes=[0]*4; curriculum.scores=[0.]*4
        last_save=time.perf_counter(); last_status=last_save; last_status_warning=None
        feedback_published=False; last_feedback_warning=None
        job=dict(state='running',pid=os.getpid(),version=learner.version,profile=TRAINING_PROFILE,environments=count,
                 start_mode=start_description,
                 started_utc=started_utc,headless=True,mode=mode,time_limit_seconds=time_limit)
        stopped=False

        def status():
            nonlocal last_status_warning
            # El objetivo es por ejecucion; una reanudacion conserva el total historico.
            completed=learner.decisions-start
            episodes_completed=learner.episodes-episodes_start
            elapsed=time.perf_counter()-started
            target=requested_steps if mode=='steps' else args.episodes if mode=='episodes' else time_limit
            done=completed if mode=='steps' else episodes_completed if mode=='episodes' else elapsed
            job.update(decisions=learner.decisions,decisions_this_run=learner.decisions-start,
                       steps_completed=completed,steps_target=target if mode=='steps' else None,
                       episodes_this_run=episodes_completed,episodes_target=args.episodes,
                       elapsed_seconds=elapsed,
                       time_remaining_seconds=max(0.,time_limit-elapsed) if deadline is not None else None,
                       progress_percent=min(100.,100.*done/target) if target else None,
                       episodes=learner.episodes,updates=learner.updates,replay=learner.count,
                       decisions_per_second=(learner.decisions-start)/max(.000001,compute_seconds),
                       wall_decisions_per_second=(learner.decisions-start)/max(.000001,time.perf_counter()-started),
                       validation_seconds=validation_seconds,last_loss=loss,champion=champion,
                       wall_guidance=learner.wall_guidance,wall_guidance_loss=learner.last_guidance_loss,
                       skill_anchor=skill_anchor,skill_pending=skill_pending,
                       last_evaluation=last_quality,evaluated_decisions=quality_decisions,
                       curriculum=curriculum.snapshot(),skills=skill_results,
                       feedback=feedback.summary(learner.decisions),
                       adaptive=adaptive.summary(),
                       learning_rate=learner.rate,recovery=recovery,
                       exploration=max(contract['epsilon_end'],contract['epsilon_start']-
                                       (contract['epsilon_start']-contract['epsilon_end'])*
                                       min(progress/contract['epsilon_steps'],1)))
            job['lesson_exploration']=max(job['exploration'],contract['lesson_exploration'])
            job['status_write_pending']=False
            try:
                write_json(folder/'STATUS.json',job)
            except OSError as exc:
                if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32,33): raise
                # STATUS es telemetria: su bloqueo no debe detener el aprendiz ni LAST.
                job['status_write_pending']=True
                job['status_write_failures']=job.get('status_write_failures',0)+1
                now=time.perf_counter()
                if last_status_warning is None or now-last_status_warning>=60:
                    print(f'AVISO: STATUS.json bloqueado por Windows; el aprendizaje continua y '
                          f'se reintentara actualizar el estado. {exc}',file=sys.stderr,flush=True)
                    last_status_warning=now

        def show(phase,force=False):
            """Un step es una transicion individual, no una iteracion del lote."""
            job['phase']=phase; status()
            step=f"Step: {job['steps_completed']:,}"
            if job['steps_target'] is not None:
                step+=f" / {job['steps_target']:,} ({job['progress_percent']:.1f}%)"
            elif mode=='episodes' and args.episodes:
                step+=f" | Episodios: {job['episodes_this_run']:,} / {args.episodes:,} ({job['progress_percent']:.1f}%)"
            elif mode=='episodes':
                step+=' | Sin limite de episodios'
            else:
                step+=' | Sin limite de decisiones'
            timer=(f"Tiempo restante: {duration(job['time_remaining_seconds'])} ({job['progress_percent']:.1f}%) | "
                   if deadline is not None else '')+f"Transcurrido: {duration(job['elapsed_seconds'])}"
            quality=last_quality
            measurement=(f"Ultima evaluacion (D={quality_decisions}): puntos={quality['points']:.1f} "
                         f"vida={quality['seconds']:.1f}s pared={quality['blocked_fraction']:.1%}"
                         if quality else 'Ultima evaluacion: pendiente')
            if quality and 'idle_fraction' in quality: measurement+=f" quieto={quality['idle_fraction']:.1%}"
            coverage=(f"{job['feedback']['factors_tested']}/{job['feedback']['factors_total']}"
                      if job['feedback']['factors_tested'] is not None else 'sin conteo historico')
            # Exponer la busqueda conservada sin iniciarla otra vez al reanudar.
            search=job['feedback']; chosen=search['accepted_factors']
            labels=dict(wall='pared',hit='impacto',death='muerte',kill='roca',heal='cura',
                        dodge='esquiva',empty='sin balas',shot='disparo',lesson='ejercicio')
            if len(set(chosen.values()))==1:
                factors=f"Feedback elegido: los {len(chosen)} coeficientes en x{next(iter(chosen.values())):g}"
            else:
                factors='Feedback elegido: '+', '.join(f'{labels[name]} x{value:g}' for name,value in chosen.items())
            counts=f"{search['accepted']} aceptados, {search['rejected']} rechazados"
            feedback_lines=[f"Feedback elegido guardado: {counts} en calibracion | Factores explorados: {coverage}",factors]
            if not feedback.enabled:
                feedback_lines=['Feedback fijo | Calibracion desactivada',factors]
            if feedback.phase=='calibration':
                completed=search['accepted']+search['rejected']
                trial=search['trial']
                adjustment=(f"Ajuste: {labels[trial['name']]} x{trial['before']:g} -> x{trial['after']:g}"
                            if trial is not None else 'Ajuste: referencia pendiente')
                adjustment+=f" | Faltan {search['steps_remaining']:,} steps"
                if search['calibration_time_remaining'] is not None:
                    adjustment+=f" | Calibracion restante: {duration(search['calibration_time_remaining'])}"
                feedback_lines=[f"Calibrando feedback: {completed}/{search['trial_limit']} pruebas | {counts}",
                                adjustment,factors]
            # Tiempo y feedback preceden los detalles para terminales de poca altura.
            tuning=job['adaptive']; proposal=tuning['proposal']
            adaptive_lines=[f"Adaptacion: {tuning['phase']} | Sin avance: {tuning['stale']}/{tuning['patience']} | "
                            f"Cambios: {tuning['accepted']} aceptados, {tuning['rejected']} descartados"]
            if tuning['focus']:
                adaptive_lines[0]+=f" | Refuerzo: {tuning['focus']}"
            if proposal is not None:
                adaptive_lines.append(f"Prueba {proposal['name']}: {proposal['before']:g} -> {proposal['after']:g} | "
                                      f"Bloque: {tuning['branch_steps']:,}/{tuning['branch_target']:,} steps | "
                                      f"Presupuesto: {duration(tuning['remaining_seconds'])}")
            details=[*adaptive_lines,*feedback_lines] if proposal is not None else [*feedback_lines,*adaptive_lines]
            display.update([timer,f'{step} | {phase} | NAVIA { {11:"L/v11",12:"M/v12",13:"N/v13"}[learner.version]}',
                            f"Inicio: {job['start_mode']}",*details,
                            'Aciertos: '+', '.join(f'{name} {score:.0%}' for name,score in
                                zip(('paredes','esquiva','punteria','recuperacion'),curriculum.scores)),
                            f"{job['decisions_per_second']:.0f} decisiones/s | Replay: {learner.count:,} / {learner.capacity:,}",
                            measurement,
                            f"Total historico: {learner.decisions:,} decisiones | {learner.episodes:,} episodios",
                            f"Exploracion: {job['exploration']:.1%} (ejercicios {job['lesson_exploration']:.1%}) | "
                            f"Fase: {job['curriculum']['name']}",
                            f"Tasa efectiva: {learner.rate:g} | Recuperaciones del perfil: {recovery['profile_count']}",
                            f"Ancla de habilidades: {'SKILLS' if skill_anchor else 'pendiente de paredes dominadas'} | "
                            f"Guias paredes/esquiva/vida/punteria: {learner.wall_guidance:g}/"
                            f"{learner.dodge_guidance:g}/{learner.recovery_guidance:g}/{learner.aim_guidance:g}"],force=force)

        def publish_feedback():
            """Publicar el perfil elegido; si esta bloqueado, LAST conserva los mismos datos."""
            nonlocal feedback_published,last_feedback_warning
            if feedback.phase!='final' or feedback_published: return
            try:
                write_json(folder/'FEEDBACK_BEST.json',dict(format=1,profile=TRAINING_PROFILE,
                           factors=dict(feedback.accepted),quality=feedback.baseline,
                           historical_quality=feedback.historical_baseline,
                           adaptive=adaptive.summary(),
                           search=feedback.summary(learner.decisions),config=feedback.config,
                           scope=('Feedback fijo; calibracion desactivada por configuracion.' if not feedback.enabled else
                                  'Perfil conservado tras ajustes adaptativos; evidencia en ADAPTIVE.jsonl y LAST.'
                                  if adaptive.state['accepted'] else
                                  'Perfil elegido; referencia historica de otra politica o feedback, sin aprobacion actual.'
                                  if feedback.historical_baseline is not None and feedback.baseline is None else
                                  'Mejor conjunto probado; evaluacion fija, sin garantia de optimo global.'
                                  if feedback.baseline is not None else 'Feedback base sin calibracion completa.')))
            except OSError as exc:
                now=time.perf_counter()
                if last_feedback_warning is None or now-last_feedback_warning>=60:
                    print(f'AVISO: FEEDBACK_BEST.json pendiente de publicar; conservado en LAST. {exc}',
                          file=sys.stderr,flush=True)
                    last_feedback_warning=now
            else:
                feedback_published=True

        def catalog(complete=False):
            """La lista del juego es auxiliar; un bloqueo no pierde el entrenamiento."""
            if folder!=(ROOT/f'logs/ai/native{learner.version}').resolve(): return
            try:
                job['catalog_models']=publish_catalog(folder,complete=complete,session=started_utc)
                job.pop('catalog_warning',None)
            except (OSError,ValueError,RuntimeError) as exc:
                job['catalog_warning']=str(exc)
                print(f'AVISO: catalogo ARCADE pendiente; LAST conserva el aprendizaje. {exc}',
                      file=sys.stderr,flush=True)

        def save():
            extra=dict(contract=contract,curriculum=curriculum.snapshot(),environment=env.snapshot(),
                       progress=progress,update_credit=credit,champion=champion,stale=stale,
                       baselines=baselines,skills=skill_results,best_complete=meta.get('best_complete',False),
                       best_eligible=best_eligible,
                       feedback=feedback.snapshot(),
                       adaptive=adaptive.snapshot(),
                       recovery=dict(recovery),migration=meta.get('migration'),
                       transfer=meta.get('transfer'),
                       skill_anchor=skill_anchor,skill_pending=skill_pending,
                       initial_sha256=meta.get('initial_sha256'),last_quality=last_quality,
                       quality_decisions=quality_decisions)
            learner.save(checkpoint,extra); learner.export(folder/'CANDIDATE.Q')
            publish_feedback(); catalog(); status()

        def measure_adaptive(candidate,episodes,first,cancel):
            """Semillas de ajuste separadas; la aprobacion mantiene su holdout intacto."""
            quality=evaluate(candidate,episodes,first=first,cancel=cancel)
            measured={name:evaluate(candidate,episodes,first=600000+(first-400000)+label*60000,
                                    lesson=label,cancel=cancel)
                      for label,name in enumerate(('paredes','esquiva','punteria','recuperacion'),1)}
            return dict(quality=quality,skills=measured)

        def run_adaptive():
            """Adoptar una rama completa y confirmar su seleccion en el mismo LAST."""
            nonlocal learner,env,curriculum,progress,credit,loss,obs,compute_seconds,next_evaluation
            nonlocal last_quality,quality_decisions,skill_results,skill_anchor,skill_pending,feedback_published
            nonlocal stale
            begun=time.perf_counter()
            try:
                selected=adaptive.run(learner,env,curriculum,progress,credit,feedback,contract,
                                      settings.getint('warmup_decisions'),settings.getfloat('save_seconds'),
                                      measure_adaptive,cancelled,save,
                                      lambda phase:show(phase,force=True),TrainingStopped,final_window=final_window)
            finally:
                compute_seconds+=time.perf_counter()-begun
            if selected is not None:
                learner=selected['learner']; extra=selected['extra']
                changed=extra['factors']!=feedback.accepted
                feedback.adopt_final(extra['factors'])
                env.restore(extra['environment']); env.feedback=dict(feedback.factors)
                curriculum=Lessons(settings.getint('lesson_min_decisions'),settings.getfloat('lesson_success'),
                                   settings.getfloat('normal_fraction'),extra['curriculum'])
                progress=extra['progress']; credit=extra['credit']; obs=env.inputs(); loss=None
                stale=0
                # Las mediciones de ajuste no sustituyen la validacion normal ni sus anclas.
                last_quality=None; quality_decisions=None; skill_results=None
                curriculum.scores=[0.]*4; curriculum.passes=[0]*4; skill_pending=0
                if changed:
                    skill_anchor=None; feedback_published=False
                recovery['bad_evaluations']=0
                next_evaluation=progress
            adaptive.complete(learner.decisions)
            save(); adaptive.cleanup(); show('Entrenando',force=True)

        print(f'NAVIA v{learner.version}: {count} simulaciones numericas, un aprendiz, replay {learner.capacity}.',flush=True)
        print('Sin ventanas. Ctrl+C guarda; --status consulta; --stop solicita parada.',flush=True)
        if not feedback.enabled:
            print('Feedback fijo: sin calibracion. Repaso por deficit activo; ramas desactivadas.'
                  if not adaptive.probes else 'Feedback fijo: sin calibracion; adaptacion segun INI.',flush=True)
        else:
            print(f"Feedback {'reanudado' if meta.get('feedback') else 'nuevo'}: fase {feedback.phase}; "
                  f"{feedback.accepted_trials+feedback.rejected_trials}/{feedback.config['trials']} pruebas; "
                  f"tiempo activo conservado {duration(feedback.calibration_seconds)}.",flush=True)
        if deadline is not None: print(f'Limite real de esta ejecucion: {duration(time_limit)}; guardado al vencer.',flush=True)
        obs=env.inputs()
        try:
            if baselines is None:
                show('Midiendo referencias sin aprendizaje',force=True)
                measured=[evaluate(learner,contract['validation'],policy=p,cancel=cancelled)
                          for p in ('constant','random')]
                if meta.get('initial_sha256'):
                    reference=SectorLearner.import_dos(folder/'INITIAL.Q')
                    initial=evaluate(reference,contract['validation'],cancel=cancelled)
                    initial['policy']='previous_model'; measured.append(initial)
                baselines=measured
            if feedback.reference_pending and not feedback.expired():
                show('Actualizando referencia de feedback; bloque conservado',force=True)
                begun=time.perf_counter()
                try:
                    feedback.refresh_reference(learner,lambda:[
                        evaluate(learner,feedback.config['episodes'],first=300000+index*10000,cancel=cancelled)
                        for index in range(feedback.config['rounds'])])
                finally:
                    validation_seconds+=time.perf_counter()-begun
            show('Entrenando',force=True)
            while limit is None or learner.decisions<limit:
                now=time.perf_counter()
                if cancelled():
                    stopped=finish_reason!='limite de tiempo'; break
                if args.episodes and learner.episodes-episodes_start>=args.episodes: break
                if final_window():
                    show('Evaluacion final antes del cierre',force=True)
                    begun=time.perf_counter()
                    try:
                        quality=evaluate(learner,contract['validation'],cancel=cancelled)
                        measured_skills=skills(learner,contract['skill_episodes'],cancel=cancelled)
                        if cancelled(): raise TrainingStopped()
                    finally:
                        validation_seconds+=time.perf_counter()-begun
                    last_quality=quality; quality_decisions=learner.decisions; skill_results=measured_skills
                    curriculum.consider(skill_results)
                    finish_reason='limite de tiempo; evaluacion final completada'
                    break
                # Continuar primero una prueba parcial; no dejar que su base quede atras.
                if feedback.phase=='final' and adaptive.wants_trial() and (adaptive.available() or
                        adaptive.state['trial'] is not None):
                    remaining=limit-learner.decisions if limit is not None else None
                    pending=adaptive.state['trial']
                    branch_steps=(pending['steps'] if pending is not None else min(10000000,
                                  adaptive.config['steps']*2**min(2,adaptive.state['rejection_streak']//4)))
                    needed=((branch_steps+count-1)//count)*count
                    bounded_out=bool(args.episodes) or (remaining is not None and remaining<needed)
                    feedback_disabled=(pending is not None and pending['proposal']['kind']=='feedback' and
                                       not feedback.enabled)
                    if (bounded_out or feedback_disabled) and pending is not None:
                        adaptive.cancel_pending(learner.decisions); save(); adaptive.cleanup()
                    elif not bounded_out:
                        run_adaptive()
                        continue
                begun=time.perf_counter()
                epsilon=max(contract['epsilon_end'],contract['epsilon_start']-
                            (contract['epsilon_start']-contract['epsilon_end'])*min(progress/contract['epsilon_steps'],1))
                exploration=np.where(env.lesson>0,max(epsilon,contract['lesson_exploration']),epsilon)
                actions=learner.actions_for(obs,exploration)
                nxt,reward,done=env.step(actions)
                # L/v11 DOS trata el limite de episodio como terminal; conservar ese objetivo.
                learner.remember(obs,actions,reward,nxt,done,env.lesson)
                progress+=count; curriculum.decisions+=count; credit+=count
                if learner.count>=max(contract['batch'],settings.getint('warmup_decisions')):
                    while credit>=contract['train_every']:
                        for unused in range(contract['updates_per_train']): loss=learner.fit(contract['batch'])
                        credit-=contract['train_every']
                else:
                    # El calentamiento no crea una deuda de ajustes al completarse.
                    credit%=contract['train_every']
                learner.episodes+=int(done.sum())
                learner.best_kills=max(learner.best_kills,int(env.kills.max()))
                rows=np.flatnonzero(done)
                if len(rows): curriculum.reset(env,rows)
                # step ya calculo sensores: recalcular solo las filas que se reiniciaron.
                obs=nxt
                if len(rows): obs[rows]=env.inputs(rows)
                compute_seconds+=time.perf_counter()-begun
                if cancelled():
                    stopped=finish_reason!='limite de tiempo'; break
                if feedback.ready(learner.decisions):
                    show('Evaluando ajuste de feedback',force=True)
                    if feedback.expired():
                        event=feedback.finish(learner)
                    else:
                        begun=time.perf_counter()
                        try:
                            # 300000..370000 estan separados de validacion/habilidades/holdout.
                            measured_feedback=[evaluate(learner,feedback.config['episodes'],
                                                        first=300000+index*10000,cancel=cancelled)
                                               for index in range(feedback.config['rounds'])]
                            if cancelled(): raise TrainingStopped()
                        finally:
                            validation_seconds+=time.perf_counter()-begun
                        event=feedback.observe(learner,measured_feedback)
                    event.update(profile=TRAINING_PROFILE,started_utc=started_utc)
                    env.feedback=dict(feedback.factors); credit=0; loss=None; learner.last_guidance_loss=None
                    if event['restored']:
                        last_quality=None; quality_decisions=None; skill_results=None
                        curriculum.passes=[0]*4; curriculum.scores=[0.]*4
                    recovery['bad_evaluations']=0
                    # El guardado final conserva tambien el controlador si falla el registro auxiliar.
                    try:
                        with (folder/'FEEDBACK.jsonl').open('a',encoding='utf-8') as log:
                            log.write(json.dumps(event)+'\n')
                    except OSError as exc:
                        print(f'AVISO: no se pudo escribir FEEDBACK.jsonl; la busqueda se conserva en LAST. {exc}',
                              file=sys.stderr,flush=True)
                    save(); last_save=time.perf_counter(); next_evaluation=progress
                    show('Entrenando',force=True)
                ending=((limit is not None and learner.decisions>=limit) or
                        bool(args.episodes and learner.episodes-episodes_start>=args.episodes))
                if progress>=next_evaluation or ending:
                    show('Evaluando red sin exploracion',force=True)
                    begun=time.perf_counter()
                    try:
                        quality=evaluate(learner,contract['validation'],cancel=cancelled)
                        show('Evaluando habilidades',force=True)
                        measured_skills=skills(learner,contract['skill_episodes'],cancel=cancelled)
                        if cancelled(): raise TrainingStopped()
                    finally:
                        validation_seconds+=time.perf_counter()-begun
                    # Publicar juntas las mediciones: una interrupcion no mezcla dos redes.
                    last_quality=quality; quality_decisions=learner.decisions
                    skill_results=measured_skills
                    advanced=curriculum.consider(skill_results)
                    if feedback.phase=='final': adaptive.observe(quality,skill_results,curriculum,learner.decisions)
                    if advanced:
                        curriculum.reset(env,np.arange(count)); obs=env.inputs(); stale=0
                    accepted=eligible(quality,baselines)
                    previous_complete=bool(meta.get('best_complete',False))
                    complete=curriculum.complete
                    # Priorizar candidatos aptos sin sobrescribir uno ya aprobado con otro incompleto.
                    rank=(complete and accepted,accepted)
                    previous_rank=(previous_complete and best_eligible,best_eligible)
                    better=(feedback.phase=='final' and
                            (rank>previous_rank or (rank==previous_rank and improves(quality,champion))))
                    if better:
                        champion=quality; stale=0; best_eligible=accepted
                        if (folder/'BEST.npz').exists(): shutil.copy2(folder/'BEST.npz',folder/'BEST.PREV.npz')
                        learner.save(folder/'BEST.npz',dict(quality=quality,eligible=accepted,
                                                           curriculum_complete=complete,contract=contract,
                                                           curriculum=curriculum.snapshot(),skills=skill_results,
                                                           feedback=feedback.summary(learner.decisions),
                                                           initial_sha256=meta.get('initial_sha256')))
                        learner.export(folder/'BEST.Q'); meta['best_complete']=complete
                    else: stale+=1
                    if feedback.phase=='final':
                        candidate_rank=skill_rank(skill_results,curriculum.threshold)
                        candidate_ok=(skill_results['paredes']['success_rate']>=curriculum.threshold and
                                      retains_skills(skill_results,skill_anchor,curriculum.threshold) and
                                      training_quality(quality,champion) and
                                      (skill_anchor is None or candidate_rank>tuple(skill_anchor['rank']) or
                                       (candidate_rank==tuple(skill_anchor['rank']) and
                                        improves(quality,skill_anchor['quality']))))
                        skill_pending=skill_pending+1 if candidate_ok else 0
                        if skill_pending>=2:
                            # Esta ancla exige paredes dominadas; BEST sigue reservado al resultado del juego.
                            candidate_anchor=dict(rank=list(candidate_rank),quality=quality,skills=skill_results,
                                                  decisions=learner.decisions,curriculum=curriculum.snapshot())
                            learner.save(folder/'SKILLS.npz',dict(contract=contract,**candidate_anchor,
                                         feedback=feedback.summary(learner.decisions)))
                            learner.export(folder/'SKILLS.Q')
                            # Publicar la referencia en LAST solo cuando el archivo ya existe completo.
                            skill_anchor=candidate_anchor
                            skill_pending=0
                    with (folder/'METRICS.jsonl').open('a',encoding='utf-8') as log:
                        log.write(json.dumps(dict(profile=TRAINING_PROFILE,decisions=learner.decisions,
                                                  quality=quality,skills=skill_results,
                                                  curriculum=curriculum.snapshot(),best=better,eligible=accepted,
                                                  learning_rate=learner.rate,
                                                  skill_anchor_decisions=(skill_anchor or {}).get('decisions')))+'\n')
                    if feedback.phase=='final' and skill_anchor is not None:
                        evidence=skill_regression(quality,skill_results,skill_anchor,curriculum.threshold,champion)
                        if learner.version==13:
                            # El olvido aislado se trata con repaso, sin borrar aprendizaje nuevo.
                            # Restaurar exige tambien deterioro significativo del juego.
                            evidence['detected']=evidence['quality_regression']
                            if recovery.get('anchor_decisions')!=skill_anchor['decisions']:
                                recovery.update(anchor_decisions=skill_anchor['decisions'],anchor_recoveries=0)
                            allowed=(recovery.get('anchor_recoveries',0)<contract['recovery_max_per_anchor'] and
                                     learner.decisions-recovery.get('last_restore_decisions',-contract['recovery_cooldown_steps'])
                                     >=contract['recovery_cooldown_steps'])
                            evidence['detected']=bool(evidence['detected'] and allowed)
                        recovery['bad_evaluations']=(recovery['bad_evaluations']+1
                                                      if evidence['detected'] else 0)
                        if recovery['bad_evaluations']>=contract['recovery_patience']:
                            # Nunca recuperar un modelo sin la habilidad que se intenta conservar.
                            restored=learner.restore_policy(folder/'SKILLS.npz',profile=TRAINING_PROFILE,
                                                            factors=feedback.accepted)
                            previous_rate=learner.rate
                            if evidence['quality_regression']:
                                learner.rate=max(contract['recovery_min_rate'],learner.rate*contract.get('recovery_rate_decay',.5))
                            learner.count=0; learner.head=0; credit=0; loss=None; stale=0
                            learner.last_guidance_loss=None
                            prior_stage=curriculum.stage; prior_decisions=curriculum.decisions
                            practice_boost=list(curriculum.practice_boost)
                            curriculum=Lessons(settings.getint('lesson_min_decisions'),
                                               settings.getfloat('lesson_success'),
                                               settings.getfloat('normal_fraction'),restored['curriculum'])
                            if prior_stage>=curriculum.stage:
                                curriculum.stage=prior_stage; curriculum.decisions=prior_decisions
                            curriculum.passes=[0]*4
                            curriculum.practice_boost=practice_boost
                            curriculum.reset(env,np.arange(count)); obs=env.inputs()
                            last_quality=None; quality_decisions=None; skill_results=None
                            recovery['count']+=1; recovery['profile_count']+=1; recovery['bad_evaluations']=0
                            if learner.version==13:
                                recovery['anchor_recoveries']=recovery.get('anchor_recoveries',0)+1
                                recovery['last_restore_decisions']=learner.decisions
                            event=dict(profile=TRAINING_PROFILE,started_utc=started_utc,
                                       decisions=learner.decisions,source='SKILLS',evidence=evidence,
                                       anchor_decisions=skill_anchor['decisions'],
                                       rejected_quality=quality,previous_rate=previous_rate,rate=learner.rate,
                                       count=recovery['count'])
                            recovery['last_event']=event
                            # LAST conserva el evento aunque falle este registro auxiliar.
                            try:
                                with (folder/'RECOVERY.jsonl').open('a',encoding='utf-8') as log:
                                    log.write(json.dumps(event)+'\n')
                            except OSError as exc:
                                print(f'AVISO: RECOVERY.jsonl pendiente; recuperacion guardada en LAST. {exc}',
                                      file=sys.stderr,flush=True)
                            show('Recuperada politica SKILLS; habilidades conservadas',force=True)
                    else:
                        recovery['bad_evaluations']=0
                    show('Guardando evaluacion y checkpoint',force=True)
                    save(); last_save=time.perf_counter(); next_evaluation=progress+interval
                    show('Entrenando',force=True)
                    bounded=(mode=='steps' or (mode=='episodes' and bool(args.episodes)))
                    if bounded and feedback.phase=='final' and curriculum.complete and stale>=settings.getint('patience'):
                        finish_reason='sin mejora medida en las ultimas evaluaciones'
                        break
                now=time.perf_counter()
                if now-last_save>=settings.getfloat('save_seconds'):
                    show('Guardando checkpoint',force=True)
                    save(); last_save=time.perf_counter()
                    show('Entrenando',force=True)
        except TrainingStopped:
            stopped=finish_reason!='limite de tiempo'
        except BaseException as exc:
            # Capturar antes de que ConsoleLog restaure stderr: conservar la causa real.
            job.update(state='failed',error=dict(type=type(exc).__name__,message=str(exc),
                                                traceback=traceback.format_exc()))
            traceback.print_exc(file=sys.stderr)
            raise
        finally:
            if job['state']!='failed': job['state']='stopped' if stopped else 'finished'
            # El guardado tiene prioridad aunque la consola falle al mostrar el aviso.
            try: show('Guardando estado final',force=True)
            finally: save()
            show('Error' if job['state']=='failed' else finish_reason,force=True)
            display.finish()
        deployment=dict(state='not_requested',message='Automatico desactivado; no se solicito desplegar.')
        if folder!=(ROOT/f'logs/ai/native{learner.version}').resolve():
            deployment['message']='Carpeta de experimento; no se despliega automaticamente.'
        elif not (folder/'BEST.npz').exists():
            deployment['message']='Sin mejor candidato disponible para desplegar.'
        if (settings.getboolean('auto_deploy') and not args.no_deploy and
                folder==(ROOT/f'logs/ai/native{learner.version}').resolve() and (folder/'BEST.npz').exists()):
            try:
                if finish_reason.startswith('limite de tiempo'): raise TrainingStopped()
                deploy(folder,settings,cancel=cancelled)
                deployment=dict(state='deployed',message='Mejor candidato aprobado y seleccionado para ARCADE.')
            except TrainingStopped:
                deployment=dict(state='pending',message='Parada ordenada: no se inicia ni completa el holdout; '
                                'aprendiz guardado. Usa --deploy despues si el candidato esta aprobado.')
                if finish_reason=='parada solicitada': job['state']='stopped'
            except RuntimeError as exc:
                deployment=dict(state='not_deployed',message=str(exc))
                print(str(exc),flush=True)
        job['result_report']=final_report(folder,learner,last_quality,quality_decisions,curriculum,
                                           skill_results,baselines,settings,finish_reason,deployment,feedback,
                                           recovery=recovery,skill_anchor=skill_anchor,adaptive=adaptive)
        catalog(complete=True)
        status()
        # Ultima linea breve tras guardar e informar: el cierre queda visible.
        print(f'NAVIA FINALIZADO | {finish_reason} | Aprendizaje guardado en {checkpoint}',flush=True)
    return 0


def main(argv=None):
    """Separar gestion/evaluacion/entrenamiento; no iniciar simulaciones para --status."""
    global TRAINING_PROFILE
    from projects.Arcade_IA.tools.ai.train import dependencies,ConsoleLog,writer
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_mutually_exclusive_group()
    for name in ('status','stop','background','deploy','catalog'): actions.add_argument('--'+name,action='store_true')
    actions.add_argument('--evaluate',type=int); actions.add_argument('--random',type=int)
    actions.add_argument('--skills',action='store_true')
    parser.add_argument('--steps',type=int); parser.add_argument('--episodes',type=int)
    parser.add_argument('--environments',type=int)
    parser.add_argument('--import-model',type=Path,help='Importar L*.Q en una carpeta nueva, conservando el original.')
    start=parser.add_mutually_exclusive_group()
    start.add_argument('--new',action='store_true',help='Pesos y calibracion nuevos; conservar estado anterior en respaldo.')
    start.add_argument('--resume',action='store_true',help='Continuar la carpeta actual o la IA guardada mas reciente.')
    parser.add_argument('--resume-from',type=Path,help='Continuar pesos/feedback del checkpoint NPZ elegido.')
    versions=parser.add_mutually_exclusive_group()
    versions.add_argument('--native-v11',action='store_true',help='Conservar L/v11 y sus ocho sectores.')
    versions.add_argument('--native-v12',action='store_true',help='Conservar M/v12 y sus sectores/sondas de alas.')
    parser.add_argument('--folder',type=Path)
    parser.add_argument('--config',type=Path,default=ROOT/'config/navia.ini')
    parser.add_argument('--no-deploy',action='store_true')
    parser.add_argument('--log-redirected',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    args.model_version=11 if args.native_v11 else 12 if args.native_v12 else 13
    TRAINING_PROFILE={11:'L11-lessons6-observable-guidance-sgd',12:'M12-lessons6-wing-probes-sgd',
                      13:'N13-lessons7-lateral-exact-rays-sgd'}[args.model_version]
    folder=(args.folder or ROOT/f'logs/ai/native{args.model_version}').resolve()
    if args.status:
        path=folder/'STATUS.json'
        print(path.read_text(encoding='utf-8') if path.exists() else f'Sin entrenamiento v{args.model_version} guardado.')
        return 0
    if args.stop:
        folder.mkdir(parents=True,exist_ok=True); (folder/'STOP').write_text('stop\n',encoding='ascii')
        print('Parada solicitada; el aprendiz guardara entre lotes.'); return 0
    dependencies()
    settings=configparser.ConfigParser(); settings.read(args.config,encoding='utf-8')
    section=f'native{args.model_version}'
    if section not in settings: parser.error(f'Falta la seccion [{section}] en --config')
    training=settings[section]
    for key,lower,upper in (('environments',1,512),('replay_capacity',1024,1000000),('batch_size',4,4096),
                            ('hidden_layers',1,3),('width',4,16),('train_every',1,100000),('updates_per_train',1,64),
                            ('warmup_decisions',128,1000000),('evaluate_every',128,100000000),
                            ('validation_episodes',2,1000),('holdout_episodes',2,1000),('skill_episodes',2,1000),
                            ('lesson_min_decisions',1,100000000),('patience',1,1000),('steps',0,1000000000),
                            ('exploration_steps',1,1000000000)):
        if not lower<=training.getint(key)<=upper: parser.error(f'{key}: {lower}..{upper}')
    for key,default,lower,upper in (('feedback_steps',250000,1024,1000000000),
                                   ('feedback_episodes',24,2,256),('feedback_rounds',3,1,8),
                                   ('feedback_trials',18,1,1000),('recovery_patience',3,2,100),
                                   ('adaptive_patience',3,2,100),('adaptive_cooldown_steps',1500000,1024,100000000),
                                   ('adaptive_steps',250000,1024,10000000),('adaptive_episodes',32,16,256),
                                   ('adaptive_trials',12,1,100)):
        if not lower<=training.getint(key,fallback=default)<=upper: parser.error(f'{key}: {lower}..{upper}')
    training.getboolean('feedback_enabled',fallback=True)
    training.getboolean('adaptive_enabled',fallback=True)
    training.getboolean('adaptive_probes',fallback=True)
    if args.model_version==13 and not (
            0<=training.getfloat('aim_guidance',fallback=.25)<=2 and
            1024<=training.getint('recovery_cooldown_steps',fallback=10000000)<=1000000000 and
            0<=training.getint('recovery_max_per_anchor',fallback=2)<=100 and
            0<training.getfloat('recovery_rate_decay',fallback=1.)<=1):
        parser.error('Limites de recuperacion o guia de punteria N fuera de rango')
    if not (0<training.getfloat('learning_rate')<=.1 and 0<training.getfloat('lesson_success')<=1 and
            all(0<=training.getfloat(key,fallback=.25)<=2 for key in
                ('wall_guidance','dodge_guidance','recovery_guidance')) and
            5<=training.getfloat('final_evaluation_seconds',fallback=30)<=600 and
            0<training.getfloat('recovery_min_rate',fallback=.0005)<=training.getfloat('learning_rate') and
            .1<=training.getfloat('normal_fraction')<=.9 and 5<=training.getfloat('save_seconds')<=3600 and
            0<=training.getfloat('exploration_end')<=training.getfloat('exploration_start')<=1 and
            0<=training.getfloat('lesson_exploration',fallback=.15)<=1 and
            0<=training.getfloat('time_hours',fallback=0)<=8760 and
            .01<=training.getfloat('feedback_step',fallback=.1)<=.25 and
            .1<=training.getfloat('feedback_min',fallback=.5)<=1<=training.getfloat('feedback_max',fallback=3)<=10 and
            training.getfloat('feedback_min',fallback=.5)<training.getfloat('feedback_max',fallback=3) and
            0<=training.getfloat('feedback_hours',fallback=1)<=8760 and
            .01<=training.getfloat('adaptive_step',fallback=.1)<=.25 and
            0<training.getfloat('adaptive_hours',fallback=.15)<=24 and
            .01<=training.getfloat('adaptive_time_fraction',fallback=.15)<=.5):
        parser.error('Tasa, curriculum, guardado, tiempo o exploracion fuera de rango')
    if max(training.getint('batch_size'),training.getint('warmup_decisions'))>training.getint('replay_capacity'):
        parser.error('Replay menor que lote o calentamiento')
    if args.steps is not None and args.steps<0: parser.error('--steps debe ser >=0')
    if args.episodes is not None and args.episodes<0: parser.error('--episodes debe ser >=0')
    if args.environments is not None and not 1<=args.environments<=512: parser.error('--environments: 1..512')
    if args.import_model: args.import_model=args.import_model.resolve()
    if args.resume_from: args.resume_from=args.resume_from.resolve()
    is_training=not (args.catalog or args.deploy or args.evaluate is not None or args.random is not None or args.skills)
    if is_training:
        from projects.Arcade_IA.tools.ai.training_start import choose_start
        choose_start(args,training,folder)
    if args.background:
        folder.mkdir(parents=True,exist_ok=True)
        actual=list(sys.argv[1:] if argv is None else argv)
        # La eleccion interactiva ocurre en el padre; el hijo recibe una decision concreta.
        if args.new and '--new' not in actual: actual.append('--new')
        if args.resume and '--resume' not in actual: actual.append('--resume')
        if args.resume_from and '--resume-from' not in actual: actual+=['--resume-from',str(args.resume_from)]
        command=[sys.executable,'-I','-B',str(ROOT/'tools/ai/train.py'),'--log-redirected',
                 *[v for v in actual if v!='--background'],'--folder',str(folder),'--config',str(args.config.resolve())]
        if args.import_model: command+=['--import-model',str(args.import_model)]
        options={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {'start_new_session':True}
        with (folder/'stdout.log').open('ab') as stdout,(folder/'stderr.log').open('ab') as stderr:
            process=subprocess.Popen(command,cwd=WORKSPACE,stdout=stdout,stderr=stderr,**options)
        print(f'Aprendiz v{args.model_version} iniciado: PID {process.pid}.'); return 0
    if args.catalog:
        from projects.Arcade_IA.tools.ai.model_catalog import publish_catalog
        with writer(folder):
            result=publish_catalog(folder,archives=True,complete=True)
        print(f"Catalogo ARCADE actualizado: {result} modelos; sin entrenar ni evaluar.")
        return 0
    if args.deploy:
        with writer(folder): deploy(folder,training)
        return 0
    if args.evaluate is not None or args.random is not None or args.skills:
        from projects.Arcade_IA.tools.ai.sector_network import SectorLearner
        count=args.evaluate if args.evaluate is not None else args.random if args.random is not None else training.getint('skill_episodes')
        if not 1<=count<=1000: parser.error('Evaluacion: 1..1000')
        if args.import_model:
            # Diagnosticar el modelo de las ocho horas sin entrenarlo ni desplegarlo.
            learner=SectorLearner.import_dos(args.import_model,capacity=training.getint('replay_capacity'),
                                            rate=training.getfloat('learning_rate'),seed=training.getint('seed'))
        else:
            with writer(folder):
                path=folder/'BEST.npz' if (folder/'BEST.npz').exists() else folder/'LAST.npz'
                learner,_=SectorLearner.load(path)
        result=skills(learner,count) if args.skills else evaluate(learner,count,first=500000,
                                                                  policy='random' if args.random is not None else 'network')
        print(json.dumps(result,indent=2)); return 0
    if args.log_redirected: return train(args,training,folder)
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/'stdout.log').open('a',encoding='utf-8') as stdout,(folder/'stderr.log').open('a',encoding='utf-8') as stderr:
        with redirect_stdout(ConsoleLog(sys.stdout,stdout)),redirect_stderr(ConsoleLog(sys.stderr,stderr)):
            return train(args,training,folder)
