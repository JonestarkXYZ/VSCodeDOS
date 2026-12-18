@ECHO OFF
CLS

IF NOT EXIST C:\TURBOC3\EXECUTE MD C:\TURBOC3\EXECUTE
IF NOT EXIST C:\logs MD C:\logs
IF NOT EXIST C:\logs\build MD C:\logs\build
IF NOT EXIST C:\TURBOC3\BUILD MD C:\TURBOC3\BUILD
IF EXIST C:\TURBOC3\BUILD\RESULT.DAT DEL C:\TURBOC3\BUILD\RESULT.DAT

REM Validar parametros recibidos desde DOSBox/VSCode:
REM %1 = carpeta relativa, %2 = nombre sin extension, %3 = extension.
REM %4 = CHECK o RUN opcional; %5 = modulo optativo relativo a TURBOC3.
IF "%1"=="" GOTO USAGE
IF "%2"=="" GOTO USAGE
IF "%3"=="" GOTO USAGE

REM Mantener el perfil de audio dentro del BAT: no agotar los -c de DOSBox.
REM Solo el lanzador de un programa con SBDMA.H activa esta sesion privada.
IF NOT "%VSBOX_SB16%"=="1" GOTO AUDIOREADY
CONFIG -set "sblaster sbtype=sb16"
CONFIG -set "sblaster sbbase=220"
CONFIG -set "sblaster irq=7"
CONFIG -set "sblaster dma=1"
:AUDIOREADY

REM Limpiar solo la salida del archivo actual para no borrar otros builds.
IF EXIST C:\TURBOC3\EXECUTE\%2.EXE DEL C:\TURBOC3\EXECUTE\%2.EXE >NUL
IF EXIST C:\TURBOC3\EXECUTE\%2.OBJ DEL C:\TURBOC3\EXECUTE\%2.OBJ >NUL

ECHO =-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-= INICIO =-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-= > C:\logs\OUTPUT.LOG
ECHO. >> C:\logs\OUTPUT.LOG

REM DOSDATE.C es codigo propio versionado en tools; se compila temporalmente.
IF EXIST C:\logs\DATETIME.DAT DEL C:\logs\DATETIME.DAT >NUL
IF EXIST C:\tools\DOSDATE.C TCC.EXE -IC:\TURBOC3\INCLUDE -LC:\TURBOC3\LIB -nC:\TURBOC3\BUILD C:\tools\DOSDATE.C >NUL
IF EXIST C:\TURBOC3\BUILD\DOSDATE.EXE C:\TURBOC3\BUILD\DOSDATE.EXE
IF EXIST C:\logs\DATETIME.DAT TYPE C:\logs\DATETIME.DAT >> C:\logs\OUTPUT.LOG
IF NOT EXIST C:\logs\DATETIME.DAT ECHO FECHA/HORA ............: no registrada por RUN.BAT >> C:\logs\OUTPUT.LOG
ECHO. >> C:\logs\OUTPUT.LOG

ECHO FILE PATH .............: C:\%1 >> C:\logs\OUTPUT.LOG
ECHO FILE NAME .............: %2 >> C:\logs\OUTPUT.LOG
ECHO FILE EXTENSION ........: %3 >> C:\logs\OUTPUT.LOG
ECHO FILE FULLPATH .........: C:\%1\%2%3 >> C:\logs\OUTPUT.LOG
ECHO. >> C:\logs\OUTPUT.LOG

ECHO =============================== COMPILANDO =============================== >> C:\logs\OUTPUT.LOG

REM Compilar usando INCLUDE, LIB y salida en EXECUTE.
REM C:\projects\3D permite compartir TRIGLUT.H entre todos los ejemplos 3D.
REM D: contiene los headers locales de la carpeta original del fuente.
REM %5 es el modulo optativo preparado por build.py; vacio en otros fuentes.
REM VSBOX_CFLAGS selecciona -mm solo si el fuente declara VSBOX_MEDIUM_MODEL.
REM Acortar rutas evita truncar la linea de argumentos DOS al anadir un modulo.
CD C:\TURBOC3
PATH C:\TURBOC3\BIN;%PATH%
BIN\TCC.EXE %VSBOX_CFLAGS% -IINCLUDE;..\projects\3D;BUILD;D:\ -LLIB -nEXECUTE C:\%1\%2%3 %5 GRAPHICS.LIB >> C:\logs\OUTPUT.LOG
IF ERRORLEVEL 1 GOTO ERROR

REM Verificar si el EXE fue creado
IF NOT EXIST C:\TURBOC3\EXECUTE\%2.EXE GOTO ERROR
REM Conservar el ultimo EXE valido antes de CHECK o de ejecutar el programa.
COPY /B C:\TURBOC3\EXECUTE\%2.EXE C:\logs\build\%2.EXE >NUL
IF ERRORLEVEL 1 GOTO ERROR
IF NOT EXIST C:\logs\build\%2.EXE GOTO ERROR
ECHO Copia del ultimo .EXE: C:\logs\build\%2.EXE >> C:\logs\OUTPUT.LOG
REM El lanzador comprueba esta marca porque DOSBox no propaga el fallo de TCC.
ECHO OK > C:\TURBOC3\BUILD\RESULT.DAT
IF "%4"=="CHECK" GOTO END

ECHO Archivo compilado .EXE guardado en C:\TURBOC3\EXECUTE\%2.EXE >> C:\logs\OUTPUT.LOG
ECHO. >> C:\logs\OUTPUT.LOG

REM Ejecutar desde C:\TURBOC3 para que rutas relativas como "BGI" funcionen.
CD C:\TURBOC3
CLS
C:\TURBOC3\EXECUTE\%2.EXE
GOTO END

:USAGE
  ECHO Uso: RUN.BAT CARPETA_RELATIVA NOMBRE EXTENSION > C:\logs\OUTPUT.LOG
  ECHO Ejemplo: RUN.BAT TURBOC3\BUILD ACTIVE .C >> C:\logs\OUTPUT.LOG
  GOTO END

:ERROR
  ECHO =================================== ERROR =================================== >> C:\logs\OUTPUT.LOG
  ECHO. >> C:\logs\OUTPUT.LOG
  ECHO --- NO SE PUDO COMPILAR EL ARCHIVO --- >> C:\logs\OUTPUT.LOG
  ECHO. >> C:\logs\OUTPUT.LOG
  GOTO END

:END
  ECHO =================================== END =================================== >> C:\logs\OUTPUT.LOG
  ECHO. >> C:\logs\OUTPUT.LOG
  ECHO. >> C:\logs\OUTPUT.LOG
  ECHO. >> C:\logs\OUTPUT.LOG
  ECHO. >> C:\logs\OUTPUT.LOG

  REM Agregar log al final
  TYPE C:\logs\OUTPUT.LOG >> C:\logs\LOG.LOG
  EXIT
