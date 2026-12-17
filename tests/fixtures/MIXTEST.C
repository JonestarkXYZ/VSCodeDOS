/* Mezcla real auto-init: cuatro voces, bucle, prioridades y avance sin polling. */
#define SBDMA_IMPLEMENTATION
#define SBDMA_MIXER
#include "SBDMA.H"

static FILE *report;
static unsigned failures;
static SBSample music = {0}, shot = {0}, boom = {0};
#define CHECK(c) if (!(c)) { ++failures; fprintf(report,"FAIL linea %d: %s\n",__LINE__,#c); }

static void wait_blocks(unsigned count)
{
    unsigned before = sb_mix_blocks();
    clock_t start = clock();
    while ((unsigned)(sb_mix_blocks()-before) < count && clock()-start < 3*CLK_TCK)
        delay(1);
    CHECK((unsigned)(sb_mix_blocks()-before) >= count);
}

int main(void)
{
    unsigned i, before, after, value, pic, mismatches = 0;
    unsigned long work = 0;
    int v1, v2, v3;
    clock_t start;
    SBInterrupt original;
    report = fopen("C:\\logs\\MIXTEST.LOG","wt");
    if (!report) return 2;
    pic = inp(0x21); original = getvect(15);
    CHECK(sb_init());
    CHECK(sb_load(&music,"C:\\MUSIC.WAV"));
    CHECK(sb_load(&shot,"C:\\SHOT.WAV"));
    CHECK(sb_load(&boom,"C:\\BOOM.WAV"));
    if (failures) goto cleanup;
    CHECK(sb_mix_start());
    CHECK(sb_mix_play(&music,1,0) == 0);
    v1 = sb_mix_play(&shot,0,1); v2 = sb_mix_play(&boom,0,2); v3 = sb_mix_play(&boom,0,2);
    CHECK(v1 > 0 && v2 > 0 && v3 > 0 && v1 != v2 && v2 != v3 && v1 != v3);
    CHECK(sb_mix_voices() == 4);
    /* Tras dos IRQ ambas mitades contienen la suma de las cuatro muestras constantes. */
    wait_blocks(2);
    disable();
    for (i = 0; i < sb_ring.length; ++i) {
        value = sb_ring.data[i];
        if (value != 202) ++mismatches; /* 128 + (12 + 32 + 52 + 52) / 2. */
    }
    enable();
    CHECK(mismatches == 0);
    CHECK(sb_mix_play(&boom,0,2) == v1); /* Reemplaza disparo, conserva musica. */
    CHECK(sb_mix_play(&shot,0,1) == -1); /* Tres explosiones prioritarias. */
    CHECK(sb_voices[0].sample == &music);
    /* No llamar sb_mix_poll durante 600 ms: simula un render lento y supera el loop de 200 ms. */
    before = sb_mix_blocks(); start = clock();
    while (clock()-start < 11) { ++work; delay(1); }
    after = sb_mix_blocks();
    CHECK((unsigned)(after-before) >= 20 && (unsigned)(after-before) <= 32);
    CHECK(work > 100 && sb_mix_voices() == 1 && sb_voices[0].sample == &music);
    CHECK(sb_voices[0].position < music.length && sb_mix_poll());
    fprintf(report,"mezcla=4 voces bytes_correctos=%u bloques_600ms=%u trabajo=%lu\n",
            sb_ring.length-mismatches,(unsigned)(after-before),work);
    sb_mix_stop_voice(0); wait_blocks(3);
    CHECK(sb_mix_voices() == 0);
    disable();
    for (i = 0; i < sb_ring.length; ++i) if (sb_ring.data[i] != 128) ++mismatches;
    enable();
    CHECK(mismatches == 0);
    CHECK(sb_mix_play(&music,1,0) == 0); wait_blocks(2);
    /* Liberar una muestra en uso retira su voz antes de devolver la memoria. */
    sb_free(&music); CHECK(sb_mix_voices() == 0); wait_blocks(2);
    /* Fallo de IRQ: detener el stream y poder reiniciarlo limpiamente. */
    outportb(0x21,inp(0x21)|0x80);
    start = clock();
    while (clock()-start < 22) { sb_mix_poll(); delay(1); }
    CHECK(!sb_streaming && strstr(sb_error(),"Timeout") != NULL);
    outportb(0x21,inp(0x21)&0x7F); delay(10);
    CHECK(sb_mix_start()); CHECK(sb_mix_play(&shot,0,1) > 0); wait_blocks(6);
    CHECK(sb_mix_voices() == 0);
cleanup:
    sb_close(); sb_free(&music); sb_free(&shot); sb_free(&boom);
    CHECK(inp(0x21) == pic && getvect(15) == original);
    fprintf(report,"failures=%u\n",failures); fclose(report);
    return failures ? 1 : 0;
}
