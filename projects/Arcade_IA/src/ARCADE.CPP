#include <graphics.h>
#include <conio.h>
#include <dos.h>
#include <dir.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <errno.h>
#include <math.h>
#include <time.h>
#include "PPOLY.H"
/* Mas pantallas y efectos: codigo far, manteniendo datos near de BGI. */
#define VSBOX_MEDIUM_MODEL 1

/* El entrenamiento incluye este fuente: excluir ahi driver, buffers y llamadas. */
#if !defined(NAVIA_LEGACY) && !defined(ARCADE_NO_AUDIO)
#define ARCADE_HAS_AUDIO 1
#define VSBOX_SOUND_BANK "../audio/sounds.json"
#define SBDMA_IMPLEMENTATION
#define SBDMA_MIXER
#include "SBDMA.H"
#endif

/* NEON RAID. Turbo C++/BGI: todos los buffers grandes son globales.
   Las mallas, instancias y caras se conservan desde la carga hasta salir. */
#define MESH_VERTICES 32
#define MESH_FACES 32
#define FACE_POINTS 4
#define BULLET_COUNT 16
#define ROCK_COUNT 10
#define BODY_COUNT (1+BULLET_COUNT+ROCK_COUNT)
#define FIRST_ROCK (1+BULLET_COUNT)
#define SCENE_FACES 512
/* Una celda extra detras de la vista: reciclar tambien el extremo z+GRID_STEP
   fuera de pantalla, conservando el alcance lejano con una reserva adicional. */
#define GRID_COUNT 15
#define GRID_STEP 80.0f
#define GRID_NEAR_Z -170.0f
#define KEY_QUEUE 32
#define MAX_SCORE 9999999L
#define SHIP_X_LIMIT 108.0f
#define SHIP_Z_MIN -20.0f
#define SHIP_Z_MAX 100.0f
/* Umbral del origen movil y escala local de las entradas P14/R15; no es pared. */
#define FLIGHT_RADIUS 120.0f
#define CAMERA_DEAD_RADIUS 12.0f
#define CAMERA_NEAR_RADIUS 35.0f
#define CAMERA_FAR_RADIUS 80.0f
#define CAMERA_FAST_RATE 6.0f
#define CAMERA_SLOW_RATE 1.2f
#define AMMO_CAPACITY 3
#define AMMO_RESTORE_SECONDS 10.0f
#define PI 3.14159265f
/* Inclinacion sobre X compartida con NAVIA: mas grados miran mas al suelo. */
#define CAMERA_PITCH_DEG 28.0f
#define INTRO_SECONDS 4.0f
/* Variantes como NAVIA pueden cambiar reglas sin duplicar la simulacion. */
#ifndef ARCADE_START_LIVES
#define ARCADE_START_LIVES 3
#endif
#ifndef ARCADE_ROCKS_PER_AWARD
#define ARCADE_ROCKS_PER_AWARD 1
#endif
#if ARCADE_START_LIVES < 1 || ARCADE_ROCKS_PER_AWARD < 1
#error Las vidas y las rocas por premio deben ser positivas
#endif

static const char shipPath[] = "A:\\models\\nave.obj";
static const char bulletPath[] = "A:\\models\\bala.obj";
static const char rockPath[] = "A:\\models\\roca.obj";
static const char lifePath[] = "A:\\models\\vida.obj";
static const char energyPath[] = "A:\\models\\energia.obj";
static const char scorePath[] = "A:\\logs\\ARCADE.DAT";

/* Anadir pantallas al final conserva los valores de los estados existentes. */
enum GameState { MENU, PLAYING, PAUSED, ENTER_NAME, SAVED, EXIT_GAME,
                 CONFIGURATION, HIGH_SCORES, SELECT_PILOT, AI_SETTINGS, DYING, INTRO, AI_MODELS };
/* ROCK_GREEN conserva el ID de los modelos antiguos; ahora se dibuja amarillo. */
enum RockKind { ROCK_RED, ROCK_GREEN, ROCK_ARMORED };
struct Vec3 { float x, y, z; };
struct MeshFace { int vertex[FACE_POINTS], count, color; };
struct Mesh {
    Vec3 vertex[MESH_VERTICES];
    MeshFace face[MESH_FACES];
    int vertexCount, faceCount;
    float radius;
};
struct Body {
    Vec3 position, previous, scale;
    float yaw, pitch, roll, radius, respawn, spin;
    int mesh, firstFace, active;
    int rockKind, passedShip, touchedShip, threatenedShip;
};
struct SceneFace {
    PPPoint point[FACE_POINTS+2]; /* Hasta seis puntos al recortar cuadrilateros, incluidos los no convexos. */
    float depth;
    int body, face, count, color, shown;
};
struct ScoreEntry { char name[4]; long points; };

static Mesh meshes[5];
static Body bodies[BODY_COUNT];
/* Pickup fuera de Body[]: conserva el ABI de cuadros NAVIA y sus reservas. */
static Body lifePickup;
/* Fuera de Body[] para no reinterpretar paquetes ni experiencias guardadas. */
static Body energyPickup;
static int arcadeSpaceFlight, shieldCharged, shieldActive;
static float energyWait, cameraFollowX, cameraFollowZ, cameraVelocityX, cameraVelocityZ;
static float lifeWait, deathSeconds, hitFlash;
static int aimedRock=-1, deathMelodyPlayed;
static float aimSeconds;
static Vec3 deathPosition, worldVertex[MESH_VERTICES];
static int arcadeInteractive, deathWasBot, botScoreAttempted;
static SceneFace scene[SCENE_FACES];
static int faceOrder[SCENE_FACES], sceneCount, visibleCount;
static PPPoint projected[MESH_VERTICES];
static float vertexDepth[MESH_VERTICES], gridZ[GRID_COUNT];
static float cameraSin, cameraCos;
/* Proyeccion/recorte compartidos por vuelo, INTRO y decorado del inicio. */
static float cameraX, cameraY = 100.0f, cameraZ = -170.0f;
static float cameraYawSin, cameraYawCos = 1.0f, introSeconds, introPitchStart;
static float introBlend;
#ifndef NAVIA_LEGACY
/* Solo poses de presentacion: no se copian redes ni se amplian los cuerpos ABI. */
static Vec3 introCameraStart, introShipStart, introRotationStart;
static float introYawStart;
#endif
static int projectedOk[MESH_VERTICES];
static ScoreEntry leaders[5];
static GameState state = MENU;
static int lives, menuChoice, initialsLength, page = 1;
static GameState settingsReturn = MENU;
static int settingsReturnChoice;
static float menuSeconds, menuShotWait;
static unsigned menuRockSerial;
static long score, kills, dodges;
static int ammunition;
static float emptyAmmoSeconds;
static unsigned long shotsFired;
static unsigned long ammoDepletions; /* Eventos, no pasos transcurridos en cero. */
/* Contadores de eventos reales: el entrenador separa dano y curacion. */
static unsigned long shipHits, lifeGains;
static float fireWait, invulnerable, playSeconds, scoreFlash;
static char initials[4], loadError[100], scoreMessage[80];

#ifdef ARCADE_HAS_AUDIO
enum { ARCADE_GAME_TRACK = 0, ARCADE_MENU_TRACK = 3, ARCADE_NAV_SOUND = 4,
       ARCADE_CONFIRM_SOUND = 5, ARCADE_MOVE_SOUND = 6, ARCADE_EMPTY_SOUND = 7,
       ARCADE_HIT_SOUND = 8, ARCADE_DEATH_SOUND = 9, ARCADE_LOCK_SOUND = 10, ARCADE_FAREWELL_SOUND = 11, ARCADE_SOUND_COUNT = 12 };
static SBSample arcadeSounds[ARCADE_SOUND_COUNT] = {{0}};
static int arcadeAudioReady, arcadeAudioMuted;
static int arcadeMusicIndex = ARCADE_MENU_TRACK;
static float arcadeMoveWait;
static char arcadeAudioNotice[80] = "AUDIO NO INICIALIZADO";

static void arcadeSelectMusic(int inGame) {
    /* Cambiar solo la voz de fondo; los efectos y la DMA siguen activos. */
    arcadeMusicIndex = inGame ? ARCADE_GAME_TRACK : ARCADE_MENU_TRACK;
    arcadeMoveWait = 0.0f;
    if (arcadeAudioReady && !arcadeAudioMuted)
        sb_mix_play(&arcadeSounds[arcadeMusicIndex],1,0);
}

static void closeArcadeAudio() {
    int i;
    sb_close(); arcadeAudioReady = 0;
    for (i = 0; i < ARCADE_SOUND_COUNT; ++i) sb_free(&arcadeSounds[i]);
}

static int initArcadeAudio() {
    static const char *names[ARCADE_SOUND_COUNT] = {
        "GAMEMUS", "SHOT", "BOOM", "MENUMUS", "NAV", "CONFIRM", "MOVE", "EMPTY", "HIT", "DEATH", "LOCK", "FAREWELL"
    };
    char path[80];
    int i;
    if (!sb_init()) goto failed;
    for (i = 0; i < ARCADE_SOUND_COUNT; ++i) {
        sprintf(path,"C:\\TURBOC3\\BUILD\\AUDIO\\%s.WAV",names[i]);
        if (!sb_load(&arcadeSounds[i],path)) goto failed;
    }
    if (!sb_mix_start()) goto failed;
    arcadeAudioReady = 1; arcadeAudioMuted = 0;
    arcadeSelectMusic(state == PLAYING || state == PAUSED || state == INTRO);
    strcpy(arcadeAudioNotice,"M: AUDIO SI");
    return 1;
failed:
    sprintf(arcadeAudioNotice,"SIN AUDIO: %.60s",sb_error());
    closeArcadeAudio();
    return 0; /* Una tarjeta o recurso ausente no impide jugar. */
}

static void arcadeAudioEffect(int effect) {
    /* El aviso critico comparte prioridad con BOOM y no queda tapado por SHOT. */
    unsigned priority = (effect == ARCADE_DEATH_SOUND || effect == ARCADE_FAREWELL_SOUND) ? 4 :
        (effect == ARCADE_HIT_SOUND ? 3 : (effect == 2 || effect == ARCADE_EMPTY_SOUND || effect == ARCADE_LOCK_SOUND ? 2 : (effect == 1 ? 1 : 0)));
    if (arcadeAudioReady && !arcadeAudioMuted)
        sb_mix_play(&arcadeSounds[effect],0,priority);
}

static void arcadeAudioMove(float dt, int moved) {
    if (!moved || !arcadeAudioReady || arcadeAudioMuted) {
        arcadeMoveWait = 0.0f; return;
    }
    /* Tiempo simulado: como maximo cuatro sonidos leves por segundo en movimiento. */
    arcadeMoveWait -= dt;
    if (arcadeMoveWait <= 0.0f) {
        arcadeAudioEffect(ARCADE_MOVE_SOUND); arcadeMoveWait = 0.25f;
    }
}

static void arcadeAudioTick() {
    if (arcadeAudioReady && !sb_mix_poll()) {
        sprintf(arcadeAudioNotice,"SIN AUDIO: %.60s",sb_error());
        closeArcadeAudio();
    }
}

static void toggleArcadeAudio() {
    int i;
    if (!arcadeAudioReady) return;
    arcadeAudioMuted = !arcadeAudioMuted;
    arcadeMoveWait = 0.0f;
    for (i = 0; i < SB_MIX_VOICES; ++i) sb_mix_stop_voice(i);
    if (!arcadeAudioMuted) sb_mix_play(&arcadeSounds[arcadeMusicIndex],1,0);
    strcpy(arcadeAudioNotice,arcadeAudioMuted ? "M: AUDIO NO" : "M: AUDIO SI");
}
#else
/* Las evaluaciones numericas no reservan audio ni consultan hardware. */
#define arcadeAudioEffect(effect) ((void)0)
#define arcadeAudioMove(dt,moved) ((void)0)
#define arcadeAudioTick() ((void)0)
#define arcadeSelectMusic(inGame) ((void)0)
#define closeArcadeAudio() ((void)0)
#endif

/* Dos ranuras alternas: el observador descarta cuadros incompletos por checksum.
   Mismo ABI Turbo C en ambos ejecutables; ninguna partida se simula al leer. */
static char liveRequestPath[80] = "A:\\logs\\ai\\LIVE.REQ";
static char liveOnPath[80] = "A:\\logs\\ai\\LIVE.ON";
static char liveFramePaths[2][80] = {"A:\\logs\\ai\\LIVE0.BIN","A:\\logs\\ai\\LIVE1.BIN"};

/* Cada ventana comparte modelos pero conserva sus propios cuadros y controles. */
static void configureLiveSlot(int slot) {
    char base[64];
    if (slot < 0 || slot > 16) slot = 0;
    if (slot) sprintf(base,"A:\\logs\\ai\\W%02d",slot);
    else strcpy(base,"A:\\logs\\ai");
    sprintf(liveRequestPath,"%s\\LIVE.REQ",base); sprintf(liveOnPath,"%s\\LIVE.ON",base);
    sprintf(liveFramePaths[0],"%s\\LIVE0.BIN",base); sprintf(liveFramePaths[1],"%s\\LIVE1.BIN",base);
}
struct LivePacket {
    char magic[8];
    unsigned long serial, checksum, episode, depletions;
    long points, rocks, avoided;
    int ammo, action, paused, life;
    float reward, epsilon, seconds;
    Body body[BODY_COUNT];
    float floorZ[GRID_COUNT];
};
static LivePacket livePacket;
/* Dejar heap near disponible para BGI y formularios del entrenador. */
static LivePacket far liveIncoming;
struct LiveLife { char magic[8]; unsigned long serial; Body pickup; unsigned long checksum; };

static unsigned long liveChecksum(LivePacket far *packet) {
    unsigned long hash = 2166136261UL, saved = packet->checksum;
    unsigned int i;
    unsigned char far *bytes = (unsigned char far *)packet;
    packet->checksum = 0UL;
    for (i = 0; i < sizeof(*packet); ++i) { hash ^= bytes[i]; hash *= 16777619UL; }
    packet->checksum = saved; return hash;
}

