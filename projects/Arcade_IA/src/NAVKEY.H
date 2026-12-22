#ifndef NAVKEY_H
#define NAVKEY_H

/* NAVNN08/version 10: 21 entradas continuas y cinco ventajas por tecla.
   Q(s,teclas)=(V(s)+media(signo(tecla)*A_tecla(s)))/2. El escalar V es
   interno: permite aprender costes comunes sin inventar una sexta tecla.
   Maximizar Q equivale a pulsar cada salida > 0, sin competir entre teclas. */
static float far keyActivation[NN_MAX_LAYERS][KEY_MAX_INPUTS];
#ifdef NAVIA_LEGACY
/* Solo el aprendiz DOS usa estos gradientes. ARCADE hace inferencia y no
   debe reservar otros dos buffers al ampliar las entradas a 51. */
static float far keyScratch[NN_MAX_LAYERS][KEY_MAX_INPUTS];
static float far keyDelta[NN_MAX_LAYERS][KEY_MAX_INPUTS];
#endif
static float keyValue, keyBefore, keyTarget, keyBootstrapValue;

struct KeyExperience {
    float input[KEY_INPUTS], future[KEY_INPUTS], reward;
    unsigned int mask, terminal;
};

static void keyObserve(float *input) {
    int i, kind, count = policyRayCount(), base = 2*count;
    Body *ship = &bodies[0];
    if (aiFlightSensors) { flightObserve(input); return; }
    if (aiSectorSensors && !aiLateralSensors) { prepareSectorGeometry(); sectorGeometryReady = 1; }
    for (i = 0; i < count; ++i) {
        rayDistance[i] = castRay(i); kind = rayKind[i];
        input[2*i] = clamp(1.0f-2.0f*rayDistance[i]/180.0f,-1.0f,1.0f);
        /* Libre=-1, amarillo=-1/3, rojo=+1/3, indestructible=+1. */
        input[2*i+1] = aiSectorSensors ? (kind < 0 ? -1.0f : (kind == ROCK_GREEN ? -0.5f :
            (kind == ROCK_RED ? 0.0f : (kind == AI_LIFE_KIND ? 1.0f : 0.5f)))) :
            (kind < 0 ? -1.0f : (kind == ROCK_GREEN ? -1.0f/3.0f : (kind == ROCK_RED ? 1.0f/3.0f : 1.0f)));
    }
    sectorGeometryReady = 0; /* La siguiente observacion puede tener cuerpos distintos. */
    input[base] = clamp(-ship->position.x/SHIP_X_LIMIT,-1.0f,1.0f); /* Pared izquierda. */
    input[base+1] = -input[base];
    input[base+2] = clamp(2.0f*(ship->position.z-SHIP_Z_MIN)/(SHIP_Z_MAX-SHIP_Z_MIN)-1.0f,-1.0f,1.0f);
    input[base+3] = -input[base+2];
    input[base+4] = clamp(2.0f*ammunition/AMMO_CAPACITY-1.0f,-1.0f,1.0f);
}

static float keyForward(const float far *weights, const float *input,
    float (far *activation)[KEY_MAX_INPUTS]) {
    int l, n, i, base; float sum;
    _fmemcpy(activation[0],input,nnSizes[0]*sizeof(float));
    for (l = 1; l <= nnHidden+1; ++l) for (n = 0; n < nnSizes[l]; ++n) {
        base = nnOffsets[l]+n*(nnSizes[l-1]+1);
        sum = weights[base+nnSizes[l-1]];
        for (i = 0; i < nnSizes[l-1]; ++i) sum += weights[base+i]*activation[l-1][i];
        activation[l][n] = nnNormalize(sum);
    }
    base = nnParameters-nnWidth-1; sum = weights[base+nnWidth];
    for (i = 0; i < nnWidth; ++i) sum += weights[base+i]*activation[nnHidden][i];
    return nnNormalize(sum);
}

#ifdef NAVIA_LEGACY
/* El valor TD se usa solo al aprender; ARCADE selecciona teclas por inferencia. */
static float keyQ(float value, float (far *activation)[KEY_MAX_INPUTS], unsigned int mask) {
    int i; float sum = 0.0f;
    for (i = 0; i < POLICY_OUTPUTS; ++i)
        sum += (mask & (1U<<i) ? 1.0f : -1.0f)*activation[nnHidden+1][i];
    return clamp((value+sum/POLICY_OUTPUTS)*0.5f,-1.0f,1.0f);
}

