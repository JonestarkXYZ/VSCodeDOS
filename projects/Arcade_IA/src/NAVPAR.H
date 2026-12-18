#ifndef NAVPAR_H
#define NAVPAR_H

/* Experiencias off-policy: un lote publicado y otro en preparacion por actor.
   Solo el aprendiz escribe pesos; los recibos identifican commits completos. */
#define PAR_SLOTS 16
#define PAR_SYNC_DECISIONS 100
#define PAR_RESULTS 100
/* Se publica entre partidas: admitir la ultima partida completa de hasta 500 pasos. */
#define PAR_CAPACITY (AI_EPISODE_STEPS/AI_STEPS+PAR_SYNC_DECISIONS)
#define PAR_KEY_CAPACITY 128
/* V10 envia tambien durante una partida: buffer continuo menor de 64 KiB. */
static KeyExperience far parallelKeyExperience[PAR_KEY_CAPACITY];
struct ParallelBatch {
    char magic[8];
    unsigned long session, sequence, count;
    int neural, hidden, width, ammo;
    float epsilon;
    EpisodeResult result;
    unsigned long checksum;
};
struct ParallelAck { char magic[8]; unsigned long session, sequence, checksum; };
struct ParallelCoordinator {
    char magic[8];
    unsigned long session;
    int slot, neural, hidden, width, stopping;
    unsigned long checksum;
};
struct ParallelTransaction {
    char magic[8];
    unsigned long session, sequence, before, after;
    int slot, neural, hidden, width;
    unsigned long checksum;
};
struct ParallelGroup {
    char magic[8];
    unsigned long session, sequence, count;
    int neural, hidden, width, results;
    unsigned long checksum;
};
struct ParallelResult {
    EpisodeResult result;
    unsigned int end;
    int ammo;
    float epsilon;
};
static Experience far parallelExperience[PAR_CAPACITY];
static ParallelResult far parallelResults[PAR_RESULTS];
static ParallelBatch parallelBatch;
static ParallelGroup parallelGroup;
static int parallelResultCount, parallelGrouped;
static unsigned long parallelPendingSequence, parallelSentBatches, parallelRefreshes;
static unsigned long parallelCount, parallelSequence = 1UL, parallelLastPoll;
/* Recibos independientes del ACK: contrastan produccion e importacion.
   Solo ulong en el protocolo nuevo para compartir el layout con Windows. */
struct ParallelAudit {
    char magic[8];
    unsigned long session, sequence, episodes, decisions, checksum;
};
struct ParallelRequest {
    char magic[8];
    unsigned long session, serial, workers, samples, hidden, width, model, checksum;
};
struct ParallelSummary {
    char magic[8];
    unsigned long session, groups, workers, verified, expected, imported, decisions, failed, checksum;
};
static ParallelAudit far parallelAudits[PAR_SLOTS];
static unsigned long parallelRequestSerial;
static unsigned long parallelCoordinatorSeen;
static unsigned long parallelRemoteRocks, parallelRemotePoints, parallelRemoteDeaths, parallelRemoteShots;
static float parallelRemoteReward, parallelRemoteSeconds;
static unsigned long parallelImported, parallelImportedDecisions;
static unsigned long parallelProduced;
static int parallelCoordinator, parallelStopping, parallelPollSlot = 1;
static const char parallelCoordPath[] = "A:\\logs\\ai\\COORD.DAT";
static const char parallelTxnPath[] = "A:\\logs\\ai\\APPLY.TXN";

/* La geometria y los tipos son parte del contrato, aunque el layout coincida. */
static const char *parallelCoordMagic() { return aiSectorSensors ? "NAVCOOR7" : (aiKeyMode ? "NAVCOOR6" : "NAVCOOR5"); }
static const char *parallelKeyMagic() { return aiSectorSensors ? "NAVEXP06" : "NAVEXP05"; }

static void parallelPath(char *path, int slot, const char *name) {
    sprintf(path,"A:\\logs\\ai\\W%02d\\%s",slot,name);
}

/* El checksum es siempre el ultimo campo de estas cabeceras. */
static unsigned long parallelStructChecksum(const void *value, unsigned int size) {
    return hashBytes(2166136261UL,value,size-sizeof(unsigned long));
}

static int parallelRead(const char *path, void *value, unsigned int size) {
    FILE *file = fopen(path,"rb");
    int ok;
    if (!file) return 0;
    ok = fread(value,size,1,file) == 1;
    ok = ok && fgetc(file) == EOF && !ferror(file); fclose(file); return ok;
}

