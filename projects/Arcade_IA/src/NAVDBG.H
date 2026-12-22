#ifndef NAVDBG_H
#define NAVDBG_H

/* Diagnostico optativo: representa las esferas usadas por sweptHit, no la malla.
   No modifica cuerpos, entradas de teclado, RNG ni pesos de la politica. */
static void debugSegment(float x1,float y1,float z1,float x2,float y2,float z2,int color) {
    PPPoint a,b;
    float da,db,t;
    int oka = projectWorld(x1,y1,z1,&a,&da), okb = projectWorld(x2,y2,z2,&b,&db);
    if (da < 40.0f && db < 40.0f) return;
    if (da < 40.0f) {
        t = (40.01f-da)/(db-da); x1 += (x2-x1)*t; y1 += (y2-y1)*t; z1 += (z2-z1)*t;
        oka = projectWorld(x1,y1,z1,&a,&da);
    } else if (db < 40.0f) {
        t = (40.01f-db)/(da-db); x2 += (x1-x2)*t; y2 += (y1-y2)*t; z2 += (z1-z2)*t;
        okb = projectWorld(x2,y2,z2,&b,&db);
    }
    if (oka && okb) { setcolor(color); line(a.x,a.y,b.x,b.y); }
}

static void debugSphere(const Body *body,int color) {
    static const float circle[16][2] = {{1,0},{.923880f,.382683f},{.707107f,.707107f},
        {.382683f,.923880f},{0,1},{-.382683f,.923880f},{-.707107f,.707107f},
        {-.923880f,.382683f},{-1,0},{-.923880f,-.382683f},{-.707107f,-.707107f},
        {-.382683f,-.923880f},{0,-1},{.382683f,-.923880f},{.707107f,-.707107f},{.923880f,-.382683f}};
    float a,b,c,d,r = body->radius, x = body->position.x, y = body->position.y, z = body->position.z;
    int i,j;
    for (i = 0; i < 16; ++i) {
        j = (i+1)%16; a = r*circle[i][0]; b = r*circle[i][1]; c = r*circle[j][0]; d = r*circle[j][1];
        debugSegment(x+a,y+b,z,x+c,y+d,z,color);
        debugSegment(x+a,y,z+b,x+c,y,z+d,color);
        debugSegment(x,y+a,z+b,x,y+c,z+d,color);
    }
}

static void debugSensors(int preview) {
    float x,y,z,dx,dz,length,bx,bz;
    int i,count,oldHull = aiHullSensors,oldSector = aiSectorSensors,oldNeural = aiNeural,color;
    int oldLateral = aiLateralSensors;
    Body envelope, *target;
    if (preview) { aiLateralSensors = aiSectorSensors = aiNeural = 1; aiHullSensors = 0; }
#ifndef NAVIA_LEGACY
    if (!preview && nfReady) { aiLateralSensors = aiHullSensors = aiSectorSensors = 0; aiNeural = 1; }
#endif
    count = policyRayCount();
    /* En NF los mismos rayos radiales se recalculan sin tocar nfLast ni nfInput. */
    for (i = 0; i < count; ++i) rayDistance[i] = castRay(i);
    for (i = 0; i < count; ++i) {
        sensorOrigin(i,&x,&y,&z); rayDirection(i,&dx,&dz); length = rayDistance[i];
        color = rayKind[i] == AI_LIFE_KIND ? LIGHTGREEN : (rayKind[i] >= 0 ? LIGHTRED : GREEN);
        if (i >= AI_RAYS && rayKind[i] < 0) color = LIGHTCYAN;
        /* Un sector no es un rayo: su eje queda gris; colorear hacia el objeto real. */
        debugSegment(x,y,z,x+dx*length,y,z+dz*length,
                     aiSectorSensors && !aiLateralSensors && i < AI_RAYS ? DARKGRAY : color);
        if (aiSectorSensors && !aiLateralSensors && i < AI_RAYS && rayTarget[i] >= FIRST_ROCK) {
            target = rayTarget[i] == BODY_COUNT ? &lifePickup : &bodies[rayTarget[i]];
            debugSegment(x,y,z,target->position.x,target->position.y,target->position.z,color);
        }
        if (aiLateralSensors && rayTarget[i] >= FIRST_ROCK) {
            /* La linea toca la envolvente fisica, no necesariamente la malla visible.
               Dibujar esa esfera y su centro identifica el objeto que activo el rayo. */
            target = rayTarget[i] == BODY_COUNT ? &lifePickup : &bodies[rayTarget[i]];
            envelope = *target; envelope.radius += bodies[0].radius;
            debugSphere(&envelope,DARKGRAY);
            debugSegment(x+dx*length,y,z+dz*length,target->position.x,target->position.y,target->position.z,color);
            debugSegment(x+dx*length-2.0f,y,z+dz*length,x+dx*length+2.0f,y,z+dz*length,WHITE);
            debugSegment(x+dx*length,y,z+dz*length-2.0f,x+dx*length,y,z+dz*length+2.0f,WHITE);
        }
        debugSegment(x-1.5f,y,z,x+1.5f,y,z,WHITE);
        debugSegment(x,y,z-1.5f,x,y,z+1.5f,WHITE);
        /* El eje no representa todo un sector: dibujar tambien su apertura real. */
        if (aiSectorSensors && !aiLateralSensors && i < AI_RAYS) {
            bx = dx*.923880f-dz*.382683f; bz = dz*.923880f+dx*.382683f;
            debugSegment(x,y,z,x+bx*180.0f,y,z+bz*180.0f,DARKGRAY);
            bx = dx*.923880f+dz*.382683f; bz = dz*.923880f-dx*.382683f;
            debugSegment(x,y,z,x+bx*180.0f,y,z+bz*180.0f,DARKGRAY);
        }
    }
    aiHullSensors = oldHull; aiSectorSensors = oldSector; aiNeural = oldNeural; aiLateralSensors = oldLateral;
}

