#include "PPOLY.H"
#define ARCADE_NO_LAB 1 /* El editor se valida en el ARCADE real; conservar DGROUP del arnes. */
#define ARCADE_NO_MAIN 1 /* El arnes tiene su propia entrada. */
/* El lanzador copia el juego real como GAME.CPP en un montaje desechable. */
#include "GAME.CPP"

static int failures;
static FILE *report;
/* Una sola rutina de informe evita repetir codigo/fixups en cada comprobacion,
   dejando espacio en las tablas limitadas del compilador Turbo C. */
static void checkCondition(int valid,int lineNumber) {
    if (!valid) { ++failures; fprintf(report,"FAIL linea %d\n",lineNumber); }
}
#define CHECK(condition) checkCondition((condition),__LINE__)

static void quietGame() {
    int i;
    startGame();
    memset(held,0,sizeof(held));
    for (i = 1; i < BODY_COUNT; ++i) { bodies[i].active = 0; bodies[i].respawn = 9999.0f; }
}

static void rockAt(int id, float x, float z) {
    resetRock(id,z); bodies[id].position.x=x; bodies[id].position.y=arcadeSpaceFlight ? 0.0f : 5.0f;
    bodies[id].position.z=z;
    bodies[id].previous = bodies[id].position;
    bodies[id].rockKind = ROCK_RED; /* Tipo estable para casos de impacto anteriores. */
}

static void inputEvent(unsigned char key) {
    processScan(key); processScan(key | 0x80); readInput(); handleUI();
}

#ifdef ARCADE_RENDER_TEST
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

/* Funcion aparte: mantener acotadas las tablas internas de Turbo C por funcion. */
static void checkMenuDemo() {
    int i,j,contacts=0,axes=0,remaining=arcadeAiRemaining,ammo=ammunition;
    unsigned long shots=shotsFired,decisions=learning.decisions;
    float seconds=playSeconds;
    for(i=0;i<1500;++i) {
        updateMenuDemo(0.02f);
        if(fabs(bodies[0].position.x)>10.0f) axes|=1;
        if(fabs(bodies[0].position.y-42.0f)>10.0f) axes|=2;
        if(fabs(bodies[0].position.z-24.0f)>10.0f) axes|=4;
        for(j=FIRST_ROCK;j<BODY_COUNT;++j)
            if(sweptHit(&bodies[0],&bodies[j],bodies[0].radius+bodies[j].radius)>=0.0f) ++contacts;
    }
    CHECK(contacts==0 && shotsFired==shots && learning.decisions==decisions);
    CHECK(playSeconds==seconds && ammunition==ammo && arcadeAiRemaining==remaining);
    CHECK(axes==7);
    state=CONFIGURATION; settingsReturn=MENU; seconds=menuSeconds;
    updateMenuDemo(0.1f); CHECK(menuSeconds>seconds);
    state=PAUSED; settingsReturn=PAUSED; seconds=menuSeconds;
    updateMenuDemo(0.1f); CHECK(menuSeconds==seconds);
    /* Una roca delante de la camara supera Z=-120 sin reaparecer a lo lejos. */
    enterMenu();
    bodies[FIRST_ROCK].position.x=0.0f; bodies[FIRST_ROCK].position.y=55.0f;
    bodies[FIRST_ROCK].position.z=-125.0f;
    updateMenuDemo(0.02f);
    CHECK(bodies[FIRST_ROCK].position.z < -125.0f && bodies[FIRST_ROCK].position.z > -130.0f);
    /* Reciclar solo despues de que tambien el radio quede detras de la vista. */
    bodies[FIRST_ROCK].position.x=cameraX; bodies[FIRST_ROCK].position.y=cameraY;
    bodies[FIRST_ROCK].position.z=cameraZ-2.0f*bodies[FIRST_ROCK].radius-5.0f;
    updateMenuDemo(0.0f); CHECK(bodies[FIRST_ROCK].position.z==830.0f);
    fprintf(report,"inicio_cinematico=30s contactos=%d contadores_aislados=OK submenus=OK\n",contacts);
}
#endif

