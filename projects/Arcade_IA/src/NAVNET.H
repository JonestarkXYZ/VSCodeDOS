#ifndef NAVNET_H
#define NAVNET_H

/* Red Q compacta: softsign [-1,1]; lectura compatible del formato lineal antiguo.
   Incluir tras LearningHeader, aiRandom y hashBytes. No depende de BGI. */
#define NN_INPUTS 16
#define NN_MAX_HIDDEN 3
#define NN_MAX_WIDTH 16
#define NN_MAX_LAYERS 5
#define NN_MAX_PARAMS 986
#ifdef NAVIA_LEGACY
#define NN_WEIGHT_CAPACITY 1062
#else
#define NN_WEIGHT_CAPACITY 1495
#endif
static const float nnRate = 0.0005f, nnLeak = 0.01f;
struct NeuralHeader { LearningHeader progress; unsigned int hidden, width, parameters; };
static int nnHidden = 2, nnWidth = 12, nnSizes[NN_MAX_LAYERS], nnOffsets[NN_MAX_LAYERS];
static int nnBounded = 1;
#define NN_VALUE_SCALE 8.0f
static unsigned int nnParameters;
/* Fuera de DGROUP para dejar heap cercano disponible al controlador BGI. */
static float far nnWeights[NN_WEIGHT_CAPACITY], nnTarget[NN_WEIGHT_CAPACITY];
static float far nnPrevious[NN_WEIGHT_CAPACITY];
/* El modal BGI necesita heap near para guardar antes de lanzar experiencias. */
static float far nnActivation[NN_MAX_LAYERS][NN_MAX_WIDTH];
/* Buffers de aprendizaje fuera del heap cercano requerido por BGI. */
#ifdef NAVIA_LEGACY
static float far nnScratch[NN_MAX_LAYERS][NN_MAX_WIDTH], nnDelta[NN_MAX_LAYERS][NN_MAX_WIDTH];
#endif
static float nnLastMaxChange;
static unsigned long nnUpdates;
static char netPath[64], netBackup[64], netTemp[64], netBad[64], netLog[64];
static const char netSelection[] = "A:\\logs\\ai\\NET.CFG";

/* Normalizar despues de sumar todos los terminos evita depender de su orden. */
static float nnNormalize(float value) { return value/(1.0f+(float)fabs(value)); }
static float nnRestore(float value) {
    return value/clamp(1.0f-(float)fabs(value),0.000001f,1.0f);
}
static float nnDerivative(float activation) {
    float value = 1.0f-(float)fabs(activation);
    return value*value;
}

static int networkShape(int hidden, int width) {
    int l;
    if (hidden < 1 || hidden > NN_MAX_HIDDEN || width < 4 || width > NN_MAX_WIDTH) return 0;
    nnHidden = hidden; nnWidth = width; nnParameters = 0;
    nnSizes[0] = aiKeyMode ? (aiProximitySensors ? PROXIMITY_INPUTS : aiFlightSensors ? FLIGHT_INPUTS : aiLateralSensors ? LATERAL_INPUTS : aiHullSensors ? HULL_INPUTS : KEY_INPUTS) : NN_INPUTS;
    for (l = 1; l <= hidden+1; ++l) {
        nnSizes[l] = l <= hidden ? width : (aiKeyMode ? POLICY_OUTPUTS : AI_ACTIONS);
        nnOffsets[l] = nnParameters;
        nnParameters += (nnSizes[l-1]+1)*nnSizes[l];
    }
    if (aiKeyMode) nnParameters += width+1; /* Valor de estado interno; no es otra tecla. */
    char prefix = aiKeyMode ? (aiProximitySensors ? 'R' : aiFlightSensors ? 'P' : aiLateralSensors ? 'N' : aiHullSensors ? 'M' : (aiSectorSensors ? 'L' : 'K')) : (aiShortSensors ? 'C' : (nnBounded ? 'B' : 'S'));
    sprintf(netPath,"A:\\logs\\ai\\%c%d%02d.Q",prefix,hidden,width);
    sprintf(netBackup,"A:\\logs\\ai\\%c%d%02d.BAK",prefix,hidden,width);
    sprintf(netTemp,"A:\\logs\\ai\\%c%d%02d.TMP",prefix,hidden,width);
    sprintf(netBad,"A:\\logs\\ai\\%c%d%02d.BAD",prefix,hidden,width);
    sprintf(netLog,"A:\\logs\\ai\\%c%d%02d.LOG",prefix,hidden,width);
    return nnParameters <= (aiKeyMode ? NN_WEIGHT_CAPACITY : NN_MAX_PARAMS);
}

