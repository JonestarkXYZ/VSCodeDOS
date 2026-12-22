# Mapa vigente de VSBOX

Leer este archivo y `proyecto.json`; resolver `raiz` desde `.agents/`.
Buscar rutas en `red.tsv` y consultar conexiones entrantes y salientes por ID.
Abrir el código antes de modificarlo: el mapa orienta y tiene conexiones parciales.

`red.tsv`: UTF-8, cuatro columnas con tabuladores reales. F: id, ruta, descripción.
E: origen, tipo, destino. Tipos i importa, c llama, r lee, w escribe, t prueba,
d documenta. Las rutas son relativas a la raíz, sin comodines. Ausencia de arista
no demuestra independencia. `evidencias.jsonl` explica ubicación y motivo.
`archivos.jsonl` registra IDs, revisión base y SHA-256 de bytes actuales.
`contratos.json` y `dinamicos.json` separan entradas variables de archivos concretos.
`revision.json` valida el mapa y no acredita pruebas de ejecución.

## Indices internos (formato 2.0)

`simbolos.jsonl` es el submapa central por `archivo_id`: funciones, metodos,
clases, parametros/variables locales Python, estructuras/campos, enums,
macros, declaraciones C reconocidas, claves JSON/INI, titulos Markdown,
etiquetas/variables de scripts y bloques de mallas. Cada archivo tiene un
registro raiz, incluso si esta vacio. Incluye nombre, responsabilidad breve,
ubicacion, firma cuando corresponde, efectos sintacticos, conexiones y huella.
Los IDs no dependen de lineas ni cuerpos; renombrar o cambiar una firma puede
requerir migrar explicitamente su identidad.

`comportamientos.jsonl` relaciona contratos vigentes con pruebas existentes y
tambien inventaria los casos `test_*` declarados. Las asociaciones son
parciales: no acreditan todas las clausulas ni indican que una prueba paso.
`archivos.jsonl` incluye bytes, lineas, formato, extractor, resumen estructural
y limites de cada archivo. No se copian inicializadores ni valores escalares.

Python usa AST. C/C++ y scripts usan analisis lexico: no expanden macros,
eligen ramas del preprocesador ni resuelven todos los overloads, receptores o
punteros. Solo enlazan llamadas con un destino inequívoco en el alcance
analizado; las demas quedan como `llamadas_no_resueltas`. Los efectos son
indicios sintacticos, no garantias de ejecucion. La ausencia de enlace no
demuestra independencia. Revisar el codigo si una huella no coincide.

Consultar primero el ID de archivo en red.tsv y despues filtrar los JSONL por
`archivo_id`. Seguir conexiones por ID de simbolo y comportamientos por ID.
Las herramientas estan en tools/project_map.py y tools/project_map_details.py;
sus pruebas en tests/test_project_map.py. El plan y los limites estan en
docs/MAPA_INTERNO.md. Los diez archivos de esta carpeta son solo datos vigentes.

## Flujo actual de ejecución

```mermaid
flowchart TD
    A["Ctrl + Shift + B: archivo guardado"] --> B[".vscode/tasks.json"]
    B --> RW["Windows: run_python.ps1 crea o reutiliza Python local y venv"]
    B --> RL["Linux: run_python.sh crea o reutiliza Python local y venv"]
    RW --> W["tools/windows/build.py con environments/windows/venv"]
    RL --> L["tools/linux/build.py con environments/linux/venv"]
    W --> NN{"NAVIA sin --legacy y sin compile/prepare-only?"}
    L --> NN
    NN -->|Si| NT["projects/Arcade_IA/tools/ai/train.py: escenarios numericos, aprender y validar"]
    NT --> NP["R/v15: native15; 51 entradas; esfera 3X y vector XYZ"]
    NT --> PP["--native-v14: P/v14; 48 entradas y vuelo XZ"]
    NT --> NB["--native-v13: LAST/BEST; 7 rayos; A/D; M/L aislados"]
    NN -->|No| P["tools/build.py: validar y preparar ACTIVE + RUN.BAT"]
    P --> Q{"¿Selector activado en config/settings.ini?"}
    Q -->|Sí| S["FSSEL.EXE: reutilizar o compilar desde FSSEL.C"]
    Q -->|No: modo guardado| D
    S --> C["Enter o plazo del INI: config/FULLSCR.CFG + FSSEL.OK"]
    S --> X["Escape o cierre: cancelar antes de compilar"]
    C --> D["DOSBox con modo elegido: C: proyecto, D: fuente"]
    D --> E["RUN.BAT: fecha con DOSDATE y compilación con TCC"]
    E --> F{"¿TCC correcto y EXE nuevo?"}
    F -->|No| R["Log de error; no ejecutar"]
    F -->|Sí| G["Copiar EXE a logs/build; RESULT.DAT = OK"]
    G --> H["Ejecutar ACTIVE.EXE desde C:/TURBOC3"]
    H --> I["Añadir historial y cerrar DOSBox"]
    R --> I
    I --> J["Python comprueba RESULT.DAT y devuelve éxito o fallo"]
```