#ifdef ARCADE_FLIGHT_TEST
/* Cruzar el umbral debe seguir cambiando la posicion respecto de una roca,
   aunque las coordenadas locales de nave y camara permanezcan pequenas. */
static void checkInfiniteFlight() {
    static const int keys[4]={32,30,17,31};
    int axis,i,target;
    float dx,dz,depth,aim,hit;
    PPPoint before,after;
    Body *rock=&bodies[FIRST_ROCK];
    for (axis=0;axis<4;++axis) {
        quietGame(); held[keys[axis]]=1;
        rock->active=1; rock->position.x=rock->position.z=500.0f;
        rock->position.y=100000.0f; rock->previous=rock->position;
        for (i=0;i<250;++i) updateGame(0.02f);
        dx=axis==0 ? 500.0f : axis==1 ? -500.0f : 0.0f;
        dz=axis==2 ? 500.0f : axis==3 ? -500.0f : 0.0f;
        CHECK(fabs(rock->position.x-bodies[0].position.x-(500.0f-dx))<0.05f);
        CHECK(fabs(rock->position.z-bodies[0].position.z-(500.0f-dz))<0.05f);
        CHECK(fabs(bodies[0].position.x)<=FLIGHT_RADIUS+0.01f);
        CHECK(fabs(bodies[0].position.z)<=FLIGHT_RADIUS+0.01f);
    }
    /* Un cambio de origen conserva imagen, rayos y colision barrida. */
    quietGame(); bodies[0].position.x=100; bodies[0].previous.x=98;
    cameraX=cameraFollowX=70;
    resetRock(FIRST_ROCK,80); rock->position.x=100; rock->position.z=0;
    rock->previous=rock->position; rock->previous.y+=2;
    CHECK(fireBullet());
    lifePickup.active=energyPickup.active=1;
    lifePickup.position=lifePickup.previous=bodies[0].position;
    energyPickup.position=energyPickup.previous=bodies[0].position;
    CHECK(projectWorld(rock->position.x,rock->position.y,rock->position.z,&before,&depth));
    target=flightAim(); aim=flightAimDistance;
    hit=sweptHit(&bodies[0],rock,100.0f);
    recenterFlightWorld(60.0f,-20.0f);
    CHECK(projectWorld(rock->position.x,rock->position.y,rock->position.z,&after,&depth));
    CHECK(before.x==after.x && before.y==after.y);
    CHECK(flightAim()==target && fabs(flightAimDistance-aim)<0.001f);
    CHECK(sweptHit(&bodies[0],rock,100.0f)==hit);
    CHECK(bodies[0].position.x==40 && bodies[0].previous.x==38);
    CHECK(bodies[1].position.x==40 && bodies[1].previous.x==40 && bodies[1].position.z==20);
    CHECK(lifePickup.position.x==40 && lifePickup.previous.z==20);
    CHECK(energyPickup.position.x==40 && energyPickup.previous.z==20);
    CHECK(cameraFollowX==10 && cameraX==10 && cameraFollowZ==20 && cameraZ==120);
    /* Las nuevas apariciones acompanan al foco, incluidas vida y energia. */
    quietGame(); bodies[0].position.x=90; bodies[0].position.z=-60;
    cameraFollowX=80; cameraFollowZ=-55;
    lives=2; lifeWait=0; shieldCharged=0; energyWait=0;
    updateGame(0.02f);
    CHECK(lifePickup.active && fabs(lifePickup.position.x-cameraFollowX)<=90);
    CHECK(fabs(lifePickup.position.z-cameraFollowZ)<=100);
    CHECK(energyPickup.active && fabs(energyPickup.position.x-cameraFollowX)<=100);
    CHECK(fabs(energyPickup.position.z-cameraFollowZ)<=100);
    cameraFollowX=1000; cameraFollowZ=-800;
    for(i=0;i<64;++i) {
        resetRock(FIRST_ROCK,800);
        CHECK(fabs(rock->position.x-cameraFollowX)<=170);
        CHECK(fabs(rock->position.z-cameraFollowZ)<=170 && rock->position.y==800);
    }
    fprintf(report,"mundo_infinito=4 direcciones 500u origen_movil=OK imagen_rayos_barridos=OK spawns_locales=OK\n");
}

