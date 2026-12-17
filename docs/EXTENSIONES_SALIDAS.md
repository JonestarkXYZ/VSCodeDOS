# Extensiones de salidas generadas

## Plan solicitado

1. Usar `.log` para registros de compilacion, consola, capturas e informes de
   pruebas; usar `.dat` para los datos de fecha/hora y la marca de compilacion.
   Cambiar juntos productores, lectores, pruebas y referencias del mapa.
2. Conservar `.txt` para modelos de entrada, requirements y documentacion.
   SDL puede crear por su cuenta `stdout.txt` y `stderr.txt`; esos nombres de
   terceros se siguen excluyendo. Los streams capturados por Python usan .log.
3. Renombrar salidas de trabajo existentes sin cambiar sus bytes ni sobrescribir
   destinos. Las capturas, diagnosticos, archivos y snapshots historicos conservan
   sus nombres originales; no se reinterpretan checkpoints ni formatos de IA.
4. Ignorar LOG/DAT en Git, inventario y exportacion. Compilar y probar el flujo
   del selector, compilacion, registro de fecha y ejecucion DOS afectados.

## Nombres vigentes

| Uso | Nombre anterior | Nombre nuevo |
| --- | --- | --- |
| Ultima compilacion | `logs/OUTPUT.TXT` | `logs/OUTPUT.LOG` |
| Historial | `logs/LOG.TXT` | `logs/LOG.LOG` |
| Fecha del lanzador | `logs/DATETIME.TXT` | `logs/DATETIME.DAT` |
| Datos del ejemplo DATE | `projects/DOS/create_date/DATETIME.TXT` | `projects/DOS/create_date/DATETIME.DAT` |
| Marca de compilacion | `TURBOC3/BUILD/RESULT.TXT` | `TURBOC3/BUILD/RESULT.DAT` |
| Compilacion del selector | `logs/FSSEL.TXT` | `logs/FSSEL.LOG` |
| Consola capturada por Python | `stdout.txt`, `stderr.txt` | `stdout.log`, `stderr.log` |

Los informes de fixtures y supervisores mantienen su nombre base, cambiando
TXT por LOG. El contenido permanece igual: LOG/DAT indica el uso del archivo,
no una conversion de texto a binario. DATE sigue guardando junto al fuente
mediante D:, mostrando los mismos datos y esperando una tecla para terminar.

## Resultado y validacion

Se renombraron 34 salidas de trabajo, comprobando SHA-256 antes y despues de
cada movimiento. El registro local esta en `logs/extension-migration.json`.
Las reglas ignoran LOG/DAT tanto en minusculas como mayusculas y se comprueba
que modelos TXT, requirements y documentacion sigan siendo fuentes publicables.

Pasaron 33 pruebas generales y 19 de ARCADE/IA con las integraciones reales de
Turbo C/DOSBox activadas. Se compilaron NAVIA y DATE por el lanzador habitual.
El EXE real de DATE guardo DATETIME.DAT en create_date, mostro los mismos datos
y termino tras la tecla preparada en el invitado. No se inicio entrenamiento
adicional ni se modificaron formatos o pesos de los checkpoints.

En la primera pasada general fallo una vez la prueba del selector para el modo
guardado 1. Paso al repetirla de forma aislada y en la siguiente suite completa
de 33 casos. No se determino la causa de ese fallo puntual ni se modificaron
los controles o el codigo del selector.
