# NEON RAID: arcade 3D para Turbo C++ y DOSBox

## Plan previo: vuelo infinito X/Z (22/12/2026)

1. Sustituir la pared circular del vuelo 3D por un origen movil. Al superar
   radio 120, desplazar todo el escenario en sentido contrario al exceso de
   movimiento. La nave conserva su desplazamiento relativo y la velocidad
   diagonal normalizada; sus coordenadas locales permanecen acotadas.
2. Trasladar juntos cuerpos activos, posiciones anteriores, vida, energia y
   camara/foco. Conservar velocidades de camara, profundidad Y, geometria de
   colision, rayos y punteria. Los barridos usan el mismo origen en ambos extremos.
3. Generar rocas y pickups alrededor del foco actual de camara, con las mismas
   distribuciones y tiempos. Quitar el circulo magenta de pared en F3; conservar
   los tres anillos de seguimiento. Menu y transicion conservan su comportamiento.
4. Conservar modelos y formatos. NAVIA nativo y perfiles clasicos siguen con
   sus reglas existentes; este cambio afecta al juego 3D interactivo (PERSONA y
   redes P14/R15). Sus entradas de posicion pasan a indicar coordenadas locales;
   las redes actuales se entrenaron con una pared y no estan adaptadas a esta
   nueva regla. No se atribuye mejora de la politica sin otro entrenamiento.
5. Verificar movimiento sostenido en las cuatro direcciones y diagonal,
   continuidad geometrica al cambiar origen, colisiones y apariciones lejos del
   origen inicial. Compilar con Turbo C y actualizar los mapas.

Aplicado: radio 120 limita solo las coordenadas locales, nunca el recorrido.
El desplazamiento del mundo incluye los extremos anteriores de los cuerpos;
la camara mantiene su filtro y los rayos conservan sus distancias relativas.
F3 muestra los anillos gris/cian/verde, sin pared magenta.

Verificado con el juego real en DOSBox: 500 unidades continuas en cada direccion,
diagonal normalizada, proyeccion/rayos/barridos invariantes al cambiar origen,
apariciones centradas en la vista y 72 transiciones desde el menu sin contactos.
ARCADE y NAVIA compilan con el lanzador oficial. Falta la valoracion visual del
usuario sobre la sensacion de movimiento; estas pruebas no acreditan fluidez.

## Plan previo: transicion continua desde el inicio (22/12/2026)

1. Conservar nave, rocas, proyectiles decorativos y camara del selector de
   piloto. Convertir Y/Z al entrar en vuelo circular sin cambiar su proyeccion.
   Interpolar durante cuatro segundos la nave hasta el centro, su inclinacion,
   la camara y el encuadre horizontal del menu hasta la vista normal.
2. Reservar la zona central al generar las rocas del menu, antes de que sean
   visibles. Durante INTRO conservar sus coordenadas transversales: solo avanzan
   en profundidad y giran, sin desplazamientos correctivos ni aceleraciones
   individuales. Mantener los disparos existentes como decorado. No crear rocas
   nuevas hasta habilitar el control; despues se utiliza la aparicion habitual
   de la partida. Sin colisiones, IA ni contadores durante INTRO. Mostrar el
   HUD al entregar el control.
3. Mantener el inicio inmediato de NAVIA y las reglas, pesos y sensores actuales.
   Comprobar continuidad de proyeccion, bloqueo de controles, corredor seguro y
   entrega exacta de camara/nave en PERSONA, IA 3D e IA clasica; revisar capturas
   BGI del renderer real. Estas comprobaciones no acreditan fluidez percibida.

Aplicado: la primera imagen conserva exactamente las caras proyectadas del
selector, incluso al intercambiar los ejes Y/Z para vuelo circular. La nave y
el encuadre se interpolan con smoothstep; la velocidad base pasa de 85 a
95 unidades/s. Las rocas del menu nacen fuera de la zona central reservada:
radio 92 (envolvente de la trayectoria de la nave), mas los radios fisicos de
nave/roca y 24 unidades de margen. Esta separacion se aplica exclusivamente en
resetMenuRock; comenzar la partida no corrige sus posiciones ni sus trayectorias.
Las rocas conservan malla, tamano, tipo y giro. Se retiran despues de pasar
completamente detras de la camara; sus reemplazos normales esperan PLAYING.

El arnes ENTRY.CPP comprueba 72 entradas en distintas fases, entre PERSONA,
IA 3D e IA clasica: proyeccion inicial exacta, cero contactos barridos durante
la entrada, posiciones transversales constantes, controles bloqueados, camara
final exacta y apariciones normales
al entregar el control. Se compila separado para respetar las tablas de Turbo C.
NAVIA_LEGACY excluye las poses cinematicas y conserva startGame inmediato.
ENTRY comprueba tambien corazones, puntos, balas y aviso de escudo tras alternar
paginas durante la entrada, con accion manual y una red sintetica que ejecuta
la misma inferencia R15. Esta fase usa los mismos flags -mm del lanzador real.
Se conservaron las llamadas BGI de la partida original.

Las comprobaciones geometricas y de HUD no acreditan FPS, fluidez percibida ni
calidad de la politica entrenada.

Verificacion: tests.test_arcade paso sus cuatro ejecutables DOS (fisica,
render/audio, vuelo y entrada); tests.test_project_map paso 14 pruebas.
ARCADE y NAVIA compilan mediante el lanzador oficial con RESULT.DAT=OK.

## Detector de proximidad R/v15

La red R15 conserva el vuelo P14 y a?ade una esfera sensora de radio33 y tres
entradas relativas X/Y/Z. F3/F6 muestran esfera azul y segmento rojo hacia la
roca elegida. No cambia la hitbox de da?o. La ?ltima P14 puede ampliarse sin
perder su pol?tica inicial; el detector influye al entrenar sus conexiones nuevas.
Detalle: projects/Arcade_IA/docs/PROXIMIDAD_IA.md.


