#include "PPOLY.H"
/* Compactar literales y expresiones para las tablas limitadas de Turbo C 3.0.
   El runtime P/v14 se entrena en Python; este ejecutable conserva L/v11. */
#pragma option -O
#pragma option -Z
#pragma option -d
/* El lanzador Windows recupera bloqueos antiguos antes de abrir DOSBox. */
#define VSBOX_TRAINING_LOCK 1
/* El lanzador usa Python sin BGI; --legacy elige expresamente esta interfaz DOS. */
#define VSBOX_NATIVE_TRAINING 1
/* Codigo far y datos near: los paneles y el curriculum superan 64 KiB de codigo. */
#define VSBOX_MEDIUM_MODEL 1
/* El runtime DOS historico no incorpora la segunda red: evita superar 64 KiB. */
#define NAVIA_LEGACY 1
/* Misma fisica y modelos; estas reglas solo afectan a este ejecutable. */
#define ARCADE_START_LIVES 1
#define ARCADE_ROCKS_PER_AWARD 10
/* Aplicar las tandas tambien a las reapariciones, sin cambiar el juego normal. */
static void aiCurriculumRock(int id);
#define ARCADE_ROCK_SPAWNED(id) aiCurriculumRock(id)
#define main arcadeHumanEntry
#include "ARCADE.CPP"
#undef main
/* Turbo C limita cada segmento de codigo a 64 KiB. Mantener el entrenador
   en otro segmento far conserva el renderer y evita recortar funciones. */
#pragma codeseg NAVIA_TRAIN
#include "NAVPOL.H"
#include <fcntl.h>
#include <io.h>
#include <sys/stat.h>

#define AI_EPISODE_STEPS 3000
#define AI_SAVE_EVERY 25UL
#define AI_HISTORY 60

static const float aiAlpha = 0.15f, aiGamma = 0.995f;
static const float rewardShot = 0.0001f, rewardRock = 0.02f;
static const float rewardPoints = 2.0f, rewardDeath = -5.0f;
static const float rewardDodge = 0.05f;
static const float rewardEmptyAmmo = -0.25f;
static const float rewardWaste = -0.02f;
static const char tempPath[] = "A:\\logs\\ai\\NAVIA.TMP";
static const char badPath[] = "A:\\logs\\ai\\NAVIA.BAD";
static const char logPath[] = "A:\\logs\\ai\\NAVIA.LOG";
static const char stopPath[] = "A:\\logs\\ai\\STOP.AI";
static const char lockPath[] = "A:\\logs\\ai\\NAVIA.LCK";

struct EpisodeResult {
    long rocks, points, avoided;
    unsigned long shots;
    float reward, seconds;
    int dead, interrupted;
};
static float episodeReward, exploration;
static unsigned long displayEpisode;
static int aiStop, aiPaused, aiFast, aiVisual, aiAction, aiLearning = 1;
static int aiDashboard, aiSingleStep;
static unsigned long aiBatchLimit, aiBatchDone, aiLastFrame;
static char aiCountText[9] = "100", aiSetupNotice[80];
static char aiHiddenText[4] = "2", aiWidthText[4] = "12";
static int aiSetupField, aiSpeedIndex, aiSavedSpeed, aiSelectedLayer = 1, aiSelectedNeuron, aiSelectedWeight;
static int aiNumericPage;
static int aiSessionSlot, aiActor, aiParallelError;
static unsigned long aiSessionToken;
/* Los actores gestionados quedan ligados a un aprendiz concreto. */
static unsigned long aiExpectedCoordinator;
static int aiStartFresh;
static char aiSessionDir[64] = "A:\\logs\\ai";
static int aiLiveWanted, aiLiveActive, aiLiveSavedSpeed, aiCollectTrace = 1;
static unsigned long aiLiveRequestedAt, aiLivePollAt, aiLiveFrameAt;
/* Progreso relativo al modelo cargado: conserva pesos antiguos y formato Q. */
#define AI_CURRICULUM_STEPS 4096UL
struct CurriculumHeader { char magic[8]; unsigned long base, seed, checksum; };
static CurriculumHeader aiCurriculum;
static int aiCurriculumEnabled, aiCurriculumActive, aiCurriculumStage;
static char aiCurriculumPath[64], aiCurriculumTemp[64], aiCurriculumBackup[64];
static const char *aiCurriculumNames[] = {"VACIO","AMARILLOS","ROJOS","INDESTRUCTIBLES","MIXTO"};

static int curriculumPhase() {
    if (learning.decisions < aiCurriculum.base) return 0; /* Copia anterior durante una rotacion. */
    unsigned long phase = (learning.decisions-aiCurriculum.base)/AI_CURRICULUM_STEPS;
    return phase < 4UL ? (int)phase : 4;
}

static void aiCurriculumRock(int id) {
    Body *rock = &bodies[id];
    if (!aiCurriculumActive || aiCurriculumStage == 4) return;
    if (!aiCurriculumStage) { rock->active = 0; rock->respawn = 9999.0f; }
    else rock->rockKind = aiCurriculumStage == 1 ? ROCK_GREEN :
        (aiCurriculumStage == 2 ? ROCK_RED : ROCK_ARMORED);
}
#define AI_NUMERIC_ROWS 24
struct NumericNeuron { int layer, index; float value, bias; };

static int numericNeuronCount() { return aiNeural ? nnSizes[0]+nnHidden*nnWidth+nnSizes[nnHidden+1] : 0; }
static int numericPageCount() {
    int count = numericNeuronCount();
    return count ? (count+AI_NUMERIC_ROWS-1)/AI_NUMERIC_ROWS : 1;
}

/* Consultar valores del ultimo forward, sin ajustar parametros ni consumir RNG.
   La capa de entrada no tiene sesgo; su cero auxiliar no se presenta como uno. */
static int numericNeuronRow(int row, NumericNeuron *entry) {
    int layer, base;
    if (row < 0 || row >= numericNeuronCount()) return 0;
    for (layer = 0; layer <= nnHidden+1; ++layer) {
        if (row < nnSizes[layer]) {
            entry->layer = layer; entry->index = row;
            entry->value = aiKeyMode ? keyActivation[layer][row] : nnActivation[layer][row];
            base = layer ? nnOffsets[layer]+row*(nnSizes[layer-1]+1)+nnSizes[layer-1] : 0;
            entry->bias = layer ? nnWeights[base] : 0.0f;
            return 1;
        }
        row -= nnSizes[layer];
    }
    return 0;
}
static const int aiSpeeds[] = {1,2,3,4,5,6,8,10,12,16,20,0};
#define AI_SPEED_MAX 11
static float aiActualSpeed;
static unsigned long aiMeasuredSim, aiMeasuredWall;

static unsigned long aiFrameInterval() { return aiSpeedIndex == AI_SPEED_MAX ? 500UL : 100UL; }

static void finishLiveView() {
    if (aiLiveWanted) aiSpeedIndex = aiLiveSavedSpeed;
    aiLiveWanted = aiLiveActive = 0;
    aiFast = aiSpeedIndex == AI_SPEED_MAX;
    aiActualSpeed = 0.0f; aiMeasuredSim = aiMeasuredWall = 0UL;
}

static void requestLiveView() {
    FILE *file = fopen(liveRequestPath,"w");
    int ok;
    if (!file) return;
    ok = fprintf(file,aiLiveWanted ? "close\n" : "open\n") > 0;
    if (fclose(file) != 0) ok = 0;
    if (!ok) return;
    if (aiLiveWanted) { finishLiveView(); return; }
    aiLiveSavedSpeed = aiSpeedIndex; aiLiveWanted = 1;
    if (aiSpeedIndex > 1) aiSpeedIndex = 1; /* Maximo 2x mientras observa. */
    aiFast = 0; aiLiveRequestedAt = gameMillis();
    aiActualSpeed = 0.0f; aiMeasuredSim = aiMeasuredWall = 0UL;
    aiLivePollAt = aiLiveFrameAt = 0UL;
}

/* Sin observador no se serializa la escena. El host retira LIVE.ON al cerrar. */
static void serviceLiveView() {
    unsigned long now;
    if (!aiLiveWanted) return;
    now = gameMillis();
    if (now-aiLivePollAt >= 250UL) {
        aiLivePollAt = now;
        if (fileExists(liveOnPath)) aiLiveActive = 1;
        else if (aiLiveActive || now-aiLiveRequestedAt > 8000UL) {
            finishLiveView(); return;
        }
    }
    if (aiLiveActive && now-aiLiveFrameAt >= 40UL) {
        writeLiveFrame(displayEpisode,aiAction,aiPaused,episodeReward,exploration,aiSectorSensors);
        aiLiveFrameAt = now;
    }
}

static unsigned long decisionBudget(unsigned long simulated, int speed) {
    return speed ? simulated/(unsigned long)speed : 0UL;
}

static void measureSpeed(unsigned long simulated, unsigned long elapsed) {
    aiMeasuredSim += simulated; aiMeasuredWall += elapsed;
    if (aiMeasuredWall >= 500UL) {
        aiActualSpeed = (float)aiMeasuredSim/aiMeasuredWall;
        aiMeasuredSim = aiMeasuredWall = 0UL;
    }
}

static void speedText(char *text) {
    if (aiSpeeds[aiSpeedIndex]) sprintf(text,"OBJ %dx REAL %.2fx",aiSpeeds[aiSpeedIndex],aiActualSpeed);
    else sprintf(text,"OBJ MAX REAL %.2fx",aiActualSpeed);
}

/* Una muestra real por decision de la tabla o la red Q. Las entradas se
   congelan antes de aplicar la accion y consultar los parametros aprendidos. */
struct DecisionTrace {
    int valid, observation, next, action, terminal, ammo, kind[3];
    float ray[3], x, z, before, after, bestNext, target, reward;
    float values[AI_ACTIONS];
};
static DecisionTrace aiTrace;
/* Fuera de DGROUP: reservar heap cercano para el controlador grafico BGI. */
static float far aiDeltaHistory[AI_HISTORY];
static int aiHistoryHead, aiHistoryCount;
struct Experience { int state, action, next, terminal; float reward; };
static Experience far aiReplay[128];
static int aiReplayHead, aiReplayCount;
static KeyExperience far keyReplay[64];
static int keyReplayHead, keyReplayCount, keyAmmoPending, keyAmmoFired;
static float keyAmmoClock, keyTraceInput[KEY_INPUTS];

static const char *modelPath() { return aiNeural ? netPath : qPath; }
static const char *modelBackup() { return aiNeural ? netBackup : backupPath; }
static const char *modelTemp() { return aiNeural ? netTemp : tempPath; }
static const char *modelBad() { return aiNeural ? netBad : badPath; }
static const char *modelLog() { return aiNeural ? netLog : logPath; }

static int readTrainingModel(const char *path) {
    NeuralHeader header;
    FILE *file;
    int ok;
    if (!aiNeural) return readCheckpoint(path);
    file = fopen(path,"rb"); if (!file) return 0;
    ok = fread(&header,sizeof(header),1,file) == 1; fclose(file);
    if (!ok || header.hidden != nnHidden || header.width != nnWidth) return 0;
    if (aiKeyMode && header.progress.version != (aiSectorSensors ? 11UL : 10UL)) return 0;
    if (aiKeyMode) return readKeyNetwork(path);
    /* Un archivo con nombre C no puede reanudar pesos de sensores B/S. */
    return readNetwork(path,aiShortSensors ? 8UL : (nnBounded ? 6UL : 4UL));
}

