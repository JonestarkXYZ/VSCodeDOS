# Plan: detector de proximidad R/v15

1. Añadir una esfera sensora centrada en la nave de radio 3 * radio_nave
   (33 unidades actualmente). Solo detecta asteroides; no modifica colisiones,
   daño, balas ni pickups. Elegir la superficie de asteroide más próxima entre
   las que intersectan la esfera, con desempate por índice.
2. Conservar las 48 entradas de P/v14 y añadir posición relativa X/Y/Z del
   centro detectado, dividida por 120; (0,0,0) significa ausencia. Mantener
   protocolo nuevo NAVNN13/version15/R*.Q con 51 entradas y seis controles.
3. Premiar aumento de separación transversal X/Z causado por el movimiento
   de la nave, manteniendo fijo el asteroide anterior. Solo ante un asteroide
   aún delantero, próximo al corredor de colisión y activo. Acercarse resta;
   esperar, destruirlo o dejarlo pasar no generan este premio. Conservar daño
   y muerte como penalizaciones principales.
4. Transferir P14 a R15 copiando pesos y añadiendo tres columnas cero antes
   del sesgo: misma política inicial. No reinterpretar replay ni evaluaciones
   de 48 entradas; iniciar memoria nueva y conservar P14 más respaldo.
5. Dibujar el detector/objetivo en F3/F6; verificar geometría DOS/NumPy,
   recompensa causal, transferencia, persistencia y compilación. Actualizar mapas.

La comprobación funcional no prueba que la política mejorará sin entrenar y
evaluar la versión ampliada. Una esfera de radio 33 es una alerta cercana;
se mantienen los 17 rayos para anticipar obstáculos más lejanos.

## Uso y compatibilidad

El arranque habitual usa [native15] de config/navia.ini y logs/ai/native15.
En terminal elegir **Continuar una IA guardada**. La ampliaci?n P14 -> R15
se admite desde NPZ o Q: copia capas/objetivo y sesgos, a?ade tres columnas
cero a la primera capa y conserva contadores. Replay y evaluaciones se renuevan
porque no contienen las coordenadas originales; P14 queda en native14.
`--native-v14` conserva el perfil anterior. `--new` crea una red R15 desde cero.
La configuraci?n conserva nueve horas y guardado con Ctrl+C/--stop.

Las entradas 48/49/50 son X/Y/Z relativos divididos por 120, limitados a [-1,1].
Sin detecci?n se entrega cero. El caso excepcional de centros coincidentes tambi?n
tiene vector cero; los rayos y la colisi?n real siguen presentes. La esfera incluye
asteroides por detr?s y no detecta pickups. El incentivo extra se limita al
corredor de riesgo delantero: |XZ| < radio_roca + 11 + 8. Ganar separaci?n X/Z
manteniendo fija la roca paga hasta 0.08 por decisi?n; acercarse resta la misma
cantidad. No hay premio extra por esperar o destruirla. La gu?a de entrenamiento
prioriza esta proximidad sobre alinearse para disparar; ARCADE usa ?nicamente
la red, sin maniobra autom?tica adicional.

F3/F6: esfera azul de radio33; segmento rojo hasta el centro elegido. La hitbox
f?sica mantiene radio11, los raycasts anteriores y los controles no cambian.

## Comprobaciones

- Caso (33,0,33), radio15: ninguno de los 17 rayos ve la roca, el detector
  s? la ve y no produce da?o. Tangencia a48 y exclusi?n a48.001 comprobadas.
- DOS y NumPy contrastan P14 y R15, sus entradas, salidas y f?sica en 15
  escenas por cinco decisiones. Selecci?n estable y pickups excluidos.
- Premio positivo al apartarse, negativo al acercarse, cero por avance autom?tico,
  roca ya pasada o destruida. Transferencia mantiene decisiones y abre replay nuevo.
- Exportaci?n, cat?logo, continuaci?n y compilaciones oficiales se verifican.

Estas comprobaciones funcionales no demuestran una menor tasa de colisiones
sin una nueva tanda y evaluaci?n. Se conserva la ?ltima P14 como referencia.

Fuentes: projects/Arcade_IA/src/NAV3D.H,
projects/Arcade_IA/tools/ai/flight_environment.py,
projects/Arcade_IA/tools/ai/flight_network.py y
projects/Arcade_IA/tools/ai/train_flight.py.
Pruebas: tests/test_arcade_proximity.py y tests/test_arcade_flight.py.

ARCADE compila solo inferencia: inicializaci?n de redes, valor TD y
backpropagaci?n exclusivos del aprendiz quedan bajo NAVIA_LEGACY. As? el
arn?s gr?fico vuelve a compilar con las reservas y el modelo medium originales.
Se conservan esas funciones en el entrenador DOS.
