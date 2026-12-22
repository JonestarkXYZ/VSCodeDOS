#ifndef NAVDBG_H
#define NAVDBG_H

/* F3/F6 solo dibujan las esferas usadas por sweptHit, sin cambiar la politica.
   --debug habilita explicitamente un laboratorio separado que edita cuerpos. */
static float debugPhysicalDistance[AI_RAYS+2];
static int debugPhysicalTarget[AI_RAYS+2];

static int debugContact(const Body *object) {
    /* Contacto actual, sin confundir el barrido del ultimo frame con la posicion actual. */
    Body ship = bodies[0], target = *object;
    if (!ship.active || !target.active) return 0;
    ship.previous = ship.position; target.previous = target.position;
    return sweptHit(&ship,&target,ship.radius+target.radius) >= 0.0f;
}

static float debugPhysicalRay(int ray, int *target) {
    /* Mismo solucionador que el sensor; radio fisico sin la ampliacion predictiva. */
    float ox,oy,oz,dx,dz,x,y,z,entry,nearest = 180.0f;
    Body *object;
    int i;
    sensorOrigin(ray,&ox,&oy,&oz); rayDirection(ray,&dx,&dz);
    *target = -1;
    for (i = FIRST_ROCK; i <= BODY_COUNT; ++i) {
        object = i == BODY_COUNT ? &lifePickup : &bodies[i];
        if (!object->active) continue;
        x = object->position.x-ox; y = object->position.y-oy; z = object->position.z-oz;
        entry = sphereRayEntry(x,y,z,object->radius,dx,dz,180.0f);
        if (entry < nearest) { nearest = entry; *target = i; }
    }
    return nearest;
}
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
        if (!arcadeDebugLab) debugSegment(x+a,y+b,z,x+c,y+d,z,color);
        debugSegment(x+a,y,z+b,x+c,y,z+d,color);
        if (!arcadeDebugLab) debugSegment(x,y+a,z+b,x,y+c,z+d,color);
    }
}

