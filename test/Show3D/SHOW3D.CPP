#include <graphics.h>
#include <dos.h>
#include <conio.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <math.h>
#include <time.h>
#include "PPOLY.H"

/* Buffers globales: la pila y los int de Turbo C son pequenos (16 bits). */
#define MAX_VERTICES 768
#define MAX_FACES 1024
#define FACE_POINTS 4
#define PI 3.14159265f
/* Rectangulo del boton, compartido por dibujo y deteccion del clic. */
#define COLOR_LEFT 8
#define COLOR_TOP 36
#define COLOR_RIGHT 207
#define COLOR_BOTTOM 54
/* Solicita al build Windows el puente de rueda para DOSBox clasico. */
#define VSBOX_MOUSE_WHEEL_KEYS 1

/* Cambiar esta ruta para Ctrl+Shift+B; argv[1] permite elegir sin recompilar.
   En DOSBox, C: es la raiz del proyecto. Usar nombres DOS 8.3. */
static const char defaultModelPath[] = "A:\\models\\nave.obj";
/* Vista oblicua comun a cualquier modelo; R recupera estos mismos angulos. */
static const float initialYaw = -0.35f, initialPitch = 1.15f;

struct Vertex { float x, y, z; };
struct Face { int vertex[FACE_POINTS], count, color, randomColor; };
static Vertex vertices[MAX_VERTICES];
static Face faces[MAX_FACES];
static PPPoint projected[MAX_VERTICES];
static float depths[MAX_VERTICES], faceDepth[MAX_FACES];
static int order[MAX_FACES];
static PPScene batch;
static int vertexCount, faceCount, centerX, centerY;
static int mouseReady;
static int wheelSupported, showLines = 1;
static int randomColors, draggingModel;
static float yaw = initialYaw, pitch = initialPitch;
static float zoom = 1.0f;
static char loadError[100];
static char modelInfo[100];
/* Direccion HACIA el sol en el espacio original: izquierda, arriba, delante. */
static const Vertex sunDirection = {-1.0f, 1.0f, 2.0f};

/* Abrir exactamente el modelo elegido, sin buscar un objeto de nombre fijo. */
static int loadModel(const char *path) {
    FILE *file = fopen(path, "r");
    char line[512], *token, *end;
    long index;
    int lineNumber = 0, i, j, ok = 1;
    Vertex *v;
    Face *face;
    vertexCount = faceCount = 0;
    if (!file) {
        strcpy(loadError, "No se pudo abrir el OBJ; use una ruta DOS 8.3.");
        return 0;
    }
    while (ok && fgets(line, sizeof(line), file)) {
        ++lineNumber;
        /* No aceptar una cara truncada al sobrepasar el buffer de linea. */
        if (!strchr(line, '\n') && !feof(file)) { ok = 0; break; }
        token = strtok(line, " \t\r\n");
        if (!token || token[0] == '#') continue;
        if (strcmp(token, "v") == 0) {
            if (vertexCount >= MAX_VERTICES) { ok = 0; break; }
            v = &vertices[vertexCount];
            for (i = 0; i < 3; ++i) {
                token = strtok(NULL, " \t\r\n");
                if (!token) { ok = 0; break; }
                double value = strtod(token, &end);
                if (*end || !(value >= -100000.0 && value <= 100000.0)) {
                    ok = 0;
                    break;
                }
                if (i == 0) v->x = (float)value;
                if (i == 1) v->y = (float)value;
                if (i == 2) v->z = (float)value;
            }
            if (ok) ++vertexCount;
        } else if (strcmp(token, "f") == 0) {
            if (faceCount >= MAX_FACES) { ok = 0; break; }
            face = &faces[faceCount];
            face->count = 0;
            while ((token = strtok(NULL, " \t\r\n")) != NULL) {
                if (token[0] == '#') break;
                if (face->count >= FACE_POINTS) { ok = 0; break; }
                index = strtol(token, &end, 10);
                if (end == token || (*end && *end != '/') || index == 0L ||
                    index > MAX_VERTICES || index < -vertexCount) {
                    ok = 0;
                    break;
                }
                /* Los negativos son relativos a los vertices leidos hasta aqui. */
                face->vertex[face->count++] = (int)(index < 0L ?
                    vertexCount + index : index - 1L);
            }
            if (face->count < 3) ok = 0;
            face->color = BLACK; /* Se ilumina una sola vez tras normalizar. */
            if (ok) ++faceCount;
        }
        /* vt, vn, mtllib y usemtl no son necesarios para el color por cara. */
    }
    if (ferror(file)) ok = 0;
    fclose(file);
    if (!vertexCount || !faceCount) ok = 0;
    for (i = 0; i < faceCount; ++i)
        for (j = 0; j < faces[i].count; ++j)
            if (faces[i].vertex[j] >= vertexCount) ok = 0;
    if (!ok) sprintf(loadError, "OBJ invalido o fuera de limites, cerca de linea %d.", lineNumber);
    return ok;
}

