#ifndef NAVCAT_H
#define NAVCAT_H

/* Catalogo DOS 8.3: cuatro filas en memoria, aunque haya muchas tandas.
   Incluir despues de NAVPOL.H y de arcadeAiNotice. No entrena ni escribe NET.CFG. */
#define CATALOG_PAGE_SIZE 4
struct CatalogRow { char name[13], label[40]; };
static CatalogRow catalogRows[CATALOG_PAGE_SIZE];
static int catalogPage, catalogCount, catalogTotal;
/* Validar antes de reemplazar la politica activa, tambien ante archivos truncados. */
static float far catalogWeights[NN_WEIGHT_CAPACITY];
static const char catalogIndex[] = "A:\\logs\\ai\\MODELS.IDX";
static const char catalogChoice[] = "A:\\logs\\ai\\PLAY.CFG";

static int catalogNameValid(const char *name) {
    int i, length = strlen(name);
    if (length < 3 || length > 10 || strcmp(name+length-2,".Q")) return 0;
    for (i = 0; i < length-2; ++i)
        if (!((name[i] >= 'A' && name[i] <= 'Z') ||
              (name[i] >= '0' && name[i] <= '9') || name[i] == '_')) return 0;
    return length-2 <= 8;
}

static int readCatalogRow(FILE *file, CatalogRow *row) {
    char line[96], *split;
    int i, length, ch;
    while (fgets(line,sizeof(line),file)) {
        length = strlen(line);
        if (length && line[length-1] != '\n' && !feof(file)) {
            while ((ch = fgetc(file)) != EOF && ch != '\n') { }
            continue;
        }
        split = strchr(line,'|'); if (!split) continue;
        *split++ = 0;
        if (!catalogNameValid(line)) continue;
        strcpy(row->name,line);
        for (i = 0; i < 29 && split[i] >= 32 && split[i] <= 126; ++i) row->label[i] = split[i];
        row->label[i] = 0;
        if (i) return 1;
    }
    return 0;
}

static void readCatalogPage(int page) {
    FILE *file;
    CatalogRow row;
    int index = 0, offset;
    catalogPage = page < 0 ? 0 : page;
    catalogCount = catalogTotal = 0; offset = catalogPage*CATALOG_PAGE_SIZE;
    file = fopen(catalogIndex,"r"); if (!file) return;
    while (index < 512 && readCatalogRow(file,&row)) {
        if (index >= offset && catalogCount < CATALOG_PAGE_SIZE) catalogRows[catalogCount++] = row;
        ++index;
    }
    fclose(file); catalogTotal = index;
    if (!catalogCount && catalogPage) readCatalogPage(index ? (index-1)/CATALOG_PAGE_SIZE : 0);
}