/* Lectura por bloques pequenos: stdio de Turbo C recibe punteros near. */
static int readLiveBase(FILE *file) {
    unsigned char block[128]; unsigned int offset = 0, size;
    while (offset < sizeof(liveIncoming)) {
        size = sizeof(liveIncoming)-offset; if (size > sizeof(block)) size = sizeof(block);
        if (fread(block,size,1,file) != 1) return 0;
        _fmemcpy((unsigned char far *)&liveIncoming+offset,block,size); offset += size;
    }
    return 1;
}

static unsigned long liveLifeChecksum(LiveLife *extra) {
    unsigned long hash = 2166136261UL; unsigned int i;
    const unsigned char *bytes = (const unsigned char *)extra;
    for (i = 0; i < sizeof(*extra)-sizeof(unsigned long); ++i) { hash ^= bytes[i]; hash *= 16777619UL; }
    return hash;
}

static int writeLiveFrame(unsigned long episode, int action, int paused, float reward, float epsilon, int sectors = 0) {
    FILE *file;
    int ok; LiveLife extra;
    memcpy(livePacket.magic,sectors ? "NAVLIVE2" : "NAVLIVE1",8); ++livePacket.serial;
    livePacket.episode = episode; livePacket.action = action; livePacket.paused = paused;
    livePacket.reward = reward; livePacket.epsilon = epsilon; livePacket.depletions = ammoDepletions;
    livePacket.points = score; livePacket.rocks = kills; livePacket.avoided = dodges;
    livePacket.ammo = ammunition; livePacket.life = lives; livePacket.seconds = playSeconds;
    memcpy(livePacket.body,bodies,sizeof(bodies)); memcpy(livePacket.floorZ,gridZ,sizeof(gridZ));
    livePacket.checksum = liveChecksum(&livePacket);
    file = fopen(liveFramePaths[livePacket.serial%2UL],"wb"); if (!file) return 0;
    ok = fwrite(&livePacket,sizeof(livePacket),1,file) == 1;
    if (ok && sectors) {
        /* Extension ligada al mismo serial; NAVLIVE1 conserva su ABI exacto. */
        memcpy(extra.magic,"NAVLIFE1",8); extra.serial = livePacket.serial;
        extra.pickup = lifePickup; extra.checksum = liveLifeChecksum(&extra);
        ok = fwrite(&extra,sizeof(extra),1,file) == 1;
    }
    if (fclose(file) != 0) ok = 0;
    return ok;
}

static int readLiveFrame() {
    FILE *file;
    int slot, ok, changed = 0, i, enhanced; LiveLife extra;
    for (slot = 0; slot < 2; ++slot) {
        file = fopen(liveFramePaths[slot],"rb"); if (!file) continue;
        ok = readLiveBase(file); enhanced = !_fmemcmp(liveIncoming.magic,"NAVLIVE2",8);
        if (ok && enhanced) ok = fread(&extra,sizeof(extra),1,file) == 1 &&
            !memcmp(extra.magic,"NAVLIFE1",8) && extra.serial == liveIncoming.serial &&
            extra.checksum == liveLifeChecksum(&extra) && extra.pickup.mesh == lifePickup.mesh &&
            extra.pickup.firstFace == lifePickup.firstFace;
        ok = ok && fgetc(file) == EOF && !ferror(file); fclose(file);
        if (!ok || (!enhanced && _fmemcmp(liveIncoming.magic,"NAVLIVE1",8)) ||
            liveIncoming.serial <= livePacket.serial ||
            liveIncoming.checksum != liveChecksum(&liveIncoming)) continue;
        /* Conservar los indices de las reservas construidas por este proceso. */
        for (i = 0; i < BODY_COUNT; ++i)
            if (liveIncoming.body[i].mesh != bodies[i].mesh ||
                liveIncoming.body[i].firstFace != bodies[i].firstFace) ok = 0;
        if (!ok) continue;
        _fmemcpy(&livePacket,&liveIncoming,sizeof(livePacket)); changed = 1;
        if (enhanced) lifePickup = extra.pickup; else lifePickup.active = 0;
        memcpy(bodies,livePacket.body,sizeof(bodies)); memcpy(gridZ,livePacket.floorZ,sizeof(gridZ));
        score = livePacket.points; kills = livePacket.rocks; dodges = livePacket.avoided;
        ammunition = livePacket.ammo; lives = livePacket.life; playSeconds = livePacket.seconds;
        ammoDepletions = livePacket.depletions;
    }
    return changed;
}

/* ISR minima: registrar make/break y encolar solo el comienzo de pulsacion.
   No llamar a DOS, BGI, printf ni reservar memoria desde la interrupcion. */
static volatile unsigned char rawKeys[128], keyQueue[KEY_QUEUE];
static volatile unsigned char queueHead, queueTail, pauseBytes;
static unsigned char held[128], pressed[128], events[KEY_QUEUE];
static int eventCount;
static void interrupt (*oldKeyboard)(...);

static void processScan(unsigned char scan) {
    unsigned char key, next;
    if (scan == 0xE1) { pauseBytes = 5; return; }
    if (pauseBytes) { --pauseBytes; return; }
    if (scan == 0xE0) return; /* Flechas extendidas y del teclado numerico. */
    key = scan & 0x7F;
    if (scan & 0x80) rawKeys[key] = 0;
    else {
        if (!rawKeys[key]) {
            next = (queueHead+1) % KEY_QUEUE;
            if (next != queueTail) { keyQueue[queueHead] = key; queueHead = next; }
        }
        rawKeys[key] = 1;
    }
}

static void interrupt keyboardISR(...) {
    unsigned char control;
    processScan((unsigned char)inp(0x60));
    control = (unsigned char)inp(0x61);
    outp(0x61, control | 0x80); outp(0x61, control);
    outp(0x20, 0x20); /* EOI del PIC; la ISR BIOS queda sustituida temporalmente. */
}

static void installKeyboard() {
    while (kbhit()) getch();
    oldKeyboard = getvect(9);
    disable();
    memset((void *)rawKeys, 0, sizeof(rawKeys));
    queueHead = queueTail = pauseBytes = 0;
    setvect(9, keyboardISR);
    enable();
}

static void restoreKeyboard() {
    disable(); setvect(9, oldKeyboard); enable();
    while (kbhit()) getch();
}

static void readInput() {
    int i;
    eventCount = 0;
    disable();
    for (i = 0; i < 128; ++i) held[i] = rawKeys[i];
    while (queueTail != queueHead && eventCount < KEY_QUEUE) {
        events[eventCount++] = keyQueue[queueTail];
        queueTail = (queueTail+1) % KEY_QUEUE;
    }
    enable();
    memset(pressed, 0, sizeof(pressed));
    for (i = 0; i < eventCount; ++i) pressed[events[i]] = 1;
}

/* Reloj PIT/BIOS del ejemplo COLOR.CPP: no reprograma el temporizador.
   El tiempo es monotono incluso al pasar medianoche o desbordar el contador. */
static unsigned int latchTimer(int *status) {
    unsigned int low, high;
    outp(0x43, 0xC2); *status = inp(0x40);
    low = inp(0x40); high = inp(0x40);
    return low | (high << 8);
}

static unsigned long gameMillis() {
    static unsigned long previous, milliseconds, fraction, previousBios, dayBias;
    static int initialized;
    unsigned long bios, phase, counter, delta;
    unsigned int count;
    int status, pending, after;
    disable();
    bios = *(volatile unsigned long far *)MK_FP(0x40, 0x6C);
    outp(0x20, 0x0A); pending = inp(0x20) & 1;
    count = latchTimer(&status);
    outp(0x20, 0x0A); after = inp(0x20) & 1;
    if (pending != after) count = latchTimer(&status);
    enable();
    if (after) ++bios;
    if (bios >= 0x1800B0UL) bios -= 0x1800B0UL;
    if (bios < previousBios) dayBias += (0x1800B0UL << 16);
    previousBios = bios;
    phase = count ? 65536UL-count : 0UL;
    if ((status & 0x0E) == 6) {
        phase /= 2UL;
        if (!(status & 0x80)) phase += 32768UL;
    }
    counter = dayBias + (bios << 16) + phase;
    if (!initialized) { previous = counter; initialized = 1; }
    delta = counter-previous;
    if ((long)delta < 0L) return milliseconds;
    previous = counter;
    fraction += delta; milliseconds += fraction/1193UL; fraction %= 1193UL;
    return milliseconds;
}

static void waitRetrace() {
    unsigned int timeout = 65535U;
    while ((inp(0x3DA) & 8) && --timeout) { }
    timeout = 65535U;
    while (!(inp(0x3DA) & 8) && --timeout) { }
}

static float clamp(float value, float low, float high) {
    return value < low ? low : (value > high ? high : value);
}

#include "NAVPOL.H"

/* L/v11 comparte las tres vidas del juego; formatos antiguos de NAVIA
   mantienen su regla historica sin modificar los pesos que la aprendieron. */
static int shipLifeCapacity() { return aiSectorSensors ? 3 : ARCADE_START_LIVES; }

/* Control de partida: la tabla se consulta en RAM, sin actualizarla ni guardarla. */
static int arcadeAiControl, arcadeAiReady, arcadeAiRemaining;
static int arcadeCollisionDebug; /* F3: diagnostico apagado al iniciar; coste solo si se activa. */
static int arcadeGeometryOnly, arcadeDebugLab; /* F6 y laboratorio congelado, sin guardar partidas. */
static void handleDebugLabInput();
static void drawDebugLabPanel();
static void renderFrame();
static int arcadeMouseReady, arcadeMousePrevious;
static char arcadeAiNotice[80] = "Modelo IA sin cargar";

#include "NAVCAT.H"

static int reloadArcadeAI() {
    int h, w, selected;
    if (loadCatalogChoice()) return 1;
    selected = readNetworkSelection(&h,&w);
#ifndef NAVIA_LEGACY
    /* NAVIA 5 se despliega aparte: un modelo ausente nunca carga otro formato. */
    nfReady = 0;
    if (!aiKeyMode && fastSelected()) {
        arcadeAiReady = loadFastModel(); arcadeAiRemaining = 0;
        if (arcadeAiReady) sprintf(arcadeAiNotice,"IA NATIVA V%lu: %lu PARTIDAS",nfHeader.version,nfHeader.episodes);
        else { arcadeAiControl = 0; strcpy(arcadeAiNotice,"NAVIA 5 invalido o ausente"); }
        return arcadeAiReady;
    }
#endif
    /* Una red seleccionada no debe sustituirse silenciosamente por otra tabla. */
    arcadeAiReady = selected ? loadSelectedNetwork() : (readCheckpoint(qPath) || readCheckpoint(backupPath));
    arcadeAiRemaining = 0;
    if (arcadeAiReady)
        sprintf(arcadeAiNotice,"IA %s V%lu: %lu PARTIDAS",aiNeural ? "8 RAYOS" : "Q",learning.version,learning.episodes);
    else {
        arcadeAiControl = 0;
        strcpy(arcadeAiNotice,selected ? "Falta red seleccionada: entrenar NAVIA" : "IA no disponible: cargar un modelo");
    }
    return arcadeAiReady;
}

static int toggleArcadeControl() {
    if (arcadeSpaceFlight && !aiFlightSensors) return 0;
    if (!arcadeAiControl && !arcadeAiReady && !reloadArcadeAI()) return 0;
    if (state == PAUSED && (arcadeSpaceFlight != aiFlightSensors)) return 0;
    arcadeAiControl = !arcadeAiControl; arcadeAiRemaining = 0;
    arcadeAudioEffect(ARCADE_CONFIRM_SOUND);
    /* Quitar la accion anterior; el siguiente readInput lee las teclas reales. */
    memset(held,0,sizeof(held)); return 1;
}

static void arcadeAIControlTick() {
    static int action;
    if (!arcadeAiControl || !arcadeAiReady) return;
    if (arcadeAiRemaining == 0) {
#ifndef NAVIA_LEGACY
        action = nfReady ? fastAction() : chooseAction(observeState(),0.0f);
#else
        action = chooseAction(observeState(),0.0f);
#endif
        arcadeAiRemaining = AI_STEPS;
    }
    applyAction(action); --arcadeAiRemaining;
}

/* La geometria es compartida entre dibujo, teclado y deteccion de clics. */
static int arcadeFrontMenu() {
    return state == MENU || state == SELECT_PILOT || state == HIGH_SCORES ||
        ((state == CONFIGURATION || state == AI_SETTINGS || state == AI_MODELS) && settingsReturn == MENU);
}

/* En inicio solo se elige el modelo; la pausa conserva el cambio de piloto. */
static int arcadeAIModelButton() { return settingsReturn == PAUSED && (!arcadeSpaceFlight || aiFlightSensors) ? 1 : 0; }

static int arcadeButtonCount() {
    if (state == MENU) return 4;
    if (state == PAUSED || state == CONFIGURATION) return 3;
    if (state == SELECT_PILOT) return 3;
    if (state == AI_SETTINGS) return arcadeAIModelButton()+2;
    if (state == AI_MODELS) return catalogCount+3;
    return state == HIGH_SCORES ? 1 : 0;
}

static int arcadeButtonTop(int index) {
    if (arcadeFrontMenu()) return (state == AI_MODELS ? 100+27*index :
        (state == HIGH_SCORES ? 266 : 120+33*index));
    if (state == AI_MODELS) return 88+30*index;
    return state == HIGH_SCORES ? 260 : 120+40*index;
}

static int arcadeButtonLeft() { return arcadeFrontMenu() ? 16 : 200; }
static int arcadeButtonRight() { return arcadeFrontMenu() ? (state == MENU ? 190 : 246) : 440; }
static int arcadeButtonHeight() { return arcadeFrontMenu() ? 24 : 28; }

static void activateArcadeButton();

static int handleArcadeControlClick(int x, int y, int buttons) {
    int i, top;
    int clicked = (buttons & 1) && !(arcadeMousePrevious & 1);
    arcadeMousePrevious = buttons;
    if (!clicked) return 0;
    for (i = 0; i < arcadeButtonCount(); ++i) {
        top = arcadeButtonTop(i);
        if (x >= arcadeButtonLeft() && x <= arcadeButtonRight() &&
            y >= top && y <= top+arcadeButtonHeight()) {
            menuChoice = i; activateArcadeButton(); return 1;
        }
    }
    return 0;
}

