# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Contrato de recetas y reproduccion DMA real en un montaje DOSBox aislado."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import wave
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_tool(name):
    """Carga por ruta sin necesitar paquetes instalados ni tocar el path global."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


audio = load_tool("audio_compile")
builder = load_tool("build")


class AudioTests(unittest.TestCase):
    def setUp(self):
        # Todas las muestras y ejecutables de prueba se crean fuera del proyecto.
        self.temp = tempfile.TemporaryDirectory(prefix="vsbox-audio-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.recipe = self.root / "sounds.json"
        self.bank = json.loads((ROOT / "projects/DOS/Audio/sounds.json").read_text())
        self.save_recipe()

    def save_recipe(self):
        self.recipe.write_text(json.dumps(self.bank), encoding="utf-8")

    def test_wave_contract_cache_and_corruption_recovery(self):
        changed = audio.compile_bank(self.recipe, self.root)
        self.assertEqual(len(changed), 3)
        path = self.root / "SHOT.WAV"
        with wave.open(str(path), "rb") as sample:
            self.assertEqual((sample.getnchannels(), sample.getsampwidth(), sample.getframerate()),
                             (1, 1, 22050))
            data = sample.readframes(sample.getnframes())
            self.assertEqual(len(data), 3970)
            self.assertEqual((data[0], data[-1]), (128, 128))
            self.assertGreater(max(data) - min(data), 100)
        stamp, content = path.stat().st_mtime_ns, path.read_bytes()
        self.assertEqual(audio.compile_bank(self.recipe, self.root), [])
        self.assertEqual(path.stat().st_mtime_ns, stamp)
        path.write_bytes(b"corrupt")
        self.assertEqual(audio.compile_bank(self.recipe, self.root), [path])
        self.assertEqual(path.read_bytes(), content)

    def test_invalid_recipes_never_replace_previous_audio(self):
        audio.compile_bank(self.recipe, self.root)
        before = (self.root / "SHOT.WAV").read_bytes()
        invalid = [
            [{"duration_ms": float("nan")}],
            [{"duration_ms": 100, "volume": True}],
            [{"duration_ms": 100, "frequency_hz": 12000}],
            [{"duration_ms": 100, "volum": 0.3}],
            [{"duration_ms": 2000}, {"duration_ms": 2000}],
        ]
        for segments in invalid:
            with self.subTest(segments=segments):
                self.bank["sounds"]["SHOT"] = segments
                self.save_recipe()
                with self.assertRaises(ValueError):
                    audio.compile_bank(self.recipe, self.root)
                self.assertEqual((self.root / "SHOT.WAV").read_bytes(), before)
        self.bank["sounds"] = {"../BAD": [{"duration_ms": 100}]}
        self.save_recipe()
        with self.assertRaisesRegex(ValueError, "8.3"):
            audio.compile_bank(self.recipe, self.root)

    def test_audio_build_is_opt_in_and_rejects_recipe_escape(self):
        source = self.root / "DEMO.C"
        build = self.root / "BUILD"
        build.mkdir()
        (self.root / "src").mkdir()
        (self.root / "tools").mkdir()
        shutil.copyfile(ROOT / "src/sb_dma.h", self.root / "src/sb_dma.h")
        shutil.copyfile(ROOT / "tools/audio_compile.py", self.root / "tools/audio_compile.py")
        source.write_text('#define VSBOX_SOUND_BANK "sounds.json"\n#include "SBDMA.H"\n')
        builder.prepare_audio(source, self.root, build)
        self.assertTrue((build / "AUDIO/SHOT.WAV").is_file())
        self.assertTrue((build / "SBDMA.H").is_file())
        sound_command = builder.build_command("dosbox", source, source, False, False)
        self.assertIn('set VSBOX_SB16=1', sound_command)
        self.assertLessEqual(sound_command.count('-c'), 10)
        compile_command = builder.build_command("dosbox", source, source, True, False)
        self.assertIn('set VSBOX_SB16=', compile_command)
        source.write_text('#define VSBOX_SOUND_BANK "../outside.json"\n#include "SBDMA.H"\n')
        with self.assertRaisesRegex(ValueError, "dentro del proyecto"):
            builder.prepare_audio(source, self.root, build)
        source.write_text("int main(void) { return 0; }\n")
        normal_command = builder.build_command("dosbox", source, source, False, False)
        self.assertIn('set VSBOX_SB16=', normal_command)

    @unittest.skipUnless(os.environ.get("VSBOX_TEST_DOSBOX") == "1",
                         "Prueba real opcional: VSBOX_TEST_DOSBOX=1")
    def test_real_audio_launch_reaches_program_through_production_builder(self):
        # Usar build_command y RUN.BAT reales: un BAT de prueba ocultaba el fallo
        # de los argumentos -c. El programa comprueba DSP4 y deja una evidencia.
        for name in ("BIN", "INCLUDE", "LIB", "BGI"):
            shutil.copytree(ROOT / "TURBOC3" / name, self.root / "TURBOC3" / name)
        for name in ("tools", "src", "arcade"):
            (self.root / name).mkdir()
        for name in ("tools/RUN.BAT", "tools/audio_compile.py", "src/sb_dma.h"):
            shutil.copyfile(ROOT / name, self.root / name)
        source = self.root / "LAUNCH.C"
        source.write_text(
            '#define SBDMA_IMPLEMENTATION\n#include "SBDMA.H"\n'
            'int main(void) {\n'
            '    FILE *f = fopen("C:\\\\logs\\\\LAUNCH.LOG", "w");\n'
            '    int ready = sb_init();\n'
            '    if (f) { fprintf(f,"SB16=%d\\n%s\\n",ready,sb_error()); fclose(f); }\n'
            '    sb_close(); return ready ? 0 : 1;\n}\n', encoding="ascii")
        with (patch.object(builder, "PROJECT_ROOT", self.root),
              patch.object(builder, "ARCADE_ROOT", self.root / "arcade")):
            staged = builder.prepare_source(source, self.root)
            command = builder.build_command(builder.find_dosbox(), source, staged, False, False)
            # Partir sin tarjeta impide que los valores por defecto oculten
            # una omision del perfil de audio dentro de RUN.BAT.
            profile = self.root / "initial.conf"
            profile.write_text("[sblaster]\nsbtype=none\n", encoding="ascii")
            command[1:1] = ["-conf", str(profile)]
            with (self.root / "logs/host.log").open("wb") as output:
                subprocess.run(command, cwd=self.root / "logs", stdout=output, stderr=output,
                               check=True, timeout=30)
        log = (self.root / "logs/OUTPUT.LOG").read_text(encoding="cp437")
        report = self.root / "logs/LAUNCH.LOG"
        self.assertTrue(report.is_file(), log)
        self.assertEqual(report.read_text(), "SB16=1\nOK\n")
        self.assertEqual((self.root / "TURBOC3/BUILD/RESULT.DAT").read_text().strip(), "OK")

    @unittest.skipUnless(os.environ.get("VSBOX_TEST_DOSBOX") == "1",
                         "Prueba real opcional: VSBOX_TEST_DOSBOX=1")
    def test_real_four_voice_mixer_loop_priority_and_irq_recovery(self):
        # Muestras constantes permiten comprobar matematicamente la salida DMA.
        for name, value, length in (("MUSIC", 140, 4410), ("SHOT", 160, 2206), ("BOOM", 180, 4410)):
            with wave.open(str(self.root / (name + ".WAV")), "wb") as sample:
                sample.setparams((1, 1, 22050, 0, "NONE", "not compressed"))
                sample.writeframes(bytes([value]) * length)
        shutil.copyfile(ROOT / "src/sb_dma.h", self.root / "SBDMA.H")
        shutil.copyfile(ROOT / "tests/fixtures/MIXTEST.C", self.root / "MIXTEST.C")
        shutil.copyfile(ROOT / "tests/fixtures/MIXTEST.C", self.root / "MIXCPP.CPP")
        (self.root / "logs").mkdir()
        # BAT para respetar el limite de -c de DOSBox clasico.
        batch = ['config -set "cpu cycles=30000"',
                 'config -set "sblaster sbtype=sb16"', 'config -set "sblaster sbbase=220"',
                 'config -set "sblaster irq=7"', 'config -set "sblaster dma=1"',
                 "t:", "cd BIN",
                 "TCC.EXE -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\MIXTEST.C > C:\\logs\\BUILD.LOG",
                 "TCC.EXE -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\MIXCPP.CPP >> C:\\logs\\BUILD.LOG",
                 "C:\\MIXCPP.EXE", "exit"]
        (self.root / "RUNTEST.BAT").write_bytes(("\r\n".join(batch) + "\r\n").encode("ascii"))
        command = [builder.find_dosbox()]
        if os.name == "nt":
            command.append("-noconsole")
        for value in (f'mount c "{self.root}"', f'mount t "{ROOT / "TURBOC3"}"', "C:\\RUNTEST.BAT"):
            command.extend(["-c", value])
        subprocess.run(command, cwd=self.root / "logs", check=True, timeout=30)
        build_log = (self.root / "logs/BUILD.LOG").read_text(encoding="cp437")
        self.assertTrue((self.root / "MIXTEST.EXE").is_file(), build_log)
        self.assertTrue((self.root / "MIXCPP.EXE").is_file(), build_log)
        self.assertNotIn("Warning", build_log, build_log)
        report = self.root / "logs/MIXTEST.LOG"
        self.assertTrue(report.is_file(), build_log)
        result = report.read_text()
        self.assertNotIn("FAIL", result, result)
        self.assertIn("failures=0", result)
        print(result.strip())

    @unittest.skipUnless(os.environ.get("VSBOX_TEST_DOSBOX") == "1",
                         "Prueba real opcional: VSBOX_TEST_DOSBOX=1")
    def test_real_dma_completion_timing_stop_watchdog_and_restore(self):
        # SB16 real emulada: sin sustituir I/O, IRQ, reloj ni asignacion far.
        audio.compile_bank(self.recipe, self.root)
        with wave.open(str(self.root / "LONG.WAV"), "wb") as sample:
            sample.setparams((1, 1, 22050, 0, "NONE", "not compressed"))
            # Silencio para probar el bloque maximo sin emitir un tono prolongado.
            sample.writeframes(bytes([128]) * 65520)
        (self.root / "BAD.WAV").write_bytes(b"RIFF\xff\xff\xff\xffWAVE")
        with wave.open(str(self.root / "STEREO.WAV"), "wb") as sample:
            sample.setparams((2, 1, 22050, 0, "NONE", "not compressed"))
            sample.writeframes(bytes([128]) * 100)
        with wave.open(str(self.root / "ODD.WAV"), "wb") as sample:
            sample.setparams((1, 1, 22050, 0, "NONE", "not compressed"))
            sample.writeframes(bytes([128]) * 101)
        shutil.copyfile(ROOT / "src/sb_dma.h", self.root / "SBDMA.H")
        shutil.copyfile(ROOT / "tests/fixtures/SOUNDTEST.C", self.root / "TEST.C")
        shutil.copyfile(ROOT / "tests/fixtures/SOUNDTEST.C", self.root / "CPPTST.CPP")
        (self.root / "logs").mkdir()
        command = [builder.find_dosbox()]
        if os.name == "nt":
            command.append("-noconsole")
        # DOSBox 0.74 limita el numero de -c. El BAT conserva tambien EXIT.
        batch = ['config -set "cpu cycles=30000"',
                 'config -set "sblaster sbtype=sb16"',
                 'config -set "sblaster sbbase=220"',
                 'config -set "sblaster irq=7"',
                 'config -set "sblaster dma=1"',
                 "t:", "cd BIN",
                 "TCC.EXE -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\TEST.C > C:\\logs\\BUILD.LOG",
                 "TCC.EXE -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\CPPTST.CPP >> C:\\logs\\BUILD.LOG",
                 "C:\\CPPTST.EXE", "exit"]
        (self.root / "RUNTEST.BAT").write_bytes(("\r\n".join(batch) + "\r\n").encode("ascii"))
        for value in (f'mount c "{self.root}"', f'mount t "{ROOT / "TURBOC3"}"',
                      "C:\\RUNTEST.BAT"):
            command.extend(["-c", value])
        subprocess.run(command, cwd=self.root / "logs", check=True, timeout=40)
        report = self.root / "logs/AUDIO.LOG"
        build_log = (self.root / "logs/BUILD.LOG").read_text(encoding="cp437")
        self.assertTrue((self.root / "TEST.EXE").is_file(), build_log)
        self.assertTrue((self.root / "CPPTST.EXE").is_file(), build_log)
        self.assertNotIn("Warning", build_log, build_log)
        self.assertTrue(report.is_file(), build_log)
        result = report.read_text()
        self.assertNotIn("FAIL", result, result)
        self.assertIn("failures=0", result)
        print("DOSBox: DMA, duracion, pagina 64K, cancelacion, watchdog y restauracion OK.")


if __name__ == "__main__":
    unittest.main()
