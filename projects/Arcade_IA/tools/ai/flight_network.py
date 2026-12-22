"""P14/R15: seis teclas, ampliacion de entradas y SGD por replay."""
from pathlib import Path
import struct
import numpy as np
from projects.Arcade_IA.tools.ai.network import Learner, softsign, inverse_softsign, atomic_bytes, checksum
from projects.Arcade_IA.tools.ai.sector_network import KEY_HEADER, decode_keys, SectorLearner
from projects.Arcade_IA.tools.ai.flight_environment import DIRECTIONS, ORIGINS, F

BITS=np.array([1,2,4,8,16,32],np.int16)
LEGAL_MASKS=np.array([a|b|c|d for a in (0,1,4) for b in (0,2,8) for c in (0,16) for d in (0,32)],np.int16)


class FlightLearner(Learner):
    """La inferencia solo usa pesos; las guias se aplican exclusivamente al aprender."""
    def __init__(self,seed=1601,hidden=3,width=16,capacity=65536,rate=.003,version=14):
        if version not in (14,15): raise ValueError('FlightLearner requiere P/v14 o R/v15')
        super().__init__(seed,hidden,width,capacity,rate,version)
        self.weights[-1].fill(0); self.project()
        self.target=[w.copy() for w in self.weights]

    def project(self):
        SectorLearner.project_output(self.weights[-1])

    @staticmethod
    def masks(values):
        return ((values[:,:6]>0)*BITS).sum(axis=1).astype(np.int16)

    @staticmethod
    def q(values,actions):
        signs=np.where((actions[:,None]&BITS)!=0,F(1),F(-1))
        return np.clip((values[:,6]+(values[:,:6]*signs).mean(axis=1))*F(.5),-1,1)

    def actions_for(self,states,epsilon=0):
        actions=self.masks(self.forward(states))
        if np.any(epsilon):
            explore=self.rng.random(len(states))<epsilon
            actions[explore]=self.rng.choice(LEGAL_MASKS,int(explore.sum()))
        return actions

    @staticmethod
    def guidance(states):
        """Direccion a partir de rayos visibles, sin consultar posiciones ocultas."""
        proximity=(states[:,:34:2]+1)*F(.5); kinds=states[:,1:34:2]
        visible=proximity>0
        # La sonda del casco y las diagonales aportan una direccion tambien en Z.
        bearings=DIRECTIONS[:,[0,2]]+ORIGINS[:,[0,2]]/F(30)
        weight=proximity*visible
        danger=weight*(kinds==F(.5)); collectible=weight*((kinds==1)|(kinds==F(.75)))
        aim=weight*((kinds==0)|(kinds==F(-.5)))
        vector=-(danger@bearings)*F(2)+(collectible@bearings)+(aim@bearings)*F(.6)
        radial=states[:,36]>F(.85)
        vector[radial]-=states[radial,34:36]*F(4)
        target=np.full((len(states),6),F(-.25)); mask=np.zeros_like(target,bool)
        moving=(np.linalg.norm(vector,axis=1)>F(.05))
        for index,axis,sign in ((0,1,1),(1,0,-1),(2,1,-1),(3,0,1)):
            target[:,index]=np.where(vector[:,axis]*sign>F(.05),F(.25),F(-.25))
            mask[:,index]=moving
        if states.shape[1]==51:
            # El detector cercano tiene prioridad sobre alinearse para disparar.
            near=states[:,48:51]; emergency=np.any(near!=0,axis=1)&(near[:,1]>=0)
            away=-near[:,[0,2]].copy()
            centered=np.linalg.norm(away,axis=1)<F(.001)
            away[centered]=-states[centered,34:36]
            no_axis=np.linalg.norm(away,axis=1)<F(.001)
            away[no_axis,0]=1  # Empate frontal: elegir un eje que permita salir.
            for index,axis,sign in ((0,1,1),(1,0,-1),(2,1,-1),(3,0,1)):
                target[emergency,index]=np.where(away[emergency,axis]*sign>F(.001),F(.25),F(-.25))
                mask[emergency,index]=True
        target[:,4]=np.where((states[:,45]==0)|(states[:,45]==F(-.5)),F(.25),F(-.25))
        mask[:,4]=True
        target[:,5]=np.where((danger.max(axis=1)>F(.6))&(states[:,42]>0),F(.25),F(-.25))
        if states.shape[1]==51:
            target[emergency,5]=np.where(states[emergency,42]>0,F(.25),F(-.25))
        mask[:,5]=True
        return target,mask

    @classmethod
    def from_flight(cls,source,capacity=None,rate=None):
        """P14 -> R15: conservar politica/objetivo; replay y evidencia se renuevan."""
        if source.version!=14: raise ValueError('La ampliacion requiere P/v14')
        obj=cls(hidden=source.hidden,width=source.width,capacity=capacity or source.capacity,
                rate=source.rate if rate is None else rate,version=15)
        for group in ('weights','target'):
            for index,(new,old) in enumerate(zip(getattr(obj,group),getattr(source,group))):
                if index==0:
                    new.fill(0); new[:,:48]=old[:,:48]; new[:,-1]=old[:,-1]
                else: new[:]=old
        obj.rng.bit_generator.state=source.rng.bit_generator.state
        for name in ('episodes','decisions','updates','best_kills'): setattr(obj,name,getattr(source,name))
        return obj

    def fit(self,batch=256):
        if self.count<batch: return None
        idx=self.rng.integers(0,self.count,batch); future=self.next[idx]
        chosen=self.actions_for(future)
        bootstrap=self.q(self.forward(future,self.target),chosen)
        desired=softsign(self.rewards[idx]/F(8)+F(.995)*(~self.terminal[idx])*inverse_softsign(bootstrap))
        activations=self.forward(self.states[idx],cache=True); values=activations[-1]
        error=np.clip(self.q(values,self.actions[idx])-desired,-1,1)
        signs=np.where((self.actions[idx,None]&BITS)!=0,F(1),F(-1))
        delta=np.empty_like(values)
        delta[:,:6]=error[:,None]*signs/F(12)*np.square(1-np.abs(values[:,:6]))
        delta[:,6]=error*F(.5)*np.square(1-np.abs(values[:,6]))
        targets,mask=self.guidance(self.states[idx])
        delta[:,:6]+=F(.20)*mask*(values[:,:6]-targets)*np.square(1-np.abs(values[:,:6]))
        gradients=[]
        for layer in range(len(self.weights)-1,-1,-1):
            a=activations[layer]; gradient=np.empty_like(self.weights[layer])
            gradient[:,:-1]=delta.T@a/F(batch); gradient[:,-1]=delta.mean(axis=0)
            gradients.append(gradient)
            if layer: delta=np.clip(delta@self.weights[layer][:,:-1],-1,1)*np.square(1-np.abs(a))
        for w,g in zip(self.weights,reversed(gradients)):
            w-=F(self.rate)*np.clip(g,-1,1); np.clip(w,-1,1,out=w)
            if not np.isfinite(w).all(): raise FloatingPointError('Pesos P no finitos')
        self.project(); self.updates+=1
        if self.updates%1000==0: self.target=[w.copy() for w in self.weights]
        return float(np.mean(error*error)*F(.5))

    @classmethod
    def import_dos(cls,path,capacity=65536,rate=.003,seed=1601):
        meta,values=decode_keys(Path(path).read_bytes())
        if meta['version'] not in (14,15): raise ValueError('P/v14 necesita un modelo de vuelo 3D')
        obj=cls(seed,meta['hidden'],meta['width'],capacity,rate,version=meta['version']); offset=0
        for w in obj.weights:
            w[:]=values[offset:offset+w.size].reshape(w.shape); offset+=w.size
        obj.target=[w.copy() for w in obj.weights]
        for name in ('episodes','decisions','best_kills'): setattr(obj,name,meta[name])
        return obj

    def export(self,path):
        values=np.concatenate([w.ravel() for w in self.weights]).astype('<f4')
        counters=[min(int(value),0xffffffff) for value in (self.episodes,self.decisions,self.best_kills)]
        data=bytearray(KEY_HEADER.pack(b'NAVNN13\0' if self.version==15 else b'NAVNN12\0',self.version,self.states.shape[1],6,counters[0],counters[1],123456789,
                                      counters[2],0,self.hidden,self.width,len(values))+values.tobytes())
        struct.pack_into('<I',data,36,checksum(data)); decode_keys(data); atomic_bytes(path,data)