El detalle ordenado, las funciones responsables y las variantes están en
`dinamicos.json`: `flujo_ejecucion` y `variantes`. Las rutas locales variables
se describen en `contratos.json`, sin inventar nodos para EXE o logs excluidos.

- Se prepara una unidad C/C++; incluir PPOLY.H activa exclusivamente el modulo
  src/paint_polygons.c, preparado como PPOLY.C/H y enlazado en RUN.BAT.
- Incluir SBDMA.H prepara src/sb_dma.h; VSBOX_SOUND_BANK declara una receta
  relativa al fuente. tools/audio_compile.py genera PCM mono 8 bits a 22050 Hz
  en TURBOC3/BUILD/AUDIO antes de compilar. Solo estos programas fijan SB16,
  220h, IRQ7 y DMA1 en su sesion mediante VSBOX_SB16 y RUN.BAT; el perfil
  se aplica dentro del BAT para no agotar los argumentos -c de DOSBox clasico.
  projects/DOS/Audio/SOUND.C es la demo y
  docs/AUDIO_DOSBOX.md documenta el modo simple y SBDMA_MIXER (loop + tres
  efectos, mezcla entera en IRQ y anillo DMA auto-init). ARCADE usa recetas
  projects/Arcade_IA/audio/sounds.json: MENUMUS para menu/fin, GAMEMUS para
  partida/pausa. Ambas precargadas; M recupera la pista del estado actual.
  NAV/CONFIRM dan respuesta a seleccion/activacion y MOVE leve solo al
  desplazarse, cada 250 ms y con prioridad menor al combate. EMPTY avisa cada
  intento sin municion, con cadencia de 180 ms. HIT/DEATH distinguen impacto/muerte. MENU ofrece Inicio/Configuracion/Puntuaciones/Exit;
  Esc/P abre pausa con Reanudar/Configuracion/Salir. Salir pide las iniciales.
  Configuracion cambia audio y abre IA; Inicio pregunta PERSONA/IA.
  IA desde inicio solo elige entrenamiento; desde pausa conserva cambio de control.
  Inicio/submenus: botones compactos a la izquierda, sin panel ni relleno negro,
  decorado X/Y/Z sin terreno, camara cercana, rocas y disparos ocasionales.
  Rocas se reciclan al quedar toda su esfera detras de la camara real.
  No representa la politica entrenada ni cambia contadores de juego/aprendizaje.
  PERSONA/IA P14-R15: WASD en X/Z sin pared; radio120 desplaza el origen del
  mundo en sentido contrario al movimiento. Rocas/pickups nuevos alrededor de
  la vista actual; sin terreno. Espacio dispara y G activa
  escudo de un impacto, recargado por orbe 3D azul (energia.obj). Camara: zona
  muerta12, cerca35/lento1.2, lejos80/rapido6, interpolacion y velocidad filtradas.
  F3 muestra anillos de camara, sin pared magenta. IA (CLASICA) y entrenamiento
  conservan reglas anteriores. Los modelos guardados no se reentrenan al jugar.
  INTRO de 4 s: acercamiento/giro, rocas lejanas y controles bloqueados; Esc cancela.
  HUD con corazones, balas y red BOT; vida 3D verde rara y rocas de recarga amarillas.
  Muerte: explosion y espera de 2.5 s; BOT se registra automaticamente una vez.
  Entrenamiento y --live sin audio.