## Sensores 3D, objetivo y despedida (P/v14)

P/v14 pilota las mismas reglas de PERSONA: X/Z, profundidad Y, disco, disparo
y escudo. N/M/L conservan IA cl?sica. La red seleccionada indica el modo en
la selecci?n de piloto. Iniciar P requiere entrenar desde cero con NAVIA.

F3 dibuja 17 rayos sin posteriores: cian para el radio f?sico de los objetos,
amarillo para la anticipaci?n del volumen de la nave. F6 oculta mallas/HUD.
Apuntar usa un rayo fino +Y desde el ca??n contra la esfera f?sica m?s pr?xima,
sin atravesar blindados. Al adquirir/cambiar roca suena LOCK una vez. El marcador
repite cuatro fases de 120 ms: c?rculo grande, mediano, peque?o y cuatro flechas.
No dispara autom?ticamente ni cambia el vuelo de PERSONA.

Despu?s de la ?ltima explosi?n (0.85 s), FAREWELL reproduce una melod?a de
1.4 s sin bloquear ni sintetizar durante el juego. A los 2.5 s se piden las
iniciales de PERSONA; BOT mantiene su registro autom?tico. M conserva el silencio.

Contrato y verificaci?n: projects/Arcade_IA/docs/VUELO_3D_IA.md.

## Antecedente: vuelo circular, camara y escudo (22/12/2026)

El vuelo infinito descrito al principio sustituye el limite de este apartado.
Los controles, escudo y seguimiento de camara se conservan.

1. Nueva partida PERSONA: W/S suben/bajan en Z y A/D mueven en X, Y es profundidad, diagonales normalizadas,
   disco de radio 120 centrado en el origen y Espacio para disparar. Sin rejilla.
2. Seguimiento de camara en X/Z: radio muerto 12, anillo lento hasta 35,
   transicion suave hasta 80 y seguimiento lejano mas rapido. Velocidad filtrada
   por tiempo simulado; F3 muestra los circulos para poder ajustar la sensacion.
3. Rocas distribuidas en XYZ, con encuentros en el area de vuelo. Retirarlas
   segun profundidad real de la camara, no Z fijo.
4. G activa una carga inicial de escudo. Absorbe un impacto y se agota; recoger
   una orbe de energia restaura una carga sin apilar. Modelo OBJ nuevo generado
   por geometria y precargado; reserva independiente de cuerpos y protocolos NAVIA.
5. Las redes existentes conservan su modo IA clasico y sus reglas. No alternar
   una partida nueva a una red incompatible desde pausa. Entrenamiento, pesos,
   formatos y laboratorio de sensores conservan su contrato anterior.
6. Probar limite circular, teclas, zonas de camara, pausa, un impacto de escudo,
   recarga por contacto y separacion clasica; compilar y revisar capturas BGI.
   Actualizar mapas y submapas con las relaciones verificadas.

Aplicado en Inicio > PERSONA. W es +Z, S es -Z, A es -X y D es +X; el centro
del disco es (0,0), con Y=0 fijo. Rocas, balas y pickups avanzan en profundidad Y.
Las diagonales mantienen la misma velocidad que un eje.
Los ajustes estan junto a `FLIGHT_RADIUS` y `CAMERA_*` en ARCADE.CPP: radios
12/35/80 y tasas cercana 1.2, lejana 6 por segundo, con velocidad filtrada.
F3 muestra el disco magenta, zona muerta gris, anillo cercano cian y lejano verde.
La partida en pausa y sus submenus congelan camara, escudo y apariciones.

El escudo empieza listo y G lo activa hasta recibir un impacto. Se consume sin
perder vida ni contar dano; una segunda colision ya aplica las reglas de dano.
La orbe azul `models/energia.obj` es un icosaedro de 12 vertices y 20 caras,
de radio 1, escalado a radio 8 en juego. Solo el contacto lo recoge; devuelve
una carga sin apilar. Vida verde y recarga de municion siguen siendo distintas.
Cinco mallas, 422 caras, con orbe/vida fuera de Body[] y LivePacket sin cambios.
IA (CLASICA) conserva sus reglas y no puede activarse sobre una partida nueva
desde pausa. El laboratorio y los entrenamientos anteriores conservan sus perfiles.

Regresion separada en tres ejecutables DOS (numerico, raster/audio y vuelo) para
respetar las tablas de Turbo C, sin omitir las comprobaciones existentes. Incluye
WASD con una N lateral cargada, diagonales, disco, camara muerta/lenta/rapida,
pausa, escudo de una colision, recogida real y conservacion de LivePacket.

## Ajuste previo: encuadre del inicio (22/12/2026)

1. Acercar ligeramente la camara de la demostracion, conservando el encuadre lateral.
2. Ocultar la rejilla del terreno en inicio y submenus, sin cambiar la partida.
3. Sustituir el reciclaje fijo Z=-120 de las rocas decorativas por la profundidad
   respecto a la camara: reciclar cuando toda su esfera queda detras de ella.
   Conservar el recorte cercano del renderer y la destruccion por disparos.
4. Comprobar conservacion delante/reciclaje detras y revisar capturas DOSBox.

Aplicado al inicio y sus submenus: camara mas cercana, sin terreno, rocas
conservadas hasta que su profundidad respecto a la vista mas el radio es negativa.
La regresion comprueba que una roca en Z=-125 sigue avanzando y se recicla
cuando queda completamente detras de la camara. CHECK comparte una rutina de
informe para evitar agotar las tablas de Turbo C al ampliar las comprobaciones.

## Plan previo: inicio con fondo continuo (22/12/2026)

1. Quitar PERSONA/IA de Configuracion cuando se abre desde el inicio; conservar
   el selector de entrenamientos y elegir piloto al comenzar la partida.
   La pausa conserva la posibilidad existente de cambiar el control.
