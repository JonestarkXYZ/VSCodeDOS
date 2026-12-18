# Plan previo: red normalizada en [-1,+1]

## Alcance

Aplicar el rango a las senales neuronales reales: entradas, activaciones de
capas, salidas, pesos y sesgos. Los contadores, indices, coordenadas fisicas y
metricas acumuladas conservan sus unidades. Mantener las diez acciones Q,
interfaz DOS, curriculum y observador existentes.

## Implementacion prevista

1. Tras cada suma ponderada completa usar h(s)=s/(1+abs(s)), sin normalizar
   cada sumando por separado. Conserva signo y orden; no requiere exponenciales
   en DOS. Limitar parametros a [-1,1] y comprobar entradas finitas/en rango.
2. Corregir retropropagacion con h'(s)=(1-abs(h(s)))^2. Representar Q como
   z=h(Q/8). Objetivo Double DQN: h(r/8+gamma*h_inversa(z_siguiente));
   h_inversa(z)=z/(1-abs(z)). Asi no se recorta la recompensa ni se suma una
   recompensa fisica a un valor comprimido. Objetivos y salidas quedan acotados.
3. Versionar: DOS 16 entradas NAVNN04/version 6 y B*.Q; Python/ARCADE 32
   entradas NAVNN05/version 7 y NAVIA7.Q, con estado en logs/ai/native7.
   Mantener lectores antiguos para evaluacion, sin convertir ni sobrescribir
   S*.Q, NAVIA5.Q o el entrenamiento native anterior. No desplegar sin holdout.
4. Actualizar lectores, seleccion y coordinador; comprobar limites extremos,
   gradiente numerico, persistencia y paridad Python/DOS. Las experiencias
   siguen conteniendo estados/acciones/recompensas originales.
5. Compilar NAVIA/ARCADE, ejecutar pruebas pertinentes y publicar/verificar mapa.

El rango no convierte los valores Q en probabilidades ni cambia la politica
a cinco teclas independientes. La normalizacion se aplica al calculo, no solo
al dibujo del panel.


## Resultado aplicado y comprobado

La implementacion esta en `projects/Arcade_IA/src/NAVNET.H`,
`projects/Arcade_IA/src/NAVIA.CPP`, `projects/Arcade_IA/src/NAVFAST.H` y
`projects/Arcade_IA/tools/ai/network.py`. El coordinador NAVCOOR4 identifica
la version normalizada; las experiencias originales no cambian de estructura.
Los parametros invalidos se rechazan antes de sustituir un modelo guardado.

- 67 pruebas aprobadas con VSBOX_TEST_DOSBOX=1, sin omisiones. Incluyen
  diferencias finitas del gradiente en Python y Turbo C, redes extremas,
  capas/pesos/sesgos dentro del rango, guardado y reanudacion exacta,
  paridad Python/DOS, lectura antigua y varios actores. Log: logs/tests-range.log.
- Compilacion real de NAVIA y ARCADE mediante tools/build.py, RESULT.DAT=OK.
- Entrenamiento numerico aislado real: 16416 decisiones y 963 ajustes; completo
  vacio, verdes, rojos e indestructibles y entro en mixto. Parametro absoluto
  maximo 0.624545; activacion maxima en el lote de comprobacion 0.999237.
  Se verificaron intactos nueve archivos anteriores de modelos/configuracion.
  Evidencia: logs/diagnostics/20261217-122932-range-training/RANGE.json.
  Esta prueba valida el calculo y la persistencia; no acredita que el candidato
  juegue mejor que el modelo desplegado. El candidato no se desplego.

## Uso vigente: sensores cortos (18/12/2026)

Abrir `projects/Arcade_IA/src/NAVIA.CPP` y Ctrl+Shift+B. Un nuevo entrenamiento
visual actual usa L*.Q/version 11 (NAVNN09), 21 entradas y cinco teclas
independientes. Sus sectores cubren 360 grados y distinguen vidas; entrena
desde el principio con mezcla, tres vidas y eventos reales de dano/curacion,
segun [IA_ARCADE.md](IA_ARCADE.md). K*.Q/version 10 conserva rayos y codificacion
anteriores, con continuacion explicita `--train-v10 N`. Los C*.Q/version 8
(NAVNN06) descritos en esta seccion son anteriores y conservan su CUR; S*.Q/version 4
y B*.Q/version 6 siguen disponibles para
lectura/evaluacion. El panel de configuracion indica el rango [-1,+1].
El modo Python usa por defecto logs/ai/native9 (NAVNN07/version 9, NAVIA9.Q). Seleccionar una carpeta antigua
con LAST version 5/7 para entrenar informa incompatibilidad y conserva el archivo;
los lectores siguen pudiendo evaluarlo sin cambiar su calculo original.

Para C/v8 y el motor Python, las salidas siguen siendo diez valores Q normalizados, no probabilidades ni
cinco teclas independientes. Las metricas fisicas, indices y contadores mantienen
sus unidades; por ejemplo una recompensa acumulada o una coordenada puede
superar 1. La recompensa por transicion y el objetivo del panel neural se
muestran en su escala comprimida; el acumulado R permanece como metrica real.

Los raycasts nuevos miden 180 unidades. Los lectores anteriores conservan 360.
El coordinador NAVCOOR5 y los lotes NAVEXP04 separan las experiencias nuevas;
no se mezclan pesos, replay, snapshots ni curriculum de ambos perfiles.
Las mediciones y versiones de las secciones anteriores son antecedentes del
cambio de rango, no resultados del perfil corto.