static void initArcadeMouse() {
    union REGS in, out;
    memset(&in,0,sizeof(in)); int86(0x33,&in,&out);
    arcadeMouseReady = out.x.ax != 0;
    if (!arcadeMouseReady) return; /* Todos los menus funcionan tambien con flechas. */
    in.x.ax = 7; in.x.cx = 0; in.x.dx = 639; int86(0x33,&in,&out);
    in.x.ax = 8; in.x.cx = 0; in.x.dx = 349; int86(0x33,&in,&out);
    in.x.ax = 4; in.x.cx = 620; in.x.dx = 310; int86(0x33,&in,&out);
}

static void pollArcadeMouse() {
    union REGS in, out;
    if (!arcadeMouseReady) return;
    memset(&in,0,sizeof(in)); in.x.ax = 3; int86(0x33,&in,&out);
    handleArcadeControlClick(out.x.cx,out.x.dx,out.x.bx);
}

/* OBJ limitado a buffers estaticos; falla explicitamente si no cabe.
   Admite triangulos/cuadrilateros, indices negativos y referencias v/vt/vn. */
static int loadMesh(const char *path, Mesh *mesh) {
    FILE *file = fopen(path, "r");
    char line[256], *token, *end;
    int i, j, ok = 1, lineNumber = 0;
    long index;
    double value;
    float radius;
    Vec3 *v;
    MeshFace *face;
    memset(mesh, 0, sizeof(*mesh));
    if (!file) { sprintf(loadError, "No se pudo abrir %.65s", path); return 0; }
    while (ok && fgets(line, sizeof(line), file)) {
        ++lineNumber;
        if (!strchr(line, '\n') && !feof(file)) { ok = 0; break; }
        token = strtok(line, " \t\r\n");
        if (!token || token[0] == '#') continue;
        if (!strcmp(token, "v")) {
            if (mesh->vertexCount == MESH_VERTICES) { ok = 0; break; }
            v = &mesh->vertex[mesh->vertexCount];
            for (i = 0; i < 3; ++i) {
                token = strtok(NULL, " \t\r\n");
                if (!token) { ok = 0; break; }
                value = strtod(token, &end);
                if (*end || !(value >= -10000.0 && value <= 10000.0)) { ok = 0; break; }
                if (i == 0) v->x = (float)value;
                if (i == 1) v->y = (float)value;
                if (i == 2) v->z = (float)value;
            }
            if (ok) ++mesh->vertexCount;
        } else if (!strcmp(token, "f")) {
            if (mesh->faceCount == MESH_FACES) { ok = 0; break; }
            face = &mesh->face[mesh->faceCount];
            while ((token = strtok(NULL, " \t\r\n")) != NULL) {
                if (token[0] == '#') break;
                if (face->count == FACE_POINTS) { ok = 0; break; }
                index = strtol(token, &end, 10);
                if (end == token || (*end && *end != '/') || !index ||
                    index > MESH_VERTICES || index < -mesh->vertexCount) { ok = 0; break; }
                face->vertex[face->count++] = (int)(index < 0 ? mesh->vertexCount+index : index-1);
            }
            if (face->count < 3) ok = 0;
            if (ok) ++mesh->faceCount;
        }
    }
    if (ferror(file)) ok = 0;
    fclose(file);
    if (!mesh->vertexCount || !mesh->faceCount) ok = 0;
    for (i = 0; i < mesh->faceCount; ++i)
        for (j = 0; j < mesh->face[i].count; ++j)
            if (mesh->face[i].vertex[j] >= mesh->vertexCount) ok = 0;
    for (i = 0; i < mesh->vertexCount; ++i) {
        v = &mesh->vertex[i]; radius = v->x*v->x + v->y*v->y + v->z*v->z;
        if (radius > mesh->radius) mesh->radius = radius;
    }
    mesh->radius = (float)sqrt(mesh->radius);
    if (mesh->radius <= 0.0f) ok = 0;
    if (!ok) sprintf(loadError, "OBJ invalido/limites (%d v, %d caras), linea %d.",
                     MESH_VERTICES, MESH_FACES, lineNumber);
    return ok;
}

static void shadeMesh(Mesh *mesh, int kind) {
    int i, j, level;
    Vec3 normal;
    Vec3 *a;
    Vec3 *b;
    for (i = 0; i < mesh->faceCount; ++i) {
        normal.x = normal.y = normal.z = 0.0f;
        for (j = 0; j < mesh->face[i].count; ++j) {
            a = &mesh->vertex[mesh->face[i].vertex[j]];
            b = &mesh->vertex[mesh->face[i].vertex[(j+1)%mesh->face[i].count]];
            normal.x += (a->y-b->y)*(a->z+b->z);
            normal.y += (a->z-b->z)*(a->x+b->x);
            normal.z += (a->x-b->x)*(a->y+b->y);
        }
        level = pp_light_gray(normal.x,normal.y,normal.z,-0.6f,1.0f,-0.5f);
        if (kind == 0) mesh->face[i].color = level == WHITE ? WHITE :
            (level == LIGHTGRAY ? LIGHTCYAN : (level == DARKGRAY ? CYAN : BLUE));
        else if (kind == 1) mesh->face[i].color = i%2 ? WHITE : YELLOW;
        else if (kind == 3) mesh->face[i].color = level == WHITE || level == LIGHTGRAY ? LIGHTGREEN : GREEN;
        else if (kind == 4) mesh->face[i].color = level == WHITE ? WHITE :
            (level == LIGHTGRAY ? LIGHTCYAN : (level == DARKGRAY ? CYAN : BLUE));
        else mesh->face[i].color = level == WHITE ? YELLOW :
            (level == LIGHTGRAY ? LIGHTGRAY : (level == DARKGRAY ? BROWN : DARKGRAY));
    }
}

static void resetCamera() {
    cameraX = cameraYawSin = 0.0f; cameraY = 100.0f; cameraZ = -170.0f;
    cameraYawCos = 1.0f;
    cameraSin = (float)sin(CAMERA_PITCH_DEG*PI/180.0f);
    cameraCos = (float)cos(CAMERA_PITCH_DEG*PI/180.0f);
    if (arcadeSpaceFlight) { cameraY=-170.0f; cameraZ=100.0f; }
}

/* Vuelo nuevo: Z arriba, +Y profundidad. El perfil clasico conserva Y arriba. */
static float viewDepth(float x,float y,float z) {
    float forward=arcadeSpaceFlight ? y-cameraY : z-cameraZ;
    float up=arcadeSpaceFlight ? z-cameraZ : y-cameraY;
    return ((x-cameraX)*cameraYawSin+forward*cameraYawCos)*cameraCos-up*cameraSin;
}

/* Misma profundidad para conservar objetos mientras aun queda esfera delante. */
static int behindFlightCamera(const Body *body) {
    float depth=viewDepth(body->position.x,body->position.y,body->position.z);
    return depth+body->radius < 0.0f;
}

static void updateFlightCamera(float dt) {
    float dx=bodies[0].position.x-cameraFollowX, dz=bodies[0].position.z-cameraFollowZ;
    float distance=(float)sqrt(dx*dx+dz*dz), blend, rate, alpha, step, length;
    if (dt>0.0f && distance>CAMERA_DEAD_RADIUS) {
        blend=clamp((distance-CAMERA_NEAR_RADIUS)/(CAMERA_FAR_RADIUS-CAMERA_NEAR_RADIUS),0.0f,1.0f);
        blend=blend*blend*(3.0f-2.0f*blend);
        rate=CAMERA_SLOW_RATE+(CAMERA_FAST_RATE-CAMERA_SLOW_RATE)*blend;
        /* Suavizar tambien la velocidad; dt fijo evita depender de los FPS. */
        alpha=1.0f-(float)exp(-10.0f*dt);
        step=(distance-CAMERA_DEAD_RADIUS)*(1.0f-(float)exp(-rate*dt))/dt;
        cameraVelocityX+=(dx/distance*step-cameraVelocityX)*alpha;
        cameraVelocityZ+=(dz/distance*step-cameraVelocityZ)*alpha;
        length=(float)sqrt(cameraVelocityX*cameraVelocityX+cameraVelocityZ*cameraVelocityZ)*dt;
        step=length>distance-CAMERA_DEAD_RADIUS ? (distance-CAMERA_DEAD_RADIUS)/length : 1.0f;
        cameraFollowX+=cameraVelocityX*dt*step; cameraFollowZ+=cameraVelocityZ*dt*step;
    } else if (distance<=CAMERA_DEAD_RADIUS) cameraVelocityX=cameraVelocityZ=0.0f;
    cameraX=cameraFollowX; cameraY=-170.0f; cameraZ=cameraFollowZ+100.0f;
    cameraYawSin=0.0f; cameraYawCos=1.0f;
}

/* Cambiar el origen conserva distancias y barridos: ambos extremos se trasladan
   juntos. No acumular distancia absoluta evita perder precision tras horas. */
static void recenterFlightWorld(float dx,float dz) {
    int i;
    Body *body;
    for (i=0;i<BODY_COUNT+2;++i) {
        body=i==BODY_COUNT ? &lifePickup : (i==BODY_COUNT+1 ? &energyPickup : &bodies[i]);
        if (!body->active) continue;
        body->position.x-=dx; body->position.z-=dz;
        body->previous.x-=dx; body->previous.z-=dz;
    }
    /* El filtro conserva su velocidad y la misma separacion respecto a la nave. */
    cameraFollowX-=dx; cameraFollowZ-=dz;
    cameraX-=dx; cameraZ-=dz;
}

static float sweptHit(const Body *a, const Body *b, float radius);

static void updateEnergyPickup(float dt,float speed) {
    if (!arcadeSpaceFlight || !meshes[4].faceCount) return;
    if (energyPickup.active) {
        energyPickup.previous=energyPickup.position;
        energyPickup.position.y-=speed*dt; energyPickup.yaw+=1.4f*dt;
        energyPickup.pitch+=0.6f*dt;
        if (sweptHit(&bodies[0],&energyPickup,bodies[0].radius+energyPickup.radius)>=0.0f) {
            shieldCharged=1; energyPickup.active=0;
            arcadeAudioEffect(ARCADE_CONFIRM_SOUND);
        } else if (behindFlightCamera(&energyPickup)) energyPickup.active=0;
    } else if (!shieldCharged) {
        energyWait-=dt;
        if (energyWait<=0.0f) {
            energyWait=8.0f+(rand()%7);
            energyPickup.position.x=cameraFollowX+(float)(rand()%201-100);
            energyPickup.position.y=650.0f; energyPickup.position.z=cameraFollowZ+(float)(rand()%201-100);
            energyPickup.previous=energyPickup.position;
            energyPickup.scale.x=energyPickup.scale.y=energyPickup.scale.z=8.0f;
            energyPickup.radius=8.0f; energyPickup.yaw=energyPickup.pitch=energyPickup.roll=0.0f;
            energyPickup.active=1;
        }
    }
}

/* Continuar desde la camara visible, incluido el encuadre lateral del menu. */
#ifndef NAVIA_LEGACY
static void introCamera(float fraction) {
    float yaw, pitch;
    introBlend = fraction*fraction*(3.0f-2.0f*fraction);
    if (fraction <= 0.0f) return; /* Primera imagen: conservar tambien el redondeo. */
    yaw = (1.0f-introBlend)*introYawStart;
    pitch = introPitchStart+(CAMERA_PITCH_DEG*PI/180.0f-introPitchStart)*introBlend;
    cameraYawSin = (float)sin(yaw); cameraYawCos = (float)cos(yaw);
    cameraX = introCameraStart.x*(1.0f-introBlend);
    cameraY = introCameraStart.y+((arcadeSpaceFlight ? -170.0f : 100.0f)-introCameraStart.y)*introBlend;
    cameraZ = introCameraStart.z+((arcadeSpaceFlight ? 100.0f : -170.0f)-introCameraStart.z)*introBlend;
    cameraSin = (float)sin(pitch); cameraCos = (float)cos(pitch);
}
#endif

/* Registrar todas las caras una sola vez, incluidas las balas ocultas.
   Cada instancia comparte su malla fuente y conserva firstFace durante el juego. */
static int buildScene() {
    int i, j;
    Body *body;
    SceneFace *face;
    resetCamera();
    sceneCount = 0;
    for (i = 0; i < BODY_COUNT+2; ++i) {
        body = i == BODY_COUNT ? &lifePickup : (i == BODY_COUNT+1 ? &energyPickup : &bodies[i]);
        body->mesh = i >= BODY_COUNT ? 3+i-BODY_COUNT : (i == 0 ? 0 : (i < FIRST_ROCK ? 1 : 2));
        body->firstFace = sceneCount;
        for (j = 0; j < meshes[body->mesh].faceCount; ++j) {
            if (sceneCount == SCENE_FACES) { strcpy(loadError,"No caben las caras de la escena."); return 0; }
            face = &scene[sceneCount++];
            face->body = i; face->face = j;
            face->count = meshes[body->mesh].face[j].count;
            face->color = meshes[body->mesh].face[j].color; face->shown = 0;
        }
    }
    for (i = 0; i < GRID_COUNT; ++i) gridZ[i] = GRID_NEAR_Z + i*GRID_STEP;
    return 1;
}

static void resetShip() {
    Body *ship = &bodies[0];
    ship->position.x = 0.0f; ship->position.y = 5.0f; ship->position.z = 0.0f;
    if (arcadeSpaceFlight) ship->position.y=0.0f;
    ship->previous = ship->position;
    ship->scale.x = ship->scale.y = ship->scale.z = 5.2f;
    ship->yaw = ship->pitch = ship->roll = 0.0f;
    ship->radius = 11.0f; ship->active = 1;
}

