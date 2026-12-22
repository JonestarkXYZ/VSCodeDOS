/* Regresion aislada para respetar las tablas de Turbo C sin reducir el juego. */
#define ARCADE_NO_LAB 1
#define ARCADE_NO_MAIN 1
#define ARCADE_NO_AUDIO 1
#include "GAME.CPP"

static int failures;
static FILE *report;
static void checkCondition(int valid,int lineNumber) {
    if (!valid) { ++failures; fprintf(report,"FAIL linea %d\n",lineNumber); }
}
#define CHECK(condition) checkCondition((condition),__LINE__)
static void inputEvent(unsigned char key) {
    processScan(key); processScan(key | 0x80); readInput(); handleUI();
}

/* Comparar las caras visibles comprueba mallas, giro, recorte y encuadre,
   ademas del centro de los cuerpos, al cambiar de base Y/Z. */
static unsigned long projectionChecksum() {
    unsigned long result=0UL;
    int i,j;
    projectBodies();
    for (i=0;i<sceneCount;++i) {
        result=result*33UL+scene[i].shown;
        if (!scene[i].shown) continue;
        result=result*33UL+scene[i].count;
        for (j=0;j<scene[i].count;++j) {
            result=result*33UL+scene[i].point[j].x;
            result=result*33UL+scene[i].point[j].y;
        }
    }
    return result;
}

static void checkContinuousIntro() {
    int mode,phase,i,j,contacts=0,oldFlight=aiFlightSensors;
    unsigned long image;
    float dx,up,clearance;
    float rockX[ROCK_COUNT],rockUp[ROCK_COUNT];
    int retired[ROCK_COUNT];
    /* Fases distintas incluyen rocas cercanas y detras de la nave/camara.
       La suma de contactos mide la geometria barrida, aunque INTRO no da dano. */
    for (mode=0;mode<3;++mode) for (phase=0;phase<24;++phase) {
        enterMenu();
        for (i=0;i<phase*83;++i) updateMenuDemo(0.02f);
        state=SELECT_PILOT; menuChoice=mode ? 1 : 0;
        aiFlightSensors=mode==1; arcadeAiReady=1;
        image=projectionChecksum();
        activateArcadeButton();
        CHECK(state==INTRO && arcadeSpaceFlight==(mode!=2));
        CHECK(projectionChecksum()==image);
        /* La separacion nace en el menu; Inicio nunca debe apartar las rocas. */
        for (j=FIRST_ROCK;j<BODY_COUNT;++j) {
            rockX[j-FIRST_ROCK]=bodies[j].position.x;
            rockUp[j-FIRST_ROCK]=arcadeSpaceFlight ? bodies[j].position.z : bodies[j].position.y;
            dx=rockX[j-FIRST_ROCK]; up=rockUp[j-FIRST_ROCK];
            clearance=bodies[j].radius+bodies[0].radius+24.0f;
            CHECK(dx*dx+up*up>clearance*clearance);
        }
        memset(held,1,sizeof(held)); /* Ningun piloto debe actuar durante INTRO. */
        for (i=0;i<200;++i) {
            updateGame(0.02f); updateIntro(0.02f);
            for (j=FIRST_ROCK;j<BODY_COUNT;++j) {
                CHECK(bodies[j].position.x==rockX[j-FIRST_ROCK]);
                CHECK((arcadeSpaceFlight ? bodies[j].position.z : bodies[j].position.y)==rockUp[j-FIRST_ROCK]);
                if (bodies[j].active && sweptHit(&bodies[0],&bodies[j],bodies[0].radius+bodies[j].radius)>=0.0f) ++contacts;
            }
        }
        CHECK(state==PLAYING && playSeconds==0.0f && lives==3 && shotsFired==0UL);
        CHECK(bodies[0].position.x==0.0f && bodies[0].position.z==0.0f);
        CHECK(bodies[0].position.y==(arcadeSpaceFlight ? 0.0f : 5.0f));
        CHECK(cameraX==0.0f && cameraYawSin==0.0f && cameraYawCos==1.0f);
        CHECK(cameraY==(arcadeSpaceFlight ? -170.0f : 100.0f));
        CHECK(cameraZ==(arcadeSpaceFlight ? 100.0f : -170.0f));
        for (j=FIRST_ROCK;j<BODY_COUNT;++j) if (bodies[j].active) {
            dx=bodies[j].position.x;
            up=arcadeSpaceFlight ? bodies[j].position.z : bodies[j].position.y-5.0f;
            clearance=bodies[j].radius+bodies[0].radius+23.9f;
            CHECK(dx*dx+up*up>=clearance*clearance);
        }
        for (j=1;j<FIRST_ROCK;++j) CHECK(!bodies[j].active);
        /* Al entregar el control las rocas retiradas usan el spawner real. */
        for (j=FIRST_ROCK;j<BODY_COUNT;++j) retired[j-FIRST_ROCK]=!bodies[j].active;
        memset(held,0,sizeof(held)); arcadeAiControl=0; updateGame(0.02f);
        CHECK(shipHits==0UL && lives==3 && playSeconds>0.0f);
        for (j=FIRST_ROCK;j<BODY_COUNT;++j)
            if (retired[j-FIRST_ROCK]) CHECK(bodies[j].active && bodies[j].respawn==0.0f);
    }
    CHECK(contacts==0);
    aiFlightSensors=oldFlight; arcadeAiControl=0; enterMenu();
    fprintf(report,"transicion_continua=72 entradas proyeccion=EXACTA contactos=%d rocas_sin_desvios=OK control_y_spawns=OK\n",contacts);
}

