# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Publica o valida el mapa documental; no ejecuta código dentro de .agents."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / ".agents"
EXCLUDED = {".git", ".agents", "TURBOC3", "Turbo.C.3.2", "test", "__pycache__",
            "dist", ".venv", "venv"}
# Mantener excluidos tambien los nombres historicos y las salidas internas de SDL.
ROOT_OUTPUTS = {"LOG.LOG", "OUTPUT.LOG", "stdout.log", "stderr.log",
                "LOG.TXT", "OUTPUT.TXT", "stdout.txt", "stderr.txt"}
MAP_FILES = {"readme.md", "proyecto.json", "red.tsv", "archivos.jsonl",
             "evidencias.jsonl", "contratos.json", "dinamicos.json", "revision.json",
             "simbolos.jsonl", "comportamientos.jsonl"}
DESCRIPTIONS = {
    "projects/Arcade_IA/docs/PROXIMIDAD_IA.md": "Plan y contrato R15: esfera sensora, vector XYZ, incentivo causal y transferencia P14",
    "tests/test_arcade_proximity.py": "R15: hueco entre rayos, proximidad sin dano, recompensa causal y transferencia de pesos",
    'projects/Arcade_IA/src/NAV3D.H': 'P14/R15: rayos XYZ y esfera sensora3X; 48/51 entradas versionadas',
    'projects/Arcade_IA/tools/ai/flight_environment.py': 'Fisica P14/R15 por lotes; detector cercano y recompensa por movimiento propio',
    'projects/Arcade_IA/tools/ai/flight_network.py': 'P14/R15: seis teclas, transferencia de politica 48->51 y replay nuevo',
    'projects/Arcade_IA/tools/ai/train_flight.py': 'Entrada habitual R15, P14 opcional; reloj, guardado, evaluacion y repaso por deficit',
    'projects/Arcade_IA/docs/VUELO_3D_IA.md': 'Plan, contrato P14, audio de objetivo/despedida y limites de verificacion',
    'tests/fixtures/FL3TEST.CPP': 'Paridad DOS P14/R15 de sensores, salidas, fisica y catalogo',
    'tests/test_arcade_flight.py': 'Contratos P14/R15, reanudacion exacta y contraste Turbo C/NumPy',
    "docs/MAPA_INTERNO.md": "Plan, formatos y limites de los indices internos y de comportamiento",
    "docs/NAVIA_VISUAL_Y_PRUEBAS.md": "Restauracion del entrenamiento visual, curriculum y consolidacion de pruebas",
    "tools/project_map_details.py": "Extraccion AST/lexica de simbolos, estructura de datos y llamadas verificables",
    "tests/test_project_map.py": "Regresion del extractor, alcance, IDs, enlaces, huellas y referencias internas",
    "docs/AUDIO_DOSBOX.md": "Plan, uso, contrato y limites del audio PCM precalculado y DMA SB16",
    "projects/DOS/Audio/SOUND.C": "Demo de tres efectos precargados con contador y reproduccion DMA asincrona",
    "projects/DOS/Audio/sounds.json": "Recetas de disparo, explosion y aviso a 22050 Hz",
    "src/sb_dma.h": "Driver SB16 simple y mezclador de cuatro voces, DMA auto-init, loop y watchdog",
    "projects/Arcade_IA/audio/sounds.json": "Dos pistas y efectos de combate, municion agotada, seleccion y movimiento",
    "tests/fixtures/MIXTEST.C": "Mezcla real de cuatro voces, bytes DMA, loop, prioridad y recuperacion",
    "tools/audio_compile.py": "Sintesis JSON a WAV mono 8 bits con validacion y cache por huellas",
    "tests/test_audio.py": "Recetas, cache, arranque con build/RUN.BAT y reproduccion DMA real en DOSBox",
    "tests/fixtures/SOUNDTEST.C": "Arnes DOS de IRQ, duracion, pagina DMA, cancelacion y restauracion",
    "docs/EXTENSIONES_SALIDAS.md": "Contrato LOG/DAT, migracion de salidas y excepciones TXT de entrada y SDL",
    "docs/REVISION_TEST.md": "Consolidacion realizada: pruebas en tests, ejemplos conservados y obsoletos retirados",
    "projects/Arcade_IA/README.md": "Estructura, recursos, comandos y dependencias compartidas del juego",
    "projects/Arcade_IA/docs/REORGANIZACION.md": "Plan previo, alcance y contrato de rutas DOS del traslado",
    "projects/Arcade_IA/logs/.gitkeep": "Conserva el directorio local de datos del juego",
    "projects/Arcade_IA/src/NAVFAST.H": "Inferencia nativa v9 de alcance 180; conserva lectores v5/7 de alcance 360",
    "projects/Arcade_IA/tools/ai/__init__.py": "Paquete del entrenador numerico NAVIA sin interfaz",
    "projects/Arcade_IA/tools/ai/environment.py": "Simulacion ARCADE v9 de alcance 180 y compatibilidad v5/7 de alcance 360",
    "projects/Arcade_IA/tools/ai/network.py": "Redes softsign, formatos versionados y persistencia atomica con reintentos Windows",
    "projects/Arcade_IA/tools/ai/train.py": "Entrada R/v15 habitual, P14 opcional y variantes N/M/L/v9",
    "projects/Arcade_IA/tools/ai/train_sectors.py": "N horizontal: siete rayos, recuperacion acotada y repaso; M/L aislados",
    "projects/Arcade_IA/tools/ai/model_catalog.py": "Catalogo L/M/N/P/R por fecha, LAST por tanda y respaldos conservados",
    "projects/Arcade_IA/tools/ai/training_start.py": "Terminal: continuar por fecha o desde cero; decisiones explicitas para procesos sin terminal",
    "projects/Arcade_IA/tools/ai/feedback.py": "Calibracion reanudable y adopcion acotada de feedback contrastado sin reiniciar busqueda",
    "projects/Arcade_IA/tools/ai/adaptive.py": "Rota deficits, amplia propuestas/bloques y compara ramas reanudables con presupuesto",
    "projects/Arcade_IA/tools/ai/sector_environment.py": "Fisica L/M/N, rayos exactos N y ejercicios horizontales por deficit",
    "projects/Arcade_IA/tools/ai/sector_network.py": "SGD L/M/N, N de 19 entradas y seis mascaras; guias desde sensores",
    "projects/Arcade_IA/docs/PLAN_NAVIA_RAPIDO.md": "Planes de entrenamiento y laboratorio; alcance y validacion geometrica actual",
    "projects/Arcade_IA/docs/ENTRENAMIENTO_RAPIDO.md": "Arranque R15 y transferencia P14; compatibilidad, F3/F6, repaso y evaluacion",
    "projects/Arcade_IA/tools/ai/requirements.txt": "Dependencia NumPy fijada para el Python local",
    "projects/Arcade_IA/tools/linux/train_arcade_ai.py": "Entrada Linux al entrenamiento numerico compartido",
    "projects/Arcade_IA/config/navia.ini": "R15 nueve horas; P14 y N/M/L/v9 conservan secciones separadas",
    "projects/Arcade_IA/docs/RANGO_RED.md": "Contrato de softsign, Q transformado, versiones acotadas y verificacion real",
    "projects/Arcade_IA/docs/ENTRENAMIENTO_NAVIA.md": "Uso vigente, entradas continuas, curriculum y limites de validacion",
    "projects/Arcade_IA/docs/PLAN_NAVIA_NATIVO.md": "Plan previo al entrenamiento nativo y su contrato DOS",
    "tests/test_navia_native.py": "Rangos y gradiente numerico; curriculum, compatibilidad y paridad Python/DOS",
    "tests/fixtures/FASTTEST.CPP": "Contraste DOS de sensores, salidas y transiciones preparadas",
    "tests/fixtures/FASTEVAL.CPP": "Evaluacion sin BGI de partidas completas con redes y referencias",
    "projects/Arcade_IA/src/NAVNET.H": "Arquitectura/persistencia R15 de51 entradas, P14 y formatos anteriores aislados",
    "projects/Arcade_IA/src/NAVKEY.H": "Inferencia R15/P14 de51/48 entradas y seis teclas; formatos anteriores aislados",
    "projects/Arcade_IA/src/NAVCAT.H": "Catalogo por fecha, validacion R/P/N/M/L y bloqueo de reglas incompatibles",
    "projects/Arcade_IA/src/NAVDBG.H": "F3/F6 y anillos de camara sin pared XZ; laboratorio cenital de sensores y BMP/LOG",
    "projects/Arcade_IA/config/DEBUG.INI": "Plantilla de laboratorio: nave X, rocas XYZ/radio y perfil M/N",
    "projects/Arcade_IA/tools/windows/debug_arcade.py": "Compila ARCADE, abre laboratorio o contrasta escenas y capturas BGI reales",
    "projects/Arcade_IA/docs/DEPURACION_GEOMETRIA.md": "Controles F6, escenas exactas y contraste de prediccion frente a contacto",
    "tests/test_arcade_geometry.py": "Regresiones N de tangencia, prediccion de alas y descarte posterior/altura",
    "tests/fixtures/SECTEST.CPP": "Geometria 360 grados, paredes aprendidas, curacion real, observador y protocolo L",
    "tests/test_navia_sensors.py": "Ejecuta regresiones L/v11 con Turbo C y DOSBox en montaje aislado",
    "projects/Arcade_IA/src/NAVPOL.H": "Sensores/controles versionados, R15/P14 seis teclas y acciones antiguas aisladas",
    "projects/Arcade_IA/src/NAVIA.CPP": "Entrenador BGI L/v11 mixto, sectores, vidas, experiencias y resumen auditado",
    "projects/Arcade_IA/src/NAVPAR.H": "NAVCOOR6/NAVEXP05 continuo, transacciones y recibos; lectores anteriores aislados",
    "tests/fixtures/KEYTEST.CPP": "Verifica cinco teclas, sensores, feedback, gradiente, lotes parciales y framebuffer BGI",
    "tests/test_navia_keys.py": "Ejecuta contrato V10 con Turbo C/DOSBox y conserva captura de cinco salidas",
    "tests/fixtures/PARTEST.CPP": "Regresion DOS de importacion unica, lotes parciales y recuperacion de transacciones",
    "tests/test_arcade_parallel.py": "Prueba transacciones, formularios, respaldo, actores automaticos y auditoria DOS real",
    "projects/Arcade_IA/tools/windows/live_arcade.py": "Aisla NAVIA; lanza experiencias, verifica DONE/IMPORT/ACK y supervisa observadores",
    "projects/Arcade_IA/tools/windows/train_arcade_ai.py": "Entrada Windows al entrenador nativo; conserva DOS con --legacy",
    "tests/fixtures/AITEST.CPP": "Prueba DOS de sensores, recompensas, Q-learning y persistencia",
    "tests/test_arcade_ai.py": "Compila y verifica NAVIA en un montaje DOS temporal",
    "projects/Arcade_IA/docs/IA_ARCADE.md": "Diseno, recompensas, comandos y limites del aprendizaje de NAVIA",
    "projects/Arcade_IA/src/ARCADE.CPP": "Arcade XZ infinito, origen movil, IA R15/clasica y transicion continua",
    "projects/Arcade_IA/models/bala.obj": "Proyectil octaedrico de 6 vertices y 8 triangulos OBJ",
    "projects/Arcade_IA/models/roca.obj": "Roca estrellada cerrada de 14 vertices y 24 triangulos OBJ",
    "projects/Arcade_IA/docs/JUEGO_ARCADE.md": "Plan, controles, persistencia y validacion del arcade 3D",
    "tests/fixtures/ARCTEST.CPP": "Regresion DOS de fisica, menus, pausa/configuracion, puntajes y audio de municion",
    "tests/fixtures/ENTRY.CPP": "Regresion DOS de continuidad visual, corredor seguro y entrega manual/IA",
    "tests/test_arcade.py": "Compila y prueba el juego real en un montaje DOS temporal",
    "projects/3D/SHOW3D.CPP": "Visor OBJ con luz direccional o colores por cara, giro y zoom",
    "tools/windows/mouse_wheel.py": "Puente optativo de rueda a RePag/AvPag solo para la ventana DOSBox propia",
    "tests/test_mouse_wheel.py": "Regresion de acumulacion, foco, teclado dirigido y activacion del puente",
    "models/model_mona.obj": "Malla Suzanne de 507 vertices y 500 caras OBJ",
    "projects/Arcade_IA/models/nave.obj": "Nave delta cerrada de 7 vertices y 10 triangulos OBJ",
    "docs/VISOR_MONA.md": "Plan, uso y limites del visor OBJ con mouse",
    "projects/3D/Cubo/COLOR.CPP": "Cubo relleno con visibilidad en perspectiva y doble pagina parcial",
    "projects/3D/Cubo/LINEAS.CPP": "Cubo de doce aristas con giro automatico y borrado completo",
    "projects/3D/Cubo/MOUSE.CPP": "Cubo de aristas orientado mediante mouse DOS INT 33h",
    "projects/DOS/create_date/date.c": "Guarda fecha y hora junto al fuente en D:/DATETIME.DAT, las muestra y espera una tecla",
    "projects/DOS/Serial/SERIAL.CPP": "Borrador UART DOS para COM1 a COM4; compila como C++ y espera sin timeout",
    "projects/DOS/Basicos/HOLA.C": "Saludo de consola con conio y espera de tecla",
    "projects/DOS/Basicos/COLOR.C": "Demostracion BGI de cuadrados y circulo rellenos",
    "projects/DOS/Terreno/SPACE.CPP": "Terreno lateral aleatorio animado; demostracion sin mecanicas de juego",
    "doc/OBJETOS_3D_EN_MOVIMIENTO.md": "Diagnostico, captura y dibujo parcial de objetos 3D",
    "tools/windows/capture_dosbox.py": "Secuencia PNG de la ventana DOSBox o captura nativa",
    "src/paint_polygons.c": "Pintado BGI persistente, descarte horario y tonos de luz direccional",
    "src/paint_polygons.h": "API de escenas XY e iluminacion gris; alias PPOLY.H",
    "tests/fixtures/POLYTEST.C": "Regresion DOS de pixels, paginas, geometria y luz direccional",
    ".gitattributes": "Finales de línea portables y BAT con CRLF",
    ".gitignore": "Exclusiones de instalación y resultados locales",
    ".vscode/tasks.json": "Tareas de compilacion y entrenamiento NAVIA con el Python local por sistema",
    "config/fullscreen.conf": "Perfil Windows completo privado: escritorio, DirectDraw y proporcion DOS",
    "projects/Arcade_IA/models/vida.obj": "Corazon verde 3D de 18 vertices y 24 caras, recogible y precargado",
    "projects/Arcade_IA/models/energia.obj": "Orbe azul 3D, icosaedro de radio 1 y 20 caras, recarga de escudo",
    "config/settings.ini": "Selector, plazo, ejecutable, perfil VGA y ciclos de DOSBox",
    "licenses/LICENSE": "Licencia del código propio",
    "README.md": "Instalación, ejecución, limpieza y mapa",
    "licenses/THIRD_PARTY_NOTICES.md": "Condiciones de herramientas de terceros",
    "docs/ACTUALIZACION.md": "Alcance y diagnóstico de actualización",
    "docs/PUBLICACION.md": "Auditoría y publicación sin historial previo",
    "logs/.gitkeep": "Conserva el directorio de salida vacío",
    "src/main.c": "Visor BGI de cinco modelos geométricos",
    "projects/3D/README.TXT": "Visor OBJ vigente, tabla trigonometrica e inventario historico",
    "projects/3D/TRIGLUT.H": "Tabla trigonométrica y funciones auxiliares",
    "projects/FSSELECT/FSSEL.C": "Selector DOS con último modo y cuenta regresiva",
    "tools/BGI_MULTIPAGE_README.TXT": "Referencia histórica de doble página BGI",
    "tools/DOSDATE.C": "Escribe fecha y hora DOS para el log",
    "tools/RUN.BAT": "Compila, registra resultado y ejecuta en DOS",
    "tools/build.py": "Preparación y lanzamiento compartido de DOSBox",
    "tools/build-linux.sh": "Entrada Linux anterior compatible",
    "tools/build-windows.bat": "Entrada Windows anterior compatible",
    "tools/generate_trig_lut.py": "Genera TRIGLUT.H con Python",
    "tools/setup_turboc3.py": "Instalador compartido desde ZIP o carpeta",
    "tools/reset_project.py": "Vista previa o limpieza de no versionados",
    "tools/release.py": "Audita y exporta fuentes sin toolchain ni Git",
    "tools/project_map.py": "Publicación y verificación del mapa",
    "tests/test_tools.py": "Pruebas aisladas de instalación, build y limpieza",
    "tests/fixtures/SELKEY.C": "Prueba DOS de flechas y repintado del selector",
    "docs/ENTORNOS_PYTHON.md": "Plan, requisitos y limites del Python local y EXE",
    "environments/README.md": "Uso de los interpretes locales por sistema",
    "environments/python-version": "Version fijada del Python del proyecto",
    "environments/windows/.gitkeep": "Conserva la carpeta del entorno Windows",
    "environments/linux/.gitkeep": "Conserva la carpeta del entorno Linux",
    "tools/windows/run_python.ps1": "Descarga Python local y crea o reutiliza venv Windows",
    "tools/linux/run_python.sh": "Descarga Python local y crea o reutiliza venv Linux",
}


