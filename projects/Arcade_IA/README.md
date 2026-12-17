# ARCADE e IA de entrenamiento

Todo el contenido propio del juego se encuentra en esta carpeta:

| Carpeta | Contenido |
| --- | --- |
| `src` | ARCADE, NAVIA y sus headers compartidos |
| `models` | Mallas OBJ de nave, bala y roca |
| `tools/ai` | Simulacion numerica, red y entrenador nativo |
| `tools/windows`, `tools/linux` | Entradas por sistema y observador Windows |
| `config` | Parametros compartidos y seleccion local del modelo |
| `tests` | Pruebas Python y fixtures Turbo C |
| `docs` | Uso, diseno y plan de reorganizacion |
| `logs` | Puntajes, modelos aprendidos, replay, respaldos y evidencias locales |

Desde la raiz de VSBOX, abre `projects/Arcade_IA/src/ARCADE.CPP` y pulsa
Ctrl+Shift+B para jugar; abre `projects/Arcade_IA/src/NAVIA.CPP` para entrenar.
La tarea conserva el selector de pantalla del juego y el entrenamiento nativo.

```powershell
# Consultar o detener el entrenamiento nativo, sin cambiar sus pesos.
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --status
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --stop

# Pruebas del subproyecto; activar DOSBox para las integraciones Turbo C.
$env:VSBOX_TEST_DOSBOX = '1'
.\tools\windows\run_python.ps1 -m unittest discover -s projects/Arcade_IA/tests -v
```

DOSBox monta esta carpeta como `A:`: las rutas del programa son `A:\models`,
`A:\config` y `A:\logs`. El visor general SHOW3D tambien lee aqui la nave.
No se requieren archivos de audio externos en la version actual.

Se reutilizan desde VSBOX el Python local de `environments`, Turbo C/BGI,
`tools/build.py`, el selector y `src/paint_polygons.c/h`. Las salidas comunes
de compilacion siguen en `logs/build` del workspace. Los EXE historicos del
juego conservan sus bytes y rutas antiguas; recompila los fuentes actuales.

Consulta [docs/ENTRENAMIENTO_NAVIA.md](docs/ENTRENAMIENTO_NAVIA.md) para entrenar
y [docs/REORGANIZACION.md](docs/REORGANIZACION.md) para el alcance del traslado.
