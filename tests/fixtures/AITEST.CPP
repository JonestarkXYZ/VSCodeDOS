#define NAVIA_ENTRY naviaEntry
#include "NAVIA.CPP"
#undef NAVIA_ENTRY

/* Montaje aislado: prueba el sensor y aprendizaje con la simulacion real. */
static FILE *report;
static int failures;
/* Compartir el informe de fallo evita superar el segmento de codigo de 64 KiB
   al incluir las regresiones completas junto al entrenador real. */
static void checkResult(int condition, int line) {
    if (!condition) { ++failures; fprintf(report,"FAIL linea %d\n",line); }
}
#define CHECK(c) checkResult(!!(c),__LINE__)

static void quietAI() {
    int i;
    startGame(); memset(held,0,sizeof(held));
    for (i = 1; i < BODY_COUNT; ++i) { bodies[i].active = 0; bodies[i].respawn = 9999.0f; }
}

static void placeRock(float x, float z, float radius) {
    resetRock(FIRST_ROCK,z);
    bodies[FIRST_ROCK].position.x = x; bodies[FIRST_ROCK].position.y = 5.0f;
    bodies[FIRST_ROCK].previous = bodies[FIRST_ROCK].position;
    bodies[FIRST_ROCK].radius = radius;
    bodies[FIRST_ROCK].rockKind = ROCK_RED;
}

/* Comprobar las escenas, el coste real de disparar y la reanudacion en DOS. */
static void checkCurriculum() {
    int i, phase;
    unsigned long seed;
    EpisodeResult result;
    FILE *file;
    newLearning(); aiVisual = aiActor = aiStop = aiPaused = 0;
    parallelCoordinator = 0; exploration = 0.0f;
    CHECK(loadCurriculum(1) && curriculumPhase() == 0);
    qValues[0][1] = qValues[1][1] = 100.0f;
    result = runEpisode(1,0,42);
    CHECK(result.shots == 3UL && result.reward < 0.0f && !result.dead);
    CHECK(result.points == 0L && result.rocks == 0L && fabs(result.seconds-2.0f) < 0.001f);
    for (i = FIRST_ROCK; i < BODY_COUNT; ++i) CHECK(!bodies[i].active);
    qValues[0][0] = qValues[1][0] = 200.0f;
    result = runEpisode(1,0,42);
    CHECK(result.shots == 0UL && result.reward == 0.0f);
    for (phase = 0; phase < 5; ++phase) {
        learning.decisions = aiCurriculum.base+(unsigned long)phase*AI_CURRICULUM_STEPS;
        CHECK(curriculumPhase() == phase);
        aiCurriculumActive = 1; aiCurriculumStage = phase; startGame();
        for (i = FIRST_ROCK; i < BODY_COUNT; ++i) {
            resetRock(i,500.0f); /* La restriccion tambien se aplica al reaparecer. */
            if (!phase) CHECK(!bodies[i].active && bodies[i].respawn > 60.0f);
            else if (phase < 4) CHECK(bodies[i].active && bodies[i].rockKind ==
                (phase == 1 ? ROCK_GREEN : (phase == 2 ? ROCK_RED : ROCK_ARMORED)));
            else CHECK(bodies[i].active);
        }
    }
    aiStop = 1; runEpisode(1,0,42); aiStop = 0;
    seed = aiCurriculum.seed; CHECK(seed != 0UL && saveCurriculum());
    aiCurriculum.seed = 0UL;
    CHECK(loadCurriculum(1) && curriculumPhase() == 4 && aiCurriculum.seed == seed);
    aiStop = 1; runEpisode(1,0,42); aiStop = 0;
    CHECK(aiCurriculum.seed == seed); /* No cambia la semilla al continuar. */
    file = fopen(aiCurriculumPath,"wb"); CHECK(file != NULL);
    if (file) { fputs("corrupto",file); fclose(file); }
    CHECK(!loadCurriculum(1));
    aiCurriculumEnabled = aiCurriculumActive = 0;
    fprintf(report,"curriculum=5 fases; vacio=2s; disparos negativos; reanudacion y corrupcion OK\n");
}

