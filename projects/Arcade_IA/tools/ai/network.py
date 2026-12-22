# Python: ../../../../environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Double DQN compacto; estado entrenable completo y exportacion float32 DOS."""
import json
import os
from pathlib import Path
import struct
import time
import numpy as np

INPUTS, ACTIONS = 32, 10
HEADER = struct.Struct('<8s8I4H')
VALUE_SCALE = np.float32(8)


def softsign(values):
    """Normaliza cada suma completa conservando signo y orden, sin exponenciales."""
    return values/(1+np.abs(values))


def inverse_softsign(values):
    """Recupera Q/8 para calcular Bellman en sus unidades originales."""
    return values/np.maximum(np.float32(1e-6),1-np.abs(values))


def replace_file(temporary,path):
    """Mantener atomicidad y tolerar bloqueos breves de archivos en Windows."""
    for attempt in range(8):
        try:
            os.replace(temporary,path)
            return
        except OSError as exc:
            # No reintentar errores de disco ni ocultar permisos persistentes.
            if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32,33) or attempt==7:
                raise
            time.sleep(min(.05*2**attempt,.5))


def atomic_bytes(path, data):
    """Un lector ve la version previa o la nueva, nunca un archivo a medio escribir."""
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.tmp')
    with temporary.open('wb') as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    replace_file(temporary,path)


def checksum(data):
    value=2166136261
    for byte in data: value=((value^byte)*16777619)&0xffffffff
    return value


def decode_dos(data):
    """Valida formato, dimensiones y checksum antes de exponer parametros."""
    if len(data)<HEADER.size: raise ValueError('Cabecera neuronal incompleta')
    magic,version,inputs,actions,episodes,decisions,updates,best,crc,hidden,width,count,margin=HEADER.unpack_from(data)
    expected=(inputs+1)*width+(hidden-1)*(width+1)*width+(width+1)*actions
    if ((magic,version) not in ((b'NAVNN03\0',5),(b'NAVNN05\0',7),(b'NAVNN07\0',9)) or inputs!=32 or actions!=10 or
        not 1<=hidden<=3 or not 4<=width<=16 or margin>1000 or count!=expected or len(data)!=HEADER.size+4*count):
        raise ValueError('Formato o dimensiones neuronales incorrectos')
    checked=bytearray(data); checked[36:40]=bytes(4)
    weights=np.frombuffer(data,dtype='<f4',offset=HEADER.size).copy()
    if checksum(checked)!=crc or not np.isfinite(weights).all() or np.abs(weights).max()>(1 if version in (7,9) else 8):
        raise ValueError('Checkpoint neuronal invalido')
    return dict(version=version,inputs=inputs,actions=actions,episodes=episodes,decisions=decisions,
                updates=updates,best_kills=best,hidden_layers=hidden,width=width,parameters=count,
                action_margin=margin/1000,checksum_ok=True), weights