static int parallelPublish(const char *path, const char *temporary, const void *value, unsigned int size) {
    FILE *file = fopen(temporary,"wb");
    int ok;
    if (!file) return 0;
    ok = fwrite(value,size,1,file) == 1;
    if (fclose(file) != 0) ok = 0;
    if (!ok) return 0;
    if (fileExists(path) && trainingRemove(path) != 0) return 0;
    return trainingRename(temporary,path) == 0;
}

static int parallelReadCoordinator(ParallelCoordinator *value) {
    if (!parallelRead(parallelCoordPath,value,sizeof(*value)) ||
        (memcmp(value->magic,"NAVCOOR3",8) && memcmp(value->magic,"NAVCOOR4",8) && memcmp(value->magic,"NAVCOOR5",8) && memcmp(value->magic,"NAVCOOR6",8) && memcmp(value->magic,"NAVCOOR7",8)) || value->slot < 0 || value->slot > PAR_SLOTS ||
        value->neural < 0 || value->neural > 1 ||
        (value->neural && (value->hidden < 1 || value->hidden > 3 || value->width < 4 || value->width > 16))) return 0;
    return value->checksum == parallelStructChecksum(value,sizeof(*value));
}

static int parallelOwnerAlive(const ParallelCoordinator *value) {
    char path[80], owner[16];
    unsigned long identity[2];
    if (!parallelRead(lockPath,owner,sizeof(owner)) || memcmp(owner,"NAVLOCK1",8)) return 0;
    memcpy(identity,owner+8,sizeof(identity));
    if (identity[0] != (unsigned long)value->slot || identity[1] != value->session) return 0;
    if (!value->slot) return 1; /* Ejecucion DOS directa, sin supervisor Windows. */
    parallelPath(path,value->slot,"HOST.LCK"); return fileExists(path);
}

static int parallelPublishCoordinator() {
    ParallelCoordinator value;
    memset(&value,0,sizeof(value)); memcpy(value.magic,aiKeyMode ? parallelCoordMagic() : (aiNeural && aiShortSensors ? "NAVCOOR5" : (aiNeural && nnBounded ? "NAVCOOR4" : "NAVCOOR3")),8);
    value.session = aiSessionToken; value.slot = aiSessionSlot; value.neural = aiNeural;
    value.hidden = nnHidden; value.width = nnWidth; value.stopping = parallelStopping;
    value.checksum = parallelStructChecksum(&value,sizeof(value));
    return parallelPublish(parallelCoordPath,"A:\\logs\\ai\\COORD.TMP",&value,sizeof(value));
}

static int parallelJoin() {
    ParallelCoordinator value;
    char path[80];
    FILE *file; int attempt;
    if (!aiSessionSlot) return 0;
    /* El primer join tambien puede coincidir con la publicacion por rename. */
    for (attempt = 0; attempt < 100; ++attempt) {
        if (parallelReadCoordinator(&value)) break;
        delay(10);
    }
    if (attempt == 100 || value.stopping || !parallelOwnerAlive(&value)) return 0;
    /* Un actor corto no puede interpretar experiencias de sensores de 360. */
    if (value.neural && memcmp(value.magic,parallelCoordMagic(),8)) return 0;
    if (aiExpectedCoordinator && value.session != aiExpectedCoordinator) return 0;
    parallelCoordinatorSeen = gameMillis();
    aiActor = 1; aiNeural = value.neural;
    aiSectorSensors = !memcmp(value.magic,"NAVCOOR7",8);
    aiKeyMode = aiSectorSensors || !memcmp(value.magic,"NAVCOOR6",8);
    nnBounded = aiKeyMode || !memcmp(value.magic,"NAVCOOR5",8); aiShortSensors = nnBounded;
    if (aiNeural) networkShape(value.hidden,value.width);
    parallelPath(path,aiSessionSlot,"ACTOR.ON"); file = fopen(path,"w");
    if (!file) { aiActor = 0; return 0; }
    fprintf(file,"%lu\n",aiSessionToken);
    if (fclose(file) != 0) { aiActor = 0; return 0; }
    return 1;
}

