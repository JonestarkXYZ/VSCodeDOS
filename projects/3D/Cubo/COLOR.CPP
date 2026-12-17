#include <graphics.h>
#include <dos.h>
#include <stdio.h>
#include <math.h>
#include <conio.h>
#include <string.h>
#include "PPOLY.H"

/* El tiempo controla el giro; el limite de FPS controla cuanto se dibuja. */
const unsigned int targetFPS = 25;
const float angularSpeed = 1.5f; /* radianes por segundo */
const float cameraDistance = 300.0f;
const float focalLength = 180.0f;
int projected[8][2];
int centerX, centerY;
PPScene scene;
int faceIds[6];

float cube[8][3] = {
    {-100,-100,-100},{100,-100,-100},{100,100,-100},{-100,100,-100},
    {-100,-100,100},{100,-100,100},{100,100,100},{-100,100,100}
};

/* Orden exterior uniforme: la proyeccion frontal queda horaria en pantalla. */
int faces[6][4] = {
    {0, 3, 2, 1}, {4, 5, 6, 7}, {0, 4, 7, 3},
    {1, 2, 6, 5}, {3, 7, 6, 2}, {0, 1, 5, 4}
};
int faceColors[6] = { BLUE, RED, GREEN, MAGENTA, CYAN, YELLOW };

unsigned int latchTimer(int *status) {
    unsigned int low, high;
    /* 8254: fijar simultaneamente estado y cuenta del canal 0, sin reprogramarlo. */
    outp(0x43, 0xC2);
    *status = inp(0x40);
    low = inp(0x40);
    high = inp(0x40);
    return low | (high << 8);
}

unsigned long animationMillis() {
    static unsigned long previous = 0UL, milliseconds = 0UL, fraction = 0UL;
    static unsigned long previousBios = 0UL, dayBias = 0UL;
    static int initialized = 0;
    unsigned long bios, phase, counter, delta;
    unsigned int count;
    int status, pending, after;
    /* Se llama desde el bucle principal con IRQ habilitadas, nunca desde una ISR. */
    disable();
    bios = *(volatile unsigned long far *)MK_FP(0x40, 0x6C);
    outp(0x20, 0x0A);
    pending = inp(0x20) & 1;
    count = latchTimer(&status);
    outp(0x20, 0x0A);
    after = inp(0x20) & 1;
    /* Si IRQ0 aparecio durante la lectura, volver a fijar la cuenta ya recargada. */
    if (pending != after) count = latchTimer(&status);
    enable();
    if (after) ++bios;
    if (bios >= 0x1800B0UL) bios -= 0x1800B0UL;
    if (bios < previousBios) dayBias += (0x1800B0UL << 16);
    previousBios = bios;

    /* Modo BIOS 3: dos medias ondas, con cuenta que decrece de dos en dos. */
    phase = count ? (65536UL - count) : 0UL;
    if ((status & 0x0E) == 6) {
        phase /= 2UL;
        if (!(status & 0x80)) phase += 32768UL;
    }
    counter = dayBias + (bios << 16) + phase;
    if (!initialized) { previous = counter; initialized = 1; }
    /* Resta modular: el contador bruto puede desbordarse sin romper el delta. */
    delta = counter - previous;
    /* Descartar una lectura regresiva en el limite de IRQ/recarga del PIT. */
    if ((long)delta < 0L) return milliseconds;
    previous = counter;
    fraction += delta;
    milliseconds += fraction / 1193UL;
    fraction %= 1193UL;
    return milliseconds;
}

void rotate(float* a, float* b, float sine, float cosine) {
    float temp = *a;
    *a = *a * cosine - *b * sine;
    *b = temp * sine + *b * cosine;
}

void project(float x, float y, float z, int* sx, int* sy) {
    /* Radio sqrt(3)*100 < 300: no hace falta recortar este cubo por plano cercano. */
    float scale = focalLength / (z + cameraDistance);
    *sx = centerX + (int)(x * scale);
    *sy = centerY - (int)(y * scale);
}

void waitRetrace() {
    unsigned int timeout = 65535U;
    /* Espera acotada: no bloquear indefinidamente si no se detecta retrazo VGA. */
    while ((inp(0x3DA) & 8) && --timeout) { }
    timeout = 65535U;
    while (!(inp(0x3DA) & 8) && --timeout) { }
}

