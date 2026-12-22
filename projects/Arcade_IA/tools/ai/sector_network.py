# Python local: environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Aprendiz L/v11 y M/v12: Q factorizado, replay y formatos DOS aislados."""
from pathlib import Path
import json
import struct
import numpy as np
from projects.Arcade_IA.tools.ai.network import Learner, atomic_bytes, checksum, softsign, inverse_softsign

F=np.float32
KEY_HEADER=struct.Struct('<8s8I3H')
BITS=np.array([1,2,4,8,16],np.int16)
CONTROL_DEADZONE=F(.02)
# Nueve movimientos reales, con/sin disparo; nunca explorar teclas que se cancelan.
LEGAL_MASKS=np.array([vertical|horizontal|shot for shot in (0,16)
                      for vertical in (0,1,4) for horizontal in (0,2,8)],np.int16)
LATERAL_MASKS=np.array([0,2,8,16,18,24],np.int16)


def decode_keys(data):
    """Valida la cabecera de 46 bytes; el campo rng DOS no es un contador Adam."""
    if len(data)<KEY_HEADER.size: raise ValueError('Cabecera L/v11 incompleta')
    magic,version,inputs,outputs,episodes,decisions,rng,best,crc,hidden,width,count=KEY_HEADER.unpack_from(data)
    expected=(inputs+1)*width+(hidden-1)*(width+1)*width+(width+1)*(outputs+1)
    if ((magic,version,inputs,outputs) not in ((b'NAVNN09\0',11,21,5),(b'NAVNN10\0',12,25,5),(b'NAVNN11\0',13,19,5),(b'NAVNN12\0',14,48,6),(b'NAVNN13\0',15,51,6)) or
            not 1<=hidden<=3 or not 4<=width<=16 or count!=expected or
            len(data)!=KEY_HEADER.size+4*count):
        raise ValueError('Modelo distinto de L/v11 o arquitectura invalida')
    checked=bytearray(data); checked[36:40]=bytes(4)
    weights=np.frombuffer(data,dtype='<f4',offset=KEY_HEADER.size).copy()
    if checksum(checked)!=crc or not np.isfinite(weights).all() or (np.abs(weights)>1).any():
        raise ValueError('Checksum o pesos L/v11 invalidos')
    return dict(version=version,hidden=hidden,width=width,episodes=episodes,decisions=decisions,
                dos_rng=rng,best_kills=best),weights


