# Plan de entrenamiento rapido y dirigido de NAVIA

Solicitud: ejecutar el aprendizaje sin ventanas, centralizar las experiencias,
ampliar la memoria y practicar encuentros controlados. No ejecutar pruebas,
compilaciones, benchmarks ni entrenamientos durante esta implementacion: la
validacion funcional y de comportamiento la realizara el usuario.

## Cambios previstos

1. Incorporar L/v11 al simulador y al aprendiz nativo existentes: 21 entradas,
   cinco teclas independientes y valor interno; sectores, vidas recuperables,
   puntuacion y recompensas compatibles con el entrenador DOS. Conservar los
   formatos anteriores y permitir importar explicitamente un L*.Q existente.
2. Usar un aprendiz central con simulacion numerica por lotes, replay amplio,
   actualizaciones ligadas a transiciones y evaluacion sin exploracion. Guardar
   pesos, red objetivo, memoria, RNG, escenas y progreso para reanudar.
3. Introducir ejercicios de paredes/esquinas, esquiva, punteria/recarga y mezcla,
   con posiciones variables y partidas mixtas presentes desde el inicio. Medir
   resultados de cada habilidad antes de progresar; mantener validacion normal
   y holdout independientes. Registrar bloqueo en paredes, inversiones y teclas.
4. Abrir el entrenador nativo por defecto al ejecutar NAVIA desde VSCode. Mantener
   --legacy para la interfaz DOS historica y --native-v9 para el flujo anterior.
   El entrenamiento nuevo no usa renderer ni limita su velocidad por observador.
   Las evaluaciones numericas son explicitas y usan epsilon cero.
5. Optimizar el flujo DOS conservado: nucleo dinamico solo en entrenamiento,
   trazas de actores solo al dibujar y geometria de sectores calculada una vez
   por observacion. Conservar bloqueos, transacciones y recibos existentes.
6. Actualizar guia, configuracion y mapa de archivos/conexiones verificadas.

## Criterios y limites

- Separar los resultados nuevos en logs/ai/native11; no reinterpretar v9/K/v10.
- Un cambio en la actualizacion por lotes no equivale a SGD online en el mismo
  orden. Mantener el objetivo Q, acotacion y coeficientes de L/v11 y documentar
  la diferencia. No prometer convergencia ni una multiplicacion de rendimiento.
- Ampliar replay en Python; no intentar reservar megabytes dentro de Turbo C.
- No premiar permanecer siempre en el centro ni imponer un piloto por reglas.
  Los ejercicios permiten aprender a salir de paredes sin sustituir la politica.
- Exportar con cabecera NAVNN09 y checksum existente. Desplegar solo un candidato
  aprobado por validacion y holdout, conservando respaldos del modelo anterior.
- No ejecutar comprobaciones funcionales por peticion del usuario. Publicar el
  mapa significa generar documentacion; no acredita pruebas aprobadas.

## Decision de compatibilidad del juego

La simulacion nueva cuenta cien puntos por roca, igual que ARCADE, de modo que
la velocidad de obstaculos progresa con el puntaje real del juego. El antiguo
NAVIA DOS contaba cien puntos cada diez rocas. Su recompensa espaciada de +2
cada diez destrucciones se conserva aparte del puntaje; el formato L/v11 no
cambia. Esta diferencia intencional requiere validacion manual contra ARCADE.

## Informe al finalizar

Mostrar y guardar un resumen de la red actual y del mejor candidato: puntaje
medio, mediana, minimo y maximo observados, cantidad de partidas, limite de
tiempo, supervivencia y bloqueo en paredes. Informar las habilidades pendientes,
la aprobacion de validacion/holdout y si ARCADE usa ese candidato. El maximo
observado no es un techo garantizado ni una prediccion para partidas ilimitadas.
Al parar antes de evaluar, indicar que los datos son anteriores o que faltan;
no atribuir al aprendiz actual los resultados del mejor historico. No ejecutar
pruebas ni entrenamientos durante esta modificacion.

## Progreso de consola sin acumulacion

Mostrar el step de esta ejecucion, objetivo y porcentaje, ademas de decisiones
historicas, episodios, velocidad, exploracion, fase y ultima evaluacion. Refrescar
un mismo panel como maximo una vez por segundo; indicar cuando se evalua o guarda.
Con --episodes, el porcentaje corresponde a episodios; con cero, indicar que no
hay limite. Separar el redibujado de consola del registro de texto cada cinco
segundos. En salidas redirigidas o ejecucion en segundo plano, escribir texto
normal sin controles de terminal. Conservar el informe final y los checkpoints.
No ejecutar pruebas ni entrenamientos durante este cambio.
