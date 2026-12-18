#define NAVIA_ENTRY naviaEntry
#include "NAVIA.CPP"
#undef NAVIA_ENTRY

/* Recuperacion real de modelos y confirmaciones en un montaje descartable. */
static FILE *report;
static int failures;
static void checkResult(int condition, int line) {
    if (!condition) { ++failures; fprintf(report,"FAIL linea %d\n",line); }
}
#define CHECK(c) checkResult(!!(c),__LINE__)

/* Teclado BIOS del DOS invitado: recorre los formularios reales sin hooks host. */
static void queueTestKey(int key) {
    union REGS input, output;
    memset(&input,0,sizeof(input)); input.h.ah = 5;
    /* getch distingue ASCII de teclas extendidas por el scan code BIOS. */
    input.x.cx = key >= 256 ? (key-256)<<8 : key | 0x1000;
    int86(0x16,&input,&output);
}

static void checkSessionSetup() {
    ParallelRequest request; char path[80]; unsigned long checksum;
    int shift;
    fprintf(report,"setup: inicio\n"); fflush(report);
    remove("A:\\logs\\ai\\W02\\READY.DAT");
    aiActor = aiParallelError = aiStop = 0; aiSessionSlot = 1; aiSessionToken = 101UL;
    newNetworkLearning(1,4); learning.episodes = 7UL; learning.decisions = 99UL;
    CHECK(acquireTraining() && loadCurriculum(0) && saveLearning()); checksum = learning.checksum;
    fprintf(report,"setup: modelo guardado\n"); fflush(report);
    aiStartFresh = 1; CHECK(saveAISetup(88UL));
    aiStartFresh = 0; strcpy(aiCountText,"1"); loadAISetup();
    CHECK(aiStartFresh == 1 && !strcmp(aiCountText,"88") && !strcmp(aiHiddenText,"1") && !strcmp(aiWidthText,"4"));
    CHECK(archiveAIModel());
    fprintf(report,"setup: archivo respaldado\n"); fflush(report);
    CHECK(readNetwork("A:\\logs\\ai\\R0000065\\C104.Q") && learning.checksum == checksum && learning.episodes == 7UL);
    CHECK(!archiveAIModel()); /* No pisar el respaldo al repetir una identidad. */
    newNetworkLearning(1,4); CHECK(loadCurriculum(0) && saveLearning() && learning.episodes == 0UL);
    CHECK(aiCurriculum.base == 0UL && aiCurriculum.seed == 0UL);
    parallelCoordinator = 1; CHECK(parallelPublishCoordinator());
    aiSessionSlot = 2; aiSessionToken = 202UL; aiExpectedCoordinator = 999UL;
    CHECK(!parallelJoin() && !aiActor);
    aiExpectedCoordinator = 101UL; CHECK(parallelJoin() && aiActor); parallelLeave();
    aiExpectedCoordinator = 0UL; aiSessionSlot = 1; aiSessionToken = 101UL; aiActor = 0;
    CHECK(openAIGraphics()); aiVisual = 1;
    fprintf(report,"formularios: BGI abierto\n"); fflush(report);
    queueTestKey('2'); queueTestKey(13); CHECK(chooseAIStart() && aiStartFresh);
    fprintf(report,"formularios: cero elegido\n"); fflush(report);
    queueTestKey('1'); queueTestKey(13); CHECK(chooseAIStart() && !aiStartFresh);
    queueTestKey(27); CHECK(!chooseAIStart());
    /* Reproducir una pulsacion corta: el evento sigue en la cola, pero Shift
       ya no esta pulsado cuando pollAIKeys lo consume. */
    shift = peekb(0x40,0x17); pokeb(0x40,0x17,shift & ~3);
    queueTestKey(14);
    queueTestKey(8); queueTestKey('2'); queueTestKey(9);
    queueTestKey(8); queueTestKey(8); queueTestKey(8); queueTestKey('3'); queueTestKey(13);
    pollAIKeys(); pokeb(0x40,0x17,shift);
    fprintf(report,"formularios: peticion creada\n"); fflush(report);
    CHECK(parallelLaunching()); parallelPath(path,1,"SPAWN.REQ");
    CHECK(parallelRead(path,&request,sizeof(request)) && !memcmp(request.magic,"NAVREQ01",8) &&
        request.session == 101UL && request.workers == 2UL && request.samples == 3UL &&
        request.hidden == 1UL && request.width == 4UL && request.checksum == parallelStructChecksum(&request,sizeof(request)));
    CHECK(!parallelRequestWorkers(1UL,2UL)); CHECK(remove(path) == 0);
    /* F2 llega como tecla extendida y debe editar/publicar los mismos campos. */
    queueTestKey(256+60); queueTestKey(8); queueTestKey('3'); queueTestKey(9);
    queueTestKey(8); queueTestKey(8); queueTestKey(8); queueTestKey('4'); queueTestKey(13);
    pollAIKeys();
    CHECK(parallelRead(path,&request,sizeof(request)) && request.serial == 2UL &&
        request.workers == 3UL && request.samples == 4UL);
    CHECK(remove(path) == 0);
    queueTestKey(256+60); queueTestKey(27); pollAIKeys(); CHECK(!parallelLaunching() && !aiStop);
    /* Un actor recibe el aviso sin publicar solicitudes ni detenerse. */
    aiActor = 1; queueTestKey(14); queueTestKey(13); pollAIKeys();
    CHECK(!parallelLaunching() && !aiStop); aiActor = 0;
    closegraph(); aiVisual = 0; CHECK(remove(lockPath) == 0);
    fprintf(report,"inicio=GUARDADA/CERO preferencias=OK respaldo=OK atajo=CTRL_SHIFT_N/F2 Shift_liberado=OK formulario=OK\n");
}