class SectorLearner(Learner):
    """TD por lotes con controles proyectados; conserva formato e inferencia L/v11."""
    replay_fields=Learner.replay_fields+('lessons',)

    def __init__(self,seed=1601,hidden=3,width=16,capacity=65536,rate=.02,version=11):
        if version not in (11,12,13): raise ValueError('SectorLearner requiere L/v11, M/v12 o N/v13')
        super().__init__(seed=seed,hidden=hidden,width=width,capacity=capacity,rate=rate,version=version)
        self.lessons=np.zeros(capacity,np.int8)
        self.dos_rng=123456789
        self.wall_guidance=0.  # El contrato del entrenador activa esta ayuda, no el lector DOS.
        self.dodge_guidance=0.; self.recovery_guidance=0.; self.aim_guidance=0.
        self.last_guidance_loss=None
        # Inicializacion del contrato DOS: capas ocultas aleatorias, salidas cero.
        for w in self.weights[:-1]:
            w[:,:-1]=self.rng.uniform(-np.sqrt(3/(w.shape[1]-1)),np.sqrt(3/(w.shape[1]-1)),w[:,:-1].shape)
            w[:,-1]=F(.01)
        self.weights[-1].fill(0)
        self.target=[w.copy() for w in self.weights]

    @staticmethod
    def masks(values):
        """Una salida positiva activa su tecla; no compiten entre ellas."""
        return ((values[:,:5]>0)*BITS).sum(axis=1).astype(np.int16)

    def project_controls(self,include_target=False):
        """Pesos opuestos y margen de reposo; conservar inferencia DOS y movimientos axiales."""
        groups=(self.weights,self.target) if include_target else (self.weights,)
        for group in groups:
            self.project_output(group[-1])
            if self.version==13:
                # Las salidas W/S siguen reservadas en el formato, pero son constantes negativas.
                group[-1][[0,2],:]=0; group[-1][[0,2],-1]=-CONTROL_DEADZONE

    @staticmethod
    def project_output(output):
        """La migracion de anclas usa exactamente la proyeccion del aprendiz."""
        for positive,negative in ((0,2),(1,3)):
            difference=(output[positive,:-1]-output[negative,:-1])*F(.5)
            common=min(-CONTROL_DEADZONE,(output[positive,-1]+output[negative,-1])*F(.5))
            offset=np.clip((output[positive,-1]-output[negative,-1])*F(.5),-1-common,1+common)
            output[positive,:-1]=difference; output[negative,:-1]=-difference
            # Una zona neutral evita convertir cada eje en una eleccion forzosa +/-.
            output[positive,-1]=common+offset; output[negative,-1]=common-offset

    @staticmethod
    def projected_output(output):
        """La suma de preactivaciones de un eje es negativa para cualquier estado."""
        return all(np.array_equal(output[a,:-1],-output[b,:-1]) and
                   output[a,-1]+output[b,-1]<=-2*CONTROL_DEADZONE+F(1e-6)
                   for a,b in ((0,2),(1,3)))

    def controls_projected(self):
        """Comprobar el contrato de salida sin reinterpretar modelos L/v11 antiguos."""
        return all(self.projected_output(group[-1]) and (self.version!=13 or
                   ((group[-1][[0,2],:-1]==0).all() and (group[-1][[0,2],-1]<0).all()))
                   for group in (self.weights,self.target))

    def restore_policy(self,path,profile=None,factors=None):
        """Recuperar solo politica/objetivo validados, sin retroceder RNG ni contadores."""
        with np.load(path,allow_pickle=False) as data:
            meta=json.loads(str(data['meta'])); extra=meta.get('extra',{})
            if (meta['format'],meta['hidden'],meta['width'])!=(self.version,self.hidden,self.width):
                raise ValueError('Arquitectura de politica de recuperacion incompatible')
            if profile is not None and extra.get('contract',{}).get('profile')!=profile:
                raise ValueError('Politica de recuperacion de otro contrato de entrenamiento')
            if factors is not None and extra.get('feedback',{}).get('accepted_factors')!=factors:
                raise ValueError('Politica de recuperacion de otro perfil de feedback')
            stored={group:[data[f'{group}_{i}'] for i in range(len(self.weights))]
                    for group in ('weights','target')}
            for group,arrays in stored.items():
                for current,array in zip(getattr(self,group),arrays):
                    if (array.shape!=current.shape or not np.isfinite(array).all() or
                            (np.abs(array)>1).any()):
                        raise ValueError('Pesos de recuperacion invalidos')
                if profile is not None and not self.projected_output(arrays[-1]):
                    raise ValueError('Controles de recuperacion sin vincular')
            # No modificar la red si uno solo de los parametros del respaldo es invalido.
            for group,arrays in stored.items():
                for current,array in zip(getattr(self,group),arrays): current[:]=array
        return extra

    @staticmethod
    def q(values,masks):
        signs=np.where((np.asarray(masks)[:,None]&BITS)!=0,F(1),F(-1))
        return np.clip((values[:,5]+(values[:,:5]*signs).mean(axis=1))*F(.5),-1,1)

    def actions_for(self,states,epsilon=0):
        actions=self.masks(self.forward(states))
        if self.version==13:
            actions&=26
            actions=np.where((actions&10)==10,actions&16,actions).astype(np.int16)
        if np.any(epsilon):
            # Permitir mas exploracion en ejercicios sin cambiar la de partidas normales.
            random=self.rng.random(len(states))<epsilon
            actions[random]=self.rng.choice(LATERAL_MASKS if self.version==13 else LEGAL_MASKS,int(random.sum()))
        return actions

    def remember(self,states,actions,rewards,next_states,terminal,lessons=None):
        """Escritura circular vectorizada, sin recorrer cada experiencia en Python."""
        size=len(states)
        if size>self.capacity: raise ValueError('Un lote no puede superar la capacidad del replay')
        idx=(self.head+np.arange(size))%self.capacity
        self.states[idx]=states; self.next[idx]=next_states
        self.actions[idx]=actions; self.rewards[idx]=rewards; self.terminal[idx]=terminal
        self.lessons[idx]=0 if lessons is None else lessons
        self.head=(self.head+size)%self.capacity; self.count=min(self.capacity,self.count+size)
        self.decisions+=size

    def sample(self,batch):
        """Reservar parte del lote a habilidades presentes, sin escanear todo el replay."""
        indices=self.rng.integers(0,self.count,batch)
        pool=self.rng.integers(0,self.count,max(batch*8,256))
        labels=self.lessons[pool]; cursor=0
        groups=[pool[labels==lesson] for lesson in range(5)]
        groups=[group for group in groups if len(group)]
        portion=max(1,batch//max(1,2*len(groups)))
        for candidates in groups:
            take=min(portion,batch-cursor)
            indices[cursor:cursor+take]=self.rng.choice(candidates,take)
            cursor+=take
        self.rng.shuffle(indices)
        return indices

    @staticmethod
    def wall_targets(states):
        """Objetivo de entrenamiento derivado solo de las posiciones que observa la red."""
        x=-states[:,-5]*F(108); z=(states[:,-3]+F(1))*F(60)-F(20)
        inward=np.column_stack((z<F(-4),x>F(92),z>F(84),x<F(-92)))
        # El eje con margen recuperado queda neutral; no se ensena a disparar en paredes.
        return np.where(inward,F(.25),F(-.25))

    def fit(self,batch=256):
        if self.count<batch: return None
        idx=self.sample(batch); future=self.next[idx]
        chosen=self.masks(self.forward(future))
        if self.version==13:
            chosen&=26
            chosen=np.where((chosen&10)==10,chosen&16,chosen).astype(np.int16)
        bootstrap=self.q(self.forward(future,self.target),chosen)
        desired=softsign(self.rewards[idx]/F(8)+F(.995)*(~self.terminal[idx])*inverse_softsign(bootstrap))
        activations=self.forward(self.states[idx],cache=True)
        values=activations[-1]; error=np.clip(self.q(values,self.actions[idx])-desired,-1,1)
        signs=np.where((self.actions[idx,None]&BITS)!=0,F(1),F(-1))
        delta=np.empty_like(values)
        delta[:,:5]=error[:,None]*signs*F(.1)*np.square(1-np.abs(values[:,:5]))
        delta[:,5]=error*F(.5)*np.square(1-np.abs(values[:,5]))
        self.last_guidance_loss=None
        if self.wall_guidance or self.dodge_guidance or self.recovery_guidance or self.aim_guidance:
            # El maestro solo ajusta pesos en replay; inferencia y ARCADE usan la red sola.
            targets,mask=self.movement_targets(self.states[idx],self.lessons[idx])
            strengths=np.select((self.lessons[idx]==1,self.lessons[idx]==2,self.lessons[idx]==3,self.lessons[idx]==4),
                                (self.wall_guidance,self.dodge_guidance,self.aim_guidance,self.recovery_guidance),default=0).astype(F)
            active=mask&(strengths[:,None]>0)
            if active.any():
                residual=(values[:,:4]-targets)*active
                delta[:,:4]+=strengths[:,None]*residual*np.square(1-np.abs(values[:,:4]))
                self.last_guidance_loss=float(F(.5)*np.mean(np.square(residual[active])))
        if self.version==13 and self.aim_guidance:
            # El rayo central observa una zona de colision mas ancha que la bala:
            # solo supervisar disparo en el ejercicio, sin alterar acciones de inferencia.
            states=self.states[idx]; aimed=(self.lessons[idx]==3)&(states[:,2]>-F(.999))&np.isin(states[:,3],(F(0),F(-.5)))
            if aimed.any():
                delta[aimed,4]+=F(self.aim_guidance)*(values[aimed,4]-F(.25))*np.square(1-np.abs(values[aimed,4]))
        np.clip(delta,-1,1,out=delta)
        gradients=[]
        for layer in range(len(self.weights)-1,-1,-1):
            a=activations[layer]; gradient=np.empty_like(self.weights[layer])
            gradient[:,:-1]=delta.T@a/F(batch); gradient[:,-1]=delta.mean(axis=0)
            gradients.append(gradient)
            if layer:
                delta=np.clip(delta@self.weights[layer][:,:-1],-1,1)*np.square(1-np.abs(a))
        for w,g in zip(self.weights,reversed(gradients)):
            w-=F(self.rate)*np.clip(g,-1,1); np.clip(w,-1,1,out=w)
            if not np.isfinite(w).all(): raise FloatingPointError('Gradiente L/v11 no finito')
        # SGD proyectado: exportar los mismos pesos garantiza controles compatibles en ARCADE.
        self.project_controls()
        self.updates+=1
        if self.updates%1000==0: self.target=[w.copy() for w in self.weights]
        return float(np.mean(F(.5)*error*error))

    @staticmethod
    def movement_targets(states,lessons):
        """Etiquetas derivadas de entradas L/M; sin posiciones ocultas de objetos."""
        from projects.Arcade_IA.tools.ai.sector_environment import DIRECTIONS, HULL_BEARINGS, LATERAL_BEARINGS
        targets=SectorLearner.wall_targets(states); mask=np.zeros((len(states),4),bool)
        x=-states[:,-5]*F(108); z=(states[:,-3]+1)*F(60)-F(20)
        walls=lessons==1
        mask[:,0]=mask[:,2]=walls&((z<-4)|(z>84))
        mask[:,1]=mask[:,3]=walls&(np.abs(x)>92)
        lateral=states.shape[1]==19
        directions=LATERAL_BEARINGS if lateral else HULL_BEARINGS if states.shape[1]==25 else DIRECTIONS
        proximity=states[:,:-5:2]; kinds=states[:,1:-5:2]
        visible=proximity>F(-.999)
        gray=visible&(kinds==F(.5))&(directions[:,1]>0)
        weight=gray*(proximity+1); total=weight.sum(axis=1)
        bearing=(weight*directions[:,0]).sum(axis=1)/np.maximum(total,F(.00001))
        away=np.where(bearing>F(.05),-1,np.where(bearing<F(-.05),1,np.where(x>0,-1,1)))
        away=np.where(x>92,-1,np.where(x<-92,1,away))
        dodge=(lessons==2)&(total>0)
        targets[dodge]=F(-.25)
        targets[dodge,1]=np.where(away[dodge]<0,F(.25),F(-.25))
        targets[dodge,3]=np.where(away[dodge]>0,F(.25),F(-.25))
        mask[dodge]=True
        green=visible&(kinds==F(1))
        weight=green*(proximity+1); total=weight.sum(axis=1)
        bearing=(weight*directions[:,0]).sum(axis=1)/np.maximum(total,F(.00001))
        healing=(lessons==4)&(total>0)
        # Alinear el eje horizontal y dejar que la vida se acerque; no huir hacia atras.
        targets[healing]=F(-.25)
        targets[healing,1]=np.where(bearing[healing]<F(-.12),F(.25),F(-.25))
        targets[healing,3]=np.where(bearing[healing]>F(.12),F(.25),F(-.25))
        mask[healing]=True
        if lateral:
            # Punteria tambien practica alineacion; solo amenazas destructibles delanteras.
            targets[healing,1]=np.where(bearing[healing]<F(-.05),F(.25),F(-.25))
            targets[healing,3]=np.where(bearing[healing]>F(.05),F(.25),F(-.25))
            destructible=visible&((kinds==0)|(kinds==F(-.5)))&(directions[:,1]>0)
            weight=destructible*(proximity+1); total=weight.sum(axis=1)
            bearing=(weight*directions[:,0]).sum(axis=1)/np.maximum(total,F(.00001))
            aiming=(lessons==3)&(total>0)
            targets[aiming]=F(-.25)
            targets[aiming,1]=np.where(bearing[aiming]<F(-.05),F(.25),F(-.25))
            targets[aiming,3]=np.where(bearing[aiming]>F(.05),F(.25),F(-.25))
            mask[aiming]=True
            mask[:,0]=mask[:,2]=False  # No propagar etiquetas de movimiento imposible.
        return targets,mask

    def save(self,path,extra=None):
        # El RNG LCG se conserva aparte del generador NumPy reanudable.
        extra=dict(extra or {},dos_rng=self.dos_rng)
        super().save(path,extra)

    @classmethod
    def load(cls,path):
        obj,extra=super().load(path)
        if ((obj.lessons[:obj.count]<0)|(obj.lessons[:obj.count]>4)).any():
            raise ValueError('Etiquetas de ejercicios invalidas en replay')
        if obj.version==13 and not np.isin(obj.actions[:obj.count],LATERAL_MASKS).all():
            raise ValueError('Replay N contiene controles ajenos al movimiento horizontal')
        obj.dos_rng=extra.get('dos_rng',123456789)
        return obj,extra

    @classmethod
    def import_dos(cls,path,capacity=65536,rate=.02,seed=1601):
        meta,values=decode_keys(Path(path).read_bytes())
        obj=cls(seed=seed,hidden=meta['hidden'],width=meta['width'],capacity=capacity,rate=rate,version=meta['version'])
        offset=0
        for w in obj.weights:
            w[:]=values[offset:offset+w.size].reshape(w.shape); offset+=w.size
        obj.target=[w.copy() for w in obj.weights]
        for name in ('episodes','decisions','best_kills','dos_rng'): setattr(obj,name,meta[name])
        return obj

    def export(self,path):
        """Disposicion DOS: cinco ventajas contiguas y despues la cabeza V interna."""
        values=np.concatenate([w.ravel() for w in self.weights]).astype('<f4')
        # Los contadores Python siguen completos en NPZ; la cabecera DOS es uint32.
        counters=[min(int(value),0xffffffff) for value in (self.episodes,self.decisions,self.best_kills)]
        data=bytearray(KEY_HEADER.pack({11:b'NAVNN09\0',12:b'NAVNN10\0',13:b'NAVNN11\0'}[self.version],
                                      self.version,self.states.shape[1],5,counters[0],counters[1],
                                      self.dos_rng,counters[2],0,self.hidden,self.width,len(values))+values.tobytes())
        struct.pack_into('<I',data,36,checksum(data)); decode_keys(data)
        atomic_bytes(path,data)

    @staticmethod
    def expand_front_inputs(matrix):
        """21->25: conservar ocho sectores/posiciones y dejar las dos alas con peso cero."""
        expanded=np.zeros((matrix.shape[0],26),F)
        expanded[:,:16]=matrix[:,:16]
        expanded[:,20:25]=matrix[:,16:21]; expanded[:,-1]=matrix[:,-1]
        return expanded

    @classmethod
    def from_sectors(cls,source,capacity,rate,seed=1601):
        """Transferencia explicita de politica L; replay y evidencias no se reinterpretan."""
        if source.version!=11: raise ValueError('La transferencia de alas requiere una red L/v11')
        obj=cls(seed=seed,hidden=source.hidden,width=source.width,capacity=capacity,rate=rate,version=12)
        for group in ('weights','target'):
            for index,(new,old) in enumerate(zip(getattr(obj,group),getattr(source,group))):
                new[:]=cls.expand_front_inputs(old) if index==0 else old
        obj.rng.bit_generator.state=source.rng.bit_generator.state
        for name in ('episodes','decisions','updates','best_kills','dos_rng'): setattr(obj,name,getattr(source,name))
        return obj
