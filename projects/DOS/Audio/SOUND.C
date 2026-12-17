/* Prueba independiente: el contador sigue avanzando durante la salida DMA. */
#define VSBOX_SOUND_BANK "sounds.json"
#define SBDMA_IMPLEMENTATION
#include "SBDMA.H"

static SBSample samples[3] = {{0}, {0}, {0}};

int main(void)
{
    static const char *names[3] = {"SHOT", "BOOM", "BEEP"};
    char path[80];
    unsigned long frames = 0;
    int i, key = 0;
    clock_t next;
    clrscr();
    puts("VSBOX: PCM 8 bits / 22050 Hz / Sound Blaster 16 DMA");
    puts("1 Disparo   2 Explosion   3 Aviso   ESPACIO Detener   ESC Salir");
    puts("Un canal: mientras suena, las nuevas peticiones se ignoran.");
    if (!sb_init()) { puts(sb_error()); getch(); return 1; }
    /* Solo se accede al disco aqui, antes de entrar en la reproduccion. */
    for (i = 0; i < 3; ++i) {
        sprintf(path, "C:\\TURBOC3\\BUILD\\AUDIO\\%s.WAV", names[i]);
        if (!sb_load(&samples[i], path)) {
            puts(sb_error());
            while (i > 0) sb_free(&samples[--i]);
            sb_close(); getch(); return 1;
        }
    }
    next = clock();
    while (key != 27) {
        if (kbhit()) {
            key = getch();
            if (key == 0) { getch(); key = 0; }
            if (key >= '1' && key <= '3') sb_play(&samples[key - '1']);
            if (key == ' ') sb_stop();
        }
        /* Limitar el refresco de consola; el audio no usa este reloj. */
        if (clock() != next) {
            next = clock();
            gotoxy(1, 6);
            cprintf("Contador: %lu   Sonando: %s   Finalizados: %u     ",
                    ++frames, sb_busy() ? "SI" : "NO", sb_completed());
            gotoxy(1, 7);
            cprintf("Estado: %-60s", sb_error());
        }
        delay(1);
    }
    sb_close();
    for (i = 0; i < 3; ++i) sb_free(&samples[i]);
    return 0;
}
