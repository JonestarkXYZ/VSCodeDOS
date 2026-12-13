#ifndef PAINT_POLYGONS_H
#define PAINT_POLYGONS_H

/* Alias DOS del header: PPOLY.H. No se reserva memoria dentro del render. */
#define PP_MAX_POLYGONS 64
#define PP_MAX_POINTS 16
#define PP_COORD_LIMIT 4095

typedef struct PPPoint { int x, y; } PPPoint;
typedef struct PPRect { int left, top, right, bottom, valid; } PPRect;
typedef struct PPPolygon {
    PPPoint points[PP_MAX_POINTS];
    int count, fill, border, shown, offset_x, offset_y;
    float depth;
} PPPolygon;
/* Reservar como global o static: la escena completa supera la pila DOS habitual. */
typedef struct PPScene {
    PPPolygon polygons[PP_MAX_POLYGONS];
    int count, background;
    unsigned long revision, page_revision[2];
    PPRect dirty[2];
} PPScene;

#ifdef __cplusplus
extern "C" {
#endif

/* IDs 0..63 estables hasta pp_init. Errores: -1 en add, 0 en setters. */
void pp_init(PPScene *scene, int background);
int pp_add(PPScene *scene, const PPPoint *points, int count, int fill, int border);
int pp_set_points(PPScene *scene, int id, const PPPoint *points, int count);
int pp_set_visible(PPScene *scene, int id, int shown);
int pp_set_color(PPScene *scene, int id, int fill, int border);
int pp_set_position(PPScene *scene, int id, int x, int y);
int pp_set_depth(PPScene *scene, int id, float depth);
int pp_is_front(const PPPoint *points, int count);
/* Luz difusa: normal exterior y vector HACIA el sol, en el mismo espacio 3D.
   Devuelve BLACK/DARKGRAY/LIGHTGRAY/WHITE; -1 si algun vector es nulo o no finito.
   No cambia escenas: guardar el resultado para conservar el tono al rotar. */
int pp_light_gray(float nx, float ny, float nz, float lx, float ly, float lz);
/* Dibuja la pagina 0/1 oculta. El llamador hace setvisualpage al presentarla. */
int pp_paint(PPScene *scene, int page);
void pp_invalidate(PPScene *scene);

#ifdef __cplusplus
}
#endif
#endif
