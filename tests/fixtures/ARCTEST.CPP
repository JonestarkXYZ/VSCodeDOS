#include "PPOLY.H"
#define main arcadeEntry
/* El lanzador copia el juego real como GAME.CPP en un montaje desechable. */
#include "GAME.CPP"
#undef main

static int failures;
static FILE *report;
#define CHECK(condition) if (!(condition)) { ++failures; fprintf(report,"FAIL linea %d\n",__LINE__); }

static void quietGame() {
    int i;
    startGame();
    memset(held,0,sizeof(held));
    for (i = 1; i < BODY_COUNT; ++i) { bodies[i].active = 0; bodies[i].respawn = 9999.0f; }
}

static void rockAt(int id, float x, float z) {
    resetRock(id,z); bodies[id].position.x = x; bodies[id].position.y = 5.0f;
    bodies[id].previous = bodies[id].position;
    bodies[id].rockKind = ROCK_RED; /* Tipo estable para casos de impacto anteriores. */
}

static void inputEvent(unsigned char key) {
    processScan(key); processScan(key | 0x80); readInput(); handleUI();
}

static int hasAudioSample(int sound) {
    int i, found = 0;
    disable();
    for (i = 1; i < SB_MIX_VOICES; ++i)
        if (sb_voices[i].sample == &arcadeSounds[sound]) found = 1;
    enable();
    return found;
}

static void clearAudioEffects() {
    int i;
    for (i = 1; i < SB_MIX_VOICES; ++i) sb_mix_stop_voice(i);
}

