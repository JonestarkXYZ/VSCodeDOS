/* Arnes DOS real: IRQ, duracion, avance de trabajo y cancelacion/reinicio. */
#define SBDMA_IMPLEMENTATION
#include "SBDMA.H"

static FILE *report;
static unsigned failures = 0;
static SBSample short_sound = {0}, long_sound = {0}, invalid = {0};

static void check(int condition, const char *label)
{
    fprintf(report, "%s %s\n", condition ? "OK" : "FAIL", label);
    if (!condition) ++failures;
}

static void play_checked(SBSample *sample, const char *label)
{
    clock_t start = clock();
    unsigned completed = sb_completed();
    unsigned long work = 0, physical;
    long elapsed, expected;
    int started = sb_play(sample);
    check(started, label);
    if (!started) return;
    check(!sb_play(sample), "canal ocupado rechaza superposicion");
    while (sb_busy()) {
        ++work;
        delay(1);  /* Simula trabajo ajeno al audio, sin alimentar muestras. */
        if (clock() - start > 6 * CLK_TCK) break;
    }
    elapsed = (long)((clock() - start) * 1000.0 / CLK_TCK);
    expected = (long)(sample->length * 1000UL / 22050UL);
    physical = ((unsigned long)FP_SEG(sample->data) << 4) + FP_OFF(sample->data);
    fprintf(report, "samples=%u elapsed_ms=%ld expected_ms=%ld work=%lu dma_offset=%lu\n",
            sample->length, elapsed, expected, work, physical & 65535UL);
    check(sb_completed() == completed + 1, "una IRQ por reproduccion");
    check(work > 10, "el bucle sigue trabajando durante DMA");
    check(elapsed >= expected - 120 && elapsed <= expected + 120, "duracion independiente del bucle");
    check((physical & 65535UL) + sample->length <= 65536UL, "buffer no cruza pagina DMA 64K");
}

int main(void)
{
    int i;
    unsigned completed, pic, vector_segment, vector_offset;
    clock_t start;
    SBInterrupt previous;
    report = fopen("C:\\logs\\AUDIO.LOG", "wt");
    if (!report) return 2;
    pic = inp(0x21);
    previous = getvect(15);  /* Perfil de prueba IRQ7. */
    vector_segment = FP_SEG(previous); vector_offset = FP_OFF(previous);
    check(!sb_load(&invalid, "C:\\BAD.WAV"), "rechaza WAV truncado");
    check(!sb_load(&invalid, "C:\\STEREO.WAV"), "rechaza formato incompatible");
    check(!sb_load(&invalid, "C:\\ODD.WAV"), "rechaza relleno RIFF ausente");
    check(sb_init(), "detectar SB16 mediante BLASTER y DSP4");
    if (failures) { sb_close(); fprintf(report, "error=%s\nfailures=%u\n", sb_error(), failures); fclose(report); return 1; }
    check(sb_load(&short_sound, "C:\\SHOT.WAV"), "precargar efecto corto");
    check(sb_load(&long_sound, "C:\\LONG.WAV"), "precargar limite de segmento far");
    if (!failures) {
        play_checked(&short_sound, "primera reproduccion");
        play_checked(&long_sound, "bloque de 65520 bytes");
        for (i = 0; i < 8; ++i) play_checked(&short_sound, "repeticion sin huecos de alimentacion");
        completed = sb_completed();
        check(sb_play(&long_sound), "iniciar para cancelar");
        start = clock();
        while (clock() - start < 2) delay(1);
        sb_stop();
        check(!sb_busy() && sb_completed() == completed, "cancelar no cuenta como finalizacion");
        play_checked(&short_sound, "reproducir despues de cancelar");
        /* Provocar un IRQ perdido: watchdog y recuperacion, sin colgar DOS. */
        check(sb_play(&short_sound), "iniciar para watchdog");
        outportb(0x21, inp(0x21) | 0x80);
        while (sb_busy()) delay(1);
        check(strstr(sb_error(), "Timeout") != NULL, "watchdog detecta IRQ perdido");
        outportb(0x21, inp(0x21) & 0x7F);
        delay(10);
        play_checked(&short_sound, "recuperar despues de watchdog");
    }
    sb_close(); sb_free(&short_sound); sb_free(&long_sound);
    previous = getvect(15);
    check(inp(0x21) == pic, "restaura mascara PIC");
    check(FP_SEG(previous) == vector_segment && FP_OFF(previous) == vector_offset,
          "restaura vector de interrupcion");
    fprintf(report, "failures=%u\n", failures);
    fclose(report);
    return failures ? 1 : 0;
}
