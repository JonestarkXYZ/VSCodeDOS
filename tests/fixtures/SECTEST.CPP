#define NAVIA_ENTRY naviaEntry
#include "NAVIA.CPP"
#undef NAVIA_ENTRY

/* Regresiones del contrato L: geometria, fisica, aprendizaje y transporte. */
static FILE *report;
static int failures;
static void checkResult(int ok, int line) {
    if (!ok) { ++failures; fprintf(report,"FAIL linea %d\n",line); fflush(report); }
}
#define CHECK(c) checkResult(!!(c),__LINE__)

static void quietSector() {
    int i; startGame(); memset(held,0,sizeof(held));
    for (i = FIRST_ROCK; i < BODY_COUNT; ++i) { bodies[i].active = 0; bodies[i].respawn = 9999.0f; }
    lifePickup.active = 0; lifeWait = 9999.0f;
    keyAmmoPending = keyAmmoFired = 0; keyAmmoClock = 0.0f;
}

static void checkSectorGeometry() {
    int angle, i, detected, kinds = 0; float a;
    Body *rock = &bodies[FIRST_ROCK];
    newKeyLearning(1,4,1); CHECK(initializeWorld()); quietSector();
    bodies[0].radius = 2.0f; rock->radius = 3.0f; rock->active = 1; rock->rockKind = ROCK_ARMORED;
    rock->position = bodies[0].position; rock->position.z += 100.0f;
    for (i = 0; i < 3; ++i) {
        rock->rockKind = i; observeState();
        CHECK(keyInput[3] == (i == ROCK_RED ? 0.0f : (i == ROCK_GREEN ? -0.5f : 0.5f)));
        CHECK(rayKind[7] == -1 && rayKind[3] == -1 && rayKind[4] == -1);
    }
    rock->position.z = bodies[0].position.z+200.0f; observeState();
    for (i = 0; i < AI_RAYS; ++i) CHECK(rayKind[i] == -1);
    rock->position.z = bodies[0].position.z; rock->position.y += 100.0f; observeState();
    for (i = 0; i < AI_RAYS; ++i) CHECK(rayKind[i] == -1);
    rock->rockKind = ROCK_ARMORED;
    /* Una esfera pequena debe aparecer antes del contacto en cualquier rumbo. */
    for (angle = 0; angle < 360; ++angle) {
        a = angle*PI/180.0f;
        rock->position = bodies[0].position;
        rock->position.x += 160.0f*(float)sin(a); rock->position.z += 160.0f*(float)cos(a);
        observeState(); detected = 0;
        for (i = 0; i < AI_RAYS; ++i) if (rayKind[i] == ROCK_ARMORED && rayDistance[i] < 180.0f) ++detected;
        CHECK(detected > 0);
    }
    /* Caso lateral en el borde: K no ve esta esfera hasta muy cerca; L si. */
    bodies[0].position.x = SHIP_X_LIMIT; rock->position = bodies[0].position; rock->position.x -= 70.0f;
    aiSectorSensors = 0; observeState(); detected = 0;
    for (i = 0; i < AI_RAYS; ++i) if (rayKind[i] >= 0) ++detected;
    CHECK(detected == 0);
    aiSectorSensors = 1; observeState(); CHECK(rayKind[3] == ROCK_ARMORED && fabs(rayDistance[3]-57.0f) < 0.001f);
    rock->position = bodies[0].position;
    observeState(); for (i = 0; i < AI_RAYS; ++i) CHECK(rayDistance[i] == 0.0f && keyInput[2*i] == 1.0f);
    /* El choque barrido usa las mismas esferas aun si se cruzan entre pasos. */
    rock->previous = rock->position; rock->previous.x -= 30.0f; rock->position.x += 30.0f;
    bodies[0].previous = bodies[0].position;
    CHECK(sweptHit(&bodies[0],rock,5.0f) >= 0.0f);
    quietSector();
    for (angle = 1; angle <= 8; ++angle) {
        srand(angle); startGame();
        for (i = FIRST_ROCK; i < BODY_COUNT; ++i) if (bodies[i].active) kinds |= 1<<bodies[i].rockKind;
    }
    CHECK(loadCurriculum(0) && !aiCurriculumEnabled && kinds == 7 && lives == 3);
    fprintf(report,"geometria=360_rumbos borde_lateral=DETECTADO contacto=COHERENTE mixto=DESDE_INICIO vidas=3\n");
}

