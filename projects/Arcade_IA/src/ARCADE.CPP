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
#define AMMO_CAPACITY 3
#define AMMO_RESTORE_SECONDS 10.0f
#define PI 3.14159265f
/* Inclinacion sobre X compartida con NAVIA: mas grados miran mas al suelo. */
#define CAMERA_PITCH_DEG 30.0f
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
static const char scorePath[] = "A:\\logs\\ARCADE.DAT";

/* Anadir pantallas al final conserva los valores de los estados existentes. */
enum GameState { MENU, PLAYING, PAUSED, ENTER_NAME, SAVED, EXIT_GAME,
                 CONFIGURATION, HIGH_SCORES };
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
    PPPoint point[FACE_POINTS];
    float depth;
    int body, face, count, color, shown;
};
struct ScoreEntry { char name[4]; long points; };

static Mesh meshes[3];
static Body bodies[BODY_COUNT];
static SceneFace scene[SCENE_FACES];
static int faceOrder[SCENE_FACES], sceneCount, visibleCount;
static PPPoint projected[MESH_VERTICES];
static float vertexDepth[MESH_VERTICES], gridZ[GRID_COUNT];
static float cameraSin, cameraCos; /* Trigonometria solo al cargar la escena. */
static int projectedOk[MESH_VERTICES];
static ScoreEntry leaders[5];
static GameState state = MENU;
static int lives, menuChoice, initialsLength, page = 1;
static GameState settingsReturn = MENU;
static int settingsReturnChoice;
static long score, kills, dodges;
static int ammunition;
static float emptyAmmoSeconds;
static unsigned long shotsFired;
static unsigned long ammoDepletions; /* Eventos, no pasos transcurridos en cero. */
static float fireWait, invulnerable, playSeconds, scoreFlash;
static char initials[4], loadError[100], scoreMessage[80];

#ifdef ARCADE_HAS_AUDIO
enum { ARCADE_GAME_TRACK = 0, ARCADE_MENU_TRACK = 3, ARCADE_NAV_SOUND = 4,
       ARCADE_CONFIRM_SOUND = 5, ARCADE_MOVE_SOUND = 6, ARCADE_EMPTY_SOUND = 7,
       ARCADE_SOUND_COUNT = 8 };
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
        "GAMEMUS", "SHOT", "BOOM", "MENUMUS", "NAV", "CONFIRM", "MOVE", "EMPTY"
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
    arcadeSelectMusic(state == PLAYING || state == PAUSED);
    strcpy(arcadeAudioNotice,"M: AUDIO SI");
    return 1;
failed:
    sprintf(arcadeAudioNotice,"SIN AUDIO: %.60s",sb_error());
    closeArcadeAudio();
    return 0; /* Una tarjeta o recurso ausente no impide jugar. */
}