static int publishTest(unsigned long sequence, int interrupted) {
    EpisodeResult result;
    int ok;
    memset(&result,0,sizeof(result)); result.interrupted = interrupted;
    result.dead = 1; result.reward = -0.2499f; result.seconds = 1.0f; result.shots = 1UL;
    aiSessionSlot = 2; aiSessionToken = 202UL; parallelSequence = sequence; parallelCount = 0UL;
    parallelRecord(0,1,-0.2499f,0,1);
    ok = parallelPublishBatch(&result);
    aiSessionSlot = 1; aiSessionToken = 101UL;
    return ok;
}

static int stageTransaction(unsigned long sequence, int apply) {
    ParallelTransaction value;
    Experience item;
    ParallelResult entry;
    unsigned int i;
    unsigned long before = learning.checksum;
    memset(&value,0,sizeof(value)); memcpy(value.magic,"NAVTXN01",8);
    value.slot = 2; value.session = 202UL; value.sequence = sequence;
    value.before = before; value.neural = 0; value.hidden = nnHidden; value.width = nnWidth;
    if (apply) {
        if (parallelLoadBatch(2) != 1) return 0;
        for (i = 0; i < parallelBatch.count; ++i) {
            item = parallelExperience[i]; updateQ(item.state,item.action,item.reward,item.next,item.terminal);
            ++learning.decisions;
        }
        for (i = 0; i < parallelResultCount; ++i) {
            entry = parallelResults[i]; if (!entry.result.interrupted) ++learning.episodes;
        }
        value.after = parallelModelChecksum();
    } else value.after = before^0xFFFFUL;
    value.checksum = parallelStructChecksum(&value,sizeof(value));
    return parallelPublish(parallelTxnPath,"A:\\logs\\ai\\APPLY.TMP",&value,sizeof(value)) && (!apply || saveLearning());
}