/* Versiones 4/6/8: ocho rayos radiales, tipos, bordes y municion; v8 limita a 180.
   El estado completo viaja tambien en las experiencias de actores remotos. */
static void networkInputs(int observation, float far *input) {
    int i, ammo, zEdge, xEdge, center, mask;
    for (i = 0; i < NN_INPUTS; ++i) input[i] = 0.0f;
    ammo = observation%3; observation /= 3;
    zEdge = observation%3; observation /= 3;
    xEdge = observation%3; observation /= 3;
    center = observation%4; mask = observation/4;
    for (i = 0; i < AI_RAYS; ++i) input[i] = (mask & (1 << i)) != 0;
    if (center) input[7+center] = 1.0f;
    input[11] = xEdge == 1; input[12] = xEdge == 2;
    input[13] = zEdge == 1; input[14] = zEdge == 2;
    input[15] = (float)ammo/2.0f;
}

static void networkForward(const float far *weights, int observation,
                           float (far *activation)[NN_MAX_WIDTH]) {
    int l, n, i, base;
    float sum;
    networkInputs(observation,activation[0]);
    for (l = 1; l <= nnHidden+1; ++l) {
        for (n = 0; n < nnSizes[l]; ++n) {
            base = nnOffsets[l]+n*(nnSizes[l-1]+1);
            sum = weights[base+nnSizes[l-1]];
            for (i = 0; i < nnSizes[l-1]; ++i) sum += weights[base+i]*activation[l-1][i];
            activation[l][n] = nnBounded ? nnNormalize(sum) :
                (l <= nnHidden && sum < 0.0f ? nnLeak*sum : sum);
        }
    }
}

#ifdef NAVIA_LEGACY
/* ARCADE no aprende: conservar inicializacion y backprop solo en NAVIA DOS. */
static void newNetworkLearning(int hidden, int width) {
    int l, n, i, base;
    float scale;
    aiKeyMode = aiSectorSensors = aiHullSensors = aiLateralSensors = aiFlightSensors = aiProximitySensors = 0; nnBounded = 1; aiShortSensors = 1; networkShape(hidden,width); memset(&learning,0,sizeof(learning));
    strcpy(learning.magic,"NAVNN06"); learning.version = 8UL;
    learning.states = AI_NEURAL_STATES; learning.actions = AI_ACTIONS;
    learning.rng = aiRng; aiNeural = 1; nnUpdates = 0UL;
    for (l = 1; l <= hidden+1; ++l) {
        scale = (float)sqrt(6.0f/nnSizes[l-1]);
        for (n = 0; n < nnSizes[l]; ++n) {
            base = nnOffsets[l]+n*(nnSizes[l-1]+1);
            for (i = 0; i < nnSizes[l-1]; ++i)
                nnWeights[base+i] = l <= hidden ?
                    ((float)((aiRandom()>>8)%20001UL)/10000.0f-1.0f)*scale : 0.0f;
            nnWeights[base+nnSizes[l-1]] = l <= hidden ? 0.01f : 0.0f;
            for (i = 0; i <= nnSizes[l-1]; ++i)
                nnWeights[base+i] = clamp(nnWeights[base+i],-1.0f,1.0f);
        }
    }
    _fmemcpy(nnTarget,nnWeights,nnParameters*sizeof(float));
    _fmemcpy(nnPrevious,nnWeights,nnParameters*sizeof(float));
}

/* Gradiente de perdida Huber sobre una salida. Calcular todas las deltas
   ANTES de modificar pesos. Acotar gradientes/pesos evita desbordes de float. */