static void debugSensors(int preview) {
    float x,y,z,dx,dz,length,bx,bz,start,end,physical;
    int i,count,oldHull = aiHullSensors,oldSector = aiSectorSensors,oldNeural = aiNeural,color,precise;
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
        color = rayKind[i] == AI_LIFE_KIND ? LIGHTGREEN : (rayKind[i] >= 0 ? (aiSectorSensors ? YELLOW : LIGHTRED) : GREEN);
        if (i >= AI_RAYS && rayKind[i] < 0) color = LIGHTCYAN;
        precise = aiLateralSensors || (aiHullSensors && i >= AI_RAYS);
        if (precise) {
            /* Separar la hitbox real (cian) de la prediccion ampliada del modelo (amarillo). */
            physical = debugPhysicalDistance[i] = debugPhysicalRay(i,&debugPhysicalTarget[i]);
            debugSegment(x,y,z,x+dx*physical,y,z+dz*physical,debugPhysicalTarget[i] < 0 ? GREEN : LIGHTCYAN);
            if (rayTarget[i] >= FIRST_ROCK) {
                for (start = 0.0f; start < length; start += 8.0f) {
                    end = start+3.0f; if (end > length) end = length;
                    debugSegment(x+dx*start,y,z+dz*start,x+dx*end,y,z+dz*end,YELLOW);
                }
            }
        }
        /* Un sector no es un rayo: su eje queda gris; colorear hacia el objeto real. */
        if (!precise) debugSegment(x,y,z,x+dx*length,y,z+dz*length,
                     aiSectorSensors && i < AI_RAYS ? DARKGRAY : color);
        if (aiSectorSensors && !aiLateralSensors && i < AI_RAYS && rayTarget[i] >= FIRST_ROCK) {
            target = rayTarget[i] == BODY_COUNT ? &lifePickup : &bodies[rayTarget[i]];
            debugSegment(x,y,z,target->position.x,target->position.y,target->position.z,color);
        }
        if (precise && rayTarget[i] >= FIRST_ROCK) {
            /* La linea toca la envolvente fisica, no necesariamente la malla visible.
               Dibujar esa esfera y su centro identifica el objeto que activo el rayo. */
            target = rayTarget[i] == BODY_COUNT ? &lifePickup : &bodies[rayTarget[i]];
            envelope = *target; envelope.radius += bodies[0].radius+(aiLateralSensors ? 0.0f : 8.0f);
            debugSphere(&envelope,DARKGRAY);
            debugSegment(x+dx*length,y,z+dz*length,target->position.x,target->position.y,target->position.z,DARKGRAY);
            debugSegment(x+dx*length-2.0f,y,z+dz*length,x+dx*length+2.0f,y,z+dz*length,YELLOW);
            debugSegment(x+dx*length,y,z+dz*length-2.0f,x+dx*length,y,z+dz*length+2.0f,YELLOW);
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

/* P/v14 muestra sensores predictivos amarillos y rayos fisicos cian. */
#ifndef NAVIA_LEGACY
static void debugFlightSensors() {
    Vec3 origin,direction,nearVector; Body detector; float length,physical; int i,target;
    for(i=0;i<FLIGHT_RAYS;++i) {
        flightRay(i,&origin,&direction);
        physical=flightCast(origin,direction,0,FLIGHT_RANGE,1,&target);
        debugSegment(origin.x,origin.y,origin.z,origin.x+direction.x*physical,
            origin.y+direction.y*physical,origin.z+direction.z*physical,target<0 ? GREEN : LIGHTCYAN);
        length=flightCast(origin,direction,bodies[0].radius,FLIGHT_RANGE,1,&target);
        if(target>=0) debugSegment(origin.x,origin.y,origin.z,origin.x+direction.x*length,
            origin.y+direction.y*length,origin.z+direction.z*length,YELLOW);
    }
    if(aiProximitySensors || !arcadeAiControl) {
        detector=bodies[0]; detector.radius*=PROXIMITY_MULTIPLIER;
        debugSphere(&detector,LIGHTBLUE);
        target=flightNearest(&nearVector);
        if(target>=0) debugSegment(detector.position.x,detector.position.y,detector.position.z,
            detector.position.x+nearVector.x,detector.position.y+nearVector.y,detector.position.z+nearVector.z,LIGHTRED);
    }
}

#else
#define debugFlightSensors() ((void)0)
#endif

/* Circulos X/Z del vuelo manual: limite y tres zonas de seguimiento. */
static void debugFlightCircle(float x,float z,float radius,int color) {
    int i;
    float a,b;
    for(i=0;i<32;++i) {
        a=2.0f*PI*i/32.0f; b=2.0f*PI*(i+1)/32.0f;
        debugSegment(x+radius*(float)cos(a),0.0f,z+radius*(float)sin(a),
                     x+radius*(float)cos(b),0.0f,z+radius*(float)sin(b),color);
    }
}

static void drawCollisionDebug() {
    int i,preview = !arcadeAiReady;
    Body *body;
    float x,y,z,length,start,end;
    if (arcadeSpaceFlight) debugFlightSensors(); else debugSensors(preview);
    if (!arcadeSpaceFlight && !preview && !aiHullSensors && !aiLateralSensors) {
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
    for (i = 0; i <= BODY_COUNT+1; ++i) {
        body = sceneBody(i);
        if (body->active) debugSphere(body,i == 0 ? WHITE : (i == BODY_COUNT ? LIGHTGREEN :
                                     (i >= FIRST_ROCK && debugContact(body) ? LIGHTRED : LIGHTCYAN)));
    }
    if (arcadeSpaceFlight) {
        debugFlightCircle(0,0,FLIGHT_RADIUS,LIGHTMAGENTA);
        debugFlightCircle(cameraFollowX,cameraFollowZ,CAMERA_DEAD_RADIUS,DARKGRAY);
        debugFlightCircle(cameraFollowX,cameraFollowZ,CAMERA_NEAR_RADIUS,LIGHTCYAN);
        debugFlightCircle(cameraFollowX,cameraFollowZ,CAMERA_FAR_RADIUS,GREEN);
    } else if (arcadeDebugLab || aiLateralSensors || preview) {
        /* El piloto lateral solo recorre X; no dibujar un area Z que no puede usar. */
        z = bodies[0].position.z;
        debugSegment(-SHIP_X_LIMIT,5,z,SHIP_X_LIMIT,5,z,LIGHTMAGENTA);
        debugSegment(-SHIP_X_LIMIT,5,z-3, -SHIP_X_LIMIT,5,z+3,LIGHTMAGENTA);
        debugSegment(SHIP_X_LIMIT,5,z-3,SHIP_X_LIMIT,5,z+3,LIGHTMAGENTA);
    } else {
        debugSegment(-SHIP_X_LIMIT,5,SHIP_Z_MIN,SHIP_X_LIMIT,5,SHIP_Z_MIN,LIGHTMAGENTA);
        debugSegment(SHIP_X_LIMIT,5,SHIP_Z_MIN,SHIP_X_LIMIT,5,SHIP_Z_MAX,LIGHTMAGENTA);
        debugSegment(SHIP_X_LIMIT,5,SHIP_Z_MAX,-SHIP_X_LIMIT,5,SHIP_Z_MAX,LIGHTMAGENTA);
        debugSegment(-SHIP_X_LIMIT,5,SHIP_Z_MAX,-SHIP_X_LIMIT,5,SHIP_Z_MIN,LIGHTMAGENTA);
    }
    setfillstyle(SOLID_FILL,BLACK); bar(0,302,639,323); /* Encima del HUD para no perder la segunda fila. */
    centered(304,arcadeSpaceFlight ? (aiProximitySensors || !arcadeAiControl ? "R15: 17 RAYOS + ESFERA AZUL 3X | ROJO: PROXIMO" : "P14: 17 RAYOS 3D | X/Z: VUELO | +Y: FRENTE") :
        arcadeDebugLab ? "LAB CONGELADO | SIN RED NI APRENDIZAJE" : preview ? "F3: PREVIA N13; SIN RED CARGADA" : aiLateralSensors ?
        "F3: N13, 7 RAYOS; 3 FRONTALES; SIN TRASEROS" :
        (aiHullSensors ? "F3: M12, CENTRO = SECTOR DE 45 GRADOS" : "F3: RED ANTERIOR + ALAS M PREV (CIAN PUNTOS)"),LIGHTCYAN,1);
    centered(315,arcadeSpaceFlight ? "CIAN: FISICO | AMARILLO: EVASION | MAGENTA: LIMITE" :
        (preview || aiSectorSensors) ? "CIAN: HITBOX/RAYO | AMARILLO: PREVISION | ROJO: CONTACTO REAL" :
        "ESFERAS: COLISION | ABANICOS: SECTORES | ROJO: DETECCION",WHITE,1);
}

/* Laboratorio explicito: escenas congeladas y mediciones del mismo motor DOS.
   No se carga IA, ni se registra puntaje, ni se altera el contrato de sensores. */
#if !defined(ARCADE_NO_LAB) && !defined(NAVIA_LEGACY)
static int debugLabRock;
static char debugLabScene[80], debugLabMessage[80];

static void debugLabPlace(int slot,float x,float y,float z,float radius,int kind) {
    Body *rock = &bodies[FIRST_ROCK+slot];
    rock->position.x = x; rock->position.y = y; rock->position.z = z;
    rock->previous = rock->position; rock->radius = radius;
    rock->scale.x = rock->scale.y = rock->scale.z = radius/meshes[2].radius;
    rock->yaw = rock->pitch = rock->roll = 0.0f; rock->spin = 0.0f;
    rock->rockKind = kind; rock->active = 1; rock->respawn = 9999.0f;
}

static int debugLabLoad(const char *path) {
    FILE *file;
    char line[160], extra, *cursor;
    float x,y,z,radius;
    int i,slot,kind,value,ok = 1;
    startGame(); arcadeAiControl = 0; arcadeCollisionDebug = 1;
    arcadeGeometryOnly = 1; debugLabRock = 0;
    for (i = 1; i < BODY_COUNT; ++i) { bodies[i].active = 0; bodies[i].respawn = 9999.0f; }
    lifePickup.active = 0; lifeWait = 9999.0f;
    aiNeural = aiKeyMode = aiSectorSensors = aiLateralSensors = 1; aiHullSensors = 0;
    arcadeAiReady = 1; memset(held,0,sizeof(held)); /* Solo plantilla de sensores; control IA desactivado. */
#ifndef NAVIA_LEGACY
    nfReady = 0;
#endif
    file = fopen(path,"r");
    if (!file) { strcpy(debugLabMessage,"Sin archivo: N crea roca; F5 recarga escena."); return 0; }
    while (fgets(line,sizeof(line),file)) {
        cursor = line; while (*cursor && isspace((unsigned char)*cursor)) ++cursor;
        if (!*cursor || *cursor == '#' || *cursor == ';' || *cursor == '[') continue;
        if (sscanf(cursor,"ship = %f %c",&x,&extra) == 1 && fabs(x) <= 1000000.0f)
            bodies[0].position.x = clamp(x,-SHIP_X_LIMIT,SHIP_X_LIMIT);
        else if (sscanf(cursor,"geometry_only = %d %c",&value,&extra) == 1 && (value == 0 || value == 1))
            arcadeGeometryOnly = value;
        else if (sscanf(cursor,"profile = %d %c",&value,&extra) == 1 && (value == 12 || value == 13)) {
            aiLateralSensors = value == 13; aiHullSensors = value == 12;
        }
        else if (sscanf(cursor,"rock = %d %f %f %f %f %d %c",&slot,&x,&y,&z,&radius,&kind,&extra) == 6 &&
                 slot >= 0 && slot < ROCK_COUNT && fabs(x) <= 2000 && fabs(y) <= 2000 && fabs(z) <= 2000 &&
                 radius >= 0.25f && radius <= 200.0f && kind >= 0 && kind <= 2)
            debugLabPlace(slot,x,y,z,radius,kind);
        else ok = 0;
    }
    if (ferror(file)) ok = 0;
    fclose(file); bodies[0].previous = bodies[0].position;
    strcpy(debugLabMessage,ok ? "Escena congelada; sin IA ni aprendizaje." : "Escena con lineas invalidas; revisar archivo.");
    return ok;
}

static void debugLabPaths(char *bmp,char *log) {
    char *dot;
    strcpy(bmp,debugLabScene); dot = strrchr(bmp,'.');
    if (dot) *dot = 0;
    strcat(bmp,".BMP"); strcpy(log,bmp); strcpy(log+strlen(log)-4,".LOG");
}

static int debugLabSave() {
    static const unsigned char rgb[16][3] = {{0,0,0},{0,0,170},{0,170,0},{0,170,170},
        {170,0,0},{170,0,170},{170,85,0},{170,170,170},{85,85,85},{85,85,255},
        {85,255,85},{85,255,255},{255,85,85},{255,85,255},{255,255,85},{255,255,255}};
    unsigned char header[54], row[240];
    char bmp[80],log[80];
    FILE *file;
    Body *rock;
    int i,x,y,j,color,ok = 1;
    debugLabPaths(bmp,log); renderFrame(); setactivepage(1-page);
    file = fopen(log,"w"); if (!file) return 0;
    fprintf(file,"sensor_contract=%s predictive_radius=object+ship+%d physical_ray_radius=object\n",
            aiLateralSensors ? "N13" : "M12",aiLateralSensors ? 0 : 8);
    fprintf(file,"ship=%.6f %.6f %.6f radius=%.6f geometry_only=%d\n",
            bodies[0].position.x,bodies[0].position.y,bodies[0].position.z,bodies[0].radius,arcadeGeometryOnly);
    for (i = 0; i < ROCK_COUNT; ++i) {
        rock = &bodies[FIRST_ROCK+i]; if (!rock->active) continue;
        fprintf(file,"rock=%d x=%.6f y=%.6f z=%.6f radius=%.6f contact=%d\n",i,
                rock->position.x,rock->position.y,rock->position.z,rock->radius,debugContact(rock));
    }
    for (i = 0; i < policyRayCount(); ++i) {
        debugPhysicalDistance[i] = debugPhysicalRay(i,&debugPhysicalTarget[i]);
        fprintf(file,"ray=%d predictive=%.6f target=%d physical=%.6f physical_target=%d\n",
                i,rayDistance[i],rayTarget[i],debugPhysicalDistance[i],debugPhysicalTarget[i]);
    }
    ok = !ferror(file); if (fclose(file)) ok = 0;
    memset(header,0,sizeof(header)); header[0] = 'B'; header[1] = 'M';
    *(unsigned long *)(header+2) = 54UL+1920UL*350UL; *(unsigned long *)(header+10) = 54UL;
    *(unsigned long *)(header+14) = 40UL; *(unsigned long *)(header+18) = 640UL;
    *(unsigned long *)(header+22) = 350UL; *(unsigned int *)(header+26) = 1;
    *(unsigned int *)(header+28) = 24;
    file = fopen(bmp,"wb"); if (!file) return 0;
    if (fwrite(header,sizeof(header),1,file) != 1) ok = 0;
    for (y = 349; y >= 0 && ok; --y) for (x = 0; x < 640 && ok; x += 80) {
        for (j = 0; j < 80; ++j) {
            color = getpixel(x+j,y)&15;
            row[j*3] = rgb[color][2]; row[j*3+1] = rgb[color][1]; row[j*3+2] = rgb[color][0];
        }
        if (fwrite(row,sizeof(row),1,file) != 1) ok = 0;
    }
    if (fclose(file)) ok = 0;
    strcpy(debugLabMessage,ok ? "BMP y LOG guardados junto al archivo de escena." : "Error guardando captura o mediciones.");
    return ok;
}

static void handleDebugLabInput() {
    Body *rock = &bodies[FIRST_ROCK+debugLabRock];
    float step = held[42] || held[54] ? 0.1f : 2.0f, radius;
    if (pressed[1]) { state = EXIT_GAME; return; }
    if (pressed[63]) { debugLabLoad(debugLabScene); return; } /* F5: cargar XYZ exactos. */
    if (pressed[15]) debugLabRock = (debugLabRock+1)%ROCK_COUNT;
    rock = &bodies[FIRST_ROCK+debugLabRock];
    if (pressed[49]) debugLabPlace(debugLabRock,bodies[0].position.x+35.0f,5,70,15,ROCK_ARMORED); /* N */
    if (pressed[83]) rock->active = 0;
    bodies[0].position.x = clamp(bodies[0].position.x+step*(pressed[32]-pressed[30]),-SHIP_X_LIMIT,SHIP_X_LIMIT);
    bodies[0].previous = bodies[0].position;
    if (rock->active) {
        rock->position.x += step*(pressed[77]-pressed[75]);
        rock->position.z += step*(pressed[72]-pressed[80]);
        rock->position.y += step*(pressed[73]-pressed[81]);
        radius = clamp(rock->radius+step*(pressed[13]-pressed[12]),0.25f,200.0f);
        rock->radius = radius; rock->scale.x = rock->scale.y = rock->scale.z = radius/meshes[2].radius;
        rock->previous = rock->position;
        if (pressed[2]) rock->rockKind = ROCK_RED;
        if (pressed[3]) rock->rockKind = ROCK_GREEN;
        if (pressed[4]) rock->rockKind = ROCK_ARMORED;
    }
    if (pressed[65]) { /* F7: un paso real de 20 ms, nunca un avance por reloj del host. */
        memset(held,0,sizeof(held)); updateGame(0.02f);
        if (state != PLAYING) state = PLAYING;
    }
    if (pressed[66]) debugLabSave(); /* F8: screenshot BGI y mediciones, sin herramientas de escritorio. */
}

static void drawDebugLabPanel() {
    char text[100], thin[24];
    Body *rock = &bodies[FIRST_ROCK+debugLabRock];
    int i,wing = aiLateralSensors ? 6 : 9;
    centered(8,"VISTA SUPERIOR X/Z | ESCALA 1:1 | MOVIMIENTO SOLO LATERAL",LIGHTGRAY,1);
    if (!arcadeCollisionDebug && !arcadeGeometryOnly) {
        /* F3 oculto no debe dejar las medidas de la escena anterior. */
        for (i = 0; i < policyRayCount(); ++i) {
            rayDistance[i] = castRay(i);
            debugPhysicalDistance[i] = debugPhysicalRay(i,&debugPhysicalTarget[i]);
        }
    }
    setfillstyle(SOLID_FILL,BLACK); bar(0,250,639,317);
    sprintf(text,"LAB %s | NAVE X=%.1f | ROCA %d: %.1f %.1f %.1f R=%.1f",aiLateralSensors ? "N13" : "M12",bodies[0].position.x,
            debugLabRock,rock->position.x,rock->position.y,rock->position.z,rock->radius);
    centered(252,text,WHITE,1);
    sprintf(thin,debugPhysicalTarget[wing] < 0 ? "LIBRE" : "%.2f",debugPhysicalDistance[wing]);
    sprintf(text,"ALA DER: PREVISION %.2f | RAYO FISICO %s | CONTACTO REAL %s",
            rayDistance[wing],thin,debugContact(rock) ? "SI" : "NO");
    centered(264,text,debugContact(rock) ? LIGHTRED : LIGHTCYAN,1);
    centered(278,"A/D: NAVE | FLECHAS/RE.PAG/AV.PAG: ROCA XYZ | +/-: RADIO",LIGHTGRAY,1);
    centered(290,"N: CREAR | TAB: ROCA | 1/2/3: TIPO | SHIFT: FINO | SUPR: BORRAR",LIGHTGRAY,1);
    centered(302,"F5: RECARGAR | F6: SOLO GEOMETRIA | F7: PASO | F8: BMP/LOG | ESC: SALIR",LIGHTGRAY,1);
}

static int runDebugLab(const char *path,int capture) {
    int loaded;
    if (strlen(path) > 70) { printf("Ruta de escena demasiado larga.\n"); return 2; }
    strcpy(debugLabScene,path); arcadeDebugLab = 1;
    loaded = debugLabLoad(path);
    if (capture) return loaded && debugLabSave() ? 0 : 2;
    installKeyboard();
    while (state != EXIT_GAME) { readInput(); handleUI(); renderFrame(); delay(30); }
    restoreKeyboard(); return 0;
}
#else
/* NAVIA DOS no necesita el editor; los arneses grandes validan F6 por separado.
   El laboratorio completo se contrasta mediante debug_arcade.py --suite en ARCADE real. */
static void handleDebugLabInput() {}
static void drawDebugLabPanel() {}
static int runDebugLab(const char *,int) { return 2; }
#endif
#endif
