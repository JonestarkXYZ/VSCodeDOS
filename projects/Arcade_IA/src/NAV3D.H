#ifndef NAV3D_H
#define NAV3D_H
/* P/v14: X/Z es el plano de vuelo; +Y es la trayectoria frontal. Sin traseros.
   Los sensores predicen el contacto de esferas; el rayo de apuntado es fino. */
#define FLIGHT_RAYS 17
#define FLIGHT_INPUTS 48
#define PROXIMITY_INPUTS 51
#define PROXIMITY_MULTIPLIER 3.0f
#define PROXIMITY_SCALE 120.0f
#define FLIGHT_RANGE 360.0f
#ifndef NAVIA_LEGACY
static float flightDistance[FLIGHT_RAYS];
static int flightTarget[FLIGHT_RAYS], flightKind[FLIGHT_RAYS];
static float flightAimDistance;

static Body *flightObject(int id) {
    return id == BODY_COUNT ? &lifePickup : id == BODY_COUNT+1 ? &energyPickup : &bodies[id];
}

static void flightRay(int ray,Vec3 *origin,Vec3 *direction) {
    static const float axes[12][3] = {
        {-.707107f,.707107f,0},{.707107f,.707107f,0},
        {0,.707107f,.707107f},{0,.707107f,-.707107f},
        {-.577350f,.577350f,.577350f},{.577350f,.577350f,.577350f},
        {-.577350f,.577350f,-.577350f},{.577350f,.577350f,-.577350f},
        {-1,0,0},{1,0,0},{0,0,1},{0,0,-1}};
    *origin=bodies[0].position; direction->x=direction->z=0; direction->y=1;
    /* Coordenadas nominales de nave.obj * 5.2, antes del banking visual. */
    if(ray==1 || ray==2) { origin->x+=ray==1 ? -14.56f : 14.56f; origin->y-=9.36f; }
    if(ray==3) { origin->z+=3.64f; origin->y+=1.04f; }
    if(ray==4) { origin->z-=1.30f; origin->y-=0.52f; }
    if(ray>=5) { direction->x=axes[ray-5][0]; direction->y=axes[ray-5][1]; direction->z=axes[ray-5][2]; }
}

static float flightSphereEntry(Vec3 p,Vec3 d,float radius,float range) {
    /* Producto vectorial en doble precision: evita cancelacion en tangencias. */
    double norm=(double)d.x*d.x+(double)d.y*d.y+(double)d.z*d.z;
    double along=(double)p.x*d.x+(double)p.y*d.y+(double)p.z*d.z;
    double a=(double)p.y*d.z-(double)p.z*d.y;
    double b=(double)p.z*d.x-(double)p.x*d.z;
    double c=(double)p.x*d.y-(double)p.y*d.x, side,entry,r2=(double)radius*radius;
    if((double)p.x*p.x+(double)p.y*p.y+(double)p.z*p.z<=r2) return 0;
    if(norm<=0 || along<=0) return range;
    side=(a*a+b*b+c*c)/norm; if(side>r2) return range;
    entry=along/sqrt(norm)-sqrt(r2-side);
    return entry<0 ? 0.0f : entry<range ? (float)entry : range;
}

static float flightCast(Vec3 origin,Vec3 direction,float padding,float range,int pickups,int *target) {
    Vec3 p; Body *object; float nearest=range,entry; int id;
    *target=-1;
    for(id=FIRST_ROCK;id<(pickups ? BODY_COUNT+2 : BODY_COUNT);++id) {
        object=flightObject(id); if(!object->active) continue;
        p.x=object->position.x-origin.x; p.y=object->position.y-origin.y; p.z=object->position.z-origin.z;
        entry=flightSphereEntry(p,direction,object->radius+padding,range);
        if(entry<nearest) { nearest=entry; *target=id; }
    }
    return nearest;
}

static int flightAim() {
    Vec3 origin=bodies[0].position,direction; int target;
    origin.y+=19.0f; direction.x=direction.z=0; direction.y=1;
    flightAimDistance=flightCast(origin,direction,0,650.0f,0,&target);
    return target;
}

static int flightNearest(Vec3 *relative) {
    /* Esfera sensora independiente: ningun Body ni radio de colision cambia.
       Desempatar por indice mantiene el mismo resultado que argmin NumPy. */
    Body *rock; Vec3 p; int id,target=-1;
    double length2,reach; float clearance,nearest=1000000.0f;
    relative->x=relative->y=relative->z=0;
    for(id=FIRST_ROCK;id<BODY_COUNT;++id) {
        rock=&bodies[id]; if(!rock->active) continue;
        p.x=rock->position.x-bodies[0].position.x;
        p.y=rock->position.y-bodies[0].position.y;
        p.z=rock->position.z-bodies[0].position.z;
        reach=(double)bodies[0].radius*PROXIMITY_MULTIPLIER+rock->radius;
        length2=(double)p.x*p.x+(double)p.y*p.y+(double)p.z*p.z;
        if(length2>reach*reach) continue;
        clearance=(float)sqrt(length2)-rock->radius;
        if(clearance<nearest) { nearest=clearance; target=id; *relative=p; }
    }
    return target;
}

static void flightObserve(float *input) {
    Vec3 origin,direction; int ray,target,kind;
    for(ray=0;ray<FLIGHT_RAYS;++ray) {
        flightRay(ray,&origin,&direction);
        flightDistance[ray]=flightCast(origin,direction,bodies[0].radius,FLIGHT_RANGE,1,&target);
        flightTarget[ray]=target;
        kind=target<0 ? -1 : target==BODY_COUNT ? 3 : target==BODY_COUNT+1 ? 4 : bodies[target].rockKind;
        flightKind[ray]=kind;
        input[2*ray]=1.0f-2.0f*flightDistance[ray]/FLIGHT_RANGE;
        input[2*ray+1]=kind<0 ? -1.0f : kind==0 ? 0.0f : kind==1 ? -0.5f : kind==2 ? 0.5f : kind==3 ? 1.0f : 0.75f;
    }
    input[34]=bodies[0].position.x/FLIGHT_RADIUS;
    input[35]=bodies[0].position.z/FLIGHT_RADIUS;
    input[36]=(float)sqrt(input[34]*input[34]+input[35]*input[35]);
    input[37]=2.0f*ammunition/AMMO_CAPACITY-1.0f;
    input[38]=emptyAmmoSeconds/10.0f; input[39]=fireWait/.18f;
    input[40]=lives/3.0f; input[41]=invulnerable/1.4f;
    input[42]=(float)shieldCharged; input[43]=(float)shieldActive;
    input[44]=(95.0f+clamp((float)score*.015f,0,65))/160.0f;
    target=flightAim(); input[45]=target<0 ? -1.0f : bodies[target].rockKind==1 ? -.5f : bodies[target].rockKind==2 ? .5f : 0.0f;
    input[46]=flightAimDistance/650.0f; input[47]=energyWait/14.0f;
    if(aiProximitySensors) {
        flightNearest(&origin);
        input[48]=origin.x/PROXIMITY_SCALE;
        input[49]=origin.y/PROXIMITY_SCALE;
        input[50]=origin.z/PROXIMITY_SCALE;
    }
    for(ray=0;ray<(aiProximitySensors ? PROXIMITY_INPUTS : FLIGHT_INPUTS);++ray) input[ray]=clamp(input[ray],-1,1);
}
#else
/* El entrenador DOS conserva L: P solo se aprende en el simulador nativo. */
#define flightAim() (-1)
#define flightObserve(input) ((void)0)
#endif
#endif