static float neuralBootstrap;
static float neuralTarget(float reward, int next, int terminal) {
    float best;
    int i, action = 0;
    /* Double DQN: seleccionar con la red actual y valorar con la objetivo.
       Evita tomar siempre el maximo optimista de una misma red. */
    networkForward(nnWeights,next,nnScratch);
    for (i = 1; i < AI_ACTIONS; ++i)
        if (nnScratch[nnHidden+1][i] > nnScratch[nnHidden+1][action]) action = i;
    networkForward(nnTarget,next,nnScratch); best = nnScratch[nnHidden+1][action]; neuralBootstrap = best;
    if (nnBounded) return nnNormalize(reward/NN_VALUE_SCALE+(terminal ? 0.0f : aiGamma*nnRestore(best)));
    return clamp(reward+(terminal ? 0.0f : aiGamma*best),-20.0f,20.0f);
}

static void captureDecision(int observation, int action) {
    int i;
    aiTrace.observation = observation; aiTrace.action = action;
    aiTrace.x = bodies[0].position.x; aiTrace.z = bodies[0].position.z;
    aiTrace.ammo = ammunition;
    if (aiKeyMode) memcpy(keyTraceInput,keyInput,sizeof(keyTraceInput));
    for (i = 0; i < 3; ++i) { aiTrace.ray[i] = rayDistance[i]; aiTrace.kind[i] = rayKind[i]; }
}

static float epsilonFor(unsigned long episodes) {
    return 0.05f+0.75f/(1.0f+(float)episodes/800.0f);
}

static float transitionReward(long oldKills, long oldScore, unsigned long oldShots,
                              long oldDodges, unsigned long oldDepletions, int dead) {
    return (shotsFired-oldShots)*rewardShot+(kills-oldKills)*rewardRock+
        ((score-oldScore)/100L)*rewardPoints+(dodges-oldDodges)*rewardDodge+
        (aiKeyMode ? 0.0f : (ammoDepletions-oldDepletions)*rewardEmptyAmmo)+
        (dead ? rewardDeath : 0.0f);
}

/* Potencial negativo: la diferencia descontada informa sobre peligro cercano
   sin recompensar indefinidamente quedarse quieto o mover por mover. */
static float dangerPotential(int observation) {
    unsigned int mask = (unsigned int)observation/108U;
    int count = 0;
    if (!aiNeural || aiKeyMode) return 0.0f;
    while (mask) { count += mask & 1U; mask >>= 1; }
    return -0.05f*count;
}

static int shotOpportunity() {
    int i;
    Body *ship = &bodies[0], *rock;
    for (i = FIRST_ROCK; i < BODY_COUNT; ++i) {
        rock = &bodies[i];
        if (rock->active && rock->rockKind != ROCK_ARMORED &&
            rock->position.z > ship->position.z+19.0f && rock->position.z-ship->position.z < 650.0f &&
            fabs(rock->position.x-ship->position.x) <= rock->radius+2.5f) return 1;
    }
    return 0;
}

static void updateQ(int observation, int action, float reward, int next, int terminal) {
    int i;
    float values[AI_ACTIONS], best, target, maxChange = 0.0f;
    Experience far *sample;
    if (aiNeural) {
        /* El objetivo ya hace el forward de la red objetivo: no repetirlo. */
        target = neuralTarget(reward,next,terminal);
        best = neuralBootstrap;
    } else {
        policyValues(next,values); best = values[0];
        for (i = 1; i < AI_ACTIONS; ++i) if (values[i] > best) best = values[i];
        target = reward+(terminal ? 0.0f : aiGamma*best);
    }
    if (aiCollectTrace) {
        aiTrace.valid = 1; aiTrace.observation = observation; aiTrace.next = next;
        aiTrace.action = action; aiTrace.terminal = terminal;
        aiTrace.reward = aiNeural && nnBounded ? nnNormalize(reward/NN_VALUE_SCALE) : reward;
        policyValues(observation,values); aiTrace.before = values[action];
        aiTrace.bestNext = best; aiTrace.target = target;
    }
    if (aiNeural) {
        if (aiCollectTrace) _fmemcpy(nnPrevious,nnWeights,nnParameters*sizeof(float));
        networkFit(observation,action,target); maxChange = nnLastMaxChange;
        sample = &aiReplay[aiReplayHead];
        sample->state = observation; sample->action = action; sample->reward = reward;
        sample->next = next; sample->terminal = terminal;
        aiReplayHead = (aiReplayHead+1)%128;
        if (aiReplayCount < 128) ++aiReplayCount;
        if (aiReplayCount >= 4) for (i = 0; i < 3; ++i) {
            sample = &aiReplay[(aiRandom()>>8)%aiReplayCount];
            networkFit(sample->state,sample->action,neuralTarget(sample->reward,sample->next,sample->terminal));
            if (nnLastMaxChange > maxChange) maxChange = nnLastMaxChange;
        }
        nnLastMaxChange = maxChange;
    } else qValues[observation][action] += aiAlpha*(target-qValues[observation][action]);
    if (aiCollectTrace) {
        policyValues(observation,aiTrace.values); aiTrace.after = aiTrace.values[action];
        aiDeltaHistory[aiHistoryHead] = aiTrace.after-aiTrace.before;
        aiHistoryHead = (aiHistoryHead+1)%AI_HISTORY;
        if (aiHistoryCount < AI_HISTORY) ++aiHistoryCount;
    }
}

/* La ventana de municion se cancela solo al recuperar las tres balas.
   El coste de pared usa tiempo simulado, nunca velocidad de Windows/DOSBox. */
static float keyFeedback(float dt, unsigned int mask) {
    float reward = 0.0f;
    if (ammunition == AMMO_CAPACITY) keyAmmoPending = keyAmmoFired = 0;
    else {
        if (!keyAmmoPending && ammunition == 0) { keyAmmoPending = 1; keyAmmoClock = 0.0f; }
        if (keyAmmoPending && !keyAmmoFired) {
            keyAmmoClock += dt;
            if (keyAmmoClock >= 1.99999f) { reward += rewardEmptyAmmo; keyAmmoFired = 1; }
        }
    }
    if (aiSectorSensors) {
        /* Solo la direccion neta bloqueada; A+D y W+S se cancelan. */
        if (((mask & 10) == 2 && bodies[0].position.x <= -SHIP_X_LIMIT+0.01f) ||
            ((mask & 10) == 8 && bodies[0].position.x >= SHIP_X_LIMIT-0.01f) ||
            ((mask & 5) == 1 && bodies[0].position.z >= SHIP_Z_MAX-0.01f) ||
            ((mask & 5) == 4 && bodies[0].position.z <= SHIP_Z_MIN+0.01f)) reward -= 0.10f*dt;
    } else if (((mask & 2) && bodies[0].position.x <= -SHIP_X_LIMIT+0.01f) ||
        ((mask & 8) && bodies[0].position.x >= SHIP_X_LIMIT-0.01f) ||
        ((mask & 1) && bodies[0].position.z >= SHIP_Z_MAX-0.01f) ||
        ((mask & 4) && bodies[0].position.z <= SHIP_Z_MIN+0.01f)) reward -= 0.02f*dt;
    return reward;
}

/* Premiar solo curacion efectiva; perder y recuperar la misma vida cuesta -1. */
static float sectorEventsReward(unsigned long oldHits, unsigned long oldGains) {
    return aiSectorSensors ? -2.0f*(shipHits-oldHits)+1.0f*(lifeGains-oldGains) : 0.0f;
}

static void updateKeyQ(const float *input, unsigned int mask, float reward, const float *future, int terminal) {
    KeyExperience sample;
    int i; float before, target, value, maxChange, bootstrap;
    if (aiCollectTrace) _fmemcpy(nnPrevious,nnWeights,nnParameters*sizeof(float));
    keyFit(input,mask,reward,future,terminal); before = keyBefore; target = keyTarget;
    bootstrap = keyBootstrapValue; maxChange = nnLastMaxChange;
    memcpy(sample.input,input,sizeof(sample.input)); memcpy(sample.future,future,sizeof(sample.future));
    sample.mask = mask; sample.reward = reward; sample.terminal = terminal;
    keyReplay[keyReplayHead] = sample; keyReplayHead = (keyReplayHead+1)%64;
    if (keyReplayCount < 64) ++keyReplayCount;
    if (keyReplayCount >= 4) for (i = 0; i < 3; ++i) {
        sample = keyReplay[(aiRandom()>>8)%keyReplayCount];
        keyFit(sample.input,sample.mask,sample.reward,sample.future,sample.terminal);
        if (nnLastMaxChange > maxChange) maxChange = nnLastMaxChange;
    }
    nnLastMaxChange = maxChange;
    if (aiCollectTrace) {
        value = keyForward(nnWeights,input,keyActivation);
        aiTrace.valid = 1; aiTrace.action = mask; aiTrace.terminal = terminal;
        aiTrace.reward = nnNormalize(reward/NN_VALUE_SCALE); aiTrace.before = before;
        aiTrace.target = target; aiTrace.after = keyQ(value,keyActivation,mask);
        aiTrace.bestNext = bootstrap;
        for (i = 0; i < KEY_OUTPUTS; ++i) aiTrace.values[i] = keyActivation[nnHidden+1][i];
        aiDeltaHistory[aiHistoryHead] = aiTrace.after-before; aiHistoryHead = (aiHistoryHead+1)%AI_HISTORY;
        if (aiHistoryCount < AI_HISTORY) ++aiHistoryCount;
    }
}

/* Si falta o falla el principal, se verifica la copia antes de recuperarla.
   Evaluar nunca renombra datos; entrenar conserva el principal corrupto como BAD. */
static int loadLearning(int training) {
    int primaryExists = fileExists(modelPath()), backupExists = fileExists(modelBackup());
    if (primaryExists && readTrainingModel(modelPath())) return 1;
    if (backupExists && readTrainingModel(modelBackup())) {
        if (training && primaryExists) {
            if (fileExists(modelBad()) && remove(modelBad()) != 0) return -1;
            if (rename(modelPath(),modelBad()) != 0) return -1;
        }
        printf("Recuperada copia anterior del entrenamiento.\n"); return 1;
    }
    if (primaryExists || backupExists) return -1;
    if (aiKeyMode) newKeyLearning(nnHidden,nnWidth,aiSectorSensors);
    else if (aiNeural) newNetworkLearning(nnHidden,nnWidth); else newLearning();
    return 0;
}

/* DOSBox en Windows no puede reemplazar archivos mientras otro lector los abre.
   Reintentar sin cambiar el orden transaccional ni ocultar errores persistentes. */
static int trainingRemove(const char *path) {
    int attempt;
    for (attempt = 0; attempt < 100; ++attempt) {
        if (remove(path) == 0) return 0;
        delay(10);
    }
    return -1;
}

static int trainingRename(const char *source, const char *destination) {
    int attempt;
    for (attempt = 0; attempt < 100; ++attempt) {
        if (rename(source,destination) == 0) return 0;
        delay(10);
    }
    return -1;
}

/* Un fichero lateral evita reinterpretar pesos o cambiar los protocolos Q.
   El contador del modelo es la fuente de progreso; no se guarda por separado. */
