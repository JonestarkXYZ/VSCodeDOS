#ifndef VSBOX_SB_DMA_H
#define VSBOX_SB_DMA_H

/* Alias DOS SBDMA.H. Definir SBDMA_IMPLEMENTATION en UNA unidad C/C++.
   Header unico para no alargar la linea DOS de TCC ni cambiar RUN.BAT.
   SB16: PCM mono unsigned 8 bits, 22050 Hz, DMA1/3, IRQ5/7.
   SBDMA_MIXER activa cuatro voces y DMA continua; el modo simple se conserva. */
#include <alloc.h>
#include <conio.h>
#include <dos.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct SBSample {
    void far *allocation;
    unsigned char far *data;
    unsigned length;
} SBSample;

/* DOS.H declara vectores con argumentos variables en C++ y sin ellos en C. */
#ifdef __cplusplus
typedef void interrupt far (*SBInterrupt)(...);
#else
typedef void interrupt far (*SBInterrupt)(void);
#endif

#ifdef __cplusplus
extern "C" {
#endif
/* Inicializar muestras con {0}. Cargar/liberar fuera del bucle de dibujo. */
int sb_init(void);
void sb_close(void);
int sb_load(SBSample *sample, const char *path);
void sb_free(SBSample *sample);
/* Devuelve 0 si esta ocupado o hay un error. Nunca espera al fin del sonido. */
int sb_play(const SBSample *sample);
int sb_busy(void);
void sb_stop(void);
unsigned sb_completed(void);
const char *sb_error(void);
#ifdef SBDMA_MIXER
/* Una voz de loop (0), tres efectos (1..3). Prioridad mayor reemplaza menor. */
#define SB_MIX_VOICES 4
#define SB_MIX_HALF 512
int sb_mix_start(void);
int sb_mix_play(const SBSample *sample, int loop, unsigned priority);
void sb_mix_stop_voice(unsigned voice);
unsigned sb_mix_voices(void);
unsigned sb_mix_blocks(void);
int sb_mix_poll(void);
#endif

#ifdef SBDMA_IMPLEMENTATION
static unsigned sb_port = 0, sb_irq = 0, sb_dma = 0;
static unsigned char sb_mask = 0;
static int sb_ready = 0;
static volatile unsigned sb_active = 0, sb_finished = 0;
static const SBSample *sb_current = NULL;
static clock_t sb_started;
static const char *sb_message = "OK";
static SBInterrupt sb_old_irq;
#ifdef SBDMA_MIXER
typedef struct SBVoice {
    const SBSample *sample;
    unsigned position, loop, priority, serial;
} SBVoice;
static volatile SBVoice sb_voices[SB_MIX_VOICES];
static SBSample sb_ring = {0};
static int sb_sums[SB_MIX_HALF];
static volatile unsigned sb_streaming = 0, sb_blocks = 0;
static unsigned sb_next_half, sb_serial, sb_seen_blocks;
static clock_t sb_progress;

static void sb_mix_fill(unsigned half)
{
    unsigned i, voice, count, remaining, position, filled;
    unsigned char far *output = sb_ring.data + half * SB_MIX_HALF;
    const unsigned char far *input;
    volatile SBVoice *v;
    int value;
    /* Fragmentos contiguos: sin multiplicaciones, floats, heap ni DOS en ISR. */
    for (i = 0; i < SB_MIX_HALF; ++i) sb_sums[i] = 0;
    for (voice = 0; voice < SB_MIX_VOICES; ++voice) {
        v = &sb_voices[voice];
        if (!v->sample) continue;
        input = v->sample->data; position = v->position; filled = 0;
        while (filled < SB_MIX_HALF) {
            remaining = v->sample->length - position;
            count = SB_MIX_HALF - filled;
            if (count > remaining) count = remaining;
            for (i = 0; i < count; ++i)
                sb_sums[filled+i] += (int)input[position+i] - 128;
            filled += count; position += count;
            if (position == v->sample->length) {
                if (v->loop) position = 0;
                else { v->sample = NULL; break; }
            }
        }
        v->position = position;
    }
    for (i = 0; i < SB_MIX_HALF; ++i) {
        /* 6 dB de margen fijo y saturacion: nunca desbordar a un valor opuesto. */
        value = sb_sums[i] / 2;
        if (value < -128) value = -128;
        if (value > 127) value = 127;
        output[i] = (unsigned char)(value + 128);
    }
}
#endif

static int sb_fail(const char *message)
{
    sb_message = message;
    return 0;
}

static int sb_write(unsigned value)
{
    unsigned tries;
    /* Espera solo a aceptar UN comando; una tarjeta ausente no cuelga DOS. */
    for (tries = 0; tries < 65535U; ++tries) {
        if (!(inp(sb_port + 0x0C) & 0x80)) {
            outportb(sb_port + 0x0C, value);
            return 1;
        }
    }
    return sb_fail("DSP no acepta comandos");
}

static int sb_read(void)
{
    unsigned tries;
    for (tries = 0; tries < 65535U; ++tries)
        if (inp(sb_port + 0x0E) & 0x80)
            return inp(sb_port + 0x0A);
    sb_fail("DSP no responde");
    return -1;
}

static int sb_reset(void)
{
    outportb(sb_port + 6, 1);
    delay(1);  /* Supera los 3 microsegundos exigidos por el DSP. */
    outportb(sb_port + 6, 0);
    return sb_read() == 0xAA;
}

static void interrupt far sb_handler(void)
{
    /* Sin DOS, archivos, malloc ni mezcla dentro de la interrupcion. */
    inp(sb_port + 0x0E);
#ifdef SBDMA_MIXER
    if (sb_streaming) {
        /* DMA sigue leyendo la otra mitad mientras se repone esta. */
        sb_mix_fill(sb_next_half);
        sb_next_half ^= 1;
        ++sb_blocks;
    } else
#endif
    if (sb_active) {
        sb_active = 0;
        ++sb_finished;
    }
    outportb(0x20, 0x20);  /* IRQ5/7 pertenecen al PIC maestro. */
}

int sb_init(void)
{
    char *env = getenv("BLASTER"), *end;
    int major, minor;
    unsigned value;
    char key;
    if (sb_ready) return 1;
    sb_port = sb_irq = sb_dma = 0;
    if (!env) return sb_fail("Falta BLASTER; usar perfil Sound Blaster 16");
    while (*env) {
        while (*env == ' ' || *env == '\t') ++env;
        if (!*env) break;
        key = *env++;
        if (key >= 'a' && key <= 'z') key -= 'a' - 'A';
        value = (unsigned)strtoul(env, &end, key == 'A' ? 16 : 10);
        if (end == env) return sb_fail("BLASTER invalido");
        if (key == 'A') sb_port = value;
        if (key == 'I') sb_irq = value;
        if (key == 'D') sb_dma = value;
        env = end;
        while (*env && *env != ' ' && *env != '\t') ++env;
    }
    if (sb_port < 0x210 || sb_port > 0x280 || (sb_port & 15) ||
        (sb_irq != 5 && sb_irq != 7) || (sb_dma != 1 && sb_dma != 3))
        return sb_fail("Requiere base 210h..280h, IRQ5/7 y DMA1/3");
    if (!sb_reset() || !sb_write(0xE1)) return sb_fail("No se detecta DSP");
    major = sb_read(); minor = sb_read();
    if (major < 4 || minor < 0) return sb_fail("Se requiere Sound Blaster 16 (DSP4)");
    disable();
    sb_mask = inp(0x21);
    sb_old_irq = getvect(8 + sb_irq);
    setvect(8 + sb_irq, (SBInterrupt)sb_handler);
    inp(sb_port + 0x0E);
    sb_active = sb_finished = 0;
    sb_current = NULL;
    sb_ready = 1;
    outportb(0x21, sb_mask & ~(1U << sb_irq));
    enable();
    sb_message = "OK";
    return 1;
}

void sb_stop(void)
{
#ifdef SBDMA_MIXER
    unsigned i;
#endif
    if (!sb_ready) return;
#ifdef SBDMA_MIXER
    disable();
    sb_streaming = 0;
    for (i = 0; i < SB_MIX_VOICES; ++i) sb_voices[i].sample = NULL;
    enable();
#endif
    /* Pausar, enmascarar DMA y resetear cancela incluso un bloque incompleto. */
    sb_write(0xD0);
    outportb(0x0A, 4 | sb_dma);
    sb_reset();
    inp(sb_port + 0x0E);
    sb_active = 0;
    sb_current = NULL;
}

void sb_close(void)
{
    unsigned mask;
    if (!sb_ready) return;
    sb_stop();
    sb_write(0xD3);
    disable();
    mask = 1U << sb_irq;
    outportb(0x21, (inp(0x21) & ~mask) | (sb_mask & mask));
    setvect(8 + sb_irq, sb_old_irq);
    sb_ready = 0;
    enable();
#ifdef SBDMA_MIXER
    sb_free(&sb_ring);
#endif
}

static int sb_allocate(SBSample *sample, unsigned length)
{
    unsigned long physical;
    sample->allocation = farmalloc((unsigned long)length * 2UL);
    if (!sample->allocation) return sb_fail("Sin memoria DOS para audio");
    physical = ((unsigned long)FP_SEG(sample->allocation) << 4) + FP_OFF(sample->allocation);
    if ((physical & 65535UL) + length > 65536UL)
        physical = (physical + 65535UL) & 0xFFFF0000UL;
    sample->data = (unsigned char far *)MK_FP((unsigned)(physical >> 4), (unsigned)(physical & 15));
    sample->length = length;
    return 1;
}

static unsigned sb_u16(const unsigned char *p)
{
    return (unsigned)p[0] | ((unsigned)p[1] << 8);
}

static unsigned long sb_u32(const unsigned char *p)
{
    return (unsigned long)sb_u16(p) | ((unsigned long)sb_u16(p + 2) << 16);
}

int sb_load(SBSample *sample, const char *path)
{
    FILE *file;
    unsigned char header[16], block[512];
    unsigned long end, size, pos, data_pos = 0, data_size = 0;
    long file_size;
    unsigned offset, count;
    int format = 0, valid = 1;
    if (!sample || sample->allocation) return sb_fail("Muestra sin inicializar o ya cargada");
    file = fopen(path, "rb");
    if (!file) return sb_fail("No se puede abrir WAV; regenerar el banco");
    fseek(file, 0, SEEK_END);
    file_size = ftell(file);
    rewind(file);
    if (file_size < 12 || fread(header, 1, 12, file) != 12 ||
        memcmp(header, "RIFF", 4) || memcmp(header + 8, "WAVE", 4)) valid = 0;
    end = valid ? sb_u32(header + 4) : 0;
    if (end < 4 || end > (unsigned long)file_size - 8) valid = 0;
    end += 8;
    pos = 12;
    while (valid && pos < end) {
        if (end - pos < 8 || fread(header, 1, 8, file) != 8) { valid = 0; break; }
        size = sb_u32(header + 4);
        pos += 8;
        if (size > end - pos || (size & 1) > end - pos - size) { valid = 0; break; }
        if (!memcmp(header, "fmt ", 4)) {
            if (format || size < 16 || fread(header, 1, 16, file) != 16) { valid = 0; break; }
            format = 1;
            if (sb_u16(header) != 1 || sb_u16(header + 2) != 1 ||
                sb_u32(header + 4) != 22050UL || sb_u32(header + 8) != 22050UL ||
                sb_u16(header + 12) != 1 || sb_u16(header + 14) != 8) valid = 0;
        } else if (!memcmp(header, "data", 4)) {
            if (data_pos || !size || size > 65520UL) { valid = 0; break; }
            data_pos = pos; data_size = size;
        }
        pos += size + (size & 1);
        if (fseek(file, (long)pos, SEEK_SET)) valid = 0;
    }
    if (!valid || !format || !data_pos) {
        fclose(file);
        return sb_fail("WAV invalido: PCM mono 8 bits, 22050 Hz, 1..65520 bytes");
    }
    /* Doble reserva permite elegir un bloque que NO cruce una pagina DMA 64K. */
    if (!sb_allocate(sample, (unsigned)data_size)) { fclose(file); return 0; }
    fseek(file, (long)data_pos, SEEK_SET);
    for (offset = 0; offset < sample->length; offset += count) {
        count = sample->length - offset;
        if (count > sizeof(block)) count = sizeof(block);
        if (fread(block, 1, count, file) != count) {
            fclose(file); sb_free(sample); return sb_fail("WAV truncado al cargar");
        }
        /* fread usa punteros near en modelo small; copiar hacia memoria far. */
        _fmemcpy(sample->data + offset, block, count);
    }
    fclose(file);
    sb_message = "OK";
    return 1;
}

void sb_free(SBSample *sample)
{
#ifdef SBDMA_MIXER
    unsigned i;
#endif
    if (!sample) return;
    if (sb_current == sample) sb_stop();
#ifdef SBDMA_MIXER
    disable();
    for (i = 0; i < SB_MIX_VOICES; ++i)
        if (sb_voices[i].sample == sample) sb_voices[i].sample = NULL;
    enable();
#endif
    if (sample->allocation) farfree(sample->allocation);
    sample->allocation = NULL; sample->data = NULL; sample->length = 0;
}

static void sb_program_dma(const SBSample *sample, int repeat)
{
    unsigned long physical;
    unsigned count, page;
    physical = ((unsigned long)FP_SEG(sample->data) << 4) + FP_OFF(sample->data);
    count = sample->length - 1;
    page = sb_dma == 1 ? 0x83 : 0x82;
    /* Programacion DMA: memoria -> dispositivo, single-cycle, canal 8 bits. */
    disable();
    outportb(0x0A, 4 | sb_dma);
    outportb(0x0C, 0);
    outportb(0x0B, (repeat ? 0x58 : 0x48) | sb_dma);
    outportb(sb_dma * 2, (unsigned)physical & 255);
    outportb(sb_dma * 2, (unsigned)(physical >> 8) & 255);
    outportb(page, (unsigned)(physical >> 16) & 255);
    outportb(0x0C, 0);
    outportb(sb_dma * 2 + 1, count & 255);
    outportb(sb_dma * 2 + 1, count >> 8);
    outportb(0x0A, sb_dma);
    enable();
}

int sb_play(const SBSample *sample)
{
    unsigned count;
    if (!sb_ready) return sb_fail("Audio no inicializado");
    if (sb_busy()) return sb_fail("Audio ocupado");
    if (!sample || !sample->allocation || !sample->data || !sample->length)
        return sb_fail("Muestra no cargada");
    count = sample->length - 1;
    sb_program_dma(sample, 0);
    sb_started = clock();
    sb_current = sample;
    sb_active = 1;
    /* DSP4 admite frecuencia exacta y unsigned mono; no depende del dibujado. */
    if (!sb_write(0xD1) || !sb_write(0x41) || !sb_write(22050U >> 8) ||
        !sb_write(22050U & 255) || !sb_write(0xC0) || !sb_write(0) ||
        !sb_write(count & 255) || !sb_write(count >> 8)) {
        sb_stop(); return sb_fail("Fallo al iniciar DMA");
    }
    sb_message = "OK";
    return 1;
}

int sb_busy(void)
{
#ifdef SBDMA_MIXER
    if (sb_streaming) return sb_mix_poll();
#endif
    /* Un IRQ perdido no deja el canal ocupado indefinidamente. Maximo WAV <3s. */
    if (sb_active && (unsigned long)(clock() - sb_started) > (unsigned long)(5 * CLK_TCK)) {
        sb_stop(); sb_fail("Timeout DMA: no llego IRQ de fin");
    }
    return sb_active != 0;
}

unsigned sb_completed(void) { return sb_finished; }
const char *sb_error(void) { return sb_message; }

#ifdef SBDMA_MIXER
int sb_mix_start(void)
{
    unsigned i, count = SB_MIX_HALF - 1;
    if (!sb_ready) return sb_fail("Audio no inicializado");
    sb_stop();
    if (!sb_ring.allocation && !sb_allocate(&sb_ring, 2 * SB_MIX_HALF)) return 0;
    for (i = 0; i < sb_ring.length; ++i) sb_ring.data[i] = 128;
    sb_next_half = sb_blocks = sb_seen_blocks = sb_serial = 0;
    sb_progress = clock();
    sb_program_dma(&sb_ring, 1);
    sb_streaming = 1;
    /* C6: auto-init 8 bits con FIFO. DMA recorre el anillo; IRQ cada media vuelta. */
    if (!sb_write(0xD1) || !sb_write(0x41) || !sb_write(22050U >> 8) ||
        !sb_write(22050U & 255) || !sb_write(0xC6) || !sb_write(0) ||
        !sb_write(count & 255) || !sb_write(count >> 8)) {
        sb_stop(); return sb_fail("Fallo al iniciar mezclador DMA");
    }
    sb_message = "OK";
    return 1;
}

int sb_mix_play(const SBSample *sample, int loop, unsigned priority)
{
    unsigned i, oldest = 0, age, best_age = 0;
    int choice = -1;
    if (!sb_streaming || !sample || !sample->allocation || !sample->length) return -1;
    /* Publicar la voz completa atomicamente frente a la IRQ del mezclador. */
    disable();
    if (loop) choice = 0;
    else {
        for (i = 1; i < SB_MIX_VOICES; ++i) {
            if (!sb_voices[i].sample) { choice = (int)i; break; }
            age = (unsigned)(sb_serial - sb_voices[i].serial);
            if (sb_voices[i].priority <= priority && (!oldest ||
                sb_voices[i].priority < sb_voices[oldest].priority ||
                (sb_voices[i].priority == sb_voices[oldest].priority && age >= best_age))) {
                oldest = i; best_age = age;
            }
        }
        if (choice < 0 && oldest) choice = (int)oldest;
    }
    if (choice >= 0) {
        sb_voices[choice].position = 0;
        sb_voices[choice].loop = loop != 0;
        sb_voices[choice].priority = priority;
        sb_voices[choice].serial = ++sb_serial;
        sb_voices[choice].sample = sample;
    }
    enable();
    return choice;
}

void sb_mix_stop_voice(unsigned voice)
{
    if (voice >= SB_MIX_VOICES) return;
    disable(); sb_voices[voice].sample = NULL; enable();
}

unsigned sb_mix_voices(void)
{
    unsigned i, count = 0;
    disable();
    for (i = 0; i < SB_MIX_VOICES; ++i) if (sb_voices[i].sample) ++count;
    enable();
    return count;
}

unsigned sb_mix_blocks(void) { return sb_blocks; }

int sb_mix_poll(void)
{
    if (!sb_streaming) return 0;
    if (sb_seen_blocks != sb_blocks) {
        sb_seen_blocks = sb_blocks; sb_progress = clock();
    } else if ((unsigned long)(clock() - sb_progress) > (unsigned long)CLK_TCK) {
        sb_stop(); return sb_fail("Timeout mezclador: IRQ detenida");
    }
    return 1;
}
#endif
#endif
#ifdef __cplusplus
}
#endif
#endif