2. Dibujar los menus del inicio a la izquierda, con botones compactos sin
   paneles negros. Compartir sus limites entre el dibujo y los clics.
3. Crear una demostracion decorativa con trayectoria X/Y/Z, rocas preparadas
   para pasadas cercanas, disparos ocasionales y camara con giros suaves.
   Mantenerla al abrir los submenus del inicio. No ejecuta la red ni modifica
   puntuaciones, municion, entrenamiento o reglas de vuelo de la partida.
4. Comprobar navegacion, restauracion de camara, limites de clic y aislamiento
   de contadores; compilar y revisar capturas DOSBox. Actualizar el mapa.

El inicio y sus submenus muestran ahora el decorado continuamente. Los botones
son compactos, a la izquierda y sin relleno negro. La nave sigue una trayectoria
decorativa X/Y/Z; las rocas se preparan para pasadas cercanas y aparecen disparos
cada 2.4 s, sin sonido de combate. La camara oscila suavemente en giro e inclinacion.
Es una demostracion programada; no representa la capacidad de la IA entrenada.

Configuracion > IA desde el inicio ofrece ELEGIR ENTRENAMIENTO y VOLVER.
PERSONA/IA se elige en Inicio. Desde pausa se conserva CONTROL: PERSONA/IA.
Iniciar una partida restablece su camara, nave y contadores habituales.

Validacion: regresion DOS `test_real_arcade` con 30 s de decorado, cero contactos,
movimiento en los tres ejes y contadores aislados; cuatro capturas BGI de inicio
y submenu IA. El arnes separa comprobaciones numericas y graficas, omite la
segunda entrada/carga/observador (`ARCADE_NO_MAIN`) y compacta codigo/literales
con `-O -Z -d` para respetar los limites de tablas de Turbo C. Las capturas no
acreditan la fluidez percibida ni una IA capaz de volar en tres dimensiones.

## Diagnostico optativo F3

F3 alterna esferas reales de colision, limites de movimiento y sensores de la
red cargada durante partida/pausa. Apagado por defecto; no cambia controles ni
fisica. Rojo: deteccion; verde: libre; cian: alas M libres; gris: limites de los
sectores; cruces blancas: origenes. La esfera de nave es radio 11 aunque las
alas dibujadas llegan a x=+/-14.56. Los sensores agregan margen conservador.
L/v11 conserva ocho sectores; M/v12 agrega sondas paralelas desde ambas alas,
25 entradas y archivos M*.Q. Sin red se identifica una previa M.
Las redes anteriores incluyen las alas propuestas como previa en cian punteado;
sus decisiones siguen usando sus sensores originales. Se pueden inspeccionar
las sondas nuevas antes de entrenar. Elegir la M
desde Configuracion > IA > Elegir entrenamiento tras aprender con native12.
Recompilar ARCADE para incorporar NAVDBG.H y el lector M. Esta revision no
se ha compilado ni probado; uso/formato en ENTRENAMIENTO_RAPIDO.md.

## Plan previo: horizonte y entrada de partida (18/12/2026)

1. Quitar las dos lineas horizontales fijas y conservar la rejilla proyectada.
2. Crear INTRO solo para Inicio > PERSONA/IA: cuatro segundos, nave centrada,
   rocas desde Z=1100 y suelo/rocas avanzando sin colisiones ni acciones.
3. Acercar la camara desde 2.4 veces su distancia, girando 45 grados hasta
   la posicion e inclinacion CAMERA_PITCH_DEG actuales. Usar la misma base
   de camara para proyeccion y recorte cercano; terminar con los valores exactos.
4. Bloquear movimiento, disparo e IA durante INTRO. El tiempo de partida,
   recarga, vidas y puntos no avanzan; Esc cancela al menu sin guardar puntaje.
   Entrenamiento y observador conservan su inicio y vista habituales.
5. Probar estados, entradas, camara final, clipping, rasterizado y ausencia
   de las lineas; compilar ARCADE/NAVIA y actualizar mapa y submapas.


## Plan previo: presentacion, vidas y sensores (18/12/2026)

1. Conservar CAMERA_PITCH_DEG ajustada por el usuario, controles de vuelo y formatos de
   puntuacion. Separar el flujo interactivo del entorno de entrenamiento:
   elegir PERSONA/IA al iniciar; gestionar IA y recarga de modelo en Configuracion
   > IA. Quitar boton HUD, atajos Tab/R e informacion tecnica durante el vuelo.
2. HUD programado con corazones arriba izquierda, puntuacion arriba derecha,
   tres balas llenas/vacias abajo izquierda y red neuronal abajo derecha en BOT.
   Crear mediante geometria una malla de corazon verde, precargada, con aparicion
   rara y recogida por contacto hasta tres vidas. Asteroides de recarga amarillos;
   mantener su codigo de tipo para no reinterpretar checkpoints anteriores.
3. Sonidos HIT y DEATH distintos; explosion breve por particulas sin asignaciones
   durante el vuelo. Al morir, esperar 2.5 s antes de las iniciales. Con IA guardar
   BOT automaticamente una sola vez; informar y permitir reintentar si falla.
   EMPTY suena en cada intento sin balas, no al gastar la ultima; cadencia de
   180 ms tambien para intentos fallidos mientras se mantiene Espacio.
4. Corregir retirada de rocas y recorte cerca de camara para mantener las caras
   visibles hasta salir por abajo. Reservas y clipping con buffers estaticos.
5. Reducir sensores reales de 360 a 180 unidades, autorizado por el usuario.
   DOS neuronal version 8/C*.Q y nativo version 9/native9/NAVIA9.Q nuevos;
   conservar lectores 4/6 y 5/7 con su rango original. Distinguir actores de
   corto alcance para no mezclar experiencias ni pesos con versiones antiguas.
6. Perfil de pantalla completa privado: resolucion de escritorio, salida escalable,
   proporcion conservada; no modificar AppData. Verificar propiedades y captura,
   sin prometer la percepcion del usuario o eliminar bandas de aspecto correctas.
