/* Ejecuta FSSEL real con flechas simuladas y cuenta el trabajo de repintado. */
#include <conio.h>
#include <stdio.h>

static int clears = 0;
static int option_rows = 0;
static int key_index = 0;
static int keys[] = {0, 80, 0, 72, 0, 72, 13};

static void counted_clear(void)
{
    clears++;
    clrscr();
}

static void counted_gotoxy(int x, int y)
{
    /* Solo las filas de opciones empiezan en estas coordenadas. */
    if (x == 16 && (y == 11 || y == 13)) {
        option_rows++;
    }
    gotoxy(x, y);
}

static int scripted_hit(void)
{
    return 1;
}

static int scripted_key(void)
{
    if (key_index >= sizeof(keys) / sizeof(keys[0])) {
        return 27;
    }
    return keys[key_index++];
}

/* Sustituir solo teclado y contadores; el selector mantiene su dibujo real. */
#define clrscr counted_clear
#define gotoxy counted_gotoxy
#define kbhit scripted_hit
#define getch scripted_key
#define main selector_main
#include "FSSEL.C"
#undef main
#undef clrscr
#undef gotoxy
#undef kbhit
#undef getch

int main(void)
{
    FILE *file;
    char *args[] = {"FSSEL", "5"};
    int result = selector_main(2, args);

    file = fopen("C:\\logs\\SELTEST.LOG", "w");
    if (file == NULL) {
        return 1;
    }
    fprintf(file, "result=%d clears=%d option_rows=%d keys=%d\n",
            result, clears, option_rows, key_index);
    fclose(file);
    return result;
}
