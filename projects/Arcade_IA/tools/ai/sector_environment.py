# Python local: environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Fisica numerica L/v11, sectores de 45 grados y encuentros dirigidos."""
import numpy as np
from projects.Arcade_IA.tools.ai.environment import Batch, F, swept
from projects.Arcade_IA.tools.ai.feedback import FACTORS

DIRECTIONS=np.array([[-.707107,.707107],[0,1],[.707107,.707107],[-1,0],
                     [1,0],[-.707107,-.707107],[.707107,-.707107],[0,-1]],dtype=F)
# Puntas nominales de nave.obj: (+/-2.8,0,-1.8), escala 5.2. Banking solo visual.
WING_X=F(14.56); WING_Z=F(-9.36)
HULL_BEARINGS=np.concatenate((DIRECTIONS,np.array([[-.5,1],[.5,1]],F)))
# N/v13: diagonal izquierda, centro, diagonal derecha, laterales y puntas de alas.
LATERAL_DIRECTIONS=np.concatenate((DIRECTIONS[:5],np.array([[0,1],[0,1]],F)))
LATERAL_BEARINGS=np.concatenate((DIRECTIONS[:5],np.array([[-.5,1],[.5,1]],F)))
LATERAL_ORIGIN_X=np.array([0,0,0,0,0,-WING_X,WING_X],F)
LATERAL_ORIGIN_Z=np.array([0,0,0,0,0,WING_Z,WING_Z],F)
LESSONS=('normal','paredes','esquiva','punteria','recuperacion')