static void checkSectorWallsAndLearning() {
    int i; float total, values[2], v;
    quietSector(); bodies[0].position.x = SHIP_X_LIMIT;
    total = 0.0f; for (i = 0; i < 50; ++i) total += keyFeedback(0.02f,8);
    CHECK(fabs(total+0.10f) < 0.00001f);
    CHECK(keyFeedback(1.0f,2) == 0.0f && keyFeedback(1.0f,10) == 0.0f);
    bodies[0].position.x = -SHIP_X_LIMIT;
    CHECK(fabs(keyFeedback(0.12f,2)+0.012f) < 0.00001f && keyFeedback(0.12f,8) == 0.0f);
    bodies[0].position.z = SHIP_Z_MAX; CHECK(keyFeedback(0.12f,1) < 0.0f && keyFeedback(0.12f,5) == 0.0f);
    bodies[0].position.x = 0.0f;
    CHECK(keyFeedback(0.12f,5) == 0.0f && keyFeedback(0.12f,4) == 0.0f);
    bodies[0].position.z = SHIP_Z_MIN; CHECK(keyFeedback(0.12f,4) < 0.0f && keyFeedback(0.12f,1) == 0.0f);
    /* Prueba causal: el TD debe preferir salir del borde frente a insistir. */
    quietSector(); bodies[0].position.x = SHIP_X_LIMIT; observeState();
    for (i = 0; i < nnParameters; ++i) nnWeights[i] = 0.0f;
    for (i = 0; i < 300; ++i) {
        keyFit(keyInput,8,keyFeedback(0.12f,8),keyInput,1);
        keyFit(keyInput,2,0.0f,keyInput,1);
    }
    v = keyForward(nnWeights,keyInput,keyActivation);
    values[0] = keyQ(v,keyActivation,8); values[1] = keyQ(v,keyActivation,2);
    CHECK(values[0] < values[1] && keyActivation[nnHidden+1][3] < 0.0f);
    fprintf(report,"paredes=-0.10/s solo_direccion_neta=OK TD_prefiere_salir=OK\n");
}

static void placeSectorLife() {
    lifePickup.active = 1; lifePickup.radius = 12.0f;
    lifePickup.position = bodies[0].position; lifePickup.previous = lifePickup.position;
}

static void checkSectorLives() {
    Body *rock = &bodies[FIRST_ROCK]; unsigned long hits, gains; int i;
    quietSector(); hits = shipHits; gains = lifeGains;
    rock->active = 1; rock->radius = 12.0f; rock->position = bodies[0].position;
    rock->previous = rock->position; updateGame(0.02f);
    CHECK(lives == 2 && shipHits == hits+1 && sectorEventsReward(hits,gains) == -2.0f);
    hits = shipHits; gains = lifeGains; placeSectorLife(); updateGame(0.02f);
    CHECK(lives == 3 && lifeGains == gains+1 && sectorEventsReward(hits,gains) == 1.0f);
    gains = lifeGains; placeSectorLife(); updateGame(0.02f);
    CHECK(lives == 3 && lifeGains == gains && sectorEventsReward(hits,gains) == 0.0f);
    /* Spawn real, escaso, solo cuando falta salud. */
    lives = 2; lifeWait = 0.01f; updateGame(0.02f); CHECK(lifePickup.active && lifeWait >= 35.0f);
    lifePickup.position = bodies[0].position; lifePickup.position.z += 90.0f; observeState();
    CHECK(rayKind[1] == AI_LIFE_KIND && keyInput[3] == 1.0f);
    for (i = 0; i < KEY_INPUTS; ++i) CHECK(keyInput[i] >= -1.0f && keyInput[i] <= 1.0f);
    lifePickup.active = 0; lives = 3; lifeWait = 0.01f; updateGame(0.02f); CHECK(!lifePickup.active);
    quietSector(); lives = 1; hits = shipHits; gains = lifeGains;
    rock->active = 1; rock->position = bodies[0].position; rock->previous = rock->position;
    updateGame(0.02f);
    CHECK(lives == 0 && sectorEventsReward(hits,gains)+transitionReward(0L,0L,0UL,0L,0UL,1) == -7.0f);
    fprintf(report,"dano=-2 curar=+1 salud_llena=0 ciclo_dano_curacion=-1 pickup=REAL\n");
}

static void checkSectorLiveFrame() {
    FILE *file; long size; int byte;
    quietSector(); placeSectorLife(); lifePickup.position.z = 90.0f;
    CHECK(sizeof(LivePacket) == 2114 && writeLiveFrame(1UL,0,0,1.0f,0.0f,1));
    lifePickup.active = 0; livePacket.serial = 0UL;
    CHECK(readLiveFrame() && lifePickup.active && lifePickup.position.z == 90.0f);
    file = fopen(liveFramePaths[1],"rb+"); CHECK(file != NULL);
    if (file) {
        fseek(file,0L,SEEK_END); size = ftell(file); CHECK(size == 2114L+sizeof(LiveLife));
        fseek(file,-1L,SEEK_END); byte = fgetc(file); fseek(file,-1L,SEEK_END); fputc(byte^1,file); fclose(file);
    }
    lifePickup.active = 0; livePacket.serial = 0UL; CHECK(!readLiveFrame() && !lifePickup.active);
    CHECK(writeLiveFrame(2UL,0,0,0.0f,0.0f)); livePacket.serial = 0UL;
    CHECK(readLiveFrame() && !lifePickup.active);
    fprintf(report,"observador=NAVLIVE2 vida=VISIBLE extension_corrupta=RECHAZADA NAVLIVE1=COMPATIBLE\n");
}