int main() {
    FILE *file;
    EpisodeResult result;
    int i;
    unsigned long checksum, decisions;
    float q;
    ParallelCoordinator coordinator;
    mkdir("A:\\logs\\ai"); mkdir("A:\\logs\\ai\\W01"); mkdir("A:\\logs\\ai\\W02");
    report = fopen("A:\\logs\\PARTEST.LOG","w"); if (!report) return 1;
    setbuf(report,NULL); /* No consumir otro buffer near mientras BGI esta activo. */
    aiSessionSlot = 1; aiSessionToken = 101UL;
    file = fopen("A:\\logs\\ai\\W01\\HOST.LCK","w");
    if (file) { fputs("host de prueba",file); fclose(file); }
    newLearning(); CHECK(saveLearning()); CHECK(acquireTraining());
    CHECK(parallelPublishCoordinator() && parallelReadCoordinator(&coordinator) && parallelOwnerAlive(&coordinator));
    CHECK(publishTest(1UL,0)); CHECK(parallelLoadBatch(2) == 1);
    CHECK(parallelBatch.count == 1UL && parallelBatch.sequence == 1UL);
    CHECK(parallelImport(2) == 1);
    CHECK(learning.episodes == 1UL && learning.decisions == 1UL && qValues[0][1] < 0.0f);
    CHECK(parallelAcknowledged(2,202UL,1UL));
    checksum = learning.checksum; q = qValues[0][1];
    /* Repetir exactamente un lote confirmado nunca repite el aprendizaje. */
    CHECK(publishTest(1UL,0) && parallelImport(2) == 1);
    CHECK(learning.episodes == 1UL && learning.decisions == 1UL && learning.checksum == checksum && qValues[0][1] == q);
    /* Caida despues de guardar el modelo, antes de confirmar al actor. */
    CHECK(publishTest(2UL,0) && stageTransaction(2UL,1)); checksum = learning.checksum;
    newLearning(); CHECK(readCheckpoint(qPath) && learning.episodes == 2UL);
    CHECK(parallelRecoverTransaction() && parallelAcknowledged(2,202UL,2UL));
    CHECK(learning.checksum == checksum && learning.episodes == 2UL && learning.decisions == 2UL);
    /* Caida antes del commit: el lote sigue pendiente y se aprende una vez. */
    CHECK(publishTest(3UL,0) && stageTransaction(3UL,0));
    CHECK(parallelRecoverTransaction() && fileExists("A:\\logs\\ai\\W02\\READY.DAT"));
    CHECK(parallelImport(2) == 1 && learning.episodes == 3UL && learning.decisions == 3UL);
    /* ACK emitido y lote siguiente ya publicado al caer el coordinador. */
    CHECK(publishTest(4UL,0) && stageTransaction(4UL,1));
    CHECK(parallelAcknowledge(2,202UL,4UL) && publishTest(5UL,0));
    CHECK(parallelRecoverTransaction() && parallelLoadBatch(2) == 1 && parallelBatch.sequence == 5UL);
    CHECK(parallelImport(2) == 1 && learning.episodes == 5UL && learning.decisions == 5UL);
    /* Una partida incompleta aporta decisiones, no un episodio ficticio. */
    CHECK(publishTest(6UL,1) && parallelImport(2) == 1);
    CHECK(learning.episodes == 5UL && learning.decisions == 6UL);
    /* Un duplicado antiguo tampoco puede rebajar el recibo mas reciente. */
    CHECK(publishTest(1UL,0) && parallelImport(2) == 1 && parallelAcknowledged(2,202UL,6UL));
    CHECK(learning.episodes == 5UL && learning.decisions == 6UL);
    checksum = learning.checksum; decisions = learning.decisions;
    file = fopen("A:\\logs\\ai\\W02\\READY.DAT","wb");
    if (file) { fputs("truncado",file); fclose(file); }
    CHECK(parallelImport(2) == -1 && learning.checksum == checksum && learning.decisions == decisions);
    CHECK(fileExists("A:\\logs\\ai\\W02\\READY.DAT")); remove("A:\\logs\\ai\\W02\\READY.DAT");
    aiRng = 999UL; CHECK(parallelRefreshActor() && aiRng == 999UL && learning.checksum == checksum);
    /* Dos partidas comparten un envio de 100 decisiones. No requiere ACK para
       regresar al juego y preparar otra experiencia en el segundo buffer. */
    aiActor = 1; aiSessionSlot = 2; aiSessionToken = 202UL;
    parallelCount = parallelPendingSequence = 0UL; parallelResultCount = 0; parallelSequence = 7UL;
    memset(&result,0,sizeof(result)); result.dead = 1; result.reward = -1.0f;
    for (i = 0; i < 50; ++i) parallelRecord(0,1,-0.02f,0,i == 49);
    CHECK(parallelSend(&result) && parallelCount == 50UL && parallelResultCount == 1);
    CHECK(!fileExists("A:\\logs\\ai\\W02\\READY.DAT"));
    for (i = 0; i < 50; ++i) parallelRecord(0,1,-0.02f,0,i == 49);
    CHECK(parallelSend(&result) && parallelCount == 0UL && parallelPendingSequence == 7UL);
    CHECK(!parallelAcknowledged(2,202UL,7UL));
    parallelRecord(0,1,0.01f,0,0); result.interrupted = 1;
    CHECK(parallelSend(&result) && parallelCount == 1UL && parallelResultCount == 1);
    /* Si desaparece el coordinador, preservar el segundo buffer en NEXT. */
    CHECK(remove(lockPath) == 0);
    CHECK(!parallelWaitPending() && fileExists("A:\\logs\\ai\\W02\\NEXT.DAT"));
    aiActor = aiStop = aiParallelError = 0; aiSessionSlot = 1; aiSessionToken = 101UL;
    CHECK(acquireTraining());
    CHECK(parallelLoadBatch(2) == 1 && parallelGrouped && parallelResultCount == 2);
    CHECK(parallelImport(2) == 1 && learning.episodes == 7UL && learning.decisions == 106UL);
    CHECK(parallelImport(2) == 1 && learning.episodes == 7UL && learning.decisions == 107UL);
    CHECK(parallelAcknowledged(2,202UL,8UL) && !parallelPending());
    /* Un ultimo lote corto se publica al finalizar, sin inventar episodios. */
    aiActor = 1; aiSessionSlot = 2; aiSessionToken = 202UL;
    parallelPendingSequence = parallelCount = 0UL; parallelResultCount = 0; parallelSequence = 9UL;
    result.interrupted = 0;
    for (i = 0; i < 3; ++i) parallelRecord(0,1,0.01f,0,i == 2);
    CHECK(parallelSend(&result) && !fileExists("A:\\logs\\ai\\W02\\READY.DAT"));
    CHECK(parallelFlush() && parallelPendingSequence == 9UL);
    aiActor = 0; aiSessionSlot = 1; aiSessionToken = 101UL;
    CHECK(parallelImport(2) == 1 && learning.episodes == 8UL && learning.decisions == 110UL);
    CHECK(parallelAcknowledged(2,202UL,9UL));
    /* Recuperar tambien el commit de un grupo nuevo, sin reaprender al repetirlo. */
    aiActor = 1; aiSessionSlot = 2; aiSessionToken = 202UL;
    parallelPendingSequence = parallelCount = 0UL; parallelResultCount = 0; parallelSequence = 10UL;
    for (i = 0; i < 3; ++i) parallelRecord(0,1,0.01f,0,i == 2);
    CHECK(parallelSend(&result) && parallelFlush());
    aiActor = 0; aiSessionSlot = 1; aiSessionToken = 101UL;
    CHECK(stageTransaction(10UL,1)); checksum = learning.checksum;
    newLearning(); CHECK(readCheckpoint(qPath) && parallelRecoverTransaction());
    CHECK(learning.episodes == 9UL && learning.decisions == 113UL && learning.checksum == checksum);
    CHECK(parallelAcknowledged(2,202UL,10UL));
    aiActor = 1; aiSessionSlot = 2; aiSessionToken = 202UL;
    parallelPendingSequence = parallelCount = 0UL; parallelResultCount = 0; parallelSequence = 10UL;
    for (i = 0; i < 3; ++i) parallelRecord(0,1,0.01f,0,i == 2);
    CHECK(parallelSend(&result) && parallelFlush());
    aiActor = 0; aiSessionSlot = 1; aiSessionToken = 101UL;
    CHECK(parallelImport(2) == 1 && learning.checksum == checksum && learning.episodes == 9UL);
    CHECK(remove(lockPath) == 0);
    fprintf(report,"episodios=%lu decisiones=%lu duplicados=0 recuperacion=OK\n",learning.episodes,learning.decisions);
    /* El perfil corto no admite coordinadores neuronales de 360 ni sus colas. */
    newNetworkLearning(1,4); CHECK(acquireTraining() && parallelPublishCoordinator());
    CHECK(parallelReadCoordinator(&coordinator) && !memcmp(coordinator.magic,"NAVCOOR5",8));
    memcpy(coordinator.magic,"NAVCOOR4",8);
    coordinator.checksum=parallelStructChecksum(&coordinator,sizeof(coordinator));
    CHECK(parallelPublish(parallelCoordPath,"A:\\logs\\ai\\COORD.TMP",&coordinator,sizeof(coordinator)));
    CHECK(!parallelJoin() && !aiActor);
    file=fopen("A:\\logs\\ai\\W02\\READY.DAT","wb");
    if(file) { fwrite("NAVEXP03",8,1,file); fclose(file); }
    CHECK(parallelLoadBatch(2)==-1 && fileExists("A:\\logs\\ai\\W02\\READY.DAT"));
    CHECK(remove(lockPath)==0);
    fprintf(report,"sensores_cortos=180 coordinador_viejo=RECHAZADO lote_viejo=PRESERVADO\n");
    checkSessionSetup();
    fprintf(report,"failures=%d\n",failures); fclose(report); return failures ? 1 : 0;
}
