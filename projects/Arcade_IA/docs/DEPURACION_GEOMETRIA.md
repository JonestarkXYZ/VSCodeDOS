# Laboratorio de raycasts y hitboxes de ARCADE

Desde la raiz de VSBOX:

```powershell
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/debug_arcade.py
```

Compila ARCADE real con Turbo C (-mm) y abre DOSBox con una escena congelada,
sin cargar red, entrenar ni guardar puntajes. La camara del laboratorio mira
desde arriba: planta X/Z sin perspectiva, con la misma escala en ambos ejes.
La altura Y sigue interviniendo en las colisiones y aparece en las coordenadas.
El recorrido permitido de la nave es una linea lateral con topes, no un rectangulo.
La terminal indica una carpeta
logs/diagnostics/geometry-* que contiene SCENE.INI. Editar esa copia y pulsar F5
permite introducir posiciones exactas. config/DEBUG.INI es la plantilla original.
--scene permite elegir otra plantilla. El laboratorio tambien existe como
ARCADE.EXE --debug archivo.INI; --debug-capture guarda BMP/LOG y termina.

## Controles

| Tecla | Funcion |
| --- | --- |
| A / D | Mover la nave solo en X, limitada a [-108,108], Y=5 y Z=0 |
| N | Crear roca en la ranura seleccionada |
| Tab | Seleccionar otra de las diez ranuras de roca |
| Flechas izquierda/derecha | Mover roca en X |
| Flechas arriba/abajo | Mover roca en Z |
| RePag / AvPag | Mover roca en Y |
| + / - | Ajustar radio y escala de la malla conjuntamente |
| Shift | Movimiento fino de 0.1 en vez de 2 unidades |
| 1 / 2 / 3 | Roca roja / amarilla / indestructible |
| Supr | Desactivar roca seleccionada |
| F3 | Alternar dibujo de sensores |
| F5 | Recargar el archivo exacto de escena |
| F6 | Ocultar carretera, mallas y HUD; conservar sensores/hitboxes |
| F7 | Avanzar una sola vez la fisica real de 20 ms |
| F8 | Guardar BMP del framebuffer BGI y LOG numerico junto al INI |
| Esc | Cerrar el laboratorio |

F6 tambien funciona durante una partida o pausa normal. Alli no congela el
tiempo: solamente cambia el dibujo. El laboratorio no avanza por reloj del host.

## Archivo de escena

```ini
ship = 0
profile = 13
geometry_only = 1
# indice X Y Z radio tipo
rock = 0 35 5 70 15 2
```

profile=13 usa los siete rayos N; profile=12 reproduce los sectores y alas M
anteriores. Ninguna opcion carga pesos ni cambia sus contratos. El radio es
fisico y determina una escala uniforme de la misma malla usada en juego.

## Lo que indica cada color

- Cian: hitbox fisica y rayo fino que la intersecta. Verde: rayo fino libre.
- Amarillo punteado/cruz: distancia predictiva que recibe la red. Usa radio
  objeto+nave11 en N; las alas M conservan ademas ocho unidades de margen.
- Gris: esfera ampliada que explica la prediccion. No es otra hitbox fisica.
- Rojo: contacto actual entre esferas fisicas, calculado con sweptHit. Una
  deteccion lejana no equivale a contacto. En M/L el sector tambien conserva
  su apertura; su eje gris no es un rayo fino.

Ejemplo reproducido: nave (0,5,0), roca (35,5,70), radio15 y ala derecha en
(14.56,5,-9.36). Separacion transversal=20.44: el rayo fino pasa fuera de la
esfera de radio15. El sensor N detecta la esfera ampliada de radio26 a
79.36-sqrt(26^2-20.44^2)=63.2912 unidades. No hay contacto actual.

Se corrigio ademas un falso libre en tangencia: las direcciones diagonales
decimales no son exactamente unitarias y el redondeo podia descartar un origen
que ya estaba sobre la esfera. sphereRayEntry usa proyeccion normalizada en
doble precision y comprueba primero el origen dentro/en la esfera. NumPy hace
el mismo calculo y entrega las mismas entradas float32; no cambia el formato N.

## Comprobacion reproducible

```powershell
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/debug_arcade.py --suite
```

Genera catorce escenas/capturas reales: doce N (lejano, desplazado, con mallas,
contacto, tangencia, separacion, altura, limite X, origen dentro, rayo tangente,
objeto posterior y oclusion) y dos M. Contrasta todos los rayos N y las dos alas
M con una cuadratica independiente float64 y con SectorBatch.inputs. RESULTADO.json
registra discrepancias y error maximo; BMP/PNG provienen del framebuffer BGI.

Las pruebas focalizadas test_arcade_geometry.py verifican tres regresiones sin
aprender. El arnes ARCTEST verifica F6 y las reglas de juego sin incluir el editor,
para conservar el limite DGROUP de Turbo C; el editor completo se prueba aparte
con el ARCADE real y --suite. Ambos ejecutables conservan -mm.

Estas comprobaciones acreditan las escenas medidas, no calidad de aprendizaje,
fluidez perceptual ni cualquier geometria futura. Los modelos guardados se conservan.