static int loadCurriculum(int loaded) {
    FILE *file;
    char *extension;
    int ok;
    strcpy(aiCurriculumPath,modelPath());
    extension = strrchr(aiCurriculumPath,'.');
    if (!extension) return 0;
    strcpy(extension,".CUR");
    strcpy(aiCurriculumTemp,aiCurriculumPath); strcpy(strrchr(aiCurriculumTemp,'.'),".CUT");
    strcpy(aiCurriculumBackup,aiCurriculumPath); strcpy(strrchr(aiCurriculumBackup,'.'),".CUB");
    memset(&aiCurriculum,0,sizeof(aiCurriculum)); memcpy(aiCurriculum.magic,"NCUR0001",8);
    aiCurriculum.base = learning.decisions;
    /* L empieza directamente en mezcla; sus decisiones no consumen tandas. */
    aiCurriculumEnabled = !aiSectorSensors;
    if (aiSectorSensors) return 1;
    if (loaded && (fileExists(aiCurriculumPath) || fileExists(aiCurriculumBackup))) {
        file = fopen(fileExists(aiCurriculumPath) ? aiCurriculumPath : aiCurriculumBackup,"rb");
        if (!file) return 0;
        ok = fread(&aiCurriculum,sizeof(aiCurriculum),1,file) == 1;
        ok = ok && fgetc(file) == EOF && !ferror(file); fclose(file);
        if (!ok || memcmp(aiCurriculum.magic,"NCUR0001",8) || aiCurriculum.checksum !=
            hashBytes(2166136261UL,&aiCurriculum,sizeof(aiCurriculum)-sizeof(unsigned long))) return 0;
        /* Recuperar una copia antigua del modelo puede retroceder el contador. */
        if (aiCurriculum.base > learning.decisions) {
            aiCurriculum.base = learning.decisions; aiCurriculum.seed = 0UL;
        }
    }
    aiCurriculumEnabled = 1; return 1;
}

static int saveCurriculum() {
    FILE *file;
    int ok, previous;
    if (!aiCurriculumEnabled) return 1;
    aiCurriculum.checksum = hashBytes(2166136261UL,&aiCurriculum,sizeof(aiCurriculum)-sizeof(unsigned long));
    file = fopen(aiCurriculumTemp,"wb"); if (!file) return 0;
    ok = fwrite(&aiCurriculum,sizeof(aiCurriculum),1,file) == 1;
    if (fclose(file) != 0) ok = 0;
    if (!ok) return 0;
    previous = fileExists(aiCurriculumPath);
    if (previous) {
        if (fileExists(aiCurriculumBackup) && trainingRemove(aiCurriculumBackup) != 0) return 0;
        if (trainingRename(aiCurriculumPath,aiCurriculumBackup) != 0) return 0;
    }
    if (trainingRename(aiCurriculumTemp,aiCurriculumPath) == 0) return 1;
    if (previous) trainingRename(aiCurriculumBackup,aiCurriculumPath);
    return 0;
}

static int saveLearning() {
    FILE *file;
    int ok, hadPrimary, i;
    float row[AI_ACTIONS];
    learning.rng = aiRng;
    if (!aiNeural) learning.checksum = tableChecksum(learning);
    file = fopen(modelTemp(),"wb"); if (!file) return 0;
    ok = aiNeural ? writeNetwork(file) : fwrite(&learning,sizeof(learning),1,file) == 1;
    for (i = 0; !aiNeural && ok && i < AI_STATES; ++i) {
        _fmemcpy(row,qValues[i],sizeof(row));
        ok = fwrite(row,sizeof(row),1,file) == 1;
    }
    if (fflush(file) != 0) ok = 0;
    if (fclose(file) != 0) ok = 0;
    if (!ok) return 0;
    hadPrimary = fileExists(modelPath());
    if (hadPrimary) {
        if (fileExists(modelBackup()) && trainingRemove(modelBackup()) != 0) return 0;
        if (trainingRename(modelPath(),modelBackup()) != 0) return 0;
    }
    if (trainingRename(modelTemp(),modelPath()) == 0) {
        for (i = 0; i < 100; ++i) {
            if (writeNetworkSelection()) return saveCurriculum();
            delay(10);
        }
        return 0;
    }
    if (hadPrimary) trainingRename(modelBackup(),modelPath());
    return 0;
}

static int acquireTraining() {
    int handle = open(lockPath,O_WRONLY|O_CREAT|O_EXCL|O_BINARY,S_IREAD|S_IWRITE);
    unsigned long owner[2];
    if (handle < 0) return 0;
    /* El supervisor libera solo el bloqueo de su propia sesion si DOSBox cae. */
    owner[0] = (unsigned long)aiSessionSlot; owner[1] = aiSessionToken;
    if (write(handle,"NAVLOCK1",8) != 8 || write(handle,owner,sizeof(owner)) != sizeof(owner)) {
        close(handle); remove(lockPath); return 0;
    }
    close(handle); return 1;
}

static int logEpisode(const EpisodeResult *result) {
    FILE *file = fopen(modelLog(),"a");
    int ok;
    if (!file) return 0;
    ok = fprintf(file,"%lu,%ld,%ld,%lu,%.6f,%.2f,%d,%.5f,%lu,%ld,%d\n",learning.episodes,
        result->rocks,result->points,result->shots,result->reward,result->seconds,
        result->dead,exploration,learning.decisions,result->avoided,ammunition) > 0;
    if (fclose(file) != 0) ok = 0;
    return ok;
}

static void pollAIKeys();
static void drawAIFrame();
static void showAIMessage(const char *title, const char *message);
/* Protocolo acotado actor/aprendiz y confirmacion persistente de cada lote. */
#include "NAVPAR.H"

static void presentAIPage() {
    waitRetrace(); setvisualpage(page); waitRetrace(); page = 1-page;
}

/* Edicion limitada a siete digitos: comprobar la cantidad antes de tomar
   el bloqueo o abrir archivos de entrenamiento para escribir. */
static int setupAIKey(int key, unsigned long *limit) {
    char *field = aiSetupField == 0 ? aiCountText : (aiSetupField == 1 ? aiHiddenText : aiWidthText);
    unsigned int length = strlen(field);
    char *end;
    unsigned long value;
    if (key == 27) return -1;
    aiSetupNotice[0] = 0;
    if (key == 9) { aiSetupField = aiNeural ? (aiSetupField+1)%3 : 0; return 0; }
    if (key == 256+80) { aiSetupField = aiNeural ? (aiSetupField+1)%3 : 0; return 0; }
    if (key == 256+72 || key == 256+15) {
        aiSetupField = aiNeural ? (aiSetupField+2)%3 : 0; return 0;
    }
    if ((key == 'm' || key == 'M') && !aiKeyMode) { aiNeural = !aiNeural; aiSetupField = 0; return 0; }
    if (key == 8 && length) field[length-1] = 0;
    else if (key >= '0' && key <= '9' && length < (aiSetupField ? 2 : 7)) {
        field[length] = (char)key; field[length+1] = 0;
    } else if (key == 13) {
        value = strtoul(aiCountText,&end,10);
        if (!aiCountText[0] || *end || value > 1000000UL) {
            strcpy(aiSetupNotice,"Escribe un numero entre 0 y 1000000."); return 0;
        }
        if (aiNeural && (!aiHiddenText[0] || !aiWidthText[0] ||
            !networkShape(atoi(aiHiddenText),atoi(aiWidthText)))) {
            strcpy(aiSetupNotice,"Capas: 1..3 / neuronas por capa: 4..16."); return 0;
        }
        *limit = value; return 1;
    }
    return 0;
}

static void drawAISetup() {
    char text[40];
    setactivepage(page); cleardevice();
    centered(20,"NAVIA",LIGHTCYAN,3);
    panel(42,61,598,312);
    centered(73,"CONFIGURAR ENTRENAMIENTO",WHITE,2);
    centered(104,aiNeural ? (aiStartFresh ? "RED NUEVA / CINCO TECLAS INDEPENDIENTES" :
        "IA GUARDADA / capas y ancho seleccionan el modelo") : "M: MODELO TABULAR ANTERIOR",LIGHTCYAN,1);
    setcolor(LIGHTGRAY); outtextxy(72,132,"Muestras extra (0=continuo)");
    outtextxy(72,165,"Capas ocultas (1..3)"); outtextxy(72,198,"Neuronas por capa (4..16)");
    for (int i = 0; i < 3; ++i) {
        setfillstyle(SOLID_FILL,aiSetupField == i ? BLUE : DARKGRAY);
        bar(408,123+i*33,556,146+i*33);
        setcolor(i == 0 || aiNeural ? YELLOW : LIGHTGRAY);
        sprintf(text,"%s%s",i == 0 ? aiCountText : (i == 1 ? aiHiddenText : aiWidthText),aiSetupField == i ? "_" : "");
        outtextxy(418,131+i*33,text);
    }
    centered(230,aiKeyMode ? "21 entradas -> ocultas -> W A S D ESPACIO / [-1,+1]" :
        (aiNeural ? "16 entradas -> ocultas -> 10 salidas / [-1,+1]" : "Tabla anterior: 504 estados y 10 acciones"),LIGHTGRAY,1);
    centered(250,"ARRIBA/ABAJO o TAB: campo / Digitos: editar",LIGHTGRAY,1);
    centered(269,"ENTER: ENTRENAR   ESC: CANCELAR",WHITE,1);
    if (aiSetupNotice[0]) centered(293,aiSetupNotice,LIGHTRED,1);
    centered(332,"F2 / Ctrl+Shift+N: experiencias / Ctrl+V: ARCADE",LIGHTGRAY,1);
    presentAIPage();
}

static int configureAI(unsigned long *limit) {
    int key, result;
    for (;;) {
        drawAISetup(); key = getch();
        if (key == 0 || key == 224) key = 256+getch();
        result = setupAIKey(key,limit);
        if (result > 0 && !aiStartFresh && !fileExists(modelPath()) && !fileExists(modelBackup())) {
            strcpy(aiSetupNotice,"No existe ese modelo: cambia capas/ancho o vuelve con ESC.");
            continue;
        }
        if (result) return result > 0;
    }
}

/* Preferencias locales; cancelar formularios no escribe ningun archivo. */
static void loadAISetup() {
    FILE *file = fopen("A:\\logs\\ai\\SETUP.CFG","r");
    unsigned long count; int fresh, hidden, width; char magic[12];
    if (!file) return;
    if (fscanf(file,"%11s %d %lu %d %d",magic,&fresh,&count,&hidden,&width) == 5 &&
        !strcmp(magic,"NAVSET01") && (fresh == 0 || fresh == 1) && count <= 1000000UL &&
        hidden >= 1 && hidden <= 3 && width >= 4 && width <= 16) {
        aiStartFresh = fresh; sprintf(aiCountText,"%lu",count);
        sprintf(aiHiddenText,"%d",hidden); sprintf(aiWidthText,"%d",width);
    }
    fclose(file);
}

static int saveAISetup(unsigned long count) {
    FILE *file = fopen("A:\\logs\\ai\\SETUP.TMP","w"); int ok;
    if (!file) return 0;
    ok = fprintf(file,"NAVSET01 %d %lu %d %d\n",aiStartFresh,count,nnHidden,nnWidth) > 0;
    if (fclose(file) != 0) ok = 0;
    if (!ok) return 0;
    if (fileExists("A:\\logs\\ai\\SETUP.CFG") && trainingRemove("A:\\logs\\ai\\SETUP.CFG")) return 0;
    return trainingRename("A:\\logs\\ai\\SETUP.TMP","A:\\logs\\ai\\SETUP.CFG") == 0;
}