- La marca VSBOX_MOUSE_WHEEL_KEYS 1 activa tools/windows/mouse_wheel.py solo
  al ejecutar en Windows. Traduce rueda a RePag/AvPag en la ventana hija enfocada;
  SDL 1.2 usa windib solo en ese proceso. Selector y compile-only no lo activan.
- ARCADE e IA, recursos, configuracion y datos propios estan en projects/Arcade_IA/.
  Las pruebas de todos los proyectos estan en tests/ en la raiz.
  DOSBox monta esa carpeta como A: para modelos, seleccion y estado; C: conserva el build comun.
- NAVIA con VSBOX_NATIVE_TRAINING usa projects/Arcade_IA/tools/ai/train.py por defecto:
  R/v15 habitual en native15: 51 entradas, detector esferico 3X y vector relativo XYZ; transferencia P14 conservadora.
  P/v14 anterior en native14: 48 entradas, 17 rayos 3D, seis teclas, vuelo X/Z y profundidad Y.
  N/v13 anterior, native13 y 19 entradas; siete rayos exactos sin posteriores,
  tres frontales paralelos (centro y alas), dos diagonales y dos laterales.
  Radio objeto+nave11 sin margen extra, alcance180; NAVNN11/version13.
  Solo A/D/reposo con o sin disparo, mascaras 0/2/8/16/18/24 en toda la cadena.
  W/S quedan negativas; Z inicial cero. Ejercicios de paredes en X y guias de
  punteria/recogida desde sensores solo en replay; progreso de recogida en X.
  INI N: nueve horas, 128 simulaciones, replay65536, SGD fijo .003, sin calibracion
  de feedback ni ramas costosas (adaptive_probes=false). Conserva evaluaciones
  cada500000, 32 partidas y 64 por habilidad, repaso por deficit y guardado.
  Solo restaura tras seis regresiones de juego, maximo dos por ancla separadas
  diez millones de transiciones; no divide tasa. LAST conserva limites consumidos.
  No convierte pesos L/M. --native-v12 conserva M y --native-v11 conserva L;
  los detalles compatibles L/M siguientes no cambian su contrato anterior.
  M/v12 conserva ocho sectores y agrega sondas +Z desde puntas nominales de alas:
  x=+/-14.56,z=-9.36; radio conjunto mas margen8 y alcance180. Entradas 0..15
  de sectores, 16..19 de alas y 20..24 posicion/municion. Solo continuar una L elegida
  transfiere politica/feedback con columnas nuevas cero y INITIAL.Q como copia L;
  no reutiliza replay/escenas/mediciones y no cambia la fuente. --native-v11
  conserva native11 y el protocolo DOS L; M no usa NAVEXP06 ni NAVLIVE2.
  training_start.py ofrece continuar una IA por fecha o desde cero (Enter: cero).
  --new reinicia pesos/memoria/calibracion y respalda el estado previo;
  --resume continua carpeta actual o ultima IA. NPZ externo conserva pesos/feedback
  con escenas/memoria nuevas; Q conserva pesos/contadores. Sin terminal requiere
  eleccion explicita, y background hereda la del padre. Panel/STATUS muestran modo.
  N esta configurado para nueve horas; ninguna tanda se inicia en esta revision.
  F3/F6 en ARCADE usan NAVDBG.H: F6 deja solo sensores/hitboxes sin pausar la
  partida. Cian es rayo/hitbox fisico, amarillo prediccion, gris esfera ampliada,
  rojo contacto actual (sweptHit). M conserva margen8 y sus sectores.
  N calcula tangencia con norma explicita/doble precision y origen dentro/en
  esfera, igual en DOS y NumPy; no cambia dimensiones ni pesos guardados.
  --debug/--debug-capture ofrecen laboratorio cenital X/Z sin perspectiva,
  con igual escala por eje y segmento lateral con topes en vez de rectangulo.
  Laboratorio congelado M/N: nave X, rocas XYZ,
  radio/escala coherentes, F5 recargar, F7 paso20ms, F8 framebuffer BMP/LOG.
  tools/windows/debug_arcade.py compila y abre el laboratorio o --suite:
  catorce escenas contrastadas con cuadratica independiente y NumPy, PNG desde
  BGI real. Uso en projects/Arcade_IA/docs/DEPURACION_GEOMETRIA.md.
  ARCADE real compila -mm. El arnes F6 excluye editor por DGROUP; editor completo
  se prueba con capturas separadas. Esto no demuestra calidad de aprendizaje.
  Al finalizar, RESULTADO.LOG/json y STATUS separan LAST/BEST y seleccion del
  juego: puntajes medio/mediana/minimo/maximo observados, tiempo, supervivencia,
  habilidades y aprobacion de validacion/holdout. El maximo no es un techo
  garantizado; las evaluaciones tienen limite de tiempo. Datos antiguos o
  anteriores al ultimo ajuste se indican como tales, sin inventar extremos.
  ProgressDisplay redibuja el panel de steps de esta ejecucion, objetivo y
  porcentaje, limitado al alto/ancho de la terminal y con colores solo en ANSI.
  Prioriza tiempo, step y feedback elegido o ajuste pendiente; separa el total
  historico y marca evaluacion/guardado. Reanudar feedback final no recalibra.
  NAVIA FINALIZADO queda al final tras guardar LAST e informe. STATUS
  conserva el avance. stdout.log y salidas redirigidas reciben texto sin ANSI,
  periodicamente cada cinco segundos y al cambiar de estado.
  lessons6 admite steps=0 y time_hours (INI actual ocho horas, 0 para parada manual),
  cuenta regresiva y cancelacion durante mediciones. Guarda antes del informe;
  no inicia holdout al parar. En modo por tiempo/manual no aplica paciencia.
  Reserva final de 30 s (maximo 5% del plazo) para medir LAST sin nuevo aprendizaje;
  si no completa no atribuye a LAST una medicion anterior. No agrega holdout.
  Repaso por deficit, suelo de exploracion de ejercicios .25 y dominio con dos
  mediciones consecutivas de todas las habilidades. Ayudas de recompensa solo
  al aprender; fallar ejercicios cuesta .5 y cada decision .005. Esquinas
  reconocen progreso por eje. Los cuatro ejercicios estan disponibles desde el
  inicio, manteniendo cuota normal y prioridad por deficit/fase. SGD proyectado vincula pesos opuestos
  y sesgos con margen neutral minimo .02: ningun eje activa ambos sentidos.
  Conserva quieto y movimientos axiales. Explora solo 18
  mascaras reales; formato NAVNN09 y lectores de modelos anteriores no cambian.
  Guias .25 de paredes, esquiva y recuperacion solo en replay de su ejercicio:
  paredes supervisa los ejes sin margen, evitando etiquetas de reposo generales.
  Esquiva se enfrenta a indestructibles y recogida exige alinearse con una vida
  desplazada 35..60 unidades. Las guias usan solo posicion/sectores ya observados.
  Las guias no sustituyen acciones ni agregan reglas de pilotaje al juego.
  Migrar lessons1..5 respalda checkpoints/informes/feedback/ramas y conserva LAST,
  hitos/progreso y contadores/RNG. Filtra solo ejercicios y mascaras opuestas
  antiguas del replay; mantiene experiencias normales legales. Reinicia escenas,
  mediciones/referencias y seleccion de ancla; restablece tasa inicial.
  Conserva fase/factores/tiempo/avance del feedback.
  Invalida referencia/prueba adaptativa y refuerzos incompatibles con escenas nuevas;
  preserva las cuentas historicas de intervenciones.
  Al convertir format1 a format2 conserva parametros guardados y bloque restante;
  remide solo el ancla si cambia la proyeccion. No reutiliza metricas antiguas.
  recover_migrated_feedback repara una sola vez el reinicio de la primera migracion:
  bajo bloqueo, respalda y recupera feedback final del LAST del respaldo registrado
  si el actual sigue calibrando. Conserva politica aceptada actual; marca trazabilidad.
  SGD inicial .005, dos ajustes cada 128 transiciones; evaluacion cada 500000 con
  32 partidas y 16 por habilidad. SKILLS requiere paredes>=80%, dos mejoras
  consecutivas y limites de calidad del juego; prioriza habilidad mas debil,
  cantidad dominada y media, conservando >=80% en habilidades ya dominadas.
  Tres regresiones recuperan solo SKILLS del contrato/
  feedback actual; nunca un BEST inmovil sin paredes dominadas. Conservan hitos
  y vacian replay. Progreso de habilidades con deterioro acotado de puntaje se
  tolera; solo regresion de juego reduce tasa hasta .0005. LAST/STATUS/RECOVERY
  conservan ancla, tasa, cuentas del perfil/historicas y evidencia.
  BEST prioriza elegibilidad y dominio; admite mejora de utilidad sin anclarse
  al bloqueo de una politica inmovil, con elegibilidad limitada al 25 %.
  Los fallos del aprendiz conservan tipo/mensaje/traceback en STATUS.error y
  stderr.log antes de restaurar la consola; background captura tambien el inicio.
  replace_file reintenta errores Windows 5/32/33 sin
  perder atomicidad, compartido por atomic_bytes y Learner.save. Si solo STATUS
  sigue bloqueado, conserva estado en memoria y avisa a lo sumo cada 60 s;
  no aborta aprendizaje ni LAST. Otros errores permanecen visibles.
  feedback.py calibra por bloques de 250000 transiciones y rondas reservadas con
  objetivo fijo, cambios acotados y recuperacion de politica si empeora. Vaciar
  replay al cambiar recompensas evita mezclar perfiles; LAST guarda la busqueda.
  Referencia inicial antes del bloque; pasos propios por factor y cobertura
  registrada. Aceptar rota de factor; dos rechazos afinan solo ese paso.
  Tras 18 pruebas o una hora activa conserva coeficientes para entrenamiento final,
  dentro del presupuesto de tiempo de la ejecucion. FEEDBACK_BEST.json conserva el elegido;
  FEEDBACK.jsonl los intentos. BEST/despliegue solo en fase final. Reanudaciones
  finales mantienen el perfil sin recalibrar. Los defaults del INI inicializan
  busquedas nuevas; al reanudar manda LAST.
  adaptive.py vigila estancamiento de la fase final: tres mediciones y 1500000
  pasos refuerzan una habilidad debil rotativa; si persiste, compara tasa/factor.
  Registrar referencia nueva no borra refuerzo; mientras falten habilidades,
  utilidad sola no evita estancamiento ni aprueba candidato. Tasa explora
  x2/.5/4/.25/1.5/.75 dentro de limites; factores +/-20% ampliable hasta 50%.
  Base/control/candidato parten de pesos, replay, RNG, escenas y curriculum iguales;
  si cambia feedback, vacia replay en ambas ramas. Entrena 500000 pasos por rama,
  doble tras cuatro rechazos y cuadruple tras ocho (hasta 10000000),
  mide bancos reservados para ajuste (32 normales y 32 por habilidad) y conserva
  candidato que mejora emparejado sin perder dominio o limites de juego; en caso
  contrario usa control seguro o base. No consume holdout para ajustar. LAST guarda
  format2 del controlador, compatible con format1, y ramas atomicas; Ctrl+C/tiempo reanuda la
  prueba parcial. Confirma seleccion y pesos juntos y despues retira ramas propias.
  INI actual: maximo 96 comparaciones; M hasta 1.35 horas/15% de nueve, L 1.2/15% de ocho.
  Agotado ese presupuesto, sigue rotando el repaso barato sin iniciar nuevas ramas.
  ADAPTIVE.jsonl registra evidencia; STATUS/panel/informe separan trabajo auxiliar.
  Feedback elegido cambia solo tras aprobar comparacion, sin repetir calibracion;
  renueva SKILLS si cambia de factores. Lessons6 no entrenado ni probado en esta revision.
  model_catalog.py exporta solo LAST por tanda, sin replay ni simulacion: Nxxxxxxx.Q
  se actualiza durante esa ejecucion; las otras copias conservan identidad. --catalog
  incorpora solo respaldos LAST expresamente conservados en logs/backups/IA-*.
  MODELS.json formato2 conserva historial; MODELS.IDX lista hasta 512 fechas locales,
  sin BEST/SKILLS/EXP ni categorias de calidad. Migrar formato1 no borra pesos.
  ARCADE incluye NAVCAT.H: cuatro filas por pagina, fecha/hora, validacion completa
  antes de adoptar pesos y PLAY.CFG persistente, prioritario sobre NET.CFG.
  No modifica el despliegue aprobado; carga invalida conserva politica previa.
  Catalogo auxiliar fallido no cancela LAST. Selector sin compilar/probar en esta revision.