class SectorBatch(Batch):
    """Cada fila es una partida independiente; no hay ventanas ni reloj de pared."""
    def __init__(self,count=128,seed=1601,max_seconds=60,independent=False,shaping=False,version=11):
        # Reutilizar reservas/colisiones del motor anterior sin reinterpretar sus sensores.
        self.shaping=shaping  # Ayudas de recompensa exclusivas de ejercicios de entrenamiento.
        self.feedback={name:1. for name in FACTORS}  # Evaluacion conserva siempre estos valores iniciales.
        super().__init__(count,seed,max_seconds,independent=independent,version=9)
        if version not in (11,12,13): raise ValueError('Sensores requieren L/v11, M/v12 o N/v13')
        self.version=version
        self.life=np.zeros((count,3),F)
        self.life_active=np.zeros(count,bool)
        self.life_wait=np.zeros(count,F)
        self.hits=np.zeros(count,np.int32); self.gains=np.zeros(count,np.int32)
        self.empty_pending=np.zeros(count,bool); self.empty_charged=np.zeros(count,bool)
        self.empty_clock=np.zeros(count,F)
        self.blocked_seconds=np.zeros(count,F); self.near_edge_seconds=np.zeros(count,F)
        self.reversals=np.zeros(count,np.int32); self.changes=np.zeros(count,np.int32)
        self.decisions=np.zeros(count,np.int32)
        self.key_counts=np.zeros((count,5),np.int32)
        self.lesson=np.zeros(count,np.int8); self.success=np.zeros(count,bool)
        self.wall_start=np.zeros((count,2),F)
        self.reset(np.arange(count))

    def integers(self,rows,low,high):
        """Evaluar con un RNG por partida mantiene las semillas al cambiar el lote."""
        rows=np.asarray(rows,dtype=int)
        return (np.array([self.rngs[int(row)].integers(low,high) for row in rows])
                if self.rngs else self.rng.integers(low,high,len(rows)))

    def reset(self,rows,scenarios=None,episode_seconds=None,lessons=None):
        rows=np.asarray(rows,dtype=int)
        super().reset(rows,scenarios,episode_seconds)
        if not hasattr(self,'life'): return  # Primer reset del constructor base.
        if not len(rows): return
        labels=np.zeros(len(rows),np.int8) if lessons is None else np.asarray(lessons,np.int8)
        if labels.shape!=(len(rows),) or ((labels<0)|(labels>4)).any():
            raise ValueError('Ejercicios L/v11 invalidos')
        self.lesson[rows]=labels; self.success[rows]=False; self.wall_start[rows]=0
        if self.version==13: self.ship[rows,2]=0  # Mismo Z inicial que ARCADE; el piloto solo controla X.
        self.life[rows]=0; self.life_active[rows]=False; self.life_wait[rows]=35
        self.empty_pending[rows]=False; self.empty_charged[rows]=False
        self.key_counts[rows]=0
        for name in ('hits','gains','empty_clock','blocked_seconds','near_edge_seconds',
                     'reversals','changes','decisions'):
            getattr(self,name)[rows]=0
        # Los episodios normales conservan reglas completas. Los ejercicios duran 4-6 s.
        for row,label in zip(rows,labels):
            if not label: continue
            rr=np.array([row]); draw=lambda lo,hi:int(self.integers(rr,lo,hi)[0])
            self.episode_ticks[row]=draw(200,301)
            self.ship[row]=(draw(-65,66),5,draw(5,66))
            if self.version==13: self.ship[row,2]=0
            self.active[row]=False; self.respawn[row]=9999; self.life_wait[row]=9999
            if label==1:
                # Alternar paredes y esquinas; el objetivo es recuperar margen de maniobra.
                corner=draw(0,3)==0; axis=draw(0,2); sign=draw(0,2)*2-1
                if axis==0 or corner:
                    self.ship[row,0]=108*sign; self.wall_start[row,0]=sign
                if axis==1 or corner:
                    zsign=draw(0,2)*2-1
                    self.ship[row,2]=100 if zsign>0 else -20; self.wall_start[row,1]=zsign
                if self.version==13:
                    # No pedir escapar por Z a un piloto que solo puede desplazarse en X.
                    self.ship[row,0]=108*sign; self.ship[row,2]=0
                    self.wall_start[row]=(sign,0)
            else:
                self.active[row,0]=True
                self.rock[row,0]=self.ship[row]+np.array([draw(-8,9),0,draw(85,151)],F)
                self.radius[row,0]=draw(12,22); self.kind[row,0]=draw(0,3)
                if label==2:
                    # Esquivar exige una amenaza que no desaparezca al disparar.
                    self.kind[row,0]=2; self.ammo[row]=0; self.reload[row]=0
                elif label==3:
                    self.kind[row,0]=draw(0,2); self.ammo[row]=1
                elif label==4:
                    self.active[row,0]=False; self.lives[row]=draw(1,3)
                    self.life_active[row]=True
                    # Recoger requiere alinearse: esperar quieto ya no basta para aprobar.
                    offset=draw(35,61)*(draw(0,2)*2-1)
                    self.life[row]=self.ship[row]+np.array([offset,3,draw(90,131)],F)
                    self.life[row,0]=np.clip(self.life[row,0],-90,90)
                    self.ammo[row]=0; self.reload[row]=F(draw(70,96)/10)

    def lateral_inputs(self,rows):
        """Siete intersecciones rayo/esfera; radio fisico conjunto, sin abanicos ni margen extra."""
        ship=self.ship[rows]; size=len(ship)
        objects=np.concatenate((self.rock[rows],self.life[rows,None,:]),axis=1)
        active=np.concatenate((self.active[rows],self.life_active[rows,None]),axis=1)
        radii=np.concatenate((self.radius[rows],np.full((size,1),12,F)),axis=1)+F(11)
        kinds=np.concatenate((self.kind[rows],np.full((size,1),3,np.int16)),axis=1)
        rel=objects-ship[:,None,:]
        data=np.empty((size,19),F)
        # Resolver los siete rayos de todo el lote juntos, sin bucle Python por sensor.
        # Igual que sphereRayEntry DOS: geometria en doble precision, entradas finales float32.
        x=(rel[:,:,0,None]-LATERAL_ORIGIN_X).astype(np.float64)
        z=(rel[:,:,2,None]-LATERAL_ORIGIN_Z).astype(np.float64); y=rel[:,:,1,None].astype(np.float64)
        dx=LATERAL_DIRECTIONS[:,0].astype(np.float64); dz=LATERAL_DIRECTIONS[:,1].astype(np.float64)
        norm2=dx*dx+dz*dz
        along=x*dx+z*dz; side=x*dz-z*dx
        cross2=side*side/norm2+y*y
        radius2=np.square(radii[:,:,None].astype(np.float64))
        half=np.sqrt(np.maximum(radius2-cross2,F(0)))
        inside=x*x+y*y+z*z<=radius2
        valid=active[:,:,None]&(inside|((cross2<=radius2)&(along>0)))
        entries=np.where(valid,np.where(inside,0,np.clip(along/np.sqrt(norm2)-half,0,180)),180.)
        target=np.argmin(entries,axis=1); hit=entries.min(axis=1)
        data[:,0:14:2]=1-F(2)*hit/F(180)
        data[:,1:14:2]=np.where(hit<180,np.array([0,-.5,.5,1],F)[kinds[np.arange(size)[:,None],target]],F(-1))
        data[:,-5]=-ship[:,0]/F(108); data[:,-4]=-data[:,-5]
        data[:,-3]=F(2)*(ship[:,2]+F(20))/F(120)-F(1); data[:,-2]=-data[:,-3]
        data[:,-1]=F(2)*self.ammo[rows]/F(3)-F(1)
        return np.clip(data,-1,1)

    def inputs(self,rows=None):
        """Mismo orden y geometria que keyObserve/castSector; se reutilizan raices."""
        if not hasattr(self,'life'): return super().inputs()
        selected=slice(None) if rows is None else np.asarray(rows,dtype=int)
        if self.version==13: return self.lateral_inputs(selected)
        ship=self.ship[selected]; size=len(ship)
        objects=np.concatenate((self.rock[selected],self.life[selected,None,:]),axis=1)
        active=np.concatenate((self.active[selected],self.life_active[selected,None]),axis=1)
        radii=np.concatenate((self.radius[selected],np.full((size,1),12,F)),axis=1)+F(19)
        kinds=np.concatenate((self.kind[selected],np.full((size,1),3,np.int16)),axis=1)
        rel=objects-ship[:,None,:]
        planar=np.sqrt(np.clip(radii*radii-rel[:,:,1]*rel[:,:,1],0,1000000))
        length=np.sqrt(rel[:,:,0]*rel[:,:,0]+rel[:,:,2]*rel[:,:,2])
        raw_entry=length-planar; entry=np.maximum(raw_entry,0)
        along=rel[:,:,0,None]*DIRECTIONS[:,0]+rel[:,:,2,None]*DIRECTIONS[:,1]
        side=np.abs(rel[:,:,0,None]*DIRECTIONS[:,1]-rel[:,:,2,None]*DIRECTIONS[:,0])
        projection=along*F(.923880)+side*F(.382683)
        perpendicular=side*F(.923880)-along*F(.382683)
        outside=(length[:,:,None]>planar[:,:,None])&((along<=0)|(side>along*F(.414214)))
        valid=active&(rel[:,:,1]*rel[:,:,1]<=radii*radii)
        visible=valid[:,:,None]&(~outside|((projection>=0)&(perpendicular<=planar[:,:,None]+F(.0001))))
        distances=np.where(visible,np.minimum(entry[:,:,None],F(180)),F(180))
        nearest=np.argmin(distances,axis=1); distance=distances.min(axis=1)
        # En contacto castSector conserva el ultimo objeto de entrada negativa:
        # su distancia se limita a cero antes de visitar el objeto siguiente.
        overlap=visible&(raw_entry[:,:,None]<0)
        last_overlap=np.where(overlap,np.arange(11)[None,:,None],-1).max(axis=1)
        nearest=np.where(last_overlap>=0,last_overlap,nearest)
        indices=np.arange(size)[:,None]; kind=kinds[indices,nearest]
        encoded=np.array([0,-.5,.5,1],F)[kind]
        data=np.empty((size,25 if self.version==12 else 21),F)
        data[:,0:16:2]=1-F(2)*distance/F(180)
        data[:,1:16:2]=np.where(distance<180,encoded,F(-1))
        if self.version==12:
            # Dos sondas paralelas: interseccion rayo/esfera inflada, no distancia al centro.
            for slot,origin in enumerate((-WING_X,WING_X),8):
                lateral=rel[:,:,0]-origin; along=rel[:,:,2]-WING_Z
                cross2=lateral*lateral+rel[:,:,1]*rel[:,:,1]
                half=np.sqrt(np.maximum(radii*radii-cross2,F(0)))
                valid=active&(cross2<=radii*radii)&(along+half>=0)
                entries=np.where(valid,np.clip(along-half,0,180),F(180))
                target=np.argmin(entries,axis=1); hit=entries.min(axis=1)
                kind=kinds[np.arange(size),target]
                data[:,2*slot]=1-F(2)*hit/F(180)
                data[:,2*slot+1]=np.where(hit<180,np.array([0,-.5,.5,1],F)[kind],F(-1))
        data[:,-5]=-ship[:,0]/F(108); data[:,-4]=-data[:,-5]
        data[:,-3]=F(2)*(ship[:,2]+F(20))/F(120)-F(1); data[:,-2]=-data[:,-3]
        data[:,-1]=F(2)*self.ammo[selected]/F(3)-F(1)
        return np.clip(data,-1,1)

    def _update_life(self,old_ship,running,speed):
        """Mismo orden que ARCADE: dano primero, pickup despues; curar al maximo no suma."""
        moving=self.life_active&running&(self.lives>0)
        previous=self.life.copy(); self.life[:,2]-=moving*speed*F(.02)
        hit=moving&(swept(old_ship,self.ship,previous,self.life,F(23))<2)
        heal=hit&(self.lives<3)
        self.lives[heal]+=1; self.gains[heal]+=1
        self.life_active[hit|(moving&(self.life[:,2]<-220))]=False
        # Como el CPP, un pickup recogido este paso no descuenta aun su espera.
        waiting=(~moving)&running&(self.lives>0)
        self.life_wait-=waiting*F(.02)
        rows=np.flatnonzero(waiting&(self.life_wait<=0))
        self.life_wait[rows]=self.integers(rows,35,61)
        rows=rows[self.lives[rows]<3]
        self.life[rows,0]=self.integers(rows,-90,91); self.life[rows,1]=8; self.life[rows,2]=700
        self.life_active[rows]=True

    def step(self,actions):
        """Recompensas base escalables; fisica y metricas no dependen del feedback."""
        actions=np.asarray(actions,np.int16)
        if actions.shape!=(self.n,) or ((actions<0)|(actions>31)).any():
            raise ValueError('Mascaras de teclas invalidas')
        if self.version==13:
            actions=actions&26  # A/D/espacio; nunca W/S, tampoco al explorar.
            actions=np.where((actions&10)==10,actions&16,actions).astype(np.int16)
        running=(self.lives>0)&(self.ticks<self.episode_ticks)
        old_kills=self.kills.copy(); old_shots=self.shots.copy()
        old_dodges=self.dodges.copy(); old_hits=self.hits.copy(); old_gains=self.gains.copy()
        previous=self.last.copy(); reward=np.zeros(self.n,F)
        factors=self.feedback
        if self.shaping:
            ship_before=self.ship.copy(); life_before=self.life.copy()
            life_was_active=self.life_active.copy()
        rel=self.rock-self.ship[:,None,:]
        aimed=(self.active&(self.kind!=2)&(rel[:,:,2]>19)&(rel[:,:,2]<650)&
               (np.abs(rel[:,:,0])<=self.radius+F(2.5))).any(axis=1)
        for unused in range(6):
            live=(self.lives>0)&(self.ticks<self.episode_ticks)
            self._tick(actions)
            full=self.ammo==3
            self.empty_pending[full]=False; self.empty_charged[full]=False
            began=(self.ammo==0)&(~self.empty_pending)&live
            self.empty_pending[began]=True; self.empty_clock[began]=0
            waiting=self.empty_pending&(~self.empty_charged)&live
            self.empty_clock+=waiting*F(.02)
            charged=waiting&(self.empty_clock>=F(1.99999))
            reward[charged]-=F(.25*factors['empty']); self.empty_charged[charged]=True
            blocked=live&((((actions&10)==2)&(self.ship[:,0]<=F(-107.99)))|
                          (((actions&10)==8)&(self.ship[:,0]>=F(107.99)))|
                          (((actions&5)==1)&(self.ship[:,2]>=F(99.99)))|
                          (((actions&5)==4)&(self.ship[:,2]<=F(-19.99))))
            self.blocked_seconds+=blocked*F(.02); reward-=blocked*F(.002*factors['wall'])
            edge=live&((np.abs(self.ship[:,0])>96)|(self.ship[:,2]<-8)|(self.ship[:,2]>88))
            self.near_edge_seconds+=edge*F(.02)
        done=(self.lives==0)|(self.ticks>=self.episode_ticks)
        reward+=(self.shots-old_shots)*F(.0001*factors['shot'])+(self.kills-old_kills)*F(.02*factors['kill'])
        # Los puntos y la dificultad siguen ARCADE (100/roca). La recompensa
        # espaciada del entrenador DOS se conserva separada: +2 cada diez rocas.
        reward+=((self.kills//10)-(old_kills//10))*F(2*factors['kill'])+(self.dodges-old_dodges)*F(.05*factors['dodge'])
        reward-=(self.lives==0)*running*F(5*factors['death'])+(self.hits-old_hits)*F(2*factors['hit'])
        reward+=(self.gains-old_gains)*F(factors['heal'])-(self.shots-old_shots)*(~aimed)*F(.02*factors['shot'])
        if self.shaping:
            # Pagar progreso controlado por la nave, nunca esperar ni el arrastre del pickup.
            def wall_margin(ship):
                # En esquinas, avanzar en un eje tambien cuenta antes de resolver el otro.
                active=self.wall_start!=0
                margins=np.column_stack((108-self.wall_start[:,0]*ship[:,0],
                                         np.where(self.wall_start[:,1]>0,100-ship[:,2],ship[:,2]+20)))
                return (np.clip(margins,0,16)*active).sum(axis=1)/np.maximum(1,active.sum(axis=1)).astype(F)
            gain=wall_margin(self.ship)-wall_margin(ship_before)
            reward+=np.where((self.lesson==1)&running,F(.08/16*factors['lesson'])*gain,F(0))
            # Mantener fijo el objetivo anterior excluye su movimiento automatico.
            before=np.linalg.norm((life_before-ship_before)[:,[0,2]],axis=1)
            after=np.linalg.norm((life_before-self.ship)[:,[0,2]],axis=1)
            if self.version==13:
                # Alinear X recibe credito aunque la vida todavia este lejos en Z.
                before=np.abs(life_before[:,0]-ship_before[:,0])
                after=np.abs(life_before[:,0]-self.ship[:,0])
            reward+=np.where((self.lesson==4)&life_was_active&running,
                             F(.04*factors['lesson'])*np.clip((before-after)/F(12),-1,1),F(0))
        # Cada objetivo se paga una vez. No hay premio por permanecer en el centro.
        margin_x=np.where(self.wall_start[:,0]>0,108-self.ship[:,0],self.ship[:,0]+108)
        margin_z=np.where(self.wall_start[:,1]>0,100-self.ship[:,2],self.ship[:,2]+20)
        escaped=((self.wall_start[:,0]==0)|(margin_x>=16))&((self.wall_start[:,1]==0)|(margin_z>=16))
        achieved=((self.lesson==1)&escaped)|((self.lesson==2)&(self.dodges>0)&(self.hits==0))|\
                 ((self.lesson==3)&(self.kills>0))|((self.lesson==4)&(self.gains>0))
        newly=achieved&(~self.success)&running
        reward[newly]+=F(.25*factors['lesson']); self.success|=achieved
        if self.shaping:
            # Fallar quieto un ejercicio ya no tiene retorno cero; las partidas normales no cambian.
            exercise=(self.lesson>0)&running
            reward-=exercise*F(.005*factors['lesson'])
            reward-=(exercise&done&(~self.success))*F(.5*factors['lesson'])
        done|=self.success&(self.lesson!=0)
        # Terminar un ejercicio evita acumular premios artificiales de su escena.
        self.episode_ticks[self.success&(self.lesson!=0)]=self.ticks[self.success&(self.lesson!=0)]
        movement=actions&15; prior=previous&15
        horizontal=lambda m:((m&8)!=0).astype(np.int8)-((m&2)!=0)
        vertical=lambda m:((m&1)!=0).astype(np.int8)-((m&4)!=0)
        reversal=(horizontal(movement)*horizontal(prior)<0)|(vertical(movement)*vertical(prior)<0)
        self.reversals+=reversal&running; self.changes+=(movement!=prior)&running
        self.decisions+=running; self.key_counts+=((actions[:,None]&np.array([1,2,4,8,16]))!=0)&running[:,None]
        self.last[:]=actions
        return self.inputs(),reward.astype(F),done

    def restore(self,saved):
        """Restaurar tambien RNG independientes si se guardaron partidas de evaluacion."""
        super().restore(saved)
        if self.rngs and saved.get('independent_rngs'):
            for rng,state in zip(self.rngs,saved['independent_rngs']): rng.bit_generator.state=state

    def snapshot(self):
        saved=super().snapshot()
        if self.rngs: saved['independent_rngs']=[rng.bit_generator.state for rng in self.rngs]
        return saved


class Lessons:
    """Repasar segun deficit y confirmar todas las habilidades antes de graduarse."""
    def __init__(self,minimum=20000,threshold=.8,mixed=.25,saved=None):
        self.minimum=minimum; self.threshold=threshold; self.mixed=mixed
        self.stage=0; self.decisions=0
        self.scores=[0.]*4; self.passes=[0]*4
        self.practice_boost=[0.]*4  # Refuerzo acotado; ninguna habilidad pierde su cuota base.
        if saved is not None:
            if any(saved.get(k)!=getattr(self,k) for k in ('minimum','threshold','mixed')):
                raise ValueError('El curriculum guardado usa otros parametros; elige otra --folder')
            self.stage=int(saved['stage']); self.decisions=int(saved['decisions'])
            if not 0<=self.stage<=4 or self.decisions<0: raise ValueError('Progreso de ejercicios invalido')
            self.scores=list(saved.get('scores',self.scores)); self.passes=list(saved.get('passes',self.passes))
            self.practice_boost=list(saved.get('practice_boost',self.practice_boost))
            if (len(self.scores)!=4 or len(self.passes)!=4 or
                    any(not 0<=score<=1 for score in self.scores) or
                    any(not isinstance(value,int) or not 0<=value<=2 for value in self.passes)):
                raise ValueError('Mediciones de habilidades invalidas')
            if len(self.practice_boost)!=4 or any(not 0<=value<=3 for value in self.practice_boost):
                raise ValueError('Refuerzo de ejercicios invalido')

    @property
    def complete(self):
        """Un hito historico no acredita habilidades que volvieron a empeorar."""
        return self.stage==4 and all(value>=2 for value in self.passes)

    def reset(self,env,rows):
        rows=np.asarray(rows,dtype=int)
        labels=np.zeros(len(rows),np.int8)
        # Antes de graduarse mantener la cuota normal; ante regresion volver al repaso.
        exercise=env.rng.random(len(rows))>=(.8 if self.complete else self.mixed)
        # Practicar tambien las demas habilidades evita perderlas mientras una fase se atasca.
        unlocked=4
        weights=np.maximum(.25,self.threshold-np.asarray(self.scores[:unlocked]))
        weights+=np.asarray(self.practice_boost)
        if self.stage<4 and self.scores[self.stage]<self.threshold:
            weights[self.stage]+=.5
        labels[exercise]=env.rng.choice(np.arange(1,unlocked+1),int(exercise.sum()),p=weights/weights.sum())
        env.reset(rows,lessons=labels)

    def consider(self,results):
        self.scores=[float(results[name]['success_rate']) for name in LESSONS[1:]]
        self.passes=[min(2,value+1) if score>=self.threshold else 0
                     for value,score in zip(self.passes,self.scores)]
        if self.stage>=4 or self.decisions<self.minimum: return False
        # La ultima fase requiere tambien mantener las anteriores, no solo recuperar vida.
        if self.passes[self.stage]>=2 and (self.stage<3 or all(value>=2 for value in self.passes)):
            self.stage+=1; self.decisions=0; return True
        return False

    def snapshot(self):
        return dict(minimum=self.minimum,threshold=self.threshold,mixed=self.mixed,
                    stage=self.stage,decisions=self.decisions,scores=list(self.scores),
                    passes=list(self.passes),practice_boost=list(self.practice_boost),complete=self.complete,
                    name=LESSONS[self.stage+1] if self.stage<4 else 'mixto_con_repaso')