/* Senales extremas y formatos antiguos: comprobar el calculo, no solo el panel. */
static void checkBoundedNetwork() {
    int i, l, n;
    float values[AI_ACTIONS];
    FILE *file;
    newNetworkLearning(3,16);
    for (i = 0; i < nnParameters; ++i) nnWeights[i] = i%3 ? 1.0f : -1.0f;
    for (i = 0; i < 20; ++i) {
        networkForward(nnWeights,i%2 ? AI_NEURAL_STATES-1 : 0,nnActivation);
        for (l = 0; l <= nnHidden+1; ++l) for (n = 0; n < nnSizes[l]; ++n)
            CHECK(nnActivation[l][n] >= -1.0f && nnActivation[l][n] <= 1.0f);
        networkFit(i%2 ? AI_NEURAL_STATES-1 : 0,i%AI_ACTIONS,i%2 ? -0.75f : 0.75f);
        for (n = 0; n < nnParameters; ++n) CHECK(nnWeights[n] >= -1.0f && nnWeights[n] <= 1.0f);
    }
    CHECK(fabs(nnRestore(nnNormalize(-3.5f))+3.5f) < 0.00001f);
    CHECK(fabs(nnNormalize(1.5f)-0.6f) < 0.000001f);
    nnWeights[0] = 1.01f;
    file = fopen("A:\\logs\\ai\\INVALID.Q","wb"); CHECK(file != NULL);
    if (file) { CHECK(!writeNetwork(file)); fclose(file); }
    /* El lector conserva la funcion original de NAVNN02, sin reinterpretarla. */
    for (i = 0; i < nnParameters; ++i) nnWeights[i] = 0.0f;
    nnWeights[nnOffsets[nnHidden+1]+nnWidth] = 3.0f;
    nnBounded = 0; strcpy(learning.magic,"NAVNN02"); learning.version = 4UL;
    file = fopen("A:\\logs\\ai\\LEGACY.Q","wb"); CHECK(file != NULL);
    if (file) { CHECK(writeNetwork(file)); fclose(file); }
    CHECK(readNetwork("A:\\logs\\ai\\LEGACY.Q") && !nnBounded);
    policyValues(0,values); CHECK(values[0] == 3.0f);
    /* Version 6 conserva 360; una red nueva no ve la misma roca a 250. */
    for(i=0;i<nnParameters;++i) nnWeights[i]=0.0f;
    nnBounded=1; aiShortSensors=0; strcpy(learning.magic,"NAVNN04"); learning.version=6UL;
    file=fopen("A:\\logs\\ai\\LONG.Q","wb"); CHECK(file!=NULL);
    if(file) { CHECK(writeNetwork(file)); fclose(file); }
    CHECK(!readNetwork("A:\\logs\\ai\\LONG.Q",8UL));
    CHECK(readNetwork("A:\\logs\\ai\\LONG.Q") && !aiShortSensors);
    quietAI(); placeRock(0.0f,250.0f,10.0f); CHECK(castRay(1)<360.0f);
    newNetworkLearning(1,4); CHECK(nnBounded && learning.version == 8UL);
    CHECK(aiShortSensors && castRay(1)==180.0f && rayKind[1]==-1);
    fprintf(report,"rango=[-1,+1] capas/pesos/sesgos; gradiente; formato antiguo OK\n");
}

/* Tres pasadas conservan todas las comprobaciones sin agotar el segmento de
   datos del compilador DOS al incluir los nuevos formularios del entrenador. */
