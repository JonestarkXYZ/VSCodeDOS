# Vuelo 3D e IA P/v14

Actualizaci?n: R/v15 a?ade tres coordenadas de proximidad con transferencia
conservadora desde P14. Ver projects/Arcade_IA/docs/PROXIMIDAD_IA.md.
El contrato P14 descrito aqu? sigue disponible mediante --native-v14.

Plan de implementación: conservar L/M/N y sus partidas clásicas; añadir P/v14
para movimiento X/Z, profundidad Y, límite circular de radio 120 y escudo.

- Sensores: 17 rayos tridimensionales de alcance 360, sin rayos traseros:
  centro, alas, extremos superior/inferior, ocho diagonales delanteras y cuatro
  laterales en X/Z. Intersección exacta rayo/esfera con radio de roca + nave.
  La puntería usa además un rayo fino desde la salida del cañón, sin inflar rocas.
- Contrato aislado NAVNN12/version 14: 48 entradas, seis teclas W/A/S/D/espacio/G
  y un valor interno. Entrenador numérico sin ventanas, replay y guardado completo,
  ejercicios X/Z y evaluación sin exploración; modelos anteriores no se migran.
- Audio: efecto de adquisición de objetivo y melodía PCM precalculada después
  de la explosión final. Cuatro fases de marcador en pantalla; no bloquear el juego.

Verificación prevista: geometría DOS/NumPy y controles, disparos/escudo/recogidas,
checkpoint y exportación, compilación Turbo C y captura BGI del marcador.
La verificación funcional no acredita la calidad de una política sin entrenarla.

## Disposici?n del modelo

P*.Q usa NAVNN12/version 14, cabecera de 46 bytes y pesos float32 acotados,
softsign, hasta tres capas de 16 neuronas. Las salidas positivas activan
W/A/S/D/espacio/G (bits 1/2/4/8/16/32); el s?ptimo escalar es V interno.
Los ejes opuestos se proyectan para conservar una zona de reposo.

Entradas 0..33: 17 parejas proximidad/tipo. Centro, alas y cabina inferior/superior
son paralelos +Y; siguen cuatro diagonales frontales axiales, cuatro en las
esquinas y cuatro laterales del plano X/Z. Alcance 360; sin rayos hacia -Y.
Se usan esferas de radio objeto+11 para anticipar colisi?n, sin ampliar la
hitbox real. Los or?genes del casco son nominales; el banking es visual.
Tipos: libre -1, rojo 0, amarillo -0.5, blindado 0.5, vida 1, energ?a 0.75.

Entradas 34..47: X/120, Z/120, radio/120, munici?n [-1,1], recarga/10,
pausa de disparo/0.18, vidas/3, invulnerabilidad/1.4, carga de escudo, escudo
activo, velocidad/160, tipo apuntado, distancia apuntada/650, espera de energ?a/14.
Todo se limita a [-1,1]. Apuntar usa radio f?sico sin inflar, con origen Y+19.

## Comprobaci?n realizada

- Contraste Turbo C/NumPy: 12 escenas por cinco decisiones, 48 entradas,
  seis salidas, controles, c?mara, disparos, da?os, escudo, vida y energ?a.
- Replay, actualizaci?n de pesos, exportaci?n, cat?logo, rechazo de N y
  continuaci?n exacta de escenas/RNG/aprendiz comprobados en montaje aislado.
- ARCADE: regresi?n de tres fases y capturas BGI de los cuatro marcadores,
  F3 y F6. Audio: adquisici?n sin repetici?n y despedida antes de iniciales.
- Compilaci?n oficial ARCADE/NAVIA. NAVIA cl?sico compacta expresiones/literales
  con pragmas Turbo C. Las pruebas antiguas KEYTEST/SECTEST/AITEST que incluyen
  todo NAVIA exceden sus tablas; el mismo l?mite se reproduce con el commit anterior 2000eee
  en KEYTEST. No se usa ese fallo como evidencia sobre la pol?tica P.

No se ejecut? una tanda larga ni se valor? auditivamente la melod?a. Se conserva
la evaluaci?n de 60 segundos como m?trica, no como promesa de calidad futura.
