#define NAVIA_ENTRY naviaEntry
#include "NAVIA.CPP"
#undef NAVIA_ENTRY

/* Contrato V10 real: sensores continuos, teclas simultaneas, recompensas,
   gradiente multisalida y transporte de partidas mayores que un lote. */
static FILE *report;
static int failures;
static void checkResult(int ok, int line) {
    if (!ok) { ++failures; fprintf(report,"FAIL linea %d\n",line); fflush(report); }
}
#define CHECK(c) checkResult(!!(c),__LINE__)

static void quietKeys() {
    int i; startGame(); memset(held,0,sizeof(held));
    for (i = FIRST_ROCK; i < BODY_COUNT; ++i) { bodies[i].active = 0; bodies[i].respawn = 9999.0f; }
    keyAmmoPending = keyAmmoFired = 0; keyAmmoClock = 0.0f;
}

static void checkInputsAndKeys() {
    int i, mask, base;
    newKeyLearning(1,4); quietKeys(); observeState();
    CHECK(nnSizes[0] == 21 && nnSizes[2] == 5 && learning.actions == 5UL && learning.states == 21UL);
    for (i = 0; i < 16; ++i) CHECK(keyInput[i] == -1.0f);
    bodies[0].radius = 2.0f;
    Body *rock = &bodies[FIRST_ROCK];
    rock->active = 1; rock->position = bodies[0].position; rock->position.z += 100.0f;
    rock->radius = 8.0f;
    for (i = 0; i < 3; ++i) {
        rock->rockKind = i; observeState();
        CHECK(fabs(keyInput[2]) < 0.0001f);
        CHECK(fabs(keyInput[3]-(i == ROCK_GREEN ? -1.0f/3.0f : (i == ROCK_RED ? 1.0f/3.0f : 1.0f))) < 0.0001f);
    }
    rock->position.z = bodies[0].position.z-60.0f; observeState();
    CHECK(keyInput[3] == -1.0f && keyInput[15] == 1.0f && keyInput[14] > 0.4f);
    for (i = 0; i <= 3; ++i) { ammunition = i; observeState(); CHECK(fabs(keyInput[20]-(2.0f*i/3.0f-1.0f)) < 0.0001f); }
    bodies[0].position.x = SHIP_X_LIMIT; observeState(); CHECK(keyInput[17] == 1.0f && keyInput[16] == -1.0f);
    for (i = 0; i < KEY_INPUTS; ++i) CHECK(keyInput[i] >= -1.0f && keyInput[i] <= 1.0f);
    quietKeys();
    for (mask = 0; mask < 32; ++mask) {
        applyAction(mask);
        CHECK(held[72] == !!(mask & 1) && held[75] == !!(mask & 2) && held[80] == !!(mask & 4) &&
            held[77] == !!(mask & 8) && held[57] == !!(mask & 16));
    }
    applyAction(25); updateGame(0.02f);
    CHECK(bodies[0].position.x > 0.0f && bodies[0].position.z > 0.0f && shotsFired == 1UL);
    quietKeys(); applyAction(15); updateGame(0.02f);
    CHECK(bodies[0].position.x == 0.0f && bodies[0].position.z == 0.0f);
    for (i = 0; i < nnParameters; ++i) nnWeights[i] = 0.0f;
    for (i = 0; i < KEY_OUTPUTS; ++i) {
        base = nnOffsets[2]+i*(nnWidth+1)+nnWidth;
        nnWeights[base] = (25 & (1<<i)) ? 0.7f : -0.7f;
    }
    observeState(); CHECK(chooseAction(0,0.0f) == 25);
    nnWeights[nnOffsets[2]+nnWidth] = 0.0f; CHECK(chooseAction(0,0.0f) == 24); /* Cero no pulsa W. */
    fprintf(report,"entradas=21 rayos=8 distancia_y_tipo=POR_RAYO rango=[-1,+1] teclas=5 combinaciones=32 umbral=0\n");
}

