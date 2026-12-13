#include "PPOLY.H"
#include <graphics.h>
#include <string.h>
#include <math.h>
#include <float.h>

/* Todos los calculos de area se hacen en long: int es de 16 bits en Turbo C. */
static int pp_valid_points(const PPPoint *points, int count) {
    int i;
    if (!points || count < 3 || count > PP_MAX_POINTS) return 0;
    for (i = 0; i < count; ++i)
        if (points[i].x < -PP_COORD_LIMIT || points[i].x > PP_COORD_LIMIT ||
            points[i].y < -PP_COORD_LIMIT || points[i].y > PP_COORD_LIMIT) return 0;
    return 1;
}

static int pp_valid_id(const PPScene *scene, int id) {
    return scene && id >= 0 && id < scene->count;
}

static int pp_valid_position(const PPPoint *points, int count, int x, int y) {
    int i;
    for (i = 0; i < count; ++i) {
        long sx = (long)points[i].x + x, sy = (long)points[i].y + y;
        if (sx < -PP_COORD_LIMIT || sx > PP_COORD_LIMIT ||
            sy < -PP_COORD_LIMIT || sy > PP_COORD_LIMIT) return 0;
    }
    return 1;
}

void pp_invalidate(PPScene *scene) {
    if (!scene) return;
    if (++scene->revision == 0UL) {
        /* No confundir una revision nueva con otra despues del desbordamiento. */
        scene->revision = 1UL;
        scene->page_revision[0] = scene->page_revision[1] = 0UL;
    }
}

void pp_init(PPScene *scene, int background) {
    if (!scene) return;
    memset(scene, 0, sizeof(*scene));
    scene->background = background;
    scene->revision = 1UL;
}

int pp_add(PPScene *scene, const PPPoint *points, int count, int fill, int border) {
    PPPolygon *poly;
    int id;
    if (!scene || scene->count >= PP_MAX_POLYGONS ||
        !pp_valid_points(points, count) || fill < 0 || fill > 15 || border < 0 || border > 15) return -1;
    id = scene->count++;
    poly = &scene->polygons[id];
    memset(poly, 0, sizeof(*poly));
    memcpy(poly->points, points, count * sizeof(PPPoint));
    poly->count = count;
    poly->fill = fill;
    poly->border = border;
    poly->shown = 1;
    pp_invalidate(scene);
    return id;
}

int pp_set_points(PPScene *scene, int id, const PPPoint *points, int count) {
    PPPolygon *poly;
    if (!pp_valid_id(scene, id) || !pp_valid_points(points, count)) return 0;
    poly = &scene->polygons[id];
    if (!pp_valid_position(points, count, poly->offset_x, poly->offset_y)) return 0;
    if (poly->count != count || memcmp(poly->points, points, count * sizeof(PPPoint))) {
        memcpy(poly->points, points, count * sizeof(PPPoint));
        poly->count = count;
        pp_invalidate(scene);
    }
    return 1;
}

int pp_set_visible(PPScene *scene, int id, int shown) {
    if (!pp_valid_id(scene, id)) return 0;
    shown = shown != 0;
    if (scene->polygons[id].shown != shown) {
        scene->polygons[id].shown = shown;
        pp_invalidate(scene);
    }
    return 1;
}

int pp_set_color(PPScene *scene, int id, int fill, int border) {
    PPPolygon *poly;
    if (!pp_valid_id(scene, id) || fill < 0 || fill > 15 || border < 0 || border > 15) return 0;
    poly = &scene->polygons[id];
    if (poly->fill != fill || poly->border != border) {
        poly->fill = fill;
        poly->border = border;
        pp_invalidate(scene);
    }
    return 1;
}

int pp_set_position(PPScene *scene, int id, int x, int y) {
    PPPolygon *poly;
    if (!pp_valid_id(scene, id)) return 0;
    poly = &scene->polygons[id];
    if (!pp_valid_position(poly->points, poly->count, x, y)) return 0;
    if (poly->offset_x != x || poly->offset_y != y) {
        poly->offset_x = x;
        poly->offset_y = y;
        pp_invalidate(scene);
    }
    return 1;
}

int pp_set_depth(PPScene *scene, int id, float depth) {
    /* Rechazar tambien NaN e infinitos sin depender de isfinite de C99. */
    if (!pp_valid_id(scene, id) || !(depth >= -1.0e20f && depth <= 1.0e20f)) return 0;
    if (scene->polygons[id].depth != depth) {
        scene->polygons[id].depth = depth;
        pp_invalidate(scene);
    }
    return 1;
}