static int chooseAIStart() {
    int key;
    for (;;) {
        setactivepage(page); cleardevice(); panel(40,60,600,296);
        centered(80,"INICIAR NAVIA",LIGHTCYAN,2);
        centered(130,"1: USAR IA GUARDADA (continuar entrenamiento)",aiStartFresh ? LIGHTGRAY : YELLOW,1);
        centered(168,"2: ENTRENAR DESDE CERO",aiStartFresh ? YELLOW : LIGHTGRAY,1);
        centered(205,"Desde cero conserva un respaldo de los datos anteriores.",LIGHTGRAY,1);
        centered(250,"1/2 o flechas: elegir   ENTER: seguir   ESC: cancelar",WHITE,1);
        presentAIPage(); key = getch();
        if (key == 0 || key == 224) key = 256+getch();
        if (key == 27) return 0;
        if (key == '1') aiStartFresh = 0;
        if (key == '2') aiStartFresh = 1;
        if (key == 256+72 || key == 256+80) aiStartFresh = !aiStartFresh;
        if (key == 13) return 1;
    }
}

/* Copiar antes de reiniciar: BAK por si solo se rota en el siguiente commit.
   El directorio Rxxxxxxx es exclusivo; no se pisan respaldos anteriores. */
static int archiveAIModel() {
    char folder[64], source[80], destination[80], base[64], buffer[512];
    const char *extensions[] = {".Q",".BAK",".BAD",".LOG",".CUR",".CUB"};
    FILE *input, *output; unsigned int size; int i, ok;
    if (parallelPending() || parallelActors() || fileExists(parallelTxnPath)) return 0;
    sprintf(folder,"A:\\logs\\ai\\R%07lX",aiSessionToken & 0x0FFFFFFFUL);
    if (mkdir(folder) != 0) return 0;
    strcpy(base,modelPath()); *strrchr(base,'.') = 0;
    for (i = 0; i < 6; ++i) {
        sprintf(source,"%s%s",base,extensions[i]); if (!fileExists(source)) continue;
        sprintf(destination,"%s\\%s",folder,strrchr(source,'\\')+1);
        input = fopen(source,"rb"); if (!input) return 0;
        output = fopen(destination,"wb"); if (!output) { fclose(input); return 0; }
        ok = 1;
        while ((size = fread(buffer,1,sizeof(buffer),input)) != 0)
            if (fwrite(buffer,1,size,output) != size) { ok = 0; break; }
        if (ferror(input)) ok = 0;
        fclose(input); if (fclose(output) != 0) ok = 0;
        if (!ok) return 0;
    }
    /* La nueva serie de metricas comienza en el episodio uno. */
    output = fopen(modelLog(),"w"); if (!output) return 0;
    return fclose(output) == 0;
}

/* Formulario modal del coordinador. Al cerrarlo se reanuda el estado de pausa
   anterior; las otras ventanas pueden seguir preparando sus buffers. */
static void configureExperiences() {
    char workersText[3] = "1", samplesText[9] = "100", notice[72] = "";
    char text[80], *field, *end; unsigned long workers, samples;
    unsigned int length; int selected = 0, key;
    if (!aiVisual) return;
    if (!parallelCoordinator || aiActor || aiStop) {
        /* Una ventana auxiliar no puede solicitar grupos al supervisor. */
        showAIMessage("EXPERIENCIAS NO DISPONIBLES",aiActor ?
            "Abre este formulario en la ventana COORDINADOR / APRENDE." :
            "Inicia un entrenamiento en el coordinador para crear experiencias.");
        return;
    }
    for (;;) {
        setactivepage(page); cleardevice(); panel(40,56,600,310);
        centered(74,"CREAR EXPERIENCIAS",LIGHTCYAN,2);
        sprintf(text,"Red %c: %d capas x %d / sensores 180",aiSectorSensors ? 'L' : 'K',nnHidden,nnWidth);
        centered(109,text,WHITE,1);
        setcolor(LIGHTGRAY); outtextxy(64,148,"Experiencias simultaneas (1..15)");
        outtextxy(64,189,"Muestras por experiencia (1..1000000)");
        for (int i = 0; i < 2; ++i) {
            setfillstyle(SOLID_FILL,selected == i ? BLUE : DARKGRAY); bar(416,139+i*41,570,163+i*41);
            sprintf(text,"%s%s",i ? samplesText : workersText,selected == i ? "_" : "");
            setcolor(YELLOW); outtextxy(424,148+i*41,text);
        }
        centered(236,"TAB/flechas: campo  ENTER: crear  ESC: cancelar",WHITE,1);
        centered(265,"Cada muestra es un episodio completo.",LIGHTGRAY,1);
        centered(291,notice,LIGHTRED,1); presentAIPage();
        key = getch(); if (key == 0 || key == 224) key = 256+getch();
        if (key == 27) return;
        if (key == 9 || key == 256+72 || key == 256+80) selected = !selected;
        field = selected ? samplesText : workersText; length = strlen(field);
        if (key == 8 && length) field[length-1] = 0;
        if (key >= '0' && key <= '9' && length < (selected ? 7 : 2)) {
            field[length] = (char)key; field[length+1] = 0;
        }
        if (key != 13) continue;
        workers = strtoul(workersText,&end,10);
        if (!workersText[0] || *end || !workers || workers > 15UL) {
            strcpy(notice,"Experiencias: escribe un numero de 1 a 15."); continue;
        }
        samples = strtoul(samplesText,&end,10);
        if (!samplesText[0] || *end || !samples || samples > 1000000UL) {
            strcpy(notice,"Muestras: escribe un numero de 1 a 1000000."); continue;
        }
        if (parallelRequestWorkers(workers,samples)) return;
        strcpy(notice,"No disponible: revisa supervisor, guardado o grupo activo.");
    }
}

static const char *rayKindName(int kind) {
    if (kind == AI_LIFE_KIND) return "VIDA";
    return kind == ROCK_RED ? "ROJA" : (kind == ROCK_GREEN ? "AMAR" :
        (kind == ROCK_ARMORED ? "GRIS" : "LIBRE"));
}

static int rayKindColor(int kind) {
    if (kind == AI_LIFE_KIND) return LIGHTGREEN;
    return kind == ROCK_RED ? LIGHTRED : (kind == ROCK_GREEN ? YELLOW : LIGHTGRAY);
}

static const char *actionName(int action) {
    static const char *names[AI_ACTIONS] = {"QUIETO","QUIETO+F","IZQ","IZQ+F",
        "DER","DER+F","ADEL","ADEL+F","ATRAS","ATRAS+F"};
    static char keys[8];
    if (aiKeyMode) {
        sprintf(keys,"%c%c%c%c%c",action & 1 ? 'W' : '-',action & 2 ? 'A' : '-',
            action & 4 ? 'S' : '-',action & 8 ? 'D' : '-',action & 16 ? 'F' : '-'); return keys;
    }
    return names[action];
}

static const char *keyOutputName(int index) {
    static const char *names[KEY_OUTPUTS] = {"W","A","S","D","ESPACIO"};
    return names[index];
}

static const char *keyInputName(int index) {
    static char label[16];
    static const char *extra[5] = {"Pared A","Pared D","Pared W","Pared S","Balas"};
    if (index >= 16) return extra[index-16];
    sprintf(label,"R%d %s",index/2,index%2 ? "tipo" : "cerca"); return label;
}

static void drawDeltaHistory() {
    int i, index, x, y, previousX = 0, previousY = 0;
    float scale = 0.001f, value;
    char text[64];
    panel(5,238,427,311);
    setcolor(LIGHTGRAY); outtextxy(12,245,"CAMBIO DE Q / MUESTRAS (ultimas 60)");
    for (i = 0; i < aiHistoryCount; ++i) {
        index = (aiHistoryHead-aiHistoryCount+i+AI_HISTORY)%AI_HISTORY;
        value = (float)fabs(aiDeltaHistory[index]); if (value > scale) scale = value;
    }
    setcolor(DARKGRAY); line(12,286,419,286);
    for (i = 0; i < aiHistoryCount; ++i) {
        index = (aiHistoryHead-aiHistoryCount+i+AI_HISTORY)%AI_HISTORY;
        x = 12+i*407/(AI_HISTORY-1);
        y = 286-(int)(aiDeltaHistory[index]*19.0f/scale);
        setcolor(LIGHTCYAN);
        if (i) line(previousX,previousY,x,y); else putpixel(x,y,LIGHTCYAN);
        previousX = x; previousY = y;
    }
    sprintf(text,"Escala +/- %.4f | 0 = sin ajuste",scale);
    setcolor(LIGHTGRAY); outtextxy(12,301,text);
}