7. Verificar HUD/menus, colisiones, pickup, recarga, muerte retardada y BOT en un
   historial aislado. Contrastar sensores y simulacion Python/DOS de los formatos
   nuevos, comprobar lectores antiguos, compilar ARCADE/NAVIA y probar arranque
   real. Actualizar mapa y submapas con las relaciones verificadas.

## Antecedente: menus y aviso de municion (18/12/2026)

1. Conservar el renderer, las reglas y el formato de puntuaciones. Ampliar
   el menu inicial a INICIO, CONFIGURACION, PUNTUACIONES y EXIT; reutilizar la
   clasificacion de cinco pilotos en una pantalla propia. Flechas/Enter y clic
   deben activar los mismos botones, sin repetir por mantener pulsado.
2. Esc y P abren PAUSA: REANUDAR, CONFIGURACION y SALIR. Salir de la partida
   entra en las tres iniciales y el guardado existente; EXIT del menu inicial
   cierra el programa. Esc/P desde pausa reanudan. Configuracion permite audio
   SI/NO y MANUAL/BOT con los controles existentes, y regresa al origen sin
   reiniciar la partida. Los ajustes son de sesion; no crear otro archivo.
3. Precargar EMPTY como octavo sonido; emitirlo una sola vez cuando un disparo
   real deja el cargador en cero. Conservar recarga, mute, mezcla de cuatro
   voces y entrenamiento/observador sin audio. Probar transiciones, congelacion
   de tiempo/recarga, teclado, clic, puntuaciones, audio y dibujo en DOSBox real,
   ademas del arranque mediante el lanzador habitual.

Estado anterior comprobado: la prueba DOS del juego pasa antes del cambio.
El flujo anterior Esc -> iniciales se sustituye por Esc -> pausa -> Salir ->
iniciales. Las capturas no sustituyen la comprobacion manual de controles y
calidad percibida del sonido.

## Plan previo de audio simultaneo

1. Ampliar `src/sb_dma.h` con cuatro voces: una pista en loop y tres efectos,
   mezclados con aritmetica entera en un buffer DMA auto-init de dos mitades.
   La IRQ rellena la mitad consumida, independientemente de la duracion del render.
2. Precargar musica original sintetizada, disparo y explosion desde recetas de
   `projects/Arcade_IA/audio/sounds.json`. Conservar la demo de un canal.
3. Activar el audio en ARCADE normal, con silencio opcional y prioridad para
   explosiones. No inicializarlo en NAVIA historica ni en el observador --live.
   Verificar mezcla, loop, IRQ continuas y eventos del juego en DOSBox real;
   distinguir esa evidencia de la escucha y de FPS percibidos.

## Audio del juego

Plan de sonidos de interaccion: precargar NAV, CONFIRM y MOVE. Emitir NAV
solo al cambiar de opcion; CONFIRM al aceptar o activar un control. MOVE sera
leve, solo ante desplazamiento real de la nave y como maximo cada 250 ms,
con menor prioridad que disparos y explosiones. Conservar mute y entrenamiento
sin audio, sin cargar archivos durante la partida.

Plan del cambio de pistas: precargar MENUMUS y GAMEMUS; seleccionar la primera
al entrar al menu o terminar la partida y la segunda al iniciar el vuelo.
Conservar la pista de partida en pausa y recordar la seleccion mientras M
esta silenciado, sin lecturas de disco ni reiniciar el mezclador al cambiar.

Hay dos melodias originales precargadas: **MENUMUS** para menu/fin de partida
y **GAMEMUS** para el vuelo. Cada una se repite en loop y el cambio sustituye
solo la voz de fondo, conservando hasta tres efectos simultaneos.
Espacio genera el sonido cuando realmente sale una bala; destruir una roca
roja/amarilla genera BOOM; recibir un impacto genera HIT y morir genera DEATH. Una roca gris absorbe el
disparo sin explosion. Las explosiones tienen prioridad sobre disparos si se
llenan las voces; la musica conserva siempre su voz.

**NAV** suena al cambiar de opcion con las flechas. **CONFIRM** suena al
aceptar una opcion, alternar PERSONA/IA desde Configuracion > IA en pausa, pausar/reanudar, terminar
la partida o guardar un puntaje. Un boton del raton sostenido no repite el
sonido. Al cerrar se dejan 160 ms para que salga la confirmacion de EXIT.

**MOVE** es un ruido suave de 90 ms, con volumen de receta 0.06. Solo suena
cuando cambia la posicion de la nave, como maximo una vez cada 250 ms; no
suena al mantener una flecha contra un limite ni en pausa. Interfaz y movimiento
tienen prioridad 0, disparos 1 y explosiones 2: no interrumpen efectos de combate.

**EMPTY** es un aviso descendente de 160 ms por cada intento de disparar
sin balas. Mantener Espacio repite intentos cada 180 ms; consumir la ultima
bala sigue produciendo SHOT. EMPTY y BOOM tienen prioridad 2, HIT 3 y DEATH 4;
la musica mantiene su voz. M silencia todos estos avisos.

**M** silencia o reactiva la pista del estado actual, incluso si el estado
cambio estando silenciado. La pista de vuelo continua en pausa; la letra M conserva
su funcion al escribir las iniciales. El juego informa en el menu si no pudo
iniciar audio y permite seguir jugando. El entrenamiento y --live no lo usan.
Abrir `projects/Arcade_IA/src/ARCADE.CPP` y pulsar **Ctrl+Shift+B** genera los
WAV desde `projects/Arcade_IA/audio/sounds.json` antes de compilar.
El driver, sus limites y las pruebas se explican en `docs/AUDIO_DOSBOX.md`.

## Bot con sensores alrededor de la nave