static void checkSectorProtocol() {
    FILE *file; EpisodeResult result; ParallelCoordinator owner;
    newKeyLearning(1,4,1); quietSector(); observeState();
    CHECK(saveLearning() && readKeyNetwork("A:\\logs\\ai\\L104.Q"));
    aiSessionSlot = 1; aiSessionToken = 101UL;
    file = fopen("A:\\logs\\ai\\W01\\HOST.LCK","w"); if (file) { fputs("prueba",file); fclose(file); }
    CHECK(acquireTraining() && parallelPublishCoordinator() && parallelReadCoordinator(&owner));
    CHECK(!memcmp(owner.magic,"NAVCOOR7",8));
    aiSectorSensors = 0; aiSessionSlot = 2; CHECK(!parallelJoin());
    aiSectorSensors = 1; CHECK(parallelJoin());
    aiSessionToken = 202UL; parallelRecordKey(keyInput,2,-0.012f,keyInput,1);
    memset(&result,0,sizeof(result)); result.reward = -0.012f; result.seconds = 0.12f;
    CHECK(parallelSend(&result) && parallelFlush());
    aiActor = 0; aiSessionSlot = 1; aiSessionToken = 101UL;
    CHECK(parallelLoadBatch(2) == 1);
    aiSectorSensors = 0; CHECK(parallelLoadBatch(2) == -1);
    aiSectorSensors = 1; CHECK(parallelImport(2) == 1 && learning.episodes == 1UL && learning.decisions == 1UL);
    CHECK(remove(lockPath) == 0);
    fprintf(report,"modelo=L104 version=11 protocolo=NAVCOOR7/NAVEXP06 K10=RECHAZADO\n");
}

/* Evidencia del panel real y del formulario sobre un modelo L guardado. */
static void checkSectorBGI() {
    union REGS in, out; int i, x, y, j, color, keys[9] = {14,8,'2',9,8,8,8,'3',13};
    unsigned char header[54], row[240]; ParallelRequest request; FILE *file;
    static const unsigned char rgb[16][3] = {{0,0,0},{0,0,170},{0,170,0},{0,170,170},
        {170,0,0},{170,0,170},{170,85,0},{170,170,170},{85,85,85},{85,85,255},
        {85,255,85},{85,255,255},{255,85,85},{255,85,255},{255,255,85},{255,255,255}};
    CHECK(acquireTraining()); parallelCoordinator = 1; aiActor = aiStop = 0;
    CHECK(openAIGraphics()); aiVisual = 1;
    for (i = 0; i < 9; ++i) {
        memset(&in,0,sizeof(in)); in.h.ah = 5; in.x.cx = keys[i] | 0x1000; int86(0x16,&in,&out);
    }
    pollAIKeys();
    CHECK(parallelRead("A:\\logs\\ai\\W01\\SPAWN.REQ",&request,sizeof(request)) &&
        request.workers == 2UL && request.samples == 3UL);
    CHECK(remove("A:\\logs\\ai\\W01\\SPAWN.REQ") == 0);
    quietSector(); observeState(); captureDecision(0,0); drawAIDashboard(); setactivepage(1-page);
    memset(header,0,sizeof(header)); header[0] = 'B'; header[1] = 'M';
    *(unsigned long *)(header+2) = 54UL+1920UL*350UL; *(unsigned long *)(header+10) = 54UL;
    *(unsigned long *)(header+14) = 40UL; *(unsigned long *)(header+18) = 640UL;
    *(unsigned long *)(header+22) = 350UL; *(unsigned int *)(header+26) = 1;
    *(unsigned int *)(header+28) = 24;
    file = fopen("A:\\logs\\SECTOR.BMP","wb"); CHECK(file != NULL);
    if (file) {
        fwrite(header,sizeof(header),1,file);
        for (y = 349; y >= 0; --y) for (x = 0; x < 640; x += 80) {
            for (j = 0; j < 80; ++j) {
                color = getpixel(x+j,y)&15;
                row[j*3] = rgb[color][2]; row[j*3+1] = rgb[color][1]; row[j*3+2] = rgb[color][0];
            }
            CHECK(fwrite(row,sizeof(row),1,file) == 1);
        }
        CHECK(fclose(file) == 0);
    }
    drawNetworkView(); drawNumericNetworkView(); drawAISettings(); closegraph(); aiVisual = 0;
    CHECK(remove(lockPath) == 0);
    fprintf(report,"BGI=L11 formulario=2x3 panel=MIXTO cinco_teclas=OK\n");
}

int main() {
    mkdir("A:\\logs\\ai"); mkdir("A:\\logs\\ai\\W01"); mkdir("A:\\logs\\ai\\W02");
    report = fopen("A:\\logs\\SECTEST.LOG","w"); if (!report) return 1;
    setbuf(report,NULL);
    checkSectorGeometry(); checkSectorWallsAndLearning(); checkSectorLives(); checkSectorLiveFrame(); checkSectorProtocol(); checkSectorBGI();
    fprintf(report,"failures=%d\n",failures); fclose(report); return failures ? 1 : 0;
}