int main() {
    int gd = VGA, gm = VGAMED, i, j, count, savedScene, samples, observation;
    int firstFaces[BODY_COUNT];
    float seconds, floor, floorDepth;
    PPPoint floorEnd;
    unsigned long before, after, policyBefore, quietRender, audioRender;
    unsigned audioBlocks;
    void interrupt (*original)(...);
    FILE *file;
    Body a, b;
    report = fopen("A:\\logs\\ARCTEST.LOG","w");
    if (!report) return 1;
    CHECK(loadMesh(shipPath,&meshes[0])); CHECK(loadMesh(bulletPath,&meshes[1]));
    CHECK(loadMesh(rockPath,&meshes[2]));
    CHECK(meshes[0].vertexCount == 7 && meshes[0].faceCount == 10);
    CHECK(meshes[1].vertexCount == 6 && meshes[1].faceCount == 8);
    CHECK(meshes[2].vertexCount == 14 && meshes[2].faceCount == 24);
    if (failures) { fclose(report); return 1; }
    for (i = 0; i < 3; ++i) shadeMesh(&meshes[i],i);
    CHECK(buildScene() && sceneCount == 378);
    savedScene = sceneCount;
    for (i = 0; i < BODY_COUNT; ++i) firstFaces[i] = bodies[i].firstFace;
    srand(123U); quietGame();
    held[77] = held[72] = 1;
    for (i = 0; i < 300; ++i) updateGame(0.02f);
    CHECK(bodies[0].position.x == SHIP_X_LIMIT && bodies[0].position.z == SHIP_Z_MAX);
    CHECK(bodies[0].roll < 0.0f && bodies[0].yaw > 0.0f && bodies[0].pitch < 0.0f);
    held[77] = held[72] = 0; held[75] = held[80] = 1;
    for (i = 0; i < 300; ++i) updateGame(0.02f);
    CHECK(bodies[0].position.x == -SHIP_X_LIMIT && bodies[0].position.z == SHIP_Z_MIN);
    CHECK(bodies[0].position.y == 5.0f);
    for (i = 0; i < GRID_COUNT; ++i)
        CHECK(gridZ[i] >= GRID_NEAR_Z && gridZ[i] < GRID_NEAR_Z+GRID_COUNT*GRID_STEP);
    /* Una vuelta completa conserva cada tramo y la separacion circular. */
    floor = gridZ[0]; moveFloor(GRID_COUNT*GRID_STEP/110.0f);
    CHECK(fabs(gridZ[0]-floor) < 0.01f);
    for (i = 0; i < GRID_COUNT; ++i)
        for (j = i+1; j < GRID_COUNT; ++j) CHECK(fabs(gridZ[i]-gridZ[j]) > 79.9f);
    quietGame();
    /* Verificar la reserva completa sin confundirla con el cargador de tres. */
    for (i = 0; i < BULLET_COUNT; ++i) { ammunition = AMMO_CAPACITY; CHECK(fireBullet()); }
    CHECK(!fireBullet()); bodies[5].active = 0; CHECK(fireBullet() && bodies[5].active);
    quietGame(); CHECK(ammunition == 3);
    CHECK(fireBullet() && fireBullet() && fireBullet());
    CHECK(ammunition == 0 && shotsFired == 3UL && !fireBullet() && shotsFired == 3UL);
    state = PAUSED; updateGame(10.0f); CHECK(ammunition == 0 && emptyAmmoSeconds == 0.0f);
    state = PLAYING;
    for (i = 0; i < 499; ++i) updateGame(0.02f);
    CHECK(ammunition == 0 && emptyAmmoSeconds > 9.9f);
    updateGame(0.02f); CHECK(ammunition == 3 && emptyAmmoSeconds == 0.0f);
    /* La gris absorbe sin morir; la verde repone un cargador vacio. */
    quietGame(); rockAt(FIRST_ROCK,0.0f,46.0f); bodies[FIRST_ROCK].rockKind = ROCK_ARMORED;
    CHECK(fireBullet());
    for (i = 0; i < 8 && bodies[1].active; ++i) updateGame(0.02f);
    CHECK(bodies[FIRST_ROCK].active && !bodies[1].active && kills == 0L && ammunition == 2);
    quietGame(); rockAt(FIRST_ROCK,0.0f,46.0f); bodies[FIRST_ROCK].rockKind = ROCK_GREEN;
    ammunition = 1; CHECK(fireBullet() && ammunition == 0);
    for (i = 0; i < 8 && bodies[FIRST_ROCK].active; ++i) updateGame(0.02f);
    CHECK(!bodies[FIRST_ROCK].active && kills == 1L && ammunition == 3 && emptyAmmoSeconds == 0.0f);
    /* Una roca completa que pasa sin contacto suma una sola esquiva. */
    quietGame(); rockAt(FIRST_ROCK,70.0f,-30.0f); bodies[FIRST_ROCK].radius = 12.0f;
    updateGame(0.02f); CHECK(dodges == 0L);
    rockAt(FIRST_ROCK,0.0f,100.0f); bodies[FIRST_ROCK].radius = 12.0f;
    updateGame(0.02f); CHECK(bodies[FIRST_ROCK].threatenedShip);
    bodies[0].position.x = 70.0f; bodies[FIRST_ROCK].position.z = -30.0f;
    updateGame(0.02f); CHECK(dodges == 1L);
    for (i = 0; i < 30; ++i) updateGame(0.02f);
    CHECK(dodges == 1L);
    quietGame(); invulnerable = 1.0f; rockAt(FIRST_ROCK,0.0f,0.0f);
    updateGame(0.02f); CHECK(bodies[FIRST_ROCK].touchedShip && lives == 3);
    bodies[FIRST_ROCK].position.x = 70.0f; bodies[FIRST_ROCK].position.z = -60.0f;
    bodies[FIRST_ROCK].previous = bodies[FIRST_ROCK].position;
    updateGame(0.02f); CHECK(dodges == 0L && bodies[FIRST_ROCK].passedShip);
    quietGame(); held[77] = held[57] = 1; updateGame(0.02f);
    CHECK(bodies[0].position.x > 0.0f && bodies[1].active && fireWait > 0.0f);
    /* Colision de alta velocidad: los extremos no se tocan, el segmento si. */
    memset(&a,0,sizeof(a)); memset(&b,0,sizeof(b));
    a.previous.z = -100.0f; a.position.z = 100.0f;
    CHECK(sweptHit(&a,&b,5.0f) >= 0.0f);
    a.previous.x = a.position.x = 10.0f; CHECK(sweptHit(&a,&b,5.0f) < 0.0f);
    quietGame(); rockAt(FIRST_ROCK,0.0f,46.0f); CHECK(fireBullet());
    for (i = 0; i < 8 && bodies[FIRST_ROCK].active; ++i) updateGame(0.02f);
    CHECK(score == 100L && kills == 1L && !bodies[1].active && !bodies[FIRST_ROCK].active);
    for (i = 0; i < 55; ++i) updateGame(0.02f);
    CHECK(bodies[FIRST_ROCK].active && bodies[FIRST_ROCK].position.z > 700.0f);
    quietGame(); rockAt(FIRST_ROCK,0.0f,0.0f); updateGame(0.02f);
    CHECK(lives == 2 && invulnerable > 1.0f);
    rockAt(FIRST_ROCK+1,0.0f,0.0f); updateGame(0.02f); CHECK(lives == 2);
    invulnerable = 0.0f; updateGame(0.02f); CHECK(lives == 1);
    rockAt(FIRST_ROCK+2,0.0f,0.0f); invulnerable = 0.0f; updateGame(0.02f);
    CHECK(lives == 0 && state == ENTER_NAME && initialsLength == 0);
    quietGame(); rockAt(FIRST_ROCK,0.0f,-74.0f); updateGame(0.02f);
    CHECK(!bodies[FIRST_ROCK].active);
    for (i = 0; i < 15; ++i) updateGame(0.02f);
    CHECK(bodies[FIRST_ROCK].active && bodies[FIRST_ROCK].position.z > 700.0f);
    quietGame(); state = PAUSED; seconds = playSeconds; floor = gridZ[0];
    updateGame(1.0f); CHECK(playSeconds == seconds && gridZ[0] == floor);
    /* Alternar no reinicia la partida ni entrena; la IA comparte la politica real. */
    quietGame(); newLearning(); arcadeAiReady = 1; arcadeAiControl = 0;
    held[77] = held[57] = 1; updateGame(0.02f);
    CHECK(bodies[0].position.x > 0.0f && shotsFired == 1UL);
    observation = observeState(); qValues[observation][2] = 10.0f;
    policyBefore = tableChecksum(learning); seconds = playSeconds; before = shotsFired;
    CHECK(toggleArcadeControl() && arcadeAiControl);
    updateGame(0.02f);
    CHECK(fabs(bodies[0].position.x) < 0.001f && shotsFired == before && lives == 3 && playSeconds > seconds);
    CHECK(tableChecksum(learning) == policyBefore && learning.decisions == 0UL);
    CHECK(handleArcadeControlClick(400,42,1) && !arcadeAiControl);
    CHECK(!handleArcadeControlClick(400,42,1) && !arcadeAiControl);
    handleArcadeControlClick(400,42,0);
    CHECK(handleArcadeControlClick(400,42,1) && arcadeAiControl);
    handleArcadeControlClick(400,42,0);
    CHECK(toggleArcadeControl() && !arcadeAiControl);
    held[77] = 1; updateGame(0.02f); CHECK(bodies[0].position.x > 0.0f);
    CHECK(tableChecksum(learning) == policyBefore && learning.decisions == 0UL);
    /* Entrada make/break, simultaneidad y restauracion del vector INT 09h. */
    original = getvect(9); installKeyboard();
    processScan(0xE0); processScan(77); processScan(57); readInput();
    CHECK(held[77] && held[57] && pressed[77] && pressed[57]);
    processScan(77); readInput(); CHECK(held[77] && !pressed[77]);
    processScan(0xE0); processScan(77 | 0x80); processScan(57 | 0x80); readInput();
    CHECK(!held[77] && !held[57]);
    state = PLAYING; inputEvent(25); CHECK(state == PAUSED);
    inputEvent(25); CHECK(state == PLAYING);
    inputEvent(1); CHECK(state == PAUSED && menuChoice == 0);
    /* Esc ya no termina: pausa y configuracion conservan la partida y recarga. */
    ammunition = 0; emptyAmmoSeconds = 4.0f;
    seconds = playSeconds; floor = gridZ[0]; before = shotsFired;
    inputEvent(80); inputEvent(28);
    CHECK(state == CONFIGURATION && settingsReturn == PAUSED);
    updateGame(2.0f);
    CHECK(playSeconds == seconds && gridZ[0] == floor && shotsFired == before);
    CHECK(ammunition == 0 && emptyAmmoSeconds == 4.0f);
    inputEvent(80); inputEvent(28); CHECK(arcadeAiControl && state == CONFIGURATION);
    inputEvent(28); CHECK(!arcadeAiControl);
    inputEvent(1); CHECK(state == PAUSED && menuChoice == 1);
    inputEvent(1); CHECK(state == PLAYING && emptyAmmoSeconds == 4.0f);
    /* Las cuatro opciones iniciales se recorren y las pantallas regresan al origen. */
    enterMenu(); inputEvent(72); CHECK(menuChoice == 3);
    inputEvent(80); CHECK(menuChoice == 0);
    inputEvent(80); inputEvent(28); CHECK(state == CONFIGURATION && settingsReturn == MENU);
    inputEvent(1); CHECK(state == MENU && menuChoice == 1);
    inputEvent(80); inputEvent(28); CHECK(state == HIGH_SCORES);
    handleArcadeControlClick(320,270,0);
    CHECK(handleArcadeControlClick(320,270,1) && state == MENU && menuChoice == 2);
    CHECK(!handleArcadeControlClick(320,270,1) && state == MENU);
    /* Clic sostenido no vuelve a activar el boton en la pantalla siguiente. */
    handleArcadeControlClick(320,130,0);
    CHECK(handleArcadeControlClick(320,130,1) && state == PLAYING);
    inputEvent(1); CHECK(state == PAUSED);
    CHECK(!handleArcadeControlClick(320,130,1) && state == PAUSED);
    handleArcadeControlClick(320,130,0);
    CHECK(handleArcadeControlClick(320,130,1) && state == PLAYING);
    inputEvent(1); inputEvent(80); inputEvent(80); inputEvent(28);
    CHECK(state == ENTER_NAME && initialsLength == 0);
    /* Las iniciales se reciben en orden, aun dentro de una sola lectura. */
    processScan(44); processScan(44|0x80); processScan(16); processScan(16|0x80);
    processScan(30); processScan(30|0x80); readInput(); handleUI();
    CHECK(!strcmp(initials,"ZQA"));
    inputEvent(14); CHECK(!strcmp(initials,"ZQ")); inputEvent(48); CHECK(!strcmp(initials,"ZQB"));
    score = 320L; playSeconds = 12.0f; inputEvent(28); CHECK(state == SAVED);
    /* Enter posterior vuelve al menu y nunca vuelve a anexar la misma partida. */
    inputEvent(28); CHECK(state == MENU);
    restoreKeyboard(); CHECK(getvect(9) == original);
    CHECK(!appendScore("C:\\NOEXIST\\SCORE.DAT","ABC",123L,5UL));
    CHECK(!appendScore(scorePath,"A1C",123L,5UL));
    CHECK(appendScore(scorePath,"ABC",950L,24UL));
    CHECK(appendScore(scorePath,"XYZ",100L,10UL));
    CHECK(loadScores(scorePath)); CHECK(!strcmp(leaders[0].name,"ABC") && leaders[0].points == 950L);
    CHECK(leaders[1].points == 320L && leaders[2].points == 100L);
    file = fopen(scorePath,"r"); count = 0;
    if (file) { while ((i = fgetc(file)) != EOF) if (i == '\n') ++count; fclose(file); }
    CHECK(count == 3);
    for (i = 0; i < 30; ++i) startGame();
    CHECK(sceneCount == savedScene);
    for (i = 0; i < BODY_COUNT; ++i) CHECK(bodies[i].firstFace == firstFaces[i]);
    /* Rasterizado y ocultacion reales en las dos paginas VGA. */
    initgraph(&gd,&gm,"BGI"); i = graphresult();
    if (i != grOk) fprintf(report,"BGI error=%d: %s\n",i,grapherrormsg(i));
    CHECK(i == grOk);
    if (!failures) {
        /* El extremo delantero ya queda bajo la pantalla antes de reciclar. */
        CHECK(projectWorld(0.0f,-24.0f,GRID_NEAR_Z+GRID_STEP,&floorEnd,&floorDepth));
        CHECK(floorEnd.y > getmaxy()+8);
        quietGame(); rockAt(FIRST_ROCK,40.0f,140.0f); CHECK(fireBullet());
        renderFrame(); samples = 0;
        for (i = 65; i < 320; i += 3)
            for (j = 20; j < 620; j += 3) if (getpixel(j,i) != BLACK) ++samples;
        CHECK(samples > 300 && visibleCount > 10);
        bodies[FIRST_ROCK].active = 0; bodies[1].active = 0; projectBodies();
        for (i = 0; i < sceneCount; ++i)
            if (scene[i].body == FIRST_ROCK || scene[i].body == 1) CHECK(!scene[i].shown);
        renderFrame();
        before = gameMillis(); delay(100); after = gameMillis(); CHECK(after > before);
        fprintf(report,"caras=%d muestras=%d reloj_ms=%lu\n",sceneCount,samples,after-before);
        /* Audio del juego real: los eventos conviven con musica y con BGI. */
        quietGame();
        before = gameMillis();
        for (i = 0; i < 8; ++i) renderFrame();
        quietRender = gameMillis()-before;
        CHECK(initArcadeAudio()); CHECK(arcadeAudioReady && sb_mix_voices() == 1);
        CHECK(sb_voices[0].sample == &arcadeSounds[ARCADE_GAME_TRACK]);
        rockAt(FIRST_ROCK,0.0f,46.0f); CHECK(fireBullet());
        CHECK(sb_mix_voices() == 2);
        for (i = 0; i < 8 && bodies[FIRST_ROCK].active; ++i) updateGame(0.02f);
        CHECK(kills == 1L && sb_mix_voices() >= 3);
        rockAt(FIRST_ROCK+1,0.0f,0.0f); updateGame(0.02f);
        CHECK(lives == 2 && sb_mix_voices() == 4);
        /* EMPTY suena al gastar la ultima bala, nunca en intentos sin municion. */
        quietGame(); clearAudioEffects(); ammunition = 1;
        CHECK(fireBullet() && ammunition == 0 && hasAudioSample(ARCADE_EMPTY_SOUND));
        audioBlocks = sb_serial;
        for (i = 0; i < 10; ++i) CHECK(!fireBullet());
        CHECK(sb_serial == audioBlocks && ammoDepletions == 1UL && shotsFired == 1UL);
        /* Con las tres voces ocupadas el aviso critico sustituye un efecto viejo. */
        clearAudioEffects(); arcadeAudioEffect(2); arcadeAudioEffect(2); arcadeAudioEffect(2);
        ammunition = 1; CHECK(fireBullet() && hasAudioSample(ARCADE_EMPTY_SOUND));
        /* M silencia eventos y loop; no altera la simulacion ni las iniciales. */
        inputEvent(50); CHECK(arcadeAudioMuted && sb_mix_voices() == 0);
        ammunition = 1;
        CHECK(fireBullet()); CHECK(sb_mix_voices() == 0);
        inputEvent(50); CHECK(!arcadeAudioMuted && sb_mix_voices() == 1);
        finishGame(); inputEvent(50); CHECK(!strcmp(initials,"M") && !arcadeAudioMuted);
        CHECK(sb_voices[0].sample == &arcadeSounds[ARCADE_MENU_TRACK]);
        /* Cambios de estado y mute conservan la pista que corresponde. */
        enterMenu(); CHECK(sb_voices[0].sample == &arcadeSounds[ARCADE_MENU_TRACK]);
        inputEvent(50); CHECK(arcadeAudioMuted && sb_mix_voices() == 0);
        quietGame(); CHECK(arcadeMusicIndex == ARCADE_GAME_TRACK && sb_mix_voices() == 0);
        inputEvent(50); CHECK(sb_voices[0].sample == &arcadeSounds[ARCADE_GAME_TRACK]);
        inputEvent(25); CHECK(state == PAUSED && arcadeMusicIndex == ARCADE_GAME_TRACK);
        inputEvent(25); CHECK(state == PLAYING && sb_voices[0].sample == &arcadeSounds[ARCADE_GAME_TRACK]);
        before = gameMillis(); audioBlocks = sb_mix_blocks();
        for (i = 0; i < 8; ++i) {
            arcadeAudioEffect(1); arcadeAudioEffect(2); arcadeAudioEffect(2);
            renderFrame(); arcadeAudioTick();
        }
        audioRender = gameMillis()-before;
        CHECK(arcadeAudioReady && sb_mix_poll());
        CHECK((unsigned)(sb_mix_blocks()-audioBlocks) > 0);
        CHECK(audioRender < quietRender*2UL+200UL);
        fprintf(report,"audio_voces=4 render_8_sin_ms=%lu render_8_con_ms=%lu bloques=%u\n",
            quietRender,audioRender,(unsigned)(sb_mix_blocks()-audioBlocks));
        /* Navegar y confirmar usan eventos nuevos, no una tecla/boton sostenido. */
        clearAudioEffects(); enterMenu(); inputEvent(80);
        CHECK(menuChoice == 1 && hasAudioSample(ARCADE_NAV_SOUND));
        audioBlocks = sb_serial; readInput(); handleUI(); CHECK(sb_serial == audioBlocks);
        inputEvent(72); inputEvent(28);
        CHECK(state == PLAYING && hasAudioSample(ARCADE_CONFIRM_SOUND));
        /* Configuracion usa audio real y vuelve a una partida congelada. */
        inputEvent(1); inputEvent(80); inputEvent(28);
        CHECK(state == CONFIGURATION && arcadeMusicIndex == ARCADE_GAME_TRACK);
        inputEvent(28); CHECK(arcadeAudioMuted && sb_mix_voices() == 0);
        inputEvent(28); CHECK(!arcadeAudioMuted && sb_voices[0].sample == &arcadeSounds[ARCADE_GAME_TRACK]);
        inputEvent(80); inputEvent(80); inputEvent(28); CHECK(state == PAUSED);
        inputEvent(1); CHECK(state == PLAYING);
        clearAudioEffects(); arcadeAiReady = 1; arcadeAiControl = 0;
        handleArcadeControlClick(400,42,0);
        CHECK(handleArcadeControlClick(400,42,1) && hasAudioSample(ARCADE_CONFIRM_SOUND));
        audioBlocks = sb_serial;
        CHECK(!handleArcadeControlClick(400,42,1) && sb_serial == audioBlocks);
        /* Movimiento real: no reiniciar el efecto en cada paso de 20 ms. */
        clearAudioEffects(); arcadeAiControl = 0; quietGame(); held[77] = 1;
        updateGame(0.02f); CHECK(hasAudioSample(ARCADE_MOVE_SOUND));
        audioBlocks = sb_serial;
        for (i = 0; i < 11; ++i) updateGame(0.02f);
        CHECK(sb_serial == audioBlocks);
        updateGame(0.02f); updateGame(0.02f); CHECK(sb_serial == audioBlocks+1);
        bodies[0].position.x = SHIP_X_LIMIT; audioBlocks = sb_serial;
        updateGame(0.02f); CHECK(sb_serial == audioBlocks); /* Flecha contra el limite. */
        state = PAUSED; updateGame(1.0f); CHECK(sb_serial == audioBlocks);
        clearAudioEffects(); arcadeAudioEffect(1); arcadeAudioEffect(2); arcadeAudioEffect(2);
        audioBlocks = sb_serial; arcadeAudioMove(0.3f,1);
        CHECK(sb_serial == audioBlocks && !hasAudioSample(ARCADE_MOVE_SOUND));
        CHECK(hasAudioSample(1) && hasAudioSample(2));
        state = PLAYING; inputEvent(50); CHECK(arcadeAudioMuted && sb_mix_voices() == 0);
        quietGame(); held[77] = 1; updateGame(0.02f);
        enterMenu(); inputEvent(80); CHECK(sb_mix_voices() == 0);
        /* Rasterizar cada pantalla con las mismas paginas, botones y recursos. */
        enterMenu(); renderFrame();
        inputEvent(28); renderFrame(); inputEvent(1); renderFrame();
        inputEvent(80); inputEvent(28); renderFrame();
        CHECK(state == CONFIGURATION);
        inputEvent(1); inputEvent(1); CHECK(state == PLAYING);
        enterMenu(); inputEvent(80); inputEvent(80); inputEvent(28); renderFrame();
        CHECK(state == HIGH_SCORES);
        inputEvent(1); inputEvent(80); inputEvent(28); CHECK(state == EXIT_GAME);
        fprintf(report,"menus=4 pausa=3 configuracion=OK puntuaciones=OK agotamiento_una_vez=OK\n");
        fprintf(report,"audio_interfaz=OK movimiento_250ms=OK prioridad_combate=OK mute=OK\n");
        closeArcadeAudio(); CHECK(!arcadeAudioReady && !sb_ring.allocation);
        setactivepage(0); setvisualpage(0); closegraph();
    }
    fprintf(report,"failures=%d\n",failures); fclose(report);
    return failures ? 1 : 0;
}
