# Audio sintetizado para DOSBox

## Plan previo

1. Guardar recetas JSON de efectos cortos; generar WAV PCM mono de 8 bits a
   22050 Hz con el Python local antes de compilar. Reutilizar salidas identicas.
2. Precargar las muestras y reproducirlas por DMA de Sound Blaster 16, con una
   interrupcion al terminar. No sintetizar, leer disco ni esperar la duracion
   del sonido dentro del bucle del programa.
3. Crear una demostracion independiente y verificar compilacion, terminacion
   DMA, duracion y avance del bucle en DOSBox. La escucha del usuario sigue
   siendo necesaria para validar calidad y ausencia perceptible de cortes.

## Alcance

### Correccion del arranque visual (17/12/2026)

Diagnostico reproducido con el lanzador real: al agregar las cuatro ordenes
SB16 a los argumentos `-c`, DOSBox 0.74-3 trunca la secuencia y queda en la
consola antes de llamar RUN.BAT. Compilar con CHECK no detectaba este fallo,
porque ese modo omite la configuracion de audio.

Plan: pasar una sola variable de activacion al BAT existente y configurar
alli SB16 antes de compilar/ejecutar. Conservar el selector, los montajes,
los ciclos y el codigo visual. Verificar el lanzador completo con un programa
con audio en un montaje desechable y capturar el menu real de ARCADE.

Resultado: `build.py` pasa `VSBOX_SB16=1`; RUN.BAT aplica las cuatro opciones.
El arranque queda en nueve ordenes `-c`. La prueba real parte con tarjeta
desactivada, compila y ejecuta mediante el lanzador de produccion, y comprueba
DSP4; asi no depende de la SB16 predeterminada de DOSBox. Pasaron las seis
pruebas de audio, la del juego y las 28 de herramientas con DOSBox habilitado.
El flujo normal selector/compilacion/ejecucion abrio el menu BGI de ARCADE,
capturado en `logs/diagnostics/arcade-launch-after.png`; antes del arreglo
`arcade-launch-before.png` mostraba la consola detenida. Esta verificacion no
acredita por si sola la calidad percibida de la musica o la respuesta manual.

La demo SOUND.C conserva el modo de un efecto cada vez; una peticion mientras
suena otro devuelve ocupado. El modo opcional SBDMA_MIXER reproduce musica en
loop y tres efectos simultaneos; Arcade_IA utiliza este mezclador.
El ejemplo LPT obsoleto `test/Audio/CLCK2.C` se retiro al consolidar las pruebas;
el audio vigente usa `projects/DOS/Audio` y el banco de Arcade_IA.
El perfil de audio se configura exclusivamente en la sesion de los fuentes que
incluyan SBDMA.H; no se modifica AppData ni el flujo de seleccion de pantalla.

