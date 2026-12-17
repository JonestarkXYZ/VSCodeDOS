/* Contraste numerico sin inicializacion ni coste de audio. */
#define ARCADE_NO_AUDIO 1
#define main arcadeEntry
#include "ARCADE.CPP"
#undef main

/* Contraste de sensores/inferencia/fisica real con el simulador numerico.
   Montaje temporal: no accede al modelo, selector ni puntajes del usuario. */
int main() {
    FILE *report = fopen("A:\\logs\\FASTTEST.LOG","w");
    int c, step, i, action, prediction;
    if (!report) return 1;
    if (!loadFastModel()) { fprintf(report,"FAIL modelo\n"); fclose(report); return 1; }
    for (c = 0; c < 6; ++c) {
        startGame(); arcadeAiControl = 0; nfLast = 0;
        for (i = 1; i < BODY_COUNT; ++i) {
            bodies[i].active = 0; bodies[i].respawn = 9999.0f;
        }
        if (c != 3) {
            resetRock(FIRST_ROCK, c == 5 ? 25.0f : (c == 1 ? 80.0f : 120.0f));
            bodies[FIRST_ROCK].position.x = c == 4 ? 104.0f : 0.0f;
            bodies[FIRST_ROCK].position.y = 5.0f;
            bodies[FIRST_ROCK].previous = bodies[FIRST_ROCK].position;
            bodies[FIRST_ROCK].radius = 15.0f;
            bodies[FIRST_ROCK].rockKind = c == 1 ? ROCK_GREEN : (c == 2 ? ROCK_ARMORED : ROCK_RED);
        }
        if (c == 1) ammunition = 1;
        if (c == 3) { ammunition = 0; emptyAmmoSeconds = 9.9f; }
        if (c == 4) bodies[0].position.x = 104.0f;
        for (step = 0; step < 8; ++step) {
            prediction = fastAction();
            fprintf(report,"P %d %d %d",c,step,prediction);
            for (i = 0; i < 32; ++i) fprintf(report," %.7g",nfInput[i]);
            for (i = 0; i < 10; ++i) fprintf(report," %.7g",nfA[i]);
            fprintf(report,"\n");
            action = c == 4 ? 4 : (c == 5 ? 0 : 1);
            applyAction(action);
            for (i = 0; i < 6; ++i) updateGame(.02f);
            nfLast = action;
            fprintf(report,"S %d %d %.7g %.7g %d %ld %ld %d %lu %lu %.7g %.7g %.7g\n",
                c,step,bodies[0].position.x,bodies[0].position.z,lives,kills,score,
                ammunition,shotsFired,ammoDepletions,fireWait,emptyAmmoSeconds,invulnerable);
        }
    }
    fprintf(report,"OK\n"); fclose(report); return 0;
}