class Learner:
    """Adam, Huber, Double DQN, target separado y replay uniforme de 32768 muestras."""
    replay_fields=('states','next','actions','rewards','terminal')
    def __init__(self, seed=1, hidden=2, width=16, capacity=32768, rate=.0003, version=9):
        if not 1<=hidden<=3 or not 4<=width<=16 or not 128<=capacity<=1000000:
            raise ValueError('Arquitectura o capacidad fuera de rango')
        if version not in (5,7,9,11,12,13,14,15): raise ValueError('Version de red no admitida')
        if version in (11,12,13,14,15) and type(self) is Learner:
            raise ValueError('L/v11 requiere SectorLearner; no reinterpretar sus cinco teclas como v9')
        self.version=version
        self.hidden=hidden; self.width=width; self.capacity=capacity; self.rate=rate
        self.margin=0 if version in (7,9,11,12,13,14,15) else .005
        self.rng=np.random.default_rng(seed); self.decisions=self.episodes=self.updates=self.best_kills=0
        self.count=self.head=0
        inputs,outputs=(({11:21,12:25,13:19,14:48,15:51}[version]),7 if version in (14,15) else 6) if version in (11,12,13,14,15) else (32,10)
        sizes=[inputs]+[width]*hidden+[outputs]
        self.weights=[]
        for i,(a,b) in enumerate(zip(sizes,sizes[1:])):
            w=np.zeros((b,a+1),np.float32)
            if i<hidden: w[:,:a]=self.rng.uniform(-np.sqrt(6/a),np.sqrt(6/a),(b,a))
            if version in (7,9,11,12,13,14,15): np.clip(w,-1,1,out=w)
            self.weights.append(w)
        self.target=[w.copy() for w in self.weights]
        self.m=[np.zeros_like(w) for w in self.weights]; self.v=[w.copy() for w in self.m]
        self.states=np.zeros((capacity,inputs),np.float32); self.next=self.states.copy()
        self.actions=np.zeros(capacity,np.int16); self.rewards=np.zeros(capacity,np.float32)
        self.terminal=np.zeros(capacity,bool)

    def forward(self, states, weights=None, cache=False):
        states=np.asarray(states,np.float32)
        if not np.isfinite(states).all(): raise ValueError('Entrada neuronal no finita')
        if self.version in (7,9,11,12,13,14,15): states=np.clip(states,-1,1)
        activations=[states]
        weights=self.weights if weights is None else weights
        for i,w in enumerate(weights):
            values=states@w[:,:-1].T+w[:,-1]
            states=(softsign(values) if self.version in (7,9,11,12,13,14,15) else
                    np.where(values>=0,values,.01*values) if i<self.hidden else values)
            activations.append(states)
        return activations if cache else states

    def actions_for(self, states, epsilon=0):
        values=self.forward(states)
        # Desempate estable: la inferencia no introduce azar ni consume RNG.
        actions=np.argmax(values,axis=1)
        # Histeresis: mantener la accion anterior si la ventaja es insignificante.
        # Se exporta en el modelo y se aplica tambien en DOS, no oculta azar.
        previous=np.argmax(states[:,23:28],axis=1)*2+np.rint(states[:,28]).astype(int)
        rows=np.arange(len(states))
        actions=np.where(values[rows,actions]-values[rows,previous]<=self.margin,previous,actions)
        if epsilon:
            random=self.rng.random(len(states))<epsilon
            actions[random]=self.rng.integers(0,10,random.sum())
        return actions

    def remember(self, states, actions, rewards, next_states, terminal):
        for i in range(len(states)):
            j=self.head
            self.states[j]=states[i]; self.next[j]=next_states[i]; self.actions[j]=actions[i]
            self.rewards[j]=rewards[i]; self.terminal[j]=terminal[i]
            self.head=(j+1)%self.capacity; self.count=min(self.count+1,self.capacity)
        self.decisions+=len(states)

    def fit(self, batch=128):
        if self.count<batch: return None
        idx=self.rng.integers(0,self.count,batch)
        nxt=self.next[idx]
        chosen=np.argmax(self.forward(nxt),axis=1)
        bootstrap=self.forward(nxt,self.target)[np.arange(batch),chosen]
        if self.version in (7,9):
            # Transformar Bellman completo: no sumar recompensa cruda a Q comprimido.
            target=softsign(self.rewards[idx]/VALUE_SCALE+np.float32(.99)*(~self.terminal[idx])*inverse_softsign(bootstrap))
        else:
            target=np.clip(self.rewards[idx]+np.float32(.99)*(~self.terminal[idx])*bootstrap,-20,30)
        activations=self.forward(self.states[idx],cache=True)
        delta=np.zeros((batch,10),np.float32)
        errors=activations[-1][np.arange(batch),self.actions[idx]]-target
        delta[np.arange(batch),self.actions[idx]]=np.clip(errors,-1,1)/batch
        if self.version in (7,9): delta*=np.square(1-np.abs(activations[-1]))
        gradients=[]
        for l in range(len(self.weights)-1,-1,-1):
            a=activations[l]
            grad=np.empty_like(self.weights[l]); grad[:,:-1]=delta.T@a; grad[:,-1]=delta.sum(axis=0)
            gradients.append(grad)
            if l:
                derivative=np.square(1-np.abs(a)) if self.version in (7,9) else np.where(a>=0,1,.01)
                delta=(delta@self.weights[l][:,:-1])*derivative
        self.updates+=1
        for i,g in enumerate(reversed(gradients)):
            limit=1 if self.version in (7,9) else 5
            np.clip(g,-limit,limit,out=g)
            self.m[i]=.9*self.m[i]+.1*g; self.v[i]=.999*self.v[i]+.001*g*g
            step=(self.m[i]/(1-.9**self.updates))/(np.sqrt(self.v[i]/(1-.999**self.updates))+1e-8)
            if self.version in (7,9): np.clip(step,-1,1,out=step)
            self.weights[i]-=self.rate*step
            bound=1 if self.version in (7,9) else 8
            np.clip(self.weights[i],-bound,bound,out=self.weights[i])
            if not np.isfinite(self.weights[i]).all(): raise FloatingPointError('Pesos no finitos')
        if self.updates%1000==0: self.target=[w.copy() for w in self.weights]
        return float(np.mean(np.where(np.abs(errors)<1,.5*errors*errors,np.abs(errors)-.5)))

    def save(self, path, extra=None):
        meta=dict(format=self.version,hidden=self.hidden,width=self.width,capacity=self.capacity,rate=self.rate,margin=self.margin,
                  decisions=self.decisions,episodes=self.episodes,updates=self.updates,
                  best_kills=self.best_kills,head=self.head,count=self.count,rng=self.rng.bit_generator.state,
                  extra=extra or {})
        arrays={'meta':np.array(json.dumps(meta))}
        for group in ('weights','target','m','v'):
            arrays.update({f'{group}_{i}':w for i,w in enumerate(getattr(self,group))})
        for name in self.replay_fields: arrays[name]=getattr(self,name)[:self.count]
        path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
        temporary=path.with_name(path.name+'.tmp')
        with temporary.open('wb') as stream:
            # Replay L/v11 sin comprimir: el guardado no dedica CPU a comprimir megabytes.
            save_npz=np.savez if self.version in (11,12,13,14,15) else np.savez_compressed
            save_npz(stream,**arrays); stream.flush(); os.fsync(stream.fileno())
        replace_file(temporary,path)

    @classmethod
    def load(cls, path):
        with np.load(path,allow_pickle=False) as data:
            meta=json.loads(str(data['meta']))
            if meta['format'] not in (5,7,9,11,12,13,14,15): raise ValueError('No es un entrenamiento NAVIA compatible')
            obj=cls(hidden=meta['hidden'],width=meta['width'],capacity=meta['capacity'],rate=meta['rate'],version=meta['format'])
            obj.margin=meta.get('margin',.005)
            if not 0<=obj.margin<=1: raise ValueError('Margen de accion invalido')
            for name in ('decisions','episodes','updates','best_kills','head','count'): setattr(obj,name,meta[name])
            if not 0<=obj.count<=obj.capacity or not 0<=obj.head<obj.capacity: raise ValueError('Replay invalido')
            for group in ('weights','target','m','v'):
                for i,w in enumerate(getattr(obj,group)):
                    stored=data[f'{group}_{i}']
                    if stored.shape!=w.shape or not np.isfinite(stored).all(): raise ValueError('Pesos invalidos')
                    if group in ('weights','target') and np.abs(stored).max()>(1 if obj.version in (7,9,11,12,13,14,15) else 8): raise ValueError('Pesos fuera de rango')
                    if group=='v' and (stored<0).any(): raise ValueError('Estado Adam invalido')
                    w[:]=stored
            for name in obj.replay_fields:
                arr=data[name]
                if arr.shape!=getattr(obj,name)[:obj.count].shape or not np.isfinite(arr).all(): raise ValueError('Replay invalido')
                if name in ('states','next') and (np.abs(arr)>1.0001).any(): raise ValueError('Entradas fuera de rango')
                if name=='actions' and ((arr<0)|(arr>=(64 if obj.version in (14,15) else 32 if obj.version in (11,12,13) else 10))).any(): raise ValueError('Accion de replay invalida')
                getattr(obj,name)[:obj.count]=arr
            obj.rng.bit_generator.state=meta['rng']
            return obj,meta['extra']

    def export(self, path):
        values=np.concatenate([w.ravel() for w in self.weights]).astype('<f4')
        magic=b'NAVNN07\0' if self.version==9 else (b'NAVNN05\0' if self.version==7 else b'NAVNN03\0')
        data=bytearray(HEADER.pack(magic,self.version,32,10,self.episodes,self.decisions,self.updates,
                                   self.best_kills,0,self.hidden,self.width,len(values),round(self.margin*1000))+values.tobytes())
        struct.pack_into('<I',data,36,checksum(data)); decode_dos(data)
        atomic_bytes(path,data)