static int normalizeModel() {
    Vertex low = vertices[0], high = vertices[0], middle;
    float radius = 0.0f, distance, scale;
    int i;
    for (i = 1; i < vertexCount; ++i) {
        if (vertices[i].x < low.x) low.x = vertices[i].x;
        if (vertices[i].y < low.y) low.y = vertices[i].y;
        if (vertices[i].z < low.z) low.z = vertices[i].z;
        if (vertices[i].x > high.x) high.x = vertices[i].x;
        if (vertices[i].y > high.y) high.y = vertices[i].y;
        if (vertices[i].z > high.z) high.z = vertices[i].z;
    }
    middle.x = (low.x + high.x) * 0.5f;
    middle.y = (low.y + high.y) * 0.5f;
    middle.z = (low.z + high.z) * 0.5f;
    for (i = 0; i < vertexCount; ++i) {
        vertices[i].x -= middle.x;
        vertices[i].y -= middle.y;
        vertices[i].z -= middle.z;
        distance = vertices[i].x*vertices[i].x + vertices[i].y*vertices[i].y +
                   vertices[i].z*vertices[i].z;
        if (distance > radius) radius = distance;
    }
    if (radius <= 0.0f) return 0;
    scale = 100.0f / (float)sqrt(radius);
    for (i = 0; i < vertexCount; ++i) {
        vertices[i].x *= scale;
        vertices[i].y *= scale;
        vertices[i].z *= scale;
    }
    return 1;
}

static void bakeLighting() {
    /* Colores cromaticos visibles sobre negro; se guardan una vez por cara. */
    static const int palette[] = {BLUE, GREEN, CYAN, RED, MAGENTA, BROWN,
        LIGHTBLUE, LIGHTGREEN, LIGHTCYAN, LIGHTRED, LIGHTMAGENTA, YELLOW};
    int i, j, color;
    Vertex normal, *a, *b;
    for (i = 0; i < faceCount; ++i) {
        normal.x = normal.y = normal.z = 0.0f;
        /* Newell usa toda la cara y conserva el recorrido exterior del OBJ. */
        for (j = 0; j < faces[i].count; ++j) {
            a = &vertices[faces[i].vertex[j]];
            b = &vertices[faces[i].vertex[(j+1) % faces[i].count]];
            normal.x += (a->y - b->y) * (a->z + b->z);
            normal.y += (a->z - b->z) * (a->x + b->x);
            normal.z += (a->x - b->x) * (a->y + b->y);
        }
        color = pp_light_gray(normal.x, normal.y, normal.z,
                              sunDirection.x, sunDirection.y, sunDirection.z);
        /* Una cara degenerada no tiene normal: conservarla negra. */
        faces[i].color = color < 0 ? BLACK : color;
        faces[i].randomColor = palette[rand() % (sizeof(palette)/sizeof(palette[0]))];
    }
}

static void readMouse(int *x, int *y, int *buttons, int *wheel) {
    union REGS in, out;
    memset(&in, 0, sizeof(in));
    in.x.ax = 3;
    int86(0x33, &in, &out);
    *x = out.x.cx;
    *y = out.x.dx;
    *buttons = out.h.bl;
    /* WheelAPI: BH es un contador con signo; positivo significa hacia abajo. */
    *wheel = wheelSupported ? (int)(signed char)out.h.bh : 0;
}

static int initMouse() {
    union REGS in, out;
    memset(&in, 0, sizeof(in));
    int86(0x33, &in, &out);
    if (!out.x.ax) return 0;
    in.x.ax = 0x0011;
    int86(0x33, &in, &out);
    wheelSupported = out.x.ax == 0x574D && (out.x.cx & 1);
    /* Limites explicitos: VGAMED usa 640x350 y dos paginas reales. */
    in.x.ax = 7; in.x.cx = 0; in.x.dx = getmaxx();
    int86(0x33, &in, &out);
    in.x.ax = 8; in.x.cx = 0; in.x.dx = getmaxy();
    int86(0x33, &in, &out);
    in.x.ax = 4; in.x.cx = centerX; in.x.dx = centerY;
    int86(0x33, &in, &out);
    /* El reset deja oculto el cursor del driver; se dibuja en cada pagina. */
    return 1;
}