BOT usa ocho rayos internos sin dibujarlos en la partida; solo el observador
muestra las lineas. Los nuevos modelos detectan a 180 unidades: C*.Q/version 8
para DOS y NAVIA9.Q/version 9 para el modo numerico. Lectores anteriores 4/6
y 5/7 mantienen 360. No se convierten pesos ni experiencias guardadas.
Configuracion > IA contiene el modelo, su alcance y CARGAR MODELO. Si falta
el seleccionado, informa la causa y permite jugar como PERSONA; no sustituye
una red ausente por una tabla vieja. Los episodios no acreditan calidad.

## Plan previo

1. Crear `projects/Arcade_IA/src/ARCADE.CPP` independiente del visor. Reutilizar
   `projects/Arcade_IA/models/nave.obj` y los helpers de visibilidad/luz de `src/paint_polygons.c`.
2. Crear por coordenadas `projects/Arcade_IA/models/bala.obj` (octaedro, ocho triangulos) y
   `projects/Arcade_IA/models/roca.obj` (octaedro estrellado, veinticuatro triangulos).
   Cargar las tres mallas solo al arrancar.
3. Reservar estaticamente una nave, dieciseis balas, diez rocas y quince
   tramos de suelo. Registrar sus caras una sola vez; ocultar y reutilizar
   las mismas instancias, sin new/delete/malloc/free ni carga durante el vuelo.
4. Proyectar una camara fija desde atras y arriba, dibujar suelo de lineas
   neon con tramos circulares, ordenar caras globalmente y usar dos paginas VGA.
5. Leer pulsacion y liberacion de teclas mediante INT 09h; permitir flechas y
   disparo simultaneos. Restaurar el vector al salir. Flechas izquierda/derecha
   desplazan e inclinan la nave; arriba/abajo avanzan y retroceden dentro de
   limites. Altura sobre el suelo fija; Espacio dispara, P/Esc abren pausa.
6. Simular a pasos fijos con tiempo transcurrido, colisiones barridas, tres
   vidas e invulnerabilidad temporal. Las rocas destruidas se ocultan y
   reaparecen mas adelante usando la misma instancia; cada una da cien puntos.
7. Mostrar carga, menu inicial, marcador, pausa y fin con tres iniciales.
   Anexar cada partida a `projects/Arcade_IA/logs/ARCADE.DAT`, con puntaje, duracion y fecha/hora;
   leer los cinco mejores registros para PUNTUACIONES. Informar errores de escritura.
8. Verificar con Turbo C real: carga, limites, reciclaje, disparo, impactos,
   vidas, pausa, entradas, puntajes en archivo de prueba y dibujo en DOSBox.
   Revisar capturas y actualizar el mapa, conservando los IDs existentes.

## Alcance de la primera version

Juego de esquivar/disparar con perspectiva 3D; no incluye vuelo libre ni
fisica de simulador. La malla neon retrocede para representar avance continuo.
La ordenacion por profundidad es painter, sin z-buffer. Las balas y las rocas
son volumenes 3D; los textos y menus se dibujan como interfaz BGI.

## Ajuste de camara compartida

Plan del ajuste: exponer la inclinacion sobre el eje X en una constante,
subirla a 28 grados y verificar que el reciclaje del suelo siga fuera de
pantalla. ARCADE y la vista 3D de NAVIA usan la misma proyeccion.

En `projects/Arcade_IA/src/ARCADE.CPP`, `CAMERA_PITCH_DEG` controla la inclinacion:
un valor mayor mira mas hacia abajo. El valor actual se consulta en esa constante (se conserva el ajuste del usuario); tras
editarlo hay que recompilar ARCADE y NAVIA. El seno y coseno se calculan
una sola vez al construir la escena. Cambiar mucho el angulo requiere
comprobar de nuevo el margen de reciclaje del suelo.

## Ejecutar y jugar

Para observar la partida exacta que esta entrenando NAVIA, abrir NAVIA mediante
el flujo normal y pulsar **Ctrl+V**. El renderer ARCADE se ejecuta en otra
ventana en modo `--live`, solo lee cuadros y no escribe puntajes ni modelos.
**Esc** cierra el observador; el entrenador recupera su velocidad anterior.
El detalle del intercambio de cuadros y del limite 2x esta en `projects/Arcade_IA/docs/IA_ARCADE.md`.

Abrir `projects/Arcade_IA/src/ARCADE.CPP` y pulsar **Ctrl+Shift+B**. El selector habitual
elige ventana/pantalla completa antes de compilar. No requiere el visor abierto.

| Control | Accion |
| --- | --- |
| Flechas en los menus | Elegir opcion; recorren la lista circularmente |
| Enter / clic izquierdo | Activar el boton elegido / pulsado |
| Izquierda / derecha | Desplazar e inclinar la nave |
| Arriba / abajo | Avanzar / retroceder dentro del area de vuelo |
| Espacio mantenido | Disparar con cadencia limitada |
| P / Esc durante el vuelo | Abrir el menu de pausa |
| P / Esc durante pausa | Reanudar |
| Configuracion > IA > Control | Alternar PERSONA / IA sin reiniciar |
| Configuracion > IA > Cargar modelo | Recargar el modelo seleccionado |
| SALIR en pausa | Finalizar la partida y entrar las iniciales |
| A-Z, Backspace | Escribir o corregir las tres iniciales |
| Enter al finalizar | Guardar; otro Enter vuelve al menu |
| Esc en el menu | Salir |

El inicio ofrece **INICIO**, **CONFIGURACION**, **PUNTUACIONES** y **EXIT**.
PUNTUACIONES conserva la clasificacion de cinco pilotos; Volver o Esc regresa
al menu. La pausa ofrece **REANUDAR**, **CONFIGURACION** y **SALIR**; solo esta
ultima opcion termina la partida para registrar las iniciales. Tras guardar,
Enter regresa al menu como antes. EXIT en el menu cierra el programa.