static void drawAIDashboard() {
    char text[100];
    int i, y, length, selected;
    float scale = 0.001f;
    setactivepage(page); cleardevice();
    sprintf(text,"NAVIA W%02d | %s",aiSessionSlot,aiActor ? "ACTOR / EXPERIENCIAS" :
        (parallelCoordinator ? "COORDINADOR / APRENDE" : (aiNeural ? "RED NEURONAL Q" : "Q TABULAR")));
    setcolor(LIGHTCYAN); outtextxy(8,5,text);
    speedText(text); setcolor(YELLOW); outtextxy(424,5,text);
    if (aiBatchLimit) sprintf(text,"LOTE %lu/%lu | EP %lu | %s %lu",
        aiBatchDone < aiBatchLimit ? aiBatchDone+1UL : aiBatchDone,
        aiBatchLimit,displayEpisode,aiActor ? "EXPERIENCIAS" : "DECISIONES",aiActor ? parallelProduced : learning.decisions);
    else sprintf(text,"LOTE %lu/CONTINUO | EP %lu | %s %lu",
        aiBatchDone+1UL,displayEpisode,aiActor ? "EXPERIENCIAS" : "DECISIONES",aiActor ? parallelProduced : learning.decisions);
    setcolor(WHITE); outtextxy(8,21,text);
    if (aiCurriculumEnabled) {
        sprintf(text,"TANDA %d/5: %s",aiCurriculumStage+1,aiCurriculumNames[aiCurriculumStage]);
        setcolor(LIGHTGREEN); outtextxy(8,31,text);
    } else if (aiSectorSensors) {
        setcolor(LIGHTGREEN); outtextxy(8,31,"MIXTO DESDE INICIO / TRES VIDAS");
    }
    panel(5,40,199,231); panel(206,40,427,231); panel(434,40,634,279);
    setcolor(LIGHTCYAN); outtextxy(12,49,"ENTRADAS AL DECIDIR");
    for (i = 0; i < 3; ++i) {
        sprintf(text,"Rayo %c %3.0f %-5s",i == 0 ? 'I' : (i == 1 ? 'C' : 'D'),
            aiTrace.ray[i],rayKindName(aiTrace.kind[i]));
        setcolor(rayKindColor(aiTrace.kind[i])); outtextxy(12,70+i*17,text);
    }
    sprintf(text,"X %5.0f [%s]",aiTrace.x,aiTrace.x < -88.0f ? "IZQ" :
        (aiTrace.x > 88.0f ? "DER" : "INT"));
    setcolor(WHITE); outtextxy(12,126,text);
    sprintf(text,"Z %5.0f [%s]",aiTrace.z,aiTrace.z < SHIP_Z_MIN+15.0f ? "MIN" :
        (aiTrace.z > SHIP_Z_MAX-15.0f ? "MAX" : "INT")); outtextxy(12,144,text);
    sprintf(text,"Municion %d/3",aiTrace.ammo); setcolor(YELLOW); outtextxy(12,165,text);
    if (aiKeyMode) strcpy(text,aiSectorSensors ? "L11: 8 sectores + vida" : "21 entradas continuas");
    else sprintf(text,"Estado s = %d / %d",aiTrace.observation,observationCount()-1);
    setcolor(LIGHTCYAN); outtextxy(12,187,text);
    if (aiKeyMode) sprintf(text,"Sin 3: %.2fs %s",keyAmmoPending ? clamp(2.0f-keyAmmoClock,0.0f,2.0f) : 2.0f,
        keyAmmoFired ? "-0.25" : "gracia");
    else sprintf(text,"Vacios %lu x -0.25",ammoDepletions);
    setcolor(LIGHTGRAY); outtextxy(12,208,text);
    setcolor(LIGHTCYAN); outtextxy(213,49,aiActor ? "ACTOR: ENVIA (s,a,r,s')" :
        (aiLearning ? "ACTUALIZACION Q(s,a)" : "Q: SOLO LECTURA"));
    sprintf(text,"s %d a %d -> s' %d",aiTrace.observation,aiTrace.action,aiTrace.next);
    setcolor(WHITE); outtextxy(213,70,text);
    sprintf(text,"r %+.4f | fin %d",aiTrace.reward,aiTrace.terminal); outtextxy(213,87,text);
    sprintf(text,"Q antes  %+.4f",aiTrace.before); outtextxy(213,104,text);
    sprintf(text,"max Q sig %+.4f",aiTrace.bestNext); outtextxy(213,121,text);
    sprintf(text,"Objetivo %+.4f",aiTrace.target); outtextxy(213,138,text);
    sprintf(text,"Q nuevo  %+.4f",aiTrace.after); setcolor(LIGHTGREEN); outtextxy(213,155,text);
    sprintf(text,"Cambio   %+.4f",aiTrace.after-aiTrace.before); outtextxy(213,172,text);
    setcolor(LIGHTGRAY); outtextxy(213,190,aiActor ? "ajuste en coordinador" :
        (aiKeyMode ? "lr .002 / Q por teclas" : (aiNeural ? "lr .0005 / Double DQN" : "alfa .15 / gamma .995")));
    sprintf(text,"epsilon %.4f / R %.2f",exploration,episodeReward); outtextxy(213,208,text);
    setcolor(LIGHTCYAN); outtextxy(441,49,aiKeyMode ? (exploration > 0.0f ?
        "TECLAS / EXPLORACION" : "TECLAS / >0 PULSADA") : "SALIDAS / Q(s,a)");
    for (i = 0; i < (aiKeyMode ? KEY_OUTPUTS : AI_ACTIONS); ++i)
        if (fabs(aiTrace.values[i]) > scale) scale = (float)fabs(aiTrace.values[i]);
    for (i = 0; i < (aiKeyMode ? KEY_OUTPUTS : AI_ACTIONS); ++i) {
        y = 69+i*(aiKeyMode ? 38 : 20);
        selected = aiTrace.valid && (aiKeyMode ? (aiTrace.action & (1<<i)) != 0 : i == aiTrace.action);
        if (selected) { setfillstyle(SOLID_FILL,BLUE); bar(440,y-2,628,y+16); }
        if (aiKeyMode) sprintf(text,"%d %-8s %+.4g",i,keyOutputName(i),aiTrace.values[i]);
        else sprintf(text,"%d %-8s %+.3f",i,actionName(i),aiTrace.values[i]);
        setcolor(selected ? YELLOW : LIGHTGRAY); outtextxy(441,y,text);
        setcolor(DARKGRAY); line(446,y+12,622,y+12);
        length = (int)(aiTrace.values[i]*86.0f/scale);
        setcolor(aiTrace.values[i] >= 0.0f ? LIGHTGREEN : LIGHTRED);
        line(534,y+12,534+length,y+12);
    }
    drawDeltaHistory();
    if (aiKeyMode) sprintf(text,"Teclas:%s",actionName(aiTrace.action));
    else sprintf(text,"Mover:%s F:%d",actionName((aiTrace.action/2)*2),aiTrace.action%2);
    setcolor(YELLOW); outtextxy(441,286,text);
    setcolor(aiPaused ? YELLOW : LIGHTGREEN);
    outtextxy(441,303,aiLiveActive ? "ARCADE VIVO: MAX 2x" :
        (aiLiveWanted ? "ABRIENDO ARCADE..." : (aiPaused ? "PAUSA / N: UN PASO" : "SIN OBSERVADOR 3D")));
    setcolor(WHITE); outtextxy(8,322,"R/L:vel F:MAX P:pausa V:datos Ctrl+V:3D F2/Ctrl+N:exp ESC:salir");
    if (parallelCoordinator) sprintf(text,"COORD: actores %d | episodios importados %lu | decisiones %lu",
        parallelActors(),parallelImported,learning.decisions);
    else if (aiActor) sprintf(text,"ACTOR: buffer %lu / %d | lotes %lu | sincronizaciones %lu",
        parallelCount,PAR_SYNC_DECISIONS,parallelSentBatches,parallelRefreshes);
    else sprintf(text,aiKeyMode ? "Red 21 -> %d capas x %d -> 5 teclas / %u parametros" : (aiNeural ? "Red 16 -> %d capas x %d -> 10 / %u pesos y sesgos" :
        "Tabla Q 504x10 / modelo anterior conservado"),nnHidden,nnWidth,nnParameters);
    setcolor(LIGHTGRAY); outtextxy(8,338,text);
    presentAIPage();
}

static void showAIMessage(const char *title, const char *message) {
    setactivepage(page); cleardevice(); panel(44,90,596,260);
    centered(115,title,LIGHTCYAN,2); centered(165,message,WHITE,1);
    centered(220,"ENTER o ESC: CERRAR",LIGHTGRAY,1); presentAIPage();
    for (;;) {
        int key = getch();
        if (key == 0 || key == 224) { getch(); continue; }
        if (key == 13 || key == 27) break;
    }
}

/* Resumen de esta ejecucion: las medias incorporan partidas remotas, mientras
   los contadores historicos del modelo se presentan por separado. */
static void summarizeAISession(unsigned long own, unsigned long initial, unsigned long rocks,
    unsigned long points, unsigned long deaths, unsigned long shots, float reward, float seconds,
    int error, int visual) {
    ParallelSummary summary; FILE *file;
    char path[80], lines[8][80]; unsigned long count = own+parallelImported;
    int managed = parallelReadSummary(&summary), complete;
    complete = !error && learning.episodes-initial == count && !parallelPending() && !fileExists(parallelTxnPath);
    if (parallelRequestSerial && (!managed || summary.groups != parallelRequestSerial || summary.failed || summary.verified != summary.workers ||
        summary.expected != summary.imported)) complete = 0;
    sprintf(lines[0],"%s",complete ? "GUARDADO Y REVISADO" : "INCOMPLETO / REVISAR INFORME");
    sprintf(lines[1],"Muestras propias %lu / remotas %lu / reunidas %lu",own,parallelImported,count);
    sprintf(lines[2],"Modelo: %lu episodios historicos / checksum %08lX",learning.episodes,learning.checksum);
    if (managed) sprintf(lines[3],"Experiencias verificadas %lu/%lu / muestras %lu/%lu",
        summary.verified,summary.workers,summary.imported,summary.expected);
    else strcpy(lines[3],parallelRequestSerial ? "Sin auditoria del supervisor: no verificado." : "Sin experiencias creadas desde este panel.");
    sprintf(lines[4],"Medias rocas %.2f / puntos %.2f / recompensa %.3f",count ?
        (float)(rocks+parallelRemoteRocks)/count : 0.0f,count ?
        (float)(points+parallelRemotePoints)/count : 0.0f,count ? (reward+parallelRemoteReward)/count : 0.0f);
    sprintf(lines[5],"Muertes %lu / disparos %lu / segundos simulados %.1f",deaths+parallelRemoteDeaths,
        shots+parallelRemoteShots,seconds+parallelRemoteSeconds);
    sprintf(lines[6],"Decisiones remotas confirmadas %lu",parallelImportedDecisions);
    sprintf(lines[7],"Informe: logs/ai/W%02d/SUMMARY.LOG y GROUP*.json",aiSessionSlot);
    parallelPath(path,aiSessionSlot,"SUMMARY.LOG"); file = fopen(path,"w");
    if (file) {
        for (int i = 0; i < 8; ++i) fprintf(file,"%s\n",lines[i]);
        if (fclose(file) != 0) complete = 0;
    } else complete = 0;
    if (!complete) strcpy(lines[0],"INCOMPLETO / REVISAR INFORME");
    if (!visual) return;
    setactivepage(page); cleardevice(); panel(7,10,633,330);
    centered(25,lines[0],complete ? LIGHTGREEN : LIGHTRED,1);
    for (int i = 1; i < 8; ++i) { setcolor(WHITE); outtextxy(14,50+i*31,lines[i]); }
    centered(344,"ENTER o ESC: CERRAR",LIGHTGRAY,1); presentAIPage();
    for (;;) { int key = getch(); if (key == 0 || key == 224) { getch(); continue; }
        if (key == 13 || key == 27) break;
    }
}

static void handleAIKey(int key) {
    if (key == 27) aiStop = 1;
    if (key == 22) requestLiveView(); /* BIOS entrega Ctrl+V como ASCII 22. */
    /* BIOS conserva ASCII 14 para Ctrl+N y Ctrl+Shift+N, pero no los
       modificadores del evento. Shift puede estar suelto al leer la cola.
       F2 ofrece el mismo formulario sin depender de combinaciones host. */
    if (key == 14 || key == 256+60) configureExperiences();
    if (aiVisual && (key == 'p' || key == 'P')) { aiPaused = !aiPaused; aiSingleStep = 0; }
    if (aiVisual && (key == 'r' || key == 'R') && aiSpeedIndex < AI_SPEED_MAX) ++aiSpeedIndex;
    if (aiVisual && (key == 'l' || key == 'L') && aiSpeedIndex > 0) --aiSpeedIndex;
    if (aiVisual && (key == 'f' || key == 'F')) {
        if (aiSpeedIndex == AI_SPEED_MAX) aiSpeedIndex = aiSavedSpeed;
        else { aiSavedSpeed = aiSpeedIndex; aiSpeedIndex = AI_SPEED_MAX; }
    }
    if (aiLiveWanted && aiSpeedIndex > 1) aiSpeedIndex = 1;
    aiFast = aiSpeedIndex == AI_SPEED_MAX;
    if (aiVisual && (key == 'v' || key == 'V')) {
        /* El 3D vive en ARCADE; V conserva solo las tres vistas de datos. */
        static const int nextView[4] = {1,2,3,1};
        aiDashboard = nextView[aiDashboard];
    }
    if (aiVisual && (key == 'n' || key == 'N')) { aiPaused = 1; aiSingleStep = 1; }
    if (aiVisual && aiDashboard == 2 && aiNeural) {
        if (key == 256+75 && aiSelectedLayer > 1) { --aiSelectedLayer; aiSelectedNeuron = 0; }
        if (key == 256+77 && aiSelectedLayer < nnHidden+1) { ++aiSelectedLayer; aiSelectedNeuron = 0; }
        if (key == 256+72 && aiSelectedNeuron > 0) --aiSelectedNeuron;
        if (key == 256+80 && aiSelectedNeuron < nnSizes[aiSelectedLayer]-1) ++aiSelectedNeuron;
        if (key == 'w' || key == 'W') aiSelectedWeight = (aiSelectedWeight+1)%nnSizes[aiSelectedLayer-1];
        aiSelectedWeight %= nnSizes[aiSelectedLayer-1];
    }
    if (aiVisual && aiDashboard == 3) {
        if ((key == 256+73 || key == 256+72) && aiNumericPage > 0) --aiNumericPage;
        if ((key == 256+81 || key == 256+80) && aiNumericPage < numericPageCount()-1) ++aiNumericPage;
        if (key == 256+71) aiNumericPage = 0;
        if (key == 256+79) aiNumericPage = numericPageCount()-1;
    }
}