static void drawCollisionDebug() {
    int i,preview = !arcadeAiReady;
    Body *body;
    float x,y,z,length,start,end;
    debugSensors(preview);
    if (!preview && !aiHullSensors && !aiLateralSensors) {
        /* Comparar la propuesta antes de entrenar M: punteado y rotulo; L no usa estas entradas. */
        for (i = AI_RAYS; i < AI_RAYS+2; ++i) {
            sensorOrigin(i,&x,&y,&z); length = castWingRay(i);
            debugSegment(x-1.5f,y,z,x+1.5f,y,z,WHITE);
            debugSegment(x,y,z-1.5f,x,y,z+1.5f,WHITE);
            for (start = 0.0f; start < length; start += 12.0f) {
                end = start+6.0f; if (end > length) end = length;
                debugSegment(x,y,z+start,x,y,z+end,LIGHTCYAN);
            }
        }
    }
    for (i = 0; i <= BODY_COUNT; ++i) {
        body = i == BODY_COUNT ? &lifePickup : &bodies[i];
        if (body->active) debugSphere(body,i == 0 ? WHITE : (i == BODY_COUNT ? LIGHTGREEN : YELLOW));
    }
    debugSegment(-SHIP_X_LIMIT,5,SHIP_Z_MIN,SHIP_X_LIMIT,5,SHIP_Z_MIN,LIGHTMAGENTA);
    debugSegment(SHIP_X_LIMIT,5,SHIP_Z_MIN,SHIP_X_LIMIT,5,SHIP_Z_MAX,LIGHTMAGENTA);
    debugSegment(SHIP_X_LIMIT,5,SHIP_Z_MAX,-SHIP_X_LIMIT,5,SHIP_Z_MAX,LIGHTMAGENTA);
    debugSegment(-SHIP_X_LIMIT,5,SHIP_Z_MAX,-SHIP_X_LIMIT,5,SHIP_Z_MIN,LIGHTMAGENTA);
    centered(320,preview ? "F3: PREVIA N13; SIN RED CARGADA" : aiLateralSensors ?
        "F3: N13, 7 RAYOS; 3 FRONTALES; SIN TRASEROS" :
        (aiHullSensors ? "F3: M12, CENTRO = SECTOR DE 45 GRADOS" : "F3: RED ANTERIOR + ALAS M PREV (CIAN PUNTOS)"),LIGHTCYAN,1);
    centered(334,(preview || aiLateralSensors) ? "GRIS: ENVOLVENTE DE DETECCION | LINEA AL OBJETO | CRUZ: IMPACTO" :
        "ESFERAS: COLISION | ABANICOS: SECTORES | ROJO: DETECCION",WHITE,1);
}
#endif