int main() {
    int i, j, action, observed = 0;
    unsigned long savedRng, requested;
    float value, prediction, targetValue, lossPlus, lossMinus, numerical, originalWeight;
    float outputs[AI_ACTIONS];
    float inputs[NN_INPUTS];
    float tracedWeights[NN_MAX_PARAMS];
    NumericNeuron numeric;
    int seen[NN_MAX_LAYERS][NN_MAX_WIDTH];
    FILE *file;
    EpisodeResult a, b;
    report = fopen("A:\\logs\\AITEST.LOG","w");
    if (!report) return 1;
    mkdir("A:\\logs\\ai");
#ifndef TEST_NEURAL_ONLY
#ifndef TEST_TABLE_ONLY
    /* El formulario valida antes de escribir: cancelar no altera la cantidad. */
    requested = 42UL; strcpy(aiCountText,"");
    CHECK(setupAIKey(13,&requested) == 0 && requested == 42UL);
    CHECK(setupAIKey('x',&requested) == 0 && aiCountText[0] == 0);
    setupAIKey('2',&requested); setupAIKey('5',&requested); setupAIKey(8,&requested);
    CHECK(!strcmp(aiCountText,"2") && setupAIKey(13,&requested) == 1 && requested == 2UL);
    strcpy(aiCountText,"1000001"); CHECK(setupAIKey(13,&requested) == 0 && requested == 2UL);
    strcpy(aiCountText,"1000000"); CHECK(setupAIKey(13,&requested) == 1 && requested == 1000000UL);
    strcpy(aiCountText,"0"); CHECK(setupAIKey(13,&requested) == 1 && requested == 0UL);
    CHECK(setupAIKey(27,&requested) == -1 && requested == 0UL);
    strcpy(aiCountText,"100");
    aiNeural = 1; strcpy(aiHiddenText,"0");
    CHECK(setupAIKey(13,&requested) == 0);
    strcpy(aiHiddenText,"3"); strcpy(aiWidthText,"17"); CHECK(setupAIKey(13,&requested) == 0);
    strcpy(aiWidthText,"16"); CHECK(setupAIKey(13,&requested) == 1 && nnParameters == NN_MAX_PARAMS);
    /* Los prefijos BIOS de las flechas ahora llegan al editor de campos. */
    aiSetupField = 0; strcpy(aiCountText,"1000");
    setupAIKey(256+80,&requested); CHECK(aiSetupField == 1);
    setupAIKey(8,&requested); setupAIKey('2',&requested);
    CHECK(!strcmp(aiHiddenText,"2") && !strcmp(aiCountText,"1000"));
    setupAIKey(256+80,&requested); CHECK(aiSetupField == 2);
    setupAIKey(8,&requested); setupAIKey(8,&requested); setupAIKey('8',&requested);
    CHECK(!strcmp(aiWidthText,"8"));
    setupAIKey(256+72,&requested); CHECK(aiSetupField == 1);
    setupAIKey(256+15,&requested); CHECK(aiSetupField == 0);
    setupAIKey(256+72,&requested); CHECK(aiSetupField == 2);
    setupAIKey(9,&requested); CHECK(aiSetupField == 0);
    CHECK(setupAIKey(13,&requested) == 1 && requested == 1000UL && nnHidden == 2 && nnWidth == 8);
    aiSetupField = 0;
    newLearning();
    CHECK(initializeWorld());
    if (failures) { fclose(report); return 1; }
    quietAI(); CHECK(lives == 1 && observeState() == 0);
    placeRock(0.0f,100.0f,10.0f);
    CHECK(fabs(castRay(1)-90.0f) < 0.01f && castRay(0) == AI_RAY_RANGE);
    CHECK(rayBin(castRay(1)) == 1 && rayKind[1] == ROCK_RED);
    captureDecision(observeState(),3);
    ammunition = 0; bodies[0].position.x = 12.0f;
    CHECK(aiTrace.ammo == 3 && aiTrace.x == 0.0f && aiTrace.action == 3);
    CHECK(fabs(aiTrace.ray[1]-90.0f) < 0.01f && aiTrace.kind[1] == ROCK_RED);
    ammunition = 3; bodies[0].position.x = 0.0f;
    observed = observeState(); bodies[FIRST_ROCK].rockKind = ROCK_GREEN;
    CHECK(observeState() != observed && rayKind[1] == ROCK_GREEN);
    bodies[FIRST_ROCK].rockKind = ROCK_ARMORED;
    CHECK(observeState() != observed && rayKind[1] == ROCK_ARMORED);
    observed = observeState(); ammunition = 0;
    CHECK(observeState() == observed+1 && observeState() < AI_STATES);
    ammunition = 3;
    placeRock(0.0f,-40.0f,10.0f); CHECK(castRay(1) == AI_RAY_RANGE);
    placeRock(0.0f,0.0f,10.0f); CHECK(castRay(1) == 0.0f);
    placeRock(-22.0f,100.0f,5.0f); CHECK(castRay(0) < 110.0f && castRay(1) == AI_RAY_RANGE);
    bodies[FIRST_ROCK].active = 0;
    bodies[0].position.x = -SHIP_X_LIMIT; CHECK(observeState() == 6);
    bodies[0].position.x = SHIP_X_LIMIT; CHECK(observeState() == 12);
    bodies[0].position.x = 0.0f; bodies[0].position.z = SHIP_Z_MIN; CHECK(observeState() == 2);
    bodies[0].position.z = SHIP_Z_MAX; CHECK(observeState() == 4);
    for (action = 0; action < AI_ACTIONS; ++action) {
        applyAction(action); CHECK(held[57] == action%2);
        CHECK((held[75]+held[77]+held[72]+held[80]) == (action/2 != 0));
    }
    CHECK(epsilonFor(1000UL) < epsilonFor(0UL) && epsilonFor(1000000UL) > 0.05f);
    newLearning(); qValues[1][0] = 10.0f;
    updateQ(0,0,2.0f,1,0); CHECK(fabs(qValues[0][0]-1.7925f) < 0.0001f);
    CHECK(aiTrace.valid && aiTrace.observation == 0 && aiTrace.next == 1 && aiTrace.action == 0);
    CHECK(aiTrace.before == 0.0f && aiTrace.bestNext == 10.0f);
    CHECK(fabs(aiTrace.target-11.95f) < 0.0001f && fabs(aiTrace.after-1.7925f) < 0.0001f);
    CHECK(aiHistoryCount > 0 && aiTrace.values[0] == qValues[0][0]);
    updateQ(0,1,-5.0f,1,1); CHECK(fabs(qValues[0][1]+0.75f) < 0.0001f);
    CHECK(aiTrace.terminal && aiTrace.target == -5.0f && aiTrace.after == -0.75f);
    /* Los controles de inspeccion no actualizan Q. N autoriza una decision. */
    savedRng = tableChecksum(learning); aiVisual = 1; aiPaused = aiSingleStep = aiDashboard = aiFast = 0;
    handleAIKey('P'); CHECK(aiPaused && !aiSingleStep);
    handleAIKey('N'); CHECK(aiPaused && aiSingleStep);
    handleAIKey('P'); CHECK(!aiPaused && !aiSingleStep);
    handleAIKey('V'); handleAIKey('F'); CHECK(aiDashboard && aiFast);
    CHECK(tableChecksum(learning) == savedRng);
    aiSpeedIndex = AI_SPEED_MAX; aiSavedSpeed = 0;
    handleAIKey('F'); CHECK(aiSpeedIndex == 0 && !aiFast);
    handleAIKey('F'); CHECK(aiSpeedIndex == AI_SPEED_MAX && aiFast);
    aiSpeedIndex = 0; handleAIKey('L'); CHECK(aiSpeedIndex == 0);
    handleAIKey('R'); CHECK(aiSpeeds[aiSpeedIndex] == 2);
    handleAIKey('R'); CHECK(aiSpeeds[aiSpeedIndex] == 3);
    handleAIKey('F'); CHECK(aiFast && aiSpeedIndex == AI_SPEED_MAX);
    handleAIKey('F'); CHECK(!aiFast && aiSpeeds[aiSpeedIndex] == 3);
    for (i = 0; i < 20; ++i) handleAIKey('R'); CHECK(aiSpeedIndex == AI_SPEED_MAX);
    for (i = 0; i < 20; ++i) handleAIKey('L'); CHECK(aiSpeedIndex == 0);
    CHECK(decisionBudget(120UL,1) == 120UL && decisionBudget(120UL,5) == 24UL && decisionBudget(120UL,0) == 0UL);
    aiMeasuredSim = aiMeasuredWall = 0UL; measureSpeed(1000UL,500UL);
    CHECK(fabs(aiActualSpeed-2.0f) < 0.0001f);
    /* Ctrl+V limita solo la observacion y cerrar recupera MAX sin tocar Q. */
    aiSpeedIndex = AI_SPEED_MAX; handleAIKey(22);
    CHECK(aiLiveWanted && aiSpeedIndex == 1 && !aiFast);
    handleAIKey('R'); handleAIKey('F'); CHECK(aiSpeedIndex == 1);
    handleAIKey(22); CHECK(!aiLiveWanted && aiSpeedIndex == AI_SPEED_MAX && aiFast);
    aiSpeedIndex = 0; handleAIKey(22); CHECK(aiLiveWanted && aiSpeedIndex == 0);
    finishLiveView(); CHECK(!aiLiveWanted && aiSpeedIndex == 0);
    CHECK(tableChecksum(learning) == savedRng);
    aiVisual = aiDashboard = aiFast = 0;
#else
    newLearning(); CHECK(initializeWorld()); aiVisual = aiStop = aiPaused = 0;
#endif
#ifndef TEST_CONTROL_ONLY
    quietAI(); CHECK(fireBullet());
    CHECK(fabs(transitionReward(0L,0L,0UL,0L,0UL,0)-rewardShot) < 0.000001f);
    for (i = 0; i < 10; ++i) {
        for (j = 1; j < FIRST_ROCK; ++j) bodies[j].active = 0;
        /* Reponer en el arnes para aislar la regla de diez rocas por premio. */
        ammunition = AMMO_CAPACITY;
        placeRock(0.0f,46.0f,12.0f); CHECK(fireBullet());
        for (j = 0; j < 10 && bodies[FIRST_ROCK].active; ++j) updateGame(0.02f);
        CHECK(kills == i+1L && score == (i == 9 ? 100L : 0L));
    }
    value = transitionReward(9L,0L,shotsFired,dodges,ammoDepletions,0);
    CHECK(fabs(value-(rewardRock+rewardPoints)) < 0.000001f);
    placeRock(0.0f,0.0f,12.0f); updateGame(0.02f);
    CHECK(lives == 0 && state == ENTER_NAME);
    CHECK(fabs(transitionReward(kills,score,shotsFired,dodges,ammoDepletions,1)-rewardDeath) < 0.000001f);
    quietAI(); placeRock(70.0f,-30.0f,12.0f); updateGame(0.02f);
    CHECK(dodges == 0L); /* Pasar lejos no demuestra haber esquivado. */
    placeRock(0.0f,100.0f,12.0f); updateGame(0.02f);
    CHECK(bodies[FIRST_ROCK].threatenedShip);
    bodies[0].position.x = 70.0f; bodies[FIRST_ROCK].position.z = -30.0f; updateGame(0.02f);
    CHECK(dodges == 1L && fabs(transitionReward(0L,0L,0UL,0L,0UL,0)-rewardDodge) < 0.000001f);
    updateGame(0.02f); CHECK(transitionReward(kills,score,shotsFired,dodges,ammoDepletions,0) == 0.0f);
    /* Solo el ultimo disparo penaliza; esperar y disparar en vacio no repiten. */
    quietAI(); CHECK(fireBullet() && fireBullet());
    CHECK(ammunition == 1 && ammoDepletions == 0UL);
    CHECK(fireBullet() && ammunition == 0 && ammoDepletions == 1UL);
    CHECK(fabs(transitionReward(0L,0L,2UL,0L,0UL,0)-(rewardShot+rewardEmptyAmmo)) < 0.000001f);
    /* El castigo llega a la actualizacion Q, no solo a la funcion de premio. */
    qValues[0][1] = 0.0f;
    updateQ(0,1,transitionReward(0L,0L,2UL,0L,0UL,0),0,1);
    CHECK(aiTrace.target < -0.2498f && qValues[0][1] < -0.0374f);
    CHECK(!fireBullet()); updateGame(0.02f);
    CHECK(transitionReward(kills,score,shotsFired,dodges,1UL,0) == 0.0f);
    for (i = 0; i < 500; ++i) updateGame(0.02f);
    CHECK(ammunition == 3 && ammoDepletions == 1UL);
    CHECK(transitionReward(kills,score,shotsFired,dodges,1UL,0) == 0.0f);
    CHECK(fireBullet() && fireBullet() && fireBullet() && ammoDepletions == 2UL);
    /* El evento persiste si una verde recarga dentro de la misma decision. */
    quietAI(); ammunition = 1; placeRock(0.0f,46.0f,12.0f);
    bodies[FIRST_ROCK].rockKind = ROCK_GREEN; CHECK(fireBullet());
    for (i = 0; i < 10 && bodies[FIRST_ROCK].active; ++i) updateGame(0.02f);
    CHECK(ammunition == 3 && ammoDepletions == 1UL && kills == 1L);
    CHECK(fabs(transitionReward(0L,0L,0UL,0L,0UL,0)-
        (rewardShot+rewardRock+rewardEmptyAmmo)) < 0.000001f);
    /* Los cuadros copian la partida exacta; corrupcion no altera la escena. */
    savedRng = aiRng;
    CHECK(writeLiveFrame(1001UL,3,1,-0.2499f,epsilonFor(1000UL)));
    value = bodies[0].position.x; bodies[0].position.x = 77.0f;
    livePacket.serial = 0UL; CHECK(readLiveFrame());
    CHECK(bodies[0].position.x == value && livePacket.episode == 1001UL);
    CHECK(ammoDepletions == 1UL && livePacket.paused && livePacket.action == 3);
    CHECK(fabs(livePacket.epsilon-0.3833333f) < 0.00001f && aiRng == savedRng);
    file = fopen(liveFramePaths[livePacket.serial%2UL],"wb");
    CHECK(file != NULL); if (file) { fputs("incompleto",file); fclose(file); }
    bodies[0].position.x = 88.0f; livePacket.serial = 0UL;
    CHECK(!readLiveFrame() && bodies[0].position.x == 88.0f);
    fprintf(report,"agotamiento=%.4f objetivo=%.4f epsilon_1000=%.6f bytes_cuadro=%u\n",
        rewardEmptyAmmo,aiTrace.target,epsilonFor(1000UL),sizeof(LivePacket));
    /* Roundtrip exacto, copia anterior y recuperacion de principal corrupto. */
    newLearning(); learning.episodes = 7UL; aiRng = 987654321UL;
    qValues[23][4] = 3.25f; CHECK(saveLearning());
    learning.episodes = 8UL; qValues[23][4] = -0.875f; CHECK(saveLearning());
    newLearning(); CHECK(readCheckpoint(qPath) && learning.episodes == 8UL);
    CHECK(qValues[23][4] == -0.875f && aiRng == 987654321UL);
    CHECK(readCheckpoint(backupPath) && learning.episodes == 7UL && qValues[23][4] == 3.25f);
    /* La tabla anterior no representa los sensores/reglas nuevos. */
    file = fopen("A:\\logs\\ai\\OLD.Q","wb"); CHECK(file != NULL);
    if (file) {
        LearningHeader old = learning; strcpy(old.magic,"NAVIA01"); old.version = 1UL;
        fwrite(&old,sizeof(old),1,file); fclose(file);
    }
    CHECK(!readCheckpoint("A:\\logs\\ai\\OLD.Q"));
    file = fopen(qPath,"wb"); CHECK(file != NULL);
    if (file) { fputc(0,file); fclose(file); }
    CHECK(loadLearning(1) == 1 && learning.episodes == 7UL && fileExists(badPath));
    CHECK(saveLearning() && readCheckpoint(qPath));
    CHECK(acquireTraining()); CHECK(!acquireTraining()); CHECK(remove(lockPath) == 0);
    /* Evaluar es reproducible y no modifica tabla ni contadores aprendidos. */
    newLearning(); aiVisual = aiStop = aiPaused = 0; aiRng = 456UL;
    a = runEpisode(0,0,123U); savedRng = aiRng;
    CHECK(aiTrace.valid && aiTrace.before == aiTrace.after);
    aiRng = 456UL; b = runEpisode(0,0,123U);
    CHECK(a.rocks == b.rocks && a.points == b.points && a.seconds == b.seconds && aiRng == savedRng);
    CHECK(learning.decisions == 0UL && learning.episodes == 0UL);
    exploration = 0.8f; a = runEpisode(1,0,123U); CHECK(learning.decisions > 0UL);
    observed = 0;
    for (i = 0; i < AI_STATES; ++i) for (j = 0; j < AI_ACTIONS; ++j)
        if (qValues[i][j] != 0.0f) ++observed;
    CHECK(observed > 0);
#endif
#else
    newLearning(); CHECK(initializeWorld()); aiVisual = aiStop = aiPaused = 0;
#endif
#if !defined(TEST_TABLE_ONLY) && !defined(TEST_CONTROL_ONLY)
    /* Red real: todas las conexiones activas permiten contrastar el gradiente
       de una oculta contra diferencias finitas de la perdida cuadratica local. */
    newNetworkLearning(1,4); CHECK(nnParameters == 118);
    policyValues(AI_NEURAL_STATES-1,outputs);
    for (i = 0; i < AI_ACTIONS; ++i) CHECK(outputs[i] == 0.0f);
    CHECK(writeNetworkSelection() && !reloadArcadeAI());
    CHECK(!arcadeAiReady); /* No recurrir a una tabla vieja si falta la red elegida. */
    for (j = 0; j < AI_RAYS; ++j) {
        float dx, dz;
        quietAI(); rayDirection(j,&dx,&dz); placeRock(dx*80.0f,dz*80.0f,12.0f);
        networkInputs(observeState(),inputs); CHECK(inputs[j] == 1.0f);
    }
    CHECK(fabs(dangerPotential(108)-(-0.05f)) < 0.000001f);
    for (i = 0; i < nnParameters; ++i) nnWeights[i] = 0.02f;
    policyValues(AI_NEURAL_STATES-1,outputs); prediction = outputs[2]; targetValue = prediction+0.2f;
    originalWeight = nnWeights[0];
    nnWeights[0] = originalWeight+0.001f; policyValues(AI_NEURAL_STATES-1,outputs);
    lossPlus = 0.5f*(outputs[2]-targetValue)*(outputs[2]-targetValue);
    nnWeights[0] = originalWeight-0.001f; policyValues(AI_NEURAL_STATES-1,outputs);
    lossMinus = 0.5f*(outputs[2]-targetValue)*(outputs[2]-targetValue);
    numerical = (lossPlus-lossMinus)/0.002f; nnWeights[0] = originalWeight;
    networkFit(AI_NEURAL_STATES-1,2,targetValue);
    CHECK(fabs((originalWeight-nnWeights[0])/nnRate-numerical) < 0.0002f);
    policyValues(AI_NEURAL_STATES-1,outputs); CHECK(fabs(outputs[2]-targetValue) < fabs(prediction-targetValue));
    CHECK(nnLastMaxChange > 0.0f);
    networkInputs(AI_NEURAL_STATES-1,inputs);
    CHECK(inputs[0] == 1.0f && inputs[7] == 1.0f && inputs[10] == 1.0f && inputs[15] == 1.0f);
    /* Los sensores cubren laterales y espalda, incorporando el radio de la nave. */
    quietAI(); placeRock(0.0f,-80.0f,12.0f); observed = observeState();
    networkInputs(observed,inputs); CHECK(inputs[7] == 1.0f && inputs[1] == 0.0f);
    bodies[FIRST_ROCK].active = 0; observed = observeState();
    ammunition = 1; CHECK(observeState() != observed);
    ammunition = 0; networkInputs(observeState(),inputs); CHECK(inputs[15] == 0.0f);
    savedRng = aiRng; policyValues(23,outputs); value = outputs[2]; policyValues(23,outputs);
    CHECK(outputs[2] == value && aiRng == savedRng);
    learning.episodes = 10UL; CHECK(saveLearning());
    learning.episodes = 11UL; CHECK(saveLearning());
    nnWeights[0] = 7.0f; CHECK(readNetwork(netPath) && learning.episodes == 11UL);
    CHECK(nnWeights[0] != 7.0f && nnHidden == 1 && nnWidth == 4);
    CHECK(readNetwork(netBackup) && learning.episodes == 10UL);
    CHECK(loadSelectedNetwork() && learning.episodes == 11UL);
    file = fopen("A:\\logs\\ai\\SHORT.Q","wb");
    if (file) { fputc(0,file); fclose(file); }
    CHECK(!readNetwork("A:\\logs\\ai\\SHORT.Q"));
    aiReplayHead = aiReplayCount = 0; aiVisual = 0;
    a = runEpisode(1,0,123U); CHECK(nnUpdates > 0UL && learning.decisions > 0UL);
    /* La inferencia compartida decide por la salida neuronal, no por la tabla. */
    for (i = 0; i < nnParameters; ++i) nnWeights[i] = 0.0f;
    nnWeights[nnOffsets[nnHidden+1]+4*(nnWidth+1)+nnWidth] = 0.3f;
    CHECK(greedyAction(0) == 4 && greedyAction(503) == 4);
    quietAI(); arcadeAiControl = 0; applyAction(4);
    for (i = 0; i < AI_STEPS; ++i) updateGame(0.02f);
    value = bodies[0].position.x;
    quietAI(); arcadeAiReady = arcadeAiControl = 1;
    for (i = 0; i < AI_STEPS; ++i) updateGame(0.02f);
    CHECK(bodies[0].position.x == value && ammunition == 3);
    arcadeAiControl = 0;
    /* Seleccionar con online y valorar con target, no maximizar target. */
    for (i = 0; i < nnParameters; ++i) nnTarget[i] = 0.0f;
    nnTarget[nnOffsets[nnHidden+1]+4*(nnWidth+1)+nnWidth] = -0.3f;
    nnTarget[nnOffsets[nnHidden+1]+5*(nnWidth+1)+nnWidth] = 0.8f;
    CHECK(fabs(neuralTarget(0.0f,0,0)-nnNormalize(-0.3f*aiGamma)) < 0.00001f);
    CHECK(neuralTarget(-5.0f,0,1) == nnNormalize(-5.0f/NN_VALUE_SCALE));
    /* La normalizacion suave conserva gradiente para activaciones negativas. */
    for (i = 0; i < nnParameters; ++i) nnWeights[i] = 0.0f;
    nnWeights[nnOffsets[1]+NN_INPUTS] = -1.0f;
    nnWeights[nnOffsets[2]] = 1.0f;
    networkFit(0,0,1.0f);
    CHECK(nnWeights[nnOffsets[1]+NN_INPUTS] > -1.0f);
    fprintf(report,"red=%dx%d parametros=%u gradiente=%.6f actualizaciones=%lu\n",
        nnHidden,nnWidth,nnParameters,numerical,nnUpdates);
    /* Muestrear trazas no debe cambiar RNG, replay, objetivo ni aprendizaje. */
    aiRng = 123UL; newNetworkLearning(1,4); aiReplayHead = aiReplayCount = 0;
    aiCollectTrace = 1;
    for (i = 0; i < 30; ++i) updateQ(i,i%AI_ACTIONS,-0.2499f,i+1,i == 29);
    for (i = 0; i < nnParameters; ++i) tracedWeights[i] = nnWeights[i];
    savedRng = aiRng; requested = nnUpdates;
    aiRng = 123UL; newNetworkLearning(1,4); aiReplayHead = aiReplayCount = 0;
    aiCollectTrace = 0;
    for (i = 0; i < 30; ++i) updateQ(i,i%AI_ACTIONS,-0.2499f,i+1,i == 29);
    CHECK(aiRng == savedRng && nnUpdates == requested && requested > 100UL);
    for (i = 0; i < nnParameters; ++i) CHECK(nnWeights[i] == tracedWeights[i]);
    aiCollectTrace = 1;
    newNetworkLearning(3,16); CHECK(nnParameters == NN_MAX_PARAMS);
    networkFit(503,9,0.5f); policyValues(503,outputs);
    for (i = 0; i < AI_ACTIONS; ++i) CHECK(outputs[i] >= -1.0f && outputs[i] <= 1.0f);
    CHECK(saveLearning() && readNetwork(netPath) && nnHidden == 3 && nnWidth == 16);
    /* Una red maxima tiene 70 filas: cada entrada/oculta/salida aparece una
       vez, incluido el ultimo sesgo de salida en la tercera pagina. */
    CHECK(numericNeuronCount() == 74 && numericPageCount() == 4);
    nnWeights[nnOffsets[1]+nnSizes[0]] = 0.125f;
    nnWeights[nnOffsets[4]+9*(nnSizes[3]+1)+nnSizes[3]] = -0.25f;
    networkForward(nnWeights,503,nnActivation); savedRng = aiRng;
    memset(seen,0,sizeof(seen));
    for (i = 0; i < numericNeuronCount(); ++i) {
        CHECK(numericNeuronRow(i,&numeric));
        CHECK(!seen[numeric.layer][numeric.index]); seen[numeric.layer][numeric.index] = 1;
        CHECK(numeric.value == nnActivation[numeric.layer][numeric.index]);
    }
    CHECK(numericNeuronRow(16,&numeric) && numeric.layer == 1 && numeric.index == 0 && numeric.bias == 0.125f);
    CHECK(numericNeuronRow(73,&numeric) && numeric.layer == 4 && numeric.index == 9 && numeric.bias == -0.25f);
    CHECK(numericNeuronRow(0,&numeric) && numeric.layer == 0 && numeric.bias == 0.0f);
    CHECK(!numericNeuronRow(-1,&numeric) && !numericNeuronRow(74,&numeric));
    CHECK(aiRng == savedRng);
    aiVisual = 1; aiDashboard = 1;
    handleAIKey('V'); CHECK(aiDashboard == 2);
    handleAIKey('V'); CHECK(aiDashboard == 3);
    aiNumericPage = 0; handleAIKey(256+73); CHECK(aiNumericPage == 0);
    handleAIKey(256+81); CHECK(aiNumericPage == 1);
    handleAIKey(256+79); CHECK(aiNumericPage == 3);
    handleAIKey(256+80); CHECK(aiNumericPage == 3);
    handleAIKey(256+72); CHECK(aiNumericPage == 2);
    handleAIKey(256+71); CHECK(aiNumericPage == 0);
    handleAIKey('V'); CHECK(aiDashboard == 1);
    aiVisual = 0;
    checkBoundedNetwork(); checkCurriculum();
#endif
    fprintf(report,"estados=%d acciones=%d bytes_q=%u valores_modificados=%d\n",
            AI_STATES,AI_ACTIONS,(unsigned int)sizeof(qValues),observed);
    fprintf(report,"failures=%d\n",failures); fclose(report);
    return failures ? 1 : 0;
}
