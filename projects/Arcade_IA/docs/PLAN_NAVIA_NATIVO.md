# NAVIA: entrenamiento numerico y curriculum controlado

Plan autorizado el 16-12-2026, antes de modificar el runtime.

1. Conservar NAVIA02/NAVNN02, NET.CFG, S*.Q y sus respaldos. El nuevo formato
   NAVNN03/version 5 guarda entradas continuas y no reinterpreta pesos antiguos.
2. Entrenar sin BGI ni DOSBox mediante Python local y NumPy. Simular pasos de
   20 ms y decisiones de seis pasos, colisiones barridas, tres vidas, municion,
   recarga y puntos por roca, como ARCADE. Comprobar casos comunes contra DOS.
3. Mezclar ejercicios de disparo, verdes, blindadas, recarga, bordes y velocidad
   con partidas normales. Evaluacion y holdout solo usan partidas normales y
   semillas separadas; no modificar fisica para facilitar una recompensa.
4. Usar distancias continuas, posicion, tipos, municion, tiempos, vidas y accion
   previa. Double DQN, replay ampliado y persistente, optimizador por lotes,
   red objetivo y RNG persistentes; recompensas ligadas a puntos y supervivencia.
5. Separar ultimo candidato y mejor validado, guardar de forma atomica, comparar
   sobre las mismas semillas, detener degradacion y exportar a DOS solo mediante
   promocion explicita o automatica habilitada en config y condicionada al
   holdout. Conservar respaldos y registrar calidad y rendimiento.
6. Ctrl+Shift+B sobre NAVIA abre entrenamiento de consola. El juego sigue siendo
   ARCADE; R recarga el modelo desplegado. Conservar el entrenador DOS historico
   mediante una opcion explicita para compatibilidad y pruebas.
7. Probar roundtrip/reanudacion, rechazo de formatos, sensores, causalidad de
   ejercicios, fisica compartida por contrato e inferencia Python/DOS; medir
   decisiones/segundo. Actualizar guia y mapa con relaciones verificadas.

La velocidad numerica no demuestra calidad de juego. Cambiar las observaciones
requiere un aprendizaje nuevo; los modelos anteriores permanecen disponibles.

Implementado y comprobado en Windows/DOSBox el 16-12-2026. La verificacion en
Linux queda pendiente de un entorno Linux real; ver projects/Arcade_IA/docs/ENTRENAMIENTO_NAVIA.md.