static unsigned long parallelBatchChecksum(ParallelBatch *header) {
    unsigned long hash = parallelStructChecksum(header,sizeof(*header));
    const unsigned char far *bytes = (const unsigned char far *)parallelExperience;
    unsigned int i, size = (unsigned int)header->count*sizeof(Experience);
    for (i = 0; i < size; ++i) { hash ^= bytes[i]; hash *= 16777619UL; }
    return hash;
}

static int parallelAcknowledged(int slot, unsigned long session, unsigned long sequence) {
    char path[80]; ParallelAck ack;
    parallelPath(path,slot,"ACK.DAT");
    return parallelRead(path,&ack,sizeof(ack)) && !memcmp(ack.magic,"NAVACK01",8) &&
        ack.session == session && ack.sequence >= sequence &&
        ack.checksum == parallelStructChecksum(&ack,sizeof(ack));
}

static int parallelRemoveBatch(int slot, const char *name, unsigned long session, unsigned long sequence) {
    char path[80], magic[8];
    unsigned long identity[2];
    FILE *file; int ok;
    parallelPath(path,slot,name);
    file = fopen(path,"rb"); if (!file) return !fileExists(path);
    ok = fread(magic,sizeof(magic),1,file) == 1 && fread(identity,sizeof(identity),1,file) == 1;
    fclose(file);
    if (!ok) return 0;
    /* La cabecera comun permite conservar un lote posterior a una recuperacion. */
    if (identity[0] != session || identity[1] != sequence) return 1;
    return trainingRemove(path) == 0;
}

static int parallelAcknowledge(int slot, unsigned long session, unsigned long sequence) {
    ParallelAck ack;
    ParallelAck previous;
    char path[80], temporary[80];
    memset(&ack,0,sizeof(ack)); memcpy(ack.magic,"NAVACK01",8);
    ack.session = session; ack.sequence = sequence; ack.checksum = parallelStructChecksum(&ack,sizeof(ack));
    parallelPath(path,slot,"ACK.DAT"); parallelPath(temporary,slot,"ACK.TMP");
    if (!(parallelRead(path,&previous,sizeof(previous)) && !memcmp(previous.magic,"NAVACK01",8) &&
          previous.session == session && previous.sequence > sequence &&
          previous.checksum == parallelStructChecksum(&previous,sizeof(previous)))) {
        if (!parallelPublish(path,temporary,&ack,sizeof(ack))) return 0;
    }
    return parallelRemoveBatch(slot,"READY.DAT",session,sequence) &&
           parallelRemoveBatch(slot,"NEXT.DAT",session,sequence);
}

/* El registro enlaza la confirmacion con el checksum realmente guardado.
   Si el proceso cae despues del rename del modelo, no se aplica el lote dos veces. */
static int parallelRecoverTransaction() {
    ParallelTransaction value;
    if (!fileExists(parallelTxnPath)) return 1;
    if (!parallelRead(parallelTxnPath,&value,sizeof(value)) || memcmp(value.magic,aiSectorSensors ? "NAVTXN02" : "NAVTXN01",8) ||
        value.slot < 1 || value.slot > PAR_SLOTS || value.neural != aiNeural ||
        (aiNeural && (value.hidden != nnHidden || value.width != nnWidth)) ||
        value.checksum != parallelStructChecksum(&value,sizeof(value))) return 0;
    if (learning.checksum == value.after) {
        if (!parallelAcknowledge(value.slot,value.session,value.sequence)) return 0;
    } else if (learning.checksum != value.before) return 0;
    return remove(parallelTxnPath) == 0;
}

static unsigned long parallelModelChecksum() {
    NeuralHeader header;
    learning.rng = aiRng;
    if (!aiNeural) return tableChecksum(learning);
    header.progress = learning; header.hidden = nnHidden; header.width = nnWidth;
    header.parameters = nnParameters; return networkChecksum(header);
}

static unsigned long parallelGroupChecksum() {
    unsigned long hash = parallelStructChecksum(&parallelGroup,sizeof(parallelGroup));
    const unsigned char far *bytes = aiKeyMode ? (const unsigned char far *)parallelKeyExperience : (const unsigned char far *)parallelExperience;
    unsigned int i, size = (unsigned int)parallelGroup.count*(aiKeyMode ? sizeof(KeyExperience) : sizeof(Experience));
    for (i = 0; i < size; ++i) { hash ^= bytes[i]; hash *= 16777619UL; }
    bytes = (const unsigned char far *)parallelResults;
    size = parallelGroup.results*sizeof(ParallelResult);
    for (i = 0; i < size; ++i) { hash ^= bytes[i]; hash *= 16777619UL; }
    return hash;
}