static void checkEntryFrame() {
    int i;
    float seconds,floor,floorDepth,nearDepth,side,ahead;
    PPPoint floorEnd,normalShip,introShip;
    MeshFace clipFace;
    SceneFace clipped;
        /* Inicio real: camara animada, controles y contadores bloqueados. */
        state=PLAYING; arcadeSpaceFlight=1; resetCamera();
        CHECK(projectWorld(0.0f,0.0f,0.0f,&normalShip,&floorDepth));
        enterMenu(); updateMenuDemo(3.0f);
        CHECK(projectWorld(bodies[0].position.x,bodies[0].position.y,bodies[0].position.z,&introShip,&floorDepth));
        state=SELECT_PILOT; menuChoice=0; activateArcadeButton();
        CHECK(state==INTRO && introSeconds==0.0f && !arcadeAiControl);
        CHECK(projectWorld(bodies[0].position.x,bodies[0].position.y,bodies[0].position.z,&floorEnd,&floorDepth));
        CHECK(introShip.x==floorEnd.x && introShip.y==floorEnd.y);
        seconds=bodies[FIRST_ROCK].position.y;
        held[77]=held[57]=1; floor=gridZ[0];
        updateGame(1.0f); updateIntro(0.02f); renderFrame();
        CHECK(state==INTRO && bodies[0].position.x>59.0f && shotsFired==0UL);
        CHECK(playSeconds==0.0f && ammunition==3 && lives==3 && score==0L);
        CHECK(gridZ[0]!=floor && bodies[FIRST_ROCK].position.y<seconds);
        /* El plano cercano gira y se desplaza con la misma base de proyeccion. */
        clipFace.count=4;
        for(i=0;i<4;++i) {
            clipFace.vertex[i]=i; nearDepth=i<2 ? 20.0f : 80.0f;
            side=(i==1 || i==2) ? 1.0f : -1.0f; ahead=nearDepth*cameraCos;
            worldVertex[i].x=cameraX+side*cameraYawCos+ahead*cameraYawSin;
            worldVertex[i].z=cameraZ-nearDepth*cameraSin;
            worldVertex[i].y=cameraY-side*cameraYawSin+ahead*cameraYawCos;
        }
        CHECK(clipNearFace(&clipFace,&clipped) && clipped.count==4);
        for(i=0;i<clipped.count;++i) CHECK(abs(clipped.point[i].y-190)<=1);
        for(i=0;i<198;++i) updateIntro(0.02f);
        CHECK(state==INTRO && introSeconds>3.97f && playSeconds==0.0f);
        updateIntro(0.02f); renderFrame();
        CHECK(state==PLAYING && introSeconds==INTRO_SECONDS && shotsFired==0UL);
        CHECK(cameraX==0.0f && cameraY==-170.0f && cameraZ==100.0f);
        CHECK(cameraYawSin==0.0f && cameraYawCos==1.0f);
        CHECK(projectWorld(0.0f,0.0f,0.0f,&introShip,&floorDepth));
        CHECK(introShip.x==normalShip.x && introShip.y==normalShip.y);
        CHECK(getpixel(10,58)==BLACK && getpixel(628,60)==BLACK);
        held[32]=1; updateGame(0.02f); CHECK(bodies[0].position.x>0.0f && shotsFired==1UL);
        /* IA tambien espera; cancelar restablece la camara y no guarda puntajes. */
        enterMenu();
        state=SELECT_PILOT; menuChoice=1; arcadeAiReady=1; activateArcadeButton();
        CHECK(state==INTRO && arcadeAiControl);
        updateIntro(1.0f); CHECK(shotsFired==0UL && bodies[0].position.x==0.0f);
        inputEvent(1); CHECK(state==MENU && cameraYawSin==0.0f && cameraZ==-165.0f);
        arcadeAiControl=0;
        fprintf(report,"intro=4s controles_bloqueados=OK camara_final=EXACTA horizonte_fijo=NO\n");
}