static void pollAIKeys() {
    int key;
    while (kbhit()) {
        key = getch();
        if (key == 0 || key == 224) key = 256+getch();
        handleAIKey(key);
    }
}

static int neuronX(int layer) { return 96+layer*440/(nnHidden+1); }
static int neuronY(int layer, int neuron) { return 65+(neuron*216+108)/nnSizes[layer]; }

static void drawNetworkView() {
    static const char *inputNames[NN_INPUTS] = {"Frente I","Frente C","Frente D","Lado I","Lado D",
        "Atras I","Atras D","Espalda","Roja","Verde","Gris","Borde I","Borde D","Z min","Z max","Municion"};
    int l, n, i, base, color, selected, last = nnHidden+1;
    float weight, value;
    char text[100];
    setactivepage(page); cleardevice();
    setcolor(LIGHTCYAN); outtextxy(8,6,"NAVIA | RED / PESOS Y SESGOS");
    speedText(text); setcolor(YELLOW); outtextxy(424,6,text);
    if (!aiNeural) {
        centered(130,"MODELO TABULAR",LIGHTCYAN,2);
        centered(170,"Para usar neuronas: M en la configuracion inicial.",WHITE,1);
    } else {
        if (aiKeyMode) keyForward(nnWeights,keyTraceInput,keyActivation);
        else networkForward(nnWeights,aiTrace.observation,nnActivation);
        sprintf(text,"EP %lu | %d capas ocultas x %d | %u parametros | %s",
            displayEpisode,nnHidden,nnWidth,nnParameters,aiPaused ? "PAUSA" : "APRENDE");
        setcolor(WHITE); outtextxy(8,23,text);
        setcolor(LIGHTGRAY); outtextxy(66,46,"ENTRADA"); outtextxy(548,46,"SALIDA");
        for (l = 1; l <= last; ++l) {
            if (l <= nnHidden) { sprintf(text,"OCULTA %d",l); outtextxy(neuronX(l)-32,46,text); }
            for (n = 0; n < nnSizes[l]; ++n) {
                base = nnOffsets[l]+n*(nnSizes[l-1]+1);
                for (i = 0; i < nnSizes[l-1]; ++i) {
                    weight = nnWeights[base+i];
                    color = fabs(weight) < 0.05f ? DARKGRAY : (weight >= 0.0f ? CYAN : MAGENTA);
                    if (l == aiSelectedLayer && n == aiSelectedNeuron && i == aiSelectedWeight) color = WHITE;
                    setcolor(color); line(neuronX(l-1)+5,neuronY(l-1,i),neuronX(l)-5,neuronY(l,n));
                }
            }
        }
        for (l = 0; l <= last; ++l) for (n = 0; n < nnSizes[l]; ++n) {
            value = aiKeyMode ? keyActivation[l][n] : nnActivation[l][n]; selected = l == aiSelectedLayer && n == aiSelectedNeuron;
            color = fabs(value) < 0.001f ? DARKGRAY : (value >= 0.0f ? LIGHTCYAN : LIGHTMAGENTA);
            setfillstyle(SOLID_FILL,color); setcolor(selected ? YELLOW : WHITE);
            fillellipse(neuronX(l),neuronY(l,n),selected ? 6 : 4,selected ? 6 : 4);
            if (l == 0) { setcolor(LIGHTGRAY); outtextxy(3,neuronY(l,n)-3,aiKeyMode ? keyInputName(n) : inputNames[n]); }
            if (l == last) { setcolor((aiKeyMode ? (aiTrace.action & (1<<n)) != 0 : n == aiTrace.action) ? YELLOW : LIGHTGRAY);
                outtextxy(550,neuronY(l,n)-3,aiKeyMode ? keyOutputName(n) : actionName(n)); }
        }
        base = nnOffsets[aiSelectedLayer]+aiSelectedNeuron*(nnSizes[aiSelectedLayer-1]+1);
        i = base+nnSizes[aiSelectedLayer-1];
        sprintf(text,"C%d N%d act:%+.3f sesgo:%+.4f d:%+.5f",aiSelectedLayer,aiSelectedNeuron,
            aiKeyMode ? keyActivation[aiSelectedLayer][aiSelectedNeuron] : nnActivation[aiSelectedLayer][aiSelectedNeuron],nnWeights[i],nnWeights[i]-nnPrevious[i]);
        setcolor(YELLOW); outtextxy(8,288,text);
        i = base+aiSelectedWeight;
        sprintf(text,"W%d:%+.4f d:%+.5f | max ajuste %.5f | Flechas:neurona W:peso",aiSelectedWeight,
            nnWeights[i],nnWeights[i]-nnPrevious[i],nnLastMaxChange);
        setcolor(WHITE); outtextxy(8,303,text);
    }
    setcolor(LIGHTGRAY); outtextxy(8,321,"Cian: peso +  Magenta: peso -  Blanco: conexion seleccionada");
    outtextxy(8,338,"R/L:vel F:MAX P:pausa V:datos Ctrl+V:3D F2/Ctrl+N:exp ESC:salir");
    presentAIPage();
}

static void drawNumericNetworkView() {
    NumericNeuron entry;
    char text[100];
    int row, y, first, count = numericNeuronCount();
    setactivepage(page); cleardevice();
    setcolor(WHITE); outtextxy(8,6,"NAVIA | VALORES DE TODAS LAS NEURONAS");
    speedText(text); setcolor(LIGHTGRAY); outtextxy(424,6,text);
    if (!aiNeural) {
        centered(130,"MODELO TABULAR: SIN NEURONAS",WHITE,1);
        centered(160,"M en la configuracion permite usar una red.",LIGHTGRAY,1);
    } else {
        /* Un forward para toda la pagina: cada fila pertenece al mismo estado
           y a los mismos pesos actuales, tambien cuando el juego esta pausado. */
        if (aiKeyMode) keyForward(nnWeights,keyTraceInput,keyActivation);
        else networkForward(nnWeights,aiTrace.observation,nnActivation);
        if (aiNumericPage >= numericPageCount()) aiNumericPage = numericPageCount()-1;
        first = aiNumericPage*AI_NUMERIC_ROWS;
        sprintf(text,"EP %lu | s=%d | pagina %d/%d | %d neuronas | %s",displayEpisode,
            aiTrace.observation,aiNumericPage+1,numericPageCount(),count,aiPaused ? "PAUSA" : "ACTIVO");
        setcolor(WHITE); outtextxy(8,23,text);
        outtextxy(8,44,"CAPA"); outtextxy(112,44,"N");
        outtextxy(176,44,"VALOR / ACTIVACION"); outtextxy(416,44,"SESGO");
        for (row = 0; row < AI_NUMERIC_ROWS && numericNeuronRow(first+row,&entry); ++row) {
            y = 61+row*10;
            if (entry.layer == 0) strcpy(text,"ENTRADA");
            else if (entry.layer == nnHidden+1) strcpy(text,"SALIDA");
            else sprintf(text,"OCULTA %d",entry.layer);
            outtextxy(8,y,text); sprintf(text,"%02d",entry.index); outtextxy(112,y,text);
            /* Nueve cifras significativas representan el float32 sin ocultar
               valores pequenos por redondeo a una cantidad fija de decimales. */
            sprintf(text,"%+.9g",entry.value); outtextxy(176,y,text);
            if (entry.layer) sprintf(text,"%+.9g",entry.bias); else strcpy(text,"--");
            outtextxy(416,y,text);
        }
        setcolor(LIGHTGRAY); outtextxy(8,307,"float32: 9 cifras significativas / entrada sin sesgo: --");
    }
    setcolor(LIGHTGRAY); outtextxy(8,322,"RePag/AvPag o Arriba/Abajo: pagina  P:pausa N:paso V:vista");
    outtextxy(8,338,"R/L:vel F:MAX Ctrl+V:3D F2/Ctrl+N:exp ESC:guardar/salir");
    presentAIPage();
}

static void drawAIFrame() {
    if (aiDashboard == 2) { drawNetworkView(); return; }
    if (aiDashboard == 3) { drawNumericNetworkView(); return; }
    drawAIDashboard();
}