static int parallelLoadBatch(int slot) {
    char path[80], magic[8]; FILE *file;
    unsigned int i, previous = 0; int ok;
    Experience item;
    KeyExperience keyItem;
    ParallelResult entry;
    parallelPath(path,slot,"READY.DAT"); file = fopen(path,"rb");
    if (!file) { parallelPath(path,slot,"NEXT.DAT"); file = fopen(path,"rb"); }
    if (!file) return 0;
    ok = fread(magic,sizeof(magic),1,file) == 1 && fseek(file,0L,SEEK_SET) == 0;
    parallelGrouped = ok && (!memcmp(magic,"NAVEXP06",8) || !memcmp(magic,"NAVEXP05",8) || !memcmp(magic,"NAVEXP04",8) || !memcmp(magic,"NAVEXP03",8) || !memcmp(magic,"NAVEXP02",8));
    /* La arquitectura numerica igual no significa sensores iguales. */
    if (ok && aiNeural && memcmp(magic,aiKeyMode ? parallelKeyMagic() : (aiShortSensors ? "NAVEXP04" : "NAVEXP03"),8)) { fclose(file); return -1; }
    if (parallelGrouped) {
        ok = fread(&parallelGroup,sizeof(parallelGroup),1,file) == 1;
        memset(&parallelBatch,0,sizeof(parallelBatch));
        parallelBatch.session = parallelGroup.session; parallelBatch.sequence = parallelGroup.sequence;
        parallelBatch.count = parallelGroup.count; parallelBatch.neural = parallelGroup.neural;
        parallelBatch.hidden = parallelGroup.hidden; parallelBatch.width = parallelGroup.width;
        parallelResultCount = parallelGroup.results;
    } else {
        ok = ok && !memcmp(magic,"NAVEXP01",8) && fread(&parallelBatch,sizeof(parallelBatch),1,file) == 1;
        parallelResultCount = 1;
    }
    if (!ok || !parallelBatch.count || parallelResultCount < (aiKeyMode ? 0 : 1) || parallelResultCount > PAR_RESULTS ||
        parallelBatch.count > (aiKeyMode ? PAR_KEY_CAPACITY : PAR_CAPACITY) || parallelBatch.neural != aiNeural ||
        (aiNeural && (parallelBatch.hidden != nnHidden || parallelBatch.width != nnWidth)) ||
        (!parallelGrouped && (parallelBatch.ammo < 0 || parallelBatch.ammo > AMMO_CAPACITY ||
        parallelBatch.result.interrupted < 0 || parallelBatch.result.interrupted > 1))) { fclose(file); return -1; }
    for (i = 0; i < parallelBatch.count; ++i) {
        if (aiKeyMode) {
            if (fread(&keyItem,sizeof(keyItem),1,file) != 1 || keyItem.mask > 31 || keyItem.terminal > 1 ||
                !(keyItem.reward >= -100.0f && keyItem.reward <= 100.0f)) { ok = 0; break; }
            for (int k = 0; k < KEY_INPUTS; ++k) if (!(keyItem.input[k] >= -1.0f && keyItem.input[k] <= 1.0f &&
                keyItem.future[k] >= -1.0f && keyItem.future[k] <= 1.0f)) { ok = 0; break; }
            if (!ok) break;
            parallelKeyExperience[i] = keyItem; continue;
        }
        if (fread(&item,sizeof(item),1,file) != 1 || item.state < 0 || item.state >= observationCount() ||
            item.next < 0 || item.next >= observationCount() || item.action < 0 || item.action >= AI_ACTIONS ||
            item.terminal < 0 || item.terminal > 1 || !(item.reward >= -100.0f && item.reward <= 100.0f)) {
            ok = 0; break;
        }
        parallelExperience[i] = item;
    }
    for (i = 0; ok && i < parallelResultCount; ++i) {
        if (parallelGrouped) ok = fread(&entry,sizeof(entry),1,file) == 1;
        else {
            memset(&entry,0,sizeof(entry)); entry.result = parallelBatch.result;
            entry.end = (unsigned int)parallelBatch.count;
            entry.ammo = parallelBatch.ammo; entry.epsilon = parallelBatch.epsilon;
        }
        if (!ok || entry.end <= previous || entry.end > parallelBatch.count ||
            entry.ammo < 0 || entry.ammo > AMMO_CAPACITY ||
            !(entry.epsilon >= 0.0f && entry.epsilon <= 1.0f) ||
            entry.result.interrupted < 0 || entry.result.interrupted > 1 ||
            (!entry.result.interrupted && !(aiKeyMode ? parallelKeyExperience[entry.end-1].terminal : parallelExperience[entry.end-1].terminal))) { ok = 0; break; }
        previous = entry.end; parallelResults[i] = entry;
    }
    ok = ok && fgetc(file) == EOF && !ferror(file); fclose(file);
    return ok && (aiKeyMode ? previous <= parallelBatch.count : previous == parallelBatch.count) && (parallelGrouped ?
        parallelGroup.checksum == parallelGroupChecksum() :
        parallelBatch.checksum == parallelBatchChecksum(&parallelBatch)) ? 1 : -1;
}