#endif

static unsigned int keyMask(float (far *activation)[KEY_MAX_INPUTS]) {
    unsigned int mask = 0; int i;
    for (i = 0; i < POLICY_OUTPUTS; ++i) if (activation[nnHidden+1][i] > 0.0f) mask |= 1U<<i;
    if (aiLateralSensors) {
        mask &= 26;
        if ((mask & 10) == 10) mask &= 16; /* Opuestas equivalen a reposo. */
    }
    return mask;
}

static int keyAction(float epsilon) {
    keyValue = keyForward(nnWeights,keyInput,keyActivation);
    if ((aiRandom()>>8)%10000UL < (unsigned long)(epsilon*10000.0f)) {
        if (aiLateralSensors) {
            static const unsigned int legal[6] = {0,2,8,16,18,24};
            return legal[(aiRandom()>>8)%6UL];
        }
        return (int)((aiRandom()>>8)&31UL);
    }
    return keyMask(keyActivation);
}

#ifdef NAVIA_LEGACY
static void newKeyLearning(int hidden, int width, int sectors = 0) {
    int l, n, i, base;
    aiNeural = aiKeyMode = nnBounded = aiShortSensors = 1;
    aiSectorSensors = sectors; aiHullSensors = aiLateralSensors = aiFlightSensors = aiProximitySensors = 0; /* El entrenador DOS mantiene L/K. */
    networkShape(hidden,width); memset(&learning,0,sizeof(learning));
    strcpy(learning.magic,sectors ? "NAVNN09" : "NAVNN08"); learning.version = sectors ? 11UL : 10UL;
    learning.states = KEY_INPUTS; learning.actions = KEY_OUTPUTS; learning.rng = aiRng;
    nnUpdates = 0UL;
    for (i = 0; i < nnParameters; ++i) nnWeights[i] = 0.0f;
    for (l = 1; l <= hidden; ++l) for (n = 0; n < nnSizes[l]; ++n) {
        base = nnOffsets[l]+n*(nnSizes[l-1]+1);
        for (i = 0; i < nnSizes[l-1]; ++i) nnWeights[base+i] =
            ((float)((aiRandom()>>8)%20001UL)/10000.0f-1.0f)*(float)sqrt(3.0f/nnSizes[l-1]);
        nnWeights[base+nnSizes[l-1]] = 0.01f;
    }
    _fmemcpy(nnTarget,nnWeights,nnParameters*sizeof(float));
    _fmemcpy(nnPrevious,nnWeights,nnParameters*sizeof(float));
}

#endif

static int readKeyNetwork(const char *path) {
    NeuralHeader header; FILE *file = fopen(path,"rb");
    int i, ok; float value;
    if (!file) return 0;
    ok = fread(&header,sizeof(header),1,file) == 1;
    if (!ok || !((!memcmp(header.progress.magic,"NAVNN08",8) && header.progress.version == 10UL) ||
        (!memcmp(header.progress.magic,"NAVNN09",8) && header.progress.version == 11UL) ||
        (!memcmp(header.progress.magic,"NAVNN10",8) && header.progress.version == 12UL) ||
        (!memcmp(header.progress.magic,"NAVNN11",8) && header.progress.version == 13UL) ||
        (!memcmp(header.progress.magic,"NAVNN12",8) && header.progress.version == 14UL) ||
        (!memcmp(header.progress.magic,"NAVNN13",8) && header.progress.version == 15UL)) ||
        header.progress.states != (header.progress.version == 15UL ? PROXIMITY_INPUTS : header.progress.version == 14UL ? FLIGHT_INPUTS : header.progress.version == 13UL ? LATERAL_INPUTS : header.progress.version == 12UL ? HULL_INPUTS : KEY_INPUTS) || header.progress.actions != (header.progress.version >= 14UL ? 6 : KEY_OUTPUTS) ||
        header.hidden < 1 || header.hidden > 3 || header.width < 4 || header.width > 16) { fclose(file); return 0; }
#ifdef NAVIA_LEGACY
    if (header.progress.version >= 12UL) { fclose(file); return 0; }
#endif
    aiNeural = aiKeyMode = nnBounded = aiShortSensors = 1;
    aiSectorSensors = header.progress.version >= 11UL; aiHullSensors = header.progress.version == 12UL;
    aiLateralSensors = header.progress.version == 13UL; aiFlightSensors = header.progress.version >= 14UL; aiProximitySensors = header.progress.version == 15UL;
    networkShape(header.hidden,header.width);
    if (header.parameters != nnParameters) { fclose(file); return 0; }
    for (i = 0; ok && i < nnParameters; ++i) {
        ok = fread(&value,sizeof(value),1,file) == 1 && value >= -1.0f && value <= 1.0f;
        if (ok) nnWeights[i] = value;
    }
    ok = ok && fgetc(file) == EOF && !ferror(file); fclose(file);
    if (!ok || header.progress.checksum != networkChecksum(header)) return 0;
    learning = header.progress; aiRng = learning.rng; nnUpdates = 0UL;
    _fmemcpy(nnTarget,nnWeights,nnParameters*sizeof(float));
    _fmemcpy(nnPrevious,nnWeights,nnParameters*sizeof(float)); return 1;
}

