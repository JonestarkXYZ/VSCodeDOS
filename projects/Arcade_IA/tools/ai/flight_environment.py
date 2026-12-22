"""P14/R15: vuelo X/Z, avance +Y y detector R15 sin alterar colisiones."""
import numpy as np
from projects.Arcade_IA.tools.ai.environment import Batch, F, swept, EMPTY

# Orden identico a NAV3D.H: cinco sondas de casco, ocho diagonales, cuatro laterales.
DIRECTIONS=np.array([[0,1,0]]*5+[
    [-.707107,.707107,0],[.707107,.707107,0],[0,.707107,.707107],[0,.707107,-.707107],
    [-.577350,.577350,.577350],[.577350,.577350,.577350],
    [-.577350,.577350,-.577350],[.577350,.577350,-.577350],
    [-1,0,0],[1,0,0],[0,0,1],[0,0,-1]],F)
ORIGINS=np.zeros((17,3),F)
ORIGINS[1]=(-14.56,-9.36,0); ORIGINS[2]=(14.56,-9.36,0)
ORIGINS[3]=(0,1.04,3.64); ORIGINS[4]=(0,-.52,-1.30)
KINDS=np.array([0,-.5,.5,1,.75],F)
PROXIMITY_RADIUS=F(33)  # Detector solamente: tres radios fisicos de nave (11).
PROXIMITY_SCALE=F(120)


def ray_entries(relative,directions,radii):
    """Interseccion 3D estable en doble precision, incluidos origen dentro y tangencias."""
    p=np.asarray(relative,np.float64); d=np.asarray(directions,np.float64)
    norm=np.square(d).sum(axis=-1); along=(p*d).sum(axis=-1)
    side=np.square(np.cross(p,d)).sum(axis=-1)/norm
    r2=np.square(np.asarray(radii,np.float64)); inside=np.square(p).sum(axis=-1)<=r2
    entry=along/np.sqrt(norm)-np.sqrt(np.maximum(r2-side,0))
    return np.where(inside,0,np.where((along>0)&(side<=r2),np.maximum(entry,0),np.inf))