static int parallelImport(int slot) {
    ParallelTransaction transaction;
    unsigned int i;
    unsigned long beforeEpisodes = learning.episodes, beforeDecisions = learning.decisions;
    unsigned long afterEpisodes, afterDecisions, completed = 0UL;
    int loaded = parallelLoadBatch(slot), record = aiCollectTrace, savedAmmo;
    float savedEpsilon;
    Experience item;
    KeyExperience keyItem;
    ParallelResult entry;
    ParallelAudit auditValue, *audit = &auditValue;
    char receipt[80], receiptTemp[80];
    _fmemcpy(audit,&parallelAudits[slot-1],sizeof(*audit));
    if (loaded <= 0) return loaded;
    if (parallelAcknowledged(slot,parallelBatch.session,parallelBatch.sequence))
        return parallelAcknowledge(slot,parallelBatch.session,parallelBatch.sequence) ? 1 : -1;
    if (fileExists(parallelTxnPath) || !saveLearning()) return -1;
    memset(&transaction,0,sizeof(transaction)); memcpy(transaction.magic,aiSectorSensors ? "NAVTXN02" : "NAVTXN01",8);
    transaction.before = learning.checksum; transaction.slot = slot;
    transaction.session = parallelBatch.session; transaction.sequence = parallelBatch.sequence;
    transaction.neural = aiNeural; transaction.hidden = nnHidden; transaction.width = nnWidth;
    aiCollectTrace = 0;
    for (i = 0; i < parallelBatch.count; ++i) {
        if (aiKeyMode) {
            keyItem = parallelKeyExperience[i];
            updateKeyQ(keyItem.input,keyItem.mask,keyItem.reward,keyItem.future,keyItem.terminal);
        } else { item = parallelExperience[i]; updateQ(item.state,item.action,item.reward,item.next,item.terminal); }
        ++learning.decisions;
    }
    aiCollectTrace = record;
    for (i = 0; i < parallelResultCount; ++i) {
        entry = parallelResults[i];
        if (!entry.result.interrupted) {
            ++learning.episodes; ++completed;
            if ((unsigned long)entry.result.rocks > learning.bestKills)
                learning.bestKills = (unsigned long)entry.result.rocks;
        }
    }
    transaction.after = parallelModelChecksum();
    transaction.checksum = parallelStructChecksum(&transaction,sizeof(transaction));
    if (!parallelPublish(parallelTxnPath,"A:\\logs\\ai\\APPLY.TMP",&transaction,sizeof(transaction)) ||
        !saveLearning() || learning.checksum != transaction.after) return -1;
    /* Las metricas usan la municion y exploracion del actor, sin mover la nave propia. */
    savedAmmo = ammunition; savedEpsilon = exploration;
    afterEpisodes = learning.episodes; afterDecisions = learning.decisions;
    learning.episodes = beforeEpisodes; loaded = 1;
    for (i = 0; loaded && i < parallelResultCount; ++i) {
        entry = parallelResults[i];
        if (entry.result.interrupted) continue;
        ++learning.episodes; learning.decisions = beforeDecisions+entry.end;
        ammunition = entry.ammo; exploration = entry.epsilon;
        loaded = logEpisode(&entry.result);
        parallelRemoteRocks += entry.result.rocks; parallelRemotePoints += entry.result.points;
        parallelRemoteDeaths += entry.result.dead; parallelRemoteShots += entry.result.shots;
        parallelRemoteReward += entry.result.reward; parallelRemoteSeconds += entry.result.seconds;
    }
    learning.episodes = afterEpisodes; learning.decisions = afterDecisions;
    ammunition = savedAmmo; exploration = savedEpsilon;
    if (!loaded || !parallelAcknowledge(slot,parallelBatch.session,parallelBatch.sequence) ||
        remove(parallelTxnPath) != 0) return -1;
    parallelImported += completed;
    parallelImportedDecisions += parallelBatch.count;
    if (audit->session != parallelBatch.session) {
        memset(audit,0,sizeof(*audit)); memcpy(audit->magic,"NAVAUD01",8);
        audit->session = parallelBatch.session;
    }
    audit->sequence = parallelBatch.sequence;
    audit->episodes += completed; audit->decisions += parallelBatch.count;
    audit->checksum = parallelStructChecksum(audit,sizeof(*audit));
    parallelPath(receipt,slot,"IMPORT.DAT"); parallelPath(receiptTemp,slot,"IMPORT.TMP");
    if (!parallelPublish(receipt,receiptTemp,audit,sizeof(*audit))) return -1;
    _fmemcpy(&parallelAudits[slot-1],audit,sizeof(*audit));
    return 1;
}

