/* Evaluacion por lotes: no incluye driver ni buffers de sonido. */
#define ARCADE_NO_AUDIO 1
#define main arcadeEntry
#include "ARCADE.CPP"
#undef main

/* Partidas completas sin BGI: red nativa, quieto+disparo, azar y red anterior.
   Las semillas y la fisica son DOS reales, sin montar el proyecto del usuario. */
int main(int argc, char *argv[]) {
    int mode, first, count, e, step, i, action;
    float seconds = 0.0f, points = 0.0f, rocks = 0.0f, shots = 0.0f, dead = 0.0f;
    if (argc != 4) return 1;
    mode = atoi(argv[1]); first = atoi(argv[2]); count = atoi(argv[3]);
    if (count < 1 || !loadFastModel()) return 1;
    if (mode == 3 && !loadSelectedNetwork()) return 1;
    if (!loadMesh(shipPath,&meshes[0]) || !loadMesh(bulletPath,&meshes[1]) ||
        !loadMesh(rockPath,&meshes[2])) return 1;
    for (e = first; e < first+count; ++e) {
        srand((unsigned int)(5003UL+(unsigned long)e*101UL));
        aiRng = 900001UL+(unsigned long)e*7919UL;
        startGame(); arcadeAiControl = 0;
        for (step = 0; state == PLAYING && step < 3000; step += 6) {
            action = mode == 0 ? fastAction() : (mode == 1 ? 1 :
                (mode == 2 ? (int)((aiRandom()>>8)%10UL) : chooseAction(observeState(),0.0f)));
            applyAction(action);
            for (i = 0; i < 6 && state == PLAYING; ++i) updateGame(.02f);
        }
        seconds += playSeconds; points += score; rocks += kills; shots += shotsFired;
        dead += lives == 0;
    }
    printf("QUALITY n=%d seconds=%.4f points=%.4f rocks=%.4f shots=%.4f death=%.4f\n",
        count,seconds/count,points/count,rocks/count,shots/count,dead/count);
    return 0;
}