class FlightBatch(Batch):
    """Reservas y checkpoint comunes; ninguna escena de N/L/M se reinterpreta."""
    def __init__(self,count=128,seed=1601,max_seconds=60,independent=False,shaping=False,version=14):
        if version not in (14,15): raise ValueError('FlightBatch requiere P/v14 o R/v15')
        self.shaping=shaping
        super().__init__(count,seed,max_seconds,independent=independent,version=9)
        self.version=version
        for name in ('life','energy'):
            setattr(self,name,np.zeros((count,3),F))
            setattr(self,name+'_active',np.zeros(count,bool))
            setattr(self,name+'_wait',np.zeros(count,F))
        self.charged=np.ones(count,bool); self.shield=np.zeros(count,bool)
        self.follow=np.zeros((count,2),F); self.camera_velocity=np.zeros((count,2),F)
        self.lesson=np.zeros(count,np.int8); self.success=np.zeros(count,bool)
        for name in ('hits','gains','energy_gains','absorbed','decisions','reversals','changes'):
            setattr(self,name,np.zeros(count,np.int32))
        self.near_edge_seconds=np.zeros(count,F); self.blocked_seconds=np.zeros(count,F)
        self.reset(np.arange(count))

    def integers(self,rows,low,high):
        rows=np.asarray(rows,int)
        return (np.array([self.rngs[int(row)].integers(low,high) for row in rows])
                if self.rngs else self.rng.integers(low,high,len(rows)))

    def spawn(self,rows,cols,z):
        # El argumento historico z representa profundidad; en P corresponde a Y.
        rows=np.asarray(rows,int); cols=np.asarray(cols,int)
        self.rock[rows,cols,0]=self.integers(rows,-170,171)
        self.rock[rows,cols,1]=z
        central=self.integers(rows,0,10)<7
        self.rock[rows,cols,2]=np.where(central,self.integers(rows,-110,111),self.integers(rows,-170,171))
        self.radius[rows,cols]=(7+self.integers(rows,0,31)/10)*self.mesh_radius
        k=self.integers(rows,0,5); self.kind[rows,cols]=np.where(k==0,1,np.where(k<=2,0,2))
        self.active[rows,cols]=True
        for name in ('passed','touched','threat'): getattr(self,name)[rows,cols]=False

    def reset(self,rows,scenarios=None,episode_seconds=None,lessons=None):
        rows=np.asarray(rows,int)
        super().reset(rows,scenarios,episode_seconds)
        self.ship[rows]=0
        if not hasattr(self,'life'): return
        labels=np.zeros(len(rows),np.int8) if lessons is None else np.asarray(lessons,np.int8)
        if labels.shape!=(len(rows),) or ((labels<0)|(labels>4)).any(): raise ValueError('Ejercicios P invalidos')
        self.lesson[rows]=labels; self.success[rows]=False
        self.life_active[rows]=self.energy_active[rows]=False
        self.life_wait[rows]=35; self.energy_wait[rows]=8
        self.charged[rows]=True; self.shield[rows]=False
        self.follow[rows]=self.camera_velocity[rows]=0
        for name in ('hits','gains','energy_gains','absorbed','decisions','reversals','changes','near_edge_seconds','blocked_seconds'):
            getattr(self,name)[rows]=0
        self.rock[rows,:,1]+=510  # Estado al terminar la introduccion de cuatro segundos.
        for row,label in zip(rows,labels):
            if not label: continue
            rr=np.array([row]); draw=lambda lo,hi:int(self.integers(rr,lo,hi)[0])
            self.episode_ticks[row]=250; self.active[row]=False; self.respawn[row]=9999
            self.life_wait[row]=9999
            angle=draw(0,360)*np.pi/180
            if label==1:
                self.ship[row,[0,2]]=np.array([np.cos(angle),np.sin(angle)])*120
            else:
                self.ship[row,[0,2]]=(draw(-45,46),draw(-45,46))
                self.active[row,0]=True; self.radius[row,0]=draw(12,22)
                self.rock[row,0]=self.ship[row]+[draw(-8,9),draw(100,171),draw(-8,9)]
                self.kind[row,0]=2 if label==2 else draw(0,2)
                if label==2: self.ammo[row]=0; self.charged[row]=False
                if label==3:
                    # Practicar alineacion en ambos ejes, no solamente esperar y disparar.
                    self.rock[row,0,[0,2]]+=np.array([draw(-40,41),draw(-40,41)])
                if label==4:
                    self.active[row,0]=False; self.lives[row]=draw(1,3); self.life_active[row]=True
                    self.life[row]=self.ship[row]+[draw(-55,56),draw(130,181),draw(-55,56)]

    def aim(self,rows):
        rel=self.rock[rows]-self.ship[rows,None,:]-np.array([0,19,0],F)
        entry=ray_entries(rel,np.array([0,1,0],F),self.radius[rows])
        entries=np.where(self.active[rows],entry,np.inf)
        target=entries.argmin(axis=1); distance=entries.min(axis=1)
        return target,distance

    def proximity(self,rows):
        """Asteroide por superficie mas proxima dentro del detector, nunca pickups."""
        rows=np.asarray(rows,int)
        relative=self.rock[rows]-self.ship[rows,None,:]
        length2=np.square(relative.astype(np.float64)).sum(axis=2)
        valid=self.active[rows]&(length2<=np.square(self.radius[rows].astype(np.float64)+PROXIMITY_RADIUS))
        clearance=np.sqrt(length2).astype(F)-self.radius[rows]
        distances=np.where(valid,clearance,np.inf)
        target=distances.argmin(axis=1); detected=valid.any(axis=1)
        vector=relative[np.arange(len(rows)),target].copy(); vector[~detected]=0
        return target,detected,vector

    def inputs(self,rows=None):
        if not hasattr(self,'life'): return np.zeros((self.n,48),F)
        rows=np.arange(self.n) if rows is None else np.asarray(rows,int); size=len(rows)
        objects=np.concatenate((self.rock[rows],self.life[rows,None],self.energy[rows,None]),axis=1)
        active=np.concatenate((self.active[rows],self.life_active[rows,None],self.energy_active[rows,None]),axis=1)
        radii=np.concatenate((self.radius[rows],np.full((size,1),12,F),np.full((size,1),8,F)),axis=1)+F(11)
        kinds=np.concatenate((self.kind[rows],np.full((size,1),3),np.full((size,1),4)),axis=1)
        rel=objects[:,:,None,:]-self.ship[rows,None,None,:]-ORIGINS
        entries=ray_entries(rel,DIRECTIONS,radii[:,:,None])
        entries=np.where(active[:,:,None],entries,np.inf)
        target=entries.argmin(axis=1); distance=np.minimum(entries.min(axis=1),360)
        data=np.zeros((size,51 if self.version==15 else 48),F); data[:,:34:2]=1-2*distance/360
        data[:,1:34:2]=np.where(distance<360,KINDS[kinds[np.arange(size)[:,None],target]],-1)
        data[:,34]=self.ship[rows,0]/120; data[:,35]=self.ship[rows,2]/120
        data[:,36]=np.linalg.norm(self.ship[rows][:,[0,2]],axis=1)/120
        data[:,37]=2*self.ammo[rows]/3-1; data[:,38]=self.reload[rows]/10
        data[:,39]=self.cooldown[rows]/F(.18); data[:,40]=self.lives[rows]/3
        data[:,41]=self.invulnerable[rows]/F(1.4); data[:,42]=self.charged[rows]; data[:,43]=self.shield[rows]
        data[:,44]=(95+np.clip(self.score[rows]*F(.015),0,65))/160
        target,distance=self.aim(rows)
        data[:,45]=np.where(distance<650,KINDS[self.kind[rows,target]],-1)
        data[:,46]=np.minimum(distance,650)/650; data[:,47]=self.energy_wait[rows]/14
        if self.version==15: data[:,48:51]=self.proximity(rows)[2]/PROXIMITY_SCALE
        return np.clip(data,-1,1)

    def _camera(self,running):
        delta=self.ship[:,[0,2]]-self.follow; distance=np.linalg.norm(delta,axis=1)
        active=running&(distance>12); t=np.clip((distance-35)/45,0,1)
        rate=F(1.2)+F(4.8)*t*t*(3-2*t)
        desired=delta*(np.maximum(distance-12,0)/np.maximum(distance,F(.00001))*(1-np.exp(-rate*F(.02)))/F(.02))[:,None]
        self.camera_velocity+=(desired-self.camera_velocity)*F(1-np.exp(-10*.02))
        step=self.camera_velocity*F(.02); length=np.linalg.norm(step,axis=1)
        step*=np.minimum(1,np.maximum(distance-12,0)/np.maximum(length,F(.00001)))[:,None]
        self.follow+=step*active[:,None]; self.camera_velocity[~active]=0

    def _behind(self,positions,radii):
        # Misma profundidad de camara que viewDepth/behindFlightCamera, pitch 33 grados.
        return (positions[...,1]+170)*F(np.cos(np.deg2rad(33)))-(positions[...,2]-self.follow[:,None,1]-100)*F(np.sin(np.deg2rad(33)))+radii<0

    def _pickups(self,old_ship,running,speed):
        for name,radius,delay,depth,lo,hi in (('life',12,35,700,-90,91),('energy',8,8,650,-100,101)):
            position=getattr(self,name); active=getattr(self,name+'_active'); wait=getattr(self,name+'_wait')
            moving=active&running&(self.lives>0); previous=position.copy()
            position[:,1]-=moving*speed*F(.02)
            contact=moving&(swept(old_ship,self.ship,previous,position,F(radius+11))<2)
            if name=='life':
                gain=contact&(self.lives<3); self.lives[gain]+=1; self.gains[gain]+=1
            else:
                self.charged[contact]=True; self.energy_gains[contact]+=1
            behind=self._behind(position[:,None,:],F(radius))[:,0]
            active[contact|(moving&behind)]=False
            waiting=(~moving)&running&(self.lives>0)
            if name=='energy': waiting&=~self.charged
            wait-=waiting*F(.02); rows=np.flatnonzero(waiting&(wait<=0))
            wait[rows]=self.integers(rows,35,61) if name=='life' else 8+self.integers(rows,0,7)
            if name=='life': rows=rows[self.lives[rows]<3]
            position[rows,0]=self.integers(rows,lo,hi); position[rows,1]=depth
            position[rows,2]=self.integers(rows,-100,101); active[rows]=True

    def step(self,actions):
        actions=np.asarray(actions,np.int16)
        if actions.shape!=(self.n,) or ((actions<0)|(actions>63)).any(): raise ValueError('Teclas P invalidas')
        running=(self.lives>0)&(self.ticks<self.episode_ticks)
        before={name:getattr(self,name).copy() for name in ('kills','hits','gains','absorbed','shots','dodges')}
        previous=self.last.copy(); ship_before=self.ship.copy(); life_before=self.life.copy()
        if self.version==15:
            rows=np.arange(self.n); target,detected,relative=self.proximity(rows)
            fixed_rock=self.rock[rows,target].copy(); radius=self.radius[rows,target]
            lateral=np.linalg.norm(relative[:,[0,2]],axis=1)
            threat=detected&(relative[:,1]>=0)&(lateral<radius+F(19))&running
        _,aim_distance=self.aim(np.arange(self.n)); reward=np.zeros(self.n,F)
        for unused in range(6): self._tick(actions)
        reward+=(self.kills-before['kills'])*F(.5)+(self.dodges-before['dodges'])*F(.08)
        reward-=(self.hits-before['hits'])*F(2)+(self.lives==0)*running*F(5)
        reward+=(self.gains-before['gains'])*F(1)+(self.absorbed-before['absorbed'])*F(.2)
        reward-=(self.shots-before['shots'])*np.where(aim_distance<650,F(.001),F(.03))
        if self.version==15:
            # Aislar el movimiento de la nave: ni el avance Y, ni destruir/cambiar
            # de objetivo, ni esperar quieto pagan una falsa separacion positiva.
            after=np.linalg.norm((fixed_rock-self.ship)[:,[0,2]],axis=1)
            gain=np.clip((after-lateral)/F(12),-1,1)
            reward+=np.where(threat&self.active[rows,target],F(.08)*gain,F(0))
        radial=np.linalg.norm(self.ship[:,[0,2]],axis=1); old_radial=np.linalg.norm(ship_before[:,[0,2]],axis=1)
        escaped=radial<=104
        achieved=((self.lesson==1)&escaped)|((self.lesson==2)&(self.dodges>0)&(self.hits==0))|((self.lesson==3)&(self.kills>0))|((self.lesson==4)&(self.gains>0))
        newly=achieved&(~self.success)&running; reward[newly]+=F(.25); self.success|=achieved
        if self.shaping:
            reward+=np.where((self.lesson==1)&running,(old_radial-radial)*F(.005),0)
            a=np.linalg.norm((life_before-ship_before)[:,[0,2]],axis=1)
            b=np.linalg.norm((life_before-self.ship)[:,[0,2]],axis=1)
            reward+=np.where((self.lesson==4)&self.life_active&running,np.clip(a-b,-12,12)*F(.003),0)
            reward-=(self.lesson>0)*running*F(.005)
        done=(self.lives==0)|(self.ticks>=self.episode_ticks)|(self.success&(self.lesson!=0))
        self.episode_ticks[self.success&(self.lesson!=0)]=self.ticks[self.success&(self.lesson!=0)]
        self.changes+=((actions&15)!=(previous&15))&running; self.decisions+=running; self.last[:]=actions
        return self.inputs(),reward,done

    def _tick(self, actions):
        running = (self.lives>0)&(self.ticks<self.episode_ticks)
        if not running.any(): return
        dt=F(.02); self.ticks += running; self.seconds += running*dt
        empty = (self.ammo==0)&running
        self.reload += empty*dt
        restored = empty & (self.reload+F(.0001)>=10)
        self.ammo[restored]=3; self.reload[restored]=0
        self.cooldown = np.maximum(self.cooldown-running*dt,0)
        self.invulnerable = np.maximum(self.invulnerable-running*dt,0)
        old_ship = self.ship.copy()
        dx=((actions&8)!=0).astype(F)-((actions&2)!=0)
        dz=((actions&1)!=0).astype(F)-((actions&4)!=0)
        shooting=(actions&16)!=0
        diagonal=(dx!=0)&(dz!=0); dx[diagonal]*=F(.70710678); dz[diagonal]*=F(.70710678)
        self.ship[:,0]+=dx*F(2)*running; self.ship[:,2]+=dz*F(2)*running
        distance=np.linalg.norm(self.ship[:,[0,2]],axis=1)
        scale=np.minimum(F(1),F(120)/np.maximum(distance,F(.00001)))
        self.ship[:,0]*=scale; self.ship[:,2]*=scale
        self.shield|=((actions&32)!=0)&self.charged&running
        self._camera(running)
        edge=running&(distance>108); self.near_edge_seconds+=edge*dt
        blocked=running&(distance>F(120.001)); self.blocked_seconds+=blocked*dt
        attempts = running & shooting & (self.cooldown<=0)
        firing = attempts & (self.ammo>0) & (~self.bactive).any(axis=1)
        self.cooldown[attempts]=F(.18)
        rows=np.flatnonzero(firing); slots=np.argmax(~self.bactive[rows],axis=1)
        self.bullet[rows,slots]=self.ship[rows]; self.bullet[rows,slots,1]+=19
        self.bactive[rows,slots]=True; self.shots[rows]+=1; self.ammo[rows]-=1
        exhausted=rows[self.ammo[rows]==0]; self.empty[exhausted]+=1; self.reload[exhausted]=0
        self.cooldown[rows]=F(.18)
        old_bullet=self.bullet.copy()
        self.bullet[:,:,1]+=self.bactive*running[:,None]*F(9.6)
        self.bactive &= self.bullet[:,:,1]<=1050
        old_rock=self.rock.copy(); was_active=self.active.copy()
        sleeping=(~was_active)&running[:,None]&(self.scenario[:,None]!=EMPTY)
        self.respawn-=sleeping*dt
        rows,cols=np.nonzero(sleeping & (self.respawn<=0))
        new_z=(np.array([self.rngs[int(row)].integers(0,151) for row in rows])
               if self.rngs else self.rng.integers(0,151,len(rows)))
        self.spawn(rows,cols,800+new_z)
        old_rock[rows,cols]=self.rock[rows,cols]
        speed=95+np.clip(self.score*F(.015),0,65)
        self.rock[:,:,1]-=was_active*running[:,None]*speed[:,None]*dt
        # Orden de balas/rocas identico a updateGame; cada bala impacta solo una.
        for slot in np.flatnonzero(self.bactive.any(axis=0)):
            collision=swept(old_bullet[:,slot,None],self.bullet[:,slot,None],old_rock,
                            self.rock,self.radius+F(2.5))
            collision=np.where(self.active & self.bactive[:,slot,None] & running[:,None],collision,2)
            target=np.argmin(collision,axis=1); rows=np.flatnonzero(collision.min(axis=1)<2)
            cols=target[rows]; self.bactive[rows,slot]=False
            destructible=self.kind[rows,cols]!=2; rr=rows[destructible]; cc=cols[destructible]
            self.active[rr,cc]=False; self.respawn[rr,cc]=1
            green=rr[self.kind[rr,cc]==1]; self.ammo[green]=3; self.reload[green]=0
            self.kills[rr]+=1; self.score[rr]=np.minimum(self.score[rr]+100,9999999)
        # Orden por indice identico a DOS: el escudo consume una roca; la siguiente
        # puede causar dano en el mismo paso y activa invulnerabilidad.
        rel=self.rock-self.ship[:,None,:]; valid=self.active&running[:,None]
        self.threat|=valid&(rel[:,:,1]>0)&(rel[:,:,1]<160)&(np.abs(rel[:,:,0])<self.radius+11)&(np.abs(rel[:,:,2])<self.radius+11)
        hit=valid&(swept(old_ship[:,None,:],self.ship[:,None,:],old_rock,self.rock,self.radius+11)<2)
        self.touched|=hit
        for col in range(10):
            contact=hit[:,col]&(self.invulnerable<=0)
            shielded=contact&self.shield
            self.shield[shielded]=False; self.charged[shielded]=False
            self.energy_wait[shielded]=8; self.absorbed[shielded]+=1
            damage=contact&(~shielded)
            self.lives[damage]-=1; self.invulnerable[damage]=F(1.4); self.hits[damage]+=1
            self.active[contact,col]=False; self.respawn[contact,col]=1
        valid=self.active&running[:,None]
        passed=valid&(self.rock[:,:,1]+self.radius<self.ship[:,None,1]-11)&(~self.passed)
        self.passed|=passed
        self.dodges+=(passed&self.threat&(~self.touched)&(self.lives[:,None]>0)).sum(axis=1)
        behind=valid&self._behind(self.rock,self.radius)
        self.active[behind]=False; self.respawn[behind]=F(.2)
        self._pickups(old_ship,running,speed)