def inventory() -> list[str]:
    """Recorre solo archivos propios; poda dependencias, salidas y metadatos."""
    paths = []
    for directory, dirs, files in os.walk(ROOT):
        # No recorrer distribuciones ni miles de archivos del venv y cache.
        if Path(directory) in {ROOT / "environments/windows", ROOT / "environments/linux"}:
            dirs[:] = []
            files = [name for name in files if name == ".gitkeep"]
        # Los logs de cualquier subproyecto son locales; solo inventariar el marcador.
        if Path(directory).name == "logs":
            dirs[:] = []
            files = [name for name in files if name == ".gitkeep"]
        dirs[:] = sorted(name for name in dirs if name not in EXCLUDED
                         and not name.startswith("vsbox-install-")
                         and not (Path(directory) / name).is_symlink())
        for name in sorted(files):
            path = Path(directory) / name
            relative = path.relative_to(ROOT).as_posix()
            if path.is_symlink() or relative in ROOT_OUTPUTS or relative in {"config/FULLSCR.CFG", "projects/Arcade_IA/config/NAVIA.CFG"}:
                continue
            if relative.startswith("logs/") and relative != "logs/.gitkeep":
                continue
            # Los OBJ de models son mallas fuente, no objetos del compilador.
            if path.suffix.lower() in {".zip", ".exe", ".obj", ".pyc", ".pyo", ".log", ".dat"} and not (
                    relative.startswith(("models/", "projects/Arcade_IA/models/")) and path.suffix.lower() == ".obj"):
                continue
            paths.append(relative)
    return sorted(paths)


def description(path: str) -> str:
    """Mantiene descripciones breves sin copiar contenido de archivos."""
    if path in DESCRIPTIONS:
        return DESCRIPTIONS[path]
    if path.startswith("models/"):
        return "Modelo geométrico de vértices y aristas"
    if path.startswith(("tools/windows/", "tools/linux/")):
        return "Entrada por sistema para " + Path(path).stem
    return "Archivo propio; relaciones pendientes de revisar"


def previous_ids() -> dict[str, int]:
    """Preserva los identificadores ya publicados; falla ante duplicados."""
    result = {}
    path = MAP / "red.tsv"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 4:
                raise ValueError("Fila TSV con número incorrecto de columnas")
            if fields[0] == "F":
                if fields[2] in result or int(fields[1]) in result.values():
                    raise ValueError("ID o ruta duplicada en el mapa anterior")
                result[fields[2]] = int(fields[1])
    return result