static void resetRock(int id, float z) {
    Body *rock = &bodies[id];
    int kind;
    float scale = 7.0f + (rand()%31)/10.0f;
    rock->position.x = (float)(rand()%211-105);
    rock->position.y = (float)(rand()%11);
    if (arcadeSpaceFlight) {
        /* El campo acompana a la vista; no queda anclado al origen inicial. */
        rock->position.x=cameraFollowX+(float)(rand()%341-170);
    }
    rock->position.z = z; rock->previous = rock->position;
    if (arcadeSpaceFlight) {
        rock->position.y=z; /* El argumento historico pasa a ser profundidad Y. */
        rock->position.z=cameraFollowZ+(float)(rand()%4 ? rand()%221-110 : rand()%341-170);
        rock->previous=rock->position;
    }
    rock->scale.x = rock->scale.y = rock->scale.z = scale;
    rock->radius = meshes[2].radius*scale;
    rock->yaw = (rand()%628)/100.0f; rock->pitch = (rand()%628)/100.0f;
    rock->roll = 0.0f; rock->spin = (rand()%2 ? 1.0f : -1.0f)*(0.4f+(rand()%8)/10.0f);
    rock->respawn = 0.0f; rock->active = 1;
    kind = rand()%5;
    rock->rockKind = kind == 0 ? ROCK_GREEN : (kind <= 2 ? ROCK_RED : ROCK_ARMORED);
    rock->passedShip = rock->touchedShip = rock->threatenedShip = 0;
#ifdef ARCADE_ROCK_SPAWNED
    ARCADE_ROCK_SPAWNED(id);
#endif
}

/* Trayectoria decorativa periodica: no usa acciones ni pesos de NAVIA. */
static Vec3 menuFlight(float seconds) {
    Vec3 p;
    p.x = 60.0f*(float)sin(seconds*PI/6.0f);
    p.y = 42.0f+27.0f*(float)sin(seconds*PI/4.0f);
    p.z = 24.0f+18.0f*(float)sin(seconds*PI/10.0f);
    return p;
}

static void menuCamera() {
    float yaw = 0.10f*(float)sin(menuSeconds*PI/12.0f);
    float pitch = (27.0f+4.0f*(float)sin(menuSeconds*PI/8.0f))*PI/180.0f;
    cameraYawSin = (float)sin(yaw); cameraYawCos = (float)cos(yaw);
    cameraX = bodies[0].position.x*0.2f-165.0f*cameraYawSin;
    cameraY = 95.0f; cameraZ = -165.0f*cameraYawCos;
    cameraSin = (float)sin(pitch); cameraCos = (float)cos(pitch);
}

static void resetMenuRock(int id, float z) {
    Body *rock = &bodies[id];
    float encounter = menuSeconds+z/85.0f, clearance, distance, minimum;
    unsigned side = menuRockSerial++%4;
    Vec3 passage = menuFlight(encounter);
    /* Resolver la llegada incluyendo el movimiento Z de la nave. Las rocas
       pasan por los costados/arriba/abajo de esa trayectoria, sin azar global. */
    encounter = menuSeconds+(z-passage.z)/85.0f;
    passage = menuFlight(encounter);
    rock->scale.x = rock->scale.y = rock->scale.z = 6.0f+(id%3)*0.7f;
    rock->radius = meshes[2].radius*rock->scale.x;
    clearance = rock->radius+bodies[0].radius+24.0f;
    rock->position = passage; rock->position.z = z;
    if (side < 2) rock->position.x += side ? clearance : -clearance;
    else rock->position.y += side == 2 && passage.y-clearance > rock->radius-24.0f ? -clearance : clearance;
    /* Reservar el centro al nacer, incluyendo la ruta menu->centro. La nave
       del menu nunca supera sqrt(60^2+69^2)<92 en el plano transversal. */
    minimum=92.0f+clearance;
    distance=(float)sqrt(rock->position.x*rock->position.x+rock->position.y*rock->position.y);
    if (distance<minimum) {
        if (distance>0.0001f) {
            rock->position.x*=minimum/distance;
            rock->position.y*=minimum/distance;
        } else { rock->position.x=side%2 ? minimum : -minimum; rock->position.y=0.0f; }
    }
    rock->previous = rock->position;
    rock->yaw = id*0.6f; rock->pitch = id*0.4f; rock->roll = 0.0f;
    rock->spin = id%2 ? 0.5f : -0.5f;
    rock->rockKind = id%3; rock->active = 1;
}

static void moveFloor(float dt);
static float sweptHit(const Body *a, const Body *b, float radius);

static void updateMenuDemo(float dt) {
    int i, j;
    float depth;
    Body *ship = &bodies[0], *body;
    if (!arcadeInteractive || !arcadeFrontMenu()) return;
    /* 240 es multiplo de todos los periodos, incluida la inclinacion de camara. */
    menuSeconds += dt; if (menuSeconds >= 240.0f) menuSeconds -= 240.0f;
    ship->previous = ship->position; ship->position = menuFlight(menuSeconds);
    ship->roll = -0.25f*(float)cos(menuSeconds*PI/6.0f);
    ship->pitch = -0.15f*(float)cos(menuSeconds*PI/4.0f);
    ship->yaw = 0.08f*(float)cos(menuSeconds*PI/6.0f);
    menuCamera();
    for (i = FIRST_ROCK; i < BODY_COUNT; ++i) {
        body = &bodies[i]; body->previous = body->position;
        body->position.z -= 85.0f*dt;
        body->yaw += body->spin*dt; body->pitch += body->spin*0.6f*dt;
        /* Conservar la roca hasta que su esfera completa pase detras de la
           camara real; un Z fijo la retiraba aun delante de la vista orbital. */
        depth = ((body->position.x-cameraX)*cameraYawSin+
                 (body->position.z-cameraZ)*cameraYawCos)*cameraCos-
                 (body->position.y-cameraY)*cameraSin;
        if (depth+body->radius < 0.0f) resetMenuRock(i,830.0f);
    }
    for (i = 1; i < FIRST_ROCK; ++i) {
        body = &bodies[i]; if (!body->active) continue;
        body->previous = body->position; body->position.z += 300.0f*dt;
        if (body->position.z > 1000.0f) body->active = 0;
        for (j = FIRST_ROCK; body->active && j < BODY_COUNT; ++j) {
            if (sweptHit(body,&bodies[j],body->radius+bodies[j].radius) < 0.0f) continue;
            body->active = 0;
            if (bodies[j].rockKind != ROCK_ARMORED) resetMenuRock(j,830.0f);
        }
    }
    menuShotWait -= dt;
    if (menuShotWait <= 0.0f) {
        menuShotWait = 2.4f;
        /* Proyectil visual propio: no gastar municion ni sumar disparos/puntos. */
        for (i = 1; i < FIRST_ROCK; ++i) if (!bodies[i].active) {
            body = &bodies[i]; body->active = 1;
            body->position = ship->position; body->position.z += 15.0f;
            body->previous = body->position;
            body->scale.x = body->scale.y = body->scale.z = 3.0f;
            body->yaw = body->pitch = body->roll = 0.0f; body->radius = 3.0f;
            break;
        }
    }
}

static void enterMenu() {
    int i;
    arcadeSpaceFlight=0;
    resetCamera();
    for (i = 1; i < BODY_COUNT; ++i) bodies[i].active = 0;
    resetShip(); state = MENU; menuChoice = 0;
    lifePickup.active = 0;
    energyPickup.active=0; arcadeSpaceFlight=shieldActive=shieldCharged=0;
    if (arcadeInteractive) {
        menuSeconds = 0.0f; menuShotWait = 1.2f; menuRockSerial = 0;
        bodies[0].position = menuFlight(0.0f); bodies[0].previous = bodies[0].position;
        for (i = FIRST_ROCK; i < BODY_COUNT; ++i) resetMenuRock(i,220.0f+(i-FIRST_ROCK)*95.0f);
        menuCamera();
    }
    arcadeSelectMusic(0);
}

static void startGame(int keepMenuScene=0) {
    int i;
    arcadeSpaceFlight=arcadeInteractive && (!arcadeAiControl || aiFlightSensors) && !arcadeDebugLab;
    aimedRock=-1; aimSeconds=0; deathMelodyPlayed=0;
    shieldCharged=arcadeSpaceFlight; shieldActive=0; energyPickup.active=0; energyWait=8.0f;
    cameraFollowX=cameraFollowZ=cameraVelocityX=cameraVelocityZ=0.0f;
    /* NAVIA conserva exactamente el reinicio inmediato y sus apariciones. */
    if (!keepMenuScene) {
        resetCamera();
        for (i = 1; i < BODY_COUNT; ++i) bodies[i].active = 0;
        resetShip();
        for (i = 0; i < ROCK_COUNT; ++i) resetRock(FIRST_ROCK+i, 210.0f+i*65.0f);
    }
    lives = shipLifeCapacity(); kills = 0; score = 0L; playSeconds = 0.0f;
    dodges = 0L; ammunition = AMMO_CAPACITY; emptyAmmoSeconds = 0.0f;
    shotsFired = ammoDepletions = shipHits = lifeGains = 0UL;
    arcadeAiRemaining = 0;
#ifndef NAVIA_LEGACY
    nfLast = 0; /* La accion previa no atraviesa el reinicio de partida. */
#endif
    fireWait = invulnerable = scoreFlash = 0.0f;
    lifePickup.active = 0; lifeWait = 35.0f; hitFlash = deathSeconds = 0.0f;
    botScoreAttempted = deathWasBot = 0;
    scoreMessage[0] = 0; state = PLAYING;
    arcadeSelectMusic(1);
}

static void beginArcadeGame() {
#ifdef NAVIA_LEGACY
    startGame(); /* NAVIA DOS no presenta menus ni reserva poses cinematicas. */
#else
    int i;
    float t;
    Body *rock;
    if (!arcadeInteractive) { startGame(); return; }
    startGame(1);
    if (arcadeSpaceFlight) {
        /* Menu: Y arriba/Z profundidad. Intercambiar ambas bases en posiciones
           y camara conserva la misma imagen, incluidas las mallas orientadas. */
        t=cameraY; cameraY=cameraZ; cameraZ=t;
        for (i=0;i<BODY_COUNT;++i) {
            t=bodies[i].position.y; bodies[i].position.y=bodies[i].position.z;
            bodies[i].position.z=t; bodies[i].previous=bodies[i].position;
        }
    }
    introCameraStart.x=cameraX; introCameraStart.y=cameraY; introCameraStart.z=cameraZ;
    introShipStart=bodies[0].position;
    introRotationStart.x=bodies[0].yaw; introRotationStart.y=bodies[0].pitch;
    introRotationStart.z=bodies[0].roll;
    introPitchStart=(float)atan2(cameraSin,cameraCos);
    introYawStart=(float)atan2(cameraYawSin,cameraYawCos);
    for (i=FIRST_ROCK;i<BODY_COUNT;++i) {
        rock=&bodies[i];
        rock->passedShip=rock->touchedShip=rock->threatenedShip=0;
        rock->respawn=0.0f;
    }
    introSeconds=0.0f;
    state = INTRO; introCamera(0.0f);
#endif
}

static int recordCurrentScore();

static void finishGame() {
    /* Una partida BOT ya registrada nunca vuelve a abrir ni anexar su fila. */
    if (arcadeInteractive && botScoreAttempted && state == SAVED) return;
    state = ENTER_NAME; initialsLength = 0; initials[0] = 0;
    scoreMessage[0] = 0;
    arcadeSelectMusic(0);
    if (arcadeInteractive && (deathWasBot || arcadeAiControl)) {
        strcpy(initials,"BOT"); initialsLength = 3;
        if (!botScoreAttempted) { botScoreAttempted = 1; recordCurrentScore(); }
    }
}

static void updateDeath(float dt) {
    /* El retraso usa el mismo reloj fijo del juego y no avanza su fisica. */
    if (state != DYING) return;
    deathSeconds += dt; hitFlash = clamp(hitFlash-dt,0.0f,1.0f);
    /* La explosion termina a 0.85 s; la despedida PCM dura 1.4 s. */
#ifndef NAVIA_LEGACY
    if (deathSeconds >= 0.85f && !deathMelodyPlayed) {
        deathMelodyPlayed=1; arcadeAudioEffect(ARCADE_FAREWELL_SOUND);
    }
#endif
    if (deathSeconds >= 2.5f) finishGame();
}

static void moveFloor(float dt) {
    int i;
    for (i = 0; i < GRID_COUNT; ++i) {
        gridZ[i] -= 110.0f*dt;
        while (gridZ[i] < GRID_NEAR_Z) gridZ[i] += GRID_COUNT*GRID_STEP;
    }
}

#ifndef NAVIA_LEGACY
static void updateIntro(float dt) {
    int i;
    float fraction, previousFraction, travel;
    Body *body, *ship=&bodies[0];
    if (state != INTRO) return;
    dt = clamp(dt,0.0f,INTRO_SECONDS-introSeconds);
    previousFraction=introSeconds/INTRO_SECONDS;
    introSeconds += dt; moveFloor(dt);
    fraction=introSeconds/INTRO_SECONDS;
    introCamera(fraction);
    ship->previous=ship->position;
    ship->position.x=introShipStart.x*(1.0f-introBlend);
    ship->position.y=introShipStart.y+((arcadeSpaceFlight ? 0.0f : 5.0f)-introShipStart.y)*introBlend;
    ship->position.z=introShipStart.z*(1.0f-introBlend);
    ship->yaw=introRotationStart.x*(1.0f-introBlend);
    ship->pitch=introRotationStart.y*(1.0f-introBlend);
    ship->roll=introRotationStart.z*(1.0f-introBlend);
    /* Integral de 85+10*smoothstep(t/4): velocidades de menu y partida coinciden
       en los extremos; no se teletransporta ni se regenera el campo visible. */
    travel=85.0f*dt+10.0f*INTRO_SECONDS*(fraction*fraction*fraction*(1.0f-0.5f*fraction)-
        previousFraction*previousFraction*previousFraction*(1.0f-0.5f*previousFraction));
    for(i = FIRST_ROCK; i < BODY_COUNT; ++i) {
        body=&bodies[i]; if (!body->active) continue;
        body->previous=body->position;
        /* Mantener X/altura: las rocas no siguen a la nave al centrarse. */
        if (arcadeSpaceFlight) body->position.y-=travel;
        else body->position.z-=travel;
        body->yaw+=body->spin*dt; body->pitch+=body->spin*0.6f*dt;
        if (behindFlightCamera(body)) body->active=0;
    }
    /* Los disparos del menu salen de la vista sin gastar balas ni causar bajas. */
    for (i=1;i<FIRST_ROCK;++i) {
        body=&bodies[i]; if (!body->active) continue;
        body->previous=body->position;
        if (arcadeSpaceFlight) body->position.y+=300.0f*dt;
        else body->position.z+=300.0f*dt;
        if ((arcadeSpaceFlight ? body->position.y : body->position.z)>1050.0f) body->active=0;
    }
    if (introSeconds+0.0001f >= INTRO_SECONDS) {
        introSeconds=INTRO_SECONDS; introBlend=1.0f;
        resetShip(); resetCamera(); state=PLAYING;
    }
}
#else
static void updateIntro(float) {} /* Estado no usado por el entrenador DOS. */
#endif