/* La solicitud precede a la reserva Windows: evita que el aprendiz termine
   durante el arranque de las ventanas de experiencias. */
static int parallelLaunching() {
    char path[80];
    parallelPath(path,aiSessionSlot,"SPAWN.REQ"); if (fileExists(path)) return 1;
    parallelPath(path,aiSessionSlot,"SPAWN.ON"); return fileExists(path);
}

static int parallelRequestWorkers(unsigned long workers, unsigned long samples) {
    ParallelRequest value; char path[80], temporary[80];
    if (!parallelCoordinator || aiStop || !aiSessionSlot || !aiNeural || !workers ||
        workers >= PAR_SLOTS || !samples || samples > 1000000UL || parallelLaunching()) return 0;
    parallelPath(path,aiSessionSlot,"HOST.LCK"); if (!fileExists(path) || !saveLearning()) return 0;
    memset(&value,0,sizeof(value)); memcpy(value.magic,"NAVREQ01",8);
    value.session = aiSessionToken; value.serial = ++parallelRequestSerial;
    value.workers = workers; value.samples = samples;
    value.hidden = nnHidden; value.width = nnWidth; value.model = learning.checksum;
    value.checksum = parallelStructChecksum(&value,sizeof(value));
    parallelPath(path,aiSessionSlot,"SPAWN.REQ"); parallelPath(temporary,aiSessionSlot,"SPAWN.TMP");
    return parallelPublish(path,temporary,&value,sizeof(value));
}

static int parallelReadSummary(ParallelSummary *value) {
    char path[80]; parallelPath(path,aiSessionSlot,"SUMMARY.DAT");
    return parallelRead(path,value,sizeof(*value)) && !memcmp(value->magic,"NAVSUM01",8) &&
        value->session == aiSessionToken && value->checksum == parallelStructChecksum(value,sizeof(*value));
}

static int parallelWriteDone(unsigned long done) {
    ParallelAudit value; char path[80], temporary[80];
    memset(&value,0,sizeof(value)); memcpy(value.magic,"NAVDONE1",8);
    value.session = aiSessionToken; value.sequence = parallelSequence-1UL;
    value.episodes = done; value.decisions = parallelProduced;
    value.checksum = parallelStructChecksum(&value,sizeof(value));
    parallelPath(path,aiSessionSlot,"DONE.DAT"); parallelPath(temporary,aiSessionSlot,"DONE.TMP");
    return parallelPublish(path,temporary,&value,sizeof(value));
}

static int parallelActors() {
    int slot, count = 0; char path[80];
    for (slot = 1; slot <= PAR_SLOTS; ++slot) {
        parallelPath(path,slot,"ACTOR.ON"); if (!fileExists(path)) continue;
        parallelPath(path,slot,"HOST.LCK"); if (fileExists(path)) ++count;
    }
    return count;
}

static int parallelPending() {
    int slot; char path[80];
    for (slot = 1; slot <= PAR_SLOTS; ++slot) {
        parallelPath(path,slot,"READY.DAT"); if (fileExists(path)) return 1;
        parallelPath(path,slot,"NEXT.DAT"); if (fileExists(path)) return 1;
    }
    return 0;
}