INICIO pregunta **PERSONA**, **IA** o **VOLVER** antes de comenzar.
Configuracion ofrece **AUDIO SI/NO**, **IA** y **VOLVER**. El submenu IA
contiene **CONTROL PERSONA/IA**, **CARGAR MODELO**, **VOLVER** y los datos del modelo.
Volver o Esc retorna a la pantalla que la abrio; desde una partida vuelve a
PAUSA sin avanzar tiempo, recarga, cuerpos o puntuacion. Conserva la musica
de vuelo. Los ajustes duran la sesion y BOT requiere un modelo valido; si no
lo hay, muestra la causa y mantiene el control manual.

La nave mantiene altura fija. X esta limitado a [-108,108] y Z a [-20,100],
evitando salir por los bordes o subir indefinidamente. Tres colisiones terminan
la partida; cada impacto da 1.4 segundos de invulnerabilidad con parpadeo.
Destruir una roca da cien puntos. Esquivar una roca no quita vidas.

Se pueden destruir las **rojas** y las **amarillas**. Las amarillas son la excepcion
de recarga: al destruir una, el cargador vuelve a tres balas. Las **grises**
son indestructibles y absorben el disparo. Todos los tipos hacen dano al tocar
la nave. Al reaparecer hay 40% rojas, 20% amarillas y 40% grises.
La nave empieza con **tres balas disponibles**; cada disparo real consume una.
Si queda en cero durante **diez segundos de juego**, recupera tres. Pausar
congela la recarga, y alternar MANUAL/IA conserva municion y tiempo restante.
El HUD muestra tres corazones arriba a la izquierda y puntos arriba a la
derecha. Abajo a la izquierda, cada bala se llena/vacia al disparar y aparece
la cuenta atras al agotarse. Abajo a la derecha una red minimalista indica
control IA. La informacion tecnica queda en Configuracion > IA; Tab y R no
actuan sobre el juego.

Una vida verde 3D puede aparecer al faltar vidas, tras intervalos de 35..60
segundos de juego (primer intento a los 35). Recogerla por contacto recupera
una vida hasta tres. Solo hay una reservada; no aparece en el entrenamiento
ni cuenta como obstaculo para los sensores. Su malla tiene 18 vertices y 24 caras.

Un impacto produce HIT y un destello. Al perder la ultima vida se oculta la
nave, suena DEATH y se dibuja una explosion de particulas de 0.85 s. Tras
2.5 s en DYING, con fisica y marcador congelados, PERSONA escribe iniciales;
si la IA pilotaba al morir, se guarda BOT automaticamente una sola vez.
Si falla la escritura, Enter permite reintentar e informa el error.

`projects/Arcade_IA/src/NAVPOL.H` comparte sensores, decisiones y formato del checkpoint
con `projects/Arcade_IA/src/NAVIA.CPP`. El arcade lee `projects/Arcade_IA/logs/ai/NAVIA.Q` o su copia
verificada; no escribe Q, no actualiza sus valores ni toma el bloqueo del
entrenador. Si no hay modelo valido, sigue disponible el control manual.
El entrenamiento en segundo plano puede continuar mientras se juega.
La inferencia DOS se comparte en `projects/Arcade_IA/src/NAVNET.H` y la
nativa en `projects/Arcade_IA/src/NAVFAST.H`. La seleccion se respeta sin
sustituciones silenciosas. Configuracion > IA muestra version y episodios.
La configuracion de capas y vistas esta en `projects/Arcade_IA/docs/IA_ARCADE.md`.
Las reglas del arcade siguen siendo tres vidas y cien puntos por roca;
NAVIA entrena con una vida y cien puntos cada diez rocas. El puntaje arcade
por ello no se compara directamente con los puntos del LOG de entrenamiento.
El limite del marcador es 9 999 999; la velocidad de las rocas aumenta hasta un
maximo. Las colisiones son aproximaciones por esferas con barrido relativo.

## Modelos y reservas

### Ajuste previsto del reciclaje del suelo

Extender una celda (80 unidades) el margen cercano: reciclar desde Z=-170
en vez de -90 y conservar quince tramos para mantener el alcance lejano.
El extremo delantero de cada tramo debe quedar fuera de la pantalla antes
de trasladarlo al fondo; conservar velocidad, separacion y reservas fijas.

| Recurso | Vertices | Caras | Instancias |
| --- | ---: | ---: | ---: |
| `projects/Arcade_IA/models/nave.obj` | 7 | 10 | 1 |
| `projects/Arcade_IA/models/bala.obj` | 6 | 8 | 16 |
| `projects/Arcade_IA/models/roca.obj` | 14 | 24 | 10 |
| `projects/Arcade_IA/models/vida.obj` | 18 | 24 (16 triangulos + 8 cuadrilateros) | 1 |

Las cuatro mallas se leen antes del menu y se comparten entre las instancias.
`buildScene()` registra las 402 caras una sola vez (378 sin la vida en el entorno numerico). `active` oculta una
instancia; `shown` indica si una cara esta visible desde la camara. Destruir
una roca oculta la misma reserva durante un segundo y la devuelve lejos.
Una bala sale del campo, se oculta y queda disponible para el siguiente disparo.
No se vuelve a registrar ninguna cara al reiniciar la partida.
Las rocas se retiran a Z < -220 en el juego y perfiles cortos, conservando
-75 para evaluar perfiles antiguos. Las caras se recortan contra el plano
cercano en lugar de desaparecer cuando cruza un solo vertice.

Quince tramos de suelo de 80 unidades retroceden y, al cruzar Z=-170,
suman la longitud total del circuito. El margen adicional de 80 unidades
deja tambien el extremo delantero fuera de pantalla antes del reciclaje.
Se mantiene el alcance lejano y se dibujan solo lineas.
La simulacion usa pasos de 20 ms y un maximo de seis pasos por cuadro;
el objetivo de presentacion es 25 FPS, sujeto a CPU/emulacion. Una pausa larga
del host descarta tiempo acumulado para evitar saltos y colisiones instantaneas.
La pausa del juego congela simulacion y suelo.

