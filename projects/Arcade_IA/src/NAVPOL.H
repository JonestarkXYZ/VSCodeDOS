#ifndef NAVPOL_H
#define NAVPOL_H
#include <io.h>

/* Politica compartida por ARCADE y NAVIA. Incluir despues de Body, cuerpos y
   clamp. Las funciones son las mismas del entrenador; no escriben archivos.
   NAVIA02 distingue tipos y municion; no interpreta tablas de reglas antiguas. */
#define AI_STATES 504
#define AI_ACTIONS 10
#define AI_STEPS 6
#define AI_VERSION 2UL
/* La version del modelo conserva la normalizacion de sus sensores originales. */
static int aiShortSensors = 1;
#define AI_RAY_RANGE (aiShortSensors ? 180.0f : 360.0f)
#define AI_RAYS 8
#define AI_NEURAL_STATES 27648

static const char qPath[] = "A:\\logs\\ai\\NAVIA.Q";
static const char backupPath[] = "A:\\logs\\ai\\NAVIA.BAK";

struct LearningHeader {
    char magic[8];
    unsigned long version, states, actions, episodes, decisions, rng, bestKills, checksum;
};

static float far qValues[AI_STATES][AI_ACTIONS];
static LearningHeader learning;
static int aiNeural;
/* V10: cinco decisiones binarias independientes; los formatos viejos conservan diez acciones. */
#define KEY_INPUTS 21
#define HULL_INPUTS 25
#define LATERAL_INPUTS 19
static int aiFlightSensors, aiProximitySensors; /* P/v14, six controls and flight X/Z. */
#ifdef NAVIA_LEGACY
#define KEY_MAX_INPUTS 25
#define POLICY_OUTPUTS KEY_OUTPUTS
#else
#define KEY_MAX_INPUTS 51
#define POLICY_OUTPUTS (aiFlightSensors ? 6 : KEY_OUTPUTS)
#endif
#define KEY_OUTPUTS 5
static int aiKeyMode;
/* L/v11 usa sectores y pickups; K/v10 conserva sus rayos originales. */
static int aiSectorSensors;
static int aiHullSensors; /* M/v12: ocho sectores y dos sondas frontales en alas. */
static int aiLateralSensors; /* N/v13: siete rayos exactos, A/D y disparo. */
#define AI_LIFE_KIND 3
static float keyInput[KEY_MAX_INPUTS];
static void keyObserve(float *input);
static int keyAction(float epsilon);
static float rayDistance[AI_RAYS+2];
static int rayKind[AI_RAYS+2]; /* Las dos ultimas son ala izquierda/derecha en M. */
static int rayTarget[AI_RAYS+2]; /* Cuerpo responsable; BODY_COUNT identifica la vida. */
/* Cache valida solo mientras keyObserve consulta los ocho sectores del mismo estado. */
struct SectorGeometry { float x, z, planar, length, entry; int active, kind; };
static SectorGeometry sectorGeometry[ROCK_COUNT+1];
static int sectorGeometryReady;
static unsigned long aiRng = 123456789UL;
static void policyValues(int observation, float *values);

static unsigned long aiRandom() {
    aiRng = aiRng*1664525UL+1013904223UL;
    return aiRng;
}

static void rayDirection(int ray, float *dx, float *dz) {
    static const float directionX[3] = {-0.214862f,0.0f,0.214862f};
    static const float directionZ[3] = {0.976644f,1.0f,0.976644f};
    static const float radialX[AI_RAYS] = {-0.422618f,0.0f,0.422618f,-0.866025f,0.866025f,-0.866025f,0.866025f,0.0f};
    static const float radialZ[AI_RAYS] = {0.906308f,1.0f,0.906308f,0.5f,0.5f,-0.5f,-0.5f,-1.0f};
    static const float sectorX[AI_RAYS] = {-0.707107f,0.0f,0.707107f,-1.0f,1.0f,-0.707107f,0.707107f,0.0f};
    static const float sectorZ[AI_RAYS] = {0.707107f,1.0f,0.707107f,0.0f,0.0f,-0.707107f,-0.707107f,-1.0f};
    if (aiLateralSensors) {
        *dx = ray >= 5 ? 0.0f : sectorX[ray]; *dz = ray >= 5 ? 1.0f : sectorZ[ray]; return;
    }
    if (ray >= AI_RAYS) { *dx = 0.0f; *dz = 1.0f; return; }
    if (aiSectorSensors) { *dx = sectorX[ray]; *dz = sectorZ[ray]; return; }
    *dx = aiNeural ? radialX[ray] : directionX[ray];
    *dz = aiNeural ? radialZ[ray] : directionZ[ray];
}