static void parallelTick() {
    unsigned long now;
    ParallelCoordinator value;
    int i, status;
    if (!parallelCoordinator && !aiActor) return;
    now = gameMillis(); if (now-parallelLastPoll < 250UL) return;
    parallelLastPoll = now;
    if (aiActor) {
        if (parallelReadCoordinator(&value)) {
            parallelCoordinatorSeen = now;
            if (value.stopping) aiStop = 1;
            if (!parallelOwnerAlive(&value) || (aiExpectedCoordinator && value.session != aiExpectedCoordinator))
                aiStop = aiParallelError = 1;
        } else if (aiExpectedCoordinator && (!fileExists(lockPath) || now-parallelCoordinatorSeen > 3000UL)) {
            /* COORD se publica por rename: una ausencia corta no es una caida. */
            aiStop = aiParallelError = 1;
        }
        return;
    }
    if (fileExists(stopPath)) { remove(stopPath); aiStop = 1; }
    if (aiStop) parallelStopping = 1;
    if (!parallelPublishCoordinator()) { aiParallelError = aiStop = 1; return; }
    if (aiPaused && !parallelStopping) return;
    /* Un lote por visita, en ronda: evita favorecer al actor de menor numero. */
    for (i = 0; i < PAR_SLOTS; ++i) {
        status = parallelImport(parallelPollSlot);
        parallelPollSlot = parallelPollSlot%PAR_SLOTS+1;
        if (status < 0) aiParallelError = aiStop = 1;
        if (status) break;
    }
}

static int parallelRefreshActor() {
    unsigned long rng = aiRng;
    int attempt, ok = 0;
    /* Un guardado rota principal/copia; una ausencia transitoria no es corrupcion. */
    for (attempt = 0; attempt < 100 && !ok; ++attempt) {
        ok = readTrainingModel(modelPath()) || readTrainingModel(modelBackup());
        if (!ok) delay(10);
    }
    aiRng = rng; return ok;
}

static void parallelRecord(int observation, int action, float reward, int next, int terminal) {
    Experience item;
    if (parallelCount == PAR_CAPACITY) { aiParallelError = aiStop = 1; return; }
    item.state = observation; item.action = action; item.reward = reward; item.next = next; item.terminal = terminal;
    parallelExperience[parallelCount++] = item;
    ++parallelProduced;
}

static void parallelRecordKey(const float *input, unsigned int mask, float reward, const float *future, int terminal) {
    KeyExperience item;
    if (parallelCount == PAR_KEY_CAPACITY) { aiParallelError = aiStop = 1; return; }
    memcpy(item.input,input,sizeof(item.input)); memcpy(item.future,future,sizeof(item.future));
    item.mask = mask; item.reward = reward; item.terminal = terminal;
    parallelKeyExperience[parallelCount++] = item; ++parallelProduced;
}

static int parallelPublishBatch(const EpisodeResult *result) {
    char path[80], temporary[80]; FILE *file;
    unsigned int i; int ok; Experience item;
    if (!parallelCount) return 1;
    parallelPath(path,aiSessionSlot,"READY.DAT"); if (fileExists(path)) return 0;
    memset(&parallelBatch,0,sizeof(parallelBatch)); memcpy(parallelBatch.magic,"NAVEXP01",8);
    parallelBatch.session = aiSessionToken; parallelBatch.sequence = parallelSequence;
    parallelBatch.count = parallelCount; parallelBatch.neural = aiNeural;
    parallelBatch.hidden = nnHidden; parallelBatch.width = nnWidth;
    parallelBatch.ammo = ammunition; parallelBatch.epsilon = exploration; parallelBatch.result = *result;
    parallelBatch.checksum = parallelBatchChecksum(&parallelBatch);
    parallelPath(temporary,aiSessionSlot,"BATCH.TMP"); file = fopen(temporary,"wb"); if (!file) return 0;
    ok = fwrite(&parallelBatch,sizeof(parallelBatch),1,file) == 1;
    for (i = 0; ok && i < parallelCount; ++i) {
        item = parallelExperience[i]; ok = fwrite(&item,sizeof(item),1,file) == 1;
    }
    if (fclose(file) != 0) ok = 0;
    return ok && rename(temporary,path) == 0;
}

/* NAVEXP01/02 conservan colas tabulares. NAVEXP04 identifica la red corta;
   NAVEXP03 sigue representando sensores antiguos, con la misma estructura. */
