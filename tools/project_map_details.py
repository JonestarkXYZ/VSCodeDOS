# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Extrae estructura verificable; nunca ejecuta ni importa los fuentes analizados."""
from __future__ import annotations

import ast
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import posixpath
import re


C_SUFFIXES = {".c", ".cpp", ".h"}
CALLABLES = {"funcion", "metodo", "clase", "macro_funcion", "declaracion_funcion"}
C_WORDS = {"if", "for", "while", "switch", "catch", "sizeof", "return"}
QUALIFIERS = {"static", "const", "volatile", "extern", "unsigned", "signed", "long",
              "short", "register", "typedef", "far", "near", "interrupt", "inline"}
ALIASES = {"PPOLY.H": "src/paint_polygons.h", "PPOLY.C": "src/paint_polygons.c",
           "SBDMA.H": "src/sb_dma.h"}
# Migraciones verificadas: conservar identidades al ampliar parametros o punteros far.
# Conservar sus IDs anteriores sin ocultar la firma actual en el submapa.
SIGNATURE_MIGRATIONS = {
    ("projects/Arcade_IA/src/ARCADE.CPP", "funcion", "liveChecksum",
     "LivePacket far * packet"): "LivePacket * packet",
    ("projects/Arcade_IA/src/ARCADE.CPP", "funcion", "writeLiveFrame",
     "unsigned long episode , int action , int paused , float reward , float epsilon , int sectors "):
        "unsigned long episode , int action , int paused , float reward , float epsilon",
    ("projects/Arcade_IA/src/NAVKEY.H", "funcion", "newKeyLearning",
     "int hidden , int width , int sectors "): "int hidden , int width",
    ("projects/Arcade_IA/src/NAVNET.H", "funcion", "networkInputs",
     "int observation , float far * input"): "int observation , float * input",
    ("projects/Arcade_IA/src/NAVNET.H", "funcion", "networkForward",
     "const float far * weights , int observation , float ( far * activation ) [ NN_MAX_WIDTH ]"):
        "const float far * weights , int observation , float activation [ NN_MAX_LAYERS ] [ NN_MAX_WIDTH ]",
}