El render usa posiciones y caras persistentes, proyeccion en perspectiva,
descarte posterior y ordenacion global por profundidad media. Reutiliza
`src/paint_polygons.h` mediante `PPOLY.H` y los helpers de
`src/paint_polygons.c`; dibuja directamente las caras conservadas para
superar el limite de 64 poligonos de una escena PPScene sin recrear lotes.
El z-buffer y el recorte de modelos que atraviesen la camara quedan fuera
del alcance: las posiciones y escalas de esta escena los mantienen alejados.

## Puntajes

`projects/Arcade_IA/logs/ARCADE.DAT` se crea al guardar la primera partida y **anexa** un registro
por partida, sin reemplazar el historial. Cada linea contiene:

```text
INICIALES PUNTOS SEGUNDOS AAAA-MM-DD HH:MM:SS
```

Se admiten exactamente tres letras A-Z, siempre en mayusculas. Se leen los
cinco mejores puntajes al arrancar; al guardar se actualiza la tabla en memoria.
No hay acceso a archivos durante el vuelo. Un error de guardado deja la
pantalla de iniciales abierta y permite reintentar con Enter. El historial se
mantiene en `projects/Arcade_IA/logs/` como dato local y no entra al mapa de archivos publicables.
Las fechas corresponden al reloj DOS del entorno donde se ejecuta.

## Verificacion realizada

Menus y aviso de municion (2026-12-18): ARCTEST verifica las cuatro opciones,
pausa con Esc/P, configuracion desde ambos origenes, recarga y tiempo
congelados, reanudacion, clic sin repeticion, salida a iniciales y guardado
sin duplicados. Comprueba EMPTY una sola vez, silencio y sustitucion de
efectos con las tres voces ocupadas. Se rasterizan las pantallas nuevas con
el renderer del juego, conservando las 378 caras y las reglas existentes.
El lanzador habitual con selector llega al menu con audio. Las vistas BGI
se guardaron en `logs/diagnostics/20261218-000918-arcade-menus/` y la captura
de la ventana real en `logs/diagnostics/arcade-menus-live.png`. No acredita
calidad auditiva percibida ni manejo con el teclado fisico.

Rocas y municion (2026-12-14): la suite completa paso 34 pruebas con DOSBox.
El arnes verifica gris indestructible, verde que repone tres balas, bloqueo
al agotar el cargador, diez segundos de recarga solo en PLAYING y esquiva
unica sin premio tras contactos durante la invulnerabilidad. Se conserva
el conteo de caras y el cambio manual/IA sin entrenar desde ARCADE.
La ejecucion del main real en montaje temporal alterno controles y guardo
solo un puntaje de prueba; Q permanecio identico y se restauro INT 09h.
Se reviso `projects/Arcade_IA/logs/captures/20261214-223858-arcade/03d_vuelo_IA.png`: se muestran
rocas rojas/grises, leyenda, balas 0/3, recarga y control IA. Esto no acredita
fluidez percibida ni manejo con teclado fisico.

Margen del suelo (2026-12-14): ARCTEST paso con quince tramos; verifico
reciclaje circular y que el extremo delantero, al alcanzar el limite de
reciclaje, se proyecta mas de ocho pixeles por debajo de la pantalla VGA.
Esto comprueba la geometria del margen; queda la revision visual del usuario.

Control manual/IA (2026-12-14): el arnes ARCTEST verifica cambio de direccion
y disparo segun el controlador activo, conservacion de vida/partida, clic sin
repeticion y checksum Q intacto tras alternar. El lector y la politica se
extraen sin cambios a NAVPOL.H; AITEST sigue verificando el formato existente.
La prueba local `projects/Arcade_IA/logs/verify_arcade_ui.py` ejecuto el main real con modelo
copiado: alterno Tab en ambos sentidos, hizo clic en el boton, continuo el
vuelo con IA y recargo con R. Q permanecio byte a byte identico, y se restauro
el teclado al salir. Capturas revisadas en
`projects/Arcade_IA/logs/captures/20261214-171623-arcade/`. Se probaron mensajes de teclado/mouse
dirigidos al DOSBox de prueba; falta la evaluacion fisica del usuario.

Turbo C++ 3.00 compilo el juego y el arnes `tests/fixtures/ARCTEST.CPP`.
La prueba `tests/test_arcade.py` copia fuentes y modelos a un montaje temporal:
no escribe sobre el historial real. Comprueba limites en las cuatro flechas,
inclinacion, reutilizacion de balas/rocas/suelo, impactos barridos, vidas,
invulnerabilidad, pausa, orden de iniciales, escritura y ranking, ausencia de
duplicado al volver al menu, conservacion de IDs y ocultacion/rasterizado BGI.
Resultado: cero fallos, 378 caras, 573 muestras no negras y avance del reloj
de 100 ms en una espera de 100 ms.

Comando PowerShell desde la raiz:

```powershell
$env:VSBOX_TEST_DOSBOX = '1'
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 -m unittest discover -s tests -p test_arcade.py -v
```

La prueba local `projects/Arcade_IA/logs/verify_arcade_ui.py` ejecuto el `main` real con teclado
emulado mediante mensajes dirigidos exclusivamente a su ventana DOSBox:
PLAY, derecha + disparo mantenidos, pausa, fin, iniciales, guardado, menu y
EXIT. El proceso termino normalmente y restauro INT 09h. Solo se escribio un
registro BOT en un montaje temporal. Se inspeccionaron las cinco pantallas de
`projects/Arcade_IA/logs/captures/20261214-123011-arcade/`. Esto valida el transporte y el resultado
visual capturado, no la sensacion de control con teclado fisico ni la fluidez
percibida. La configuracion de DOSBox del usuario no se modifica.

