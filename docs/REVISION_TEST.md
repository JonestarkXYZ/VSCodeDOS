# Consolidacion de pruebas y ejemplos

## Estado aplicado

Las pruebas automaticas Python y sus fixtures Turbo C estan en `tests/` en
la raiz. Se trasladaron alli las cuatro suites y cinco fixtures de Arcade_IA.
No quedan las carpetas `test/` ni `projects/Arcade_IA/tests/`.
Los ejemplos utiles son proyectos, no pruebas de regresion.

| Origen anterior | Destino conservado |
| --- | --- |
| test/Cubo/COLOR.CPP | projects/3D/Cubo/COLOR.CPP |
| test/Cubo/LINEAS.CPP | projects/3D/Cubo/LINEAS.CPP |
| test/Cubo/MOUSE.CPP | projects/3D/Cubo/MOUSE.CPP |
| test/simple/HOLA.C | projects/DOS/Basicos/HOLA.C |
| test/simple/COLOR.C | projects/DOS/Basicos/COLOR.C |
| test/simple/SPACE.CPP | projects/DOS/Terreno/SPACE.CPP |
| test/Serial/SERIAL.BAK | projects/DOS/Serial/SERIAL.CPP |

Los siete traslados conservan los bytes originales; SERIAL cambia la
extension a CPP porque utiliza declaraciones de C++. Los IDs del mapa se
conservan al actualizar las rutas antes de publicar. El manifiesto local
`logs/test-consolidation.json` registra movimientos y hashes.

El visor vigente ya estaba en `projects/3D/SHOW3D.CPP`. El ejemplo independiente
de fecha permanece en `projects/DOS/create_date/date.c`, conserva el ID 97 y
guarda `D:\DATETIME.DAT`; el lanzador monta D: como la carpeta del fuente.
El auxiliar `tools/DOSDATE.C` escribe `logs/DATETIME.DAT` para el lanzador.

## Ejemplos retirados por solicitud del usuario

- `test/simple/PRUEBA.C`: otro saludo, redundante con HOLA y sin conio.h.
- `test/nofunciona/TEST.C`: requiere DJGPP/DPMI, GDB y recursos ausentes;
  no pertenece al entorno Turbo C.
- `test/Serial/SERIAL.C`: variante Windows que usa windows.h y COM3;
  se conserva el ejemplo DOS como SERIAL.CPP.
- `test/Audio/CLCK2.C`: pulsos LPT, no reproduccion de audio; consulta una
  variable sin inicializar y un indice fuera del array. El audio actual usa
  `projects/DOS/Audio`, `src/sb_dma.h` y el banco de Arcade_IA.

Solo se retiraron esos cuatro ejemplos revisados, bytecode regenerable y
directorios vacios. Los modelos y datos de entrenamiento permanecen locales.

## Revision tecnica y limites

La revision previa compilo copias aisladas con Turbo C++ 3.00/DOSBox: los
tres Cubo, los basicos, SPACE, DATE y el borrador serial como C++ generaron
EXE. Los fuentes DJGPP y Windows fallaron por dependencias/plataforma.
Evidencias locales de aquella revision:
`logs/diagnostics/20261216-revision-test-204125/RESULTADOS.json` y
`logs/diagnostics/20261216-revision-serial-cpp-204156/RESULTADOS.json`.

Serial conserva su espera sin timeout y requiere puertos emulados o hardware
compatible. No se ha validado comunicacion fisica. Compilar los ejemplos no
acredita calidad visual, movimiento ni respuesta de hardware.
El visor sigue dependiendo de la malla de `projects/Arcade_IA/models/nave.obj`
mediante el montaje A: del lanzador general.

## Ejecutar las pruebas

Desde la raiz de VSBOX, con Python local:

```powershell
.\tools\windows\run_python.ps1 -B -m unittest discover -s tests -v

# Incluir compilacion/ejecucion real de los fixtures DOS aislados.
$env:VSBOX_TEST_DOSBOX='1'
.\tools\windows\run_python.ps1 -B -m unittest discover -s tests -v
Remove-Item Env:VSBOX_TEST_DOSBOX
```

La restauracion visual y su plan estan en `docs/NAVIA_VISUAL_Y_PRUEBAS.md`.
Las salidas generadas y su exclusion se describen en `docs/EXTENSIONES_SALIDAS.md`.