static int fireBullet() {
    int i;
    Body *bullet, *ship = &bodies[0];
    if (ammunition <= 0) { arcadeAudioEffect(ARCADE_EMPTY_SOUND); return 0; }
    for (i = 1; i < FIRST_ROCK; ++i) {
        bullet = &bodies[i];
        if (bullet->active) continue;
        bullet->position = ship->position;
        if (arcadeSpaceFlight) bullet->position.y+=19.0f;
        else bullet->position.z += 19.0f;
        bullet->previous = bullet->position;
        bullet->scale.x = bullet->scale.y = 1.5f; bullet->scale.z = 6.0f;
        bullet->yaw = bullet->pitch = bullet->roll = 0.0f;
        bullet->radius = 2.5f; bullet->active = 1;
        ++shotsFired;
        --ammunition;
        arcadeAudioEffect(1);
        if (ammunition == 0) {
            emptyAmmoSeconds = 0.0f; ++ammoDepletions;
        }
        return 1;
    }
    return 0; /* Reserva ocupada: esperar una bala libre, sin crear otra. */
}

/* Segmento relativo: detecta impactos aunque bala y roca se crucen entre pasos.
   Devuelve la fraccion mas cercana o -1 si las esferas no se alcanzan. */
static float sweptHit(const Body *a, const Body *b, float radius) {
    float x = a->previous.x-b->previous.x, y = a->previous.y-b->previous.y;
    float z = a->previous.z-b->previous.z;
    float dx = a->position.x-b->position.x-x;
    float dy = a->position.y-b->position.y-y;
    float dz = a->position.z-b->position.z-z;
    float length = dx*dx+dy*dy+dz*dz, t = 0.0f;
    if (length > 0.00001f) t = clamp(-(x*dx+y*dy+z*dz)/length,0.0f,1.0f);
    x += t*dx; y += t*dy; z += t*dz;
    return x*x+y*y+z*z <= radius*radius ? t : -1.0f;
}

static void updateGame(float dt) {
    int i, j, best;
    float steer, forward;
    float speed, hit, nearest, distance, ahead;
    Body *ship = &bodies[0], *bullet, *rock;
    if (state != PLAYING) return;
    arcadeAIControlTick();
    if (arcadeSpaceFlight && arcadeAiControl && held[34] && shieldCharged) shieldActive=1;
    steer = (held[77] ? 1.0f : 0.0f)-(held[75] ? 1.0f : 0.0f);
    forward = (held[72] ? 1.0f : 0.0f)-(held[80] ? 1.0f : 0.0f);
    if (arcadeSpaceFlight) {
        steer=(held[32] ? 1.0f : 0.0f)-(held[30] ? 1.0f : 0.0f);
        forward=(held[17] ? 1.0f : 0.0f)-(held[31] ? 1.0f : 0.0f);
        if (steer && forward) { steer*=0.70710678f; forward*=0.70710678f; }
    }
    playSeconds += dt;
    if (!arcadeSpaceFlight) moveFloor(dt);
    /* Solo tiempo simulado en PLAYING: pausa y menus no recargan. */
    if (ammunition == 0) {
        emptyAmmoSeconds += dt;
        if (emptyAmmoSeconds+0.0001f >= AMMO_RESTORE_SECONDS) {
            ammunition = AMMO_CAPACITY; emptyAmmoSeconds = 0.0f;
        }
    }
    fireWait = clamp(fireWait-dt,0.0f,1.0f);
    invulnerable = clamp(invulnerable-dt,0.0f,2.0f);
    scoreFlash = clamp(scoreFlash-dt,0.0f,1.0f);
    ship->previous = ship->position;
    if (arcadeSpaceFlight) {
        ship->position.x+=steer*100.0f*dt; ship->position.z+=forward*100.0f*dt;
        distance=(float)sqrt(ship->position.x*ship->position.x+ship->position.z*ship->position.z);
        if (distance>FLIGHT_RADIUS) {
            /* La nave continua: mover el mundo por el exceso, sin frenarla. */
            recenterFlightWorld(ship->position.x*(1.0f-FLIGHT_RADIUS/distance),
                                ship->position.z*(1.0f-FLIGHT_RADIUS/distance));
        }
        updateFlightCamera(dt);
    } else {
        ship->position.x = clamp(ship->position.x+steer*100.0f*dt,-SHIP_X_LIMIT,SHIP_X_LIMIT);
        ship->position.z = clamp(ship->position.z+forward*85.0f*dt,SHIP_Z_MIN,SHIP_Z_MAX);
    }
    arcadeAudioMove(dt,ship->position.x != ship->previous.x || ship->position.z != ship->previous.z);
    ship->roll += (-steer*0.5f-ship->roll)*clamp(dt*8.0f,0.0f,1.0f);
    ship->yaw += (steer*0.22f-ship->yaw)*clamp(dt*8.0f,0.0f,1.0f);
    ship->pitch += (-forward*0.16f-ship->pitch)*clamp(dt*8.0f,0.0f,1.0f);
    if (held[57] && fireWait <= 0.0f) {
        if (fireBullet() || arcadeInteractive || aiShortSensors) fireWait = 0.18f;
    }
    hitFlash = clamp(hitFlash-dt,0.0f,1.0f);
    speed = 95.0f + clamp((float)score*0.015f,0.0f,65.0f);
    for (i = 1; i < FIRST_ROCK; ++i) {
        bullet = &bodies[i]; if (!bullet->active) continue;
        bullet->previous = bullet->position;
        if (arcadeSpaceFlight) bullet->position.y+=480.0f*dt;
        else bullet->position.z += 480.0f*dt;
        if ((arcadeSpaceFlight ? bullet->position.y : bullet->position.z) > 1050.0f) bullet->active=0;
    }
    for (i = FIRST_ROCK; i < BODY_COUNT; ++i) {
        rock = &bodies[i];
        if (!rock->active) {
            rock->respawn -= dt;
            if (rock->respawn <= 0.0f) resetRock(i,800.0f+(rand()%151));
            continue;
        }
        rock->previous = rock->position;
        if (arcadeSpaceFlight) rock->position.y-=speed*dt;
        else rock->position.z -= speed*dt;
        rock->yaw += rock->spin*dt; rock->pitch += rock->spin*0.6f*dt;
        if (rock->yaw > 2.0f*PI) rock->yaw -= 2.0f*PI;
        if (rock->yaw < -2.0f*PI) rock->yaw += 2.0f*PI;
        if (rock->pitch > 2.0f*PI) rock->pitch -= 2.0f*PI;
        if (rock->pitch < -2.0f*PI) rock->pitch += 2.0f*PI;
    }
    for (i = 1; i < FIRST_ROCK; ++i) {
        bullet = &bodies[i]; if (!bullet->active) continue;
        nearest = 2.0f; best = -1;
        for (j = FIRST_ROCK; j < BODY_COUNT; ++j) {
            rock = &bodies[j]; if (!rock->active) continue;
            hit = sweptHit(bullet,rock,bullet->radius+rock->radius);
            if (hit >= 0.0f && hit < nearest) { nearest = hit; best = j; }
        }
        if (best >= 0) {
            bullet->active = 0;
            rock = &bodies[best];
            if (rock->rockKind == ROCK_ARMORED) continue; /* Absorbe el disparo. */
            rock->active = 0; rock->respawn = 1.0f;
            arcadeAudioEffect(2);
            if (rock->rockKind == ROCK_GREEN) {
                ammunition = AMMO_CAPACITY; emptyAmmoSeconds = 0.0f;
            }
            ++kills;
            if (kills % ARCADE_ROCKS_PER_AWARD == 0L) {
                score = score > MAX_SCORE-100L ? MAX_SCORE : score+100L;
                scoreFlash = 0.3f;
            }
        }
    }
    for (i = FIRST_ROCK; i < BODY_COUNT; ++i) {
        rock = &bodies[i]; if (!rock->active) continue;
        /* Premiar una esquiva exige que antes hubiera riesgo real de choque
           al seguir recto. Una roca que pasa lejos no constituye una esquiva. */
        ahead=arcadeSpaceFlight ? rock->position.y-ship->position.y : rock->position.z-ship->position.z;
        if (ahead>0.0f && ahead<160.0f && fabs(rock->position.x-ship->position.x)<ship->radius+rock->radius &&
            (!arcadeSpaceFlight || fabs(rock->position.z-ship->position.z)<ship->radius+rock->radius))
            rock->threatenedShip = 1;
        if (sweptHit(ship,rock,ship->radius+rock->radius) >= 0.0f) {
            rock->touchedShip = 1; /* Tampoco premiar contactos durante invulnerabilidad. */
            if (invulnerable <= 0.0f) {
                if (arcadeSpaceFlight && shieldActive) {
                    /* Una carga absorbe exactamente un contacto, sin sumar dano. */
                    shieldActive=shieldCharged=0; energyWait=8.0f;
                    rock->active=0; rock->respawn=1.0f;
                    arcadeAudioEffect(ARCADE_CONFIRM_SOUND); continue;
                }
                rock->active = 0; rock->respawn = 1.0f; --lives; ++shipHits; invulnerable = 1.4f;
                hitFlash = 0.25f; arcadeAudioEffect(ARCADE_HIT_SOUND);
                if (lives == 0) {
                    if (arcadeInteractive) {
                        state = DYING; deathSeconds = 0.0f; deathMelodyPlayed=0; deathPosition = ship->position;
                        deathWasBot = arcadeAiControl; ship->active = 0;
#ifdef ARCADE_HAS_AUDIO
                        if (arcadeAudioReady) sb_mix_stop_voice(0);
#endif
                        arcadeAudioEffect(ARCADE_DEATH_SOUND);
                    } else finishGame(); /* El entrenador conserva terminal inmediato. */
                }
            }
        }
        /* La esfera completa debe pasar por detras. Marcar evita premiarla otra
           vez si la nave retrocede y vuelve a avanzar respecto de esa roca. */
        if (rock->active && !rock->passedShip &&
            (arcadeSpaceFlight ? rock->position.y+rock->radius < ship->position.y-ship->radius :
                rock->position.z+rock->radius < ship->position.z-ship->radius)) {
            rock->passedShip = 1;
            if (rock->threatenedShip && !rock->touchedShip && lives > 0) ++dodges;
        }
        if (rock->active && (arcadeSpaceFlight ? behindFlightCamera(rock) :
            rock->position.z < (arcadeInteractive || aiShortSensors ? -220.0f : -75.0f))) {
            rock->active = 0; rock->respawn = 0.2f;
        }
    }
    /* Una unica vida rara, precargada, sin alterar las reservas de obstaculos. */
    if ((arcadeInteractive || aiSectorSensors) && meshes[3].faceCount && state == PLAYING) {
        if (lifePickup.active) {
            lifePickup.previous = lifePickup.position;
            if (arcadeSpaceFlight) lifePickup.position.y-=speed*dt;
            else lifePickup.position.z -= speed*dt;
            lifePickup.yaw += 1.2f*dt;
            if (sweptHit(ship,&lifePickup,ship->radius+lifePickup.radius) >= 0.0f) {
                if (lives < shipLifeCapacity()) { ++lives; ++lifeGains; }
                lifePickup.active = 0; arcadeAudioEffect(ARCADE_CONFIRM_SOUND);
            } else if (arcadeSpaceFlight ? behindFlightCamera(&lifePickup) : lifePickup.position.z < -220.0f)
                lifePickup.active = 0;
        } else {
            lifeWait -= dt;
            if (lifeWait <= 0.0f) {
                lifeWait = 35.0f+rand()%26;
                if (lives < shipLifeCapacity()) {
                    lifePickup.position.x = (float)(rand()%181-90);
                    lifePickup.position.y = 8.0f; lifePickup.position.z = 700.0f;
                    if (arcadeSpaceFlight) {
                        lifePickup.position.x+=cameraFollowX;
                        lifePickup.position.y=700.0f; lifePickup.position.z=cameraFollowZ+(float)(rand()%201-100);
                    }
                    lifePickup.previous = lifePickup.position;
                    lifePickup.scale.x = lifePickup.scale.y = lifePickup.scale.z = 8.0f;
                    lifePickup.yaw = lifePickup.pitch = lifePickup.roll = 0.0f;
                    lifePickup.radius = 12.0f; lifePickup.active = 1;
                }
            }
        }
    }
    if (arcadeSpaceFlight && state==PLAYING) {
#ifndef NAVIA_LEGACY
        int target;
#endif
        updateEnergyPickup(dt,speed);
#ifndef NAVIA_LEGACY
        target=flightAim();
        if (target != aimedRock) {
            aimSeconds=0; if(target>=0) arcadeAudioEffect(ARCADE_LOCK_SOUND);
        } else aimSeconds+=dt;
        aimedRock=target;
#endif
    }
}

/* Camara: Y arriba y mirada hacia +Z desde atras de la nave.
   projectBodies recorta las caras que atraviesan el plano cercano. */