static void networkFit(int observation, int action, float target) {
    int l, n, i, k, base, last = nnHidden+1;
    float sum, gradient, change, before;
    networkForward(nnWeights,observation,nnActivation);
    _fmemset(nnDelta,0,sizeof(nnDelta)); nnLastMaxChange = 0.0f;
    nnDelta[last][action] = clamp(nnActivation[last][action]-target,-1.0f,1.0f);
    if (nnBounded) nnDelta[last][action] *= nnDerivative(nnActivation[last][action]);
    for (l = last-1; l >= 1; --l) {
        for (n = 0; n < nnSizes[l]; ++n) {
            sum = 0.0f;
            for (k = 0; k < nnSizes[l+1]; ++k)
                sum += nnWeights[nnOffsets[l+1]+k*(nnSizes[l]+1)+n]*nnDelta[l+1][k];
            nnDelta[l][n] = clamp(sum,-1.0f,1.0f)*(nnBounded ? nnDerivative(nnActivation[l][n]) :
                (nnActivation[l][n] > 0.0f ? 1.0f : nnLeak));
        }
    }
    for (l = 1; l <= last; ++l) for (n = 0; n < nnSizes[l]; ++n) {
        base = nnOffsets[l]+n*(nnSizes[l-1]+1);
        for (i = 0; i <= nnSizes[l-1]; ++i) {
            gradient = nnDelta[l][n]*(i == nnSizes[l-1] ? 1.0f : nnActivation[l-1][i]);
            change = nnRate*clamp(gradient,nnBounded ? -1.0f : -5.0f,nnBounded ? 1.0f : 5.0f);
            before = nnWeights[base+i];
            nnWeights[base+i] = clamp(before-change,nnBounded ? -1.0f : -8.0f,nnBounded ? 1.0f : 8.0f);
            change = before-nnWeights[base+i];
            if (fabs(change) > nnLastMaxChange) nnLastMaxChange = (float)fabs(change);
        }
    }
    ++nnUpdates;
    if (nnUpdates%1000UL == 0UL) _fmemcpy(nnTarget,nnWeights,nnParameters*sizeof(float));
}

#endif

static unsigned long networkChecksum(NeuralHeader header) {
    unsigned long hash;
    unsigned int i;
    const unsigned char far *bytes = (const unsigned char far *)nnWeights;
    header.progress.checksum = 0UL;
    hash = hashBytes(2166136261UL,&header,sizeof(header));
    for (i = 0; i < header.parameters*sizeof(float); ++i) { hash ^= bytes[i]; hash *= 16777619UL; }
    return hash;
}

static int writeNetwork(FILE *file) {
    NeuralHeader header;
    unsigned int i;
    float value;
    /* Validar antes de escribir: un parametro corrupto no sustituye al modelo. */
    for (i = 0; i < nnParameters; ++i)
        if (!(nnWeights[i] >= (nnBounded ? -1.0f : -8.0f) && nnWeights[i] <= (nnBounded ? 1.0f : 8.0f))) return 0;
    learning.rng = aiRng;
    header.progress = learning; header.hidden = nnHidden; header.width = nnWidth;
    header.parameters = nnParameters;
    header.progress.checksum = networkChecksum(header); learning.checksum = header.progress.checksum;
    if (fwrite(&header,sizeof(header),1,file) != 1) return 0;
    for (i = 0; i < nnParameters; ++i) {
        value = nnWeights[i]; if (fwrite(&value,sizeof(value),1,file) != 1) return 0;
    }
    return 1;
}

