# Preparación pública de VSBOX 1.0.0

## Alcance de la revisión

Antes de modificar se revisaron README, licencia, avisos de terceros, scripts,
mapa, archivos del índice, exclusiones y los dos commits locales existentes.
La carpeta `.agents/` contiene documentación y datos del proyecto, sin necesidad
de incluir Turbo C. Puede publicarse junto con el código propio.

## Cambios previstos

1. Retirar del índice los diez archivos de TURBOC3 y los veintisiete logs
   históricos, conservando sus copias locales y `logs/.gitkeep`.
2. Mantener excluidos toolchain, binarios, archivos comprimidos, registros,
   cachés, temporales, credenciales locales y los paquetes generados en `dist/`.
3. Mantener versión e historial en README y una herramienta para exportar una copia
   pública sin `.git`, dependencias instaladas ni el historial anterior.
4. Revisar documentación y mapa; comprobar que la copia pública funciona sin
   Turbo C para las pruebas Python y que permite instalarlo por separado.
5. Ejecutar las pruebas y revisar el contenido del paquete. No crear remotos,
   etiquetas ni publicaciones en GitHub durante esta preparación.

## Hallazgos que impiden subir el historial actual

Los commits locales anteriores contienen archivos de `TURBOC3/`, incluido
`SOUND.RAW`, y logs con rutas personales. Un nuevo commit con borrados o una
regla en `.gitignore` no elimina esos archivos de commits anteriores.
El historial existente no se reescribirá automáticamente. Para la primera
publicación se preparará una copia de los fuentes actuales sin `.git`.

## Validación y límites

Las comprobaciones de secretos usarán patrones conocidos y no certificarán la
ausencia de cualquier dato sensible. La licencia existente aplica al material
propio; no acredita la autoría de material externo que se añada en el futuro.
Turbo C, DOSBox y Python se instalan aparte y no se empaquetan.
La ejecución DOS se ha probado en Windows; falta la ejecución real en Linux.
Se conservará este límite explícito en la documentación de 1.0.0.

## Qué se publica

| Contenido | Decisión |
| --- | --- |
| `.agents/` | Incluir los ocho metadatos vigentes, sin ejecutables ni datos personales. |
| `src/`, `models/`, `projects/` | Incluir código y recursos propios. |
| `tools/`, `tests/`, `docs/` | Incluir fuentes, pruebas y documentación. |
| `.vscode/tasks.json`, `.gitattributes`, `.gitignore` | Incluir configuración compartida y portable. |
| `config/settings.ini` | Incluir opciones predeterminadas; excluir `config/FULLSCR.CFG`, que es estado personal. |
| `licenses/LICENSE`, `licenses/THIRD_PARTY_NOTICES.md`, `README.md` | Incluir identificación, instrucciones y condiciones existentes. |
| `logs/.gitkeep` | Incluir solo este marcador vacío. |
| `environments/README.md`, `environments/python-version`, marcadores por sistema | Incluir instrucciones y versión; excluir Python, venv, uv y cachés locales. |
| `TURBOC3/`, ZIP del toolchain, EXE/OBJ/LIB/BGI y audio local | Excluir por completo de la publicación. |
| Logs, cachés, temporales, credenciales y `dist/` | Conservar localmente y excluir. |
| `.git` actual | No copiar: su historial contiene los archivos excluidos. |

No se encontraron patrones de credenciales en los fuentes seleccionados para
la publicación. Los registros excluidos sí tienen rutas personales. La versión
MIT existente y los avisos de terceros se conservan; no se declara una licencia
para los archivos propietarios de Turbo C, ni se distribuyen dependencias.

## Crear la copia limpia

Desde la raíz original, después de actualizar los fuentes:

```powershell
py -3 -B tools/project_map.py --publish
py -3 -B tools/project_map.py --check
py -3 -B tools/release.py --check
py -3 -B tools/release.py --build
```

El `--check` del original seguirá devolviendo 1 por el historial anterior:
es un bloqueo esperado. `--build` exporta solo el estado publicable actual a
`dist/VSBOX-1.0.0/`, sin `.git`. También genera ZIP y manifiesto con huellas.
No se debe subir el directorio original ni adjuntar una copia de su `.git`.

## Publicar desde la copia

Crear en GitHub un repositorio público vacío. Luego, desde PowerShell:

```powershell
Set-Location .\dist\VSBOX-1.0.0
py -3 -B tools/release.py --check
py -3 -B tools/project_map.py --check
git init -b main
git add .
git commit -m "VSBOX 1.0.0"
git tag v1.0.0
git remote add origin URL_DEL_REPOSITORIO
git push -u origin main
git push origin v1.0.0
```

Sustituir `URL_DEL_REPOSITORIO` por la URL real. No ejecutar estos comandos
desde la raíz original. El ZIP puede adjuntarse a la release como paquete de
fuentes, sin Turbo C. No se ha ejecutado ningún push ni se ha creado una etiqueta
durante esta revisión.

## Límites de 1.0.0

- Windows: validado con Python y DOSBox. Linux: pruebas Python y flujo DOS
  pendientes en un sistema Linux real; no declarar esa validación completada.
- Una unidad C/C++ por compilación; no ejecutar dos builds simultáneos.
- El visor usa los cinco modelos incluidos y no valida completamente cantidades,
  índices y entradas malformadas de modelos externos. No tratarlo como un lector
  de archivos de terceros no confiables.
- Las guías BGI históricas se conservan como referencia y enumeran ejemplos que
  no se incluyen en esta distribución.

## Resultado de la preparación

- Los 37 archivos excluidos se retiraron del índice; las copias locales siguen
  presentes. El original conserva dos commits y no se reescribió su historial.
- Se revisaron 74 blobs históricos con los patrones de credenciales indicados,
  sin coincidencias. Los fuentes seleccionados tampoco presentan coincidencias
  de esos patrones ni rutas personales detectadas.
- Las 17 pruebas pasan con DOSBox habilitado en Windows, incluidas cuenta
  regresiva, repintado, limpieza y exportación pública.
- En una copia temporal sin `.git` ni toolchain pasaron la auditoría, el mapa y
  15 pruebas Python; las dos pruebas DOSBox se omitieron en esa fase.
- En esa copia se instaló después el ZIP local de Turbo C y se compiló realmente
  `src/main.c` con resultado correcto. El toolchain de la prueba no se incorpora
  al paquete público.
- La exportación contiene solo fuentes actuales y metadatos; el ZIP y el
  manifiesto se guardan fuera de su árbol, dentro de `dist/`.
- Las licencias están en `licenses/`. El empaquetador obtiene la versión del
  README; no hay archivo VERSION ni un historial de versiones separado.
- Los procesos DOSBox trabajan desde logs: OUTPUT, LOG, stdout y stderr se
  mantienen allí. Los registros anteriores de la raíz se preservan localmente.

La copia limpia es el punto de partida preparado para publicar 1.0.0. El
original sigue bloqueado para un push público por su historial anterior.