- NAVIA DOS --legacy con VSBOX_TRAINING_LOCK usa projects/Arcade_IA/tools/windows/live_arcade.py al ejecutar
  en Windows: compila bajo un bloqueo corto y ejecuta una copia privada del EXE.
  La primera sesion aprende; las otras aportan experiencias mediante NAVPAR.H.
  Cada actor agrupa 100 decisiones entre partidas y prepara otro lote mientras
  espera el recibo. NEXT.DAT conserva el segundo lote si desaparece el aprendiz.
  La tarea admite 16 instancias. W01..W16 separan colas, controles y cuadros.
  Ctrl+V abre el ARCADE --live de esa sesion y limita su partida a 2x.
  Inicio: guardada/cero, muestras y arquitectura persistidas en SETUP.CFG.
  Ctrl+Shift+N/Ctrl+N/F2 en el aprendiz pide experiencias y muestras; se acepta
  la tecla encolada aunque Shift ya este libre. Un actor recibe un aviso.
  Windows reserva las
  sesiones y lanza actores ligados por NAVIA_PARENT. Cierran tras ACK y DONE;
  IMPORT y GROUP*.json acreditan lo recibido. SUMMARY.LOG resume la sesion
  propia/remota y distingue grupos completos, incompletos o fallidos.
  L/version 11 aporta 21 entradas continuas y cinco teclas W/A/S/D/Espacio;
  ocho sectores cubren el circulo y distinguen vidas. Mezcla desde el inicio,
  tres vidas, dano -2, curar +1, pared -.10/s y cero balas: dos segundos de gracia.
  NAVCOOR7/NAVEXP06 transporta L sin mezclar K/v10 ni C/v8.
  Su presupuesto CPU es al menos 100000 ciclos; otros programas conservan el INI.