Referencia de registros: [guia de programacion de Creative](https://pdos.csail.mit.edu/6.1810/2017/readings/hardware/SoundBlaster.pdf).

## Uso

Abrir `projects/DOS/Audio/SOUND.C` y pulsar **Ctrl+Shift+B**. El lanzador
`tools/build.py` genera el banco y mantiene las opciones actuales de pantalla.
En la demo: **1** disparo, **2** explosion, **3** aviso, **Espacio** detener,
**Esc** salir. El contador debe avanzar tambien durante el sonido.

Modificar `projects/DOS/Audio/sounds.json` para cambiar los efectos. Cada
nombre debe ser DOS 8.3 en mayusculas, sin extension. Cada sonido es una lista
de segmentos consecutivos con estas propiedades:

| Campo | Significado |
|---|---|
| `wave` | `sine`, `square`, `noise` o `silence`; por defecto `sine` |
| `duration_ms` | Obligatorio, entre 1 y 2900 ms por segmento |
| `frequency_hz` | Frecuencia inicial, por defecto 440 Hz |
| `end_hz` | Frecuencia final del barrido lineal; por defecto igual a la inicial |
| `volume` | Amplitud entre 0 y 1; por defecto 0.5 |
| `decay` | Exponente de atenuacion entre 0 y 10; por defecto 0 |

El generador aplica entrada y salida suaves de hasta 3 ms para reducir clics.
La onda cuadrada puede presentar aliasing; para tonos limpios conviene `sine`.
La primera version exige `version: 1` y `sample_rate: 22050`.
Los WAV se guardan en `TURBOC3/BUILD/AUDIO`, fuera del inventario de fuentes.
Se comprueba la huella de receta, generador y WAV antes de reutilizarlo.
No se requieren dependencias Python adicionales.

## Integracion y limites

Declarar `VSBOX_SOUND_BANK` con la ruta de la receta relativa al fuente e
incluir SBDMA.H. Definir `SBDMA_IMPLEMENTATION` en una sola unidad. El lanzador
prepara `src/sb_dma.h` como SBDMA.H sin agregar unidades a la linea de TCC.
Inicializar cada `SBSample` con `{0}`, llamar `sb_init` y `sb_load` antes del
bucle principal, y activar efectos con `sb_play`. Consultar `sb_busy` desde
el bucle para detectar el timeout de una IRQ perdida. Cerrar con `sb_close`
y liberar cada muestra con `sb_free`. No llamar estas funciones desde ISR.

El perfil de ejecucion fija SB16, direccion 220h, IRQ7 y DMA1 solo en esa
sesion. El driver lee BLASTER, verifica DSP4 y tambien admite IRQ5 y DMA3.
No instala un temporizador. En modo simple, la IRQ confirma el fin del sonido.
En modo mezclador repone la mitad consumida del buffer DMA. Al cerrar restaura
el vector y el bit de mascara utilizado.

Cada WAV admite hasta 65520 muestras, aproximadamente 2.97 s. Se precarga en
memoria convencional y se reserva hasta el doble de su longitud para evitar
cruzar una pagina DMA de 64 KiB. El banco admite hasta 16 efectos y 200000
muestras; considerar esta reserva junto con la memoria del programa.
El audio ocupa 22050 bytes por segundo mas cabecera.

## Mezclador de cuatro voces

Definir `SBDMA_MIXER` antes del include activa un anillo de 1024 muestras,
dividido en mitades de 512. La DMA auto-init lee continuamente a 22050 Hz y
genera unas 43 interrupciones por segundo. Cada IRQ mezcla la mitad libre
usando enteros, sin archivos, asignaciones, flotantes ni llamadas DOS. Esto
mantiene el audio aunque el bucle principal tarde mas de un bloque en dibujar.
La mezcla consume CPU; no elimina los limites del host o del emulador.

Tras cargar las muestras, `sb_mix_start()` inicia el flujo. Usar
`sb_mix_play(sample,1,0)` para la musica (voz 0) y
`sb_mix_play(sample,0,priority)` para efectos (voces 1..3). Devuelve la voz o
-1 si no puede aceptarlo. Al llenarse las voces de efectos reemplaza la voz
de menor prioridad y, en empate, la mas antigua; no desplaza la musica.
Una prioridad menor no interrumpe un efecto de prioridad mayor.
La salida usa 6 dB de margen y saturacion para evitar desbordamientos.

`sb_mix_stop_voice` retira una voz; `sb_mix_poll` detecta una IRQ detenida
durante mas de un segundo. El programa debe consultarlo regularmente, aunque
no alimenta el audio desde el bucle principal. El anillo introduce hasta unos
46 ms de audio pendiente. Cada muestra mantiene el limite individual de
2.97 s, pero la musica se repite en memoria sin limite de vueltas.

En `projects/Arcade_IA/src/ARCADE.CPP`, la receta
`projects/Arcade_IA/audio/sounds.json` define dos melodias originales de ocho
notas: MENUMUS para menu/fin y GAMEMUS para partida/pausa, ademas de disparo
y explosion, junto con NAV (seleccion), CONFIRM (aceptar) y MOVE (movimiento
leve). Las siete muestras se precargan; el cambio de pista sustituye solo la voz 0.
**M** silencia/reactiva la pista del estado actual.
MOVE solo se solicita ante desplazamiento real, cada 250 ms como maximo;
interfaz y movimiento no desplazan disparos ni explosiones. Al cerrar, el juego
deja 160 ms para reproducir la confirmacion de EXIT; no espera durante el juego.
Los impactos contra roca gris no disparan una explosion. Si falla el audio,
el menu muestra la causa y el juego sigue sin sonido. NAVIA_LEGACY y las
evaluaciones con ARCADE_NO_AUDIO excluyen el driver en compilacion; --live
retorna antes de inicializarlo.

## Verificacion

Desde PowerShell en la raiz:

```powershell
$env:VSBOX_TEST_DOSBOX = '1'
& environments/windows/venv/Scripts/python.exe -B -m unittest discover -s tests -p test_audio.py -v
Remove-Item Env:VSBOX_TEST_DOSBOX
```

`tests/test_audio.py` valida formato, recetas invalidas, cache, recuperacion de
WAV corruptos y preparacion optativa. Compila `tests/fixtures/SOUNDTEST.C` en
C y C++, y ejecuta el driver real en un montaje DOSBox temporal. Comprueba
duracion con tolerancia de 120 ms por la resolucion del reloj BIOS, avance de
trabajo durante DMA, ocho repeticiones, buffer maximo de 65520 bytes, rechazo
de archivos invalidos, ocupado, cancelacion, watchdog y restauracion del PIC.
Estas pruebas no miden FPS de un juego ni verifican la salida de los altavoces.

`tests/fixtures/MIXTEST.C` verifica los 1024 bytes de una suma de cuatro voces,
prioridades, loop de 200 ms durante mas de 600 ms sin polling, silencio,
liberacion de muestra en uso y recuperacion del watchdog en C y C++ reales.
`tests/fixtures/ARCTEST.CPP` prueba musica y eventos del juego
con BGI, cambio menu/partida/fin, pausa, mute e iniciales, navegacion y clic
sostenido, limite temporal del movimiento y prioridad frente al combate.
Informa el tiempo de ocho renders con y sin audio: es una medicion del trabajo
de dibujo, no de FPS percibidos ni de la calidad de los altavoces.