static EpisodeResult runEpisode(int training, int randomPolicy, unsigned int seed) {
    EpisodeResult result;
    int observation, next, action, steps = 0, i, dead, terminal, firstStep, speed, stepping, aimed;
    int stepLimit = AI_EPISODE_STEPS;
    long oldKills, oldScore, oldDodges;
    unsigned long oldShots, oldDepletions, oldHits, oldGains, decisionStart, budget, elapsed;
    float reward, feedback, values[AI_ACTIONS], input[KEY_INPUTS], value;
    aiCurriculumActive = training && aiCurriculumEnabled;
    aiCurriculumStage = aiCurriculumActive ? curriculumPhase() : 4;
    if (aiCurriculumActive && !aiCurriculumStage) stepLimit = aiKeyMode ? 200 : 100;
    if (aiCurriculumActive && aiCurriculumStage == 4 && !aiCurriculum.seed) {
        aiCurriculum.seed = (unsigned long)time(NULL)^aiRng^gameMillis();
        if (!aiCurriculum.seed) aiCurriculum.seed = 1UL;
        aiRng ^= aiCurriculum.seed; seed = (unsigned int)(aiRandom() >> 8);
    }
    memset(&result,0,sizeof(result)); srand(seed); startGame(); episodeReward = 0.0f;
    keyAmmoPending = keyAmmoFired = 0; keyAmmoClock = 0.0f;
    while (state == PLAYING && steps < stepLimit && !aiStop) {
        pollAIKeys(); parallelTick();
        /* Cambiar de escena al avanzar la tanda, sin inventar una muerte. */
        /* V10 cierra la partida antes de cambiar de tanda: sus transiciones
           y metricas finales siempre conservan un limite de episodio valido. */
        if (aiCurriculumActive && !aiKeyMode && curriculumPhase() != aiCurriculumStage) break;
        while (aiPaused && !aiSingleStep && !aiStop) {
            serviceLiveView(); parallelTick();
            if (aiVisual && gameMillis()-aiLastFrame >= aiFrameInterval()) {
                drawAIFrame(); aiLastFrame = gameMillis();
            }
            delay(10); pollAIKeys();
        }
        if (aiStop) break;
        serviceLiveView(); decisionStart = gameMillis();
        firstStep = steps;
        speed = !aiVisual && !aiLiveWanted ? 0 : aiSpeeds[aiSpeedIndex];
        stepping = aiSingleStep;
        aiCollectTrace = aiVisual && (stepping || gameMillis()-aiLastFrame >= aiFrameInterval());
        observation = observeState();
        if (aiKeyMode) memcpy(input,keyInput,sizeof(input));
        aimed = shotOpportunity();
        action = randomPolicy ? (int)((aiRandom() >> 8) % (aiKeyMode ? 32 : AI_ACTIONS)) :
            chooseAction(observation,training ? exploration : 0.0f);
        aiAction = action; captureDecision(observation,action); applyAction(action);
        oldKills = kills; oldScore = score; oldShots = shotsFired; oldDodges = dodges;
        oldDepletions = ammoDepletions;
        oldHits = shipHits; oldGains = lifeGains;
        feedback = 0.0f;
        for (i = 0; i < AI_STEPS && state == PLAYING && steps < stepLimit; ++i) {
            updateGame(0.02f); ++steps;
            if (aiKeyMode) feedback += keyFeedback(0.02f,(unsigned int)action);
            serviceLiveView();
            if (aiLiveActive && !stepping && speed > 0 && speed <= 2 && i%2 == 1 && i < AI_STEPS-1) {
                budget = decisionBudget((unsigned long)(steps-firstStep)*20UL,speed);
                while (gameMillis()-decisionStart < budget) delay(1);
            }
        }
        dead = lives == 0; terminal = dead || steps >= stepLimit;
        reward = transitionReward(oldKills,oldScore,oldShots,oldDodges,oldDepletions,dead)+feedback+
            sectorEventsReward(oldHits,oldGains);
        if (aiCurriculumActive && !aiCurriculumStage && !aiNeural)
            reward += (shotsFired-oldShots)*rewardWaste; /* Disparar al vacio nunca suma. */
        next = observeState();
        if (aiNeural) {
            reward += (terminal ? 0.0f : aiGamma*dangerPotential(next))-dangerPotential(observation);
            if (!aimed) reward += (shotsFired-oldShots)*rewardWaste;
        }
        episodeReward += reward;
        if (terminal && aiVisual && aiSpeedIndex != AI_SPEED_MAX) aiCollectTrace = 1;
        if (training && aiActor) {
            if (aiKeyMode) {
                parallelRecordKey(input,action,reward,keyInput,terminal);
                if (!terminal && parallelCount >= PAR_SYNC_DECISIONS && !parallelFlush()) { aiParallelError = aiStop = 1; }
            } else parallelRecord(observation,action,reward,next,terminal);
        }
        if (training && !aiActor) {
            if (aiKeyMode) updateKeyQ(input,action,reward,keyInput,terminal);
            else updateQ(observation,action,reward,next,terminal);
            ++learning.decisions;
        } else if (aiCollectTrace) {
            /* Observar muestra valores reales, sin modificar la tabla. */
            aiTrace.valid = 1; aiTrace.next = next; aiTrace.terminal = terminal;
            aiTrace.reward = aiNeural && nnBounded ? nnNormalize(reward/NN_VALUE_SCALE) : reward;
            if (aiKeyMode) {
                value = keyForward(nnWeights,keyInput,keyScratch);
                unsigned int nextKeys = keyMask(keyScratch);
                value = keyForward(nnTarget,keyInput,keyScratch);
                aiTrace.bestNext = keyQ(value,keyScratch,nextKeys);
                aiTrace.target = nnNormalize(reward/NN_VALUE_SCALE+(terminal ? 0.0f : aiGamma*nnRestore(aiTrace.bestNext)));
                value = keyForward(nnWeights,input,keyActivation);
                aiTrace.before = aiTrace.after = keyQ(value,keyActivation,action);
                for (i = 0; i < KEY_OUTPUTS; ++i) aiTrace.values[i] = keyActivation[nnHidden+1][i];
            } else {
            policyValues(next,values); aiTrace.bestNext = values[0];
            for (i = 0; i < AI_ACTIONS; ++i) {
                if (values[i] > aiTrace.bestNext) aiTrace.bestNext = values[i];
            }
            policyValues(observation,aiTrace.values); aiTrace.before = aiTrace.after = aiTrace.values[action];
            aiTrace.target = aiNeural && nnBounded ?
                nnNormalize(reward/NN_VALUE_SCALE+(terminal ? 0.0f : aiGamma*nnRestore(aiTrace.bestNext))) :
                reward+(terminal ? 0.0f : aiGamma*aiTrace.bestNext);
            }
        }
        /* Las trazas del panel se muestrean: MAX 2 Hz, otros niveles 10 Hz.
           Cada decision sigue ajustando el modelo aunque no se dibuje. */
        if (aiVisual && (stepping || aiCollectTrace)) {
            drawAIFrame(); aiLastFrame = gameMillis();
        }
        if (!stepping) {
            budget = decisionBudget((unsigned long)(steps-firstStep)*20UL,speed);
            while (gameMillis()-decisionStart < budget) delay(1);
            elapsed = gameMillis()-decisionStart;
            measureSpeed((unsigned long)(steps-firstStep)*20UL,elapsed ? elapsed : 1UL);
        }
        aiSingleStep = 0;
    }
    aiCollectTrace = 1; /* Las pruebas y llamadas directas conservan trazas completas. */
    result.rocks = kills; result.points = score; result.shots = shotsFired;
    result.avoided = dodges;
    result.reward = episodeReward; result.seconds = playSeconds;
    result.dead = lives == 0; result.interrupted = aiStop;
    aiCurriculumActive = 0;
    return result;
}

static int initializeWorld() {
    int i;
    if (!loadMesh(shipPath,&meshes[0]) || !loadMesh(bulletPath,&meshes[1]) ||
        !loadMesh(rockPath,&meshes[2])) return 0;
    for (i = 0; i < 3; ++i) shadeMesh(&meshes[i],i);
    if (aiSectorSensors) {
        if (!loadMesh(lifePath,&meshes[3])) return 0;
        shadeMesh(&meshes[3],3);
    }
    return buildScene();
}

static int openAIGraphics() {
    int gd = VGA, gm = VGAMED, status;
    initgraph(&gd,&gm,"BGI");
    status = graphresult();
    if (status != grOk) { printf("BGI: %d %s\n",status,grapherrormsg(status)); return 0; }
    page = 1; setbkcolor(BLACK); setactivepage(0); cleardevice();
    setactivepage(1); cleardevice(); setvisualpage(0);
    return 1;
}

