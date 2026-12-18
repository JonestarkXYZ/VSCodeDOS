# ARCADE e IA de entrenamiento

El codigo y los recursos propios del juego se encuentran en esta carpeta.
Las pruebas y sus fixtures se centralizan en `tests/` en la raiz de VSBOX:

| Carpeta | Contenido |
| --- | --- |
| `src` | ARCADE, NAVIA y sus headers compartidos |
| `models` | Mallas OBJ de nave, bala, roca y vida verde |
| `tools/ai` | Simulacion numerica, red y entrenador nativo |
| `tools/windows`, `tools/linux` | Entradas por sistema y observador Windows |
| `config` | Parametros compartidos y seleccion local del modelo |
| `docs` | Uso, diseno y plan de reorganizacion |
| `logs` | Puntajes, modelos aprendidos, replay, respaldos y evidencias locales |

Desde la raiz de VSBOX, abre `projects/Arcade_IA/src/ARCADE.CPP` y pulsa
Ctrl+Shift+B para jugar; abre `projects/Arcade_IA/src/NAVIA.CPP` para entrenar con interfaz visual. El modo numerico requiere `--native` en
`tools/build.py`, o ejecutar directamente el entrenador Python.
La tarea conserva el selector de pantalla del juego y el entrenamiento nativo.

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

Consulta [docs/ENTRENAMIENTO_NAVIA.md](docs/ENTRENAMIENTO_NAVIA.md) para entrenar
y [docs/REORGANIZACION.md](docs/REORGANIZACION.md) para el alcance del traslado.

Los nuevos modelos usan rango neuronal [-1,+1]: C*.Q/version 8 en DOS y
NAVIA9.Q/version 9 en Python/ARCADE, con raycasts de 180 unidades.
La carpeta numerica nueva es logs/ai/native9.
Los formatos anteriores conservan sus sensores de 360 y sus pesos; detalles en docs/RANGO_RED.md.
