# Python local: environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Busqueda gradual de recompensas con evaluacion fija y politica recuperable."""
from __future__ import annotations
import copy
import numpy as np
import time

FACTORS=('wall','hit','death','kill','heal','dodge','empty','shot','lesson')


class RewardFeedback:
    """Cambiar un coeficiente por bloque; no cambiar la nota de evaluacion."""
    @staticmethod
    def continue_saved(saved,source_decisions,decisions,project=False):
        """Convertir el estado guardado, conservando fase, busqueda y resto del bloque."""
        if saved.get('format') not in (1,2):
            raise ValueError('Formato de feedback guardado desconocido')
        state=copy.deepcopy(saved)
        state['due_at']=decisions+max(0,state['due_at']-source_decisions)
        if state['format']==1:
            state['factor_steps']={name:state['config']['step'] for name in FACTORS}
            state['factor_steps'][FACTORS[state['coordinate']]]=state['step']
            state['tested']={name:0 for name in FACTORS}
            # El protocolo anterior no guardaba el conteo por factor dentro de LAST.
            state['coverage_known']=False
        state['format']=2
        state.setdefault('reference_pending',False)
        if project and state['baseline'] is not None:
            state['historical_baseline']=copy.deepcopy(state['baseline'])
            if state['phase']=='calibration':
                from projects.Arcade_IA.tools.ai.sector_network import SectorLearner
                for group in ('weights','target'):
                    output=np.asarray(state['anchor'][group][-1],dtype=np.float32)
                    SectorLearner.project_output(output)
                    state['anchor'][group][-1]=output.tolist()
                # La busqueda sigue donde iba; solo la referencia de la nueva politica se remide.
                state['reference_pending']=True
            else:
                state['baseline']=None; state['anchor']=None
                state['reference_pending']=False
        return state

    def __init__(self,learner,settings,saved=None):
        self.enabled=settings.getboolean('feedback_enabled',fallback=True)
        self.config=dict(steps=settings.getint('feedback_steps',fallback=250000),
                         episodes=settings.getint('feedback_episodes',fallback=24),
                         rounds=settings.getint('feedback_rounds',fallback=3),
                         step=settings.getfloat('feedback_step',fallback=.1),
                         minimum=settings.getfloat('feedback_min',fallback=.5),
                         maximum=settings.getfloat('feedback_max',fallback=3.),
                         trials=settings.getint('feedback_trials',fallback=18),
                         hours=settings.getfloat('feedback_hours',fallback=1.))
        if saved is not None:
            # El INI inicializa busquedas nuevas; reanudar usa los parametros de LAST.
            if saved.get('format')!=2 or set(saved.get('config',{}))!=set(self.config):
                raise ValueError('Configuracion de feedback guardada incompleta')
            self.config=dict(saved['config'])
        if not (1024<=self.config['steps']<=1000000000 and 2<=self.config['episodes']<=256 and
                1<=self.config['rounds']<=8 and .01<=self.config['step']<=.25 and
                .1<=self.config['minimum']<=1<=self.config['maximum']<=10 and
                self.config['minimum']<self.config['maximum'] and 1<=self.config['trials']<=1000 and
                0<=self.config['hours']<=8760):
            raise ValueError('Parametros de feedback guardados fuera de rango')
        self.accepted={name:1. for name in FACTORS}; self.factors=dict(self.accepted)
        self.coordinate=0; self.direction=1; self.opposite=False; self.step=self.config['step']
        self.factor_steps={name:self.step for name in FACTORS}
        self.tested={name:0 for name in FACTORS}
        self.baseline=None; self.anchor=None; self.trial=None; self.rounds=0
        self.accepted_trials=0; self.rejected_trials=0; self.last_event=None
        # Medir el punto de partida antes del primer bloque, sin exigir aprender para evaluarlo.
        self.due_at=learner.decisions
        self.restored_on_load=False
        self.reference_pending=False; self.historical_baseline=None; self.coverage_known=True
        self.phase='calibration'; self.calibration_seconds=0.; self.last_clock=time.perf_counter()
        if saved is not None:
            for name in ('accepted','factors','coordinate','direction','opposite','step','baseline','anchor',
                         'trial','rounds','accepted_trials','rejected_trials','last_event','due_at',
                         'phase','calibration_seconds','factor_steps','tested'):
                setattr(self,name,saved[name])
            for name in ('reference_pending','historical_baseline','coverage_known'):
                setattr(self,name,saved.get(name,getattr(self,name)))
            for values in (self.accepted,self.factors):
                if set(values)!=set(FACTORS) or any(
                        not self.config['minimum']<=value<=self.config['maximum'] for value in values.values()):
                    raise ValueError('Coeficientes de feedback invalidos')
            if (not 0<=self.coordinate<len(FACTORS) or self.direction not in (-1,1) or
                    not self.config['step']/8<=self.step<=self.config['step'] or self.due_at<0 or
                    ((self.baseline is None)!=(self.anchor is None)) or
                    (self.trial is not None and self.anchor is None) or
                    self.phase not in ('calibration','final') or self.calibration_seconds<0):
                raise ValueError('Estado de busqueda de feedback invalido')
            if (set(self.factor_steps)!=set(FACTORS) or set(self.tested)!=set(FACTORS) or
                    any(not self.config['step']/8<=value<=self.config['step']
                        for value in self.factor_steps.values()) or
                    any(not isinstance(value,int) or value<0 for value in self.tested.values()) or
                    self.step!=self.factor_steps[FACTORS[self.coordinate]]):
                raise ValueError('Pasos o cobertura de feedback invalidos')
            if self.anchor is not None:
                utilities=np.asarray(self.baseline.get('utilities',[]))
                if (utilities.shape!=(self.config['episodes']*self.config['rounds'],) or
                        not np.isfinite(utilities).all()):
                    raise ValueError('Referencia de evaluacion de feedback invalida')
                for group in ('weights','target'):
                    if len(self.anchor[group])!=len(getattr(learner,group)):
                        raise ValueError('Arquitectura del respaldo de feedback distinta')
                    for current,stored in zip(getattr(learner,group),self.anchor[group]):
                        array=np.asarray(stored)
                        if array.shape!=current.shape or not np.isfinite(array).all() or (np.abs(array)>1).any():
                            raise ValueError('Politica de respaldo de feedback invalida')
        if not self.enabled and self.trial is not None:
            # Pausar conserva la ultima politica aceptada, no una prueba inconclusa.
            self._restore(learner); self.factors=dict(self.accepted); self.trial=None
            self.due_at=learner.decisions+self.config['steps']
            self.restored_on_load=True
        if not self.enabled:
            self.phase='final'
            if self.reference_pending:
                self.historical_baseline=self.baseline; self.baseline=None; self.anchor=None
                self.reference_pending=False

    def refresh_reference(self,learner,measure):
        """Remedir el ancla sin entrenar ni perder el candidato/replay de una prueba pendiente."""
        if not self.reference_pending: return
        candidate={group:[array.copy() for array in getattr(learner,group)]
                   for group in ('weights','target')}
        try:
            for group in ('weights','target'):
                for current,stored in zip(getattr(learner,group),self.anchor[group]): current[:]=stored
            reports=measure()
        finally:
            # Ctrl+C o vencimiento tambien restauran la prueba original antes de guardar LAST.
            for group in ('weights','target'):
                for current,stored in zip(getattr(learner,group),candidate[group]): current[:]=stored
        self.baseline=self.combine(reports); self.reference_pending=False

    def _tick(self):
        """Contar solo tiempo activo de calibracion; una pausa entre tandas no consume horas."""
        now=time.perf_counter()
        if self.enabled and self.phase=='calibration': self.calibration_seconds+=now-self.last_clock
        self.last_clock=now

    def expired(self):
        self._tick()
        return bool(self.enabled and self.phase=='calibration' and self.config['hours'] and
                    self.calibration_seconds>=self.config['hours']*3600)

    def ready(self,decisions):
        expired=self.expired()
        return self.enabled and self.phase=='calibration' and (expired or decisions>=self.due_at)

    @staticmethod
    def combine(reports):
        """Rondas normales, mismas semillas para referencia y candidato, epsilon cero."""
        keys=('points','seconds','blocked_fraction','death_rate','utility')
        return dict(**{key:float(np.mean([report[key] for report in reports])) for key in keys},
                    utilities=[value for report in reports for value in report['utilities']],
                    n=sum(report['n'] for report in reports))

    @staticmethod
    def _clear_replay(learner):
        # Las recompensas escalares de otro perfil no se pueden reetiquetar.
        learner.count=0; learner.head=0

    def _capture(self,learner):
        self.anchor={group:[array.tolist() for array in getattr(learner,group)]
                     for group in ('weights','target')}

    def _restore(self,learner):
        for group in ('weights','target'):
            for current,stored in zip(getattr(learner,group),self.anchor[group]):
                current[:]=stored
        # Contadores, RNG y escenas no retroceden: cuentan el trabajo realmente procesado.
        self._clear_replay(learner)

    def _advance(self,shrink=False):
        """Cada factor tiene su paso: fallar paredes no vuelve diminuto el ajuste de curacion."""
        name=FACTORS[self.coordinate]
        if shrink: self.factor_steps[name]=max(self.config['step']/8,self.step*.5)
        self.coordinate=(self.coordinate+1)%len(FACTORS)
        self.direction=1; self.opposite=False
        self.step=self.factor_steps[FACTORS[self.coordinate]]

    def _propose(self,learner):
        name=FACTORS[self.coordinate]; before=self.accepted[name]
        candidate=float(np.clip(before*(1+self.direction*self.step),
                                self.config['minimum'],self.config['maximum']))
        if abs(candidate-before)<1e-9:
            if self.opposite:
                # La otra direccion ya queda fuera del rango; no repetir una prueba rechazada.
                self._advance(shrink=True)
                return self._propose(learner)
            self.direction=-self.direction
            candidate=float(np.clip(before*(1+self.direction*self.step),
                                    self.config['minimum'],self.config['maximum']))
        self.factors=dict(self.accepted); self.factors[name]=candidate
        self.trial=dict(name=name,before=before,after=candidate,direction=self.direction,step=self.step)
        self.due_at=learner.decisions+self.config['steps']
        self._clear_replay(learner)

    def _finish(self,learner):
        """Fijar el mejor feedback probado antes del entrenamiento final."""
        self._tick(); restored=False
        if self.trial is not None and self.factors!=self.accepted:
            self._restore(learner); restored=True
        if self.reference_pending:
            # Si vence el presupuesto antes de remedir, no publicar la referencia antigua como actual.
            self.historical_baseline=self.baseline; self.baseline=None; self.anchor=None
            self.reference_pending=False
        self.factors=dict(self.accepted); self.trial=None; self.phase='final'
        return restored

    def finish(self,learner):
        """Si vence el presupuesto, descartar la prueba inconclusa y continuar la fase final."""
        event=dict(round=self.rounds,decisions=learner.decisions,outcome='calibrated',
                   reason='limite de tiempo de calibracion',restored=self._finish(learner),
                   phase='final',accepted_factors=dict(self.accepted))
        self.last_event=event
        return event

    def observe(self,learner,reports):
        """Aceptar mejora emparejada; si falla, recuperar pesos y explorar otra direccion."""
        if self.reference_pending: raise ValueError('Falta actualizar la referencia de feedback migrada')
        measured=self.combine(reports); self.rounds+=1; restored=False
        event=dict(round=self.rounds,decisions=learner.decisions,measured=measured,
                   trial=dict(self.trial) if self.trial is not None else None)
        if self.baseline is None or self.trial is None:
            self.baseline=measured; self._capture(learner)
            event['outcome']='reference'
        else:
            self.tested[self.trial['name']]+=1
            differences=np.asarray(measured['utilities'])-np.asarray(self.baseline['utilities'])
            margin=1.96*float(differences.std(ddof=1))/np.sqrt(len(differences))
            gain=float(differences.mean())
            # Criterios fijos: un aumento de puntos no justifica perder vida o pegarse a paredes.
            guards=(measured['points']>=.95*self.baseline['points'] and
                    measured['seconds']>=.95*self.baseline['seconds'] and
                    measured['blocked_fraction']<=self.baseline['blocked_fraction']+.02 and
                    measured['death_rate']<=self.baseline['death_rate']+.05)
            accepted=bool(gain>margin and guards)
            event.update(outcome='accepted' if accepted else 'rejected',utility_gain=gain,
                         uncertainty_margin=float(margin),guards=bool(guards),
                         baseline={k:v for k,v in self.baseline.items() if k!='utilities'})
            if accepted:
                self.accepted=dict(self.factors); self.baseline=measured
                self._capture(learner); self.accepted_trials+=1; self.opposite=False
                # Recorrer los demas factores antes de refinar una direccion favorable.
                self._advance()
            else:
                self._restore(learner); self.rejected_trials+=1; restored=True
                if not self.opposite:
                    self.direction=-self.direction; self.opposite=True
                else:
                    self._advance(shrink=True)
        if self.accepted_trials+self.rejected_trials>=self.config['trials'] or self.expired():
            restored=self._finish(learner) or restored
        else:
            self._propose(learner)
        event.update(restored=restored,next_trial=dict(self.trial) if self.trial is not None else None,
                     phase=self.phase,accepted_factors=dict(self.accepted),tested=dict(self.tested))
        self.last_event=event
        return event

    def adopt_final(self,factors):
        """Adoptar un ajuste contrastado sin reabrir ni borrar la calibracion inicial."""
        if self.phase!='final' or set(factors)!=set(FACTORS) or any(
                not self.config['minimum']<=value<=self.config['maximum'] for value in factors.values()):
            raise ValueError('Solo se puede adaptar un feedback final dentro de sus limites')
        if factors!=self.accepted:
            if self.baseline is not None: self.historical_baseline=self.baseline
            # La referencia de otra politica no acredita este conjunto nuevo.
            self.baseline=None; self.anchor=None; self.reference_pending=False
            self.accepted=dict(factors); self.factors=dict(factors); self.trial=None

    def summary(self,decisions):
        """Resumen pequeno para consola/STATUS, sin duplicar matrices de la politica."""
        self._tick()
        return dict(enabled=self.enabled,phase=self.phase,rounds=self.rounds,accepted=self.accepted_trials,
                    rejected=self.rejected_trials,steps_remaining=max(0,self.due_at-decisions) if self.phase=='calibration' else 0,
                    calibration_seconds=self.calibration_seconds,trial_limit=self.config['trials'],
                    calibration_time_remaining=max(0,self.config['hours']*3600-self.calibration_seconds)
                    if self.phase=='calibration' and self.config['hours'] else None,
                    trial=self.trial,factors=dict(self.factors),accepted_factors=dict(self.accepted),
                    tested=dict(self.tested),factors_tested=sum(value>0 for value in self.tested.values())
                    if self.coverage_known else None,
                    factors_total=len(FACTORS),factor_steps=dict(self.factor_steps),
                    coverage_known=self.coverage_known,reference_pending=self.reference_pending,
                    config=dict(self.config),
                    baseline={k:v for k,v in (self.baseline or {}).items() if k!='utilities'},
                    historical_baseline={k:v for k,v in (self.historical_baseline or {}).items() if k!='utilities'},
                    last_outcome=(self.last_event or {}).get('outcome'))

    def snapshot(self):
        """Guardar tambien la referencia para poder parar/reanudar a mitad de un bloque."""
        self._tick(); state=dict(format=2,config=dict(self.config))
        for name in ('accepted','factors','coordinate','direction','opposite','step','baseline','anchor',
                     'trial','rounds','accepted_trials','rejected_trials','last_event','due_at',
                     'phase','calibration_seconds','factor_steps','tested','reference_pending',
                     'historical_baseline','coverage_known'):
            state[name]=getattr(self,name)
        return state