static int readNetwork(const char *path, unsigned long expectedVersion = 0UL) {
    NeuralHeader header;
    FILE *file = fopen(path,"rb");
    int i, ok;
    float value;
    if (!file) return 0;
    ok = fread(&header,sizeof(header),1,file) == 1;
    if (!ok || !((!memcmp(header.progress.magic,"NAVNN02",8) && header.progress.version == 4UL) ||
                  (!memcmp(header.progress.magic,"NAVNN04",8) && header.progress.version == 6UL) ||
                  (!memcmp(header.progress.magic,"NAVNN06",8) && header.progress.version == 8UL)) ||
        (expectedVersion && header.progress.version != expectedVersion) ||
        header.progress.states != AI_NEURAL_STATES || header.progress.actions != AI_ACTIONS ||
        header.hidden < 1 || header.hidden > NN_MAX_HIDDEN || header.width < 4 || header.width > NN_MAX_WIDTH) {
        fclose(file); return 0;
    }
    aiKeyMode = aiSectorSensors = aiHullSensors = aiLateralSensors = aiFlightSensors = aiProximitySensors = 0; nnBounded = header.progress.version != 4UL; aiShortSensors = header.progress.version == 8UL;
    networkShape(header.hidden,header.width);
    if (header.parameters != nnParameters) { fclose(file); return 0; }
    for (i = 0; i < nnParameters; ++i) {
        if (fread(&value,sizeof(value),1,file) != 1) { ok = 0; break; }
        nnWeights[i] = value;
    }
    ok = ok && fgetc(file) == EOF && !ferror(file);
    if (fclose(file) != 0) ok = 0;
    if (!ok || header.progress.checksum != networkChecksum(header)) return 0;
    for (i = 0; i < nnParameters; ++i)
        if (!(nnWeights[i] >= (nnBounded ? -1.0f : -8.0f) && nnWeights[i] <= (nnBounded ? 1.0f : 8.0f))) return 0;
    learning = header.progress; aiRng = learning.rng; aiNeural = 1; nnUpdates = 0UL;
    _fmemcpy(nnTarget,nnWeights,nnParameters*sizeof(float));
    _fmemcpy(nnPrevious,nnWeights,nnParameters*sizeof(float)); return 1;
}

#include "NAVKEY.H"

static int readNetworkSelection(int *hidden, int *width) {
    FILE *file = fopen(netSelection,"r");
    unsigned int h, w, version = 4;
    int ok;
    aiKeyMode = aiSectorSensors = aiHullSensors = aiLateralSensors = aiFlightSensors = aiProximitySensors = 0;
    if (!file) return 0;
    ok = fscanf(file,"%u %u %u",&h,&w,&version) >= 2;
    fclose(file);
    if (!ok || h < 1 || h > NN_MAX_HIDDEN || w < 4 || w > NN_MAX_WIDTH || (version != 4 && version != 6 && version != 8 && version != 10 && version != 11 && version != 12 && version != 13 && version != 14 && version != 15)) return 0;
#ifdef NAVIA_LEGACY
    if (version >= 12) return 0; /* M se aprende en Python; no via NAVEXP06 de 21 entradas. */
#endif
    aiKeyMode = version >= 10; aiSectorSensors = version >= 11; aiHullSensors = version == 12; aiLateralSensors = version == 13; aiFlightSensors = version == 14 || version == 15; aiProximitySensors = version == 15;
    nnBounded = version != 4; aiShortSensors = version >= 8;
    *hidden = h; *width = w; return 1;
}

static int writeNetworkSelection() {
    FILE *file = fopen(netSelection,"w");
    int ok;
    if (!file) return 0;
    ok = fprintf(file,"%d %d %d\n",aiNeural ? nnHidden : 0,aiNeural ? nnWidth : 0,aiKeyMode ? (aiProximitySensors ? 15 : aiFlightSensors ? 14 : aiLateralSensors ? 13 : aiHullSensors ? 12 : (aiSectorSensors ? 11 : 10)) : (aiShortSensors ? 8 : (nnBounded ? 6 : 4))) > 0;
    if (fclose(file) != 0) ok = 0;
    return ok;
}

static int loadSelectedNetwork() {
    int h, w;
    unsigned long version;
    if (!readNetworkSelection(&h,&w)) return 0;
    version = aiShortSensors ? 8UL : (nnBounded ? 6UL : 4UL);
    networkShape(h,w);
    if (aiKeyMode) return readKeyNetwork(netPath) || readKeyNetwork(netBackup);
    return readNetwork(netPath,version) || readNetwork(netBackup,version);
}

#endif
