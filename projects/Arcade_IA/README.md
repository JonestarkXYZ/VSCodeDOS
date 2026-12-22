# ARCADE e IA de entrenamiento

El codigo y los recursos propios del juego se encuentran en esta carpeta.
Las pruebas y sus fixtures se centralizan en `tests/` en la raiz de VSBOX:

| Carpeta | Contenido |
| --- | --- |
| `src` | ARCADE, NAVIA y sus headers compartidos |
| `models` | Mallas OBJ de nave, bala, roca, vida verde y orbe de energia |
| `tools/ai` | Simulacion numerica, red y entrenador nativo |
| `tools/windows`, `tools/linux` | Entradas por sistema y observador Windows |
| `config` | Parametros compartidos y seleccion local del modelo |
| `docs` | Uso, diseno y plan de reorganizacion |
| `logs` | Puntajes, modelos aprendidos, replay, respaldos y evidencias locales |

Desde la raiz de VSBOX, abre `projects/Arcade_IA/src/ARCADE.CPP` y pulsa
Ctrl+Shift+B para jugar; abre `projects/Arcade_IA/src/NAVIA.CPP` para entrenar
N/v13 sin ventanas, con un aprendiz y 128 simulaciones numericas. `--native`
es un alias explicito del flujo habitual; `--legacy` conserva el entrenador
visual DOS. --native-v12 conserva M y --native-v11 conserva L.
N usa siete rayos exactos sin traseros, movimiento A/D y disparo.
La calibracion y las ramas costosas estan desactivadas; mantiene repaso y evaluaciones.
El juego conserva su selector de pantalla.
PERSONA usa W/S para subir/bajar en Z y A/D en X, dentro de un circulo X/Z;
Y es profundidad. Espacio dispara y G permite activar
un escudo de un impacto; recoger una orbe azul lo recarga. La camara tiene
zona muerta, seguimiento cercano lento y lejano rapido, sin rejilla del terreno.
F3 permite ver el limite circular y los anillos de camara. IA (CLASICA) conserva
las reglas de los modelos entrenados; esas redes no controlan el vuelo nuevo.
F3 alterna el dibujo de colisiones y sensores durante el juego/pausa; F6 oculta
las mallas/HUD para inspeccionar solo geometria. El laboratorio congelado se abre
con tools/windows/debug_arcade.py; uso en docs/DEPURACION_GEOMETRIA.md. La terminal
pregunta si continuar una IA por fecha o empezar desde cero (opcion recomendada).
La tanda habitual N esta configurada para nueve horas; --new/--resume eligen
explicitamente el modo, tambien sin terminal interactiva.

```powershell
# Consultar o detener el entrenamiento nativo, sin cambiar sus pesos.
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --status
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --stop

# Pruebas del subproyecto; activar DOSBox para las integraciones Turbo C.
$env:VSBOX_TEST_DOSBOX = '1'
.\tools\windows\run_python.ps1 -m unittest discover -s tests -v
```

DOSBox monta esta carpeta como `A:`: las rutas del programa son `A:\models`,
`A:\config` y `A:\logs`. El visor general SHOW3D tambien lee aqui la nave.
La receta audio/sounds.json genera el banco WAV al compilar; se precarga antes de jugar.

Se reutilizan desde VSBOX el Python local de `environments`, Turbo C/BGI,
`tools/build.py`, el selector y `src/paint_polygons.c/h`. Las salidas comunes
de compilacion siguen en `logs/build` del workspace. Los EXE historicos del
juego conservan sus bytes y rutas antiguas; recompila los fuentes actuales.

Consulta [docs/ENTRENAMIENTO_RAPIDO.md](docs/ENTRENAMIENTO_RAPIDO.md) para entrenar
y [docs/REORGANIZACION.md](docs/REORGANIZACION.md) para el alcance del traslado.

Los nuevos entrenamientos usan M*.Q/version 12, 25 entradas, cinco teclas
y rango neuronal [-1,+1]. La carpeta habitual es logs/ai/native12; tres frentes
(centro y alas) mas sectores. Solo transfiere politica/feedback L si se elige
continuar esa IA; desde cero no importa pesos. --native-v11 conserva
L*.Q/version 11, sus 21 entradas y logs/ai/native11.
El entrenador anterior NAVIA9.Q/version 9 queda disponible con --native-v9
y conserva logs/ai/native9; no se reinterpretan sus pesos como L/v11.
Los formatos anteriores conservan sus sensores de 360 y sus pesos; detalles en docs/RANGO_RED.md.