/* Sector de +/-22.5 grados: no quedan huecos entre sensores. La esfera
   combina ambas hitboxes y ocho unidades de anticipacion. La distancia
   conservadora usa la superficie, tambien cuando el centro queda fuera
   del sector y solo parte de la esfera lo intersecta. */
static void prepareSectorGeometry() {
    Body *ship = &bodies[0], *object;
    SectorGeometry *geometry;
    float y, radius;
    int i, index = 0;
    for (i = FIRST_ROCK; i <= BODY_COUNT; ++i) {
        geometry = &sectorGeometry[index++]; geometry->active = 0;
        object = i == BODY_COUNT ? &lifePickup : &bodies[i];
        if (!object->active) continue;
        geometry->x = object->position.x-ship->position.x;
        y = object->position.y-ship->position.y;
        geometry->z = object->position.z-ship->position.z;
        radius = object->radius+ship->radius+8.0f;
        if (y*y > radius*radius) continue;
        geometry->planar = (float)sqrt(clamp(radius*radius-y*y,0.0f,1000000.0f));
        geometry->length = (float)sqrt(geometry->x*geometry->x+geometry->z*geometry->z);
        geometry->entry = geometry->length-geometry->planar;
        geometry->kind = i == BODY_COUNT ? AI_LIFE_KIND : object->rockKind;
        geometry->active = 1;
    }
}

static float castSector(int ray) {
    float nearest = 180.0f, dx, dz, along, side, perpendicular, projection;
    SectorGeometry *geometry;
    int i;
    /* Llamadas sueltas conservan datos frescos; solo keyObserve reutiliza el cache. */
    if (!sectorGeometryReady) prepareSectorGeometry();
    rayDirection(ray,&dx,&dz); rayKind[ray] = rayTarget[ray] = -1;
    for (i = 0; i <= ROCK_COUNT; ++i) {
        geometry = &sectorGeometry[i];
        if (!geometry->active || geometry->entry >= nearest) continue;
        along = geometry->x*dx+geometry->z*dz;
        side = (float)fabs(geometry->x*dz-geometry->z*dx);
        if (geometry->length > geometry->planar && (along <= 0.0f || side > along*0.414214f)) {
            projection = along*0.923880f+side*0.382683f;
            perpendicular = side*0.923880f-along*0.382683f;
            if (projection < 0.0f || perpendicular > geometry->planar+0.0001f) continue;
        }
        nearest = geometry->entry > 0.0f ? geometry->entry : 0.0f;
        rayKind[ray] = geometry->kind;
        rayTarget[ray] = i == ROCK_COUNT ? BODY_COUNT : FIRST_ROCK+i;
    }
    return nearest;
}

static void sensorOrigin(int ray, float *x, float *y, float *z) {
    *x = bodies[0].position.x; *y = bodies[0].position.y; *z = bodies[0].position.z;
    if ((aiLateralSensors && ray >= 5) || (!aiLateralSensors && ray >= AI_RAYS)) {
        /* Puntas nominales: nave.obj x=+/-2.8,z=-1.8 por escala 5.2; roll solo visual. */
        *x += ray == (aiLateralSensors ? 5 : AI_RAYS) ? -14.56f : 14.56f; *z -= 9.36f;
    }
}