static void rotateDrag(int dx, int dy) {
    yaw += dx * 0.01f;
    pitch += dy * 0.01f;
    if (yaw > PI) yaw -= 2.0f * PI;
    if (yaw < -PI) yaw += 2.0f * PI;
    if (pitch > PI) pitch -= 2.0f * PI;
    if (pitch < -PI) pitch += 2.0f * PI;
}

/* Solo alternar al pulsar: mantener el boton del mouse no repite la accion.
   Un clic en el control queda capturado hasta soltar y nunca gira la malla. */
static int handleMouse(int x, int y, int buttons, int previousX,
                       int previousY, int previousButtons) {
    if (!(buttons & 1)) { draggingModel = 0; return 0; }
    if (!(previousButtons & 1)) {
        draggingModel = !(x >= COLOR_LEFT && x <= COLOR_RIGHT &&
                          y >= COLOR_TOP && y <= COLOR_BOTTOM);
        if (!draggingModel) { randomColors = !randomColors; return 1; }
        return 0;
    }
    if (draggingModel && (x != previousX || y != previousY)) {
        rotateDrag(x-previousX, y-previousY);
        return 1;
    }
    return 0;
}

static int applyZoom(int steps) {
    float previous = zoom;
    /* Acotar antes de proyectar: no cambia la distancia a la camara ni los tonos. */
    while (steps > 0 && zoom < 4.0f) { zoom *= 1.12f; --steps; }
    while (steps < 0 && zoom > 0.25f) { zoom /= 1.12f; ++steps; }
    if (zoom > 4.0f) zoom = 4.0f;
    if (zoom < 0.25f) zoom = 0.25f;
    return zoom != previous;
}

static int handleKey(int key) {
    /* Los codigos extendidos se reciben como 0x100 | scan desde el bucle. */
    if (key == 27) return -1;
    if (key == 'c' || key == 'C') { randomColors = !randomColors; return 1; }
    if (key == 'l' || key == 'L') { showLines = !showLines; return 1; }
    if (key == 'r' || key == 'R') {
        yaw = initialYaw; pitch = initialPitch; zoom = 1.0f; return 1;
    }
    if (key == '+' || key == '=') return applyZoom(1);
    if (key == '-' || key == '_') return applyZoom(-1);
    /* El puente emite RePag/AvPag; un driver nativo ya entrega esos pasos en BH. */
    if (!wheelSupported && key == (0x100 | 73)) return applyZoom(1);
    if (!wheelSupported && key == (0x100 | 81)) return applyZoom(-1);
    return 0;
}

static int compareFaces(const void *a, const void *b) {
    int left = *(const int *)a, right = *(const int *)b;
    if (faceDepth[left] < faceDepth[right]) return 1;
    if (faceDepth[left] > faceDepth[right]) return -1;
    return left < right ? -1 : left != right;
}

static void waitRetrace() {
    unsigned int timeout = 65535U;
    while ((inp(0x3DA) & 8) && --timeout) { }
    timeout = 65535U;
    while (!(inp(0x3DA) & 8) && --timeout) { }
}