def collect_edges(paths, ids):
    """Combina referencias documentales comprobadas y llamadas revisadas a mano."""
    edges, evidence = set(), []

    def add(source, kind, target, token, reason):
        if source not in ids or target not in ids:
            raise ValueError(f"Extremo inexistente: {source} -> {target}")
        # Los fuentes del juego resuelven estas rutas respecto a su propia raiz.
        token = token.removeprefix("projects/Arcade_IA/")
        content = (ROOT / source).read_text(encoding="utf-8")
        line = next((n for n, text in enumerate(content.splitlines(), 1) if token in text), None)
        if line is None:
            raise ValueError(f"Evidencia ausente: {source}: {token}")
        edge = (ids[source], kind, ids[target])
        if edge not in edges:
            edges.add(edge)
            evidence.append({"origen": edge[0], "tipo": kind, "destino": edge[2],
                             "archivo": source, "linea": line, "motivo": reason})

    if "tools/project_map_details.py" in ids:
        add("tools/project_map.py", "c", "tools/project_map_details.py", '"project_map_details.py"',
            "Carga el extractor documental separado sin ejecutar fuentes del proyecto")

    for path in paths:
        if Path(path).suffix.lower() in {".md", ".txt"}:
            content = (ROOT / path).read_text(encoding="utf-8")
            for target in paths:
                if target != path and target in content:
                    add(path, "d", target, target, "Referencia documental a ruta existente")
    for platform in ("windows", "linux"):
        runner = f"tools/{platform}/run_python." + ("ps1" if platform == "windows" else "sh")
        for name in ("build", "setup_turboc3"):
            add(f"tools/{platform}/{name}.py", "c", f"tools/{name}.py", f'"{name}.py"',
                "runpy ejecuta la implementación compartida")
        add(".vscode/tasks.json", "c", f"tools/{platform}/build.py", f"tools/{platform}/build.py",
            "Tarea pasa el build al lanzador Python del sistema")
        add(".vscode/tasks.json", "c", runner, runner, "Prepara y reutiliza el Python local antes del build")
        add(runner, "r", "environments/python-version", "environments/python-version", "Lee la version fijada antes de preparar el entorno")
    add(".vscode/tasks.json", "c", "projects/Arcade_IA/tools/ai/train.py", "projects/Arcade_IA/tools/ai/train.py",
        "Tarea dedicada NAVIA inicia --steps 0 con el limite time_hours del INI")
    for source in ("tools/build.py", "projects/Arcade_IA/tools/windows/live_arcade.py"):
        add(source, "r", "config/fullscreen.conf", "config/fullscreen.conf",
            "Aplica perfil escalable privado solo al ejecutar en pantalla completa")
    add("tests/test_tools.py", "t", "config/fullscreen.conf", "config/fullscreen.conf",
        "Verifica resolucion, proporcion y argumentos sin alterar modo ventana")
    add("tools/build.py", "r", "src/sb_dma.h", '"src/sb_dma.h"',
        "Prepara SBDMA.H solo para fuentes que incluyen el driver")
    add("tools/build.py", "c", "tools/audio_compile.py", '"tools/audio_compile.py"',
        "Genera WAV antes de compilar un fuente con VSBOX_SOUND_BANK")
    add("projects/DOS/Audio/SOUND.C", "i", "src/sb_dma.h", '#include "SBDMA.H"',
        "Incluye e implementa el driver de un canal DMA")
    add("projects/DOS/Audio/SOUND.C", "r", "projects/DOS/Audio/sounds.json", 'VSBOX_SOUND_BANK "sounds.json"',
        "Declara la receta que el lanzador genera antes de abrir DOSBox")
    add("tests/fixtures/SOUNDTEST.C", "t", "src/sb_dma.h", '#include "SBDMA.H"',
        "Ejecuta driver real para comprobar IRQ, tiempo y recuperacion")
    add("tests/fixtures/MIXTEST.C", "t", "src/sb_dma.h", '#include "SBDMA.H"',
        "Comprueba bytes mezclados y continuidad auto-init con cuatro voces")
    add("tests/test_audio.py", "r", "tests/fixtures/MIXTEST.C", 'ROOT / "tests/fixtures/MIXTEST.C"',
        "Compila el arnes de mezcla en C y C++ y ejecuta el segundo en DOSBox")
    add("tests/test_audio.py", "t", "tools/RUN.BAT", '"tools/RUN.BAT"',
        "Ejecuta build_command y BAT reales; verifica arranque y deteccion de SB16")
    add("projects/Arcade_IA/src/ARCADE.CPP", "i", "src/sb_dma.h", '#include "SBDMA.H"',
        "Incluye mezclador solo fuera de NAVIA_LEGACY y ARCADE_NO_AUDIO")
    add("projects/Arcade_IA/src/ARCADE.CPP", "r", "projects/Arcade_IA/audio/sounds.json", 'VSBOX_SOUND_BANK "../audio/sounds.json"',
        "Declara banco que se genera antes de compilar; runtime precarga sus WAV")
    add("tests/test_arcade.py", "c", "tools/audio_compile.py", "tools/audio_compile.py",
        "Genera el banco real del juego dentro del montaje DOS temporal")
    add("tests/test_arcade.py", "r", "projects/Arcade_IA/audio/sounds.json", "ROOT/'audio/sounds.json'",
        "Usa las recetas del juego al comprobar eventos y render con audio")
    add("tests/test_arcade.py", "r", "src/sb_dma.h", "src/sb_dma.h",
        "Copia el driver real como SBDMA.H para la prueba de juego")
    for target, token in (("tools/audio_compile.py", 'load_tool("audio_compile")'),
                          ("tools/build.py", 'load_tool("build")'),
                          ("src/sb_dma.h", 'ROOT / "src/sb_dma.h"'),
                          ("tests/fixtures/SOUNDTEST.C", 'ROOT / "tests/fixtures/SOUNDTEST.C"'),
                          ("projects/DOS/Audio/sounds.json", 'ROOT / "projects/DOS/Audio/sounds.json"')):
        add("tests/test_audio.py", "t", target, token,
            "Comprueba contratos y usa fuentes reales en un montaje temporal")
    add("tools/windows/capture_dosbox.py", "i", "tools/build.py", 'ROOT / "tools/build.py"',
        "Carga localizacion de DOSBox y configuracion compartidas sin compilar")
    add("tools/build.py", "c", "tools/windows/mouse_wheel.py", '"tools/windows/mouse_wheel.py"',
        "Carga el puente optativo de rueda al ejecutar un fuente marcado en Windows")
    add("tests/test_mouse_wheel.py", "t", "tools/windows/mouse_wheel.py", '"tools/windows/mouse_wheel.py"',
        "Comprueba acumulacion, aislamiento por foco/PID, mensajes y entorno SDL local")
    add("tests/test_mouse_wheel.py", "t", "tools/build.py", '"tools/build.py"',
        "Comprueba la marca optativa y el camino sin puente")
    add("projects/Arcade_IA/src/ARCADE.CPP", "c", "projects/Arcade_IA/src/NAVIA.CPP", "ARCADE_ROCK_SPAWNED(id)",
        "Hook de resetRock activo solo al incluir el juego desde NAVIA; respawns del curriculum")
    add("tests/test_navia_native.py", "t", "tools/build.py", "test_default_cpp_launch_uses_native_training",
        "Verifica entrada nativa sin abrir DOSBox; no acredita calidad de politica")
    add("src/paint_polygons.c", "i", "src/paint_polygons.h", '#include "PPOLY.H"',
        "Incluye el header preparado con alias DOS 8.3")
    add("projects/3D/Cubo/COLOR.CPP", "i", "src/paint_polygons.h", '#include "PPOLY.H"',
        "Usa la API persistente mediante su alias DOS")
    add("projects/3D/Cubo/COLOR.CPP", "c", "src/paint_polygons.c", "pp_paint(&scene",
        "Actualiza y pinta las caras XY mediante el modulo enlazado")
    add("projects/3D/SHOW3D.CPP", "i", "src/paint_polygons.h", '#include "PPOLY.H"',
        "Reutiliza la API BGI existente mediante su alias DOS")
    add("projects/3D/SHOW3D.CPP", "c", "src/paint_polygons.c", "pp_paint(&batch",
        "Pinta caras en lotes de 64 y fija tonos solares con pp_light_gray al cargar")
    add("projects/3D/SHOW3D.CPP", "r", "projects/Arcade_IA/models/nave.obj", "nave.obj",
        "Carga por defecto la nave desde una ruta DOS editable; argv permite otro OBJ")
    add("projects/Arcade_IA/src/ARCADE.CPP", "i", "src/paint_polygons.h", '#include "PPOLY.H"',
        "Incluye helpers BGI con el alias DOS del modulo compartido")
    for source in ("projects/Arcade_IA/src/ARCADE.CPP", "projects/Arcade_IA/src/NAVIA.CPP"):
        add(source, "i", "projects/Arcade_IA/src/NAVPOL.H", '#include "NAVPOL.H"',
            "Comparte tabla, sensores y seleccion de accion sin duplicar la politica")
    for source in ("tests/test_arcade.py", "tests/test_arcade_ai.py"):
        add(source, "r", "projects/Arcade_IA/src/NAVPOL.H", "projects/Arcade_IA/src/NAVPOL.H",
            "Copia la politica real al montaje temporal de las pruebas")
        add(source, "r", "projects/Arcade_IA/src/NAVNET.H", "projects/Arcade_IA/src/NAVNET.H",
            "Copia la red compartida para verificar inferencia y persistencia reales")
    add("projects/Arcade_IA/src/NAVPOL.H", "i", "projects/Arcade_IA/src/NAVNET.H", '#include "NAVNET.H"',
        "Comparte inferencia neuronal con ARCADE y NAVIA; conserva compatibilidad tabular")
    add("projects/Arcade_IA/src/NAVNET.H", "i", "projects/Arcade_IA/src/NAVKEY.H", '#include "NAVKEY.H"',
        "Integra red continua V10 sin reinterpretar los formatos neuronales anteriores")
    add("tests/fixtures/KEYTEST.CPP", "i", "projects/Arcade_IA/src/NAVIA.CPP", '#include "NAVIA.CPP"',
        "Ejercita sensores, teclas simultaneas, gradiente, feedback y transporte reales")
    add("tests/test_navia_keys.py", "r", "tests/fixtures/KEYTEST.CPP", "tests/fixtures/KEYTEST.CPP",
        "Compila el arnes DOS en un montaje temporal y contrasta K104/K316")
    add("tests/fixtures/SECTEST.CPP", "i", "projects/Arcade_IA/src/NAVIA.CPP", '#include "NAVIA.CPP"',
        "Ejercita sectores, eventos reales, Q y protocolos compatibles")
    add("tests/test_navia_sensors.py", "r", "tests/fixtures/SECTEST.CPP", "tests/fixtures/SECTEST.CPP",
        "Compila la regresion L/v11 y verifica checkpoint y contrato de sensores")
    add("tests/fixtures/AITEST.CPP", "t", "projects/Arcade_IA/src/NAVNET.H", "checkBoundedNetwork()",
        "Contrasta capas y parametros extremos, rechazo de pesos invalidos y lectura neuronal anterior")
    add("tests/fixtures/AITEST.CPP", "t", "projects/Arcade_IA/src/NAVNET.H", "networkFit(AI_NEURAL_STATES-1,2,targetValue)",
        "Contrasta el gradiente numerico, aprende pesos, verifica archivos e inferencia")
    add("tests/fixtures/ARCTEST.CPP", "t", "projects/Arcade_IA/src/NAVPOL.H", "tableChecksum(learning)",
        "Comprueba que jugar y alternar controles no modifican el modelo")
    add("projects/Arcade_IA/src/ARCADE.CPP", "c", "src/paint_polygons.c", "pp_is_front(face->point",
        "Descarta caras posteriores y usa pp_light_gray al cargar; caras persistentes propias")
    for model in ("nave", "bala", "roca", "vida"):
        add("projects/Arcade_IA/src/ARCADE.CPP", "r", f"projects/Arcade_IA/models/{model}.obj", f"{model}.obj",
            "Carga esta malla una sola vez antes de iniciar el juego")
        add("tests/test_arcade.py", "r", f"projects/Arcade_IA/models/{model}.obj", f"projects/Arcade_IA/models/{model}.obj",
            "Copia el modelo real al montaje desechable de la prueba")
    add("projects/Arcade_IA/src/ARCADE.CPP", "r", "projects/Arcade_IA/models/energia.obj", "energia.obj",
        "Precarga la quinta malla; la orbe usa una reserva ajena al ABI NAVIA")
    add("tests/test_arcade.py", "r", "projects/Arcade_IA/models/energia.obj", "models/energia.obj",
        "Copia la geometria real para probar recogida y recarga de escudo en DOS")
    add("tests/test_arcade.py", "t", "projects/Arcade_IA/src/ARCADE.CPP", "projects/Arcade_IA/src/ARCADE.CPP",
        "Copia el juego como GAME.CPP y compila el arnes con Turbo C/DOSBox")
    add("tests/test_arcade.py", "r", "tests/fixtures/ARCTEST.CPP", "tests/fixtures/ARCTEST.CPP",
        "Ejecuta la regresion del juego en un historial temporal")
    add("tests/test_arcade.py", "i", "tools/build.py", "tools/build.py",
        "Reutiliza la localizacion del ejecutable DOSBox")
    add("tests/fixtures/ARCTEST.CPP", "t", "projects/Arcade_IA/src/ARCADE.CPP", '#include "GAME.CPP"',
        "Prueba copia exacta: simulacion, menus, pausa/configuracion, puntajes, BGI y EMPTY")
    add("tests/test_arcade.py", "r", "tests/fixtures/ENTRY.CPP", "tests/fixtures/ENTRY.CPP",
        "Compila aparte la transicion para respetar tablas de Turbo C")
    add("tests/fixtures/ENTRY.CPP", "t", "projects/Arcade_IA/src/ARCADE.CPP", '#include "GAME.CPP"',
        "Contrasta 72 entradas manual/IA, caras proyectadas, contactos y apariciones al entregar control")
    add("tests/fixtures/ENTRY.CPP", "t", "projects/Arcade_IA/src/NAVNET.H", "networkShape(3,16)",
        "Crea una red sintetica R15 para verificar inferencia y HUD sin cargar modelos del usuario")
    add("projects/Arcade_IA/src/NAVIA.CPP", "i", "projects/Arcade_IA/src/ARCADE.CPP", '#include "ARCADE.CPP"',
        "Reutiliza simulacion, reservas, modelos y render con una vida y premio cada diez rocas")
    add("projects/Arcade_IA/src/NAVIA.CPP", "i", "src/paint_polygons.h", '#include "PPOLY.H"',
        "Activa el enlace del modulo BGI compartido en el build habitual")
    add("projects/Arcade_IA/src/NAVIA.CPP", "i", "projects/Arcade_IA/src/NAVPAR.H", '#include "NAVPAR.H"',
        "Integra sesiones actor/aprendiz sin duplicar simulacion ni algoritmo Q")
    add("projects/Arcade_IA/src/NAVPAR.H", "c", "projects/Arcade_IA/src/NAVIA.CPP", "updateQ(item.state,item.action,item.reward,item.next,item.terminal)",
        "El unico coordinador aplica las transiciones y guarda antes de confirmar")
    add("projects/Arcade_IA/src/NAVPAR.H", "c", "projects/Arcade_IA/src/NAVNET.H", "networkShape(value.hidden,value.width)",
        "Los actores adoptan la arquitectura del coordinador y cargan sus pesos")
    add("projects/Arcade_IA/src/NAVPAR.H", "c", "projects/Arcade_IA/src/NAVPOL.H", "hashBytes(2166136261UL",
        "Verifica cabeceras y lotes con el checksum compartido")
    add("tests/fixtures/PARTEST.CPP", "i", "projects/Arcade_IA/src/NAVIA.CPP", '#include "NAVIA.CPP"',
        "Incluye implementacion real para simular interrupciones de la transaccion")
    add("tests/fixtures/PARTEST.CPP", "t", "projects/Arcade_IA/src/NAVPAR.H", "parallelRecoverTransaction()",
        "Verifica commits anteriores/posteriores al ACK, duplicados y lote siguiente conservado")
    add("tests/test_arcade_parallel.py", "r", "tests/fixtures/PARTEST.CPP", "tests/fixtures/PARTEST.CPP",
        "Compila y ejecuta el arnes en un montaje temporal")
    add("tests/test_arcade_parallel.py", "t", "projects/Arcade_IA/src/NAVIA.CPP", "'NAVIA.CPP','ARCADE.CPP','NAVPOL.H','NAV3D.H','NAVNET.H','NAVPAR.H'",
        "Abre un aprendiz y hasta cinco actores DOS; verifica contadores, lotes y experiencias exactos")
    add("tests/test_arcade_parallel.py", "t", "projects/Arcade_IA/src/NAVPAR.H", "'NAVIA.CPP','ARCADE.CPP','NAVPOL.H','NAV3D.H','NAVNET.H','NAVPAR.H'",
        "Copia el protocolo real junto con el entrenador")
    add("tests/test_arcade_parallel.py", "t", "projects/Arcade_IA/tools/windows/live_arcade.py", "projects/Arcade_IA/tools/windows/live_arcade.py",
        "Prueba aislamiento de sesiones y preservacion de lotes pendientes")
    add("tests/test_arcade_parallel.py", "i", "tools/build.py", "tools/build.py",
        "Localiza DOSBox para los montajes de prueba")
    add("tests/test_arcade_parallel.py", "c", "projects/Arcade_IA/tools/windows/train_arcade_ai.py", "projects/Arcade_IA/tools/windows/train_arcade_ai.py",
        "Valida el checkpoint comun producido por el aprendiz")
    add("projects/Arcade_IA/tools/windows/train_arcade_ai.py", "i", "tools/build.py", "tools/build.py",
        "Reutiliza localizacion del ejecutable DOSBox")
    for source in ("tools/build.py", "projects/Arcade_IA/tools/windows/train_arcade_ai.py", "projects/Arcade_IA/tools/linux/train_arcade_ai.py"):
        add(source, "c", "projects/Arcade_IA/tools/ai/train.py", "ai/train.py",
            "Ejecuta el entrenador numerico habitual; --legacy conserva el flujo DOS")
    add("projects/Arcade_IA/tools/ai/train.py", "c", "projects/Arcade_IA/tools/ai/train_sectors.py", "from projects.Arcade_IA.tools.ai.train_sectors import",
        "Delega por defecto a N/v13; --native-v12/v11/v9 conservan entrenadores anteriores")
    for module in ("sector_environment", "sector_network", "train", "feedback", "adaptive", "model_catalog", "training_start"):
        add("projects/Arcade_IA/tools/ai/train_sectors.py", "i", f"projects/Arcade_IA/tools/ai/{module}.py",
            f"from projects.Arcade_IA.tools.ai.{module} import", "Usa simulacion, red o servicios comunes del aprendiz central")
    for module in ("network", "sector_network", "train"):
        add("projects/Arcade_IA/tools/ai/model_catalog.py", "i", f"projects/Arcade_IA/tools/ai/{module}.py",
            f"from projects.Arcade_IA.tools.ai.{module} import", "Exporta pesos L/v11 y publica el catalogo bajo bloqueo")
    add("projects/Arcade_IA/src/ARCADE.CPP", "i", "projects/Arcade_IA/src/NAVCAT.H", '#include "NAVCAT.H"',
        "Lista entrenamientos y carga la eleccion manual antes de la seleccion automatica")
    add("projects/Arcade_IA/tools/windows/debug_arcade.py", "c", "tools/build.py", "WORKSPACE/'tools/build.py'",
        "Reutiliza localizacion DOSBox y configuracion compartida")
    add("projects/Arcade_IA/tools/windows/debug_arcade.py", "c", "tools/windows/build.py", "tools/windows/build.py",
        "Compila ARCADE real antes de iniciar escenas o capturas")
    add("projects/Arcade_IA/tools/windows/debug_arcade.py", "r", "projects/Arcade_IA/config/DEBUG.INI", "config/DEBUG.INI",
        "Copia la escena de laboratorio a su carpeta local de evidencia")
    add("projects/Arcade_IA/tools/windows/debug_arcade.py", "t", "projects/Arcade_IA/src/ARCADE.CPP", "--debug-capture",
        "Ejecuta ARCADE con escenas congeladas y recoge framebuffer/mediciones DOS")
    add("projects/Arcade_IA/tools/windows/debug_arcade.py", "t", "projects/Arcade_IA/tools/ai/sector_environment.py", "from projects.Arcade_IA.tools.ai.sector_environment import SectorBatch",
        "Contrasta los sensores del simulador con la geometria y datos DOS")
    add("tests/test_arcade_geometry.py", "t", "projects/Arcade_IA/tools/ai/sector_environment.py", "from projects.Arcade_IA.tools.ai.sector_environment import SectorBatch",
        "Comprueba tangencia, prediccion de alas, altura y descarte posterior")
    add("projects/Arcade_IA/docs/DEPURACION_GEOMETRIA.md", "d", "projects/Arcade_IA/src/NAVDBG.H", "ARCADE.EXE --debug",
        "Explica laboratorio, capturas y distincion entre prediccion/contacto")
    add("projects/Arcade_IA/docs/DEPURACION_GEOMETRIA.md", "d", "projects/Arcade_IA/tools/windows/debug_arcade.py", "debug_arcade.py",
        "Documenta la ejecucion reproducible de escenas y PNG")
    add("projects/Arcade_IA/src/ARCADE.CPP", "i", "projects/Arcade_IA/src/NAVDBG.H", '#include "NAVDBG.H"',
        "Dibuja diagnostico optativo F3 sin cambiar acciones ni fisica")
    add("projects/Arcade_IA/src/NAVDBG.H", "c", "projects/Arcade_IA/src/ARCADE.CPP", "projectWorld(x1,y1,z1,&a,&da)",
        "Proyecta y recorta las esferas y sensores con la misma camara del juego")
    add("projects/Arcade_IA/src/NAVDBG.H", "c", "projects/Arcade_IA/src/NAVPOL.H", "castWingRay(i)",
        "Visualiza las sondas de alas reales o propuestas, sin alimentar una red antigua")
    for source in ("test_arcade", "test_arcade_ai", "test_arcade_parallel", "test_navia_native",
                   "test_navia_keys", "test_navia_sensors"):
        add(f"tests/{source}.py", "r", "projects/Arcade_IA/src/NAVCAT.H", "NAVCAT.H",
            "Copia la dependencia nueva en su montaje DOS; no acredita prueba del selector")
        add(f"tests/{source}.py", "r", "projects/Arcade_IA/src/NAVDBG.H", "NAVDBG.H",
            "Copia el header visual requerido; no acredita prueba de F3")
    for document in ("ENTRENAMIENTO_RAPIDO.md", "JUEGO_ARCADE.md"):
        add(f"projects/Arcade_IA/docs/{document}", "d", "projects/Arcade_IA/src/NAVDBG.H", "NAVDBG.H",
            "Explica el diagnostico F3, colores y diferencia de colision frente a sensores")
    add("projects/Arcade_IA/docs/ENTRENAMIENTO_RAPIDO.md", "d", "projects/Arcade_IA/tools/ai/training_start.py",
        "start_mode=ask", "Explica seleccion, flags, origen y nueve horas desde cero")
    add("projects/Arcade_IA/src/NAVCAT.H", "c", "projects/Arcade_IA/src/NAVNET.H", "networkShape(header.hidden,header.width)",
        "Adopta arquitectura solo despues de validar completo el modelo L/v11")
    add("projects/Arcade_IA/src/NAVCAT.H", "c", "projects/Arcade_IA/src/NAVPOL.H", "hashBytes(hash,&value,sizeof(value))",
        "Verifica el checksum existente sin modificar el modelo anterior si falla")
    for target in ("tools/ai/model_catalog.py", "src/NAVCAT.H"):
        add("projects/Arcade_IA/docs/ENTRENAMIENTO_RAPIDO.md", "d", f"projects/Arcade_IA/{target}",
            "MODELS", "Describe publicacion, eleccion, persistencia y limites de las copias experimentales")
    add("projects/Arcade_IA/tools/ai/sector_environment.py", "i", "projects/Arcade_IA/tools/ai/environment.py",
        "from projects.Arcade_IA.tools.ai.environment import", "Comparte fisica y reservas con el motor numerico anterior")
    add("projects/Arcade_IA/tools/ai/sector_environment.py", "i", "projects/Arcade_IA/tools/ai/feedback.py",
        "from projects.Arcade_IA.tools.ai.feedback import", "Comparte los nombres de multiplicadores; evaluacion usa todos a uno")
    add("projects/Arcade_IA/tools/ai/feedback.py", "i", "projects/Arcade_IA/tools/ai/sector_network.py",
        "from projects.Arcade_IA.tools.ai.sector_network import", "Proyecta el ancla guardada al convertir un feedback anterior")
    for module in ("sector_environment", "sector_network"):
        add("projects/Arcade_IA/tools/ai/adaptive.py", "i", f"projects/Arcade_IA/tools/ai/{module}.py",
            f"from projects.Arcade_IA.tools.ai.{module} import", "Reanuda ramas completas con escenas, RNG, replay y curriculum")
    add("projects/Arcade_IA/docs/ENTRENAMIENTO_RAPIDO.md", "d", "projects/Arcade_IA/tools/ai/adaptive.py",
        "adaptive", "Describe estancamiento, presupuesto, comparacion, seleccion y reanudacion")
    add("projects/Arcade_IA/docs/ENTRENAMIENTO_RAPIDO.md", "d", "projects/Arcade_IA/tools/ai/feedback.py",
        "projects/Arcade_IA/tools/ai/feedback.py", "Describe calibracion, rangos, recuperacion y perfil fijo para fase final")
    add("projects/Arcade_IA/docs/ENTRENAMIENTO_RAPIDO.md", "d", "projects/Arcade_IA/config/navia.ini",
        "projects/Arcade_IA/config/navia.ini", "Explica parametros de aprendizaje, medicion y recuperacion")
    add("projects/Arcade_IA/tools/ai/sector_network.py", "i", "projects/Arcade_IA/tools/ai/network.py",
        "from projects.Arcade_IA.tools.ai.network import", "Reutiliza persistencia, softsign y estructuras de memoria")
    add("projects/Arcade_IA/tools/ai/sector_network.py", "i", "projects/Arcade_IA/tools/ai/sector_environment.py",
        "from projects.Arcade_IA.tools.ai.sector_environment import DIRECTIONS", "Las guias usan las direcciones verificadas de los sensores")
    add("projects/Arcade_IA/tools/ai/train_sectors.py", "r", "projects/Arcade_IA/config/navia.ini",
        "config/navia.ini", "Lee native13 anterior o native12/native11 explicitos")
    add("projects/Arcade_IA/src/NAVPOL.H", "i", "projects/Arcade_IA/src/NAV3D.H", '#include "NAV3D.H"',
        "Sensores P14/R15 separados de los protocolos clasicos")
    for module, targets in {
        "train": ("train_flight",),
        "train_flight": ("flight_environment", "flight_network", "sector_environment", "train", "train_sectors", "model_catalog", "training_start"),
        "flight_network": ("network", "sector_network", "flight_environment"),
        "flight_environment": ("environment",),
    }.items():
        for target in targets:
            add(f"projects/Arcade_IA/tools/ai/{module}.py", "i", f"projects/Arcade_IA/tools/ai/{target}.py",
                f"from projects.Arcade_IA.tools.ai.{target} import", "Dependencia verificada del entrenador P14")
    for module in ("flight_environment", "flight_network", "train_flight", "model_catalog"):
        add("tests/test_arcade_proximity.py", "t", f"projects/Arcade_IA/tools/ai/{module}.py",
            f"projects.Arcade_IA.tools.ai.{module}", "Detector R15, recompensa causal, transferencia, exportacion y continuacion")
    add("projects/Arcade_IA/tools/ai/train_flight.py", "r", "projects/Arcade_IA/config/navia.ini",
        "config/navia.ini", "Configuracion habitual native15 y P14 anterior con tiempo por ejecucion")
    add("tests/fixtures/FL3TEST.CPP", "i", "projects/Arcade_IA/src/ARCADE.CPP", '#include "ARCADE.CPP"',
        "Contrasta el motor real contra NumPy en un montaje aislado")
    for module in ("flight_environment", "flight_network", "train_flight", "model_catalog"):
        add("tests/test_arcade_flight.py", "t", f"projects/Arcade_IA/tools/ai/{module}.py",
            f"projects.Arcade_IA.tools.ai.{module}", "Geometria, fisica, persistencia, exportacion y evaluacion P14")
    add("projects/Arcade_IA/src/NAVPOL.H", "i", "projects/Arcade_IA/src/NAVFAST.H", '#include "NAVFAST.H"',
        "ARCADE incorpora inferencia continua; NAVIA_LEGACY la excluye por limite de segmento")
    add("projects/Arcade_IA/src/ARCADE.CPP", "c", "projects/Arcade_IA/src/NAVFAST.H", "fastAction()",
        "El BOT usa el modelo nativo seleccionado y conserva las reglas del juego")
    for target in ("environment", "network"):
        add("projects/Arcade_IA/tools/ai/train.py", "i", f"projects/Arcade_IA/tools/ai/{target}.py", f"from projects.Arcade_IA.tools.ai.{target} import",
            "Reutiliza simulacion numerica y aprendizaje persistente")
    add("tests/test_navia_native.py", "t", "projects/Arcade_IA/tools/ai/train.py",
        "from projects.Arcade_IA.tools.ai import train as trainer",
        "Ejecuta tandas, compara continuacion exacta y verifica migracion del curriculum")
    add("projects/Arcade_IA/tools/ai/train.py", "r", "projects/Arcade_IA/config/navia.ini", "projects/Arcade_IA/config/navia.ini",
        "Lee parametros compartidos del entrenamiento y evaluacion")
    add("projects/Arcade_IA/tools/ai/train.py", "r", "projects/Arcade_IA/tools/ai/requirements.txt", "projects/Arcade_IA/tools/ai/requirements.txt",
        "Instala NumPy fijado exclusivamente en el entorno local")
    add("projects/Arcade_IA/tools/ai/environment.py", "r", "projects/Arcade_IA/models/roca.obj", "projects/Arcade_IA/models/roca.obj",
        "Obtiene el radio de colision de la malla usada por DOS")
    for name in ("environment", "network"):
        add("tests/test_navia_native.py", "t", f"projects/Arcade_IA/tools/ai/{name}.py", f"from projects.Arcade_IA.tools.ai.{name} import",
            "Prueba causalidad, persistencia, corrupcion y datos de entrada")
    add("tests/test_navia_native.py", "t", "projects/Arcade_IA/src/NAVFAST.H", "'NAVFAST.H'",
        "Contrasta sensores, Q y acciones contra Turbo C real")
    add("tests/test_navia_native.py", "r", "tests/fixtures/FASTTEST.CPP", "tests/fixtures/FASTTEST.CPP",
        "Compila casos de fisica e inferencia en un montaje aislado")
    for source in ("tests/fixtures/FASTTEST.CPP", "tests/fixtures/FASTEVAL.CPP"):
        add(source, "i", "projects/Arcade_IA/src/ARCADE.CPP", '#include "ARCADE.CPP"',
            "Usa simulacion e inferencia reales sin abrir BGI")
    add("projects/Arcade_IA/tools/windows/train_arcade_ai.py", "c", "tools/build.py", "recover_training_lock(ROOT)",
        "Recupera bloqueo solo sin procesos DOSBox, tambien si el JOB previo termino")
    add("tools/build.py", "r", "projects/Arcade_IA/src/NAVIA.CPP", "VSBOX_TRAINING_LOCK",
        "Reconoce la marca optativa y comprueba bloqueo antes de ejecutar el entrenador")
    add("tools/build.py", "c", "projects/Arcade_IA/tools/windows/live_arcade.py", "projects/Arcade_IA/tools/windows/live_arcade.py",
        "Modo --legacy o compilacion explicita: compilacion y supervisor DOS en Windows")
    add("projects/Arcade_IA/tools/windows/train_arcade_ai.py", "c", "projects/Arcade_IA/tools/windows/live_arcade.py", "projects/Arcade_IA/tools/windows/live_arcade.py",
        "Supervisa el mismo protocolo de cuadros en entrenamiento por comandos y copia de evaluacion")
    add("projects/Arcade_IA/tools/windows/live_arcade.py", "c", "projects/Arcade_IA/src/ARCADE.CPP", "VIEW.EXE --live",
        "Lanza el renderer incluido en el mismo EXE que comparte el ABI del cuadro")
    add("projects/Arcade_IA/tools/windows/live_arcade.py", "c", "projects/Arcade_IA/src/NAVIA.CPP", "--experience {samples}",
        "Lanza actores BGI ligados al coordinador; contrasta cierre, importacion y ACK")
    add("projects/Arcade_IA/tools/windows/live_arcade.py", "c", "projects/Arcade_IA/tools/windows/train_arcade_ai.py", "reader['checkpoint']",
        "Valida checksum, formato version 8 y arquitectura antes de lanzar experiencias")
    add("tests/test_arcade_ai.py", "t", "projects/Arcade_IA/tools/windows/live_arcade.py", "projects/Arcade_IA/tools/windows/live_arcade.py",
        "Prueba solicitudes antiguas, apertura, cierre y fallo de lanzamiento sin tocar modelos")
    add("projects/Arcade_IA/tools/windows/train_arcade_ai.py", "c", "tools/windows/run_python.ps1", "tools/windows/run_python.ps1",
        "Compila NAVIA con el Python local antes de lanzar el entrenamiento")
    add("projects/Arcade_IA/tools/windows/train_arcade_ai.py", "r", "projects/Arcade_IA/src/NAVIA.CPP", "projects/Arcade_IA/src/NAVIA.CPP",
        "Compila y archiva el entrenador en logs/ai antes de ejecutarlo")
    add("tests/fixtures/AITEST.CPP", "t", "projects/Arcade_IA/src/NAVIA.CPP", '#include "NAVIA.CPP"',
        "Incluye el entrenador real para probar sensores, curriculum, Q y archivos")
    add("tests/test_arcade_ai.py", "i", "tools/build.py", "tools/build.py",
        "Localiza DOSBox para el montaje aislado de NAVIA")
    add("tests/test_arcade_ai.py", "t", "projects/Arcade_IA/tools/windows/train_arcade_ai.py", "projects/Arcade_IA/tools/windows/train_arcade_ai.py",
        "Valida desde Python el checksum y la cabecera escritos por el entrenador C++ real")
    for model in ("nave", "bala", "roca", "vida"):
        add("projects/Arcade_IA/tools/windows/train_arcade_ai.py", "r", f"projects/Arcade_IA/models/{model}.obj", "for model in ('nave','bala','roca','vida')",
            "Copia los modelos a un montaje temporal para observar la politica sin interferir")
    for target in ("projects/Arcade_IA/src/NAVIA.CPP", "projects/Arcade_IA/src/ARCADE.CPP", "tests/fixtures/AITEST.CPP"):
        add("tests/test_arcade_ai.py", "t", target, target,
            "Copia fuentes reales al montaje desechable y compila el arnes con Turbo C")
    for model in ("nave", "bala", "roca"):
        add("tests/test_arcade_ai.py", "r", f"projects/Arcade_IA/models/{model}.obj", f"projects/Arcade_IA/models/{model}.obj",
            "Copia la malla al montaje temporal del entrenamiento")
    for path in ("src/paint_polygons.c", "src/paint_polygons.h"):
        add("tools/build.py", "r", path, '"' + Path(path).name + '"',
            "Copia el modulo optativo como PPOLY.C/H en BUILD")
    add("tests/fixtures/POLYTEST.C", "i", "src/paint_polygons.h", '#include "PPOLY.H"',
        "Prueba mediante el header publico preparado para DOS")
    add("tests/fixtures/POLYTEST.C", "t", "src/paint_polygons.c", "pp_paint(&scene",
        "Verifica pixels BGI, paginas, geometria, cuatro tonos difusos y vectores nulos")
    add("tests/test_tools.py", "t", "src/paint_polygons.c", '"src/paint_polygons.c"',
        "Prepara y enlaza el modulo real en un montaje DOS temporal")
    add("tests/test_tools.py", "r", "tests/fixtures/POLYTEST.C", '"tests/fixtures/POLYTEST.C"',
        "Copia y compila la regresion real de paginas y poligonos")
    add("tools/build-windows.bat", "c", "tools/windows/run_python.ps1", "windows\\run_python.ps1", "Entrada BAT usa el entorno Windows")
    add("tools/build-linux.sh", "c", "tools/linux/run_python.sh", "linux/run_python.sh", "Entrada Bash usa el entorno Linux")
    add("tools/build-windows.bat", "c", "tools/windows/build.py", "windows\\build.py", "Entrada anterior delega en Python")
    add("tools/build-linux.sh", "c", "tools/linux/build.py", "linux/build.py", "Entrada anterior delega en Python")
    add("tools/build.py", "r", "tools/RUN.BAT", '"RUN.BAT"', "Lee BAT para instalarlo con CRLF")
    add("tools/build.py", "c", "tools/RUN.BAT", 'f"RUN.BAT TURBOC3', "Invoca mediante DOSBox la copia del BAT propio instalada en BIN")
    add("tools/build.py", "c", "projects/FSSELECT/FSSEL.C", '"FSSEL.C"', "Compila el selector si hace falta y ejecuta su EXE antes del build")
    add("tools/build.py", "r", "config/settings.ini", '"settings.ini"', "Lee opciones compartidas del selector y la ruta DOSBox")
    add("tools/windows/capture_dosbox.py", "r", "config/settings.ini", 'builder.load_settings(ROOT)',
        "Reutiliza el mismo perfil VGA del build al preparar la sesion de capturas")
    add("tools/setup_turboc3.py", "r", "tools/RUN.BAT", '"RUN.BAT"', "Instala el BAT propio dentro del toolchain")
    add("tools/RUN.BAT", "c", "tools/DOSDATE.C", "IF EXIST C:\\tools\\DOSDATE.C TCC.EXE", "Compila auxiliar propio y ejecuta su binario")
    add("tools/generate_trig_lut.py", "w", "projects/3D/TRIGLUT.H", '"TRIGLUT.H"', "Escribe la tabla generada")
    for index in range(1, 6):
        add("src/main.c", "r", f"models/model{index}.txt", f"model{index}.txt", "loadModel abre el modelo por ruta DOS absoluta")
    for name in ("build", "setup_turboc3"):
        add("tests/test_tools.py", "t", f"tools/{name}.py", f'load_tool("{name}")', "Carga y prueba la herramienta real con recursos temporales")
    add("tests/test_tools.py", "t", "tools/reset_project.py", 'ROOT / "tools/reset_project.py"', "Ejecuta limpieza en un repositorio temporal")
    add("tests/test_tools.py", "t", "tools/project_map.py", 'load_tool("project_map")', "Comprueba estabilidad y reserva de IDs en árbol temporal")
    add("tests/test_tools.py", "t", "tools/release.py", 'load_tool("release")', "Verifica exclusiones, detección y exportación sin historial en repositorios temporales")
    add("tests/test_tools.py", "t", "tools/windows/run_python.ps1", 'ROOT / "tools/windows/run_python.ps1"', "Comprueba reutilizacion, argumentos con espacios, aislamiento y codigo de salida")
    add("tests/test_tools.py", "r", "environments/python-version", 'ROOT / "environments/python-version"', "Comprueba la version real del interprete local")
    add("tools/release.py", "r", "README.md", '(root / "README.md")', "Lee la versión visible del README para nombrar el paquete")
    add("tests/test_tools.py", "r", "projects/FSSELECT/FSSEL.C", 'ROOT / "projects/FSSELECT/FSSEL.C"', "Usa el fuente del selector para verificar caché y recompilación")
    add("tests/test_tools.py", "t", "projects/FSSELECT/FSSEL.C", "def test_real_selector_timeout_preserves_both_saved_modes", "Prueba opcional real en DOSBox: cuenta regresiva con modos guardados 0/1")
    add("tests/test_tools.py", "t", "tests/fixtures/SELKEY.C", 'ROOT / "tests/fixtures/SELKEY.C"', "Compila y ejecuta la regresión del repintado en un montaje DOS temporal")
    add("tests/fixtures/SELKEY.C", "i", "projects/FSSELECT/FSSEL.C", '#include "FSSEL.C"', "Incluye una copia del selector real con teclado simulado y contadores conio")
    for target in (".vscode/tasks.json", "tools/build.py", "tools/setup_turboc3.py", "tools/RUN.BAT", "src/main.c"):
        add("tools/project_map.py", "r", target, target, "Lee este archivo para validar conexiones declaradas")
    return sorted(edges), sorted(evidence, key=lambda item: (item["origen"], item["tipo"], item["destino"]))


