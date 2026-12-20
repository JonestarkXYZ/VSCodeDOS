# Python local: environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Aprendiz central L/v11: Q factorizado, replay amplio y archivos DOS NAVNN09."""
from pathlib import Path
import struct
import numpy as np
from projects.Arcade_IA.tools.ai.network import Learner, atomic_bytes, checksum, softsign, inverse_softsign

F=np.float32
KEY_HEADER=struct.Struct('<8s8I3H')
BITS=np.array([1,2,4,8,16],np.int16)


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
    """SGD por lotes: conserva el TD y las cinco ventajas de keyFit en NAVKEY.H."""
    replay_fields=Learner.replay_fields+('lessons',)

    def __init__(self,seed=1601,hidden=3,width=16,capacity=65536,rate=.02,version=11):
        if version!=11: raise ValueError('SectorLearner requiere formato L/v11')
        super().__init__(seed=seed,hidden=hidden,width=width,capacity=capacity,rate=rate,version=version)
        self.lessons=np.zeros(capacity,np.int8)
        self.dos_rng=123456789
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

    @staticmethod
    def q(values,masks):
        signs=np.where((np.asarray(masks)[:,None]&BITS)!=0,F(1),F(-1))
        return np.clip((values[:,5]+(values[:,:5]*signs).mean(axis=1))*F(.5),-1,1)

    def actions_for(self,states,epsilon=0):
        actions=self.masks(self.forward(states))
        if np.any(epsilon):
            # Permitir mas exploracion en ejercicios sin cambiar la de partidas normales.
            random=self.rng.random(len(states))<epsilon
            actions[random]=self.rng.integers(0,32,int(random.sum()))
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