static int loadCatalogNetwork(const char *name, const char *label) {
    char path[64];
    NeuralHeader header, checked;
    FILE *file;
    unsigned int expected;
    unsigned long hash;
    int i, ok;
    float value;
    if (!catalogNameValid(name)) return 0;
    sprintf(path,"A:\\logs\\ai\\MODELS\\%s",name);
    file = fopen(path,"rb"); if (!file) return 0;
    ok = fread(&header,sizeof(header),1,file) == 1;
    if (!ok || !((!memcmp(header.progress.magic,"NAVNN09",8) && header.progress.version == 11UL) ||
        (!memcmp(header.progress.magic,"NAVNN10",8) && header.progress.version == 12UL) ||
        (!memcmp(header.progress.magic,"NAVNN11",8) && header.progress.version == 13UL) ||
        (!memcmp(header.progress.magic,"NAVNN12",8) && header.progress.version == 14UL) ||
        (!memcmp(header.progress.magic,"NAVNN13",8) && header.progress.version == 15UL)) ||
        header.progress.states != (header.progress.version == 15UL ? PROXIMITY_INPUTS : header.progress.version == 14UL ? FLIGHT_INPUTS : header.progress.version == 13UL ? LATERAL_INPUTS : header.progress.version == 12UL ? HULL_INPUTS : KEY_INPUTS) || header.progress.actions != (header.progress.version >= 14UL ? 6 : KEY_OUTPUTS) ||
        header.hidden < 1 || header.hidden > 3 || header.width < 4 || header.width > 16) {
        fclose(file); return 0;
    }
#ifdef NAVIA_LEGACY
    if (header.progress.version >= 12UL) { fclose(file); return 0; }
#endif
    expected = (header.progress.states+1)*header.width+(header.hidden-1)*(header.width+1)*header.width+
               (header.width+1)*(header.progress.actions+1);
    if (header.parameters != expected || expected > NN_WEIGHT_CAPACITY) { fclose(file); return 0; }
    checked = header; checked.progress.checksum = 0UL;
    hash = hashBytes(2166136261UL,&checked,sizeof(checked));
    for (i = 0; ok && i < expected; ++i) {
        ok = fread(&value,sizeof(value),1,file) == 1 && value >= -1.0f && value <= 1.0f;
        if (ok) { catalogWeights[i] = value; hash = hashBytes(hash,&value,sizeof(value)); }
    }
    ok = ok && fgetc(file) == EOF && !ferror(file);
    if (fclose(file) != 0) ok = 0;
    if (!ok || hash != header.progress.checksum) return 0;
    if (settingsReturn == PAUSED && ((header.progress.version >= 14UL) != arcadeSpaceFlight)) {
        return 0; /* Cambiar las reglas requiere empezar una partida nueva. */
    }
    /* La carga fallida conserva intactos pesos, arquitectura y controles anteriores. */
    aiNeural = aiKeyMode = nnBounded = aiShortSensors = aiSectorSensors = 1;
    aiHullSensors = header.progress.version == 12UL;
    aiLateralSensors = header.progress.version == 13UL; aiFlightSensors = header.progress.version >= 14UL; aiProximitySensors = header.progress.version == 15UL;
    networkShape(header.hidden,header.width);
    _fmemcpy(nnWeights,catalogWeights,expected*sizeof(float));
    _fmemcpy(nnTarget,catalogWeights,expected*sizeof(float));
    _fmemcpy(nnPrevious,catalogWeights,expected*sizeof(float));
    learning = header.progress; aiRng = learning.rng; nnUpdates = 0UL;
#ifndef NAVIA_LEGACY
    nfReady = 0;
#endif
    arcadeAiReady = 1; arcadeAiRemaining = 0; memset(held,0,sizeof(held));
    sprintf(arcadeAiNotice,"%.35s",label);
    return 1;
}

static int saveCatalogChoice(const CatalogRow *row) {
    const char *temporary = "A:\\logs\\ai\\PLAY.TMP", *backup = "A:\\logs\\ai\\PLAY.BAK";
    FILE *file = fopen(temporary,"w");
    int ok, existed = access(catalogChoice,0) == 0;
    if (!file) return 0;
    ok = fprintf(file,"%s\n",row->name) > 0;
    if (fclose(file) != 0) ok = 0;
    if (!ok) return 0;
    if (existed) {
        remove(backup);
        if (rename(catalogChoice,backup) != 0) return 0;
    }
    if (rename(temporary,catalogChoice) == 0) return 1;
    if (existed) rename(backup,catalogChoice);
    return 0;
}

static int loadCatalogChoice() {
    FILE *file = fopen(catalogChoice,"r");
    CatalogRow row;
    char name[16], label[40] = "FECHA NO DISPONIBLE";
    int ok;
    /* Recuperar la eleccion anterior si el cierre interrumpio el rename de PLAY. */
    if (!file) file = fopen("A:\\logs\\ai\\PLAY.BAK","r");
    if (!file) return 0;
    ok = fgets(name,sizeof(name),file) != NULL; fclose(file);
    if (!ok) return 0;
    name[strcspn(name,"\r\n")] = 0;
    if (!catalogNameValid(name)) return 0;
    /* LATEST puede cambiar de fecha entre sesiones: consultar su etiqueta actual. */
    file = fopen(catalogIndex,"r");
    if (file) {
        while (readCatalogRow(file,&row)) if (!strcmp(row.name,name)) { strcpy(label,row.label); break; }
        fclose(file);
    }
    return loadCatalogNetwork(name,label);
}
#endif