static int projectWorld(float x, float y, float z, PPPoint *point, float *depth) {
    float dx, dy = y-100.0f, dz = z+170.0f, side = x, forward = dz;
    float up, sx, sy;
    if (arcadeDebugLab) {
        /* Planta X/Z a escala uniforme: la altura ordena caras, no cambia su tamano. */
        *depth = 10000.0f-y; sx = 320.0f+x; sy = 220.0f-z;
    } else {
    /* El vuelo normal conserva el calculo original, sin el coste de orbitacion. */
    if (arcadeSpaceFlight) {
        dx=x-cameraX; dy=z-cameraZ; dz=y-cameraY;
        side=dx*cameraYawCos-dz*cameraYawSin;
        forward=dx*cameraYawSin+dz*cameraYawCos;
    } else if (state == INTRO || (arcadeInteractive && arcadeFrontMenu())) {
        dx = x-cameraX; dy = y-cameraY; dz = z-cameraZ;
        side = dx*cameraYawCos-dz*cameraYawSin;
        forward = dx*cameraYawSin+dz*cameraYawCos;
    }
    up = dy*cameraCos+forward*cameraSin;
    *depth = forward*cameraCos-dy*cameraSin;
    if (*depth < 40.0f) return 0;
    sx = (arcadeInteractive && arcadeFrontMenu() ? 410.0f :
          (state == INTRO ? 410.0f-90.0f*introBlend : 320.0f)) + side*330.0f / *depth;
    sy = 190.0f - up*330.0f / *depth;
    }
    if (!(sx >= -PP_COORD_LIMIT && sx <= PP_COORD_LIMIT &&
          sy >= -PP_COORD_LIMIT && sy <= PP_COORD_LIMIT)) return 0;
    point->x = (int)sx; point->y = (int)sy;
    return 1;
}

static void floorLine(float x1, float z1, float x2, float z2, int color) {
    PPPoint a, b;
    float depth;
    if (projectWorld(x1,-24.0f,z1,&a,&depth) && projectWorld(x2,-24.0f,z2,&b,&depth)) {
        setcolor(color); line(a.x,a.y,b.x,b.y);
    }
}

static void drawFloor() {
    int i, lane;
    float z;
    /* Solo rejilla en perspectiva: sin bandas horizontales fijas de horizonte. */
    for (i = 0; i < GRID_COUNT; ++i) {
        z = gridZ[i];
        floorLine(-160.0f,z,160.0f,z,z > 700.0f ? BLUE : CYAN);
        for (lane = -4; lane <= 4; ++lane)
            floorLine(lane*40.0f,z,lane*40.0f,z+GRID_STEP,BLUE);
        floorLine(-160.0f,z,-160.0f,z+GRID_STEP,MAGENTA);
        floorLine(160.0f,z,160.0f,z+GRID_STEP,MAGENTA);
    }
}

static int compareDepth(const void *a, const void *b) {
    int left = *(const int *)a, right = *(const int *)b;
    if (scene[left].depth < scene[right].depth) return 1;
    if (scene[left].depth > scene[right].depth) return -1;
    return left < right ? -1 : left != right;
}

static Body *sceneBody(int id) {
    return id == BODY_COUNT ? &lifePickup : (id == BODY_COUNT+1 ? &energyPickup : &bodies[id]);
}

/* Recortar caras contra el plano cercano evita que desaparezcan de golpe
   cuando solo uno de sus vertices pasa por detras de la camara. */
static int clipNearFace(const MeshFace *source, SceneFace *face) {
    Vec3 output[FACE_POINTS+2], a, b, intersection;
    float da, db, t, depth;
    int i, count = 0;
    a = worldVertex[source->vertex[source->count-1]];
    da=viewDepth(a.x,a.y,a.z);
    for (i = 0; i < source->count; ++i) {
        b = worldVertex[source->vertex[i]];
        db=viewDepth(b.x,b.y,b.z);
        if ((da >= 40.5f) != (db >= 40.5f)) {
            t = (40.5f-da)/(db-da);
            intersection.x = a.x+(b.x-a.x)*t; intersection.y = a.y+(b.y-a.y)*t;
            intersection.z = a.z+(b.z-a.z)*t;
            output[count++] = intersection;
        }
        if (db >= 40.5f) output[count++] = b;
        a = b; da = db;
    }
    face->count = count; face->depth = 0.0f;
    if (count < 3) return 0;
    for (i = 0; i < count; ++i) {
        if (!projectWorld(output[i].x,output[i].y,output[i].z,&face->point[i],&depth)) return 0;
        face->depth += depth/count;
    }
    return 1;
}

static void projectBodies() {
    int i, j, k, index, ok;
    float sy, cy, sp, cp, sr, cr, x, y, z, t;
    Body *body;
    Mesh *mesh;
    SceneFace *face;
    visibleCount = 0;
    for (i = 0; i < BODY_COUNT+2; ++i) {
        body = sceneBody(i); mesh = &meshes[body->mesh];
        ok = body->active && !(i == 0 && state == PLAYING &&
                              invulnerable > 0.0f && ((int)(invulnerable*12.0f) & 1));
        if (ok) {
            sy = (float)sin(body->yaw); cy = (float)cos(body->yaw);
            sp = (float)sin(body->pitch); cp = (float)cos(body->pitch);
            sr = (float)sin(body->roll); cr = (float)cos(body->roll);
            for (j = 0; j < mesh->vertexCount; ++j) {
                x = mesh->vertex[j].x*body->scale.x;
                y = mesh->vertex[j].y*body->scale.y;
                z = mesh->vertex[j].z*body->scale.z;
                t = y*cp-z*sp; z = y*sp+z*cp; y = t;
                t = x*cy+z*sy; z = -x*sy+z*cy; x = t;
                t = x*cr-y*sr; y = x*sr+y*cr; x = t;
                /* OBJ clasicos: Y arriba/+Z nariz. En vuelo nuevo: Z arriba/+Y nariz. */
                if (arcadeSpaceFlight) { t=y; y=z; z=t; }
                worldVertex[j].x = x+body->position.x; worldVertex[j].y = y+body->position.y;
                worldVertex[j].z = z+body->position.z;
                projectedOk[j] = projectWorld(x+body->position.x,y+body->position.y,
                    z+body->position.z,&projected[j],&vertexDepth[j]);
            }
        }
        for (j = 0; j < mesh->faceCount; ++j) {
            face = &scene[body->firstFace+j]; face->shown = 0;
            if (body->mesh == 2) {
                /* Tinte por instancia: geometria y luz siguen compartidas. */
                index = mesh->face[j].color;
                index = index == YELLOW || index == LIGHTGRAY;
                face->color = body->rockKind == ROCK_RED ? (index ? LIGHTRED : RED) :
                    (body->rockKind == ROCK_GREEN ? (index ? YELLOW : BROWN) :
                    (index ? LIGHTGRAY : DARKGRAY));
            }
            if (!ok) continue;
            face->count = mesh->face[j].count;
            face->depth = 0.0f;
            for (k = 0; k < face->count; ++k) {
                index = mesh->face[j].vertex[k];
                if (!projectedOk[index]) break;
                face->point[k] = projected[index];
                face->depth += vertexDepth[index]/face->count;
            }
            /* Desde -Z, el recorrido OBJ exterior ya resulta horario en pantalla. */
            if ((k == face->count || clipNearFace(&mesh->face[j],face)) && pp_is_front(face->point,face->count)) {
                face->shown = 1; faceOrder[visibleCount++] = body->firstFace+j;
            }
        }
    }
    qsort(faceOrder,visibleCount,sizeof(faceOrder[0]),compareDepth);
}

static void drawBodies() {
    int i, j, xy[(FACE_POINTS+3)*2];
    SceneFace *face;
    projectBodies();
    for (i = 0; i < visibleCount; ++i) {
        face = &scene[faceOrder[i]];
        for (j = 0; j < face->count; ++j) {
            xy[j*2] = face->point[j].x; xy[j*2+1] = face->point[j].y;
        }
        xy[j*2] = xy[0]; xy[j*2+1] = xy[1];
        setfillstyle(SOLID_FILL,face->color); fillpoly(face->count,xy);
        setcolor(sceneBody(face->body)->mesh == 1 ? WHITE : BLACK);
        drawpoly(face->count+1,xy);
    }
}

static int validInitials(const char *name) {
    int i;
    if (strlen(name) != 3) return 0;
    for (i = 0; i < 3; ++i) if (name[i] < 'A' || name[i] > 'Z') return 0;
    return 1;
}

static void rankScore(const char *name, long points) {
    int i, j;
    for (i = 0; i < 5; ++i) {
        if (leaders[i].name[0] == '-' || points > leaders[i].points) {
            for (j = 4; j > i; --j) leaders[j] = leaders[j-1];
            strcpy(leaders[i].name,name); leaders[i].points = points; return;
        }
    }
}

/* El historial completo permanece en disco; solo los cinco mejores van a RAM.
   No se abre este archivo durante el estado PLAYING. */
static int loadScores(const char *path) {
    FILE *file;
    char line[160], name[4];
    long points;
    unsigned long seconds;
    int i, ok;
    for (i = 0; i < 5; ++i) { strcpy(leaders[i].name,"---"); leaders[i].points = 0L; }
    errno = 0; file = fopen(path,"r");
    if (!file) return errno == ENOENT;
    while (fgets(line,sizeof(line),file)) {
        /* Saltar registros truncados o manipulados, sin ordenarlos como validos. */
        if (!strchr(line,'\n') && !feof(file)) {
            while (fgets(line,sizeof(line),file) && !strchr(line,'\n')) { }
            continue;
        }
        if (sscanf(line,"%3s %ld %lu",name,&points,&seconds) == 3 &&
            validInitials(name) && points >= 0L && points <= MAX_SCORE) rankScore(name,points);
    }
    ok = !ferror(file);
    if (fclose(file) != 0) ok = 0;
    return ok;
}

static int appendScore(const char *path, const char *name, long points, unsigned long seconds) {
    FILE *file;
    struct date date;
    struct time time;
    int ok;
    if (!validInitials(name) || points < 0L || points > MAX_SCORE) return 0;
    file = fopen(path,"a");
    if (!file) return 0;
    getdate(&date); gettime(&time);
    ok = fprintf(file,"%s %ld %lu %04d-%02d-%02d %02d:%02d:%02d\n",name,points,seconds,
        date.da_year,date.da_mon,date.da_day,time.ti_hour,time.ti_min,time.ti_sec) > 0;
    if (fflush(file) != 0) ok = 0;
    if (fclose(file) != 0) ok = 0;
    return ok;
}

static int recordCurrentScore() {
    if (!appendScore(scorePath,initials,score,(unsigned long)playSeconds)) {
        strcpy(scoreMessage,"ERROR AL GUARDAR. ENTER: REINTENTAR"); return 0;
    }
    arcadeAudioEffect(ARCADE_CONFIRM_SOUND); rankScore(initials,score);
    strcpy(scoreMessage,"PUNTAJE GUARDADO"); state = SAVED; return 1;
}

static char scanLetter(int scan) {
    static const char top[] = "QWERTYUIOP", middle[] = "ASDFGHJKL", bottom[] = "ZXCVBNM";
    if (scan >= 16 && scan <= 25) return top[scan-16];
    if (scan >= 30 && scan <= 38) return middle[scan-30];
    if (scan >= 44 && scan <= 50) return bottom[scan-44];
    return 0;
}

static void returnFromSettings() {
    state = settingsReturn; menuChoice = settingsReturnChoice;
}

static void activateArcadeButton() {
    /* Alternar control ya emite su confirmacion si existe un modelo valido. */
    if (state == AI_SETTINGS && arcadeAIModelButton() && menuChoice == 0) {
        toggleArcadeControl(); return;
    }
    arcadeAudioEffect(ARCADE_CONFIRM_SOUND);
    if ((state == MENU || state == PAUSED) && menuChoice == 1) {
        settingsReturn = state; settingsReturnChoice = menuChoice;
        state = CONFIGURATION; menuChoice = 0;
    } else if (state == MENU) {
        if (menuChoice == 0) { state = SELECT_PILOT; menuChoice = 0; }
        else if (menuChoice == 2) { state = HIGH_SCORES; menuChoice = 0; }
        else if (menuChoice == 3) state = EXIT_GAME;
    } else if (state == PAUSED) {
        if (menuChoice == 0) state = PLAYING;
        else if (menuChoice == 2) finishGame();
    } else if (state == CONFIGURATION) {
#ifdef ARCADE_HAS_AUDIO
        if (menuChoice == 0) toggleArcadeAudio();
#endif
        if (menuChoice == 1) { state = AI_SETTINGS; menuChoice = 0; }
        if (menuChoice == 2) returnFromSettings();
    } else if (state == AI_SETTINGS) {
        if (menuChoice == arcadeAIModelButton()) { readCatalogPage(0); state = AI_MODELS; menuChoice = 0; }
        else { state = CONFIGURATION; menuChoice = 1; }
    } else if (state == AI_MODELS) {
        if (menuChoice < catalogCount) {
            if (loadCatalogNetwork(catalogRows[menuChoice].name,catalogRows[menuChoice].label)) {
                if (!saveCatalogChoice(&catalogRows[menuChoice]))
                    strcpy(arcadeAiNotice,"MODELO CARGADO; SELECCION NO GUARDADA");
                state = AI_SETTINGS; menuChoice = arcadeAIModelButton();
            } else strcpy(arcadeAiNotice,"ERROR: MODELO AUSENTE O INVALIDO");
        } else if (menuChoice == catalogCount) {
            readCatalogPage(catalogPage > 0 ? catalogPage-1 : 0); menuChoice = catalogCount;
        } else if (menuChoice == catalogCount+1) {
            readCatalogPage((catalogPage+1)*CATALOG_PAGE_SIZE < catalogTotal ? catalogPage+1 : catalogPage);
            menuChoice = catalogCount+1;
        } else { state = AI_SETTINGS; menuChoice = arcadeAIModelButton(); }
    } else if (state == SELECT_PILOT) {
        if (menuChoice == 0) { arcadeAiControl = 0; beginArcadeGame(); }
        else if (menuChoice == 1) {
            if (arcadeAiReady || reloadArcadeAI()) { arcadeAiControl = 1; beginArcadeGame(); }
        } else { state = MENU; menuChoice = 0; }
    } else if (state == HIGH_SCORES) { state = MENU; menuChoice = 2; }
}