def json_text(value):
    """Serializa datos UTF-8 con saltos reales y formato estable."""
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def build_bundle(date, old_revision=None):
    """Prepara toda la revisión en memoria antes de publicarla fuera del mapa."""
    paths = inventory()
    old_ids = previous_ids()
    # Conservar también el límite histórico: un ID retirado nunca se recicla.
    metadata_path = MAP / "proyecto.json"
    watermark = (json.loads(metadata_path.read_text(encoding="utf-8")).get("siguiente_id", 1)
                 if metadata_path.exists() else 1)
    next_id = max(max(old_ids.values(), default=0) + 1, watermark)
    ids = {}
    for path in paths:
        if path in old_ids:
            ids[path] = old_ids[path]
        else:
            ids[path] = next_id
            next_id += 1
    edges, evidence = collect_edges(paths, ids)
    details = runpy.run_path(str(Path(__file__).with_name("project_map_details.py")))
    units, extra_edges, extra_evidence = details["extract"](
        ROOT, paths, ids, {path: description(path) for path in paths})
    # Una evidencia revisada a mano tiene prioridad sobre otra extraida para el mismo enlace.
    evidence_by_edge = {(row["origen"], row["tipo"], row["destino"]): row for row in evidence}
    for row in extra_evidence:
        evidence_by_edge.setdefault((row["origen"], row["tipo"], row["destino"]), row)
    edges = sorted(set(edges) | set(extra_edges))
    evidence = [evidence_by_edge[key] for key in edges]
    revision = old_revision or subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    rows = ["# F id ruta descripcion / E origen tipo destino; cuatro columnas TSV"]
    rows.extend(f"F\t{ids[path]}\t{path}\t{description(path)}" for path in paths)
    rows.extend(f"E\t{source}\t{kind}\t{target}" for source, kind, target in edges)
    records = [{"id": ids[path], "ruta": path, "revision_git_base": revision,
                "sha256": units[path].sha, **units[path].metadata}
               for path in paths]
    project = {
        "nombre": "VSBOX", "raiz": "..", "actualizado_utc": date, "version_formato": "2.0",
        "revision_git_base": revision, "estado": "árbol de trabajo; incluye cambios locales",
        "entradas": ["README.md", ".vscode/tasks.json", "tools/windows/run_python.ps1", "tools/linux/run_python.sh", "tools/windows/build.py",
                     "tools/linux/build.py", "tools/windows/setup_turboc3.py",
                     "tools/linux/setup_turboc3.py", "src/main.c", "tools/reset_project.py",
                     "tools/release.py", "projects/Arcade_IA/tools/windows/train_arcade_ai.py", "projects/Arcade_IA/tools/linux/train_arcade_ai.py"],
        "cobertura": {"inventario": "completa dentro del alcance", "conexiones": "parcial",
                      "estructura_archivos": "todos los archivos del inventario",
                      "simbolos": "parcial; segun extractor y limites por archivo",
                      "comportamientos": "parcial; contratos y casos de prueba declarados"},
        "alcance": "Archivos propios actuales: código, configuración, modelos, pruebas y documentación",
        "exclusiones": sorted(EXCLUDED) + [ "environments/windows y environments/linux excepto .gitkeep", "config/FULLSCR.CFG", "projects/Arcade_IA/config/NAVIA.CFG", "logs de raiz y projects/Arcade_IA excepto .gitkeep", "projects/DOS/create_date/DATETIME.DAT (dato generado)", "LOG/DAT generados", "salidas raíz", "ZIP/EXE/OBJ/bytecode excepto mallas OBJ de models", "vsbox-install-*", "enlaces simbólicos"],
        "limites": ["Metadatos de .agents se verifican aparte y se excluyen del inventario para evitar autorreferencia",
                    "TURBOC3 y logs históricos excluidos; permanecen como datos locales sin publicar",
                    "No demuestra todas las llamadas internas ni comportamiento gráfico o compatibilidad Linux real",
                    "Nuevos archivos sin descripción específica requieren revisar sus relaciones",
                    "C/C++ y scripts: extraccion lexica sin compilar, preprocesar ni resolver llamadas indirectas",
                    "Pruebas referenciadas no se ejecutan ni se consideran aprobadas al publicar el mapa"],
        "siguiente_id": next_id
    }
    contracts = {"contratos": [
        {"id": "navia_proximidad", "origen": "projects/Arcade_IA/tools/ai/flight_environment.py",
         "entrada": "R/v15 habitual, native15; continuar R15 o ampliar P14 sin modificar origen",
         "regla": "NAVNN13/version15/R*.Q: 51 entradas, seis teclas, mismos cuerpos/fisica P14. Detector esferico de3*radio_nave33; interseccion contra asteroides activos sin pickups. Elegir minima distancia a superficie con desempate por indice. Entradas48/49/50 son XYZ centro_roca-centro_nave /120, limitadas a[-1,1], cero al no detectar. No modifica hitbox11 ni causa dano. Premio acotado+/-0.08 por separacion XZ propia con roca anterior fija, solo dentro del corredor delantero radio_roca+19; no paga espera, avance Y, destruccion ni cambio de objetivo. La guia cercana prevalece sobre punteria. P14->R15 conserva capas, sesgos y contadores, anade tres columnas cero antes del sesgo; politica inicial conservada numericamente, replay/metricas nuevos. F3/F6 esfera azul y segmento rojo. Se mantiene P14 y respaldo; continuar aprende nuevas entradas. No acredita mejora sin nueva evaluacion.",
         "salidas": ["projects/Arcade_IA/logs/ai/native15/LAST.npz", "projects/Arcade_IA/logs/ai/native15/LAST.Q", "projects/Arcade_IA/logs/ai/native15/STATUS.json"],
         "evidencia": "flightNearest, FlightBatch.proximity, FlightBatch.step, FlightLearner.from_flight, flightObserve y train"},
        {"id": "navia_vuelo_3d", "origen": "projects/Arcade_IA/tools/ai/train_flight.py",
         "entrada": "P/v14 anterior --native-v14, native14: X/Z de vuelo, profundidad Y; --new o --resume compatibles",
         "regla": "NAVNN12/version14/P*.Q: 48 entradas, seis teclas y valor interno. 17 rayos 3D de alcance360 sin traseros, esferas objeto+nave11. Punteria fina +Y desde Y+19, objeto fisico mas cercano de alcance650. Movimiento diagonal normalizado, disco120, camara12/35/80, tres vidas, disparo y escudo de un contacto recargado por energia. Simulacion numerica de20ms, decisiones de6 pasos; SGD/replay, guias de entrenamiento desde sensores y evaluacion reservada sin exploracion. Curriculum de cuatro ejercicios por deficit y partidas mixtas; feedback fijo sin ramas. Reloj por ejecucion; Ctrl+C/STOP y limite guardan pesos, replay, escenas, RNG y curriculum. Catalogo por fecha; P no importa N/M/L. Estado muestra evaluated_decisions para no atribuir mediciones antiguas a pesos nuevos. No hay observador P ni prueba de calidad sin entrenar.",
         "salidas": ["projects/Arcade_IA/logs/ai/native14/LAST.npz", "projects/Arcade_IA/logs/ai/native14/LAST.Q", "projects/Arcade_IA/logs/ai/native14/STATUS.json", "projects/Arcade_IA/logs/ai/native14/REPORT.json", "projects/Arcade_IA/logs/ai/native14/REPORT.txt"],
         "evidencia": "FlightBatch, FlightLearner, flightObserve, flightAim, train y evaluate"},
        {"id": "navia_lateral", "origen": "projects/Arcade_IA/tools/ai/sector_environment.py",
         "entrada": "N/v13 anterior, [native13], inicio desde cero o N guardada compatible",
         "regla": "Siete rayos exactos: tres paralelos +Z (centro y alas +/-14.56,-9.36), dos diagonales y dos laterales. "
                  "Sin rayos posteriores. Interseccion con esfera radio objeto+nave11 sin margen extra, alcance180. "
                  "sphereRayEntry y NumPy proyectan en doble precision con norma explicita y primero origen dentro/en esfera, evitando falso libre tangente; "
                  "19 entradas: siete parejas distancia/tipo y cinco posiciones/municion. NAVNN11/version13/N*.Q; "
                  "las cinco salidas se conservan fisicamente pero W/S quedan constantes negativas. Exploracion, "
                  "bootstrap, replay, simulador y DOS solo admiten 0/2/8/16/18/24. Z inicial cero como ARCADE; "
                  "paredes se practica en X. Guias de esquiva, punteria y vida solo al aprender desde sensores; "
                  "recoger paga progreso X. No convierte pesos/replay L/M, ni cambia modelos anteriores. "
                  "SGD fijo .003, feedback base sin calibracion y adaptive_probes=false; mantiene repaso por deficit. "
                  "Evalua cada500000: 32 partidas y 64 por habilidad. Recuperacion exige seis regresiones de juego, "
                  "maximo dos por ancla, separadas diez millones de transiciones; no divide tasa. Guarda limites "
                  "en LAST. F3 une impactos al objeto y dibuja envolvente de deteccion. Requiere recompilar ARCADE. "
                  "Nueve horas; sin entrenamiento, pruebas ni compilacion en esta revision",
         "salidas": ["projects/Arcade_IA/logs/ai/native13/LAST.npz", "projects/Arcade_IA/logs/ai/native13/STATUS.json",
                     "projects/Arcade_IA/logs/ai/native13/RESULTADO.LOG", "projects/Arcade_IA/logs/ai/N{hidden}{width:02d}.Q"],
         "evidencia": "lateral_inputs, castLateralRay, keyMask, applyAction, project_controls, fit, choose_start y train"},
        {"id": "navia_hull", "origen": "projects/Arcade_IA/tools/ai/sector_environment.py",
         "entrada": "M/v12 mediante --native-v12, [native12], fuente L opcional y dos sondas de alas",
         "regla": "Conserva ocho sectores L y agrega dos rayos +Z desde (+/-14.56,0,-9.36), puntas nominales "
                  "de nave.obj a escala 5.2. Banking visual no gira colisiones/sondas. Rayo contra esfera de "
                  "radio objeto+nave+8, alcance 180 y tipo mas cercano; centro L sigue siendo sector. "
                  "25 entradas: sectores 0..15, parejas de alas 16..19, posicion/municion 20..24. Cinco teclas "
                  "y NAVNN10/version12/M*.Q; maximo 1062 parametros. Fisica/recompensas iguales a L, no se "
                  "ensancha la colision real. native12 se elige con --native-v12; --native-v11 conserva native11. "
                  "Solo continuar una L elegida transfiere pesos; columnas nuevas cero, posiciones/capas, "
                  "pesos/objetivo, RNG, contadores y feedback conservados; no transfiere replay, escenas, "
                  "anclas adaptativas ni aprobaciones. INITIAL.Q conserva la L fuente; referencias/habilidades "
                  "se miden nuevamente. Calibracion parcial conserva bloque y convierte su ancla/remide referencia. "
                  "El respaldo original no se modifica. SGD/guardado/evaluacion/cierre usan el contrato central. "
                  "Inicio elegido en terminal o --new/--resume: no transfiere automaticamente por hallar L. "
                  "--new reinicia pesos/memoria/calibracion y respalda el estado previo antes de resetear. "
                  "Sin terminal exige eleccion explicita. Panel/STATUS informan origen. M: nueve horas, "
                  "hasta 1.35 horas/15% en comparaciones. DOS --legacy rechaza M para no usar NAVEXP06 de 21 entradas. "
                  "Catalogo muestra fechas, sin categorias de calidad. Sin pruebas, compilacion ni entrenamiento de esta revision",
         "salidas": ["projects/Arcade_IA/logs/ai/native12/LAST.npz", "projects/Arcade_IA/logs/ai/native12/BEST.npz", "projects/Arcade_IA/logs/ai/native12/SKILLS.npz", "projects/Arcade_IA/logs/ai/native12/INITIAL.Q", "projects/Arcade_IA/logs/ai/native12/STATUS.json", "projects/Arcade_IA/logs/ai/native12/METRICS.jsonl", "projects/Arcade_IA/logs/ai/native12/RESULTADO.json", "projects/Arcade_IA/logs/ai/native12/ADAPTIVE.jsonl", "projects/Arcade_IA/logs/ai/M{hidden}{width:02d}.Q"],
         "evidencia": "SectorBatch.inputs, SectorLearner.from_sectors, expand_front_inputs, start_hull, castWingRay, keyObserve, readKeyNetwork y publish_catalog"},
        {"id": "navia_central", "origen": "projects/Arcade_IA/tools/ai/train_sectors.py", "entrada": "[native13] N anterior; --native-v12/v11 conservan [native12]/[native11]",
         "regla": "N usa el contrato navia_lateral. Detalle compatible L/M lessons6: SectorBatch comparte fisica, sectores y pickup; "
                  "SectorLearner conserva L de 21 entradas/NAVNN09 y M de 25/NAVNN10, Q factorizado y softsign. Proyecta pesos "
                  "opuestos y sesgos con margen neutral minimo .02; explora 18 mascaras legales. El lector DOS no cambia. "
                  "Replay 65536, SGD inicial .005 y dos ajustes cada 128 transiciones. Evaluacion cada 500000, "
                  "32 partidas normales y 16 por habilidad; mide controles opuestos, inmovilidad y bloqueo. "
                  "Guias .25 solo en replay del ejercicio: paredes supervisa ejes sin margen; esquiva "
                  "evita indestructibles frontales y recuperacion alinea con pickup segun sectores. "
                  "No usan posiciones ocultas ni sustituyen acciones. Esquiva solo indestructibles; "
                  "pickup del ejercicio desplazado 35..60 unidades lateralmente. "
                  "Los cuatro ejercicios se practican desde el inicio, con prioridad por deficit/fase. "
                  "Entrenar ejercicios cuesta .005 por decision y fallarlos .5; esquinas pagan progreso por eje. "
                  "SKILLS.npz se selecciona con paredes>=80%, dos mejoras consecutivas y limites de juego: "
                  "bloqueo<=35%, vida>=75% y utilidad>=BEST-max(2,40% de su valor absoluto). Prioriza habilidad "
                  "mas debil, cantidad dominada y media; a igual rango admite mejora de calidad. "
                  "Un candidato debe mantener >=80% en cada habilidad ya dominada por el ancla. "
                  "Tres regresiones de juego sin progreso compensatorio o perdida de habilidad dominada "
                  "superior a 25 puntos porcentuales recuperan SKILLS del mismo contrato/feedback, nunca "
                  "BEST sin paredes dominadas. Vacian replay, remiden y conservan hitos/contadores/RNG. "
                  "Solo regresion de juego reduce tasa hasta .0005; no la reduce por olvido de habilidades. "
                  "LAST/STATUS guardan tasa, recuperaciones y evidencia; RECOVERY.jsonl registra eventos. "
                  "Migrar lessons1..5 respalda checkpoints/informes/feedback/ramas y conserva politica, hitos, "
                  "progreso y contadores/RNG de LAST. Proyecta solo si faltaba; filtra ejercicios obsoletos y "
                  "mascaras opuestas del replay, conservando muestras normales legales. Reinicia escenas, "
                  "mediciones/referencias/seleccion y restablece tasa inicial, sin reiniciar feedback final. "
                  "Reinicia referencia/prueba adaptativa y refuerzos incompatibles, preservando cuentas historicas. "
                  "Conserva fase/factores/tiempo/avance de feedback; no despliega evidencia anterior. "
                  "Feedback calibra primero: referencia antes del bloque, 250000 transiciones por prueba, "
                  "tres rondas de 24 semillas reservadas, multiplicadores .5..3, paso propio por factor y "
                  "cobertura. Aceptar exige utilidad emparejada sobre 1.96 errores estandar y protege puntos, "
                  "vida, bloqueo y muertes. Tras aceptar rota; tras dos rechazos reduce solo ese paso. "
                  "Al cambiar factores recupera politica aceptada si corresponde y vacia replay. "
                  "Tras 18 pruebas o una hora activa fija el perfil; LAST reanuda fase final sin recalibrar. "
                  "La busqueda usa parametros guardados, no defaults nuevos del INI. Convertir format1 a format2 "
                  "conserva direccion/paso y bloque restante; si cambia la proyeccion remide solo el ancla, sin "
                  "perder la prueba/replay. La evidencia anterior se marca historica. Una migracion lessons4 "
                  "sin feedback_preserved recupera una sola vez el feedback final del respaldo registrado si "
                  "el actual sigue calibrando: respalda, descarta su prueba inconclusa, invalida mediciones y "
                  "guarda trazabilidad. No retrocede una busqueda nueva finalizada ni modifica un proceso abierto. "
                  "FEEDBACK.jsonl y FEEDBACK_BEST.json distinguen intentos y perfil elegido. "
                  "AdaptiveTraining format2 conserva format1 y rota habilidades debiles; una referencia nueva "
                  "no borra refuerzos. Tres mediciones sin avance y 1500000 pasos refuerzan practica; "
                  "si persiste, compara base/control/candidato desde el mismo checkpoint completo, "
                  "500000 pasos por rama, doble tras cuatro rechazos y cuadruple tras ocho. "
                  "Tasa x2/.5/4/.25/1.5/.75 acotada; factor +/-20% ampliable hasta 50%. "
                  "Replay vacio en ambas si cambia recompensa. "
                  "Mide 32 partidas normales y 32 por habilidad en bancos separados de validacion/holdout. "
                  "Seleccion emparejada protege habilidades dominadas y limites de puntos, vida, muertes y bloqueo. "
                  "Si faltan habilidades, utilidad sola no reinicia estancamiento ni aprueba un cambio. "
                  "Si falla candidato usa control seguro o base. Feedback nuevo invalida ancla SKILLS incompatible; "
                  "Agotadas comparaciones, el refuerzo barato sigue rotando habilidades sin ramas nuevas. "
                  "no sustituye evidencia normal por mediciones de ajuste. Presupuesto por ejecucion menor de "
                  "M:1.35 horas/15% de nueve horas; L:1.2 horas/15% de ocho horas; maximo 96 intentos. Ctrl+C/tiempo conserva ramas parciales; "
                  "LAST confirma decision y pesos juntos antes de retirar archivos ADAPT temporales. "
                  "STATUS/panel/informe y ADAPTIVE.jsonl distinguen pasos auxiliares y trayectoria seleccionada. "
                  "steps=0 usa time_hours del INI (actualmente ocho horas); ambos cero esperan parada. Ctrl+C/STOP/tiempo "
                  "cancelan mediciones y guardan antes del informe, sin holdout ni paciencia en modo temporal. "
                  "Reserva final 30 s (maximo 5% del limite) para medir LAST, cerrando comparacion con "
                  "control seguro/base; una medicion incompleta no declara evaluado el estado final. "
                  "Ejercicios por deficit, 25% de reinicios normales y epsilon de ejercicios al menos .25; "
                  "dominio exige 80% dos mediciones seguidas de todas las habilidades. Ayudas solo al aprender; "
                  "fisica/puntos/objetivo de evaluacion fijos. BEST exige referencias, "
                  "elegibilidad y dominio; despliegue requiere holdout y respalda L*.Q/NET.CFG/NAVIA.CFG=11. "
                  "STATUS bloqueado en Windows no aborta LAST; otros errores siguen visibles. Informes "
                  "separan LAST/BEST/SKILLS y evidencia anterior. Catalogo auxiliar no cancela LAST si falla. "
                  "Revision sin entrenar ni probar; no garantiza calidad",
         "salidas": ["projects/Arcade_IA/logs/ai/native11/LAST.npz", "projects/Arcade_IA/logs/ai/native11/BEST.npz", "projects/Arcade_IA/logs/ai/native11/SKILLS.npz", "projects/Arcade_IA/logs/ai/native11/INITIAL.Q", "projects/Arcade_IA/logs/ai/native11/STATUS.json", "projects/Arcade_IA/logs/ai/native11/METRICS.jsonl", "projects/Arcade_IA/logs/ai/native11/RESULTADO.LOG", "projects/Arcade_IA/logs/ai/native11/RESULTADO.json", "projects/Arcade_IA/logs/ai/native11/FEEDBACK.jsonl", "projects/Arcade_IA/logs/ai/native11/FEEDBACK_BEST.json", "projects/Arcade_IA/logs/ai/native11/RECOVERY.jsonl", "projects/Arcade_IA/logs/ai/L{hidden}{width:02d}.Q", "projects/Arcade_IA/logs/ai/NET.CFG", "projects/Arcade_IA/config/NAVIA.CFG"],
         "evidencia": "SectorBatch.step, Lessons.reset, SectorLearner.fit, RewardFeedback.continue_saved, RewardFeedback.adopt_final, AdaptiveTraining.observe/run/select/complete/cleanup, migrate_stability, skill_regression, train_sectors.train, evaluate, final_report y deploy"},
        {"id": "navia_inicio", "origen": "projects/Arcade_IA/tools/ai/training_start.py",
         "entrada": "start_mode, terminal interactiva, --new/--resume, catalogo por fecha y checkpoint actual",
         "regla": "Antes de aprender elige continuar una IA guardada o desde cero (Enter recomienda cero). "
                  "Sin terminal exige flags o modo explicito; el catalogo de inicio filtra versiones compatibles. "
                  "--resume usa carpeta actual completa o IA mas reciente; seleccion interactiva permite otra fecha. "
                  "NPZ externo conserva pesos/feedback con memoria/escenas nuevas; Q conserva pesos/contadores. "
                  "--new respalda estado existente y reinicia pesos, replay, calibracion y referencias. "
                  "La eleccion del padre pasa al hijo background sin otra pregunta. Panel y STATUS muestran modo. "
                  "Las elecciones no afectan --status/--stop/--catalog ni evaluacion. No inicia trabajo durante la revision",
         "evidencia": "choose_start, start_saved y train_sectors.main/train"},
        {"id": "arcade_catalogo", "origen": "projects/Arcade_IA/tools/ai/model_catalog.py",
         "entrada": "LAST.npz L/v11, M/v12 o N/v13, respaldos IA-* y opcion --catalog",
         "regla": "Lee solo meta/pesos, valida y exporta NAVNN09/10/11 sin replay, inferencia ni entrenamiento. "
                  "Bloqueo compartido y escrituras atomicas. Una copia Nxxxxxxx.Q por tanda, actualizada al guardar; "
                  "las anteriores conservan su identidad. No publica BEST/SKILLS ni categorias de calidad. "
                  "MODELS.json formato2 conserva historial, huella y origen; MODELS.IDX muestra hasta 512 fechas "
                  "YYYY-MM-DD HH:MM:SS locales. --catalog importa solo LAST y respaldos explicitamente conservados. "
                  "Migrar formato1 renueva el indice sin borrar pesos antiguos del disco. "
                  "ARCADE pagina cuatro filas; NAVCAT.H valida dimensiones/rango/checksum "
                  "antes de cambiar arquitectura/pesos. Error conserva politica anterior. PLAY.CFG guarda nombre "
                  "8.3 validado y precede NET.CFG al iniciar; si no es valido recurre al flujo anterior. "
                  "Eleccion manual no modifica NET.CFG/L*.Q. Experimentos no publican salvo --catalog explicito. "
                  "Sin compilacion DOS ni pruebas de esta incorporacion",
         "salidas": ["projects/Arcade_IA/logs/ai/MODELS.IDX", "projects/Arcade_IA/logs/ai/MODELS.json", "projects/Arcade_IA/logs/ai/MODELS/{name}.Q", "projects/Arcade_IA/logs/ai/PLAY.CFG"],
         "evidencia": "checkpoint_bytes, publish_catalog, readCatalogPage, loadCatalogNetwork, saveCatalogChoice y loadCatalogChoice"},
        {"id": "navia_nativo", "origen": "projects/Arcade_IA/tools/ai/train.py", "entrada": "projects/Arcade_IA/config/navia.ini y estados numericos de ARCADE",
         "regla": "Variante explicita --native-v9, sin DOSBox ni selector; --legacy conserva el CPP visual. Un aprendiz con 16 entornos, 32 entradas y rayos de 180 (v5/7 conservan 360), Double DQN/Adam y replay 32768. Curriculum global persistente: vacio, solo amarillos, solo rojos, solo blindados; cada fase recoge curriculum_steps=4096 decisiones redondeadas al lote. El vacio usa episodios de 2 s, no respawns ni bonus por esperar; conserva sensores libres y telemetria real. Los tipos se mantienen al reaparecer. Despues solo partidas normales con semilla del sistema guardada una vez. LAST guarda fase/progreso, escenas, RNG, objetivo, replay y optimizador; continuaciones antiguas inician una vez la fase vacia sin borrar pesos. Validacion/holdout siguen normales y reservados. Paciencia y despliegue automatico solo tras las cuatro fases. NAVNN07/version 9, softsign, pesos/sesgos [-1,1] y objetivo h(r/8+gamma*h_inversa(Qn)). native9 separa los datos antiguos; entrenamiento rechaza versiones 5/7. Configuracion > IA recarga; lectores 5/7 conservan 360 unidades",
         "salidas": ["projects/Arcade_IA/logs/ai/native9/LAST.npz", "projects/Arcade_IA/logs/ai/native9/BEST.npz", "projects/Arcade_IA/logs/ai/native9/METRICS.jsonl", "projects/Arcade_IA/logs/ai/native9/STATUS.json", "projects/Arcade_IA/logs/ai/NAVIA9.Q", "projects/Arcade_IA/logs/ai/NAVIA9.VAL", "projects/Arcade_IA/config/NAVIA.CFG"],
         "evidencia": "train, evaluate, promote, Learner, Batch, loadFastModel y fastAction"},
        {"id": "navia_aprendizaje", "origen": "projects/Arcade_IA/src/NAVIA.CPP", "entrada": "NAVIA DOS --legacy: rayos, limites, teclas y recompensas del juego",
         "regla": "Hasta 16 ventanas, aprendiz unico con transacciones y actores asincronos. Normal: K/version 10, 21 entradas continuas y cinco teclas independientes; contrato navia_teclas. Red 1..3 capas x 4..16 y parametros [-1,1], objetivo cada 1000 ajustes. train-v8 conserva expresamente C/version 8, 16 entradas/27648 estados/diez acciones, replay 128, lr .0005 y penalizacion inmediata al vaciar; versiones S/B/tabulares siguen aisladas. NET.CFG selecciona lectores; no convierte pesos ni experiencias. V alterna datos/red/valores, Ctrl+V abre observador 2x, MAX dibuja a 2 Hz. Evaluar informa supervivencia, esquivas y balas; episodios no equivalen a calidad",
         "salidas": ["projects/Arcade_IA/logs/ai/NAVIA.Q", "projects/Arcade_IA/logs/ai/NAVIA.BAK", "projects/Arcade_IA/logs/ai/NAVIA.LOG", "projects/Arcade_IA/logs/ai/NAVIA.LCK", "projects/Arcade_IA/logs/ai/STOP.AI", "projects/Arcade_IA/logs/ai/NET.CFG", "projects/Arcade_IA/logs/ai/C{hidden}{width:02d}.Q", "projects/Arcade_IA/logs/ai/LIVE.REQ", "projects/Arcade_IA/logs/ai/LIVE0.BIN", "projects/Arcade_IA/logs/ai/LIVE1.BIN"],
         "evidencia": "observeState, updateQ, runEpisode, saveLearning, loadLearning y acquireTraining"},
        {"id": "rango_neuronal", "origen": "projects/Arcade_IA/src/NAVNET.H", "entrada": "Suma completa de pesos por activaciones mas sesgo",
         "regla": "Softsign h(s)=s/(1+abs(s)) despues de cada suma; entradas, activaciones, pesos y sesgos [-1,1]. Retropropagacion usa (1-abs(a))^2. Qn=h(Q/8); objetivo h(r/8+gamma*h_inversa(Qn_siguiente)). DOS actual NAVNN09/version 11/L*.Q; K/version 10 se conserva:  21 entradas, cinco teclas y valor interno factorizado. C/v8 conserva sus 16 entradas y diez acciones; Python NAVNN07/version 9 conserva 32 entradas y diez acciones. Los formatos no se reinterpretan. Coordenadas, tiempos y metricas mantienen unidades",
         "evidencia": "nnNormalize, nnRestore, nnDerivative, softsign, inverse_softsign, neuralTarget y pruebas de gradiente/rango"},
        {"id": "navia_curriculum_visual", "origen": "projects/Arcade_IA/src/NAVIA.CPP", "entrada": "Modelo Q y contador learning.decisions",
         "regla": "BGI con --legacy; VSBOX_MEDIUM_MODEL activa -mm y NAVIA_TRAIN separa codigo del renderer para no exceder 64 KiB por segmento. L/v11 desactiva curriculum y empieza mixto. Versiones anteriores: cuatro tandas de 4096 decisiones: vacio, amarillos, rojos, indestructibles; despues mixto con semilla persistida. Vacio V10 dura 4 s para observar los dos segundos sin balas; formatos anteriores conservan 2 s. En V10 la tanda cambia entre partidas, sin finales falsos. Sin premios por esperar y disparos vacios con coste. resetRock aplica el hook solo en NAVIA. CUR guarda base/semilla con checksum, CUT temporal y CUB copia. Actores siguen progreso al refrescar; evaluar no activa curriculum",
         "salidas": ["projects/Arcade_IA/logs/ai/{modelo}.CUR", "projects/Arcade_IA/logs/ai/{modelo}.CUT", "projects/Arcade_IA/logs/ai/{modelo}.CUB"],
         "evidencia": "loadCurriculum, saveCurriculum, curriculumPhase, aiCurriculumRock y checkCurriculum"},
        {"id": "arcade_diagnostico", "origen": "projects/Arcade_IA/src/NAVDBG.H", "entrada": "F3/F6 durante partida/pausa; apagados al iniciar",
         "regla": "F3 dibuja esferas; en vuelo infinito solo anillos de camara X/Z sin pared magenta, y en clasico/laboratorio sensores; F6 oculta carretera, mallas, HUD y cursor sin cambiar tiempo/fisica. "
                  "N y alas M separan rayo fisico cian (radio objeto), prediccion amarilla punteada y envolvente gris "
                  "(radio objeto+nave, M conserva margen8). Rojo indica contacto actual calculado por sweptHit. "
                  "L/M mantienen apertura de sectores/eje gris, con deteccion hacia objeto real. "
                  "Sin red hay previa N. No cambia pesos ni observaciones del modelo. Se compila ARCADE real; "
                  "el arnes comprueba F6 y reglas, sin editor para respetar DGROUP; el laboratorio se valida separado",
         "evidencia": "handleUI, renderFrame, drawCollisionDebug, debugContact, debugPhysicalRay, debugSensors y sphereRayEntry"},
        {"id": "arcade_laboratorio", "origen": "projects/Arcade_IA/src/NAVDBG.H",
         "entrada": "ARCADE --debug/--debug-capture y escena INI; tools/windows/debug_arcade.py",
         "regla": "Modo explicito anterior a carga IA, audio y puntajes: escena congelada sin aprendizaje. "
                  "Vista cenital X/Z con escala uniforme sin perspectiva para mallas y sensores; Y ordena caras. "
                  "El laboratorio y N dibujan segmento lateral con topes, no rectangulo de movimiento Z. "
                  "Nave solo X [-108,108], Y5/Z0; hasta diez rocas con XYZ/radio/tipo. Escala y radio coherentes. "
                  "Plantilla profile12/13 selecciona sensores M/N sin cargar pesos. F5 recarga, F6 geometria sola, "
                  "F7 paso fisico20ms y F8 BMP/LOG. Captura lee framebuffer BGI real y el lanzador convierte a PNG. "
                  "Catorce escenas (doce N y dos M) contrastan todos los rayos N y alas M con cuadratica independiente "
                  "float64 y SectorBatch.inputs; incluye tangencia, contacto, separacion, altura y oclusion. "
                  "--case limita capturas. No demuestra aprendizaje ni fluidez. NAVIA legacy no incorpora editor",
         "salidas": ["projects/Arcade_IA/logs/diagnostics/geometry-{session}/{scene}.BMP",
                     "projects/Arcade_IA/logs/diagnostics/geometry-{session}/{scene}.LOG",
                     "projects/Arcade_IA/logs/diagnostics/geometry-{session}/RESULTADO.json"],
         "evidencia": "debugLabLoad, debugLabPlace, debugLabSave, handleDebugLabInput, runDebugLab, verify_scene y reference_ray"},
        {"id": "arcade_partidas", "origen": "projects/Arcade_IA/src/ARCADE.CPP", "entrada": "WASD, Espacio, G, P, Esc, Enter, F3/F6 y tres letras; IA clasica aislada",
         "regla": "Cinco mallas precargadas, 422 caras (402 sin orbe, 378 sin pickups); 27 cuerpos ABI, vida y energia reservadas aparte. PERSONA y redes P14/R15 usan vuelo XZ infinito con origen movil; IA CLASICA mantiene reglas anteriores. Sin terreno en juego interactivo; observador y entrenamiento conservan rejilla y perfiles historicos. Rojas/amarillas destructibles, gris absorbe; amarillo repone o recarga tras 10 s en cero. Vida verde cada 35..60 s si faltan vidas, contacto hasta tres, en juego y L/v11. HUD: corazones arriba izquierda, puntos derecha, balas llenas/vacias abajo izquierda y red BOT derecha. Sin boton/Tab/R ni info tecnica en vuelo. Impacto HIT/destello; muerte DEATH y explosion .85 s, DYING espera 2.5 s con fisica congelada; PERSONA pide iniciales y BOT se guarda una vez/reintenta con Enter ante error. En vuelo 3D rocas/pickups se retiran segun profundidad de camara mas radio negativa; IA clasica usa -220 y perfiles antiguos -75; caras recortadas al plano cercano. BOT usa sensores internos; F3 permite verlos en juego y el observador los dibuja siempre. INT09 se restaura y LivePacket conserva 2114 bytes",
         "salidas": ["projects/Arcade_IA/logs/ARCADE.DAT"], "evidencia": "buildScene, updateGame, installKeyboard, restoreKeyboard y appendScore"},
        {"id": "arcade_vuelo_circular", "origen": "projects/Arcade_IA/src/ARCADE.CPP", "entrada": "Inicio > PERSONA o IA P14/R15; WASD/Espacio/G y F3",
         "regla": "Vuelo 3D interactivo: W/S suben/bajan en Z, A/D en X, Y profundidad y diagonales normalizadas. Sin pared: radio120 es umbral del origen movil. Al superarlo, trasladar por el exceso en sentido contrario todos los cuerpos activos y sus posiciones anteriores, vida, energia, camara y foco; conservar velocidad de camara. Mantiene separaciones, proyeccion, rayos y barridos; no acumula posicion absoluta. Nuevas rocas y pickups se distribuyen alrededor del foco actual con los mismos rangos y tiempos. Sin terreno; rocas XYZ, balas y pickups avanzan en profundidad Y. Nave y anillos de camara en X/Z con Y=0. Camara sigue X/Z con radio muerto12, cercano35/lento1.2 por segundo y lejano80/rapido6; transicion smoothstep y velocidad filtrada por dt. F3 muestra solo anillos gris/cian/verde, sin atribuir sensores N al modo nuevo. G activa carga inicial hasta un solo contacto; absorber no resta vida ni suma shipHits, y agota la carga. Contacto con orbe azul repone una carga sin apilar; aparece si falta carga, primera espera8s. Quinta malla energia.obj, radio fuente1/escalado8, Body propio fuera de Body[] y LivePacket. Pausa congela camara/escudo/apariciones. IA CLASICA/NAVIA/laboratorio mantienen reglas y formatos; no se activa una red clasica sobre vuelo 3D. P14/R15 conservan pesos/formato e interpretan posicion como coordenadas locales; su entrenamiento nativo conserva disco120 y no acredita adaptacion al vuelo infinito. Regresion DOS en ejecutables separados respeta tablas de Turbo C",
         "evidencia": "startGame, updateGame, recenterFlightWorld, resetRock, updateFlightCamera, updateEnergyPickup, behindFlightCamera, drawCollisionDebug, checkInfiniteFlight, checkSpaceFlight y test_real_arcade"},
        {"id": "arcade_intro", "origen": "projects/Arcade_IA/src/ARCADE.CPP", "entrada": "Inicio > PERSONA/IA, solo arcade interactivo", "regla": "INTRO dura 4 s y conserva nave, rocas, proyectiles y camara visibles del selector. Convertir Y/Z para vuelo circular conserva todas las caras proyectadas y su recorte; encuadre horizontal410 a320, pose de nave a centro y camara a base exacta mediante smoothstep. resetMenuRock reserva al nacer la zona central de radio92+radio_roca+radio_nave+24; incluye la envolvente del movimiento de menu y el trayecto al centro. INTRO conserva X/altura de cada roca: solo avance comun en profundidad con velocidad85 a95 y giro habitual, sin desvios ni aceleraciones individuales. Conserva tipos y tamanos. Retirar solo tras camara; sin crear rocas durante INTRO. Proyectiles decorativos salen sin impactos ni puntos. Movimiento/disparo/IA, dano y contadores de partida esperan PLAYING; HUD aparece al entregar control. Entonces las rocas retiradas usan el spawner normal. Esc cancela sin guardar; M conserva silencio. startGame sin argumento sigue inmediato para entrenar; NAVIA_LEGACY no reserva ni compila poses cinematicas. Reglas, modelos y observador conservados", "evidencia": "beginArcadeGame, introCamera, updateIntro, startGame, projectWorld, clipNearFace, checkContinuousIntro, checkEntryHUD y test_real_arcade"},
        {"id": "arcade_menus", "origen": "projects/Arcade_IA/src/ARCADE.CPP", "entrada": "Flechas/Enter, Esc/P y clic izquierdo",
         "regla": "MENU: INICIO, CONFIGURACION, PUNTUACIONES, EXIT. Inicio y submenus tienen botones compactos a la izquierda sin panel/relleno negro; comparten limites de dibujo/clic. Decorado interactivo continuo sin terreno: trayectoria programada X/Y/Z, rocas generadas fuera de la zona central reservada para el inicio, disparos visuales cada 2.4 s y camara cercana con giro/inclinacion suaves. Rocas se reciclan cuando profundidad respecto a la vista mas radio es negativa, sin corte fijo en Z=-120. No ejecuta IA ni altera contadores/pesos/RNG de aprendizaje; no acredita capacidad del modelo. INICIO abre PERSONA/IA/VOLVER y requiere modelo valido para IA; elegir piloto inicia INTRO antes de PLAYING. Configuracion inicial: audio, IA y volver; IA ofrece elegir entrenamiento/volver sin selector de control duplicado. En pausa clasica conserva cambio de control/modelo; en vuelo circular solo cambia modelo sin activar IA incompatible. Partida congelada y retorno al origen. Esc/P abre REANUDAR/CONFIGURACION/SALIR; salir registra puntaje. Puntuaciones muestra cinco mejores. Clic sostenido no repite. ARCADE_NO_MAIN excluye entrada/carga/observador solo en el arnes; sus fases numerica/grafica separadas y -O -Z -d respetan tablas de Turbo C",
         "evidencia": "arcadeButtonCount, arcadeButtonTop, activateArcadeButton, handleUI, handleArcadeControlClick y renderFrame"},
        {"id": "arcade_musica", "origen": "projects/Arcade_IA/src/ARCADE.CPP", "entrada": "Estado MENU, PLAYING, PAUSED, ENTER_NAME o SAVED y tecla M",
         "regla": "Precarga MENUMUS/GAMEMUS/SHOT/BOOM/NAV/CONFIRM/MOVE/EMPTY/HIT/DEATH/LOCK/FAREWELL. LOCK al adquirir/cambiar objetivo fisico; marcador de cuatro fases120ms (tres circulos decrecientes y cuatro flechas). Explosion hasta0.85s, despedida PCM1.4s con prioridad4, iniciales a2.5s; BOT registra automaticamente. Menu/fin usa MENUMUS, partida/pausa GAMEMUS. Solo voz 0 cambia de musica, sin reiniciar DMA ni disco. M silencia/reactiva la pista actual. NAV al cambiar opcion; CONFIRM al activar; MOVE leve ante desplazamiento real cada 250 ms. Prioridades: interfaz/movimiento 0, disparo 1, BOOM/EMPTY 2, HIT 3, DEATH 4. EMPTY suena por intento sin balas cada 180 ms; consumir la ultima usa SHOT. DEATH detiene voz de fondo durante DYING. Exit espera 160 ms",
         "evidencia": "initArcadeAudio, arcadeSelectMusic, toggleArcadeAudio, enterMenu, startGame y finishGame"},
        {"id": "arcade_observador", "origen": "projects/Arcade_IA/tools/windows/live_arcade.py", "entrada": "LIVE.REQ escrito por Ctrl+V en NAVIA",
         "regla": "Supervisa solo su DOSBox; copia el renderer ARCADE --live. LIVE.ON confirma presencia. Dos cuadros alternos conservan cuerpos, amenaza previa, suelo y marcadores: NAVLIVE1 mantiene 2114 bytes; NAVLIVE2 anade LiveLife con serial/checksum y la vida real. liveIncoming far libera heap BGI. El observador solo lee/dibuja; cerrar retira LIVE.ON y libera 2x. Solicitudes anteriores al supervisor se ignoran",
         "salidas": ["projects/Arcade_IA/logs/ai/WNN/LIVE.ON", "projects/Arcade_IA/logs/ai/WNN/LIVEHOST.LOG"], "evidencia": "LiveArcadeBridge, serviceLiveView, writeLiveFrame, readLiveFrame y runLiveArcade"},
        {"id": "navia_sesiones", "origen": "projects/Arcade_IA/src/NAVPAR.H", "entrada": "NAVIA_SLOT/NAVIA_TOKEN del supervisor y transiciones (s,a,r,s',fin)",
         "regla": "Una sesion W01..W16 por ventana. Actores agrupan 100 decisiones: READY y otro buffer en memoria; ACK confirma/refresca pesos. V11 NAVCOOR7/NAVEXP06 y V10 NAVCOOR6/NAVEXP05, aislados, llevan entrada/futuro continuos, mascara y TD; permite lotes a mitad de episodio con cero resultados, buffer 128 menor de 64 KiB. C/v8 conserva NAVCOOR5/NAVEXP04 y no se mezcla. NEXT preserva el segundo buffer al perder aprendiz. Solo NAVIA.LCK escribe modelo; APPLY.TXN enlaza checksums con lote/sesion sin duplicar commits. IMPORT y DONE auditan cantidades e identidad. HOST.LCK identifica supervisor/DOSBox. Ausencias cortas de COORD durante rename se reintentan. Compilacion serializada y EXE privado",
         "salidas": ["projects/Arcade_IA/logs/ai/WNN/HOST.LCK", "projects/Arcade_IA/logs/ai/WNN/READY.DAT", "projects/Arcade_IA/logs/ai/WNN/NEXT.DAT", "projects/Arcade_IA/logs/ai/WNN/ACK.DAT", "projects/Arcade_IA/logs/ai/WNN/ACTOR.ON", "projects/Arcade_IA/logs/ai/WNN/LIVE.REQ", "projects/Arcade_IA/logs/ai/WNN/LIVE.ON", "projects/Arcade_IA/logs/ai/COORD.DAT", "projects/Arcade_IA/logs/ai/APPLY.TXN", "projects/Arcade_IA/logs/ai/jobs"],
         "evidencia": "ParallelSession, compilation_guard, run_navia_build, parallelTick, parallelImport y parallelRecoverTransaction"},
        {"id": "navia_sesiones_gui", "origen": "projects/Arcade_IA/src/NAVIA.CPP", "entrada": "Inicio BGI normal y Ctrl+Shift+N/Ctrl+N/F2 en el aprendiz Windows",
         "regla": "Elegir L guardada/cero y muestras/capas/ancho; SETUP.CFG persiste preferencias. Cero respalda Q/BAK/BAD/LOG/CUR/CUB en Rxxxxxxx exclusivo y rechaza colas/actores/transaccion pendientes. CtrlShiftN/CtrlN acepta ASCII 14 sin depender del Shift actual; F2 alternativo. Avisa a actores y pide 1..15 experiencias x 1..1000000 episodios. SPAWN.REQ/ON retienen al aprendiz mientras Windows reserva todas las W. --experience exige NAVIA_PARENT y nunca toma NAVIA.LCK. Actores cierran tras ACK final y DONE. El host contrasta identidad, muestras, decisiones, secuencia, ACK y ausencia de colas; conserva GROUP*.json y SUMMARY.DAT. El aprendiz relee el modelo final y resume medias propias/remotas en BGI/SUMMARY.LOG; faltantes se rotulan incompletos. train/train-ui arrancan V11 mixto directo; train-v10/train-v8 recuperan K/C anteriores explicitamente. Buffers far reservan heap cercano para BGI",
         "salidas": ["projects/Arcade_IA/logs/ai/SETUP.CFG", "projects/Arcade_IA/logs/ai/Rxxxxxxx", "projects/Arcade_IA/logs/ai/WNN/SPAWN.REQ", "projects/Arcade_IA/logs/ai/WNN/SPAWN.ON", "projects/Arcade_IA/logs/ai/WNN/IMPORT.DAT", "projects/Arcade_IA/logs/ai/WNN/DONE.DAT", "projects/Arcade_IA/logs/ai/WNN/GROUPnnn.json", "projects/Arcade_IA/logs/ai/WNN/SUMMARY.DAT", "projects/Arcade_IA/logs/ai/WNN/SUMMARY.LOG"],
         "evidencia": "chooseAIStart, archiveAIModel, configureExperiences, parallelRequestWorkers, ExperienceManager, audit_experience y summarizeAISession"},
        {"id": "navia_sectores", "origen": "projects/Arcade_IA/src/NAVPOL.H", "entrada": "L/version 11: ocho sectores, esferas de colision, paredes, municion y vidas",
         "regla": "NAVNN09/L*.Q conserva K/NAVNN08 sin reinterpretar. Ocho sectores de 45 grados cubren el circulo; distancia conservadora a esfera conjunta mas 8 unidades, alcance 180. 21 entradas: cercania/tipo por sector, cuatro paredes y municion. Tipo libre -1, amarillo -.5, rojo 0, gris .5, vida 1. Cinco teclas con Q factorizado. Entrena con mezcla y tres vidas desde el inicio; no activa curriculum. Pared bloqueada -.10/s solo direccion neta, dano real -2, curacion efectiva +1 y muerte -5 adicional; salud completa no premia. NAVCOOR7/NAVEXP06/NAVTXN02 separan actores y transacciones. NAVLIVE2 extiende la base de 2114 bytes con vida ligada por serial/checksum. K/C anteriores se conservan explicitamente",
         "salidas": ["projects/Arcade_IA/logs/ai/L{hidden}{width:02d}.Q", "projects/Arcade_IA/logs/ai/NET.CFG"],
         "evidencia": "castSector, keyObserve, keyFeedback, sectorEventsReward, updateGame, LiveLife y SECTEST.CPP"},
        {"id": "navia_teclas", "origen": "projects/Arcade_IA/src/NAVKEY.H", "entrada": "K/v10 anterior: ocho rayos de 180, paredes, municion y cinco pulsaciones binarias",
         "regla": "K/NAVNN08/version 10: 21 entradas y cinco salidas W/A/S/D/Espacio, umbral >0; hasta 32 mascaras. Cada rayo tiene cercania +1 contacto/-1 libre y tipo libre -1, amarillo -1/3, rojo +1/3, gris +1. Cuatro paredes +1 al tocar/-1 opuesta; balas 0/1/2/3 = -1/-1/3/+1/3/+1. Q=(V+media(signo*A))/2, valor interno no es tecla. Double DQN con gradiente conjunto; lr .002, replay 64, objetivo cada 1000 ajustes. Softsign/parametros [-1,1]. Al vaciar balas: dos segundos simulados para recuperar tres; recarga parcial no cancela; -0.25 una vez hasta recarga completa. Insistir contra pared cuesta -.02/s. Actor transmite ambos vectores completos. ARCADE carga K seleccionada antes de perfil nativo anterior. Sin exploracion cada signo pulsa independientemente; epsilon puede probar mascaras aleatorias y el panel muestra las teclas ejecutadas",
         "salidas": ["projects/Arcade_IA/logs/ai/K{hidden}{width:02d}.Q", "projects/Arcade_IA/logs/ai/NET.CFG"],
         "evidencia": "keyObserve, keyForward, keyQ, keyFit, keyFeedback, applyAction y KEYTEST.CPP"},
        {"id": "python_local", "origen": ".vscode/tasks.json", "entrada": "Sistema operativo, script y argumentos",
         "regla": "PowerShell/Bash descarga uv 0.9.18 con SHA-256 fijado y CPython segun environments/python-version; crea o reutiliza un venv aislado; no depende del Python del equipo; conserva entornos invalidos y propaga el codigo de salida",
         "salidas": ["environments/windows/python", "environments/windows/venv", "environments/linux/python", "environments/linux/venv"],
         "evidencia": "tools/windows/run_python.ps1 y tools/linux/run_python.sh"},
        {"id": "fuente_activo", "origen": "tools/build.py", "entrada": "source",
         "regla": "Una unidad .c/.cpp existente dentro de la raíz; se copia como ACTIVE con extensión mayúscula; include PPOLY.H prepara src/paint_polygons.c y .h como PPOLY.C/H y anade el modulo optativo; requiere toolchain local",
         "salidas": ["TURBOC3/BUILD/ACTIVE.C o ACTIVE.CPP", "TURBOC3/BIN/RUN.BAT"],
         "evidencia": "prepare_source y build_command"},
        {"id": "audio_dma", "origen": "tools/build.py", "entrada": "include SBDMA.H y VSBOX_SOUND_BANK opcional",
         "regla": "Prepara src/sb_dma.h como SBDMA.H; receta JSON relativa al fuente dentro del proyecto; tools/audio_compile.py genera PCM mono unsigned 8 bits a 22050 Hz con cache. Solo al ejecutar estos fuentes build pasa VSBOX_SB16=1 y RUN.BAT configura SB16 220h IRQ7 DMA1; nueve ordenes -c evitan truncar el arranque en DOSBox clasico. Modo simple de un canal y watchdog de 5 s; SBDMA_MIXER activa cuatro voces (loop + tres efectos), DMA auto-init con dos mitades de 512 muestras, mezcla entera en IRQ y watchdog de 1 s. Cada WAV admite 65520 bytes; sb_mix_play prioriza efectos sin robar la musica. ARCADE normal lo precarga y M silencia; NAVIA_LEGACY/ARCADE_NO_AUDIO lo excluyen y --live no inicializa. No demuestra calidad audible ni FPS",
         "salidas": ["TURBOC3/BUILD/SBDMA.H", "TURBOC3/BUILD/AUDIO/*.WAV", "TURBOC3/BUILD/AUDIO/BANK.DAT"],
         "evidencia": "uses_sound, prepare_audio, build_command, compile_bank y src/sb_dma.h"},
        {"id": "rueda_windows", "origen": "tools/build.py", "entrada": "define VSBOX_MOUSE_WHEEL_KEYS 1 en el fuente activo",
         "regla": "Solo al ejecutar en Windows, run_dosbox carga tools/windows/mouse_wheel.py; rueda sobre la ventana hija enfocada emite RePag/AvPag dirigidos a su HWND. SDL 1.2 usa windib solo en el entorno del hijo. Hook eliminado al terminar; selector y compile-only no activan el puente. SHOW3D consume WheelAPI nativa si existe e ignora esas teclas para evitar duplicados",
         "evidencia": "uses_wheel_keys, run_dosbox, run_with_wheel, forward_wheel y handleKey"},
        {"id": "perfil_video", "origen": "tools/build.py", "entrada": "dosbox.machine en config/settings.ini",
         "regla": "vgaonly predeterminado; dosbox.cycles configura CPU fija (30000, 1000..1000000) mediante CONFIG. En Windows pantalla completa carga config/fullscreen.conf solo en el hijo: fullresolution=desktop, output=ddraw, aspect=true y scaler=none. Ventana/selector y AppData se conservan. Mantiene proporcion DOS, puede dejar bandas; el encuadre fisico y escalado DPI de Windows requieren comprobacion perceptual",
         "evidencia": "load_settings, build_command y tools/windows/capture_dosbox.py"},
        {"id": "modo_pantalla", "origen": "tools/build.py", "entrada": "Elección interactiva en FSSEL.EXE",
         "regla": "settings.ini activa selector y plazo de 1 a 60 s; desactivado usa último modo sin abrirlo; activo reutiliza o compila EXE, Enter o plazo confirma, tecla detiene cuenta, Escape cancela; 1 completa / 0 ventana; migración inicial desde TURBOC3 o valor 1",
         "salidas": ["TURBOC3/BUILD/FSSEL.EXE", "config/FULLSCR.CFG", "TURBOC3/BUILD/FSSEL.OK"],
         "evidencia": "load_settings, prepare_config, saved_screen, select_screen y projects/FSSELECT/FSSEL.C"},
        {"id": "compilacion_dos", "origen": "tools/RUN.BAT", "entrada": "Carpeta, nombre, extensión, CHECK/RUN opcional y modulo PPOLY.C optativo en parametro 5",
         "regla": "Eliminar EXE/OBJ de trabajo; TCC debe terminar sin error y producir un EXE nuevo; copiarlo a logs/build/ACTIVE.EXE antes de escribir RESULT.DAT=OK; CHECK omite ejecucion; fallo de TCC conserva copia anterior",
         "salidas": ["TURBOC3/EXECUTE/ACTIVE.EXE", "TURBOC3/BUILD/RESULT.DAT",
                     "logs/build/ACTIVE.EXE",
                     "TURBOC3/BUILD/DOSDATE.EXE", "logs/DATETIME.DAT", "logs/OUTPUT.LOG", "logs/LOG.LOG",
                     "logs/stdout.log", "logs/stderr.log"],
         "evidencia": "RUN.BAT, DOSDATE.C y comprobación de RESULT.DAT en tools/build.py:main"},
        {"id": "toolchain_local", "origen": "tools/setup_turboc3.py", "entrada": "source_path",
         "regla": "ZIP o carpeta local con BIN/TCC.EXE, INCLUDE, LIB y BGI; no solapar destino",
         "salida": "TURBOC3/", "evidencia": "find_toolchain_root, copy_toolchain, install_from_zip"},
        {"id": "limpieza_git", "origen": "tools/reset_project.py", "entrada": "índice Git local",
         "regla": "git clean -ndx; --apply usa -fdx desde la raíz comprobada; conserva repos anidados",
         "evidencia": "main"},
        {"id": "publicacion", "origen": "tools/release.py", "entrada": "Fuentes locales permitidos y version en README",
         "regla": "Excluir instalación, salidas y datos privados; auditar texto; exportar sin .git ni historial",
         "salidas": ["dist/VSBOX-version/", "dist/VSBOX-version.zip", "dist/VSBOX-version-manifest.json"],
         "evidencia": "audit, history_exclusions y export_sources"},
        {"id": "mapa_documental", "origen": "tools/project_map.py", "entrada": "Inventario propio actual, IDs previos y fuentes UTF-8",
         "regla": "Publicar diez metadatos sin ejecutar los fuentes. Mantener IDs de archivos y su limite historico; derivar IDs internos sin lineas/cuerpos. AST Python y extraccion lexica/estructural por formato; referencias ambiguas quedan sin enlazar. Huellas, ubicaciones, enlaces y casos de prueba deben ser consistentes. --check reconstruye y compara sin publicar; cambios de fuente invalidan el mapa. Validacion documental no acredita pruebas del programa",
         "salidas": [".agents/readme.md", ".agents/proyecto.json", ".agents/red.tsv", ".agents/archivos.jsonl",
                     ".agents/evidencias.jsonl", ".agents/contratos.json", ".agents/dinamicos.json",
                     ".agents/simbolos.jsonl", ".agents/comportamientos.jsonl", ".agents/revision.json"],
         "evidencia": "build_bundle, main, extract y validate_details"}]}
    dynamics = {"operaciones": [
        {"origen": "projects/Arcade_IA/tools/ai/train_flight.py", "contrato": "navia_proximidad", "destino": "native15 habitual: R15 de51 entradas; continuar admite ampliar P14 y renueva replay/evaluaciones"},
        {"origen": "projects/Arcade_IA/tools/ai/train_flight.py", "contrato": "navia_vuelo_3d", "destino": "native14 habitual: 17 rayos XYZ, vuelo XZ, seis teclas, reloj y continuacion completa"},
        {"origen": "projects/Arcade_IA/src/NAVIA.CPP", "contrato": "navia_teclas", "destino": "Inicio normal y train/train-ui usan L/version 11 con 21 entradas y cinco teclas; NET.CFG selecciona la misma politica en ARCADE"},
        {"origen": "projects/Arcade_IA/tools/windows/live_arcade.py", "contrato": "navia_sesiones_gui", "destino": "SPAWN.REQ reserva sesiones por token, lanza --experience y contrasta DONE/IMPORT/ACK antes de publicar SUMMARY.DAT y GROUP*.json"},
        {"origen": "tools/build.py", "contrato": "navia_proximidad", "destino": "VSBOX_NATIVE_TRAINING sin --legacy delega por defecto a train.py y train_flight.py antes de buscar DOSBox; --native-v9 conserva el flujo anterior"},
        {"origen": "projects/Arcade_IA/tools/ai/adaptive.py", "contrato": "navia_central", "destino": "native11/ADAPT-{id}-{side}.npz conserva base/control/candidate hasta confirmar seleccion en LAST; ADAPTIVE.jsonl conserva intervenciones y mediciones"},
        {"origen": "projects/Arcade_IA/tools/ai/model_catalog.py", "contrato": "arcade_catalogo", "destino": "--catalog o guardado habitual publica MODELS.IDX/JSON y MODELS/*.Q; NAVCAT.H carga la eleccion PLAY.CFG antes de NET.CFG"},
        {"origen": "projects/Arcade_IA/tools/ai/train_sectors.py", "contrato": "navia_lateral", "destino": "native13 usa N/v13 de siete rayos y A/D; sin convertir L/M ni abrir ramas costosas"},
        {"origen": "projects/Arcade_IA/tools/ai/train_sectors.py", "contrato": "navia_hull", "destino": "native12 crea M/v12; continuar una L elegida transfiere politica/feedback sin replay ni aprobaciones. --new no importa pesos"},
        {"origen": "projects/Arcade_IA/tools/ai/training_start.py", "contrato": "navia_inicio", "destino": "Terminal elige continuar por fecha o desde cero; --new/--resume y la eleccion concretada evitan preguntar en background"},
        {"origen": "projects/Arcade_IA/tools/windows/debug_arcade.py", "contrato": "arcade_laboratorio", "destino": "Compila ARCADE, monta escena local y ejecuta laboratorio o capturas BGI; contrasta DOS/NumPy con cuadratica independiente"},
        {"origen": "projects/Arcade_IA/src/ARCADE.CPP", "contrato": "arcade_diagnostico", "destino": "F3/F6 alternan diagnostico/geometria sola; --debug ofrece laboratorio congelado sin tocar la politica"},
        {"origen": ".vscode/tasks.json", "contrato": "python_local", "destino": "Lanzador PowerShell o Bash prepara y reutiliza environments del sistema; ejecuta la entrada build.py con el venv"},
        {"origen": "tools/build.py", "contrato": "fuente_activo", "destino": "DOSBOX/--dosbox/PATH o instalación Windows; D: apunta al directorio fuente"},
        {"origen": "tools/build.py", "contrato": "rueda_windows", "destino": "tools/windows/mouse_wheel.py instala un hook temporal, filtra rueda por ventana/PID y mantiene la espera del proceso hijo"},
        {"origen": "projects/FSSELECT/FSSEL.C", "contrato": "modo_pantalla", "destino": "Guarda config/FULLSCR.CFG y marca TURBOC3/BUILD/FSSEL.OK; la elección determina -fullscreen del programa"},
        {"origen": "tools/setup_turboc3.py", "contrato": "toolchain_local", "destino": "Selección GUI o argumento local; extracción y reemplazo temporal"},
        {"origen": "tools/reset_project.py", "contrato": "limpieza_git", "destino": "No versionados e ignorados concretos decididos por Git"},
        {"origen": "tools/release.py", "contrato": "publicacion", "destino": "Copia, ZIP y manifiesto de fuentes; ningún remoto ni publicación en red"},
        {"origen": "tools/RUN.BAT", "contrato": "compilacion_dos", "destino": "TCC compila ACTIVE, DOSDATE, enlaza GRAPHICS.LIB y escribe ejecutable/log/marca"},
        {"origen": "src/main.c", "destino": "Ejemplo elegido explícitamente: BGI local, models/model1.txt a model5.txt y espera de tecla final; no es un destino obligatorio del lanzador"},
        {"origen": "tools/project_map.py", "destino": "Lee el inventario propio y publica diez metadatos, incluidos simbolos y comportamientos; --check solo lee"}],
        "flujo_ejecucion": [
            {"orden": 1, "archivos": [".vscode/tasks.json"], "accion": "Ctrl+Shift+B pasa el archivo activo guardado mediante ${file} a la entrada del sistema", "referencia": "Tarea de build predeterminada"},
            {"orden": 2, "archivos": ["tools/windows/run_python.ps1", "tools/linux/run_python.sh", "environments/python-version", "tools/windows/build.py", "tools/linux/build.py", "tools/build.py"], "accion": "PowerShell/Bash prepara o reutiliza Python local y venv por sistema; ejecuta build.py con ese interprete; runpy delega en el main compartido", "referencia": "Comprobacion de sys.base_prefix, uv python install, uv venv y runpy.run_path"},
            {"orden": 3, "archivos": ["tools/build.py", "config/settings.ini"], "accion": "Leer INI y preparar preferencia local; localizar DOSBox; validar fuente/toolchain; copiar RUN.BAT y ACTIVE; borrar RESULT anterior", "referencia": "load_settings, prepare_config, find_dosbox y prepare_source"},
            {"orden": 4, "archivos": ["tools/build.py", "projects/FSSELECT/FSSEL.C"], "accion": "Si selector_enabled está activo, generar FSSEL.EXE solo si falta o cambió y abrirlo; si no, leer último modo de config sin ventana auxiliar", "referencia": "main, ensure_selector y saved_screen"},
            {"orden": 5, "archivos": ["projects/FSSELECT/FSSEL.C", "tools/build.py"], "condicion": "Selector activado", "accion": "Leer último modo; dibujar marco una vez; Enter o plazo del INI guarda config/FULLSCR.CFG y FSSEL.OK", "referencia": "FSSEL main, draw_options, draw_status y select_screen", "fallo": "Escape o cerrar sin marca nueva cancela antes de compilar el fuente activo"},
            {"orden": 6, "archivos": ["tools/build.py", "tools/RUN.BAT"], "accion": "En Windows y con VSBOX_TRAINING_LOCK, recuperar bloqueo solo sin procesos DOSBox ni cambios en el archivo. Abrir sesion con -fullscreen solo para valor 1; montar C: proyecto y D: carpeta fuente; llamar RUN.BAT TURBOC3/BUILD ACTIVE con extension", "referencia": "recover_training_lock, build_command y subprocess.run"},
            {"orden": 7, "archivos": ["tools/RUN.BAT", "tools/DOSDATE.C"], "accion": "Limpiar EXE/OBJ actuales, preparar fecha si se puede y compilar ACTIVE con includes de toolchain, projects/3D y D:, enlazando GRAPHICS.LIB", "referencia": "TCC.EXE y bloque de fecha de RUN.BAT", "fallo": "Error de TCC o ausencia de EXE impide ejecución y no produce marca OK"},
            {"orden": 8, "archivos": ["tools/RUN.BAT"], "accion": "Copiar EXE nuevo a logs/build/ACTIVE.EXE, comprobar copia, crear RESULT.DAT=OK y ejecutar desde C:/TURBOC3; CHECK salta ejecucion pero conserva copia", "referencia": "COPY /B, marca de resultado, CD y llamada al EXE"},
            {"orden": 9, "archivos": ["src/main.c"], "condicion": "Solo si este es el fuente activo", "accion": "Inicializar BGI, cargar y dibujar cinco modelos, esperar tecla y cerrar gráficos", "referencia": "main, loadModel y drawModel"},
            {"orden": 10, "archivos": ["tools/RUN.BAT", "tools/build.py"], "accion": "Añadir OUTPUT a LOG dentro de logs, cerrar DOSBox y comprobar RESULT; stdout/stderr también en logs por run_dosbox", "referencia": "Etiqueta END, run_dosbox y main", "limite": "La marca confirma compilación; no demuestra finalización correcta del programa C si se cerró DOSBox antes"}],
        "variantes": [
            {"opcion": "NAVIA nativa", "efecto": "El CPP inicia N/v13 numerico; --native es alias, --native-v12 conserva M, --native-v11 conserva L, --native-v9 conserva v9 y --legacy abre BGI. Compile/prepare-only conservan Turbo C"},
            {"opcion": "--prepare-only", "efecto": "Prepara BAT y fuente y termina; no busca ni abre DOSBox"},
            {"opcion": "--compile-only", "efecto": "Omite selector y ejecuta RUN.BAT con CHECK; compila sin ejecutar el programa"},
            {"opcion": "--fullscreen / --windowed", "efecto": "Opciones mutuamente excluyentes; omiten selector y fijan el modo sin cambiar FULLSCR.CFG"},
            {"opcion": "--dosbox / DOSBOX", "efecto": "Elegir ejecutable antes de PATH y rutas habituales de Windows"},
            {"opcion": "config/settings.ini", "efecto": "Desactivar selector, ajustar plazo y ruta DOSBox; config/FULLSCR.CFG conserva el modo local"},
            {"opcion": "tools/build-windows.bat / tools/build-linux.sh", "efecto": "Entradas anteriores delegan en las nuevas por sistema"}]}
    symbols = sorted((row for unit in units.values() for row in unit.symbols),
                     key=lambda row: (row["archivo_id"], row["ubicacion"]["linea"], row["tipo"], row["nombre"]))
    behavior_rows = sorted(details["behaviors"](units, contracts), key=lambda row: row["id"])
    details["validate_details"](records, symbols, behavior_rows, ids)
    validation = {"estado": "válido", "version_formato": "2.0", "actualizado_utc": date,
                  "archivos": len(paths), "conexiones": len(edges), "simbolos": len(symbols),
                  "comportamientos": len(behavior_rows),
                  "extractores": dict(sorted(Counter(unit.extractor for unit in units.values()).items())),
                  "tipos_simbolo": dict(sorted(Counter(row["tipo"] for row in symbols).items())),
                  "conexiones_entre_simbolos": sum(len(row["conexiones"]) for row in symbols),
                  "evidencias": len(evidence), "sha256": "bytes reales del árbol de trabajo",
                  "comprobaciones": ["rutas existentes", "IDs y rutas únicos", "extremos válidos",
                                      "conexiones sin duplicados", "evidencia textual y línea", "huellas e inventario",
                                      "simbolos: IDs, ubicaciones y huellas", "contratos y casos referenciados existentes",
                                      "solo metadatos vigentes"],
                  "pruebas_runtime": "No se ejecutan durante publicación/verificación del mapa"}
    readme = """# Mapa vigente de VSBOX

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
"""
    return {"readme.md": readme, "proyecto.json": json_text(project), "red.tsv": "\n".join(rows) + "\n",
            "archivos.jsonl": "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records),
            "evidencias.jsonl": "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in evidence),
            "contratos.json": json_text(contracts), "dinamicos.json": json_text(dynamics),
            "simbolos.jsonl": "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in symbols),
            "comportamientos.jsonl": "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in behavior_rows),
            "revision.json": json_text(validation)}