static int drawModel(int page, int mouseX, int mouseY) {
    float sy = (float)sin(yaw), cy = (float)cos(yaw);
    float sp = (float)sin(pitch), cp = (float)cos(pitch);
    float x, y, z, rotatedZ, factor;
    int i, j, index, visible = 0;
    PPPoint points[FACE_POINTS];
    for (i = 0; i < vertexCount; ++i) {
        /* OBJ usa Y arriba; la camara inicial mira desde +Z hacia el objeto. */
        x = vertices[i].x*cy + vertices[i].z*sy;
        z = -vertices[i].x*sy + vertices[i].z*cy;
        y = vertices[i].y*cp - z*sp;
        rotatedZ = vertices[i].y*sp + z*cp;
        depths[i] = 400.0f - rotatedZ;
        /* Radio 100 y distancia 400: ninguna cara cruza el plano cercano. */
        factor = 480.0f * zoom / depths[i];
        projected[i].x = centerX + (int)(x*factor);
        projected[i].y = centerY - (int)(y*factor);
    }
    for (i = 0; i < faceCount; ++i) {
        faceDepth[i] = 0.0f;
        for (j = 0; j < faces[i].count; ++j) {
            index = faces[i].vertex[faces[i].count - 1 - j];
            points[j] = projected[index];
            faceDepth[i] += depths[index] / faces[i].count;
        }
        /* Invertir el recorrido OBJ CCW para la convencion horaria de paint. */
        if (pp_is_front(points, faces[i].count)) order[visible++] = i;
    }
    qsort(order, visible, sizeof(order[0]), compareFaces);
    setactivepage(page);
    cleardevice();
    /* El orden global se conserva entre lotes; pp_init evita borrar otro lote. */
    pp_init(&batch, BLACK);
    for (i = 0; i < visible; ++i) {
        index = order[i];
        for (j = 0; j < faces[index].count; ++j)
            points[j] = projected[faces[index].vertex[faces[index].count - 1 - j]];
        /* Igualar borde y relleno oculta las lineas sin modificar el color guardado. */
        int fill = randomColors ? faces[index].randomColor : faces[index].color;
        int border = showLines ? BLACK : fill;
        int id = pp_add(&batch, points, faces[index].count, fill, border);
        if (id < 0) return -1;
        pp_set_depth(&batch, id, faceDepth[index]);
        if (batch.count == PP_MAX_POLYGONS) {
            pp_paint(&batch, page);
            pp_init(&batch, BLACK);
        }
    }
    if (batch.count) pp_paint(&batch, page);
    setcolor(WHITE);
    outtextxy(8, 8, "VISOR OBJ | Izq:girar | Rueda:zoom | L:lineas | R:reset | Esc:salir");
    outtextxy(8, 22, modelInfo);
    /* Dibujar el control despues del modelo para que siga visible con zoom. */
    setfillstyle(SOLID_FILL, DARKGRAY);
    bar(COLOR_LEFT, COLOR_TOP, COLOR_RIGHT, COLOR_BOTTOM);
    setcolor(LIGHTGRAY);
    rectangle(COLOR_LEFT, COLOR_TOP, COLOR_RIGHT, COLOR_BOTTOM);
    setcolor(WHITE);
    outtextxy(COLOR_LEFT+6, COLOR_TOP+6, randomColors ?
              "C: Colores aleatorios" : "C: Luz direccional");
    /* Cursor propio: no deja rastros al intercambiar paginas VGA. */
    line(mouseX-4, mouseY, mouseX+4, mouseY);
    line(mouseX, mouseY-4, mouseX, mouseY+4);
    waitRetrace();
    setvisualpage(page);
    waitRetrace();
    return visible;
}

int main(int argc, char *argv[]) {
    int gd = VGA, gm = VGAMED, error, page = 1, key;
    int x, y, previousX, previousY, buttons, previousButtons = 0, changed = 1;
    int wheel, action;
    const char *path = argc > 1 ? argv[1] : defaultModelPath;
    if (!loadModel(path) || !normalizeModel()) {
        printf("Modelo: %s\n%s\nLimites: %d vertices, %d caras, 3/4 puntos por cara.\n", path,
               loadError[0] ? loadError : "Modelo sin extension espacial.", MAX_VERTICES, MAX_FACES);
        getch();
        return 1;
    }
    /* Limitar el texto para que quepa en la cabecera VGA y en el buffer. */
    sprintf(modelInfo, "%.48s | %d vertices | %d caras", path, vertexCount, faceCount);
    /* Colores fijados antes del bucle: rotar y pulsar R no vuelven a iluminarlos. */
    srand((unsigned int)time(NULL));
    bakeLighting();
    initgraph(&gd, &gm, "BGI");
    error = graphresult();
    if (error != grOk) {
        printf("BGI: %s\n", grapherrormsg(error));
        getch();
        return 1;
    }
    centerX = getmaxx()/2;
    centerY = getmaxy()/2 + 8;
    setbkcolor(BLACK);
    setactivepage(0); cleardevice();
    setactivepage(1); cleardevice();
    setvisualpage(0);
    mouseReady = initMouse();
    if (!mouseReady) {
        closegraph();
        printf("No se encontro un controlador de mouse INT 33h.\n");
        getch();
        return 1;
    }
    readMouse(&previousX, &previousY, &buttons, &wheel);
    for (;;) {
        if (kbhit()) {
            key = getch();
            if (key == 0 || key == 224) key = 0x100 | getch();
            action = handleKey(key);
            if (action < 0) break;
            if (action) changed = 1;
        }
        readMouse(&x, &y, &buttons, &wheel);
        if (applyZoom(-wheel)) changed = 1;
        if (handleMouse(x, y, buttons, previousX, previousY, previousButtons)) changed = 1;
        if (changed || x != previousX || y != previousY) {
            if (drawModel(page, x, y) < 0) { error = -1; break; }
            page = 1-page;
            changed = 0;
        }
        previousX = x; previousY = y; previousButtons = buttons;
        /* Ceder CPU si no hay movimiento; no se reserva memoria por cuadro. */
        delay(10);
    }
    setactivepage(0); setvisualpage(0);
    closegraph();
    if (error == -1) printf("No se pudo registrar una cara en paint.\n");
    return error == -1 ? 1 : 0;
}
