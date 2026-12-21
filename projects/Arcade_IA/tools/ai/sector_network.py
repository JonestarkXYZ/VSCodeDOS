# Python local: environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Aprendiz central L/v11: Q factorizado, replay amplio y archivos DOS NAVNN09."""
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


def decode_keys(data):
    """Valida la cabecera de 46 bytes; el campo rng DOS no es un contador Adam."""
    if len(data)<KEY_HEADER.size: raise ValueError('Cabecera L/v11 incompleta')
    magic,version,inputs,outputs,episodes,decisions,rng,best,crc,hidden,width,count=KEY_HEADER.unpack_from(data)
    expected=(inputs+1)*width+(hidden-1)*(width+1)*width+(width+1)*6
    if ((magic,version,inputs,outputs)!=(b'NAVNN09\0',11,21,5) or
            not 1<=hidden<=3 or not 4<=width<=16 or count!=expected or
            len(data)!=KEY_HEADER.size+4*count):
        raise ValueError('Modelo distinto de L/v11 o arquitectura invalida')
    checked=bytearray(data); checked[36:40]=bytes(4)
    weights=np.frombuffer(data,dtype='<f4',offset=KEY_HEADER.size).copy()
    if checksum(checked)!=crc or not np.isfinite(weights).all() or (np.abs(weights)>1).any():
        raise ValueError('Checksum o pesos L/v11 invalidos')
    return dict(hidden=hidden,width=width,episodes=episodes,decisions=decisions,
                dos_rng=rng,best_kills=best),weights


class SectorLearner(Learner):
    """TD por lotes con controles proyectados; conserva formato e inferencia L/v11."""
    replay_fields=Learner.replay_fields+('lessons',)

    def __init__(self,seed=1601,hidden=3,width=16,capacity=65536,rate=.02,version=11):
        if version!=11: raise ValueError('SectorLearner requiere formato L/v11')
        super().__init__(seed=seed,hidden=hidden,width=width,capacity=capacity,rate=rate,version=version)
        self.lessons=np.zeros(capacity,np.int8)
        self.dos_rng=123456789
        self.wall_guidance=0.  # El contrato del entrenador activa esta ayuda, no el lector DOS.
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
        for group in groups: self.project_output(group[-1])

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
        return all(self.projected_output(group[-1]) for group in (self.weights,self.target))

    def restore_policy(self,path,profile=None,factors=None):
        """Recuperar solo politica/objetivo validados, sin retroceder RNG ni contadores."""
        with np.load(path,allow_pickle=False) as data:
            meta=json.loads(str(data['meta'])); extra=meta.get('extra',{})
            if (meta['format'],meta['hidden'],meta['width'])!=(11,self.hidden,self.width):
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
        if np.any(epsilon):
            # Permitir mas exploracion en ejercicios sin cambiar la de partidas normales.
            random=self.rng.random(len(states))<epsilon
            actions[random]=self.rng.choice(LEGAL_MASKS,int(random.sum()))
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
        x=-states[:,16]*F(108); z=(states[:,18]+F(1))*F(60)-F(20)
        inward=np.column_stack((z<F(-4),x>F(92),z>F(84),x<F(-92)))
        # El eje con margen recuperado queda neutral; no se ensena a disparar en paredes.
        return np.where(inward,F(.25),F(-.25))

    def fit(self,batch=256):
        if self.count<batch: return None
        idx=self.sample(batch); future=self.next[idx]
        chosen=self.masks(self.forward(future))
        bootstrap=self.q(self.forward(future,self.target),chosen)
        desired=softsign(self.rewards[idx]/F(8)+F(.995)*(~self.terminal[idx])*inverse_softsign(bootstrap))
        activations=self.forward(self.states[idx],cache=True)
        values=activations[-1]; error=np.clip(self.q(values,self.actions[idx])-desired,-1,1)
        signs=np.where((self.actions[idx,None]&BITS)!=0,F(1),F(-1))
        delta=np.empty_like(values)
        delta[:,:5]=error[:,None]*signs*F(.1)*np.square(1-np.abs(values[:,:5]))
        delta[:,5]=error*F(.5)*np.square(1-np.abs(values[:,5]))
        self.last_guidance_loss=None
        walls=self.lessons[idx]==1
        if self.wall_guidance and walls.any():
            # Senal directa para escapar del minimo local de inmovilidad, solo en estas muestras.
            residual=values[walls,:4]-self.wall_targets(self.states[idx[walls]])
            delta[walls,:4]+=F(self.wall_guidance)*residual*np.square(1-np.abs(values[walls,:4]))
            self.last_guidance_loss=float(F(.5)*np.mean(residual*residual))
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

    def save(self,path,extra=None):
        # El RNG LCG se conserva aparte del generador NumPy reanudable.
        extra=dict(extra or {},dos_rng=self.dos_rng)
        super().save(path,extra)

    @classmethod
    def load(cls,path):
        obj,extra=super().load(path)
        if ((obj.lessons[:obj.count]<0)|(obj.lessons[:obj.count]>4)).any():
            raise ValueError('Etiquetas de ejercicios invalidas en replay')
        obj.dos_rng=extra.get('dos_rng',123456789)
        return obj,extra

    @classmethod
    def import_dos(cls,path,capacity=65536,rate=.02,seed=1601):
        meta,values=decode_keys(Path(path).read_bytes())
        obj=cls(seed=seed,hidden=meta['hidden'],width=meta['width'],capacity=capacity,rate=rate)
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
        data=bytearray(KEY_HEADER.pack(b'NAVNN09\0',11,21,5,counters[0],counters[1],
                                      self.dos_rng,counters[2],0,self.hidden,self.width,len(values))+values.tobytes())
        struct.pack_into('<I',data,36,checksum(data)); decode_keys(data)
        atomic_bytes(path,data)