static int policyRayCount() { return aiLateralSensors ? 7 : aiHullSensors ? AI_RAYS+2 : (aiNeural ? AI_RAYS : 3); }

static float sphereRayEntry(float x,float y,float z,float radius,float dx,float dz,float range) {
    /* Direcciones decimales no son unitarias exactas. Proyectar en doble precision
       y reconocer primero un origen dentro/en la esfera evita falsos libres tangentes. */
    double radius2 = (double)radius*radius;
    double norm2 = (double)dx*dx+(double)dz*dz;
    double along = (double)x*dx+(double)z*dz;
    double side = (double)x*dz-(double)z*dx;
    double cross2, entry;
    if ((double)x*x+(double)y*y+(double)z*z <= radius2) return 0.0f;
    if (norm2 <= 0.0 || along <= 0.0) return range;
    cross2 = side*side/norm2+(double)y*y;
    if (cross2 > radius2) return range;
    entry = along/sqrt(norm2)-sqrt(radius2-cross2);
    return entry < 0.0 ? 0.0f : entry < range ? (float)entry : range;
}

static float castLateralRay(int ray) {
    /* Interseccion exacta con la esfera de colision conjunta, sin margen adicional.
       F3 dibuja tambien esa envolvente para explicar contactos fuera de la malla. */
    float ox,oy,oz,dx,dz,x,y,z,radius,entry,nearest = 180.0f;
    Body *object;
    int i;
    sensorOrigin(ray,&ox,&oy,&oz); rayDirection(ray,&dx,&dz);
    rayKind[ray] = rayTarget[ray] = -1;
    for (i = FIRST_ROCK; i <= BODY_COUNT; ++i) {
        object = i == BODY_COUNT ? &lifePickup : &bodies[i];
        if (!object->active) continue;
        x = object->position.x-ox; y = object->position.y-oy; z = object->position.z-oz;
        radius = object->radius+bodies[0].radius;
        entry = sphereRayEntry(x,y,z,radius,dx,dz,180.0f);
        if (entry < nearest) {
            nearest = entry; rayTarget[ray] = i;
            rayKind[ray] = i == BODY_COUNT ? AI_LIFE_KIND : object->rockKind;
        }
    }
    return nearest;
}

static float castWingRay(int ray) {
    float ox, oy, oz, x, y, along, cross2, radius, half, entry, nearest = 180.0f;
    Body *object;
    int i;
    sensorOrigin(ray,&ox,&oy,&oz); rayKind[ray] = rayTarget[ray] = -1;
    for (i = FIRST_ROCK; i <= BODY_COUNT; ++i) {
        object = i == BODY_COUNT ? &lifePickup : &bodies[i];
        if (!object->active) continue;
        x = object->position.x-ox; y = object->position.y-oy; along = object->position.z-oz;
        radius = object->radius+bodies[0].radius+8.0f; cross2 = x*x+y*y;
        if (cross2 > radius*radius) continue;
        half = (float)sqrt(clamp(radius*radius-cross2,0.0f,1000000.0f));
        if (along+half < 0.0f) continue;
        entry = along-half; if (entry < 0.0f) entry = 0.0f;
        if (entry < nearest) { nearest = entry; rayTarget[ray] = i; rayKind[ray] = i == BODY_COUNT ? AI_LIFE_KIND : object->rockKind; }
    }
    return nearest;
}