/* Procesar eventos en su orden de llegada para conservar el orden de las letras. */
static void handleUI() {
    int i, count = arcadeButtonCount(), direction;
    char letter;
    if (pressed[61]) arcadeCollisionDebug = !arcadeCollisionDebug; /* F3, scan code BIOS. */
    if (pressed[64]) { /* F6: ocultar mallas/fondo, conservar geometria de diagnostico. */
        arcadeGeometryOnly = !arcadeGeometryOnly;
        if (arcadeGeometryOnly) arcadeCollisionDebug = 1;
    }
    if (arcadeDebugLab) { handleDebugLabInput(); return; }
#ifdef ARCADE_HAS_AUDIO
    /* M conserva su funcion de letra en el registro de iniciales. */
    if (state != ENTER_NAME && state != SAVED && state != EXIT_GAME && pressed[50])
        toggleArcadeAudio();
#endif
    if (count) {
        direction = (pressed[80] || pressed[77])-(pressed[72] || pressed[75]);
        if (direction && count > 1) {
            menuChoice = (menuChoice+direction+count)%count;
            arcadeAudioEffect(ARCADE_NAV_SOUND);
        }
        if (pressed[1] || (state == PAUSED && pressed[25])) {
            arcadeAudioEffect(ARCADE_CONFIRM_SOUND);
            if (state == MENU) state = EXIT_GAME;
            else if (state == PAUSED) state = PLAYING;
            else if (state == CONFIGURATION) returnFromSettings();
            else if (state == AI_SETTINGS) { state = CONFIGURATION; menuChoice = 1; }
            else if (state == AI_MODELS) { state = AI_SETTINGS; menuChoice = arcadeAIModelButton(); }
            else if (state == SELECT_PILOT) { state = MENU; menuChoice = 0; }
            else { state = MENU; menuChoice = 2; }
        } else if (pressed[28]) activateArcadeButton();
    } else if (state == INTRO) {
        if (pressed[1]) enterMenu(); /* Cancelar la entrada no registra una partida. */
    } else if (state == PLAYING) {
        if (arcadeSpaceFlight && pressed[34] && shieldCharged) shieldActive=1; /* G, sin repeticion. */
        if (pressed[1] || pressed[25]) {
            state = PAUSED; menuChoice = 0; arcadeAudioEffect(ARCADE_CONFIRM_SOUND);
        }
    } else if (state == ENTER_NAME) {
        for (i = 0; i < eventCount; ++i) {
            letter = scanLetter(events[i]);
            if (letter && !botScoreAttempted && initialsLength < 3) {
                initials[initialsLength++] = letter; initials[initialsLength] = 0;
            } else if (events[i] == 14 && !botScoreAttempted && initialsLength > 0) initials[--initialsLength] = 0;
            else if (events[i] == 28 && initialsLength == 3) {
                recordCurrentScore();
                break;
            }
        }
    } else if (state == SAVED && pressed[28]) {
        arcadeAudioEffect(ARCADE_CONFIRM_SOUND); enterMenu();
    }
}

static void centered(int y, const char *text, int color, int size) {
    settextstyle(DEFAULT_FONT,HORIZ_DIR,size); setcolor(color);
    outtextxy((640-textwidth((char *)text))/2,y,(char *)text);
    settextstyle(DEFAULT_FONT,HORIZ_DIR,1);
}

static void panel(int left, int top, int right, int bottom) {
    setfillstyle(SOLID_FILL,BLACK); bar(left,top,right,bottom);
    setcolor(MAGENTA); rectangle(left,top,right,bottom);
    setcolor(BLUE); rectangle(left-2,top-2,right+2,bottom+2);
}

/* Texto sin relleno: el paisaje sigue visible entre letras y botones. */
static void arcadeMenuText(int y, const char *text, int color, int size) {
    if (!arcadeFrontMenu()) { centered(y,text,color,size); return; }
    settextstyle(DEFAULT_FONT,HORIZ_DIR,size); setcolor(BLACK);
    outtextxy(19,y+1,(char *)text); setcolor(color); outtextxy(18,y,(char *)text);
    settextstyle(DEFAULT_FONT,HORIZ_DIR,1);
}

static void arcadeMenuPanel(int left, int top, int right, int bottom) {
    if (!arcadeFrontMenu()) panel(left,top,right,bottom);
}

/* Sprites vectoriales pequenos: sin imagenes externas ni asignaciones por frame. */
static void drawHeartSprite(int x, int y, int filled) {
    static const int shape[16] = {9,3,4,0,0,3,0,8,9,16,18,8,18,3,14,0};
    int points[16], i;
    for (i=0;i<8;++i) { points[i*2]=x+shape[i*2]; points[i*2+1]=y+shape[i*2+1]; }
    setfillstyle(SOLID_FILL,filled ? RED : BLACK); fillpoly(8,points);
    setcolor(filled ? LIGHTRED : DARKGRAY); drawpoly(8,points);
    line(x+shape[14],y+shape[15],x+shape[0],y+shape[1]);
}

static void drawBulletSprite(int x, int y, int filled) {
    int points[10] = {x+4,y,x,y+5,x,y+17,x+8,y+17,x+8,y+5};
    setfillstyle(SOLID_FILL,filled ? YELLOW : BLACK); fillpoly(5,points);
    setcolor(filled ? WHITE : DARKGRAY); drawpoly(5,points);
    line(x+8,y+5,x+4,y); line(x,y+13,x+8,y+13);
}

static void drawNeuralSprite() {
    int i,j;
    setcolor(CYAN);
    for (i=0;i<3;++i) for(j=0;j<2;++j) line(594,330+i*7,613,334+j*9);
    for(j=0;j<2;++j) line(613,334+j*9,633,338);
    setcolor(LIGHTCYAN); setfillstyle(SOLID_FILL,BLUE);
    for(i=0;i<3;++i) fillellipse(594,330+i*7,2,2);
    for(j=0;j<2;++j) fillellipse(613,334+j*9,2,2);
    fillellipse(633,338,3,3);
}

static void drawHUD() {
    char text[32];
    int i;
    setfillstyle(SOLID_FILL,BLACK); bar(0,0,639,29); bar(0,324,639,349);
    for(i=0;i<shipLifeCapacity();++i) drawHeartSprite(10+i*24,6,i<lives);
    sprintf(text,"%07ld",score); settextstyle(DEFAULT_FONT,HORIZ_DIR,2);
    setcolor(scoreFlash>0.0f ? YELLOW : WHITE); outtextxy(628-textwidth(text),7,text);
    settextstyle(DEFAULT_FONT,HORIZ_DIR,1);
    for(i=0;i<AMMO_CAPACITY;++i) drawBulletSprite(12+i*19,328,i<ammunition);
    if (!ammunition) {
        sprintf(text,"%ds",(int)ceil(AMMO_RESTORE_SECONDS-emptyAmmoSeconds));
        setcolor(LIGHTGRAY); outtextxy(78,336,text);
    }
    if(arcadeAiControl) drawNeuralSprite();
    if(arcadeSpaceFlight) {
        setcolor(shieldCharged ? LIGHTCYAN : DARKGRAY);
        outtextxy(370,335,shieldActive ? "ESCUDO ACTIVO" :
            (shieldCharged ? "G: ESCUDO LISTO" : "ESCUDO: BUSCAR ORBE"));
    }
    if(hitFlash>0.0f) { setcolor(LIGHTRED); rectangle(0,0,639,349); }
}

/* Explosion corta con 16 particulas; las rocas y el marcador ya estan congelados. */
/* Cuatro fases sobre el objetivo real; el punto sigue su proyeccion cada frame. */
#ifndef NAVIA_LEGACY
static void drawAimMarker() {
    PPPoint center; float depth; int radius,phase,r,x,y;
    Body *rock;
    if(!arcadeSpaceFlight || aimedRock<FIRST_ROCK || state!=PLAYING) return;
    rock=&bodies[aimedRock]; if(!rock->active) return;
    if(!projectWorld(rock->position.x,rock->position.y,rock->position.z,&center,&depth)) return;
    radius=(int)(330.0f*rock->radius/depth)+5;
    radius=(int)clamp((float)radius,8,85); phase=((int)(aimSeconds/.12f))%4;
    x=center.x; y=center.y;
    if(x<radius+15 || x>624-radius || y<radius+15 || y>286-radius) return;
    setcolor(LIGHTCYAN);
    if(phase<3) { r=radius+(2-phase)*7; circle(x,y,r); }
    else {
        r=radius+8;
        line(x,y-r-7,x,y-r); line(x,y-r,x-4,y-r-4); line(x,y-r,x+4,y-r-4);
        line(x,y+r+7,x,y+r); line(x,y+r,x-4,y+r+4); line(x,y+r,x+4,y+r+4);
        line(x-r-7,y,x-r,y); line(x-r,y,x-r-4,y-4); line(x-r,y,x-r-4,y+4);
        line(x+r+7,y,x+r,y); line(x+r,y,x+r+4,y-4); line(x+r,y,x+r+4,y+4);
    }
}

#else
#define drawAimMarker() ((void)0)
#endif

static void drawShipExplosion() {
    static const int dx[8]={10,7,0,-7,-10,-7,0,7};
    static const int dy[8]={0,7,10,7,0,-7,-10,-7};
    PPPoint center;
    float depth;
    int i,radius,x,y;
    if(deathSeconds>0.85f || !projectWorld(deathPosition.x,deathPosition.y,deathPosition.z,&center,&depth)) return;
    radius=5+(int)(deathSeconds*65.0f);
    setcolor(deathSeconds<0.3f ? YELLOW : RED);
    circle(center.x,center.y,radius/2);
    for(i=0;i<16;++i) {
        x=center.x+dx[i%8]*radius/(i<8 ? 10 : 17);
        y=center.y+dy[i%8]*radius/(i<8 ? 10 : 17);
        setfillstyle(SOLID_FILL,i%3==0 ? WHITE : (deathSeconds<0.4f ? YELLOW : LIGHTRED));
        fillellipse(x,y,deathSeconds<0.4f ? 3 : 1,deathSeconds<0.4f ? 3 : 1);
    }
}

static void drawArcadeButton(int index, const char *label) {
    int top = arcadeButtonTop(index);
    int left = arcadeButtonLeft(), right = arcadeButtonRight(), height = arcadeButtonHeight();
    if (arcadeFrontMenu()) {
        /* Solo contorno e indicador; ninguna barra borra el fondo animado. */
        setcolor(menuChoice == index ? LIGHTCYAN : DARKGRAY);
        rectangle(left,top,right,top+height);
        setcolor(BLACK); outtextxy(left+15,top+9,(char *)label);
        setcolor(menuChoice == index ? WHITE : LIGHTGRAY);
        outtextxy(left+14,top+8,(char *)label);
        if (menuChoice == index) outtextxy(left+4,top+8,">");
        return;
    }
    setfillstyle(SOLID_FILL,menuChoice == index ? BLUE : BLACK);
    bar(201,top+1,439,top+27);
    setcolor(menuChoice == index ? LIGHTCYAN : DARKGRAY);
    rectangle(200,top,440,top+28);
    centered(top+10,label,WHITE,1);
}

static void drawMenu() {
    arcadeMenuText(38,"NEON RAID",LIGHTCYAN,2);
    arcadeMenuText(76,"MENU PRINCIPAL",LIGHTGRAY,1);
    drawArcadeButton(0,"INICIO"); drawArcadeButton(1,"CONFIGURACION");
    drawArcadeButton(2,"PUNTUACIONES"); drawArcadeButton(3,"EXIT");
    arcadeMenuText(284,"FLECHAS / ENTER O CLIC",CYAN,1);
    arcadeMenuText(318,scoreMessage[0] ? scoreMessage : "WASD: VOLAR  ESPACIO: FUEGO  G: ESCUDO",LIGHTGRAY,1);
#ifdef ARCADE_HAS_AUDIO
    arcadeMenuText(338,arcadeAudioNotice,arcadeAudioReady ? LIGHTGRAY : LIGHTRED,1);
#endif
}

static void drawPause() {
    panel(130,81,510,289);
    centered(94,"PAUSA",YELLOW,2);
    drawArcadeButton(0,"REANUDAR"); drawArcadeButton(1,"CONFIGURACION");
    drawArcadeButton(2,"SALIR");
    centered(248,"SALIR: REGISTRAR PUNTUACION",LIGHTGRAY,1);
    centered(269,"ESC / P: REANUDAR",CYAN,1);
}

static void drawSettings() {
    arcadeMenuPanel(80,81,560,307);
    arcadeMenuText(arcadeFrontMenu() ? 72 : 94,"CONFIGURACION",YELLOW,2);
#ifdef ARCADE_HAS_AUDIO
    drawArcadeButton(0,!arcadeAudioReady ? "AUDIO: NO DISPONIBLE" :
        (arcadeAudioMuted ? "AUDIO: NO" : "AUDIO: SI"));
#else
    drawArcadeButton(0,"AUDIO: NO DISPONIBLE");
#endif
    drawArcadeButton(1,"IA");
    drawArcadeButton(2,"VOLVER");
    arcadeMenuText(246,"ROJO: PUNTOS  AMARILLO: MUNICION",LIGHTGRAY,1);
    arcadeMenuText(267,"LA ELECCION DE IA QUEDA GUARDADA",LIGHTGRAY,1);
    arcadeMenuText(289,"ESC: VOLVER",CYAN,1);
}

static void drawPilotSelection() {
    arcadeMenuText(38,"NEON RAID",LIGHTCYAN,2); arcadeMenuPanel(80,88,560,308);
    arcadeMenuText(90,"QUIEN PILOTARA LA NAVE?",YELLOW,1);
    drawArcadeButton(0,"PERSONA"); drawArcadeButton(1,aiFlightSensors ? "IA (VUELO 3D)" : "IA (CLASICA)"); drawArcadeButton(2,"VOLVER");
    if(!arcadeAiReady) arcadeMenuText(253,"IA REQUIERE UN MODELO ENTRENADO",LIGHTGRAY,1);
    else arcadeMenuText(253,aiFlightSensors ? "IA: VUELO X/Z, DISPARO Y ESCUDO" : "IA: CONSERVA REGLAS CLASICAS",LIGHTGRAY,1);
    arcadeMenuText(282,"FLECHAS / ENTER O CLIC",CYAN,1);
}