/* Punto de entrada sustituible por el arnes, sin redefinir el main del juego. */
#ifndef NAVIA_ENTRY
#define NAVIA_ENTRY main
#endif
int NAVIA_ENTRY(int argc, char *argv[]) {
    unsigned long limit = 0UL, done = 0UL, totalRocks = 0UL, totalPoints = 0UL, deaths = 0UL;
    unsigned long initialEpisodes = 0UL;
    float totalReward = 0.0f;
    float totalSeconds = 0.0f;
    unsigned long totalShots = 0UL, totalDodges = 0UL, totalEmpty = 0UL;
    int evaluation = 0, randomPolicy = 0, loaded, locked = 0, error = 0;
    /* El lote con panel conserva controles/resumen sin necesitar teclado al arrancar. */
    int directPanel = argc == 3 && !strcmp(argv[1],"--train-ui");
    int experienceMode = argc == 3 && !strcmp(argv[1],"--experience");
    int oldTraining = argc == 3 && !strcmp(argv[1],"--train-v8");
    int oldKeyTraining = argc == 3 && !strcmp(argv[1],"--train-v10");
    int interactive = argc == 1 || directPanel, graphicsReady = 0, ran = 0, i;
    char *end;
    char uiMessage[100] = "";
    EpisodeResult result;
    if (argc >= 2 && !strcmp(argv[1],"--live")) return arcadeHumanEntry(argc,argv);
    aiStop = aiPaused = aiFast = aiSingleStep = 0; aiLearning = 1;
    aiCurriculumEnabled = aiCurriculumActive = 0; aiCurriculumStage = 4;
    aiDashboard = interactive; aiBatchDone = aiLastFrame = 0UL;
    aiSpeedIndex = AI_SPEED_MAX; aiSavedSpeed = 0; aiFast = 1; aiActualSpeed = 0.0f;
    aiLiveWanted = aiLiveActive = 0; aiCollectTrace = 1;
    aiActor = aiParallelError = parallelCoordinator = parallelStopping = 0;
    aiStartFresh = 0; aiExpectedCoordinator = 0UL;
    _fmemset(parallelAudits,0,sizeof(parallelAudits)); parallelRequestSerial = 0UL;
    parallelRemoteRocks = parallelRemotePoints = parallelRemoteDeaths = parallelRemoteShots = 0UL;
    parallelRemoteReward = parallelRemoteSeconds = 0.0f;
    parallelCount = parallelImported = parallelImportedDecisions = parallelLastPoll = 0UL;
    parallelProduced = 0UL;
    parallelPendingSequence = parallelSentBatches = parallelRefreshes = 0UL;
    parallelResultCount = parallelGrouped = 0;
    parallelSequence = 1UL; parallelPollSlot = 1;
    end = getenv("NAVIA_SLOT"); aiSessionSlot = end ? atoi(end) : 0;
    if (aiSessionSlot < 0 || aiSessionSlot > PAR_SLOTS) aiSessionSlot = 0;
    end = getenv("NAVIA_TOKEN"); aiSessionToken = end ? strtoul(end,NULL,10) : (unsigned long)time(NULL);
    end = getenv("NAVIA_PARENT"); if (end) aiExpectedCoordinator = strtoul(end,NULL,10);
    if (experienceMode && (!aiExpectedCoordinator || !aiSessionSlot)) {
        printf("--experience requiere una sesion y un coordinador fijados por el supervisor.\n"); return 1;
    }
    if (aiSessionSlot) sprintf(aiSessionDir,"A:\\logs\\ai\\W%02d",aiSessionSlot);
    else strcpy(aiSessionDir,"A:\\logs\\ai");
    configureLiveSlot(aiSessionSlot);
    aiMeasuredSim = aiMeasuredWall = 0UL; aiReplayHead = aiReplayCount = 0;
    keyReplayHead = keyReplayCount = 0;
    aiSelectedLayer = 1; aiSelectedNeuron = aiSelectedWeight = aiSetupField = 0;
    aiNumericPage = 0;
    aiNeural = readNetworkSelection(&nnHidden,&nnWidth);
    networkShape(nnHidden,nnWidth);
    if (interactive) aiNeural = 1;
    sprintf(aiHiddenText,"%d",nnHidden); sprintf(aiWidthText,"%d",nnWidth);
    aiHistoryHead = aiHistoryCount = 0; memset(&aiTrace,0,sizeof(aiTrace));
    for (i = 0; i < 3; ++i) aiTrace.kind[i] = -1;
    aiVisual = interactive || experienceMode || (argc == 2 && !strcmp(argv[1],"--watch"));
    if (argc == 2 && !strcmp(argv[1],"--watch")) {
        evaluation = 1; aiLearning = 0; aiSpeedIndex = aiSavedSpeed = 0;
    }
    else if (argc == 3 && (!strcmp(argv[1],"--train") || !strcmp(argv[1],"--eval") ||
                          !strcmp(argv[1],"--random") || directPanel || experienceMode || oldTraining || oldKeyTraining)) {
        limit = strtoul(argv[2],&end,10);
        if (end == argv[2] || *end || argv[2][0] == '-' || limit > 1000000UL) {
            printf("Cantidad invalida: usar 0..1000000 episodios.\n"); return 1;
        }
        evaluation = !directPanel && !experienceMode && !oldTraining && !oldKeyTraining && strcmp(argv[1],"--train") != 0;
        randomPolicy = !strcmp(argv[1],"--random"); aiLearning = !evaluation;
        if (evaluation && !limit) { printf("La evaluacion requiere episodios > 0.\n"); return 1; }
        if (experienceMode && !limit) { printf("Una experiencia requiere muestras > 0.\n"); return 1; }
    } else if (argc != 1) {
        printf("NAVIA [--train N | --train-ui N | --train-v8 N | --train-v10 N | --eval N | --random N | --watch]\n"); return 1;
    }
    /* Entrenar usa la version acotada; evaluar conserva la seleccion antigua. */
    if (!evaluation) {
        aiNeural = nnBounded = aiShortSensors = 1; aiKeyMode = !oldTraining;
        aiSectorSensors = !oldTraining && !oldKeyTraining;
        if (experienceMode) {
            /* NET.CFG se reescribe al guardar. Heredar del coordinador fijado
               evita interpretar una lectura parcial como otra version. */
            ParallelCoordinator owner;
            for (i = 0; i < 100; ++i) {
                if (parallelReadCoordinator(&owner) && owner.session == aiExpectedCoordinator) break;
                delay(10);
            }
            if (i == 100 || (memcmp(owner.magic,"NAVCOOR6",8) && memcmp(owner.magic,"NAVCOOR7",8))) {
                strcpy(uiMessage,"No hay coordinador compatible para esta experiencia."); error = 1; goto cleanup;
            }
            aiSectorSensors = !memcmp(owner.magic,"NAVCOOR7",8);
        }
        networkShape(nnHidden,nnWidth);
    }
    if (interactive) {
        graphicsReady = openAIGraphics();
        if (!graphicsReady) { printf("No se pudo iniciar BGI.\n"); return 1; }
        aiSetupNotice[0] = 0;
        for (;;) {
            if (!directPanel) loadAISetup();
            if (!directPanel && (!chooseAIStart() || !configureAI(&limit))) {
                setactivepage(0); setvisualpage(0); closegraph(); return 0;
            }
            mkdir("A:\\logs"); mkdir("A:\\logs\\ai");
            locked = acquireTraining();
            if (locked || (!aiStartFresh && parallelJoin())) break;
            if (directPanel) {
                strcpy(uiMessage,"No se puede unir al coordinador. Revisa las sesiones activas.");
                error = 1; goto cleanup;
            }
            /* El coordinador publica su arquitectura despues de guardar el modelo. */
            strcpy(aiSetupNotice,"Sin coordinador compatible. Reintenta o actualiza el NAVIA anterior.");
        }
    }
    aiBatchLimit = limit;
    mkdir("A:\\logs"); mkdir("A:\\logs\\ai");
    if (!evaluation && !locked) {
        /* Un actor gestionado nunca toma el puesto del aprendiz si este cae. */
        locked = experienceMode ? 0 : acquireTraining();
        if (!locked && !parallelJoin()) {
            strcpy(uiMessage,"No se puede unir al coordinador. Usa el lanzador Windows actualizado.");
            error = 1; goto cleanup;
        }
    }
    if (interactive && !directPanel && !aiActor && aiStartFresh) {
        if (!archiveAIModel()) {
            strcpy(uiMessage,"No se pudo respaldar o hay experiencias pendientes. Datos conservados.");
            error = 1; goto cleanup;
        }
        if (aiKeyMode) newKeyLearning(nnHidden,nnWidth,aiSectorSensors);
        else if (aiNeural) newNetworkLearning(nnHidden,nnWidth); else newLearning();
        loaded = 0;
    } else loaded = aiActor ? (parallelRefreshActor() ? 1 : -1) : loadLearning(!evaluation);
    if (loaded < 0 || (aiActor && !loaded)) {
        strcpy(uiMessage,"Checkpoint invalido. Se conserva la tabla en disco."); error = 1; goto cleanup;
    }
    if (evaluation && !loaded) {
        strcpy(uiMessage,"Falta el modelo seleccionado. Entrena NAVIA antes de evaluar.");
        error = 1; goto cleanup;
    }
    if (interactive && !directPanel && !aiStartFresh && !loaded) {
        strcpy(uiMessage,"No existe esa IA guardada. Inicia de cero o elige otra arquitectura.");
        error = 1; goto cleanup;
    }
    if (!evaluation && !loadCurriculum(loaded)) {
        strcpy(uiMessage,"Estado del curriculum invalido. Se conservan modelos y datos.");
        error = 1; goto cleanup;
    }
    if (!initializeWorld()) { sprintf(uiMessage,"NAVIA: %.70s",loadError); error = 1; goto cleanup; }
    if (!evaluation && !aiActor) {
        if (!parallelRecoverTransaction() || !saveLearning()) {
            strcpy(uiMessage,"No se pudo recuperar/guardar la transaccion compartida."); error = 1; goto cleanup;
        }
        parallelCoordinator = 1;
        if (!parallelPublishCoordinator()) { error = 1; goto cleanup; }
        if (interactive && !directPanel && !saveAISetup(limit)) {
            strcpy(uiMessage,"Modelo guardado; no se pudo guardar SETUP.CFG."); error = 1; goto cleanup;
        }
    }
    if (aiActor) aiRng ^= aiSessionToken+((unsigned long)aiSessionSlot*2654435761UL);
    if (aiVisual && !graphicsReady) {
        graphicsReady = openAIGraphics();
        if (!graphicsReady) { strcpy(uiMessage,"No se pudo iniciar BGI."); error = 1; goto cleanup; }
    }
    if (!aiVisual) printf("NAVIA: %lu episodios previos. ESC o STOP.AI: guardar y salir.\n",learning.episodes);
    initialEpisodes = learning.episodes;
    ran = 1;
    while ((!limit || done < limit) && !aiStop) {
        if (!evaluation && !aiActor && fileExists(stopPath)) { remove(stopPath); aiStop = 1; break; }
        parallelTick(); if (aiStop) break;
        exploration = evaluation ? 0.0f : epsilonFor(learning.episodes);
        displayEpisode = evaluation ? done+1UL : learning.episodes+1UL;
        if (evaluation) {
            aiRng = 900001UL+done*7919UL;
            result = runEpisode(0,randomPolicy,(unsigned int)(5003UL+done*101UL));
        } else result = runEpisode(1,0,(unsigned int)(aiRandom() >> 8));
        if (aiActor && !parallelSend(&result)) { error = 1; break; }
        if (result.interrupted) break;
        ++done; totalRocks += (unsigned long)result.rocks; totalPoints += (unsigned long)result.points;
        aiBatchDone = done;
        totalReward += result.reward; deaths += result.dead;
        totalSeconds += result.seconds; totalShots += result.shots;
        totalDodges += (unsigned long)result.avoided; totalEmpty += ammoDepletions;
        if (!evaluation && !aiActor) {
            ++learning.episodes;
            if ((unsigned long)result.rocks > learning.bestKills) learning.bestKills = (unsigned long)result.rocks;
            if (!logEpisode(&result)) { error = 1; break; }
            if (learning.episodes % AI_SAVE_EVERY == 0UL && !saveLearning()) { error = 1; break; }
        }
        if (!aiVisual && done%25UL == 0UL)
            printf("EP %lu | rocas %ld | puntos %ld | R %.3f | eps %.3f\n",
                evaluation ? done : learning.episodes,result.rocks,result.points,result.reward,exploration);
    }
    /* El ultimo lote puede tener menos de 100 decisiones; confirmarlo al salir. */
    if (aiActor && !error && !parallelFinish()) error = 1;
    if (experienceMode && !error && !aiParallelError && !parallelWriteDone(done)) error = 1;
    /* El aprendiz sigue vivo despues de su lote mientras otros aportan.
       Esc en el coordinador propaga parada; aun asi confirma los lotes pendientes. */
    if (parallelCoordinator) {
        if (!aiStop && (parallelActors() || parallelPending() || parallelLaunching())) {
            printf("COORDINADOR: lote propio terminado; sigue atendiendo actores.\n"); fflush(stdout);
        }
        while (!error && !aiParallelError && (parallelActors() || parallelPending() || parallelLaunching())) {
            pollAIKeys(); parallelTick(); serviceLiveView();
            if (aiVisual && gameMillis()-aiLastFrame >= 500UL) { drawAIFrame(); aiLastFrame = gameMillis(); }
            delay(10);
        }
    }
    if (aiParallelError) error = 1;
    if (!evaluation && !aiActor && !error && !saveLearning()) error = 1;
    if (!evaluation && !aiActor && !error) {
        /* Releer lo guardado comprueba bytes/checksum, no solo fwrite/rename. */
        unsigned long expectedChecksum = learning.checksum;
        if (!readTrainingModel(modelPath()) || learning.checksum != expectedChecksum) error = 1;
    }
    if (error) strcpy(uiMessage,aiParallelError ?
        "Error en colas/transaccion o escritura. Pendientes conservados." :
        "Error al escribir aprendizaje o metricas. Revisa logs/ai.");
cleanup:
    if (parallelCoordinator) { parallelStopping = 1; parallelPublishCoordinator(); }
    parallelLeave();
    if (aiLiveWanted) requestLiveView(); /* Cerrar tambien al mostrar el resumen. */
    if (locked) remove(lockPath); /* Conservar la posibilidad de iniciar otro lote al revisar el informe. */
    if (ran && !evaluation && !aiActor) summarizeAISession(done,initialEpisodes,totalRocks,totalPoints,
        deaths,totalShots,totalReward,totalSeconds,error,graphicsReady && interactive);
    if (graphicsReady) {
        if (interactive && (!ran || aiActor || evaluation)) {
            if (!error) sprintf(uiMessage,aiActor ? "Actor: %lu episodios enviados | Modelo %lu" :
                "Propios %lu | Total compartido %lu",done,learning.episodes);
            showAIMessage(error ? "ERROR" : (aiStop ? "DETENIDO Y GUARDADO" : "LOTE TERMINADO"),uiMessage);
        }
        setactivepage(0); setvisualpage(0); closegraph();
    }
    if (error) printf("%s\n",uiMessage);
    if (done) printf("%s n=%lu mean_kills=%.3f mean_points=%.3f death_rate=%.3f mean_reward=%.4f\n",
        evaluation ? (randomPolicy ? "RANDOM" : "EVAL") : "TRAIN",done,(float)totalRocks/done,
        (float)totalPoints/done,(float)deaths/done,totalReward/done);
    if (done) printf("CALIDAD segundos=%.3f esquivas=%.3f disparos=%.3f vaciados=%.3f\n",
        totalSeconds/done,(float)totalDodges/done,(float)totalShots/done,(float)totalEmpty/done);
    if (ran && !evaluation) printf("Guardados %lu episodios; nuevos %lu; decisiones %lu.\n",
        learning.episodes,learning.episodes-initialEpisodes,learning.decisions);
    if (ran && !evaluation) printf("PARALELO rol=%s sesion=%d propios=%lu importados=%lu experiencias=%lu remotas=%lu global=%lu\n",
        aiActor ? "ACTOR" : "COORD",aiSessionSlot,done,parallelImported,parallelProduced,
        parallelImportedDecisions,learning.episodes);
    if (ran && aiActor) printf("LOTES enviados=%lu sincronizaciones=%lu umbral=%d\n",
        parallelSentBatches,parallelRefreshes,PAR_SYNC_DECISIONS);
    return error ? 1 : 0;
}
