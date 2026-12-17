/* Regresion real BGI: geometria persistente, ocultacion y pixels en dos paginas. */
#include "PPOLY.H"
#include <graphics.h>
#include <stdio.h>

static PPScene scene;
static FILE *report;
static int checks = 0, failures = 0;

static void check(int condition, int line) {
    ++checks;
    if (!condition) { ++failures; fprintf(report, "FAIL line=%d\n", line); }
}
#define CHECK(condition) check((condition), __LINE__)

int main(void) {
    int gd = VGA, gm = VGAMED, front, back, i;
    int gray[4] = {BLACK, DARKGRAY, LIGHTGRAY, WHITE};
    unsigned long revision;
    PPPoint clockwise[4] = {{30,30},{70,30},{70,70},{30,70}};
    PPPoint reverse[4] = {{100,30},{100,70},{140,70},{140,30}};
    PPPoint invalid[3] = {{5000,0},{10,0},{10,10}};
    PPPoint large[4] = {{-4000,-4000},{4000,-4000},{4000,4000},{-4000,4000}};
    PPPoint zero[3] = {{0,0},{0,0},{0,0}};
    report = fopen("C:\\logs\\POLYTEST.LOG", "w");
    if (!report) return 1;
    /* Iluminacion independiente de BGI: direccion, escala y entradas nulas. */
    CHECK(pp_light_gray(0,0,1, 0,0,1) == WHITE);
    CHECK(pp_light_gray(0,0,1, 1,0,1) == LIGHTGRAY);
    CHECK(pp_light_gray(0,0,1, 3,0,1) == DARKGRAY);
    CHECK(pp_light_gray(0,0,1, 0,0,-1) == BLACK);
    CHECK(pp_light_gray(0,0,1, 1,0,0) == BLACK);
    CHECK(pp_light_gray(0,0,10, 10,0,10) == LIGHTGRAY);
    CHECK(pp_light_gray(0,0,1.0e30f, 0,0,1.0e30f) == WHITE);
    CHECK(pp_light_gray(0,0,0, 0,0,1) == -1);
    CHECK(pp_light_gray(0,0,1, 0,0,0) == -1);
    initgraph(&gd, &gm, "BGI");
    if (graphresult() != grOk) { fprintf(report, "BGI error\n"); fclose(report); return 1; }
    setactivepage(0); cleardevice();
    setactivepage(1); cleardevice();
    pp_init(&scene, BLACK);
    front = pp_add(&scene, clockwise, 4, RED, WHITE);
    back = pp_add(&scene, reverse, 4, BLUE, WHITE);
    CHECK(front == 0 && back == 1);
    CHECK(pp_is_front(clockwise, 4));
    CHECK(!pp_is_front(reverse, 4));
    CHECK(pp_is_front(large, 4));
    CHECK(!pp_is_front(zero, 3));
    CHECK(pp_paint(&scene, 1) == 1);
    CHECK(getpixel(50,50) == RED);
    CHECK(getpixel(120,50) == BLACK);
    CHECK(pp_paint(&scene, 0) == 1);
    CHECK(getpixel(50,50) == RED);
    /* Sin revision nueva, no rasterizar de nuevo la pagina ya actualizada. */
    putpixel(50,50,GREEN);
    CHECK(pp_paint(&scene, 0) == 1 && getpixel(50,50) == GREEN);
    pp_invalidate(&scene);
    CHECK(pp_paint(&scene, 0) == 1 && getpixel(50,50) == RED);
    revision = scene.revision;
    CHECK(pp_set_points(&scene, front, clockwise, 4));
    CHECK(scene.revision == revision);
    CHECK(pp_set_visible(&scene, front, 0));
    CHECK(scene.count == 2 && scene.polygons[front].points[0].x == 30);
    CHECK(pp_paint(&scene, 0) == 0 && getpixel(50,50) == BLACK);
    CHECK(pp_paint(&scene, 1) == 0 && getpixel(50,50) == BLACK);
    CHECK(pp_set_visible(&scene, front, 1));
    CHECK(pp_paint(&scene, 1) == 1 && getpixel(50,50) == RED);
    CHECK(pp_set_position(&scene, front, 100, 20));
    CHECK(pp_paint(&scene, 0) == 1);
    CHECK(getpixel(150,70) == RED && getpixel(50,50) == BLACK);
    CHECK(pp_paint(&scene, 1) == 1);
    CHECK(getpixel(150,70) == RED && getpixel(50,50) == BLACK);
    CHECK(pp_set_points(&scene, front, reverse, 4));
    CHECK(pp_paint(&scene, 0) == 0 && getpixel(150,70) == BLACK);
    CHECK(!pp_set_points(&scene, front, invalid, 3));
    CHECK(!pp_set_position(&scene, front, 32000, 0));
    CHECK(!pp_set_visible(&scene, -1, 0));
    CHECK(pp_set_points(&scene, front, clockwise, 4));
    CHECK(pp_set_position(&scene, front, 0, 0));
    CHECK(pp_set_points(&scene, back, clockwise, 4));
    CHECK(pp_set_depth(&scene, front, 10.0f));
    CHECK(pp_set_depth(&scene, back, 5.0f));
    CHECK(pp_paint(&scene, 1) == 2 && getpixel(50,50) == BLUE);
    CHECK(pp_set_depth(&scene, front, 2.0f));
    CHECK(pp_paint(&scene, 0) == 2 && getpixel(50,50) == RED);
    CHECK(pp_set_color(&scene, front, YELLOW, WHITE));
    CHECK(pp_paint(&scene, 0) == 2 && getpixel(50,50) == YELLOW);
    /* Comprobar los cuatro rellenos reales en ambas paginas, incluido negro. */
    for (i = 0; i < 4; ++i) {
        CHECK(pp_set_color(&scene, front, gray[i], gray[i]));
        CHECK(pp_paint(&scene, i%2) == 2 && getpixel(50,50) == gray[i]);
    }
    CHECK(pp_set_visible(&scene, back, 0));
    CHECK(pp_set_position(&scene, front, -2000, -2000));
    CHECK(pp_paint(&scene, 0) == 1 && !scene.dirty[0].valid);
    CHECK(getpixel(50,50) == BLACK);
    for (i = scene.count; i < PP_MAX_POLYGONS; ++i)
        CHECK(pp_add(&scene, zero, 3, RED, BLACK) == i);
    CHECK(pp_add(&scene, zero, 3, RED, BLACK) == -1);
    CHECK(pp_paint(&scene, 2) == -1);
    closegraph();
    fprintf(report, "checks=%d failures=%d scene_bytes=%u\n", checks, failures,
            (unsigned int)sizeof(scene));
    fclose(report);
    return failures != 0;
}