/* Reglas nuevas y separacion de los modelos clasicos; geometria/fisica reales. */
static void checkSpaceFlight() {
    int i,oldLateral=aiLateralSensors;
    float distance,nearFraction,seconds,follow,wait,depth;
    PPPoint origin,moved;
    unsigned long hits;
    CHECK(loadMesh(energyPath,&meshes[4])); shadeMesh(&meshes[4],4);
    CHECK(meshes[4].vertexCount==12 && meshes[4].faceCount==20 && fabs(meshes[4].radius-1.0f)<0.001f);
    CHECK(buildScene() && sceneCount==422 && energyPickup.mesh==4);
    arcadeInteractive=1; arcadeAiControl=0; checkInfiniteFlight();
    arcadeInteractive=1; arcadeAiControl=0; quietGame();
    CHECK(arcadeSpaceFlight && shieldCharged && !shieldActive && !energyPickup.active);
    CHECK(projectWorld(0,0,0,&origin,&depth));
    aiLateralSensors=1; held[17]=held[32]=1; updateGame(0.02f);
    distance=(float)sqrt(bodies[0].position.x*bodies[0].position.x+bodies[0].position.z*bodies[0].position.z);
    CHECK(fabs(distance-2.0f)<0.01f && bodies[0].position.x>0 && bodies[0].position.z>0);
    CHECK(projectWorld(bodies[0].position.x,bodies[0].position.y,bodies[0].position.z,&moved,&depth));
    CHECK(moved.x>origin.x && moved.y<origin.y && bodies[0].position.y==0);
    for(i=0;i<200;++i) updateGame(0.02f);
    distance=(float)sqrt(bodies[0].position.x*bodies[0].position.x+bodies[0].position.z*bodies[0].position.z);
    CHECK(fabs(distance-FLIGHT_RADIUS)<0.01f);
    quietGame(); held[30]=held[31]=1; updateGame(0.02f);
    CHECK(bodies[0].position.x<0 && bodies[0].position.z<0);
    /* Un disparo debe viajar en profundidad Y sin cambiar la altura Z. */
    quietGame(); resetRock(FIRST_ROCK,90);
    bodies[FIRST_ROCK].position.x=bodies[FIRST_ROCK].position.z=0;
    bodies[FIRST_ROCK].previous=bodies[FIRST_ROCK].position; bodies[FIRST_ROCK].rockKind=ROCK_RED;
    CHECK(fireBullet());
    for(i=0;i<12 && bodies[FIRST_ROCK].active;++i) updateGame(0.02f);
    CHECK(kills==1 && score==100 && lives==3 && bodies[1].position.z==0);
    quietGame(); bodies[0].position.x=10; updateFlightCamera(0.02f);
    CHECK(cameraFollowX==0 && cameraFollowZ==0);
    bodies[0].position.x=30; updateFlightCamera(0.02f); nearFraction=cameraFollowX/18.0f;
    quietGame(); bodies[0].position.x=100; updateFlightCamera(0.02f);
    CHECK(cameraFollowX/88.0f > nearFraction*2.0f);
    quietGame(); bodies[0].position.x=60; bodies[0].position.z=20;
    for(i=0;i<300;++i) updateFlightCamera(0.02f);
    distance=(float)sqrt((60-cameraFollowX)*(60-cameraFollowX)+(20-cameraFollowZ)*(20-cameraFollowZ));
    CHECK(distance>=CAMERA_DEAD_RADIUS-0.01f && distance<CAMERA_DEAD_RADIUS+0.5f);
    state=PAUSED; seconds=playSeconds; follow=cameraFollowX; wait=energyWait;
    updateGame(2.0f); CHECK(playSeconds==seconds && cameraFollowX==follow && energyWait==wait);
    quietGame(); hits=shipHits; inputEvent(34); CHECK(shieldActive && shieldCharged);
    rockAt(FIRST_ROCK,0,0); updateGame(0.02f);
    CHECK(lives==3 && shipHits==hits && !shieldActive && !shieldCharged);
    rockAt(FIRST_ROCK+1,0,0); updateGame(0.02f);
    CHECK(lives==2 && shipHits==hits+1);
    energyPickup.active=1; energyPickup.radius=8; energyPickup.position=bodies[0].position;
    energyPickup.position.x+=60; energyPickup.previous=energyPickup.position;
    updateEnergyPickup(0.02f,0); CHECK(!shieldCharged && energyPickup.active);
    energyPickup.position=energyPickup.previous=bodies[0].position;
    updateEnergyPickup(0.02f,0); CHECK(shieldCharged && !energyPickup.active && lives==2);
    inputEvent(34); CHECK(shieldActive && shieldCharged);
    CHECK(!toggleArcadeControl() && !arcadeAiControl);
    shieldCharged=shieldActive=0; energyWait=0; updateEnergyPickup(0.02f,95);
    CHECK(energyPickup.active && energyPickup.position.y==650 && fabs(energyPickup.position.z)<=100);
    aiLateralSensors=oldLateral; arcadeAiControl=1; startGame();
    CHECK(!arcadeSpaceFlight && !shieldCharged && !energyPickup.active && sizeof(LivePacket)==2114);
    arcadeAiControl=0;
    fprintf(report,"vuelo_infinito=WASD diagonal=OK camara=MUERTA_LENTA_RAPIDA pausa=OK escudo=1 orbe=OK IA_clasica=OK\n");
}

