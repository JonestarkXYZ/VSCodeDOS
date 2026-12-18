#ifndef NAVFAST_H
#define NAVFAST_H
/* NAVNN07: rayos de 180; NAVNN05/03 conservan 360, sin entrenamiento ni graficos. El formato anterior sigue
   en NAVNET.H. El orden de entradas se contrasta con tools/ai/environment.py. */
#define NF_INPUTS 32
#define NF_MAX_PARAMS 1242
struct FastHeader {
    char magic[8];
    unsigned long version, inputs, actions, episodes, decisions, updates, best, checksum;
    unsigned int hidden, width, parameters, margin;
};
static float far nfWeights[NF_MAX_PARAMS];
static float nfInput[32], nfA[32], nfB[32];
static FastHeader nfHeader;
static int nfReady, nfLast, nfRequested = 5;

static int fastSelected() {
    FILE *file = fopen("A:\\config\\NAVIA.CFG","r");
    int version = 0;
    if (file) { fscanf(file,"%d",&version); fclose(file); }
    nfRequested = version == 9 ? 9 : (version == 7 ? 7 : 5);
    return version == 5 || version == 7 || version == 9;
}

static int loadFastModel() {
    FILE *file;
    FastHeader header;
    unsigned long hash;
    unsigned int i, count;
    float value;
    char path[48];
    nfReady = 0; nfLast = 0;
    fastSelected(); sprintf(path,"A:\\logs\\ai\\NAVIA%d.Q",nfRequested);
    file = fopen(path,"rb");
    if (!file) return 0;
    if (fread(&header,sizeof(header),1,file) != 1 ||
        !((!memcmp(header.magic,"NAVNN03",8) && header.version == 5UL) ||
          (!memcmp(header.magic,"NAVNN05",8) && header.version == 7UL) ||
          (!memcmp(header.magic,"NAVNN07",8) && header.version == 9UL)) ||
        header.version != (unsigned long)nfRequested || header.inputs != 32UL || header.actions != 10UL ||
        header.hidden < 1 || header.hidden > 3 || header.width < 4 || header.width > 16 || header.margin > 1000) {
        fclose(file); return 0;
    }
    count = 33*header.width+(header.hidden-1)*(header.width+1)*header.width+(header.width+1)*10;
    if (count != header.parameters || count > NF_MAX_PARAMS) { fclose(file); return 0; }
    hash = header.checksum; header.checksum = 0UL;
    nfHeader = header;
    header.checksum = hash;
    hash = hashBytes(2166136261UL,&nfHeader,sizeof(nfHeader));
    for (i = 0; i < count; ++i) {
        if (fread(&value,sizeof(value),1,file) != 1 ||
            !(value >= (header.version != 5UL ? -1.0f : -8.0f) && value <= (header.version != 5UL ? 1.0f : 8.0f))) {
            fclose(file); return 0;
        }
        nfWeights[i] = value; hash = hashBytes(hash,&value,sizeof(value));
    }
    i = fgetc(file) == EOF && !ferror(file); fclose(file);
    if (!i || hash != header.checksum) return 0;
    nfHeader = header; aiShortSensors = header.version == 9UL; nfReady = 1; return 1;
}

static void fastInputs() {
    int i, k, target, armored;
    float dx, dy, dz, along, d2, radius, half, entry, nearest, dirX, dirZ, closest;
    int kind;
    float range = nfHeader.version == 9UL ? 180.0f : 360.0f;
    Body *ship = &bodies[0], *rock;
    memset(nfInput,0,sizeof(nfInput));
    for (k = 0; k < 8; ++k) {
        /* Los rayos nuevos siempre son radiales, independientemente de aiNeural. */
        static const float rx[8] = {-.422618f,0.0f,.422618f,-.866025f,.866025f,-.866025f,.866025f,0.0f};
        static const float rz[8] = {.906308f,1.0f,.906308f,.5f,.5f,-.5f,-.5f,-1.0f};
        dirX = rx[k]; dirZ = rz[k]; nearest = range; kind = -1;
        for (i = FIRST_ROCK; i < BODY_COUNT; ++i) {
            rock = &bodies[i]; if (!rock->active) continue;
            dx = rock->position.x-ship->position.x; dy = rock->position.y-ship->position.y;
            dz = rock->position.z-ship->position.z; along = dx*dirX+dz*dirZ;
            d2 = dx*dx+dy*dy+dz*dz-along*along; radius = rock->radius+ship->radius;
            if (d2 > radius*radius) continue;
            half = (float)sqrt(clamp(radius*radius-d2,0.0f,1000000.0f));
            if (along+half < 0.0f) continue;
            entry = along-half; if (entry < 0.0f) entry = 0.0f;
            if (entry < nearest) { nearest = entry; kind = rock->rockKind; }
        }
        nfInput[k] = nearest/range;
        if (k == 1 && kind >= 0 && kind <= 2) nfInput[8+kind] = 1.0f;
    }
    nfInput[11] = ship->position.x/108.0f;
    nfInput[12] = (ship->position.z+20.0f)/120.0f;
    nfInput[13] = ammunition/3.0f;
    nfInput[14] = ammunition ? 0.0f : clamp((10.0f-emptyAmmoSeconds)/10.0f,0.0f,1.0f);
    nfInput[15] = fireWait/.18f; nfInput[16] = lives/3.0f;
    nfInput[17] = invulnerable/1.4f;
    nfInput[18] = (95.0f+clamp((float)score*.015f,0.0f,65.0f))/160.0f;
    for (armored = 0; armored < 2; ++armored) {
        target = -1; closest = 650.0f;
        for (i = FIRST_ROCK; i < BODY_COUNT; ++i) {
            rock = &bodies[i]; dz = rock->position.z-ship->position.z;
            if (rock->active && (rock->rockKind == ROCK_ARMORED) == armored && dz > 19.0f && dz < closest) {
                target = i; closest = dz;
            }
        }
        if (target >= 0) {
            k = armored ? 29 : 19; rock = &bodies[target];
            nfInput[k] = clamp((rock->position.x-ship->position.x)/216.0f,-1.0f,1.0f);
            nfInput[k+1] = closest/650.0f;
            if (armored) nfInput[31] = 1.0f;
            else { nfInput[21] = rock->rockKind == ROCK_GREEN; nfInput[22] = 1.0f; }
        }
    }
    nfInput[23+nfLast/2] = 1.0f; nfInput[28] = nfLast%2;
    if (nfHeader.version != 5UL)
        for (i = 0; i < NF_INPUTS; ++i) nfInput[i] = clamp(nfInput[i],-1.0f,1.0f);
}

static int fastAction() {
    int layer, n, i, size = 32, next, offset = 0, best = 0;
    float sum;
    fastInputs(); memcpy(nfA,nfInput,sizeof(nfInput));
    for (layer = 0; layer <= nfHeader.hidden; ++layer) {
        next = layer < nfHeader.hidden ? nfHeader.width : 10;
        for (n = 0; n < next; ++n) {
            sum = nfWeights[offset+size];
            for (i = 0; i < size; ++i) sum += nfWeights[offset+i]*nfA[i];
            nfB[n] = nfHeader.version != 5UL ? nnNormalize(sum) :
                (layer < nfHeader.hidden && sum < 0.0f ? .01f*sum : sum);
            offset += size+1;
        }
        memcpy(nfA,nfB,next*sizeof(float)); size = next;
    }
    for (i = 1; i < 10; ++i) if (nfA[i] > nfA[best]) best = i;
    if (nfA[best]-nfA[nfLast] <= nfHeader.margin/1000.0f) best = nfLast;
    nfLast = best; return best;
}
#endif
