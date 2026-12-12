/* Selector DOS: guarda 1 (pantalla completa) o 0 (ventana) antes del build. */
#include <conio.h>
#include <dos.h>
#include <stdio.h>
#include <stdlib.h>

#define AUTO_SECONDS 5
#define DAY_HUNDREDTHS 8640000UL

static unsigned long current_hundredths(void)
{
    struct dostime_t now;

    /* Reloj DOS real: no depender de la velocidad/ciclos configurados en DOSBox. */
    _dos_gettime(&now);
    return ((now.hour * 3600UL + now.minute * 60UL + now.second) * 100UL
            + now.hsecond);
}

static void draw_status(int fullscreen, int remaining)
{
    /* Actualizar solo estas filas: el borde y las opciones no parpadean. */
    textbackground(BLUE);
    gotoxy(15, 16);
    cprintf("%-55s", "");
    gotoxy(15, 17);
    cprintf("%-55s", "");
    textcolor(YELLOW);
    gotoxy(15, 16);
    if (remaining >= 0) {
        cprintf("Continuar en %d s con: %s", remaining,
                fullscreen ? "PANTALLA COMPLETA" : "VENTANA");
        textcolor(LIGHTCYAN);
        gotoxy(15, 17);
        cprintf("Cualquier tecla detiene la cuenta regresiva.");
    } else {
        cprintf("Cuenta detenida. Elige y confirma con Enter.");
    }
    gotoxy(1, 25);
}

static void draw_options(int fullscreen)
{
    int option;

    /* Cambiar solo estas dos filas; conservar el fondo, borde y sombra. */
    for (option = 1; option >= 0; option--) {
        gotoxy(16, option ? 11 : 13);
        textbackground(fullscreen == option ? LIGHTGRAY : BLUE);
        textcolor(fullscreen == option ? BLUE : WHITE);
        cprintf("  %s %-39s  ", fullscreen == option ? ">" : " ",
                option ? "1. Pantalla completa" : "2. Ventana");
    }
    gotoxy(1, 25);
}

static void draw_menu(int fullscreen, int remaining)
{
    int column;
    int row;

    /* Ventana de texto 80x25 con sombra; los bordes usan caracteres DOS CP437. */
    textbackground(LIGHTGRAY);
    textcolor(BLACK);
    clrscr();
    textbackground(DARKGRAY);
    for (row = 5; row <= 23; row++) {
        gotoxy(11, row);
        for (column = 11; column <= 74; column++) {
            putch(' ');
        }
    }
    textbackground(BLUE);
    textcolor(WHITE);
    for (row = 4; row <= 22; row++) {
        gotoxy(9, row);
        for (column = 9; column <= 72; column++) {
            if (row == 4 || row == 22) {
                putch(column == 9 ? (row == 4 ? 218 : 192) :
                      column == 72 ? (row == 4 ? 191 : 217) : 196);
            } else {
                putch(column == 9 || column == 72 ? 179 : ' ');
            }
        }
    }
    textcolor(YELLOW);
    gotoxy(27, 6);
    cprintf("VSBOX - MODO DE PANTALLA");
    textcolor(LIGHTCYAN);
    gotoxy(15, 8);
    cprintf("Elige como abrir el programa que vas a ejecutar.");
    draw_options(fullscreen);
    textbackground(BLUE);
    textcolor(WHITE);
    gotoxy(15, 19);
    cprintf("Flechas / 1 / 2: elegir    Enter: continuar");
    gotoxy(15, 20);
    cprintf("Esc: cancelar             Espacio: cambiar");
    draw_status(fullscreen, remaining);
    /* El cursor queda fuera del cuadro y no tapa la opcion resaltada. */
    gotoxy(1, 25);
}

int main(int argc, char **argv)
{
    FILE *file;
    int fullscreen = 1;
    int previous;
    int key;
    int failed;
    int automatic = 1;
    int remaining = AUTO_SECONDS;
    int displayed = AUTO_SECONDS;
    unsigned long started;
    unsigned long now;
    unsigned long elapsed;
    long seconds = AUTO_SECONDS;
    char *end;

    /* Python valida el INI; validar también el argumento si se invoca a mano. */
    if (argc == 2) {
        seconds = strtol(argv[1], &end, 10);
        if (*end != '\0' || seconds < 1 || seconds > 60) {
            return 1;
        }
        remaining = displayed = (int)seconds;
    }

    /* Mostrar la ultima eleccion; no modificarla si se pulsa Escape. */
    file = fopen("C:\\config\\FULLSCR.CFG", "r");
    if (file != NULL) {
        previous = fgetc(file);
        fclose(file);
        if (previous == '0' || previous == '1') {
            fullscreen = previous == '1';
        }
    }

    /* Pintar el marco una sola vez y empezar el plazo con el menu ya visible. */
    draw_menu(fullscreen, remaining);
    started = current_hundredths();
    for (;;) {
        /* Tratar medianoche sin esperar un dia ni aceptar antes del plazo. */
        if (automatic) {
            now = current_hundredths();
            elapsed = now >= started ? now - started :
                      DAY_HUNDREDTHS - started + now;
            remaining = elapsed >= (unsigned long)seconds * 100UL ? 0 :
                        (int)seconds - (int)(elapsed / 100UL);
        } else {
            remaining = -1;
        }
        if (remaining != displayed) {
            draw_status(fullscreen, remaining);
        }
        displayed = remaining;
        /* Priorizar una tecla pendiente aunque coincida con el final del tiempo. */
        if (!kbhit()) {
            if (automatic && remaining == 0) {
                break;
            }
            delay(25);
            continue;
        }
        key = getch();
        automatic = 0;
        previous = fullscreen;
        if (key == 27) {
            return 1;
        }
        if (key == 13) {
            break;
        }
        if (key == '1') {
            fullscreen = 1;
        } else if (key == '2' || key == '0') {
            fullscreen = 0;
        } else if (key == 0 || key == 224) {
            key = getch();
            if (key == 72 || key == 75) {
                fullscreen = 1;
            } else if (key == 80 || key == 77) {
                fullscreen = 0;
            }
        } else if (key == ' ') {
            fullscreen = !fullscreen;
        }
        /* Una flecha repetida sobre la opcion actual no requiere repintar. */
        if (fullscreen != previous) {
            draw_options(fullscreen);
        }
    }

    file = fopen("C:\\config\\FULLSCR.CFG", "w");
    if (file == NULL) {
        return 1;
    }
    failed = fprintf(file, "%d\n", fullscreen) < 0;
    if (fclose(file) != 0 || failed) {
        return 1;
    }

    /* La marca distingue una confirmacion nueva de una configuracion antigua. */
    file = fopen("C:\\TURBOC3\\BUILD\\FSSEL.OK", "w");
    if (file == NULL) {
        return 1;
    }
    failed = fputs("OK\n", file) == EOF;
    if (fclose(file) != 0 || failed) {
        return 1;
    }
    return 0;
}