static void checkFeedback() {
    int i; float sum = 0.0f;
    quietKeys(); ammunition = 0;
    for (i = 0; i < 99; ++i) sum += keyFeedback(0.02f,0);
    CHECK(sum == 0.0f && !keyAmmoFired);
    sum += keyFeedback(0.02f,0); CHECK(fabs(sum+0.25f) < 0.00001f && keyAmmoFired);
    for (i = 0; i < 200; ++i) CHECK(keyFeedback(0.02f,0) == 0.0f);
    quietKeys(); ammunition = 0;
    for (i = 0; i < 50; ++i) CHECK(keyFeedback(0.02f,0) == 0.0f);
    ammunition = 3; CHECK(keyFeedback(0.02f,0) == 0.0f && !keyAmmoPending);
    for (i = 0; i < 150; ++i) CHECK(keyFeedback(0.02f,0) == 0.0f);
    ammunition = 0;
    for (i = 0; i < 50; ++i) CHECK(keyFeedback(0.02f,0) == 0.0f);
    ammunition = 2; sum = 0.0f;
    for (i = 0; i < 50; ++i) sum += keyFeedback(0.02f,0);
    CHECK(fabs(sum+0.25f) < 0.00001f); /* Recarga incompleta no cancela el plazo. */
    quietKeys(); bodies[0].position.x = SHIP_X_LIMIT;
    CHECK(fabs(keyFeedback(0.12f,8)+0.0024f) < 0.00001f && keyFeedback(0.12f,2) == 0.0f);
    bodies[0].position.x = -SHIP_X_LIMIT;
    CHECK(keyFeedback(0.12f,2) < 0.0f && keyFeedback(0.12f,8) == 0.0f);
    bodies[0].position.z = SHIP_Z_MAX; CHECK(keyFeedback(0.12f,1) < 0.0f);
    bodies[0].position.z = SHIP_Z_MIN; CHECK(keyFeedback(0.12f,4) < 0.0f);
    fprintf(report,"balas=0 plazo=2s penalizacion=-0.25 una_vez recarga_3=CANCELA recarga_2=NO paredes=-0.02/s\n");
}

static float lossFor(int mask, float desired) {
    float value = keyForward(nnWeights,keyInput,keyActivation);
    value = keyQ(value,keyActivation,mask)-desired; return 0.5f*value*value;
}

static void checkKeyLearning() {
    int i, indices[3]; float before, plus, minus, numerical, actual, desired = nnNormalize(-1.0f/8.0f);
    newKeyLearning(1,4); quietKeys(); observeState();
    for (i = nnOffsets[2]; i < nnParameters; ++i) nnWeights[i] = 0.08f;
    indices[0] = 0; indices[1] = nnOffsets[2]+3*(nnWidth+1)+nnWidth; indices[2] = nnParameters-1;
    for (i = 0; i < 3; ++i) {
        before = nnWeights[indices[i]];
        nnWeights[indices[i]] = before+0.001f; plus = lossFor(25,desired);
        nnWeights[indices[i]] = before-0.001f; minus = lossFor(25,desired);
        numerical = (plus-minus)/0.002f; nnWeights[indices[i]] = before;
        keyFit(keyInput,25,-1.0f,keyInput,1); actual = (before-nnWeights[indices[i]])/0.002f;
        CHECK(fabs(numerical-actual) < 0.0001f);
    }
    aiCollectTrace = 1; keyReplayHead = keyReplayCount = 0;
    for (i = 0; i < 30; ++i) updateKeyQ(keyInput,25,-0.01f,keyInput,i == 29);
    CHECK(nnUpdates > 100UL && keyReplayCount == 30 && aiTrace.action == 25);
    for (i = 0; i < nnParameters; ++i) CHECK(nnWeights[i] >= -1.0f && nnWeights[i] <= 1.0f);
    newKeyLearning(3,16); CHECK(nnParameters == 998 && nnSizes[0] == 21 && nnSizes[4] == 5);
    CHECK(saveLearning() && readKeyNetwork(netPath) && !readNetwork(netPath));
    CHECK(numericNeuronCount() == 74 && numericPageCount() == 4);
    fprintf(report,"gradiente=OCULTA/TECLA/VALOR_OK replay=64 modelo=K316 version=10 parametros=998\n");
}

static void checkContinuousBatches() {
    int i; ParallelCoordinator coordinator; EpisodeResult result;
    newKeyLearning(1,4); quietKeys(); observeState();
    aiSessionSlot = 1; aiSessionToken = 101UL; aiActor = 0;
    FILE *file = fopen("A:\\logs\\ai\\W01\\HOST.LCK","w"); if (file) { fputs("prueba",file); fclose(file); }
    CHECK(saveLearning() && acquireTraining() && parallelPublishCoordinator());
    CHECK(parallelReadCoordinator(&coordinator) && !memcmp(coordinator.magic,"NAVCOOR6",8));
    aiActor = 1; aiSessionSlot = 2; aiSessionToken = 202UL;
    for (i = 0; i < 100; ++i) parallelRecordKey(keyInput,25,-0.001f,keyInput,0);
    CHECK(parallelCount == 100UL && parallelResultCount == 0 && parallelFlush());
    aiActor = 0; aiSessionSlot = 1; aiSessionToken = 101UL;
    CHECK(parallelLoadBatch(2) == 1 && parallelResultCount == 0 && parallelKeyExperience[0].mask == 25);
    CHECK(parallelImport(2) == 1 && learning.decisions == 100UL && learning.episodes == 0UL);
    aiActor = 1; aiSessionSlot = 2; aiSessionToken = 202UL;
    CHECK(parallelReceive() && !parallelPendingSequence);
    for (i = 0; i < 3; ++i) parallelRecordKey(keyInput,25,-0.001f,keyInput,i == 2);
    memset(&result,0,sizeof(result)); result.dead = 1; result.reward = -0.103f; result.seconds = 12.36f;
    CHECK(parallelSend(&result) && parallelFlush());
    aiActor = 0; aiSessionSlot = 1; aiSessionToken = 101UL;
    CHECK(parallelImport(2) == 1 && learning.decisions == 103UL && learning.episodes == 1UL);
    CHECK(parallelAcknowledged(2,202UL,2UL) && !parallelPending());
    aiActor = 1; aiSessionSlot = 2; aiSessionToken = 202UL;
    CHECK(parallelReceive() && parallelWriteDone(1UL));
    aiActor = 0; aiSessionSlot = 1; aiSessionToken = 101UL;
    CHECK(remove(lockPath) == 0);
    fprintf(report,"protocolo=NAVEXP05 continuas=21+21 parcial=100 final=3 episodios=1 decisiones=103 ACK=2\n");
}