#ifdef NAVIA_LEGACY
/* Backpropagacion conjunta de las cinco teclas y el valor interno. No ajustar
   una tecla como si fuese la unica accion: todas contribuyen al mismo TD. */
static void keyFit(const float *input, unsigned int mask, float reward, const float *future, int terminal) {
    int l, n, i, base, last = nnHidden+1, valueBase = nnParameters-nnWidth-1;
    unsigned int nextMask;
    float value, desired, difference, valueDelta, sum, gradient, change, before;
    keyForward(nnWeights,future,keyScratch); nextMask = keyMask(keyScratch);
    value = keyForward(nnTarget,future,keyScratch);
    keyBootstrapValue = keyQ(value,keyScratch,nextMask);
    desired = nnNormalize(reward/NN_VALUE_SCALE+(terminal ? 0.0f : 0.995f*nnRestore(keyBootstrapValue)));
    value = keyForward(nnWeights,input,keyActivation);
    keyBefore = keyQ(value,keyActivation,mask); keyTarget = desired;
    difference = clamp(keyBefore-desired,-1.0f,1.0f);
    valueDelta = difference*0.5f*nnDerivative(value);
    _fmemset(keyDelta,0,sizeof(keyDelta)); nnLastMaxChange = 0.0f;
    for (i = 0; i < POLICY_OUTPUTS; ++i) keyDelta[last][i] = difference*(mask & (1U<<i) ? 0.1f : -0.1f)*nnDerivative(keyActivation[last][i]);
    for (l = last-1; l >= 1; --l) for (n = 0; n < nnSizes[l]; ++n) {
        sum = l == nnHidden ? nnWeights[valueBase+n]*valueDelta : 0.0f;
        for (i = 0; i < nnSizes[l+1]; ++i) sum += nnWeights[nnOffsets[l+1]+i*(nnSizes[l]+1)+n]*keyDelta[l+1][i];
        keyDelta[l][n] = clamp(sum,-1.0f,1.0f)*nnDerivative(keyActivation[l][n]);
    }
    for (l = 1; l <= last; ++l) for (n = 0; n < nnSizes[l]; ++n) {
        base = nnOffsets[l]+n*(nnSizes[l-1]+1);
        for (i = 0; i <= nnSizes[l-1]; ++i) {
            gradient = keyDelta[l][n]*(i == nnSizes[l-1] ? 1.0f : keyActivation[l-1][i]);
            before = nnWeights[base+i];
            nnWeights[base+i] = clamp(before-0.002f*clamp(gradient,-1.0f,1.0f),-1.0f,1.0f);
            change = (float)fabs(nnWeights[base+i]-before); if (change > nnLastMaxChange) nnLastMaxChange = change;
        }
    }
    for (i = 0; i <= nnWidth; ++i) nnWeights[valueBase+i] = clamp(nnWeights[valueBase+i]-
        0.002f*valueDelta*(i == nnWidth ? 1.0f : keyActivation[nnHidden][i]),-1.0f,1.0f);
    if (++nnUpdates%1000UL == 0UL) _fmemcpy(nnTarget,nnWeights,nnParameters*sizeof(float));
    /* El panel recalcula el valor posterior solo cuando toca dibujar. */
}
#endif
#endif
