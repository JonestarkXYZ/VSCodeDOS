# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Regresiones del mapa interno mediante proyectos desechables, sin ejecutar fuentes."""
import copy
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
details = runpy.run_path(str(ROOT / "tools/project_map_details.py"))
spec = importlib.util.spec_from_file_location("map_publisher", ROOT / "tools/project_map.py")
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


class DetailTests(unittest.TestCase):
    """Las pruebas fuerzan ambiguedades y referencias que no deben inventarse."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="vsbox-map-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def extract(self, sources):
        """Materializar el corpus completo y conservar IDs ordenados para compararlo."""
        paths = sorted(sources)
        for path, text in sources.items():
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text, encoding="utf-8")
        ids = {path: index for index, path in enumerate(paths, 1)}
        return details["extract"](self.root, paths, ids, {path: "Fixture" for path in paths})

    def test_python_scopes_imports_and_shadowed_callbacks(self):
        units, edges, evidence = self.extract({
            "helpers.py": "def target():\n    return 1\n",
            "main.py": "from helpers import target\n"
                       "def direct():\n    return target()\n"
                       "def callback(target):\n    return target()\n"
                       "class A:\n    def method(self):\n        return self.other()\n"
                       "    def other(self):\n        return 2\n"})
        symbols = {row["nombre"]: row for row in units["main.py"].symbols}
        self.assertEqual(len(symbols["direct"]["conexiones"]), 1)
        self.assertEqual(symbols["callback"]["conexiones"], [])
        self.assertIn("target", symbols["callback"]["llamadas_no_resueltas"])
        self.assertEqual(symbols["A.method"]["conexiones"][0]["destino"], symbols["A.other"]["id"])
        self.assertEqual({kind for source, kind, target in edges}, {"i", "c"})

    def test_local_python_import_does_not_leak_to_other_functions(self):
        units, edges, evidence = self.extract({
            "helpers.py": "def target():\n    pass\n",
            "main.py": "def first():\n    from helpers import target\n    target()\n"
                       "def second():\n    target()\n"})
        symbols = {row["nombre"]: row for row in units["main.py"].symbols}
        self.assertTrue(symbols["first"]["conexiones"])
        self.assertFalse(symbols["second"]["conexiones"])

    def test_python_closure_binding_and_class_namespace(self):
        units, _, _ = self.extract({"main.py":
            "def target():\n    pass\n"
            "def outer(target):\n    def inner():\n        target()\n    inner()\n"
            "class C:\n    def target(self):\n        pass\n"
            "    def method(self):\n        target()\n"})
        symbols = {s["nombre"]: s for s in units["main.py"].symbols}
        self.assertFalse(symbols["outer.inner"]["conexiones"])
        self.assertEqual(symbols["C.method"]["conexiones"][0]["destino"], symbols["target"]["id"])

    def test_c_local_callback_does_not_link_to_global_homonym(self):
        units, _, _ = self.extract({"main.c":
            "int target() { return 1; }\n"
            "int f() { int (*target)(void) = 0; return target(); }\n"})
        caller = next(s for s in units["main.c"].symbols if s["nombre"] == "f")
        self.assertFalse(caller["conexiones"])
        self.assertIn("target", caller["llamadas_no_resueltas"])

    def test_c_multiline_definitions_types_prototypes_and_literals(self):
        units, edges, evidence = self.extract({
            "api.h": "int helper(int x);\ntypedef struct Point { int x, y; } Point;\n",
            "main.cpp": '#include "api.h"\n#define CHECK(x) ((x) ? 1 : 0)\n'
                        '/* void fake() { absent(); } */\n'
                        'static const char *label = "void other() { absent(); }";\n'
                        'static int run(\n int x\n) { if (x) { return helper(x); } return 0; }\n'
                        'static int direct() { return run(1); }\n'})
        main = {row["nombre"]: row for row in units["main.cpp"].symbols}
        header = {row["nombre"]: row for row in units["api.h"].symbols}
        self.assertIn("run", main)
        self.assertNotIn("fake", main)
        self.assertNotIn("other", main)
        self.assertIn("Point.x", header)
        self.assertIn("Point.y", header)
        self.assertEqual(header["helper"]["tipo"], "declaracion_funcion")
        self.assertEqual(main["run"]["conexiones"][0]["destino"], header["helper"]["id"])
        self.assertNotIn("absent", main["run"]["llamadas_no_resueltas"])

    def test_c_overload_and_callback_ambiguities_remain_unresolved(self):
        units, edges, evidence = self.extract({"main.cpp":
            "int target(int x) { return x; }\nint target(float x) { return 1; }\n"
            "int direct() { return target(1); }\n"
            "int callback(int (*target)(void)) { return target(); }\n"})
        symbols = units["main.cpp"].symbols
        self.assertEqual(len([s for s in symbols if s["nombre"] == "target"]), 2)
        for name in ("direct", "callback"):
            row = next(s for s in symbols if s["nombre"] == name)
            self.assertFalse(row["conexiones"])
            self.assertIn("target", row["llamadas_no_resueltas"])

    def test_c_include_parent_relative_and_ambiguous_basename(self):
        units, edges, evidence = self.extract({
            "a/api.h": "int left(void);\n", "b/api.h": "int right(void);\n",
            "main.c": '#include "api.h"\nint main() { return 0; }\n',
            "sub/main.c": '#include "../a/api.h"\nint f() { return left(); }\n'})
        root_id = units["main.c"].file_id
        self.assertFalse([edge for edge in edges if edge[0] == root_id])
        self.assertIn((units["sub/main.c"].file_id, "i", units["a/api.h"].file_id), edges)

    def test_cpp_initializer_is_not_a_function_declaration(self):
        units, edges, evidence = self.extract({"main.cpp":
            "int make() { return 1; }\nstatic int value = make();\n"})
        self.assertEqual(len([s for s in units["main.cpp"].symbols if s["nombre"] == "make"]), 1)

    def test_c_tables_and_globals_after_function_keep_declarators(self):
        units, _, _ = self.extract({"main.cpp":
            "int f() { return 1; }\nstatic int after, next;\n"
            "static const float table[3] = {0.25f, 0.5f, 0.75f};\n"
            "static const char *paths[2] = {\"PRIVATE\",\"OTHER\"};\n"})
        names = {s["nombre"] for s in units["main.cpp"].symbols if s["tipo"] == "variable"}
        self.assertEqual(names, {"after", "next", "table", "paths"})
        self.assertNotIn("PRIVATE", json.dumps(units["main.cpp"].symbols))

    def test_json_root_array_with_leading_whitespace(self):
        units, _, _ = self.extract({"data.json": '  \n [ {"one":1}, {"two":2} ]'})
        names = {s["nombre"] for s in units["data.json"].symbols}
        self.assertTrue({"/0/one", "/1/two"}.issubset(names))

    def test_structured_files_empty_files_and_scalar_privacy(self):
        units, edges, evidence = self.extract({
            "data.json": '{"audio":{"key":"DO_NOT_COPY","rows":[{"gain":0.5}]}}',
            "config.ini": "[audio]\nkey=DO_NOT_COPY\n",
            "guide.md": "# Real\n```python\n# Fake\n```\n## Next\n",
            "empty": "", "mesh.obj": "v 1 2 3\nv 2 3 4\nf 1 2 1\n",
            "models/model1.txt": "VERTICES 2\n1 2 3\n4 5 6\nARISTAS 1\n0 1\n"})
        self.assertEqual(len(units["empty"].symbols), 1)
        names = {s["nombre"] for s in units["data.json"].symbols}
        self.assertIn("/audio/rows/0/gain", names)
        self.assertNotIn("DO_NOT_COPY", json.dumps([s for u in units.values() for s in u.symbols]))
        self.assertNotIn("Fake", {s["nombre"] for s in units["guide.md"].symbols})
        self.assertEqual(units["mesh.obj"].summary["registros"], {"f": 1, "v": 2})

    def test_ids_survive_line_and_body_changes_and_files_have_hashes(self):
        first, _, _ = self.extract({"main.c": "int f(int a) { return a; }\n"})
        second, _, _ = self.extract({"main.c": "\n\nint f(int a) { return a+1; }\n"})
        a = next(s for s in first["main.c"].symbols if s["nombre"] == "f")
        b = next(s for s in second["main.c"].symbols if s["nombre"] == "f")
        self.assertEqual(a["id"], b["id"])
        self.assertNotEqual(a["sha256_archivo"], b["sha256_archivo"])
        self.assertEqual(b["sha256_archivo"], hashlib.sha256((self.root / "main.c").read_bytes()).hexdigest())

    def test_behavior_references_and_validator_reject_stale_hash(self):
        units, _, _ = self.extract({"test_demo.py":
            "import unittest\nclass T(unittest.TestCase):\n    def test_real(self):\n        self.assertEqual(1,1)\n"})
        behaviors = details["behaviors"](units, {"contratos": []})
        unit = units["test_demo.py"]
        records = [{"id": unit.file_id, "sha256": unit.sha, **unit.metadata}]
        details["validate_details"](records, unit.symbols, behaviors, {})
        self.assertEqual(len(behaviors), 1)
        self.assertEqual(behaviors[0]["comprobaciones"][0]["caso"], "T.test_real")
        changed = copy.deepcopy(unit.symbols)
        changed[0]["sha256_archivo"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Huella"):
            details["validate_details"](records, changed, behaviors, {})

    def test_publish_check_and_changed_source_detection(self):
        # El publicador real crea diez metadatos y detecta cambios sin ejecutar el fuente.
        source = self.root / "main.py"
        source.write_text("def run():\n    return 1\n", encoding="utf-8")
        folder = self.root / ".agents"
        output = io.StringIO()
        with (patch.object(publisher, "ROOT", self.root), patch.object(publisher, "MAP", folder),
              patch.object(publisher, "collect_edges", return_value=([], [])),
              patch.object(publisher.subprocess, "check_output", return_value="base\n"),
              contextlib.redirect_stdout(output)):
            with patch("sys.argv", ["project_map.py", "--publish"]):
                self.assertEqual(publisher.main(), 0)
            self.assertEqual({p.name for p in folder.iterdir()}, publisher.MAP_FILES)
            with patch("sys.argv", ["project_map.py", "--check"]):
                self.assertEqual(publisher.main(), 0)
                source.write_text("def run():\n    return 2\n", encoding="utf-8")
                self.assertEqual(publisher.main(), 1)
        self.assertIn("desactualizado", output.getvalue())


if __name__ == "__main__":
    unittest.main()