static int parallelPublishGroup(const char *name) {
    char path[80], temporary[80]; FILE *file;
    unsigned int i; int ok;
    Experience item; KeyExperience keyItem; ParallelResult entry;
    parallelPath(path,aiSessionSlot,name); if (fileExists(path)) return 0;
    memset(&parallelGroup,0,sizeof(parallelGroup)); memcpy(parallelGroup.magic,aiKeyMode ? parallelKeyMagic() : (aiNeural && aiShortSensors ? "NAVEXP04" : "NAVEXP03"),8);
    parallelGroup.session = aiSessionToken; parallelGroup.sequence = parallelSequence;
    parallelGroup.count = parallelCount; parallelGroup.neural = aiNeural;
    parallelGroup.hidden = nnHidden; parallelGroup.width = nnWidth;
    parallelGroup.results = parallelResultCount; parallelGroup.checksum = parallelGroupChecksum();
    parallelPath(temporary,aiSessionSlot,"BATCH.TMP"); file = fopen(temporary,"wb"); if (!file) return 0;
    ok = fwrite(&parallelGroup,sizeof(parallelGroup),1,file) == 1;
    for (i = 0; ok && i < parallelCount; ++i) {
        if (aiKeyMode) { keyItem = parallelKeyExperience[i]; ok = fwrite(&keyItem,sizeof(keyItem),1,file) == 1; }
        else { item = parallelExperience[i]; ok = fwrite(&item,sizeof(item),1,file) == 1; }
    }
    for (i = 0; ok && i < parallelResultCount; ++i) {
        entry = parallelResults[i]; ok = fwrite(&entry,sizeof(entry),1,file) == 1;
    }
    if (fclose(file) != 0) ok = 0;
    return ok && trainingRename(temporary,path) == 0;
}

static int parallelReceive() {
    char path[80];
    if (!parallelPendingSequence) return 1;
    parallelPath(path,aiSessionSlot,"READY.DAT"); if (fileExists(path)) return 1;
    if (!parallelAcknowledged(aiSessionSlot,aiSessionToken,parallelPendingSequence)) return 0;
    if (!parallelRefreshActor()) return 0;
    parallelPendingSequence = 0UL; ++parallelRefreshes;
    return 1;
}

static int parallelWaitPending() {
    while (parallelPendingSequence) {
        if (!parallelReceive()) return 0;
        if (!parallelPendingSequence) break;
        parallelTick(); pollAIKeys(); serviceLiveView();
        if (aiVisual && gameMillis()-aiLastFrame >= 500UL) { drawAIFrame(); aiLastFrame = gameMillis(); }
        /* Al perder al aprendiz, persistir tambien el segundo lote sin tocar READY.
           El siguiente coordinador procesa READY primero y despues NEXT. */
        if (!fileExists(lockPath)) {
            if (parallelCount && (parallelResultCount || aiKeyMode) && parallelPublishGroup("NEXT.DAT")) {
                parallelCount = 0UL; parallelResultCount = 0;
            }
            return 0;
        }
        delay(10);
    }
    return 1;
}

static int parallelFlush() {
    if (!parallelWaitPending()) return 0;
    if (!parallelCount) return 1;
    if (!parallelPublishGroup("READY.DAT")) return 0;
    parallelPendingSequence = parallelSequence++;
    ++parallelSentBatches; parallelCount = 0UL; parallelResultCount = 0;
    return 1;
}

static int parallelSend(const EpisodeResult *result) {
    ParallelResult entry;
    if (!parallelReceive()) return 0;
    if (!parallelCount) return 1;
    if (parallelResultCount && parallelResults[parallelResultCount-1].end == parallelCount) return 1;
    if (parallelResultCount >= PAR_RESULTS) return 0;
    memset(&entry,0,sizeof(entry)); entry.result = *result;
    entry.end = (unsigned int)parallelCount; entry.ammo = ammunition; entry.epsilon = exploration;
    parallelResults[parallelResultCount++] = entry;
    /* No esperar al primer envio: seguir simulando con el segundo buffer. */
    return parallelCount < PAR_SYNC_DECISIONS && parallelResultCount < PAR_RESULTS ? 1 : parallelFlush();
}

static int parallelFinish() {
    return parallelFlush() && parallelWaitPending();
}

static void parallelLeave() {
    char path[80];
    if (aiActor) { parallelPath(path,aiSessionSlot,"ACTOR.ON"); remove(path); }
}

#endif