- El Python fijado en environments/python-version se instala localmente con uv;
  los lanzadores conservan venv invalidos y propagan el codigo de salida.
  Distribuciones, venv, uv y caches no pertenecen al inventario publicable.
- RUN.BAT copia el EXE nuevo a logs/build/ACTIVE.EXE antes de ejecutar; CHECK
  tambien conserva la copia. Un fallo de compilacion no reemplaza la anterior.
- config/settings.ini activa el selector, configura el plazo y la ruta DOSBox.
- config/settings.ini fija dosbox.machine=vgaonly para evitar las bandas
  observadas con svga_s3 en paginas BGI; cambiar a svga_s3 si se necesita VESA.
  La sesion de capturas reutiliza este perfil. No se cambia AppData ni el selector.
- dosbox.cycles fija el presupuesto CPU de compilacion/ejecucion: 30000 por
  defecto, validado entre 1000 y 1000000; CONFIG solo modifica esa sesion DOSBox.
  config/FULLSCR.CFG conserva el modo local, migrado una vez desde TURBOC3.
- FSSEL lee el último modo (1 completa / 0 ventana); sin preferencia inicia
  en completa. Cualquier tecla detiene la cuenta. Las flechas actualizan solo
  las dos opciones; el marco se dibuja una vez. Escape cancela sin guardar.