/* Ejecutable pequeno separado: Turbo C limita las tablas por unidad compilada. */
int main() {
    int gd=VGA,gm=VGAMED,i;
    report=fopen("A:\\logs\\FLIGHT.LOG","w"); if(!report) return 1;
    CHECK(loadMesh(shipPath,&meshes[0]) && loadMesh(bulletPath,&meshes[1]));
    CHECK(loadMesh(rockPath,&meshes[2]) && loadMesh(lifePath,&meshes[3]));
    for(i=0;i<4;++i) shadeMesh(&meshes[i],i);
    CHECK(buildScene());
    initgraph(&gd,&gm,"BGI"); CHECK(graphresult()==grOk);
    if(!failures) checkSpaceFlight();
    closegraph(); fprintf(report,"failures=%d\n",failures); fclose(report);
    return failures ? 1 : 0;
}
#elif defined(ARCADE_RENDER_TEST)
/* Separar las fases limita las tablas internas de Turbo C. */
static void checkRendering() {
    int gd=VGA,gm=VGAMED,i,j,count,samples,observation;
    float seconds,floor,floorDepth;
    PPPoint floorEnd;
    unsigned long before,after,quietRender,audioRender;
    unsigned audioBlocks;
    FILE *file;
    MeshFace clipFace;
    SceneFace clipped;
    /* Rasterizado y ocultacion reales en las dos paginas VGA. */
    initgraph(&gd,&gm,"BGI"); i = graphresult();
    if (i != grOk) fprintf(report,"BGI error=%d: %s\n",i,grapherrormsg(i));
    CHECK(i == grOk);
    if (!failures) {
        /* El HUD cubre desde y=324: el extremo delantero queda fuera del vuelo
           antes de reciclar, tambien con la inclinacion ajustada por el usuario. */
        CHECK(projectWorld(0.0f,-24.0f,GRID_NEAR_Z+GRID_STEP,&floorEnd,&floorDepth));
        CHECK(floorEnd.y > 324+8);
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
        /* Cada intento vacio avisa; el ultimo disparo conserva su sonido SHOT. */
        quietGame(); clearAudioEffects(); ammunition = 1;
        CHECK(fireBullet() && ammunition == 0 && !hasAudioSample(ARCADE_EMPTY_SOUND));
        audioBlocks = sb_serial;
        for (i = 0; i < 10; ++i) CHECK(!fireBullet());
        CHECK(sb_serial == audioBlocks+10 && ammoDepletions == 1UL && shotsFired == 1UL);
        /* Con las tres voces ocupadas el aviso critico sustituye un efecto viejo. */
        clearAudioEffects(); arcadeAudioEffect(2); arcadeAudioEffect(2); arcadeAudioEffect(2);
        ammunition = 1; CHECK(fireBullet());
        CHECK(!fireBullet() && hasAudioSample(ARCADE_EMPTY_SOUND));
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
        inputEvent(72); inputEvent(28); CHECK(state == SELECT_PILOT); inputEvent(28);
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
        CHECK(!handleArcadeControlClick(400,42,1) && !arcadeAiControl);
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
        inputEvent(28); renderFrame(); CHECK(state == SELECT_PILOT);
        inputEvent(28); renderFrame(); inputEvent(1); renderFrame();
        inputEvent(80); inputEvent(28); renderFrame();
        CHECK(state == CONFIGURATION);
        inputEvent(1); inputEvent(1); CHECK(state == PLAYING);
        enterMenu(); inputEvent(80); inputEvent(80); inputEvent(28); renderFrame();
        CHECK(state == HIGH_SCORES);
        inputEvent(1); inputEvent(80); inputEvent(28); CHECK(state == EXIT_GAME);
        fprintf(report,"menus=4 pausa=3 configuracion=OK puntuaciones=OK aviso_cada_intento=OK\n");
        fprintf(report,"audio_interfaz=OK movimiento_250ms=OK prioridad_combate=OK mute=OK\n");
        /* Recursos y reglas exclusivas de la partida, sin cambiar el paquete live. */
        arcadeInteractive = 1; arcadeAiControl = 0;
        CHECK(loadMesh(lifePath,&meshes[3])); shadeMesh(&meshes[3],3);
        CHECK(meshes[3].vertexCount == 18 && meshes[3].faceCount == 24);
        CHECK(buildScene() && sceneCount == 402 && sizeof(LivePacket) == 2114);
        enterMenu(); checkMenuDemo(); startGame(); arcadeSpaceFlight=0; resetCamera();
        /* Una cara que cruza el plano cercano se conserva con nuevos vertices. */
        clipFace.count=4;
        for(i=0;i<4;++i) {
            clipFace.vertex[i]=i; worldVertex[i].x=(i==1 || i==2) ? 1.0f : -1.0f;
            worldVertex[i].y=100.0f; worldVertex[i].z=i<2 ? -150.0f : -90.0f;
        }
        CHECK(clipNearFace(&clipFace,&clipped) && clipped.count==4);
        quietGame(); lifeWait = 0.0f; updateGame(0.02f);
        CHECK(!lifePickup.active && lifeWait >= 35.0f);
        lives = 2; lifeWait = 0.0f; updateGame(0.02f);
        CHECK(lifePickup.active && lifePickup.position.y > 690.0f);
        lifePickup.position = lifePickup.previous = bodies[0].position;
        updateGame(0.02f); CHECK(lives == 3 && !lifePickup.active);
        quietGame(); rockAt(FIRST_ROCK,60.0f,-80.0f); updateGame(0.02f);
        CHECK(bodies[FIRST_ROCK].active);
        bodies[FIRST_ROCK].position.z=cameraZ;
        bodies[FIRST_ROCK].position.y=cameraY-2.0f*bodies[FIRST_ROCK].radius-10.0f;
        updateGame(0.02f);
        CHECK(!bodies[FIRST_ROCK].active);
        /* Las teclas antiguas no alternan piloto ni reinician la partida. */
        score = 17L; inputEvent(15); inputEvent(19);
        CHECK(!arcadeAiControl && score == 17L && state == PLAYING);
        ammunition = 1; lives = 2; hitFlash = 0.0f; renderFrame();
        CHECK(getpixel(19,14) == RED && getpixel(67,14) == BLACK);
        CHECK(getpixel(16,337) == YELLOW && getpixel(35,337) == BLACK);
        arcadeAiControl = 1; renderFrame(); CHECK(getpixel(633,338) == BLUE);
        arcadeAiControl = 0;
        /* F6 oculta HUD/mallas, mantiene sensores y no toca cuerpos ni reglas. */
        seconds = playSeconds; floor = bodies[0].position.x;
        inputEvent(64); CHECK(arcadeGeometryOnly && arcadeCollisionDebug);
        renderFrame(); CHECK(getpixel(19,14) == BLACK && getpixel(16,337) == BLACK);
        CHECK(playSeconds == seconds && bodies[0].position.x == floor);
        inputEvent(64); CHECK(!arcadeGeometryOnly); arcadeCollisionDebug = 0;
        renderFrame(); CHECK(getpixel(19,14) == RED);
        fprintf(report,"F6=SOLO_GEOMETRIA HUD_OCULTO fisica=CONSERVADA\n");
        /* Adquirir un objetivo avisa una vez; mantenerlo no repite el efecto. */
        if (arcadeAudioMuted) inputEvent(50);
        arcadeAiControl=0; quietGame(); clearAudioEffects();
        resetRock(FIRST_ROCK,100.0f);
        bodies[FIRST_ROCK].position.x=bodies[FIRST_ROCK].position.z=0;
        bodies[FIRST_ROCK].position.y=100.0f;
        bodies[FIRST_ROCK].previous=bodies[FIRST_ROCK].position;
        updateGame(.02f); CHECK(aimedRock==FIRST_ROCK && hasAudioSample(ARCADE_LOCK_SOUND));
        clearAudioEffects(); updateGame(.02f); CHECK(!hasAudioSample(ARCADE_LOCK_SOUND));
        bodies[FIRST_ROCK].position.z=80.0f; updateGame(.02f); CHECK(aimedRock==-1);
        arcadeAiControl=0;
        /* Un impacto y una muerte son sonidos distintos; nada avanza al morir. */
        if (arcadeAudioMuted) inputEvent(50);
        quietGame(); clearAudioEffects(); rockAt(FIRST_ROCK,0.0f,0.0f);
        updateGame(0.02f); CHECK(lives == 2 && hasAudioSample(ARCADE_HIT_SOUND));
        lives = 1; invulnerable = 0.0f; clearAudioEffects();
        rockAt(FIRST_ROCK+1,0.0f,0.0f); updateGame(0.02f);
        CHECK(state == DYING && !bodies[0].active && hasAudioSample(ARCADE_DEATH_SOUND));
        CHECK(!sb_voices[0].sample); seconds = playSeconds; floor = gridZ[0];
        updateDeath(0.2f); renderFrame();
        updateDeath(0.8f); CHECK(deathMelodyPlayed && hasAudioSample(ARCADE_FAREWELL_SOUND));
        for(i=0;i<74;++i) updateDeath(0.02f);
        CHECK(state == DYING && playSeconds == seconds && gridZ[0] == floor);
        updateDeath(0.04f); CHECK(state == ENTER_NAME && initialsLength == 0);
        /* BOT se captura al morir y se escribe una sola vez, sin pedir iniciales. */
        arcadeAiControl=1; quietGame(); arcadeAiReady=0; lives=1;
        rockAt(FIRST_ROCK,0.0f,0.0f); updateGame(0.02f);
        CHECK(state == DYING && deathWasBot);
        arcadeAiControl = 0; updateDeath(2.6f);
        CHECK(state == SAVED && !strcmp(initials,"BOT") && botScoreAttempted);
        updateDeath(3.0f); finishGame(); CHECK(state == SAVED);
        file = fopen(scorePath,"r"); count = 0;
        if(file) { while((i=fgetc(file)) != EOF) if(i=='\n') ++count; fclose(file); }
        CHECK(count == 4);
        fprintf(report,"vida_3d=24 caras HUD=OK muerte_2.5s=OK BOT_unico=OK live=2114\n");
        closeArcadeAudio(); CHECK(!arcadeAudioReady && !sb_ring.allocation);
        setactivepage(0); setvisualpage(0); closegraph();
    }
}