def identity(file_id, kind, name, signature=""):
    """Identidad reproducible independiente de lineas, cuerpos y fechas."""
    key = json.dumps([file_id, kind, name, signature], ensure_ascii=False)
    return "s" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def dotted(node):
    """Nombres sintacticos; no evaluar atributos ni expresiones del proyecto."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return base + "." + node.attr if base else node.attr
    return ""


def mask_c(text):
    """Oculta comentarios/literales sin desplazar offsets ni numeros de linea."""
    pattern = r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\[\s\S]|[^"\\])*"|\'(?:\\[\s\S]|[^\'\\])*\''
    return re.sub(pattern, lambda match: re.sub(r"[^\n]", " ", match[0]), text)


def declared_names(statement):
    """Declaradores simples C; rechaza llamadas y no publica inicializadores."""
    statement = statement.strip().rstrip(";")
    if not statement or statement.startswith(("return ", "#")):
        return []
    pointer = re.search(r"\(\s*\*\s*(\w+)\s*\)\s*\(", statement)
    if pointer:
        return [pointer[1]]
    if re.search(r"\b\w+\s*\(", statement.split("=", 1)[0]):
        return []
    # Separar comas solo fuera de parentesis, corchetes e inicializadores.
    parts, start, depth = [], 0, 0
    for index, char in enumerate(statement):
        depth += char in "([{"
        depth -= char in ")] }".replace(" ", "")
        if char == "," and depth == 0:
            parts.append(statement[start:index]); start = index + 1
    parts.append(statement[start:])
    names = []
    for index, part in enumerate(parts):
        head = re.sub(r"\[[^\]]*\]", "", part.split("=", 1)[0]).strip()
        words = re.findall(r"[A-Za-z_]\w*", head)
        # El primer declarador debe tener un tipo y un nombre separados.
        if words and (index or len(words) >= 2) and words[-1] not in QUALIFIERS:
            names.append(words[-1])
    return names


def preceding_comment(text, offset):
    """Resumen breve solo cuando hay un comentario inmediatamente anterior."""
    prefix = text[:offset].rstrip()
    if not prefix.endswith("*/"):
        return ""
    start = prefix.rfind("/*")
    if start < 0:
        return ""
    lines = [line.strip(" \t*") for line in prefix[start + 2:-2].splitlines() if line.strip(" \t*")]
    return lines[0][:180] if lines else ""


class Unit:
    """Un archivo con registros internos y referencias sintacticas pendientes."""

    def __init__(self, root, path, file_id, description):
        self.path, self.file_id = path, file_id
        raw = (root / path).read_bytes()
        self.text = raw.decode("utf-8-sig")
        self.lines = self.text.splitlines()
        self.sha = hashlib.sha256(raw).hexdigest()
        self.symbols, self.calls, self.imports, self.tests = [], [], [], []
        self.bindings = {}
        self.limits, self.summary = [], {}
        self.extractor = "texto"
        self.add("archivo", path, 1, max(1, len(self.lines)), description)
        self.metadata = {"bytes": len(raw), "lineas": len(self.lines),
                         "formato": Path(path).suffix.lower().lstrip(".") or "sin_extension"}

    def add(self, kind, name, line, end=None, responsibility="", signature="", **extra):
        """Guardar nombres/ubicaciones, nunca bloques de codigo ni valores."""
        identity_signature = SIGNATURE_MIGRATIONS.get((self.path,kind,name,signature),signature)
        symbol_id = identity(self.file_id, kind, name, identity_signature)
        # Declaraciones repetidas en ramas de preprocesador comparten identidad.
        existing = next((row for row in self.symbols if row["id"] == symbol_id), None)
        if existing:
            existing.setdefault("otras_declaraciones", []).append(line)
            return existing
        row = {"id": symbol_id, "archivo_id": self.file_id, "nombre": name, "tipo": kind,
               "ubicacion": {"ancla": name, "linea": line, "fin": end or line},
               "responsabilidad": responsibility[:180] or f"Declara {kind}: {name}",
               "conexiones": [], "efectos": [], "comportamientos": [],
               "sha256_archivo": self.sha, **extra}
        if signature:
            row["firma"] = signature
        if identity_signature != signature:
            row["firma_identidad_anterior"] = identity_signature
        self.symbols.append(row)
        return row

    def python(self):
        """AST de definiciones, parametros, imports y llamadas con alcance lexico."""
        self.extractor = "python_ast"
        tree = ast.parse(self.text, filename=self.path)

        def visit(node, scope="", owner=None, class_name=""):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = scope + "." + node.name if scope else node.name
                is_class = isinstance(node, ast.ClassDef)
                kind = "clase" if is_class else ("metodo" if class_name == scope else "funcion")
                doc = (ast.get_docstring(node) or "").splitlines()
                row = self.add(kind, name, node.lineno, node.end_lineno,
                               doc[0] if doc else "", alcance=scope)
                if not is_class:
                    args = node.args
                    row["parametros"] = [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs]
                    row["parametros"] += [a.arg for a in (args.vararg, args.kwarg) if a]
                    row["asincrona"] = isinstance(node, ast.AsyncFunctionDef)
                    # Las variables/parametros locales pueden ocultar un global homonimo.
                    bound = set(row["parametros"])
                    for child in ast.walk(node):
                        if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Store):
                            bound.add(child.id)
                    self.bindings[row["id"]] = bound
                    row["variables_locales"] = sorted(bound - set(row["parametros"]))
                    if node.name.startswith("test_"):
                        self.tests.append(row)
                else:
                    row["bases"] = [dotted(base) for base in node.bases if dotted(base)]
                for child in node.body:
                    visit(child, name, row, name if is_class else class_name)
                # Decoradores/defaults no se ejecutan al analizar: solo se recorre su AST.
                return
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                self.imports.append((node, owner))
                return
            if isinstance(node, ast.Call):
                name = dotted(node.func)
                if name:
                    self.calls.append((owner or self.symbols[0], name, node.lineno, scope, class_name))
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Name) and (not owner or owner["tipo"] == "clase"):
                        name = scope + "." + target.id if scope else target.id
                        self.add("variable", name, target.lineno, responsabilidad="Declaracion sin copiar su valor")
                    elif isinstance(target, ast.Attribute) and dotted(target).startswith("self.") and class_name:
                        self.add("atributo", class_name + "." + target.attr, target.lineno)
            for child in ast.iter_child_nodes(node):
                visit(child, scope, owner, class_name)

        visit(tree)
        self.limits = ["No resuelve tipos de receptores, exec, imports dinamicos ni despacho en tiempo de ejecucion",
                       "Decoradores y valores por defecto no generan enlaces de llamada"]

    def c_source(self):
        """Estructura lexica C/C++: no compila ni evalua ramas del preprocesador."""
        self.extractor = "c_cpp_lexico"
        masked = mask_c(self.text)
        # Directivas se registran por separado; no interpretarlas como funciones.
        for match in re.finditer(r"(?m)^[ \t]*#\s*define[ \t]+(\w+)(\([^\n]*?\))?", self.text):
            kind = "macro_funcion" if match[2] else "macro"
            self.add(kind, match[1], self.text.count("\n", 0, match.start()) + 1)
        for match in re.finditer(r'(?m)^[ \t]*#\s*include\s*([<"])([^>"\n]+)[>"]', self.text):
            self.imports.append((match[2], self.text.count("\n", 0, match.start()) + 1))
        masked = re.sub(r"(?m)^[ \t]*#(?:[^\n\\]|\\[^\n]|\\\n)*", lambda m: re.sub(r"[^\n]", " ", m[0]), masked)
        tokens = list(re.finditer(r"[A-Za-z_]\w*|\d+(?:\.\d+)?|[^\s]", masked))
        pairs, stack = {}, []
        for index, token in enumerate(tokens):
            if token[0] in "({[":
                stack.append(index)
            elif token[0] in ")}]":
                if stack and "({[".index(tokens[stack[-1]][0]) == ")}]".index(token[0]):
                    opening = stack.pop(); pairs[index] = opening; pairs[opening] = index
        line = lambda offset: masked.count("\n", 0, offset) + 1
        functions, type_blocks, headers = [], [], {}
        for index, token in enumerate(tokens):
            if token[0] != "{" or index not in pairs:
                continue
            if any(start < index < end for start, end, row in functions):
                continue
            previous = index - 1
            while previous >= 0 and tokens[previous][0] in {"const", "noexcept"}:
                previous -= 1
            if previous >= 0 and tokens[previous][0] == ")" and previous in pairs:
                opening = pairs[previous]
                if opening and re.fullmatch(r"[A-Za-z_]\w*", tokens[opening - 1][0]):
                    name = tokens[opening - 1][0]
                    if name not in C_WORDS:
                        signature = " ".join(t[0] for t in tokens[opening + 1:previous])
                        signature = re.sub(r"=[^,]*", "", signature)
                        row = self.add("funcion", name, line(tokens[opening - 1].start()),
                                       line(tokens[pairs[index]].end()), signature=signature,
                                       condicional="ramas del preprocesador sin evaluar")
                        row["parametros"] = [name for parameter in signature.split(",")
                                             for name in declared_names(parameter)]
                        functions.append((index, pairs[index], row))
                        boundary = opening - 2
                        while boundary >= 0 and tokens[boundary][0] not in {";", "{", "}"}: boundary -= 1
                        headers[index] = tokens[boundary + 1].start()
                        comment = preceding_comment(self.text, headers[index])
                        if not comment:
                            # Un comentario al comienzo del cuerpo describe tambien su funcion.
                            body_start = token.end()
                            remainder = self.text[body_start:].lstrip()
                            if remainder.startswith("/*"):
                                closing = remainder.find("*/")
                                if closing >= 0:
                                    comment = " ".join(remainder[2:closing].split())[:180]
                        if comment:
                            row["responsabilidad"] = comment
                        continue
            # Tipos con nombre o typedef anonimo, incluidos enums sin etiqueta.
            begin = index - 1
            while begin >= 0 and tokens[begin][0] not in {";", "{", "}"}:
                begin -= 1
            prefix = [t[0] for t in tokens[begin + 1:index]]
            category = next((word for word in prefix if word in {"struct", "enum", "union", "class"}), None)
            if category:
                position = prefix.index(category)
                name = prefix[position + 1] if len(prefix) > position + 1 else ""
                closing = pairs[index]
                if not name and "typedef" in prefix and closing + 1 < len(tokens):
                    name = tokens[closing + 1][0]
                if not name or not re.fullmatch(r"[A-Za-z_]\w*", name):
                    first = next((t[0] for t in tokens[index+1:closing] if re.fullmatch(r"[A-Za-z_]\w*", t[0])), "vacio")
                    name = "anonimo_" + first
                row = self.add(category, name, line(token.start()), line(tokens[closing].end()))
                type_blocks.append((index, closing, row))
                body = masked[token.end():tokens[closing].start()]
                if category == "enum":
                    offset = token.end()
                    for part in body.split(","):
                        found = re.match(r"\s*([A-Za-z_]\w*)", part)
                        if found:
                            self.add("miembro_enum", name + "." + found[1], line(offset + found.start(1)))
                        offset += len(part) + 1
                else:
                    offset = token.end()
                    for declaration in body.split(";"):
                        for field in declared_names(declaration):
                            self.add("campo", name + "." + field, line(offset + len(declaration) - len(declaration.lstrip())))
                        offset += len(declaration) + 1
        for start, end, row in functions:
            row["llamadas_no_resueltas"] = []
            body = masked[tokens[start].end():tokens[end].start()]
            row["variables_locales"] = sorted({name for statement in body.split(";")
                                                for name in declared_names(statement)})
            for index in range(start + 1, end - 1):
                name = tokens[index][0]
                if re.fullmatch(r"[A-Za-z_]\w*", name) and tokens[index + 1][0] == "(" and name not in C_WORDS:
                    # obj.f(), obj->f() y punteros requieren informacion de tipos.
                    if tokens[index - 1][0] not in {".", ">"}:
                        self.calls.append((row, name, line(tokens[index].start()), "", ""))
        for index, token in enumerate(tokens):
            if token[0] != ")" or index not in pairs or index + 1 >= len(tokens) or tokens[index + 1][0] != ";":
                continue
            if any(start < index < end for start, end, row in functions): continue
            opening = pairs[index]
            if not opening or not re.fullmatch(r"[A-Za-z_]\w*", tokens[opening - 1][0]): continue
            name = tokens[opening - 1][0]
            if name in C_WORDS: continue
            boundary = opening - 2
            while boundary >= 0 and tokens[boundary][0] not in {";", "{", "}"}: boundary -= 1
            prefix = [t[0] for t in tokens[boundary + 1:opening - 1]]
            if not prefix or "=" in prefix: continue  # Una llamada de inicializador no es un prototipo.
            signature = " ".join(t[0] for t in tokens[opening + 1:index])
            definitions = [row for start, end, row in functions if row["nombre"] == name and row.get("firma", "") == signature]
            if definitions:
                definitions[0].setdefault("declaraciones", []).append(line(tokens[opening - 1].start()))
            else:
                self.add("declaracion_funcion", name, line(tokens[opening - 1].start()), signature=signature)
        # Ocultar cuerpos para localizar declaraciones globales sin sus valores.
        chars = list(masked)
        for start, end, row in functions + type_blocks:
            for offset in range(headers.get(start, tokens[start].start()), tokens[end].end()):
                if chars[offset] != "\n":
                    chars[offset] = " "
        for index, token in enumerate(tokens):
            if token[0] != "{" or index not in pairs: continue
            if any(start <= index <= end for start, end, row in functions + type_blocks): continue
            boundary = index - 1
            while boundary >= 0 and tokens[boundary][0] not in {";", "{", "}"}: boundary -= 1
            if any(t[0] == "=" for t in tokens[boundary + 1:index]):
                # Retener el declarador de tablas/buffers; ocultar todos sus valores.
                for offset in range(token.start(), tokens[pairs[index]].end()):
                    if chars[offset] != "\n": chars[offset] = " "
        outside = "".join(chars)
        for match in re.finditer(r"(?m)^[ \t]*([A-Za-z_][^;{}]*);", outside):
            statement = match[1]
            # No inventariar prototipos como variables; los tipos ya tienen nodo.
            if statement.lstrip().startswith(("struct ", "enum ", "union ", "class ")):
                continue
            for name in declared_names(statement):
                self.add("alias_tipo" if statement.lstrip().startswith("typedef ") else "variable",
                         name, line(match.start(1)))
        self.summary["funciones"] = len(functions)
        self.limits = ["Analisis lexico; no expande macros ni elige ramas #if",
                       "No resuelve overloads ambiguos, llamadas por puntero, tipos de receptores o sintaxis no reconocida",
                       "Campos/declaradores complejos y prototipos pueden requerir inspeccion manual"]

    def structured(self):
        """Indices de claves/secciones; los valores escalares nunca se publican."""
        suffix = Path(self.path).suffix.lower()
        if suffix == ".json":
            self.extractor = "json_estructura"
            value = json.loads(self.text)
            decoder = json.JSONDecoder()

            def walk(item, path, offset):
                if isinstance(item, dict):
                    cursor = offset + 1
                    for key, child in item.items():
                        match = re.search(re.escape(json.dumps(key, ensure_ascii=False)), self.text[cursor:])
                        if match is None:
                            # Claves escapadas: el decoder sigue siendo fuente de verdad.
                            match = re.search(re.escape(json.dumps(key)), self.text[cursor:])
                        if match is None:
                            raise ValueError(f"No se localiza clave JSON en {self.path}")
                        key_start = cursor + match.start()
                        colon = self.text.index(":", key_start + len(match[0]))
                        start = colon + 1
                        while self.text[start].isspace(): start += 1
                        parsed, end = decoder.raw_decode(self.text, start)
                        name = path + "/" + str(key).replace("~", "~0").replace("/", "~1")
                        self.add("clave_json", name, self.text.count("\n", 0, key_start) + 1,
                                 tipo_dato=type(child).__name__)
                        walk(parsed, name, start); cursor = end
                elif isinstance(item, list):
                    cursor = offset + 1
                    for index, child in enumerate(item):
                        while self.text[cursor].isspace() or self.text[cursor] == ",": cursor += 1
                        parsed, end = decoder.raw_decode(self.text, cursor)
                        walk(parsed, path + "/" + str(index), cursor); cursor = end
            walk(value, "", len(self.text) - len(self.text.lstrip()))
            self.summary["tipo_raiz"] = type(value).__name__
        elif suffix in {".ini", ".conf"}:
            self.extractor = "ini_secciones_claves"
            section = ""
            for number, text in enumerate(self.lines, 1):
                if text.strip().startswith(("#", ";")): continue
                match = re.match(r"\s*\[([^]]+)\]", text)
                if match:
                    section = match[1]; self.add("seccion_ini", section, number)
                else:
                    match = re.match(r"\s*([^=:\s]+)\s*[=:]", text)
                    if match: self.add("clave_ini", section + "/" + match[1], number)
        elif suffix == ".md":
            self.extractor = "markdown_titulos"
            fence = None
            counts = Counter()
            for number, text in enumerate(self.lines, 1):
                marker = re.match(r"\s*(`{3,}|~{3,})", text)
                if marker:
                    if fence is None: fence = marker[1][0]
                    elif fence == marker[1][0]: fence = None
                    continue
                match = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", text)
                if not fence and match:
                    title = match[2]; counts[title] += 1
                    self.add("seccion", title + (f" [{counts[title]}]" if counts[title] > 1 else ""),
                             number, nivel=len(match[1]))
        elif suffix == ".obj":
            self.extractor = "obj_registros"
            counts = Counter(text.split()[0] for text in self.lines if text.strip() and not text.lstrip().startswith("#"))
            self.summary["registros"] = dict(sorted(counts.items()))
            for kind in sorted(counts):
                number = next(i for i, text in enumerate(self.lines, 1) if text.split() and text.split()[0] == kind)
                self.add("bloque_malla", kind, number, registros=counts[kind])
        elif suffix in {".sh", ".ps1", ".bat"}:
            self.extractor = "script_lexico"
            for number, text in enumerate(self.lines, 1):
                stripped = text.strip()
                if stripped.startswith(("#", "REM ", "rem ", "::")): continue
                if suffix == ".bat":
                    match = re.match(r":([\w-]+)", stripped)
                    if match: self.add("etiqueta", match[1], number)
                    match = re.match(r"(?i)set\s+([\w]+)=", stripped)
                elif suffix == ".ps1":
                    match = re.match(r"(?i)function\s+([\w-]+)", stripped)
                    if match: self.add("funcion", match[1], number)
                    match = re.match(r"\$([\w:]+)\s*=", stripped)
                else:
                    match = re.match(r"(?:function\s+)?([\w]+)\s*\(\s*\)\s*\{", stripped)
                    if match: self.add("funcion", match[1], number)
                    match = re.match(r"(?:export\s+)?([\w]+)=", stripped)
                if match: self.add("variable", match[1], number)
            self.limits = ["Estructura lexica; no evalua expansiones, condiciones ni comandos de shell"]
        elif self.path.startswith("models/") and suffix == ".txt":
            self.extractor = "modelo_vertices_aristas"
            for number, text in enumerate(self.lines, 1):
                match = re.match(r"^(VERTICES|ARISTAS)\s+(\d+)\s*$", text)
                if match:
                    self.add("bloque_malla", match[1], number, registros_declarados=int(match[2]))
                    self.summary[match[1].lower()] = int(match[2])
        else:
            self.extractor = "texto_lineas"
            self.limits = ["Indice de archivo; texto libre sin gramatica estructural declarada"]
        self.limits.append("No publica valores escalares ni acredita su significado o validez en ejecucion")


def extract(root, paths, ids, descriptions):
    """Inventariar todos los archivos y resolver solo referencias no ambiguas."""
    units = {}
    for path in paths:
        unit = Unit(root, path, ids[path], descriptions[path])
        if Path(path).suffix.lower() == ".py": unit.python()
        elif Path(path).suffix.lower() in C_SUFFIXES: unit.c_source()
        else: unit.structured()
        units[path] = unit
    edges, evidence = set(), []

    def edge(source, target, kind, number, reason):
        if source == target: return
        key = ids[source], kind, ids[target]
        if key not in edges:
            edges.add(key)
            evidence.append({"origen": key[0], "tipo": kind, "destino": key[2],
                             "archivo": source, "linea": number, "motivo": reason})

    def link(owner, target, number, reason):
        row = {"tipo": "c", "clase_destino": "simbolo", "destino": target["id"],
               "evidencia": {"linea": number, "motivo": reason}}
        if row not in owner["conexiones"]: owner["conexiones"].append(row)

    includes, import_names = defaultdict(set), defaultdict(lambda: defaultdict(dict))
    for path, unit in units.items():
        for item in unit.imports:
            if unit.extractor == "c_cpp_lexico":
                name, number = item
                target = posixpath.normpath((Path(path).parent / name).as_posix())
                target = target if target in units else ALIASES.get(name.upper())
                if target is None:
                    candidates = [p for p in paths if Path(p).name.lower() == name.lower()]
                    target = candidates[0] if len(candidates) == 1 else None
                if target in units:
                    includes[path].add(target)
                    edge(path, target, "i", number, "Include literal resuelto a archivo propio o alias DOS declarado")
                else:
                    unit.summary.setdefault("includes_externos_o_no_resueltos", []).append(name)
            else:
                node, owner = item
                module = getattr(node, "module", "") or ""
                modules = [(alias.name, alias.asname or alias.name) for alias in node.names] if isinstance(node, ast.Import) else [(module, "")]
                for module, alias_name in modules:
                    base = Path(path).parent
                    level = getattr(node, "level", 0)
                    for index in range(max(0, level - 1)): base = base.parent
                    stem = module.replace(".", "/")
                    candidates = ([base / stem] if level else [Path(stem), base / stem])
                    targets = {p for c in candidates for p in (c.as_posix() + ".py", (c / "__init__.py").as_posix()) if p in units}
                    target = next(iter(targets)) if len(targets) == 1 else None
                    if not target:
                        unit.summary.setdefault("imports_externos_o_no_resueltos", []).append(module or ".")
                        continue
                    includes[path].add(target)
                    edge(path, target, "i", node.lineno, "Import Python resuelto a archivo propio existente")
                    if isinstance(node, ast.ImportFrom):
                        for alias in node.names:
                            import_names[path][owner["nombre"] if owner else ""][alias.asname or alias.name] = (target, alias.name)
                    else:
                        import_names[path][owner["nombre"] if owner else ""][alias_name] = (target, "")

    def visible(path):
        pending, found = [path], set()
        while pending:
            candidate = pending.pop()
            if candidate not in found:
                found.add(candidate); pending.extend(includes[candidate])
        return found

    for path, unit in units.items():
        by_name = defaultdict(list)
        scope_rows = {row["nombre"]: row for row in unit.symbols if row["tipo"] in CALLABLES}
        for target_path in sorted(visible(path)):
            for row in units[target_path].symbols:
                if row["tipo"] in CALLABLES:
                    by_name[row["nombre"]].append((target_path, row))
        for owner, name, number, scope, class_name in unit.calls:
            candidates = []
            if unit.extractor == "python_ast":
                if name.startswith(("self.", "cls.")) and class_name:
                    candidates = by_name[class_name + "." + name.split(".", 1)[1]]
                else:
                    parts = scope.split(".") if scope else []
                    for length in range(len(parts), -1, -1):
                        namespace = ".".join(parts[:length])
                        enclosing = scope_rows.get(namespace)
                        # Los atributos de clase no son el alcance lexico de un metodo.
                        if enclosing and enclosing["tipo"] == "clase" and owner["tipo"] != "clase": continue
                        qualified = ".".join(parts[:length] + [name])
                        candidates = [(p, row) for p, row in by_name[qualified] if p == path]
                        if candidates: break
                        if enclosing and name.split(".", 1)[0] in unit.bindings.get(enclosing["id"], set()): break
                    head, _, tail = name.partition(".")
                    for length in range(len(parts), -1, -1):
                        namespace = ".".join(parts[:length])
                        enclosing = scope_rows.get(namespace)
                        if enclosing and enclosing["tipo"] == "clase" and owner["tipo"] != "clase": continue
                        if not candidates and head in import_names[path][namespace]:
                            target_path, imported = import_names[path][namespace][head]
                            sought = imported + ("." + tail if tail and imported else tail)
                            candidates = [(p, row) for p, row in by_name[sought] if p == target_path]
                            break
                        if enclosing and head in unit.bindings.get(enclosing["id"], set()): break
            else:
                candidates = [(p, row) for p, row in by_name[name] if p == path] or by_name[name]
                if name in owner.get("parametros", []) or name in owner.get("variables_locales", []): candidates = []
            if len(candidates) == 1:
                target_path, target = candidates[0]
                reason = "Llamada sintactica con destino unico en el alcance analizado"
                link(owner, target, number, reason)
                edge(path, target_path, "c", number, reason)
            else:
                owner.setdefault("llamadas_no_resueltas", []).append(name)
            # Son indicios sintacticos, no una garantia de que se ejecute el efecto.
            leaf = name.rsplit(".", 1)[-1]
            effects = {"fopen": "acceso_archivo", "open": "acceso_archivo", "read_text": "lectura_archivo",
                       "read_bytes": "lectura_archivo", "write_text": "escritura_archivo",
                       "write_bytes": "escritura_archivo", "fwrite": "escritura_archivo",
                       "unlink": "eliminacion_archivo", "remove": "eliminacion_archivo",
                       "rmtree": "eliminacion_directorio", "Popen": "creacion_proceso",
                       "run": "posible_ejecucion", "int86": "interrupcion_DOS",
                       "setvect": "cambio_vector_interrupcion", "outportb": "salida_hardware",
                       "initgraph": "inicio_graficos", "sb_mix_play": "audio_DMA"}
            if leaf in effects and effects[leaf] not in owner["efectos"]:
                owner["efectos"].append(effects[leaf])
        for row in unit.symbols:
            if "llamadas_no_resueltas" in row:
                row["llamadas_no_resueltas"] = sorted(set(row["llamadas_no_resueltas"]))
        unit.metadata["analisis"] = {"extractor": unit.extractor, "estado": "estructura extraida",
                                    "simbolos": len(unit.symbols), "limites": unit.limits,
                                    "llamadas_no_resueltas": sum(len(s.get("llamadas_no_resueltas", [])) for s in unit.symbols),
                                    "resumen": unit.summary}
    return units, sorted(edges), evidence


def behaviors(units, contracts):
    """Contratos y pruebas declaradas: nunca fabricar resultados de ejecucion."""
    rows, checks = [], defaultdict(list)
    for path, unit in units.items():
        for symbol in unit.tests:
            case = symbol["nombre"]
            check = {"tipo": "automatica", "archivo_id": unit.file_id, "caso": case}
            checks[path].append(check)
            behavior_id = "prueba:" + symbol["id"]
            symbol["comportamientos"].append(behavior_id)
            rows.append({"id": behavior_id, "descripcion": "Caso declarado: " + case,
                         "disparador": "Ejecucion explicita del caso de prueba",
                         "resultado_esperado": "Superar las aserciones del caso; consultar su codigo",
                         "invariantes": [], "archivos": [unit.file_id], "simbolos": [symbol["id"]],
                         "comprobaciones": [check], "cobertura": "parcial",
                         "limites": ["Descubierto por AST; no ejecutado al generar el mapa"]})
    # Asociaciones revisadas en las suites actuales; no se deducen del nombre de un contrato.
    groups = {"arcade_intro": ["tests/test_arcade.py"], "arcade_partidas": ["tests/test_arcade.py"], "arcade_menus": ["tests/test_arcade.py"],
              "arcade_musica": ["tests/test_arcade.py"], "arcade_observador": ["tests/test_arcade_ai.py"],
              "audio_dma": ["tests/test_audio.py"], "navia_aprendizaje": ["tests/test_arcade_ai.py"],
              "navia_curriculum_visual": ["tests/test_arcade_ai.py", "tests/test_navia_keys.py"],
              "navia_sesiones": ["tests/test_arcade_parallel.py"],
              "navia_sesiones_gui": ["tests/test_arcade_parallel.py"],
              "navia_teclas": ["tests/test_navia_keys.py", "tests/test_arcade_parallel.py"],
              "navia_sectores": ["tests/test_navia_sensors.py", "tests/test_arcade_parallel.py"],
              "rango_neuronal": ["tests/test_navia_native.py"], "navia_nativo": ["tests/test_navia_native.py"],
              "fuente_activo": ["tests/test_tools.py"], "compilacion_dos": ["tests/test_tools.py"],
              "modo_pantalla": ["tests/test_tools.py"], "perfil_video": ["tests/test_tools.py"], "toolchain_local": ["tests/test_tools.py"],
              "limpieza_git": ["tests/test_tools.py"], "publicacion": ["tests/test_tools.py"],
              "python_local": ["tests/test_tools.py"], "rueda_windows": ["tests/test_mouse_wheel.py"],
              "mapa_documental": ["tests/test_project_map.py", "tests/test_tools.py"]}
    prefixes = {"fuente_activo": ("test_prepare_", "test_normal_build_", "test_polygon_module_"),
                "compilacion_dos": ("test_real_compile_",),
                "modo_pantalla": ("test_selector_", "test_real_selector_", "test_config_migrates_", "test_normal_build_"),
                "perfil_video": ("test_fullscreen_", "test_video_profile_"),
                "toolchain_local": ("test_install_", "test_zip_install_"),
                "limpieza_git": ("test_reset_",),
                "publicacion": ("test_public_", "test_generated_extensions_", "test_environments_"),
                "python_local": ("test_windows_runner_",),
                "arcade_observador": ("test_live_bridge_",),
                "mapa_documental": ("test_publish_", "test_ids_", "test_behavior_", "test_map_preserves_")}
    for contract in contracts["contratos"]:
        path = contract["origen"]
        if path not in units: continue
        unit = units[path]
        selected = [check for test_path in groups.get(contract["id"], []) for check in checks[test_path]]
        if contract["id"] in prefixes:
            selected = [check for check in selected if check["caso"].rsplit(".", 1)[-1].startswith(prefixes[contract["id"]])]
        behavior_id = "contrato:" + contract["id"]
        unit.symbols[0]["comportamientos"].append(behavior_id)
        rows.append({"id": behavior_id, "contrato_id": contract["id"],
                     "descripcion": "Conservar contrato: " + contract["id"],
                     "disparador": contract.get("entrada", "Consultar contrato"),
                     "resultado_esperado": "Cumplir la regla de este ID en contratos.json",
                     "invariantes": [], "archivos": [unit.file_id], "simbolos": [unit.symbols[0]["id"]],
                     "comprobaciones": selected, "cobertura": "parcial" if selected else "pendiente",
                     "limites": ["Relacion con suite; no acredita cobertura de cada clausula ni pruebas ejecutadas"]})
    return rows


def validate_details(records, symbols, behavior_rows, ids):
    """Validar referencias, huellas y ubicaciones antes de publicar los indices."""
    files = {row["id"]: row for row in records}
    sym = {row["id"]: row for row in symbols}
    behavior_ids = {row["id"] for row in behavior_rows}
    if len(sym) != len(symbols) or len(behavior_ids) != len(behavior_rows):
        raise ValueError("Identidades duplicadas en los indices internos")
    for row in symbols:
        file = files[row["archivo_id"]]
        if row["sha256_archivo"] != file["sha256"]:
            raise ValueError("Huella de simbolo desactualizada")
        location = row["ubicacion"]
        if not 1 <= location["linea"] <= location["fin"] <= max(1, file["lineas"]):
            raise ValueError("Ubicacion de simbolo fuera del archivo")
        for link in row["conexiones"]:
            if link["destino"] not in sym: raise ValueError("Destino de simbolo inexistente")
        if any(key not in behavior_ids for key in row["comportamientos"]):
            raise ValueError("Comportamiento referenciado inexistente")
    for row in behavior_rows:
        if any(key not in files for key in row["archivos"]) or any(key not in sym for key in row["simbolos"]):
            raise ValueError("Extremo de comportamiento inexistente")
        for check in row["comprobaciones"]:
            if check["archivo_id"] not in files:
                raise ValueError("Archivo de prueba inexistente")
            if not any(s["archivo_id"] == check["archivo_id"] and s["nombre"] == check["caso"] for s in symbols):
                raise ValueError("Caso de prueba inexistente")