int main(int argc, char *argv[]) {
    int gd = VGA, gm = VGAMED;
    int activePage = 1, error, frame, i, j;
    FILE *verification = NULL;
    PPPoint points[4] = {{0,0},{0,0},{0,0},{0,0}};
    unsigned long start, previous, deadline, now, presented, rendered;
    const unsigned long frameBudget = 1000UL / targetFPS;

    if (argc > 1 && strcmp(argv[1], "--verify") == 0) {
        verification = fopen("C:\\logs\\COLOR.CSV", "w");
        if (!verification) {
            printf("No se pudo crear C:\\logs\\COLOR.CSV\n");
            return 1;
        }
        fprintf(verification, "frame,visible,mask,left,top,right,bottom,elapsed_ms,dt_ms,draw_ms,present_ms,angle\n");
    }
    initgraph(&gd, &gm, "BGI");
    error = graphresult();
    if (error != grOk) {
        printf("BGI: %s\n", grapherrormsg(error));
        if (verification) fclose(verification);
        return 1;
    }
    centerX = getmaxx() / 2;
    centerY = getmaxy() / 2;
    setbkcolor(BLACK);
    setwritemode(COPY_PUT);
    setactivepage(0);
    cleardevice();
    setactivepage(1);
    cleardevice();
    setvisualpage(0);

    /* Las seis caras se registran una sola vez y conservan sus IDs al ocultarse. */
    pp_init(&scene, BLACK);
    for (i = 0; i < 6; ++i) {
        faceIds[i] = pp_add(&scene, points, 4, faceColors[i], BLACK);
        if (faceIds[i] < 0) {
            closegraph();
            if (verification) fclose(verification);
            return 1;
        }
    }
    start = previous = animationMillis();
    deadline = start + frameBudget;
    for (frame = 0; frame < 1000; ++frame) {
        now = animationMillis();
        if (kbhit() && getch() == 27) break;

        unsigned long elapsed = now - start;
        unsigned long dt = now - previous;
        previous = now;
        /* Equivale a angle += angularSpeed * dt; evita acumular error de integracion. */
        float angle = angularSpeed * ((float)elapsed / 1000.0f);
        float sine = (float)sin(angle), cosine = (float)cos(angle);
        float depths[8];
        for (i = 0; i < 8; ++i) {
            float x = cube[i][0], y = cube[i][1], z = cube[i][2];
            rotate(&z, &x, sine, cosine);
            rotate(&y, &z, sine, cosine);
            rotate(&y, &x, sine, cosine);
            depths[i] = z + cameraDistance;
            project(x, y, z, &projected[i][0], &projected[i][1]);
        }

        int mask = 0;
        for (i = 0; i < 6; ++i) {
            float depth = 0.0f;
            for (j = 0; j < 4; ++j) {
                int idx = faces[i][j];
                points[j].x = projected[idx][0];
                points[j].y = projected[idx][1];
                depth += depths[idx] * 0.25f;
            }
            /* Solo actualiza la copia XY; no vuelve a crear ni cargar la cara. */
            pp_set_points(&scene, faceIds[i], points, 4);
            pp_set_depth(&scene, faceIds[i], depth);
            if (pp_is_front(points, 4)) mask |= 1 << i;
        }
        int visible = pp_paint(&scene, activePage);
        rendered = animationMillis();
        /* Completar primero el dibujo y consumir el presupuesto antes de presentar. */
        while (animationMillis() < deadline) { }
        waitRetrace();
        setvisualpage(activePage);
        presented = animationMillis();
        /* El CRTC puede aplicar el cambio en el proximo retrazo. No reutilizar
           la pagina anterior hasta cruzarlo; la espera consume el mismo plazo. */
        waitRetrace();
        if (verification) {
            PPRect rect = scene.dirty[activePage];
            fprintf(verification, "%d,%d,%d,%d,%d,%d,%d,%lu,%lu,%lu,%lu,%.6f\n",
                    frame, visible, mask, rect.left, rect.top, rect.right, rect.bottom,
                    elapsed, dt, rendered-now, presented-start, angle);
        }
        activePage = 1 - activePage;
        /* No recuperar plazos atrasados ni presentar dos frames en menos de 40 ms. */
        deadline = presented + frameBudget;
    }

    if (verification) fclose(verification);
    setactivepage(0);
    setvisualpage(0);
    closegraph();
    return 0;
}