static int regionInk(int left,int top,int right,int bottom) {
    int x,y,count=0;
    for(y=top;y<=bottom;++y) for(x=left;x<=right;++x)
        if(getpixel(x,y)!=BLACK) ++count;
    return count;
}

/* El decorado cercano sigue visible al mover la nave: no debe ocultar el HUD.
   Una red sintetica elige D sin cargar ni cambiar entrenamientos del usuario. */
static void checkEntryHUD() {
    int i,mode,base;
    aiNeural=aiKeyMode=aiSectorSensors=aiFlightSensors=aiProximitySensors=1;
    aiHullSensors=aiLateralSensors=nfReady=0;
    CHECK(networkShape(3,16));
    for(i=0;i<nnParameters;++i) nnWeights[i]=0.0f;
    for(i=0;i<6;++i) {
        base=nnOffsets[nnHidden+1]+i*(nnWidth+1)+nnWidth;
        nnWeights[base]=i==3 ? 0.5f : -0.5f;
    }
    for(mode=0;mode<2;++mode) {
        arcadeAiControl=0; arcadeAiReady=1; enterMenu();
        for(i=0;i<370;++i) updateMenuDemo(0.02f);
        state=SELECT_PILOT; menuChoice=mode; activateArcadeButton();
        for(i=0;i<200;++i) {
            updateIntro(0.02f);
            if(i%2) renderFrame(); /* Alternar paginas tambien durante la entrada. */
        }
        memset(held,0,sizeof(held)); if(!mode) held[32]=1;
        updateGame(0.02f); renderFrame();
        CHECK(state==PLAYING && lives==3 && shipHits==0UL && bodies[0].position.x==2.0f);
        CHECK(regionInk(34,6,52,22)>30 && regionInk(58,6,76,22)>30);
        CHECK(regionInk(500,4,632,25)>40 && regionInk(10,328,60,349)>20);
        CHECK(regionInk(370,330,580,342)>20);
    }
    fprintf(report,"primer_fotograma=MANUAL_IA HUD_completo vidas=3 golpes=0\n");
}

int main() {
    int gd=VGA,gm=VGAMED,i;
    report=fopen("A:\\logs\\ENTRY.LOG","w"); if(!report) return 1;
    initgraph(&gd,&gm,"BGI"); CHECK(graphresult()==grOk);
    CHECK(loadMesh(shipPath,&meshes[0]) && loadMesh(bulletPath,&meshes[1]));
    CHECK(loadMesh(rockPath,&meshes[2]) && loadMesh(lifePath,&meshes[3]));
    CHECK(loadMesh(energyPath,&meshes[4]));
    for(i=0;i<5;++i) shadeMesh(&meshes[i],i);
    CHECK(buildScene() && sceneCount==422);
    arcadeInteractive=1;
    if(!failures) { checkEntryFrame(); checkContinuousIntro(); checkEntryHUD(); }
    fprintf(report,"failures=%d\n",failures); fclose(report);
    closegraph(); return failures ? 1 : 0;
}
