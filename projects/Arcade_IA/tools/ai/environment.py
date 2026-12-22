# Python: ../../../../environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Simulacion por lotes de las reglas ARCADE, sin graficos ni reloj de pared.

El contrato DOS se comprueba con estados preparados, no equiparando el RNG de
NumPy con rand() de Turbo C. Todos los movimientos usan pasos float32 de 20 ms.
"""
from pathlib import Path
import numpy as np

F = np.float32
RAYS = np.array([[-.422618,.906308],[0,1],[.422618,.906308],[-.866025,.5],
                 [.866025,.5],[-.866025,-.5],[.866025,-.5],[0,-1]], dtype=F)
SCENARIOS = ('normal','red','green','armored','reload','edge','dense','fast',
             'empty','only_green','only_red','only_armored')
EMPTY, ONLY_GREEN, ONLY_RED, ONLY_ARMORED = 8, 9, 10, 11


def swept(a0, a1, b0, b1, radius):
    """Misma distancia minima del segmento relativo que sweptHit en ARCADE."""
    delta = a0-b0
    velocity = a1-b1-delta
    length = (velocity*velocity).sum(axis=-1)
    t = np.clip(-(delta*velocity).sum(axis=-1)/np.maximum(length,F(.00001)),0,1)
    t = np.where(length > F(.00001),t,0)
    nearest = delta+t[...,None]*velocity
    return np.where((nearest*nearest).sum(axis=-1) <= radius*radius,t,F(2))


class Batch:
    """Reservas fijas: N naves, 10 rocas y 16 balas por partida independiente."""
    def __init__(self, count=16, seed=1, max_seconds=60, root=None, independent=False, version=9):
        # Una version desconocida no puede heredar silenciosamente otro sensor.
        if version not in (5,7,9): raise ValueError('Version de sensores NAVIA desconocida')
        self.version = version
        self.ray_range = F(180 if version==9 else 360)
        self.n = count
        self.rng = np.random.default_rng(seed)
        self.rngs = [np.random.default_rng(seed+i) for i in range(count)] if independent else None
        self.max_seconds = max_seconds
        root = Path(root or Path(__file__).resolve().parents[2])
        vertices = [list(map(float,line.split()[1:4])) for line in
                    (root/'models/roca.obj').read_text().splitlines() if line.startswith('v ')]
        self.mesh_radius = F(np.sqrt(np.square(vertices).sum(axis=1).max()))
        self.ship = np.zeros((count,3),F)
        self.rock = np.zeros((count,10,3),F)
        self.radius = np.zeros((count,10),F)
        self.kind = np.zeros((count,10),np.int16)
        self.active = np.zeros((count,10),bool)
        self.respawn = np.zeros((count,10),F)
        self.passed = np.zeros((count,10),bool)
        self.touched = np.zeros((count,10),bool)
        self.threat = np.zeros((count,10),bool)
        self.bullet = np.zeros((count,16,3),F)
        self.bactive = np.zeros((count,16),bool)
        for name in ('seconds','reload','cooldown','invulnerable'):
            setattr(self,name,np.zeros(count,F))
        for name in ('ammo','lives','kills','score','dodges','shots','empty','last','ticks'):
            setattr(self,name,np.zeros(count,np.int32))
        self.scenario = np.zeros(count,np.int16)
        self.episode_ticks = np.full(count,round(max_seconds*50),np.int32)
        self.reset(np.arange(count))

    def spawn(self, rows, cols, z):
        """Distribuciones del juego; la rotacion visual no afecta a las esferas."""
        n = len(rows)
        def integers(low, high):
            return (np.array([self.rngs[int(row)].integers(low,high) for row in rows])
                    if self.rngs else self.rng.integers(low,high,n))
        self.rock[rows,cols,0] = integers(-105,106)
        self.rock[rows,cols,1] = integers(0,11)
        self.rock[rows,cols,2] = z
        self.radius[rows,cols] = (7+integers(0,31)/10)*self.mesh_radius
        k = integers(0,5)
        self.kind[rows,cols] = np.where(k==0,1,np.where(k<=2,0,2))
        # Las fases por tipo tambien restringen cada reaparicion posterior.
        mode = self.scenario[rows]
        for scenario, kind in ((ONLY_GREEN,1),(ONLY_RED,0),(ONLY_ARMORED,2)):
            self.kind[rows[mode==scenario],cols[mode==scenario]] = kind
        self.active[rows,cols] = True
        for attr in ('passed','touched','threat'):
            getattr(self,attr)[rows,cols] = False

    def reset(self, rows, scenarios=None, episode_seconds=None):
        """Los ejercicios historicos preparan estados; las fases 8..11 duran el episodio."""
        rows = np.asarray(rows,dtype=int)
        if not len(rows): return
        scenarios = np.zeros(len(rows),int) if scenarios is None else np.asarray(scenarios,int)
        seconds = self.max_seconds if episode_seconds is None else episode_seconds
        if (scenarios.shape != (len(rows),) or (scenarios<0).any() or
                (scenarios>=len(SCENARIOS)).any() or not np.isfinite(seconds) or
                not 0<seconds<=self.max_seconds):
            raise ValueError('Escenarios o limite temporal de episodio invalidos')
        self.scenario[rows] = scenarios
        self.episode_ticks[rows] = max(1,round(seconds*50))
        self.ship[rows] = (0,5,0)
        self.bactive[rows] = False
        self.ammo[rows] = 3
        self.lives[rows] = 3
        for name in ('seconds','reload','cooldown','invulnerable','kills','score','dodges',
                     'shots','empty','last','ticks'):
            getattr(self,name)[rows] = 0
        self.respawn[rows] = 0
        rr = np.repeat(rows,10); cc = np.tile(np.arange(10),len(rows))
        self.spawn(rr,cc,F(210)+cc*F(65))
        for row, scenario in zip(rows,scenarios):
            if scenario == 0: continue
            if scenario == EMPTY:
                self.active[row] = False
                continue
            if scenario in (ONLY_GREEN,ONLY_RED,ONLY_ARMORED): continue
            self.active[row] = False
            self.respawn[row] = 2 # Retorno progresivo a una partida completa.
            self.active[row,0] = True
            self.rock[row,0] = (0,5,self.rng.uniform(75,220))
            self.radius[row,0] = 15
            self.kind[row,0] = 0
            if scenario == 2: # Verde: oportunidad real de recuperar municion.
                self.kind[row,0] = 1; self.ammo[row] = 1
            elif scenario == 3: self.kind[row,0] = 2
            elif scenario == 4:
                self.ammo[row] = 0; self.reload[row] = self.rng.uniform(7,9.8)
                self.rock[row,0,2] = self.rng.uniform(130,260)
            elif scenario == 5:
                self.ship[row,0] = self.rng.choice([-104,104])
                self.rock[row,0,0] = self.ship[row,0]
            elif scenario == 6:
                self.active[row,:3] = True
                self.rock[row,:3] = [[-35,5,120],[0,5,180],[35,5,240]]
                self.kind[row,:3] = [2,0,1]
            elif scenario == 7: self.score[row] = 4300

    def inputs(self):
        """32 entradas; mismo orden y normalizacion que NAVFAST.H."""
        rel = self.rock-self.ship[:,None,:]
        along = rel[:,:,0,None]*RAYS[:,0]+rel[:,:,2,None]*RAYS[:,1]
        distance2 = np.square(rel).sum(axis=2)[:,:,None]-along*along
        radius2 = np.square(self.radius+11)[:,:,None]
        half = np.sqrt(np.maximum(radius2-distance2,0))
        valid = self.active[:,:,None] & (distance2<=radius2) & (along+half>=0)
        entry = np.where(valid,np.maximum(along-half,0),self.ray_range)
        nearest = np.argmin(entry,axis=1)
        distances = np.minimum(entry.min(axis=1),self.ray_range)
        data = np.zeros((self.n,32),F)
        data[:,:8] = distances/self.ray_range
        center = self.kind[np.arange(self.n),nearest[:,1]]
        for k in range(3): data[:,8+k] = (distances[:,1]<self.ray_range) & (center==k)
        data[:,11] = self.ship[:,0]/108
        data[:,12] = (self.ship[:,2]+20)/120
        data[:,13] = self.ammo/3
        data[:,14] = np.where(self.ammo==0,np.maximum(10-self.reload,0)/10,0)
        data[:,15] = self.cooldown/F(.18)
        data[:,16] = self.lives/3
        data[:,17] = self.invulnerable/F(1.4)
        data[:,18] = (95+np.clip(self.score*F(.015),0,65))/160
        for armored, offset in [(False,19),(True,29)]:
            ok = self.active & (rel[:,:,2]>19) & (rel[:,:,2]<650) & ((self.kind==2)==armored)
            target = np.argmin(np.where(ok,rel[:,:,2],10000),axis=1)
            present = ok.any(axis=1); idx = np.arange(self.n)
            data[:,offset] = np.where(present,np.clip(rel[idx,target,0]/216,-1,1),0)
            data[:,offset+1] = np.where(present,rel[idx,target,2]/650,0)
            if armored: data[:,31] = present
            else:
                data[:,21] = present & (self.kind[idx,target]==1)
                data[:,22] = present
        data[np.arange(self.n),23+self.last//2] = 1
        data[:,28] = self.last%2
        return np.clip(data,-1,1)  # Toda senal neuronal queda dentro del contrato.

    def snapshot(self):
        """Incluye escenas y RNG, para reanudar tambien las partidas en curso."""
        return dict(format=1,count=self.n,max_seconds=self.max_seconds,sensor_version=self.version,
                    rng=self.rng.bit_generator.state,
                    arrays={name:value.tolist() for name,value in vars(self).items()
                            if isinstance(value,np.ndarray)})

    def restore(self, saved):
        if saved.get('sensor_version',7)!=self.version:
            raise ValueError('La escena pertenece a otra version de sensores; usa una carpeta nueva')
        if saved['format']!=1 or saved['count']!=self.n or saved['max_seconds']!=self.max_seconds:
            raise ValueError('La escena guardada requiere el mismo numero de entornos y limite temporal')
        for name,value in saved['arrays'].items():
            target=getattr(self,name,None); source=np.asarray(value)
            if not isinstance(target,np.ndarray) or target.shape!=source.shape or not np.isfinite(source).all():
                raise ValueError('Escena guardada invalida')
            target[:]=source
        self.rng.bit_generator.state=saved['rng']

    def step(self, actions):
        """Una decision dura seis pasos. Retorna terminal antes de cualquier reset."""
        actions = np.asarray(actions,int)
        old_kills=self.kills.copy(); old_lives=self.lives.copy()
        old_dodges=self.dodges.copy(); old_shots=self.shots.copy(); old_empty=self.empty.copy()
        rel = self.rock-self.ship[:,None,:]
        aimed = (self.active & (self.kind!=2) & (rel[:,:,2]>19) & (rel[:,:,2]<650)
                 & (np.abs(rel[:,:,0])<=self.radius+F(2.5))).any(axis=1)
        previous = self.last.copy()
        for _ in range(6): self._tick(actions)
        reward = ((self.kills-old_kills)*F(1.0)+(self.dodges-old_dodges)*F(.03)
                  -(old_lives-self.lives)*F(1.5)-(self.lives==0)*F(1.5)
                  -(self.empty-old_empty)*F(.05)-(self.shots-old_shots)*F(.005)
                  -(self.shots-old_shots)*(~aimed)*F(.03)
                  +np.where(self.scenario==EMPTY,F(0),F(.002)))
        # Evitar una preferencia arbitraria por izquierda/derecha; solo reversas.
        pm=previous//2; cm=actions//2
        reversal=((pm==1)&(cm==2))|((pm==2)&(cm==1))|((pm==3)&(cm==4))|((pm==4)&(cm==3))
        reward -= reversal*F(.005)
        self.last[:] = actions
        return self.inputs(),reward.astype(F),(self.lives==0)|(self.ticks>=self.episode_ticks)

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
        if self.version in (11,12,13):
            # L: teclas W/A/S/D/Espacio simultaneas; las opuestas se cancelan.
            dx=((actions&8)!=0).astype(F)-((actions&2)!=0)
            dz=((actions&1)!=0).astype(F)-((actions&4)!=0)
            shooting=(actions&16)!=0
        else:
            movement=actions//2
            dx=(movement==2).astype(F)-(movement==1)
            dz=(movement==3).astype(F)-(movement==4)
            shooting=actions%2==1
        self.ship[:,0] = np.clip(self.ship[:,0]+dx*2*running,-108,108)
        self.ship[:,2] = np.clip(self.ship[:,2]+dz*F(1.7)*running,-20,100)
        attempts = running & shooting & (self.cooldown<=0)
        firing = attempts & (self.ammo>0) & (~self.bactive).any(axis=1)
        if self.version in (9,11,12,13): self.cooldown[attempts]=F(.18)
        rows=np.flatnonzero(firing); slots=np.argmax(~self.bactive[rows],axis=1)
        self.bullet[rows,slots]=self.ship[rows]; self.bullet[rows,slots,2]+=19
        self.bactive[rows,slots]=True; self.shots[rows]+=1; self.ammo[rows]-=1
        exhausted=rows[self.ammo[rows]==0]; self.empty[exhausted]+=1; self.reload[exhausted]=0
        self.cooldown[rows]=F(.18)
        old_bullet=self.bullet.copy()
        self.bullet[:,:,2]+=self.bactive*running[:,None]*F(9.6)
        self.bactive &= self.bullet[:,:,2]<=1050
        old_rock=self.rock.copy(); was_active=self.active.copy()
        sleeping=(~was_active)&running[:,None]&(self.scenario[:,None]!=EMPTY)
        self.respawn-=sleeping*dt
        rows,cols=np.nonzero(sleeping & (self.respawn<=0))
        new_z=(np.array([self.rngs[int(row)].integers(0,151) for row in rows])
               if self.rngs else self.rng.integers(0,151,len(rows)))
        self.spawn(rows,cols,800+new_z)
        old_rock[rows,cols]=self.rock[rows,cols]
        speed=95+np.clip(self.score*F(.015),0,65)
        self.rock[:,:,2]-=was_active*running[:,None]*speed[:,None]*dt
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
        # Resolver juntas las diez rocas. Solo la primera puede causar dano en
        # este paso: su impacto activa invulnerabilidad, igual que el bucle DOS.
        rel=self.rock-self.ship[:,None,:]; valid=self.active & running[:,None]
        self.threat |= valid & (rel[:,:,2]>0)&(rel[:,:,2]<160)&(np.abs(rel[:,:,0])<self.radius+11)
        hit=valid & (swept(old_ship[:,None,:],self.ship[:,None,:],old_rock,self.rock,self.radius+11)<2)
        self.touched |= hit
        damage=hit & (self.invulnerable[:,None]<=0)
        rows=np.flatnonzero(damage.any(axis=1)); cols=np.argmax(damage[rows],axis=1)
        self.active[rows,cols]=False; self.respawn[rows,cols]=1
        self.lives[rows]-=1; self.invulnerable[rows]=F(1.4)
        if self.version in (11,12,13): self.hits[rows]+=1
        valid=self.active & running[:,None]
        passed=valid & (self.rock[:,:,2]+self.radius<self.ship[:,None,2]-11)&(~self.passed)
        self.passed |= passed
        self.dodges+=(passed & self.threat & (~self.touched) & (self.lives[:,None]>0)).sum(axis=1)
        behind=valid & (self.rock[:,:,2]<(-220 if self.version in (9,11,12,13) else -75))
        self.active[behind]=False; self.respawn[behind]=F(.2)
        if self.version in (11,12,13):
            # El subtipo L anade el pickup sin duplicar colisiones de rocas/balas.
            self._update_life(old_ship,running,speed)