def main():
    """Compara revisión completa o publica datos coherentes tras prepararlos."""
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--publish", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        if args.check:
            actual = {path.name for path in MAP.iterdir()}
            if actual != MAP_FILES or any(not path.is_file() for path in MAP.iterdir()):
                raise ValueError(".agents contiene archivos faltantes, sobrantes o directorios")
            metadata = json.loads((MAP / "proyecto.json").read_text(encoding="utf-8"))
            bundle = build_bundle(metadata["actualizado_utc"], metadata["revision_git_base"])
            for name, content in bundle.items():
                if (MAP / name).read_text(encoding="utf-8") != content:
                    raise ValueError(f"Mapa desactualizado o inválido: {name}; revisar y publicar")
        else:
            date = datetime.now(timezone.utc).isoformat(timespec="seconds")
            bundle = build_bundle(date)
            if MAP.exists() and {path.name for path in MAP.iterdir()} - MAP_FILES:
                raise ValueError(".agents contiene archivos ajenos al mapa; revisarlos primero")
            with tempfile.TemporaryDirectory(prefix="vsbox-map-") as name:
                stage = Path(name)
                for filename, content in bundle.items():
                    (stage / filename).write_text(content, encoding="utf-8", newline="\n")
                MAP.mkdir(exist_ok=True)
                for filename in sorted(bundle):
                    shutil.copyfile(stage / filename, MAP / filename)
        print("Mapa verificado." if args.check else "Mapa publicado. Ejecuta --check para verificarlo.")
        return 0
    except (OSError, ValueError, KeyError, SyntaxError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
