#include <graphics.h>
#include <dos.h>
#include <stdlib.h>
#include <stdio.h>
#include <math.h>
#include <conio.h>
#include <string.h>

/* Perspectiva: camara en (0, 0, -300), mirando hacia Z positivo. */
const float cameraDistance = 300.0f;
const float focalLength = 180.0f;
int projected[8][2];
float transformed[8][3];
int centerX, centerY;

float cube[8][3] = {
    {-100,-100,-100},{100,-100,-100},{100,100,-100},{-100,100,-100},
    {-100,-100,100},{100,-100,100},{100,100,100},{-100,100,100}
};

/* Todos los recorridos producen normales hacia el exterior del cubo. */
int faces[6][4] = {
    {0, 3, 2, 1}, /* Z negativo */
    {4, 5, 6, 7}, /* Z positivo */
    {0, 4, 7, 3}, /* X negativo */
    {1, 2, 6, 5}, /* X positivo */
    {3, 7, 6, 2}, /* Y positivo */
    {0, 1, 5, 4}  /* Y negativo */
};

int faceColors[6] = { BLUE, RED, GREEN, MAGENTA, CYAN, YELLOW };

struct DirtyRect {
    int left, top, right, bottom;
    int valid;
};

/* Cada pagina guarda el cubo de su ultima utilizacion, no del ultimo flip. */
DirtyRect dirty[2] = { {0,0,0,0,0}, {0,0,0,0,0} };

void rotate(float* a, float* b, float sine, float cosine) {
    float temp = *a;
    *a = *a * cosine - *b * sine;
    *b = temp * sine + *b * cosine;
}

void project(float x, float y, float z, int* sx, int* sy) {
    /* Radio sqrt(3)*100 < 300: este cubo nunca cruza el plano de camara. */
    float scale = focalLength / (z + cameraDistance);
    *sx = centerX + (int)(x * scale);
    *sy = centerY - (int)(y * scale);
}

float dot(float a[3], float b[3]) {
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
}

void faceNormal(int face[4], float out[3]) {
    float *p0 = transformed[face[0]];
    float *p1 = transformed[face[1]];
    float *p2 = transformed[face[2]];
    float u[3] = { p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2] };
    float v[3] = { p2[0]-p0[0], p2[1]-p0[1], p2[2]-p0[2] };
    out[0] = u[1]*v[2] - u[2]*v[1];
    out[1] = u[2]*v[0] - u[0]*v[2];
    out[2] = u[0]*v[1] - u[1]*v[0];
}

int faceVisible(int face[4]) {
    float normal[3];
    float *p0 = transformed[face[0]];
    float view[3] = { -p0[0], -p0[1], -cameraDistance-p0[2] };
    faceNormal(face, normal);
    /* Umbral relativo a la normal: evita residuos numericos en caras de canto. */
    float size = (float)sqrt(dot(normal, normal));
    return dot(normal, view) > 0.001f * size;
}

DirtyRect cubeRect() {
    DirtyRect rect;
    rect.left = rect.right = projected[0][0];
    rect.top = rect.bottom = projected[0][1];
    rect.valid = 1;
    for (int i = 1; i < 8; i++) {
        if (projected[i][0] < rect.left) rect.left = projected[i][0];
        if (projected[i][0] > rect.right) rect.right = projected[i][0];
        if (projected[i][1] < rect.top) rect.top = projected[i][1];
        if (projected[i][1] > rect.bottom) rect.bottom = projected[i][1];
    }
    /* Margen para bordes; limitar el borrado a coordenadas de la pantalla. */
    rect.left = rect.left > 1 ? rect.left - 2 : 0;
    rect.top = rect.top > 1 ? rect.top - 2 : 0;
    rect.right = rect.right < getmaxx()-1 ? rect.right + 2 : getmaxx();
    rect.bottom = rect.bottom < getmaxy()-1 ? rect.bottom + 2 : getmaxy();
    return rect;
}