static float castRay(int ray) {
    float nearest = AI_RAY_RANGE, x, y, z, along, distance2, half, entry, radius, dx, dz;
    Body *ship = &bodies[0], *rock;
    int i;
    if (aiLateralSensors) return castLateralRay(ray);
    if (aiHullSensors && ray >= AI_RAYS) return castWingRay(ray);
    if (aiSectorSensors) return castSector(ray);
    rayDirection(ray,&dx,&dz);
    rayKind[ray] = rayTarget[ray] = -1;
    for (i = FIRST_ROCK; i < BODY_COUNT; ++i) {
        rock = &bodies[i]; if (!rock->active) continue;
        x = rock->position.x-ship->position.x;
        y = rock->position.y-ship->position.y;
        z = rock->position.z-ship->position.z;
        along = x*dx+z*dz;
        distance2 = x*x+y*y+z*z-along*along;
        radius = rock->radius+(aiNeural ? ship->radius : 0.0f);
        if (distance2 > radius*radius) continue;
        half = (float)sqrt(clamp(radius*radius-distance2,0.0f,1000000.0f));
        if (along+half < 0.0f) continue;
        entry = along-half; if (entry < 0.0f) entry = 0.0f;
        if (entry < nearest) { nearest = entry; rayKind[ray] = rock->rockKind; rayTarget[ray] = i; }
    }
    return nearest;
}

static int rayBin(float distance) {
    return distance < 140.0f ? 1 : 0;
}

static int observeState() {
    int i, result, center;
    int xEdge = bodies[0].position.x < -88.0f ? 1 : (bodies[0].position.x > 88.0f ? 2 : 0);
    int zEdge = bodies[0].position.z < SHIP_Z_MIN+15.0f ? 1 :
                (bodies[0].position.z > SHIP_Z_MAX-15.0f ? 2 : 0);
    if (aiKeyMode) { keyObserve(keyInput); return 0; }
    for (i = 0; i < (aiNeural ? AI_RAYS : 3); ++i) rayDistance[i] = castRay(i);
    if (aiNeural) {
        /* Ocho amenazas, tipo central, bordes X/Z y 0/1/2+ balas: cabe en int DOS.
           Ninguna tabla antigua se interpreta con esta codificacion. */
        result = 0;
        for (i = 0; i < AI_RAYS; ++i) if (rayBin(rayDistance[i])) result |= 1 << i;
        center = rayKind[1] < 0 ? 0 : 1+rayKind[1];
        return (((result*4+center)*3+xEdge)*3+zEdge)*3+(ammunition > 1 ? 2 : ammunition);
    }
    /* Laterales 2*2, central 1+3*2, bordes 3*3, municion 2 = 504.
       El central distingue rojo/verde/gris y lejos/cerca de 140 unidades. */
    center = rayKind[1] < 0 ? 0 : 1+rayKind[1]*2+rayBin(rayDistance[1]);
    result = (rayBin(rayDistance[0])*7+center)*2+rayBin(rayDistance[2]);
    return ((result*3+xEdge)*3+zEdge)*2+(ammunition == 0 ? 1 : 0);
}

static int observationCount() { return aiNeural ? AI_NEURAL_STATES : AI_STATES; }

static int greedyAction(int observation) {
    int i, best = 0, ties = 1;
    float values[AI_ACTIONS], value;
    if (aiKeyMode) return keyAction(0.0f);
    policyValues(observation,values); value = values[0];
    for (i = 1; i < AI_ACTIONS; ++i) {
        if (values[i] > value+0.000001f) {
            best = i; value = values[i]; ties = 1;
        } else if (fabs(values[i]-value) <= 0.000001f) {
            ++ties;
            if ((aiRandom() >> 8) % ties == 0UL) best = i;
        }
    }
    return best;
}

static int chooseAction(int observation, float epsilon) {
    if (aiKeyMode) return keyAction(epsilon);
    if ((aiRandom() >> 8) % 10000UL < (unsigned long)(epsilon*10000.0f))
        return (int)((aiRandom() >> 8) % AI_ACTIONS);
    return greedyAction(observation);
}