/* El historial de la fase numerica permanece en el montaje compartido. */
int main() {
    int i;
    report=fopen("A:\\logs\\RENDER.LOG","w"); if(!report) return 1;
    CHECK(loadMesh(shipPath,&meshes[0]) && loadMesh(bulletPath,&meshes[1]));
    CHECK(loadMesh(rockPath,&meshes[2]));
    for(i=0;i<3;++i) shadeMesh(&meshes[i],i);
    CHECK(buildScene() && loadScores(scorePath));
    if(!failures) checkRendering();
    fprintf(report,"failures=%d\n",failures); fclose(report);
    return failures ? 1 : 0;
}
#else

int main() {
    int i, j, count, savedScene, observation;
    int firstFaces[BODY_COUNT];
    float seconds, floor;
    unsigned long before, policyBefore;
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
    quietGame(); rockAt(FIRST_ROCK,0.0f,-221.0f); updateGame(0.02f);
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
    CHECK(!handleArcadeControlClick(400,42,1) && arcadeAiControl);
    CHECK(!handleArcadeControlClick(400,42,1) && arcadeAiControl);
    handleArcadeControlClick(400,42,0);
    CHECK(!handleArcadeControlClick(400,42,1) && arcadeAiControl);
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
    inputEvent(80); inputEvent(28); CHECK(state == AI_SETTINGS);
    inputEvent(28); CHECK(arcadeAiControl && state == AI_SETTINGS);
    inputEvent(28); CHECK(!arcadeAiControl);
    inputEvent(1); CHECK(state == CONFIGURATION && menuChoice == 1);
    inputEvent(1); CHECK(state == PAUSED && menuChoice == 1);
    inputEvent(1); CHECK(state == PLAYING && emptyAmmoSeconds == 4.0f);
    /* Las cuatro opciones iniciales se recorren y las pantallas regresan al origen. */
    enterMenu(); inputEvent(72); CHECK(menuChoice == 3);
    inputEvent(80); CHECK(menuChoice == 0);
    inputEvent(80); inputEvent(28); CHECK(state == CONFIGURATION && settingsReturn == MENU);
    inputEvent(80); inputEvent(28); CHECK(state == AI_SETTINGS && arcadeButtonCount() == 2);
    inputEvent(28); CHECK(state == AI_MODELS && !arcadeAiControl);
    inputEvent(1); CHECK(state == AI_SETTINGS && menuChoice == 0);
    inputEvent(1); CHECK(state == CONFIGURATION);
    inputEvent(1); CHECK(state == MENU && menuChoice == 1);
    inputEvent(80); inputEvent(28); CHECK(state == HIGH_SCORES);
    handleArcadeControlClick(100,270,0);
    CHECK(handleArcadeControlClick(100,270,1) && state == MENU && menuChoice == 2);
    CHECK(!handleArcadeControlClick(100,270,1) && state == MENU);
    /* Clic sostenido no vuelve a activar el boton en la pantalla siguiente. */
    handleArcadeControlClick(100,130,0);
    CHECK(!handleArcadeControlClick(320,130,1) && state == MENU);
    handleArcadeControlClick(100,130,0);
    CHECK(handleArcadeControlClick(100,130,1) && state == SELECT_PILOT);
    CHECK(!handleArcadeControlClick(100,130,1) && state == SELECT_PILOT);
    handleArcadeControlClick(100,130,0);
    CHECK(handleArcadeControlClick(100,130,1) && state == PLAYING && !arcadeAiControl);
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
    fprintf(report,"failures=%d\n",failures); fclose(report);
    return failures ? 1 : 0;
}
#endif