- `select_screen` exige una marca FSSEL.OK nueva y un valor 0/1 antes de continuar.
- TCC usa INCLUDE/LIB del toolchain, projects/3D, BUILD y D: para headers locales;
  enlaza GRAPHICS.LIB. La fecha DOS es un auxiliar opcional, con texto de respaldo.
- RUN.BAT compila desde TURBOC3 con rutas cortas y BIN en PATH para que la linea
  DOS no se trunque y TCC encuentre TLINK al enlazar varias unidades.
- Si el elegido es `src/main.c`, inicializa BGI, dibuja los cinco modelos de
  `models/`, espera una tecla y cierra gráficos. Otros fuentes tienen su propio
  comportamiento: no se registra una llamada fija del lanzador a main.c.
- Las salidas activas usan LOG para registros y DAT para datos/marcas;
  docs/EXTENSIONES_SALIDAS.md define los nombres. Modelos, requirements y guias
  conservan TXT; SDL puede crear stdout.txt/stderr.txt internos en logs.
- OUTPUT.LOG es el último log y LOG.LOG su historial. RESULT.DAT acredita
  compilación, no la finalización correcta del programa si se cierra DOSBox.
- run_dosbox usa logs como cwd y captura allí stdout.log y stderr.log; las rutas
  DOS siguen resolviéndose por las unidades montadas, no por el cwd del host.