void waitRetrace() {
    /* Limite de sondeos para no bloquear si no existe retrazo VGA disponible. */
    unsigned int timeout = 65535U;
    while ((inp(0x3DA) & 8) && --timeout) { }
    timeout = 65535U;
    while (!(inp(0x3DA) & 8) && --timeout) { }
}

int main(int argc, char *argv[]) {
    int gd = VGA, gm = VGAMED;
    int activePage = 1;
    int poly[10];
    float angle = 0.0f;
    FILE *verification = NULL;

    /* Registro opcional: no anade escritura a disco a la animacion normal. */
    if (argc > 1 && strcmp(argv[1], "--verify") == 0) {
        verification = fopen("C:\\logs\\COLOR.CSV", "w");
        if (!verification) {
            printf("No se pudo crear C:\\logs\\COLOR.CSV\n");
            return 1;
        }
        fprintf(verification, "frame,visible,mask,left,top,right,bottom\n");
    }
    initgraph(&gd, &gm, "BGI");
    int error = graphresult();
    if (error != grOk) {
        printf("BGI: %s\n", grapherrormsg(error));
        if (verification) fclose(verification);
        return 1;
    }
    centerX = getmaxx() / 2;
    centerY = getmaxy() / 2;
    setbkcolor(BLACK);
    setwritemode(COPY_PUT);
    /* La pantalla completa solo se limpia una vez por pagina al iniciar. */
    setactivepage(0);
    cleardevice();
    setactivepage(1);
    cleardevice();
    setvisualpage(0);

    for (int frame = 0; frame < 1000; frame++) {
        if (kbhit() && getch() == 27) break;
        /* Dos evaluaciones trigonometricas por frame, compartidas por 24 giros. */
        float sine = (float)sin(angle);
        float cosine = (float)cos(angle);
        for (int i = 0; i < 8; i++) {
            float x = cube[i][0], y = cube[i][1], z = cube[i][2];
            rotate(&z, &x, sine, cosine);
            rotate(&y, &z, sine, cosine);
            rotate(&y, &x, sine, cosine);
            transformed[i][0] = x;
            transformed[i][1] = y;
            transformed[i][2] = z;
            project(x, y, z, &projected[i][0], &projected[i][1]);
        }

        setactivepage(activePage);
        if (dirty[activePage].valid) {
            setfillstyle(SOLID_FILL, BLACK);
            bar(dirty[activePage].left, dirty[activePage].top,
                dirty[activePage].right, dirty[activePage].bottom);
        }
        int visible = 0, mask = 0;
        for (i = 0; i < 6; i++) {
            if (!faceVisible(faces[i])) continue;
            visible++;
            mask |= 1 << i;
            for (int j = 0; j < 4; j++) {
                int idx = faces[i][j];
                poly[j*2] = projected[idx][0];
                poly[j*2+1] = projected[idx][1];
            }
            /* fillpoly rellena un cuadrilatero; drawpoly cierra los cuatro lados. */
            poly[8] = poly[0];
            poly[9] = poly[1];
            setcolor(BLACK);
            setfillstyle(SOLID_FILL, faceColors[i]);
            fillpoly(4, poly);
            drawpoly(5, poly);
        }
        dirty[activePage] = cubeRect();
        if (verification) {
            DirtyRect rect = dirty[activePage];
            fprintf(verification, "%d,%d,%d,%d,%d,%d,%d\n", frame, visible,
                    mask, rect.left, rect.top, rect.right, rect.bottom);
        }
        /* La pagina solo se presenta cuando todos sus rellenos estan terminados. */
        waitRetrace();
        setvisualpage(activePage);
        activePage = 1 - activePage;
        delay(11);
        angle += 0.05f;
    }

    if (verification) fclose(verification);
    setactivepage(0);
    setvisualpage(0);
    closegraph();
    return 0;
}