static void drawAISettings() {
    char text[80];
    int rays = aiNeural ? AI_RAYS : 3;
#ifndef NAVIA_LEGACY
    if(nfReady) rays = AI_RAYS;
#endif
    arcadeMenuPanel(70,80,570,318); arcadeMenuText(arcadeFrontMenu() ? 72 : 94,"IA",YELLOW,2);
    if (arcadeAIModelButton()) drawArcadeButton(0,arcadeAiControl ? "CONTROL: IA" : "CONTROL: PERSONA");
    drawArcadeButton(arcadeAIModelButton(),"ELEGIR ENTRENAMIENTO");
    drawArcadeButton(arcadeAIModelButton()+1,"VOLVER");
    sprintf(text,"%.58s",arcadeAiNotice); arcadeMenuText(243,text,LIGHTGRAY,1);
    if (aiLateralSensors) strcpy(text,"N13: 7 RAYOS | SOLO A/D | F3: VER");
    else if (aiHullSensors) strcpy(text,"M12: 8 SECTORES + 2 ALAS | F3: VER");
    else if (aiSectorSensors) strcpy(text,"SENSORES: 180 | 8 SECTORES | F3: VER");
    else sprintf(text,"RAYCAST: %d UNIDADES | %d RAYOS",aiShortSensors ? 180 : 360,rays);
    arcadeMenuText(260,text,CYAN,1);
    sprintf(text,"ESTADO: %s",arcadeAiReady ? "MODELO DISPONIBLE" : "SIN MODELO VALIDO");
    arcadeMenuText(277,text,arcadeAiReady ? LIGHTGREEN : LIGHTRED,1);
    arcadeMenuText(300,"ESC: VOLVER A CONFIGURACION",LIGHTGRAY,1);
}

static void drawAIModels() {
    int i;
    char text[80];
    arcadeMenuPanel(65,48,575,340); arcadeMenuText(62,"ENTRENAMIENTOS IA",YELLOW,arcadeFrontMenu() ? 1 : 2);
    for (i = 0; i < catalogCount; ++i) drawArcadeButton(i,catalogRows[i].label);
    drawArcadeButton(catalogCount,catalogPage ? "PAGINA ANTERIOR" : "PRIMERA PAGINA");
    drawArcadeButton(catalogCount+1,(catalogPage+1)*CATALOG_PAGE_SIZE < catalogTotal ?
                     "PAGINA SIGUIENTE" : "ULTIMA PAGINA");
    drawArcadeButton(catalogCount+2,"VOLVER");
    sprintf(text,"PAGINA %d/%d | %d MODELOS",catalogPage+1,
            catalogTotal ? (catalogTotal+CATALOG_PAGE_SIZE-1)/CATALOG_PAGE_SIZE : 1,catalogTotal);
    arcadeMenuText(306,text,LIGHTGRAY,1);
    arcadeMenuText(323,catalogTotal ? "FECHA Y HORA DEL GUARDADO" :
             "SIN CATALOGO: NAVIA --catalog",LIGHTCYAN,1);
    if (!strncmp(arcadeAiNotice,"ERROR:",6)) arcadeMenuText(342,arcadeAiNotice,LIGHTRED,1);
}

static void drawHighScores() {
    int i;
    char text[80];
    arcadeMenuText(38,"NEON RAID",LIGHTCYAN,2);
    arcadeMenuText(92,"MEJORES PUNTUACIONES",YELLOW,1);
    for (i = 0; i < 5; ++i) {
        sprintf(text,"%d.  %s       %07ld",i+1,leaders[i].name,leaders[i].points);
        arcadeMenuText(126+i*24,text,i == 0 ? WHITE : LIGHTGRAY,1);
    }
    drawArcadeButton(0,"VOLVER");
    arcadeMenuText(318,"ENTER / ESC O CLIC: VOLVER",CYAN,1);
}

static void drawGameOver() {
    char text[90], name[4];
    int i;
    panel(108,100,532,294);
    centered(116,"FIN DE PARTIDA",LIGHTRED,2);
    sprintf(text,"PUNTOS %07ld   ROCAS %ld",score,kills); centered(151,text,WHITE,1);
    for (i = 0; i < 3; ++i) name[i] = i < initialsLength ? initials[i] : '_';
    name[3] = 0; centered(180,name,YELLOW,3);
    centered(218,botScoreAttempted ? "PILOTO IA: REGISTRO AUTOMATICO BOT" : "ESCRIBE 3 LETRAS / BORRAR: BACKSPACE",LIGHTGRAY,1);
    centered(237,state == SAVED ? "ENTER: VOLVER AL MENU" : "ENTER: GUARDAR PUNTAJE",CYAN,1);
    if (scoreMessage[0]) centered(269,scoreMessage,state == SAVED ? LIGHTGREEN : LIGHTRED,1);
}

#include "NAVDBG.H"

/* El observador siempre dibuja; el juego solo al activar F3. */
static void drawPolicySensors() {
    debugSensors(0);
}

static void renderFrame() {
    int geometryOnly = arcadeGeometryOnly && (state == PLAYING || state == PAUSED || state == DYING);
    setactivepage(page); cleardevice();
    if (!geometryOnly) {
        /* El inicio es vuelo en el espacio; la partida y el laboratorio mantienen suelo. */
        if (!arcadeInteractive) drawFloor();
        drawBodies();
        if (arcadeSpaceFlight && shieldActive && bodies[0].active) {
            Body shield=bodies[0]; shield.radius+=4.0f; debugSphere(&shield,LIGHTCYAN);
        }
    }
    if (!geometryOnly) drawAimMarker();
    if ((arcadeCollisionDebug || geometryOnly) && (state == PLAYING || state == PAUSED || state == DYING)) drawCollisionDebug();
    if (arcadeDebugLab) drawDebugLabPanel();
    else if (!geometryOnly) {
    if (state == MENU) drawMenu();
    else if (state == HIGH_SCORES) drawHighScores();
    else if (state == SELECT_PILOT) drawPilotSelection();
    else if (state == AI_SETTINGS && settingsReturn == MENU) drawAISettings();
    else if (state == AI_MODELS && settingsReturn == MENU) drawAIModels();
    else if (state == CONFIGURATION && settingsReturn == MENU) drawSettings();
    else {
        if(state == DYING) drawShipExplosion();
        if (state != INTRO) drawHUD(); /* Entregar la interfaz junto con el control. */
        if (state == AI_SETTINGS) drawAISettings();
        else if (state == AI_MODELS) drawAIModels();
        else if (state == PAUSED) drawPause();
        else if (state == CONFIGURATION) drawSettings();
        else if (state == ENTER_NAME || state == SAVED) drawGameOver();
    }
    /* Cursor propio, sin rastros entre las dos paginas BGI. */
    if (arcadeMouseReady && (state == PLAYING || arcadeButtonCount())) {
        union REGS in, out;
        memset(&in,0,sizeof(in)); in.x.ax = 3; int86(0x33,&in,&out);
        setcolor(WHITE); line(out.x.cx-3,out.x.dx,out.x.cx+3,out.x.dx);
        line(out.x.cx,out.x.dx-3,out.x.cx,out.x.dx+3);
    }
    }
    waitRetrace(); setvisualpage(page); waitRetrace(); page = 1-page;
}

/* El arnes usa su entrada propia; carga y observador se compilan en ARCADE real. */
#ifndef ARCADE_NO_MAIN
static void loadingScreen(int percent, const char *label) {
    setactivepage(0); cleardevice();
    centered(108,"NEON RAID",LIGHTCYAN,3);
    centered(163,label,WHITE,1);
    setcolor(MAGENTA); rectangle(178,200,462,218);
    setfillstyle(SOLID_FILL,CYAN);
    if (percent > 0) bar(181,203,181+percent*278/100,215);
    centered(248,"CARGA UNICA DE MODELOS Y RESERVAS",LIGHTGRAY,1);
    setvisualpage(0);
}

/* Observador de solo lectura: sin ISR, IA propia, colisiones ni archivos arcade. */
static void runLiveArcade() {
    char text[90];
    int key, quit = 0;
    unsigned long last = gameMillis();
    int h, w;
    aiNeural = readNetworkSelection(&h,&w);
    if (!aiNeural) aiShortSensors = 0; /* La tabla conserva sus rayos originales. */
    memset(&livePacket,0,sizeof(livePacket));
    while (!quit && access(liveOnPath,0) == 0) {
        if (readLiveFrame()) last = gameMillis();
        while (kbhit()) {
            key = getch(); if (key == 0 || key == 224) { getch(); continue; }
            if (key == 27 || key == 22) quit = 1;
        }
        setactivepage(page); cleardevice(); drawFloor();
        if (livePacket.serial) {
            drawBodies(); drawPolicySensors();
        }
        setfillstyle(SOLID_FILL,BLACK); bar(0,0,639,45); bar(0,321,639,349);
        setcolor(LIGHTCYAN); outtextxy(8,6,"ARCADE | ENTRENAMIENTO EN VIVO | SOLO LECTURA");
        sprintf(text,"EP %lu  ROCAS %ld  PUNTOS %ld  BALAS %d/3  A%d",livePacket.episode,
            kills,score,ammunition,livePacket.action); setcolor(YELLOW); outtextxy(8,23,text);
        sprintf(text,"AGOTAMIENTOS %lu (-0.25 c/u)  EPS %.3f  R %+.3f",ammoDepletions,
            livePacket.epsilon,livePacket.reward); setcolor(LIGHTGRAY); outtextxy(8,326,text);
        outtextxy(8,340,!livePacket.serial ? "ESPERANDO CUADROS DEL ENTRENADOR..." :
            (gameMillis()-last > 1500UL ? "SIN CUADROS NUEVOS / ENTRENADOR DETENIDO" :
             (livePacket.paused ? "PAUSA EN NAVIA | ESC: cerrar observador" :
              "MISMA PARTIDA DE NAVIA | LIMITE 2x | ESC: cerrar")));
        waitRetrace(); setvisualpage(page); waitRetrace(); page = 1-page; delay(15);
    }
}

int main(int argc, char *argv[]) {
    int gd = VGA, gm = VGAMED, error;
    unsigned long now, previous, frameStart, elapsed, accumulator = 0UL;
    if (argc == 3 && !strcmp(argv[1],"--live")) configureLiveSlot(atoi(argv[2]));
    initgraph(&gd,&gm,"BGI"); error = graphresult();
    if (error != grOk) { printf("BGI: %s\n",grapherrormsg(error)); return 1; }
    setbkcolor(BLACK); setwritemode(COPY_PUT);
    loadingScreen(0,"CARGANDO NAVE");
    if (!loadMesh(shipPath,&meshes[0])) goto loadFailure;
    shadeMesh(&meshes[0],0); loadingScreen(33,"CARGANDO PROYECTILES");
    if (!loadMesh(bulletPath,&meshes[1])) goto loadFailure;
    shadeMesh(&meshes[1],1); loadingScreen(66,"CARGANDO ROCAS");
    if (!loadMesh(rockPath,&meshes[2])) goto loadFailure;
    shadeMesh(&meshes[2],2);
    if (!loadMesh(lifePath,&meshes[3])) goto loadFailure;
    shadeMesh(&meshes[3],3);
    /* Observador y laboratorio conservan sus cuatro recursos/protocolos previos. */
    if (argc<2 || (strcmp(argv[1],"--live") && strcmp(argv[1],"--debug") && strcmp(argv[1],"--debug-capture"))) {
        if (!loadMesh(energyPath,&meshes[4])) goto loadFailure;
        shadeMesh(&meshes[4],4);
    }
    if (!buildScene()) goto loadFailure;
    loadingScreen(100,"LISTO");
    if (argc >= 2 && !strcmp(argv[1],"--live")) {
        runLiveArcade(); setactivepage(0); setvisualpage(0); closegraph(); return 0;
    }
    if (argc >= 2 && (!strcmp(argv[1],"--debug") || !strcmp(argv[1],"--debug-capture"))) {
        /* Rama anterior a audio, puntajes y carga de IA: no toca datos entrenados. */
        error = runDebugLab(argc >= 3 ? argv[2] : "A:\\config\\DEBUG.INI",!strcmp(argv[1],"--debug-capture"));
        setactivepage(0); setvisualpage(0); closegraph(); return error;
    }
#ifdef ARCADE_HAS_AUDIO
    /* Precarga unica antes de instalar teclado y entrar al bucle de juego. */
    loadingScreen(100,"CARGANDO AUDIO"); initArcadeAudio();
#endif
    arcadeInteractive = 1;
    mkdir("A:\\logs"); /* Puede existir; la apertura del archivo informa errores reales. */
    if (!loadScores(scorePath)) strcpy(scoreMessage,"NO SE PUDO LEER EL HISTORIAL");
    reloadArcadeAI(); initArcadeMouse();
    srand((unsigned int)time(NULL)); enterMenu(); delay(200);
    setactivepage(1); cleardevice(); setvisualpage(0);
    installKeyboard(); previous = gameMillis();
    while (state != EXIT_GAME) {
        frameStart = now = gameMillis(); elapsed = now-previous; previous = now;
        /* Maximo seis pasos: una pausa del host no teletransporta las entidades. */
        if (elapsed > 120UL) elapsed = 120UL;
        readInput(); handleUI(); pollArcadeMouse();
        arcadeAudioTick();
        if (state == EXIT_GAME) break;
        if (state == PLAYING || state == DYING || state == INTRO) {
            accumulator += elapsed;
            while (accumulator >= 20UL && (state == PLAYING || state == DYING || state == INTRO)) {
                if(state == PLAYING) updateGame(0.02f);
                else if(state == INTRO) updateIntro(0.02f);
                else updateDeath(0.02f);
                accumulator -= 20UL;
            }
        } else {
            accumulator = 0UL;
            updateMenuDemo((float)elapsed/1000.0f);
        }
        renderFrame();
        while (gameMillis()-frameStart < 40UL) delay(1);
    }
    restoreKeyboard();
#ifdef ARCADE_HAS_AUDIO
    /* Solo al cerrar: dejar salir la confirmacion de EXIT y su cola DMA. */
    if (arcadeAudioReady && !arcadeAudioMuted) {
        now = gameMillis();
        while (gameMillis()-now < 160UL) { arcadeAudioTick(); delay(1); }
    }
#endif
    closeArcadeAudio();
    setactivepage(0); setvisualpage(0); closegraph(); return 0;

loadFailure:
    closegraph(); printf("NEON RAID: %s\n",loadError);
    printf("Modelos esperados: %s, %s, %s\n",shipPath,bulletPath,rockPath);
    printf("Pulse una tecla para salir.\n"); getch(); return 1;
}
#endif