static void checkKeyCurriculumBoundary() {
    EpisodeResult result;
    newKeyLearning(1,4); learning.decisions = 4095UL;
    memset(&aiCurriculum,0,sizeof(aiCurriculum));
    aiCurriculumEnabled = 1; aiActor = aiVisual = aiPaused = aiStop = 0;
    keyReplayHead = keyReplayCount = 0; exploration = 0.0f;
    result = runEpisode(1,0,123U);
    CHECK(!result.interrupted && !result.dead && fabs(result.seconds-4.0f) < 0.001f);
    CHECK(learning.decisions == 4129UL && curriculumPhase() == 1);
    aiCurriculumEnabled = 0;
    fprintf(report,"curriculum_v10=4s cambio_de_tanda=ENTRE_PARTIDAS sin_episodios_truncados\n");
}

/* Captura del framebuffer BGI real, sin depender de foco ni teclado Windows. */
static void saveKeyDashboard() {
    unsigned char header[54], row[240]; int x, y, j, color;
    static const unsigned char rgb[16][3] = {{0,0,0},{0,0,170},{0,170,0},{0,170,170},
        {170,0,0},{170,0,170},{170,85,0},{170,170,170},{85,85,85},{85,85,255},
        {85,255,85},{85,255,255},{255,85,85},{255,85,255},{255,255,85},{255,255,255}};
    FILE *file;
    int ready = openAIGraphics(); CHECK(ready); if (!ready) return;
    aiVisual = 1; aiDashboard = 1;
    quietKeys(); observeState();
    /* Politica conocida para comprobar varias filas activas y sus signos. */
    for (x = 0; x < nnParameters; ++x) nnWeights[x] = 0.0f;
    for (x = 0; x < 5; ++x) nnWeights[nnOffsets[2]+x*(nnWidth+1)+nnWidth] = (25 & (1<<x)) ? 0.7f : -0.4f;
    CHECK(chooseAction(0,0.0f) == 25); captureDecision(0,25);
    keyValue = keyForward(nnWeights,keyInput,keyActivation);
    for (x = 0; x < 5; ++x) aiTrace.values[x] = keyActivation[nnHidden+1][x];
    aiTrace.valid = 1; displayEpisode = 1; drawAIDashboard();
    setactivepage(1-page); /* presentAIPage alterno la pagina de dibujo. */
    memset(header,0,sizeof(header)); header[0] = 'B'; header[1] = 'M';
    *(unsigned long *)(header+2) = 54UL+1920UL*350UL; *(unsigned long *)(header+10) = 54UL;
    *(unsigned long *)(header+14) = 40UL; *(unsigned long *)(header+18) = 640UL;
    *(unsigned long *)(header+22) = 350UL; *(unsigned int *)(header+26) = 1;
    *(unsigned int *)(header+28) = 24;
    file = fopen("A:\\logs\\KEYUI.BMP","wb"); CHECK(file != NULL);
    if (file) {
        fwrite(header,sizeof(header),1,file);
        for (y = 349; y >= 0; --y) {
            for (x = 0; x < 640; x += 80) {
                for (j = 0; j < 80; ++j) { color = getpixel(x+j,y)&15;
                    row[j*3] = rgb[color][2]; row[j*3+1] = rgb[color][1]; row[j*3+2] = rgb[color][0]; }
                CHECK(fwrite(row,sizeof(row),1,file) == 1);
            }
        }
        CHECK(fclose(file) == 0);
    }
    drawNetworkView(); drawNumericNetworkView(); closegraph();
    fprintf(report,"BGI=DATOS/RED/NUMEROS_OK captura=KEYUI.BMP cinco_salidas=VISIBLES\n");
}

int main() {
    mkdir("A:\\logs\\ai"); mkdir("A:\\logs\\ai\\W01"); mkdir("A:\\logs\\ai\\W02");
    report = fopen("A:\\logs\\KEYTEST.LOG","w"); if (!report) return 1;
    CHECK(initializeWorld());
    checkInputsAndKeys(); checkFeedback(); checkKeyLearning(); checkKeyCurriculumBoundary(); checkContinuousBatches();
    saveKeyDashboard();
    fprintf(report,"failures=%d\n",failures); fclose(report); return failures ? 1 : 0;
}
