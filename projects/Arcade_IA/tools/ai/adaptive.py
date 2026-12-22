# Python local: environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Adaptacion por estancamiento: repaso primero y comparaciones reanudables despues."""
from __future__ import annotations
import copy
import json
import time
import uuid
import numpy as np
from projects.Arcade_IA.tools.ai.sector_environment import SectorBatch, Lessons, LESSONS
from projects.Arcade_IA.tools.ai.sector_network import SectorLearner


class AdaptiveBudget(Exception):
    """Agotar el presupuesto auxiliar no debe terminar el entrenamiento principal."""


class AdaptiveTraining:
    """Conservar el aprendiz principal hasta completar una comparacion control/cambio."""
    def __init__(self,settings,folder,profile,decisions,time_limit=0,saved=None):
        self.folder=folder; self.profile=profile
        self.enabled=settings.getboolean('adaptive_enabled',fallback=True)
        self.probes=settings.getboolean('adaptive_probes',fallback=True)
        config=dict(patience=settings.getint('adaptive_patience',fallback=3),
                    cooldown=settings.getint('adaptive_cooldown_steps',fallback=1500000),
                    steps=settings.getint('adaptive_steps',fallback=250000),
                    episodes=settings.getint('adaptive_episodes',fallback=32),
                    trials=settings.getint('adaptive_trials',fallback=12),
                    step=settings.getfloat('adaptive_step',fallback=.1),
                    hours=settings.getfloat('adaptive_hours',fallback=.15),
                    fraction=settings.getfloat('adaptive_time_fraction',fallback=.15))
        self.state=dict(format=2,config=config,reference=None,stale=0,boosted=False,ready=False,
                        last_change=decisions,trials=0,accepted=0,rejected=0,trial=None,
                        probe_steps=0,selected_steps=0,seconds=0.,last_event=None,
                        focus_cursor=0,focus=None,rejection_streak=0)
        if saved is not None:
            if saved.get('format') not in (1,2) or set(saved.get('config',{}))!=set(config):
                raise ValueError('Estado de adaptacion incompatible')
            self.state=copy.deepcopy(saved)
            self.state.update(format=2)
            for key,value in (('focus_cursor',0),('focus',None),('rejection_streak',0)):
                self.state.setdefault(key,value)
            # Una prueba parcial conserva sus limites; entre pruebas rige el INI actual.
            if self.state['trial'] is None: self.state['config']=config
        self.config=self.state['config']
        cfg=self.config
        if not (2<=cfg['patience']<=100 and 1024<=cfg['steps']<=10000000 and
                1024<=cfg['cooldown']<=100000000 and 16<=cfg['episodes']<=256 and
                1<=cfg['trials']<=100 and .01<=cfg['step']<=.25 and
                0<cfg['hours']<=24 and .01<=cfg['fraction']<=.5):
            raise ValueError('Limites de adaptacion fuera de rango')
        pending=self.state['trial']
        if pending is not None and (len(pending['id'])!=12 or
                any(char not in '0123456789abcdef' for char in pending['id']) or
                pending['phase'] not in ('base','control','candidate')):
            raise ValueError('Identidad o fase de comparacion invalida')
        self.budget=min(cfg['hours']*3600,time_limit*cfg['fraction']) if time_limit else cfg['hours']*3600
        self.run_seconds=0.; self.clock=None; self.branch_steps=0
        self.run_trials=1 if pending is not None else 0

    @staticmethod
    def rank(results,threshold):
        """Comparar cobertura, sin sumar puntos que oculten una habilidad perdida."""
        scores=[results[name]['success_rate'] for name in LESSONS[1:]]
        return (min(scores),sum(value>=threshold for value in scores),sum(scores)/4)

    @staticmethod
    def significant(before,after):
        """Umbral emparejado orientativo; el holdout sigue reservado para aprobar."""
        differences=np.asarray(after,dtype=float)-np.asarray(before,dtype=float)
        if len(differences)<2 or not np.isfinite(differences).all(): return False
        return bool(differences.mean()>max(1e-8,1.96*differences.std(ddof=1)/np.sqrt(len(differences))))

    def record(self,event):
        """El evento tambien vive en LAST si Windows impide escribir el historial."""
        event['profile']=self.profile
        self.state['last_event']=event
        try:
            with (self.folder/'ADAPTIVE.jsonl').open('a',encoding='utf-8') as stream:
                stream.write(json.dumps(event)+'\n')
        except OSError as exc:
            print(f'AVISO: evento adaptativo conservado en LAST; registro pendiente: {exc}',flush=True)

    def observe(self,quality,results,curriculum,decisions):
        """Exigir estancamiento repetido y dar primero tiempo al refuerzo de ejercicios."""
        if not self.enabled or self.state['trial'] is not None: return
        current=dict(quality=quality,skills=results)
        previous=self.state['reference']
        rank=self.rank(results,curriculum.threshold)
        retains=(previous is None or all(report['success_rate']<curriculum.threshold or
                 results[name]['success_rate']>=curriculum.threshold for name,report in previous['skills'].items()))
        if previous is None:
            self.state.update(reference=current,stale=0)
            return
        progressing=(retains and (rank>self.rank(previous['skills'],curriculum.threshold) or
                     (rank[0]>=curriculum.threshold and
                      self.significant(previous['quality']['utilities'],quality['utilities']))))
        if progressing:
            self.state.update(reference=current,stale=0,boosted=False,ready=False,focus=None)
            curriculum.practice_boost=[value*.5 for value in curriculum.practice_boost]
            return
        self.state['stale']+=1
        if (self.state['stale']<self.config['patience'] or
                decisions-self.state['last_change']<self.config['cooldown']): return
        self.state.update(stale=0,last_change=decisions)
        if not self.state['boosted'] and rank[0]<curriculum.threshold:
            weak=self.next_focus(curriculum.scores,curriculum.threshold)
            self.state['focus']=weak
            curriculum.practice_boost=[value*.8 for value in curriculum.practice_boost]
            curriculum.practice_boost[weak]=min(3.,curriculum.practice_boost[weak]+.75)
            self.state['boosted']=True
            self.record(dict(outcome='practice',decisions=decisions,skill=LESSONS[weak+1],
                             practice_boost=list(curriculum.practice_boost)))
        elif self.probes and self.run_trials<self.config['trials'] and self.available():
            self.state['ready']=True
        else:
            # Sin presupuesto de comparaciones, el repaso barato sigue rotando toda la tanda.
            self.state.update(boosted=False,ready=False)

    def elapsed(self):
        return 0. if self.clock is None else time.perf_counter()-self.clock

    def next_focus(self,scores,threshold=.8):
        """Rotar deficits: una habilidad dificil no excluye indefinidamente las otras."""
        weak=sorted((index for index,score in enumerate(scores) if score<threshold),key=lambda index:scores[index])
        if not weak: return min(range(4),key=lambda index:scores[index])
        chosen=weak[self.state['focus_cursor']%len(weak)]
        self.state['focus_cursor']+=1
        return chosen

    def wants_trial(self):
        """Una comparacion pendiente se termina incluso si se deshabilitan nuevas."""
        return (self.state['trial'] is not None or
                (self.enabled and self.probes and self.state['ready'] and self.run_trials<self.config['trials']))

    def available(self):
        return self.run_seconds+self.elapsed()<self.budget

    def snapshot(self):
        state=copy.deepcopy(self.state)
        state['seconds']+=self.elapsed()
        return state

    def summary(self):
        """Telemetria pequena, sin duplicar escenas ni mediciones por episodio."""
        trial=self.state['trial']
        return dict(enabled=self.enabled,phase=trial['phase'] if trial else
                    ('esperando presupuesto' if self.wants_trial() else
                     'repaso sin ramas' if self.enabled and not self.probes else 'vigilando' if self.enabled else 'desactivada'),
                    probes=self.probes,
                    stale=self.state['stale'],patience=self.config['patience'],
                    trials=self.state['trials'],run_trials=self.run_trials,trial_limit=self.config['trials'],
                    accepted=self.state['accepted'],rejected=self.state['rejected'],
                    probe_steps=self.state['probe_steps'],selected_steps=self.state['selected_steps'],
                    seconds=self.state['seconds']+self.elapsed(),
                    remaining_seconds=max(0.,self.budget-self.run_seconds-self.elapsed()),
                    branch_steps=self.branch_steps,branch_target=trial['steps'] if trial else None,
                    focus=LESSONS[self.state['focus']+1] if self.state['focus'] is not None else None,
                    proposal=trial['proposal'] if trial else None,
                    last_event={key:value for key,value in (self.state['last_event'] or {}).items() if key!='reports'})

    def proposal(self,learner,factors,limits,scores,feedback_enabled):
        """Cambiar una sola coordenada; aumentar tasa cuando ya esta en el suelo."""
        index=self.state['trials']; weak=self.state['focus']
        if weak is None:
            weak=self.next_focus(scores); self.state['focus']=weak
        if index%3==0 or not feedback_enabled:
            multiplier=(2.,.5,4.,.25,1.5,.75)[(index//3)%6]
            before=learner.rate
            after=float(np.clip(before*multiplier,limits['recovery_min_rate'],limits['rate']))
            if after==before:
                after=float(np.clip(before/multiplier,limits['recovery_min_rate'],limits['rate']))
            return dict(kind='rate',name='learning_rate',before=before,after=after)
        names=(('wall','lesson','hit'),('dodge','hit','death'),('kill','shot','empty'),('heal','death','hit'))[weak]
        coordinate=index//3; name=names[coordinate%len(names)]
        direction=1 if index%3==1 else -1
        before=factors[name]
        step=min(.5,self.config['step']*(1.5**min(3,self.state['rejection_streak']//3)))
        after=float(np.clip(before*(1+direction*step),limits['feedback_min'],limits['feedback_max']))
        if after==before:
            after=float(np.clip(before*(1-direction*step),limits['feedback_min'],limits['feedback_max']))
        return dict(kind='feedback',name=name,before=before,after=after)

    def path(self,side):
        return self.folder/f"ADAPT-{self.state['trial']['id']}-{side}.npz"

    def load(self,side,contract):
        """No mezclar archivos de otra prueba o contrato al reanudar."""
        learner,extra=SectorLearner.load(self.path(side))
        if (extra.get('adaptive_id')!=self.state['trial']['id'] or extra.get('side')!=side or
                extra.get('contract')!=contract or not learner.controls_projected()):
            raise ValueError('Checkpoint auxiliar de otra comparacion o contrato')
        learner.wall_guidance=contract['wall_guidance']
        learner.dodge_guidance=contract.get('dodge_guidance',0.)
        learner.recovery_guidance=contract.get('recovery_guidance',0.)
        learner.aim_guidance=contract.get('aim_guidance',0.)
        return learner,extra

    def safe(self,report,reference,mastered,threshold):
        """No comprar mejora en puntos perdiendo habilidades o supervivencia."""
        quality=report['quality']; prior=reference['quality']
        rank=self.rank(report['skills'],threshold); previous_rank=self.rank(reference['skills'],threshold)
        return (all(report['skills'][name]['success_rate']>=threshold for name in mastered) and
                quality['points']>=.9*prior['points'] and quality['seconds']>=.9*prior['seconds'] and
                quality['blocked_fraction']<=max(.25,prior['blocked_fraction']+.02) and
                quality['death_rate']<=prior['death_rate']+.05 and
                rank>=previous_rank and (rank>previous_rank or quality['utility']>=prior['utility']))

    def better(self,candidate,control,mastered,threshold):
        if not self.safe(candidate,control,mastered,threshold): return False
        skill_gain=any(self.significant(control['skills'][name]['successes'],candidate['skills'][name]['successes'])
                       for name in LESSONS[1:] if control['skills'][name]['success_rate']<threshold)
        skill_progress=self.rank(candidate['skills'],threshold)>self.rank(control['skills'],threshold) and skill_gain
        # Mientras falten habilidades, mas puntaje solo no justifica cambiar feedback.
        return bool(skill_progress or (self.rank(control['skills'],threshold)[0]>=threshold and
                    self.significant(control['quality']['utilities'],candidate['quality']['utilities'])))

    def run(self,learner,env,curriculum,progress,credit,feedback,contract,warmup,save_seconds,
            measure,cancel,persist,announce,stop_exception,final_window=None):
        """Ramas aisladas: una pausa guarda la rama; el principal conserva siempre su base."""
        if not self.available():
            # Cerrar una pendiente antes de permitir que el principal avance su base.
            return self.select(contract,budget=True) if self.state['trial'] is not None else None
        self.clock=time.perf_counter()
        branch=None; branch_env=None; branch_curriculum=None; branch_extra=None; side=None
        last_save=time.perf_counter()

        def check():
            if cancel(): return True
            if final_window is not None and final_window(): raise AdaptiveBudget()
            if not self.available(): raise AdaptiveBudget()
            return False

        def save_branch():
            if branch is None or branch_env is None or branch_curriculum is None: return
            branch_extra.update(environment=branch_env.snapshot(),curriculum=branch_curriculum.snapshot())
            branch.save(self.path(side),branch_extra)

        try:
            if self.state['trial'] is None:
                limits=dict(contract,feedback_min=feedback.config['minimum'],feedback_max=feedback.config['maximum'])
                proposal=self.proposal(learner,feedback.accepted,limits,curriculum.scores,feedback.enabled)
                if proposal['before']==proposal['after']:
                    self.state.update(ready=False,last_change=learner.decisions)
                    return None
                # Rechazos repetidos necesitan observar bloques mas largos, no repetir siempre el mismo.
                length=min(10000000,self.config['steps']*(2**min(2,self.state['rejection_streak']//4)))
                steps=((length+env.n-1)//env.n)*env.n
                trial=dict(id=uuid.uuid4().hex[:12],phase='base',steps=steps,proposal=proposal,
                           mastered=[name for name,score in zip(LESSONS[1:],curriculum.scores)
                                     if score>=curriculum.threshold],threshold=curriculum.threshold)
                self.state['trial']=trial
                extra=dict(adaptive_id=trial['id'],side='base',contract=contract,steps=0,
                           progress=progress,credit=credit,factors=dict(feedback.accepted),measurement=None,
                           environment=env.snapshot(),curriculum=curriculum.snapshot())
                try: learner.save(self.path('base'),extra)
                except BaseException:
                    self.state['trial']=None
                    raise
                self.state['trials']+=1; self.run_trials+=1; self.state['ready']=False
                self.record(dict(outcome='started',id=trial['id'],decisions=learner.decisions,proposal=proposal))
                persist()
            trial=self.state['trial']
            # Rotar 96 bancos sin invadir validacion ni holdout; cada par comparte semillas.
            if 'selection' in trial:
                return self.selection_result(contract)
            first=400000+((self.state['trials']-1)%96)*512
            for side in ('base','control','candidate'):
                branch=None; branch_env=None; branch_curriculum=None
                if self.path(side).exists():
                    branch,branch_extra=self.load(side,contract)
                else:
                    branch,branch_extra=self.load('base',contract)
                    branch_extra.update(side=side,steps=0,measurement=None)
                    # El control tambien parte de replay vacio si el cambio altera recompensas.
                    if trial['proposal']['kind']=='feedback':
                        branch.count=0; branch.head=0; branch_extra['credit']=0
                    if side=='candidate':
                        proposal=trial['proposal']
                        if proposal['kind']=='rate': branch.rate=proposal['after']
                        else: branch_extra['factors'][proposal['name']]=proposal['after']
                branch_env=SectorBatch(env.n,shaping=True,version=branch.version)
                branch_env.restore(branch_extra['environment']); branch_env.feedback=dict(branch_extra['factors'])
                branch_curriculum=Lessons(curriculum.minimum,curriculum.threshold,curriculum.mixed,
                                          branch_extra['curriculum'])
                self.state['trial']['phase']=side; self.branch_steps=branch_extra['steps']
                announce(f'Adaptacion: {side}; {trial["proposal"]["name"]}')
                if branch_extra['measurement'] is None:
                    obs=branch_env.inputs()
                    while side!='base' and branch_extra['steps']<trial['steps']:
                        if check(): raise stop_exception()
                        epsilon=max(contract['epsilon_end'],contract['epsilon_start']-
                                    (contract['epsilon_start']-contract['epsilon_end'])*
                                    min(branch_extra['progress']/contract['epsilon_steps'],1))
                        exploration=np.where(branch_env.lesson>0,max(epsilon,contract['lesson_exploration']),epsilon)
                        actions=branch.actions_for(obs,exploration)
                        nxt,reward,done=branch_env.step(actions)
                        branch.remember(obs,actions,reward,nxt,done,branch_env.lesson)
                        branch_extra['steps']+=env.n; branch_extra['progress']+=env.n
                        self.state['probe_steps']+=env.n; self.branch_steps=branch_extra['steps']
                        branch_curriculum.decisions+=env.n; branch_extra['credit']+=env.n
                        if branch.count>=max(contract['batch'],warmup):
                            while branch_extra['credit']>=contract['train_every']:
                                for unused in range(contract['updates_per_train']): branch.fit(contract['batch'])
                                branch_extra['credit']-=contract['train_every']
                        else: branch_extra['credit']%=contract['train_every']
                        branch.episodes+=int(done.sum()); branch.best_kills=max(branch.best_kills,int(branch_env.kills.max()))
                        rows=np.flatnonzero(done)
                        if len(rows): branch_curriculum.reset(branch_env,rows)
                        obs=nxt
                        if len(rows): obs[rows]=branch_env.inputs(rows)
                        if time.perf_counter()-last_save>=save_seconds:
                            save_branch(); persist(); last_save=time.perf_counter()
                    if check(): raise stop_exception()
                    branch_extra['measurement']=measure(branch,self.config['episodes'],first,check)
                save_branch(); persist()
            return self.select(contract)
        except AdaptiveBudget:
            # Si el presupuesto acaba, no arrastrar una base vieja mientras el principal sigue.
            save_branch()
            return self.select(contract,budget=True)
        finally:
            # Guardar tambien si Ctrl+C interrumpe una medicion; se remide al reanudar.
            if self.state['trial'] is not None: save_branch()
            spent=self.elapsed(); self.state['seconds']+=spent; self.run_seconds+=spent; self.clock=None
            persist()

    def select(self,contract,budget=False):
        """Elegir candidato aprobado, control seguro o la base principal intacta."""
        trial=self.state['trial']; reports={}
        for side in ('base','control','candidate'):
            if self.path(side).exists():
                _,extra=self.load(side,contract)
                if extra['measurement'] is not None: reports[side]=extra['measurement']
        selected=None; base=reports.get('base'); control=reports.get('control'); candidate=reports.get('candidate')
        if base and control and self.safe(control,base,trial['mastered'],trial['threshold']): selected='control'
        if (not budget and base and control and candidate and
                self.safe(candidate,base,trial['mastered'],trial['threshold']) and
                self.better(candidate,control,trial['mastered'],trial['threshold'])): selected='candidate'
        # LAST mantiene esta decision pendiente hasta adoptar tambien los pesos.
        trial.update(selection=selected or 'base',budget=budget,reports=reports)
        return self.selection_result(contract)

    def selection_result(self,contract):
        selected=self.state['trial']['selection']
        if selected=='base': return None
        chosen,extra=self.load(selected,contract)
        return dict(learner=chosen,extra=extra)

    def complete(self,decisions):
        """Confirmar seleccion y pesos juntos en el siguiente guardado de LAST."""
        trial=self.state['trial']
        if trial is None or 'selection' not in trial: return
        accepted=trial['selection']=='candidate'
        self.state['rejection_streak']=0 if accepted else self.state['rejection_streak']+1
        self.state['accepted' if accepted else 'rejected']+=1
        if trial['selection']!='base': self.state['selected_steps']+=trial['steps']
        event=dict(outcome='accepted' if accepted else 'budget' if trial['budget'] else 'rejected',
                   id=trial['id'],decisions=decisions,proposal=trial['proposal'],selected=trial['selection'],
                   reports=trial['reports'])
        self.state.update(trial=None,ready=False,stale=0,last_change=decisions,reference=None,boosted=False,focus=None)
        self.record(event)

    def cancel_pending(self,decisions):
        """Un limite nuevo por steps/episodios no autoriza completar un bloque mayor."""
        if self.state['trial'] is None: return
        self.state['trial'].update(selection='base',budget=True,reports={})
        self.complete(decisions)

    def cleanup(self):
        """Retirar solo las tres ramas propias cuando LAST ya confirmo su seleccion."""
        event=self.state['last_event'] or {}
        identity=event.get('id','')
        if self.state['trial'] is not None or 'selected' not in event or len(identity)!=12 or any(
                char not in '0123456789abcdef' for char in identity): return
        for side in ('base','control','candidate'):
            path=self.folder/f'ADAPT-{identity}-{side}.npz'
            if path.resolve().parent!=self.folder.resolve(): raise ValueError('Rama fuera de la carpeta de entrenamiento')
            try: path.unlink(missing_ok=True)
            except OSError as exc:
                print(f'AVISO: rama temporal ya confirmada pendiente de retirar: {path.name}: {exc}',flush=True)