- `--prepare-only` no abre DOSBox; `--compile-only` omite selector y ejecución;
  `--fullscreen`/`--windowed` omiten selector sin guardar una nueva preferencia.

## Operaciones auxiliares y alcance

El instalador por sistema delega en `tools/setup_turboc3.py` y prepara TURBOC3
desde una fuente local. `tools/reset_project.py` muestra primero los no
versionados y solo borra con --apply. `tools/release.py` audita el estado actual
y exporta una copia sin .git; las exportaciones previas en dist son instantáneas
y no sustituyen este mapa del árbol de trabajo.
Las licencias se agrupan en licenses y la versión se lee exclusivamente del
README. config/settings.ini se publica; config/FULLSCR.CFG y logs son locales.

## Mantenimiento

Mantener IDs existentes y no reciclar IDs retirados. Para renombrar, actualizar
primero la ruta del nodo conservando ID; publicar después. Añadir relaciones
solo tras verificarlas en código y actualizar `tools/project_map.py`.
Desde la raíz, usar el Python local de Windows:
`environments/windows/venv/Scripts/python.exe -B tools/project_map.py --publish`
y despues el mismo comando con `--check`. En Linux usar el interprete de
`environments/linux/venv/bin/python` con los mismos argumentos.
El publicador prepara datos en un temporal externo a
esta carpeta y el verificador comprueba inventario, huellas, evidencias y limpieza.

Aquí solo hay los diez documentos/datos del mapa actual. No añadir código,
cachés, pruebas, planes, copias históricas, respaldos ni resultados temporales.
El alcance excluye dependencias, Git, instalación Turbo C, logs y resultados.
Las pruebas Python y sus fixtures se concentran en tests/ en la raiz.
Los ejemplos revisados de Cubo, Basicos, Terreno y Serial se conservan en
projects/3D y projects/DOS; la carpeta antigua test fue retirada.
El ejemplo de fecha esta en projects/DOS/create_date/date.c con su ID 97.
Su DATETIME.DAT generado queda excluido. La clasificacion y los traslados
realizados estan en docs/REVISION_TEST.md. Cobertura de conexiones parcial.
El visor vigente esta en projects/3D/SHOW3D.CPP. ARCADE, NAVIA y los headers
NAVPOL.H, NAVNET.H, NAVPAR.H y NAVFAST.H estan en projects/Arcade_IA/src/.
Sus guias estan en
doc/OBJETOS_3D_EN_MOVIMIENTO.md, docs/VISOR_MONA.md, projects/Arcade_IA/docs/JUEGO_ARCADE.md y
projects/Arcade_IA/docs/IA_ARCADE.md.
Las mallas fuente OBJ de models/ se incluyen; los OBJ compilados se excluyen.
La herramienta de secuencias esta en tools/windows/capture_dosbox.py.
Se incluyen las guías históricas porque siguen siendo documentación propia;
sus ejemplos ausentes no se crean como nodos. Los metadatos se excluyen del
inventario para evitar huellas autorreferentes; su conjunto se valida aparte.