static void arcadeAudioEffect(int effect) {
    /* El aviso critico comparte prioridad con BOOM y no queda tapado por SHOT. */
    unsigned priority = effect == 2 || effect == ARCADE_EMPTY_SOUND ? 2 : (effect == 1 ? 1 : 0);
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
static LivePacket livePacket, liveIncoming;

static unsigned long liveChecksum(LivePacket *packet) {
    unsigned long hash = 2166136261UL, saved = packet->checksum;
    unsigned int i;
    unsigned char *bytes = (unsigned char *)packet;
    packet->checksum = 0UL;
    for (i = 0; i < sizeof(*packet); ++i) { hash ^= bytes[i]; hash *= 16777619UL; }
    packet->checksum = saved; return hash;
}

static int writeLiveFrame(unsigned long episode, int action, int paused, float reward, float epsilon) {
    FILE *file;
    int ok;
    memcpy(livePacket.magic,"NAVLIVE1",8); ++livePacket.serial;
    livePacket.episode = episode; livePacket.action = action; livePacket.paused = paused;
    livePacket.reward = reward; livePacket.epsilon = epsilon; livePacket.depletions = ammoDepletions;
    livePacket.points = score; livePacket.rocks = kills; livePacket.avoided = dodges;
    livePacket.ammo = ammunition; livePacket.life = lives; livePacket.seconds = playSeconds;
    memcpy(livePacket.body,bodies,sizeof(bodies)); memcpy(livePacket.floorZ,gridZ,sizeof(gridZ));
    livePacket.checksum = liveChecksum(&livePacket);
    file = fopen(liveFramePaths[livePacket.serial%2UL],"wb"); if (!file) return 0;
    ok = fwrite(&livePacket,sizeof(livePacket),1,file) == 1;
    if (fclose(file) != 0) ok = 0;
    return ok;
}

static int readLiveFrame() {
    FILE *file;
    int slot, ok, changed = 0, i;
    for (slot = 0; slot < 2; ++slot) {
        file = fopen(liveFramePaths[slot],"rb"); if (!file) continue;
        ok = fread(&liveIncoming,sizeof(liveIncoming),1,file) == 1;
        ok = ok && fgetc(file) == EOF && !ferror(file); fclose(file);
        if (!ok || memcmp(liveIncoming.magic,"NAVLIVE1",8) ||
            liveIncoming.serial <= livePacket.serial ||
            liveIncoming.checksum != liveChecksum(&liveIncoming)) continue;
        /* Conservar los indices de las reservas construidas por este proceso. */
        for (i = 0; i < BODY_COUNT; ++i)
            if (liveIncoming.body[i].mesh != bodies[i].mesh ||
                liveIncoming.body[i].firstFace != bodies[i].firstFace) ok = 0;
        if (!ok) continue;
        livePacket = liveIncoming; changed = 1;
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

/* Control de partida: la tabla se consulta en RAM, sin actualizarla ni guardarla. */
#define CONTROL_LEFT 370
#define CONTROL_TOP 34
#define CONTROL_RIGHT 631
#define CONTROL_BOTTOM 54
static int arcadeAiControl, arcadeAiReady, arcadeAiRemaining;
static int arcadeMouseReady, arcadeMousePrevious;
static char arcadeAiNotice[80] = "R: cargar modelo IA";

static int reloadArcadeAI() {
    int h, w, selected = readNetworkSelection(&h,&w);
#ifndef NAVIA_LEGACY
    /* NAVIA 5 se despliega aparte: un modelo ausente nunca carga otro formato. */
    nfReady = 0;
    if (fastSelected()) {
        arcadeAiReady = loadFastModel(); arcadeAiRemaining = 0;
        if (arcadeAiReady) sprintf(arcadeAiNotice,"IA NATIVA: %lu EP | R:actualizar",nfHeader.episodes);
        else { arcadeAiControl = 0; strcpy(arcadeAiNotice,"NAVIA 5 invalido o ausente"); }
        return arcadeAiReady;
    }
#endif
    /* Una red seleccionada no debe sustituirse silenciosamente por otra tabla. */
    arcadeAiReady = selected ? loadSelectedNetwork() : (readCheckpoint(qPath) || readCheckpoint(backupPath));
    arcadeAiRemaining = 0;
    if (arcadeAiReady)
        sprintf(arcadeAiNotice,"IA %s: %lu EP | R:actualizar",aiNeural ? "8 RAYOS" : "Q",learning.episodes);
    else {
        arcadeAiControl = 0;
        strcpy(arcadeAiNotice,selected ? "Falta red de 8 rayos: entrenar NAVIA" : "IA no disponible. R: reintentar carga");
    }
    return arcadeAiReady;
}

static int toggleArcadeControl() {
    if (!arcadeAiControl && !arcadeAiReady && !reloadArcadeAI()) return 0;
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
static int arcadeButtonCount() {
    if (state == MENU) return 4;
    if (state == PAUSED || state == CONFIGURATION) return 3;
    return state == HIGH_SCORES ? 1 : 0;
}

static int arcadeButtonTop(int index) {
    return state == HIGH_SCORES ? 260 : 120+40*index;
}

static void activateArcadeButton();

static int handleArcadeControlClick(int x, int y, int buttons) {
    int i, top;
    int clicked = (buttons & 1) && !(arcadeMousePrevious & 1);
    arcadeMousePrevious = buttons;
    if (!clicked) return 0;
    for (i = 0; i < arcadeButtonCount(); ++i) {
        top = arcadeButtonTop(i);
        if (x >= 200 && x <= 440 && y >= top && y <= top+28) {
            menuChoice = i; activateArcadeButton(); return 1;
        }
    }
    if ((state == PLAYING || state == PAUSED) && clicked &&
        x >= CONTROL_LEFT && x <= CONTROL_RIGHT && y >= CONTROL_TOP && y <= CONTROL_BOTTOM)
        return toggleArcadeControl();
    return 0;
}

static void initArcadeMouse() {
    union REGS in, out;
    memset(&in,0,sizeof(in)); int86(0x33,&in,&out);
    arcadeMouseReady = out.x.ax != 0;
    if (!arcadeMouseReady) return; /* Tab funciona aunque no haya driver de mouse. */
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
    Vec3 normal, *a, *b;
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
        else mesh->face[i].color = level == WHITE ? YELLOW :
            (level == LIGHTGRAY ? LIGHTGRAY : (level == DARKGRAY ? BROWN : DARKGRAY));
    }
}

/* Registrar todas las caras una sola vez, incluidas las balas ocultas.
   Cada instancia comparte su malla fuente y conserva firstFace durante el juego. */
static int buildScene() {
    int i, j;
    Body *body;
    SceneFace *face;
    cameraSin = (float)sin(CAMERA_PITCH_DEG*PI/180.0f);
    cameraCos = (float)cos(CAMERA_PITCH_DEG*PI/180.0f);
    sceneCount = 0;
    for (i = 0; i < BODY_COUNT; ++i) {
        body = &bodies[i];
        body->mesh = i == 0 ? 0 : (i < FIRST_ROCK ? 1 : 2);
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
    rock->position.z = z; rock->previous = rock->position;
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

static void enterMenu() {
    int i;
    for (i = 1; i < BODY_COUNT; ++i) bodies[i].active = 0;
    resetShip(); state = MENU; menuChoice = 0;
    arcadeSelectMusic(0);
}

static void startGame() {
    int i;
    for (i = 1; i < BODY_COUNT; ++i) bodies[i].active = 0;
    resetShip();
    for (i = 0; i < ROCK_COUNT; ++i) resetRock(FIRST_ROCK+i, 210.0f+i*65.0f);
    lives = ARCADE_START_LIVES; kills = 0; score = 0L; playSeconds = 0.0f;
    dodges = 0L; ammunition = AMMO_CAPACITY; emptyAmmoSeconds = 0.0f;
    shotsFired = ammoDepletions = 0UL;
    arcadeAiRemaining = 0;
#ifndef NAVIA_LEGACY
    nfLast = 0; /* La accion previa no atraviesa el reinicio de partida. */
#endif
    fireWait = invulnerable = scoreFlash = 0.0f;
    scoreMessage[0] = 0; state = PLAYING;
    arcadeSelectMusic(1);
}

static void finishGame() {
    state = ENTER_NAME; initialsLength = 0; initials[0] = 0;
    scoreMessage[0] = 0;
    arcadeSelectMusic(0);
}

static void moveFloor(float dt) {
    int i;
    for (i = 0; i < GRID_COUNT; ++i) {
        gridZ[i] -= 110.0f*dt;
        while (gridZ[i] < GRID_NEAR_Z) gridZ[i] += GRID_COUNT*GRID_STEP;
    }
}

static int fireBullet() {
    int i;
    Body *bullet, *ship = &bodies[0];
    if (ammunition <= 0) return 0;
    for (i = 1; i < FIRST_ROCK; ++i) {
        bullet = &bodies[i];
        if (bullet->active) continue;
        bullet->position = ship->position; bullet->position.z += 19.0f;
        bullet->previous = bullet->position;
        bullet->scale.x = bullet->scale.y = 1.5f; bullet->scale.z = 6.0f;
        bullet->yaw = bullet->pitch = bullet->roll = 0.0f;
        bullet->radius = 2.5f; bullet->active = 1;
        ++shotsFired;
        --ammunition;
        arcadeAudioEffect(1);
        if (ammunition == 0) {
            emptyAmmoSeconds = 0.0f; ++ammoDepletions;
            /* Solo la transicion a cero: mantener Espacio no repite el aviso. */
            arcadeAudioEffect(ARCADE_EMPTY_SOUND);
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
    float speed, hit, nearest;
    Body *ship = &bodies[0], *bullet, *rock;
    if (state != PLAYING) return;
    arcadeAIControlTick();
    steer = (held[77] ? 1.0f : 0.0f)-(held[75] ? 1.0f : 0.0f);
    forward = (held[72] ? 1.0f : 0.0f)-(held[80] ? 1.0f : 0.0f);
    playSeconds += dt; moveFloor(dt);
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
    ship->position.x = clamp(ship->position.x+steer*100.0f*dt,-SHIP_X_LIMIT,SHIP_X_LIMIT);
    ship->position.z = clamp(ship->position.z+forward*85.0f*dt,SHIP_Z_MIN,SHIP_Z_MAX);
    arcadeAudioMove(dt,ship->position.x != ship->previous.x || ship->position.z != ship->previous.z);
    ship->roll += (-steer*0.5f-ship->roll)*clamp(dt*8.0f,0.0f,1.0f);
    ship->yaw += (steer*0.22f-ship->yaw)*clamp(dt*8.0f,0.0f,1.0f);
    ship->pitch += (-forward*0.16f-ship->pitch)*clamp(dt*8.0f,0.0f,1.0f);
    if (held[57] && fireWait <= 0.0f && fireBullet()) fireWait = 0.18f;
    speed = 95.0f + clamp((float)score*0.015f,0.0f,65.0f);
    for (i = 1; i < FIRST_ROCK; ++i) {
        bullet = &bodies[i]; if (!bullet->active) continue;
        bullet->previous = bullet->position; bullet->position.z += 480.0f*dt;
        if (bullet->position.z > 1050.0f) bullet->active = 0;
    }
    for (i = FIRST_ROCK; i < BODY_COUNT; ++i) {
        rock = &bodies[i];
        if (!rock->active) {
            rock->respawn -= dt;
            if (rock->respawn <= 0.0f) resetRock(i,800.0f+(rand()%151));
            continue;
        }
        rock->previous = rock->position; rock->position.z -= speed*dt;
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
        if (rock->position.z > ship->position.z && rock->position.z-ship->position.z < 160.0f &&
            fabs(rock->position.x-ship->position.x) < ship->radius+rock->radius)
            rock->threatenedShip = 1;
        if (sweptHit(ship,rock,ship->radius+rock->radius) >= 0.0f) {
            rock->touchedShip = 1; /* Tampoco premiar contactos durante invulnerabilidad. */
            if (invulnerable <= 0.0f) {
                rock->active = 0; rock->respawn = 1.0f; --lives; invulnerable = 1.4f;
                arcadeAudioEffect(2);
                if (lives == 0) finishGame();
            }
        }
        /* La esfera completa debe pasar por detras. Marcar evita premiarla otra
           vez si la nave retrocede y vuelve a avanzar respecto de esa roca. */
        if (rock->active && !rock->passedShip &&
            rock->position.z+rock->radius < ship->position.z-ship->radius) {
            rock->passedShip = 1;
            if (rock->threatenedShip && !rock->touchedShip && lives > 0) ++dodges;
        }
        if (rock->active && rock->position.z < -75.0f) {
            rock->active = 0; rock->respawn = 0.2f;
        }
    }
}

/* Camara fija: Y arriba y mirada hacia +Z desde atras de la nave.
   Todos los objetos permanecen delante del plano cercano; validar antes de int. */
static int projectWorld(float x, float y, float z, PPPoint *point, float *depth) {
    float dy = y-100.0f, dz = z+170.0f;
    float up = dy*cameraCos+dz*cameraSin;
    float sx, sy;
    *depth = dz*cameraCos-dy*cameraSin;
    if (*depth < 40.0f) return 0;
    sx = 320.0f + x*330.0f / *depth;
    sy = 190.0f - up*330.0f / *depth;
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
    setcolor(MAGENTA); line(0,58,639,58);
    setcolor(DARKGRAY); line(0,60,639,60);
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

static void projectBodies() {
    int i, j, k, index, ok;
    float sy, cy, sp, cp, sr, cr, x, y, z, t;
    Body *body;
    Mesh *mesh;
    SceneFace *face;
    visibleCount = 0;
    for (i = 0; i < BODY_COUNT; ++i) {
        body = &bodies[i]; mesh = &meshes[body->mesh];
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
                    (body->rockKind == ROCK_GREEN ? (index ? LIGHTGREEN : GREEN) :
                    (index ? LIGHTGRAY : DARKGRAY));
            }
            if (!ok) continue;
            face->depth = 0.0f;
            for (k = 0; k < face->count; ++k) {
                index = mesh->face[j].vertex[k];
                if (!projectedOk[index]) break;
                face->point[k] = projected[index];
                face->depth += vertexDepth[index]/face->count;
            }
            /* Desde -Z, el recorrido OBJ exterior ya resulta horario en pantalla. */
            if (k == face->count && pp_is_front(face->point,face->count)) {
                face->shown = 1; faceOrder[visibleCount++] = body->firstFace+j;
            }
        }
    }
    qsort(faceOrder,visibleCount,sizeof(faceOrder[0]),compareDepth);
}

static void drawBodies() {
    int i, j, xy[(FACE_POINTS+1)*2];
    SceneFace *face;
    projectBodies();
    for (i = 0; i < visibleCount; ++i) {
        face = &scene[faceOrder[i]];
        for (j = 0; j < face->count; ++j) {
            xy[j*2] = face->point[j].x; xy[j*2+1] = face->point[j].y;
        }
        xy[j*2] = xy[0]; xy[j*2+1] = xy[1];
        setfillstyle(SOLID_FILL,face->color); fillpoly(face->count,xy);
        setcolor(bodies[face->body].mesh == 1 ? WHITE : BLACK);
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
    if (state == CONFIGURATION && menuChoice == 1) {
        toggleArcadeControl(); return;
    }
    arcadeAudioEffect(ARCADE_CONFIRM_SOUND);
    if ((state == MENU || state == PAUSED) && menuChoice == 1) {
        settingsReturn = state; settingsReturnChoice = menuChoice;
        state = CONFIGURATION; menuChoice = 0;
    } else if (state == MENU) {
        if (menuChoice == 0) startGame();
        else if (menuChoice == 2) { state = HIGH_SCORES; menuChoice = 0; }
        else if (menuChoice == 3) state = EXIT_GAME;
    } else if (state == PAUSED) {
        if (menuChoice == 0) state = PLAYING;
        else if (menuChoice == 2) finishGame();
    } else if (state == CONFIGURATION) {
#ifdef ARCADE_HAS_AUDIO
        if (menuChoice == 0) toggleArcadeAudio();
#endif
        if (menuChoice == 2) returnFromSettings();
    } else if (state == HIGH_SCORES) { state = MENU; menuChoice = 2; }
}

/* Procesar eventos en su orden de llegada para conservar el orden de las letras. */
static void handleUI() {
    int i, count = arcadeButtonCount(), direction;
    char letter;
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
            else { state = MENU; menuChoice = 2; }
        } else if (pressed[28]) activateArcadeButton();
        if (state == PAUSED) {
            if (pressed[15]) toggleArcadeControl();
        }
        if ((state == PAUSED || state == CONFIGURATION) && pressed[19]) reloadArcadeAI();
    } else if (state == PLAYING) {
        if (pressed[1] || pressed[25]) {
            state = PAUSED; menuChoice = 0; arcadeAudioEffect(ARCADE_CONFIRM_SOUND);
        }
        if (pressed[15]) toggleArcadeControl();
        if (pressed[19]) reloadArcadeAI();
    } else if (state == ENTER_NAME) {
        for (i = 0; i < eventCount; ++i) {
            letter = scanLetter(events[i]);
            if (letter && initialsLength < 3) {
                initials[initialsLength++] = letter; initials[initialsLength] = 0;
            } else if (events[i] == 14 && initialsLength > 0) initials[--initialsLength] = 0;
            else if (events[i] == 28 && initialsLength == 3) {
                if (appendScore(scorePath,initials,score,(unsigned long)playSeconds)) {
                    arcadeAudioEffect(ARCADE_CONFIRM_SOUND);
                    rankScore(initials,score); strcpy(scoreMessage,"PUNTAJE GUARDADO"); state = SAVED;
                } else strcpy(scoreMessage,"ERROR AL GUARDAR. ENTER: REINTENTAR");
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

static void drawHUD() {
    char text[90];
    setfillstyle(SOLID_FILL,BLACK); bar(0,0,639,55); bar(0,326,639,349);
    setcolor(CYAN); line(0,55,639,55); line(0,326,639,326);
    sprintf(text,"PUNTOS %07ld",score); setcolor(scoreFlash > 0 ? YELLOW : WHITE);
    outtextxy(12,11,text);
    sprintf(text,"VIDA %d/%d",lives,ARCADE_START_LIVES); setcolor(lives == 1 ? LIGHTRED : LIGHTGREEN);
    outtextxy(264,11,text);
    sprintf(text,"RECORD %07ld",leaders[0].points > score ? leaders[0].points : score);
    setcolor(LIGHTCYAN); outtextxy(456,11,text);
    sprintf(text,"BALAS %d/%d",ammunition,AMMO_CAPACITY);
    setcolor(ammunition ? YELLOW : LIGHTRED); outtextxy(12,25,text);
    if (ammunition == 0) {
        sprintf(text,"RECARGA %ds",(int)ceil(AMMO_RESTORE_SECONDS-emptyAmmoSeconds));
        outtextxy(128,25,text);
    }
    setcolor(LIGHTRED); outtextxy(264,25,"ROJA: puntos");
    setcolor(LIGHTGREEN); outtextxy(376,25,"VERDE: balas");
    setcolor(LIGHTGRAY); outtextxy(488,25,"GRIS: esquivar");
    if (state == PLAYING || state == PAUSED) {
        setcolor(LIGHTGRAY); outtextxy(8,41,arcadeAiNotice);
        setfillstyle(SOLID_FILL,arcadeAiControl ? BLUE : DARKGRAY);
        bar(CONTROL_LEFT,CONTROL_TOP,CONTROL_RIGHT,CONTROL_BOTTOM);
        setcolor(LIGHTCYAN); rectangle(CONTROL_LEFT,CONTROL_TOP,CONTROL_RIGHT,CONTROL_BOTTOM);
        setcolor(WHITE); outtextxy(CONTROL_LEFT+7,CONTROL_TOP+7,
            arcadeAiControl ? "TAB: CONTROL IA" : "TAB: CONTROL MANUAL");
    }
    setcolor(LIGHTGRAY);
#ifdef ARCADE_HAS_AUDIO
    outtextxy(8,337,"Flechas/Espacio TAB:control R:modelo P/ESC:pausa M:audio");
    setcolor(arcadeAudioReady ? LIGHTGRAY : LIGHTRED);
    outtextxy(560,337,!arcadeAudioReady ? "SIN AUDIO" : (arcadeAudioMuted ? "M:OFF" : "M:ON"));
#else
    outtextxy(8,337,"Flechas/Espacio:manual TAB:control R:modelo P/ESC:pausa");
#endif
}

static void drawArcadeButton(int index, const char *label) {
    int top = arcadeButtonTop(index);
    setfillstyle(SOLID_FILL,menuChoice == index ? BLUE : BLACK);
    bar(201,top+1,439,top+27);
    setcolor(menuChoice == index ? LIGHTCYAN : DARKGRAY);
    rectangle(200,top,440,top+28);
    centered(top+10,label,WHITE,1);
}

static void drawMenu() {
    centered(50,"NEON RAID",LIGHTCYAN,3);
    panel(130,93,510,300);
    centered(104,"MENU PRINCIPAL",LIGHTGRAY,1);
    drawArcadeButton(0,"INICIO"); drawArcadeButton(1,"CONFIGURACION");
    drawArcadeButton(2,"PUNTUACIONES"); drawArcadeButton(3,"EXIT");
    centered(284,"FLECHAS / ENTER O CLIC",CYAN,1);
    centered(318,scoreMessage[0] ? scoreMessage : "ESPACIO: FUEGO  /  3 VIDAS",LIGHTGRAY,1);
#ifdef ARCADE_HAS_AUDIO
    centered(338,arcadeAudioNotice,arcadeAudioReady ? LIGHTGRAY : LIGHTRED,1);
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
    char text[64];
    panel(80,81,560,307);
    centered(94,"CONFIGURACION",YELLOW,2);
#ifdef ARCADE_HAS_AUDIO
    drawArcadeButton(0,!arcadeAudioReady ? "AUDIO: NO DISPONIBLE" :
        (arcadeAudioMuted ? "AUDIO: NO" : "AUDIO: SI"));
#else
    drawArcadeButton(0,"AUDIO: NO DISPONIBLE");
#endif
    drawArcadeButton(1,arcadeAiControl ? "CONTROL: BOT" : "CONTROL: MANUAL");
    drawArcadeButton(2,"VOLVER");
    sprintf(text,"%.55s",arcadeAiNotice); centered(246,text,LIGHTGRAY,1);
    centered(267,"AJUSTES SOLO PARA ESTA SESION",LIGHTGRAY,1);
    centered(289,"ESC: VOLVER",CYAN,1);
}

static void drawHighScores() {
    int i;
    char text[80];
    centered(50,"NEON RAID",LIGHTCYAN,3);
    panel(130,93,510,300);
    centered(105,"MEJORES PUNTUACIONES",YELLOW,1);
    for (i = 0; i < 5; ++i) {
        sprintf(text,"%d.  %s       %07ld",i+1,leaders[i].name,leaders[i].points);
        centered(136+i*24,text,i == 0 ? WHITE : LIGHTGRAY,1);
    }
    drawArcadeButton(0,"VOLVER");
    centered(318,"ENTER / ESC O CLIC: VOLVER",CYAN,1);
}

static void drawGameOver() {
    char text[90], name[4];
    int i;
    panel(108,100,532,294);
    centered(116,"FIN DE PARTIDA",LIGHTRED,2);
    sprintf(text,"PUNTOS %07ld   ROCAS %ld",score,kills); centered(151,text,WHITE,1);
    for (i = 0; i < 3; ++i) name[i] = i < initialsLength ? initials[i] : '_';
    name[3] = 0; centered(180,name,YELLOW,3);
    centered(218,"ESCRIBE 3 LETRAS / BORRAR: BACKSPACE",LIGHTGRAY,1);
    centered(237,state == SAVED ? "ENTER: VOLVER AL MENU" : "ENTER: GUARDAR PUNTAJE",CYAN,1);
    if (scoreMessage[0]) centered(269,scoreMessage,state == SAVED ? LIGHTGREEN : LIGHTRED,1);
}

/* Solo el observador del entrenamiento dibuja los rayos del agente. */
static void drawPolicySensors() {
    PPPoint a, b;
    float dx, dz, depth, length;
    int i;
    observeState();
    for (i = 0; i < (aiNeural ? AI_RAYS : 3); ++i) {
        rayDirection(i,&dx,&dz); length = rayDistance[i];
        /* Recortar en el plano cercano conserva tambien los rayos traseros. */
        while (length > 5.0f && !projectWorld(bodies[0].position.x+dx*length,5.0f,
               bodies[0].position.z+dz*length,&b,&depth)) length *= 0.8f;
        if (projectWorld(bodies[0].position.x,5.0f,bodies[0].position.z,&a,&depth) && length > 5.0f) {
            setcolor(rayBin(rayDistance[i]) ? LIGHTRED : GREEN); line(a.x,a.y,b.x,b.y);
        }
    }
}

static void renderFrame() {
    setactivepage(page); cleardevice();
    drawFloor(); drawBodies();
    if (state == MENU) drawMenu();
    else if (state == HIGH_SCORES) drawHighScores();
    else if (state == CONFIGURATION && settingsReturn == MENU) drawSettings();
    else {
        drawHUD();
        if (state == PAUSED) drawPause();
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
    waitRetrace(); setvisualpage(page); waitRetrace(); page = 1-page;
}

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
    if (!buildScene()) goto loadFailure;
    loadingScreen(100,"LISTO");
    if (argc >= 2 && !strcmp(argv[1],"--live")) {
        runLiveArcade(); setactivepage(0); setvisualpage(0); closegraph(); return 0;
    }
#ifdef ARCADE_HAS_AUDIO
    /* Precarga unica antes de instalar teclado y entrar al bucle de juego. */
    loadingScreen(100,"CARGANDO AUDIO"); initArcadeAudio();
#endif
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
        if (state == PLAYING) {
            accumulator += elapsed;
            while (accumulator >= 20UL && state == PLAYING) {
                updateGame(0.02f); accumulator -= 20UL;
            }
        } else {
            accumulator = 0UL;
            if (state == MENU) moveFloor((float)elapsed/1000.0f);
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