int pp_is_front(const PPPoint *points, int count) {
    long area = 0L;
    int i, j;
    if (!pp_valid_points(points, count)) return 0;
    for (i = 0; i < count; ++i) {
        j = (i + 1) % count;
        area += (long)points[i].x * points[j].y - (long)points[j].x * points[i].y;
    }
    /* Y crece hacia abajo: area positiva corresponde a recorrido horario. */
    return area > 0L;
}

int pp_light_gray(float nx, float ny, float nz, float lx, float ly, float lz) {
    /* double evita desbordar al elevar al cuadrado componentes float grandes. */
    double normal_length = sqrt((double)nx*nx + (double)ny*ny + (double)nz*nz);
    double light_length = sqrt((double)lx*lx + (double)ly*ly + (double)lz*lz);
    double intensity;
    if (!(normal_length > 0.0 && normal_length <= DBL_MAX) ||
        !(light_length > 0.0 && light_length <= DBL_MAX)) return -1;
    intensity = ((double)nx*lx + (double)ny*ly + (double)nz*lz) /
                (normal_length * light_length);
    /* Lambert: max(0, coseno). Cuantizar al nivel mas cercano de 0, 1/3, 2/3, 1. */
    if (intensity < 1.0/6.0) return BLACK;
    if (intensity < 0.5) return DARKGRAY;
    if (intensity < 5.0/6.0) return LIGHTGRAY;
    return WHITE;
}

int pp_paint(PPScene *scene, int page) {
    int order[PP_MAX_POLYGONS], xy[(PP_MAX_POINTS+1)*2];
    int i, j, count = 0, id, x, y;
    PPPolygon *poly;
    PPRect rect = {0,0,0,0,0};
    if (!scene || page < 0 || page > 1) return -1;
    /* Orden estable de lejos a cerca; no sustituye un z-buffer general. */
    for (i = 0; i < scene->count; ++i) {
        poly = &scene->polygons[i];
        if (!poly->shown || !pp_is_front(poly->points, poly->count)) continue;
        j = count;
        while (j > 0 && scene->polygons[order[j-1]].depth < poly->depth) {
            order[j] = order[j-1];
            --j;
        }
        order[j] = i;
        ++count;
    }
    setactivepage(page);
    if (scene->page_revision[page] == scene->revision) return count;
    setwritemode(COPY_PUT);
    setlinestyle(SOLID_LINE, 0, NORM_WIDTH);
    if (scene->dirty[page].valid) {
        setfillstyle(SOLID_FILL, scene->background);
        bar(scene->dirty[page].left, scene->dirty[page].top,
            scene->dirty[page].right, scene->dirty[page].bottom);
    }
    for (i = 0; i < count; ++i) {
        id = order[i];
        poly = &scene->polygons[id];
        for (j = 0; j < poly->count; ++j) {
            x = poly->points[j].x + poly->offset_x;
            y = poly->points[j].y + poly->offset_y;
            xy[j*2] = x;
            xy[j*2+1] = y;
            if (!rect.valid) {
                rect.left = rect.right = x;
                rect.top = rect.bottom = y;
                rect.valid = 1;
            }
            if (x < rect.left) rect.left = x;
            if (x > rect.right) rect.right = x;
            if (y < rect.top) rect.top = y;
            if (y > rect.bottom) rect.bottom = y;
        }
        xy[poly->count*2] = xy[0];
        xy[poly->count*2+1] = xy[1];
        setcolor(poly->border);
        setfillstyle(SOLID_FILL, poly->fill);
        fillpoly(poly->count, xy);
        drawpoly(poly->count+1, xy);
    }
    /* Restaurar solo la zona ocupada en esta pagina, incluyendo el contorno. */
    if (rect.valid) {
        rect.left = rect.left > 1 ? rect.left-2 : 0;
        rect.top = rect.top > 1 ? rect.top-2 : 0;
        rect.right = rect.right < getmaxx()-1 ? rect.right+2 : getmaxx();
        rect.bottom = rect.bottom < getmaxy()-1 ? rect.bottom+2 : getmaxy();
        if (rect.left > rect.right || rect.top > rect.bottom) rect.valid = 0;
    }
    scene->dirty[page] = rect;
    scene->page_revision[page] = scene->revision;
    return count;
}