static void applyAction(int action) {
    int movement = action/2;
    memset(held,0,sizeof(held));
    if (aiKeyMode) {
        if (aiLateralSensors) {
            action &= 26; /* No aceptar W/S ni de un modelo externo. */
            if ((action & 10) == 10) action &= 16;
        }
        held[34] = aiFlightSensors && (action & 32) != 0;
        /* Se conservan las teclas logicas que consume la fisica existente. */
        held[17] = held[72] = (action & 1) != 0;
        held[30] = held[75] = (action & 2) != 0;
        held[31] = held[80] = (action & 4) != 0;
        held[32] = held[77] = (action & 8) != 0;
        held[57] = (action & 16) != 0;
        return;
    }
    held[57] = (unsigned char)(action%2);
    if (movement == 1) held[75] = 1;
    if (movement == 2) held[77] = 1;
    if (movement == 3) held[72] = 1;
    if (movement == 4) held[80] = 1;
}

static int fileExists(const char *path) {
    return access(path,0) == 0;
}

static unsigned long hashBytes(unsigned long hash, const void *data, unsigned int size) {
    const unsigned char *bytes = (const unsigned char *)data;
    unsigned int i;
    for (i = 0; i < size; ++i) { hash ^= bytes[i]; hash *= 16777619UL; }
    return hash;
}

#include "NAV3D.H"
#include "NAVNET.H"
#ifndef NAVIA_LEGACY
#include "NAVFAST.H"
#endif

static void policyValues(int observation, float *values) {
    if (aiKeyMode) {
        int i; keyForward(nnWeights,keyInput,keyActivation);
        for (i = 0; i < AI_ACTIONS; ++i) values[i] = i < POLICY_OUTPUTS ? keyActivation[nnHidden+1][i] : 0.0f;
    } else if (aiNeural) {
        networkForward(nnWeights,observation,nnActivation);
        _fmemcpy(values,nnActivation[nnHidden+1],AI_ACTIONS*sizeof(float));
    } else _fmemcpy(values,qValues[observation],AI_ACTIONS*sizeof(float));
}

static unsigned long tableChecksum(LearningHeader header) {
    unsigned long hash;
    unsigned int i;
    const unsigned char far *bytes = (const unsigned char far *)qValues;
    header.checksum = 0UL;
    hash = hashBytes(2166136261UL,&header,sizeof(header));
    for (i = 0; i < sizeof(qValues); ++i) { hash ^= bytes[i]; hash *= 16777619UL; }
    return hash;
}

static void newLearning() {
    aiKeyMode = aiSectorSensors = aiHullSensors = aiLateralSensors = 0;
    aiShortSensors = 0; /* La tabla NAVIA02 conserva su contrato historico. */
    aiNeural = 0;
    _fmemset(qValues,0,sizeof(qValues)); memset(&learning,0,sizeof(learning));
    strcpy(learning.magic,"NAVIA02"); learning.version = AI_VERSION;
    learning.states = AI_STATES; learning.actions = AI_ACTIONS;
    learning.rng = aiRng;
}

static int readCheckpoint(const char *path) {
    FILE *file = fopen(path,"rb");
    LearningHeader header;
    int i, j, ok;
    float row[AI_ACTIONS];
    if (!file) return 0;
    ok = fread(&header,sizeof(header),1,file) == 1;
    if (!ok || memcmp(header.magic,"NAVIA02",8) || header.version != AI_VERSION ||
        header.states != AI_STATES || header.actions != AI_ACTIONS) { fclose(file); return 0; }
    for (i = 0; i < AI_STATES; ++i) {
        if (fread(row,sizeof(row),1,file) != 1) { ok = 0; break; }
        _fmemcpy(qValues[i],row,sizeof(row));
    }
    ok = ok && fgetc(file) == EOF && !ferror(file);
    if (fclose(file) != 0) ok = 0;
    if (!ok || header.checksum != tableChecksum(header)) return 0;
    for (i = 0; i < AI_STATES; ++i) for (j = 0; j < AI_ACTIONS; ++j)
        if (!(qValues[i][j] >= -1000.0f && qValues[i][j] <= 1000.0f)) return 0;
    learning = header; aiRng = header.rng;
    aiKeyMode = aiSectorSensors = aiHullSensors = aiLateralSensors = 0;
    aiShortSensors = 0;
    aiNeural = 0;
    return 1;
}

#endif