La suite completa termino con **33 pruebas correctas**, con las integraciones
DOSBox activadas. El mapa se publico y verifico; `git diff --check` no reporto
errores. Se deja compilado el juego final en `logs/build/ACTIVE.EXE`.

## Pantalla completa actual

`config/fullscreen.conf` de VSBOX se aplica solo al modo completo en Windows:
resolucion del escritorio, salida ddraw, aspect=true y sin scaler fijo. No modifica
AppData ni el selector. Conserva la proporcion DOS: pueden quedar bandas en
un monitor ancho. DOSBox 0.74-3 advierte en su manual que el escalado DPI de
Windows puede agrandar salidas escaladas; si el equipo sigue recortando, revisar
la compatibilidad de DPI del ejecutable DOSBox (Application). No se cambia
la configuracion global del equipo automaticamente.

## Validacion del cambio actual

La prueba real `tests/test_arcade.py` comprueba menus, sonidos HIT/DEATH,
EMPTY por intento, HUD por pixeles, la malla verde/recogida/limite de vidas,
retirada tardia, espera de 2.5 s y guardado BOT unico en un archivo temporal.
Conserva el paquete live de 2114 bytes. La prueba neural extensa se ejecuta
en dos pasadas (tabla/red) para respetar el limite de datos de Turbo C;
no se omiten comprobaciones. ARCADE y NAVIA reales conservan -mm.

Capturas BGI reales de menu, configuracion, IA, selector de piloto, juego,
pausa, puntuaciones, iniciales y explosion: logs/diagnostics/20261218-004308-arcade-menus.
No acreditan calidad audible, fluidez percibida ni el encuadre fisico de
pantalla completa. Los modelos anteriores y el marcador desplegado no se
sustituyen al recompilar: el alcance corto necesita entrenar modelos nuevos.

La comprobacion local del perfil DirectDraw obtuvo cliente 1920x1080 para
escritorio 1920x1080 y salida correcta del selector aislado. PrintWindow no
captura de forma fiable su superficie acelerada: no acredita encuadre ni
calidad visual. Se descarto OpenGL porque en esta sesion no completo el arranque.
La suite actual paso 84 pruebas con VSBOX_TEST_DOSBOX=1, incluyendo contraste
fisico/sensores/forward en DOS de las versiones nativas 5, 7 y 9.
Evidencia: logs/diagnostics/arcade_verified_tests.log.

## Antecedente: entrada orbital y horizonte (18/12/2026)

Esta entrada fue reemplazada por la transicion continua descrita al principio.
Se conserva aqui la evidencia de la implementacion anterior.

Inicio > PERSONA/IA entra en INTRO durante cuatro segundos. La nave queda
centrada; el suelo y las rocas avanzan para representar el vuelo. Las rocas
parten de Z=1100 y siguen lejos al habilitar los controles. La camara parte
a 2.4 veces su distancia y 45 grados de giro; se acerca/gira con interpolacion
suave y termina exactamente en la vista definida por CAMERA_PITCH_DEG.
Se conserva el angulo actual del usuario; no se cambia su constante.

Durante INTRO no hay movimiento/disparo del piloto ni decisiones IA,
colisiones, recarga, tiempo de partida o puntuacion. Esc cancela al menu y
restablece la camara; M conserva el silencio. startGame de NAVIA sigue
inmediato, con sus posiciones originales; el observador no recibe INTRO.
Proyeccion y recorte cercano usan la misma base cuando la camara orbita.
El vuelo normal conserva el calculo de proyeccion anterior.

Se retiraron las dos lineas decorativas fijas en Y=58/60. La rejilla conserva
sus travesanos proyectados en perspectiva. La prueba DOS comprueba bloqueo
manual/IA, avance del decorado, tiempo, cancelacion, coincidencia de la camara
final y recorte de una cara con camara girada. Capturas BGI en 0/1/2/3/4 s:
logs/diagnostics/20261218-012447-arcade-intro. No prueban fluidez percibida.

Verificacion de esta revision: 84 pruebas aprobadas con VSBOX_TEST_DOSBOX=1
(logs/diagnostics/arcade_intro_tests.log), mas la comprobacion de clipping
con camara girada y 14 pruebas del publicador de mapas. ARCADE y NAVIA
compilados mediante el lanzador real; RESULT.DAT=OK. El EXE final de
logs/build/ACTIVE.EXE corresponde a ARCADE.

## Piloto N/v13 y diagnostico de detecciones

N conserva siete rayos de 180: tres paralelos frontales, dos diagonales y dos
laterales. No observa atras y solo acciona izquierda/derecha y disparo. Esta
restriccion corresponde al modelo N; persona y redes M/L conservan sus controles.
F3 dibuja el impacto, la envolvente objeto+nave y una linea hasta el objeto que
activo cada rayo. En M/L, la deteccion de un sector apunta al objeto real y el eje
se muestra gris: no representa una interseccion de rayo fino. La colision fisica
sigue siendo la esfera original; el diagnostico solo dibuja con F3 activo.
Se requiere recompilar para cargar N. Esta revision no se compilo ni probo.

## Laboratorio y F6

F6 oculta carretera, mallas y HUD durante partida/pausa; conserva raycasts y
hitboxes. No pausa la fisica. Cian indica la esfera/rayo fisico, amarillo la
prediccion del sensor y rojo el contacto actual calculado con sweptHit.
ARCADE --debug usa vista cenital X/Z sin perspectiva y permite colocar nave/rocas
en escenas congeladas. La nave solo tiene un segmento lateral de movimiento;
F7 avanza un paso, F8 guarda BMP y medidas. El radio editado tambien cambia
la escala de la malla. Uso y contraste DOS/NumPy en
[DEPURACION_GEOMETRIA.md](DEPURACION_GEOMETRIA.md).
Esta revision corrige la tangencia numerica de N sin cambiar sus dimensiones,
modelos ni hitboxes reales; compila el juego y verifica capturas controladas.
