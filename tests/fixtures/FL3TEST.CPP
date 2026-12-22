/* Paridad P14: compilar contra el motor y los lectores reales, sin BGI ni audio. */
#define ARCADE_NO_AUDIO 1
#define ARCADE_NO_MAIN 1
#define ARCADE_NO_LAB 1
#include "ARCADE.CPP"
int main() {
    FILE *file; int i,j,step,action; float x,y,z,radius;
    if(!loadMesh(rockPath,&meshes[2])) return 1;
    meshes[3].faceCount=meshes[4].faceCount=1;
    if(!readKeyNetwork("A:\\MODEL.Q")) return 2;
    file=fopen("A:\\FL3.LOG","w"); if(!file) return 3;
    for(i=0;i<15;++i) {
        arcadeInteractive=1; arcadeAiControl=1; startGame(); arcadeAiControl=0;
        for(j=1;j<BODY_COUNT;++j) { bodies[j].active=0; bodies[j].respawn=9999; }
        lifeWait=energyWait=9999;
        x=i==1 ? 26.0f : i==2 ? 35.0f : i==4 ? 45.0f : 0;
        y=i==1 ? 0 : i==3 ? -80.0f : i==4 ? 130.0f : i==6 ? 0 : 100.0f;
        z=i==5 ? 35.0f : i==4 ? -40.0f : 0; radius=15;
        bodies[FIRST_ROCK].position.x=x; bodies[FIRST_ROCK].position.y=y; bodies[FIRST_ROCK].position.z=z;
        bodies[FIRST_ROCK].previous=bodies[FIRST_ROCK].position;
        bodies[FIRST_ROCK].active=i!=7; bodies[FIRST_ROCK].radius=radius; bodies[FIRST_ROCK].rockKind=2;
        if(i==8) bodies[FIRST_ROCK].rockKind=0;
        if(i==9) {
            lifePickup=bodies[FIRST_ROCK]; lifePickup.position.y=3; lifePickup.radius=12;
            bodies[FIRST_ROCK].active=0; lives=1;
        }
        if(i==10) {
            energyPickup=bodies[FIRST_ROCK]; energyPickup.position.y=3; energyPickup.radius=8;
            bodies[FIRST_ROCK].active=0; shieldCharged=0;
        }
        if(i==11) { bodies[0].position.x=119; bodies[FIRST_ROCK].active=0; }
        if(i>=12) {
            bodies[FIRST_ROCK].position.x=20; bodies[FIRST_ROCK].position.y=30; bodies[FIRST_ROCK].position.z=20;
            if(i==13) { bodies[FIRST_ROCK].position.x=48; bodies[FIRST_ROCK].position.y=bodies[FIRST_ROCK].position.z=0; }
            if(i==14) {
                bodies[FIRST_ROCK].position.x=10; bodies[FIRST_ROCK].position.y=30; bodies[FIRST_ROCK].position.z=0;
                bodies[FIRST_ROCK+1]=bodies[FIRST_ROCK]; bodies[FIRST_ROCK+1].position.x=-10;
            }
            bodies[FIRST_ROCK].previous=bodies[FIRST_ROCK].position;
        }
        for(step=0;step<5;++step) {
            keyObserve(keyInput); action=keyAction(0);
            fprintf(file,"I %d %d %d",i,step,action);
            for(j=0;j<nnSizes[0];++j) fprintf(file," %.8g",keyInput[j]);
            for(j=0;j<6;++j) fprintf(file," %.8g",keyActivation[nnHidden+1][j]);
            fprintf(file,"\n");
            action=i==6 ? 32 : i==8 ? 16 : i==11 ? 9 : i==4 ? 5 : 0;
            applyAction(action);
            if(action & 32) { pressed[34]=1; handleUI(); pressed[34]=0; }
            for(j=0;j<6;++j) updateGame(.02f);
            fprintf(file,"P %d %d %.8g %.8g %d %ld %ld %d %lu %lu %.8g %.8g %.8g %d %d %.8g %.8g\n",
                i,step,bodies[0].position.x,bodies[0].position.z,lives,kills,score,ammunition,shotsFired,shipHits,
                fireWait,emptyAmmoSeconds,invulnerable,shieldCharged,shieldActive,cameraFollowX,cameraFollowZ);
        }
    }
    /* El catalogo debe aceptar P y conservar el modo al validar una carga fallida. */
    if(!loadCatalogNetwork("PTEST.Q","P14")) { fclose(file); return 4; }
    if(!aiFlightSensors || !arcadeAiReady || nnSizes[0]!=(aiProximitySensors ? 51 : 48) || nnSizes[nnHidden+1]!=6) return 5;
    if(loadCatalogNetwork("MISSING.Q","MISSING") || !aiFlightSensors) return 6;
    fprintf(file,"OK\n"); fclose(file); return 0;
}
