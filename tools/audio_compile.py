# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Sintetiza recetas JSON en WAV pequenos para DMA; solo usa la biblioteca estandar."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import random
import re
import wave

MAX_SAMPLES = 65520  # Un bloque DMA y un puntero far normalizado, sin envolver segmento.
MAX_BANK_SAMPLES = 200000


def number(value, label: str, minimum: float, maximum: float) -> float:
    """Rechaza booleanos, NaN y valores fuera del contrato antes de sintetizar."""
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or
            not math.isfinite(value) or not minimum <= value <= maximum):
        raise ValueError(f"{label}: se esperaba un numero entre {minimum} y {maximum}.")
    return float(value)


def render_sound(segments: list, rate: int) -> bytes:
    """Aplica barridos y envolventes antes de cuantizar a PCM unsigned de 8 bits."""
    if not isinstance(segments, list) or not segments:
        raise ValueError("Cada sonido necesita una lista no vacia de segmentos.")
    output = bytearray()
    noise = random.Random(0)  # La misma receta siempre produce los mismos bytes.
    for segment in segments:
        if not isinstance(segment, dict) or set(segment) - {
                "wave", "duration_ms", "frequency_hz", "end_hz", "volume", "decay"}:
            raise ValueError("Segmento invalido o con propiedades desconocidas.")
        kind = segment.get("wave", "sine")
        if kind not in ("sine", "square", "noise", "silence"):
            raise ValueError("wave debe ser sine, square, noise o silence.")
        duration = number(segment.get("duration_ms"), "duration_ms", 1, 2900)
        count = max(1, round(rate * duration / 1000))
        if len(output) + count > MAX_SAMPLES:
            raise ValueError("El sonido supera el limite de 65520 muestras DMA.")
        volume = number(segment.get("volume", 0.5), "volume", 0, 1)
        start = number(segment.get("frequency_hz", 440), "frequency_hz", 1, rate / 2 - 1)
        end = number(segment.get("end_hz", start), "end_hz", 1, rate / 2 - 1)
        decay = number(segment.get("decay", 0), "decay", 0, 10)
        fade = max(1, min(round(rate * 0.003), count // 4))
        phase = 0.0
        for index in range(count):
            progress = index / max(1, count - 1)
            # Ataque y salida suaves reducen los clics en los limites del efecto.
            envelope = min(1.0, index / fade, (count - 1 - index) / fade)
            envelope *= (1.0 - progress) ** decay
            if kind == "silence":
                value = 0.0
            elif kind == "noise":
                value = noise.uniform(-1, 1)
            elif kind == "square":
                value = 1.0 if phase < math.pi else -1.0
            else:
                value = math.sin(phase)
            output.append(round(128 + 127 * value * volume * envelope))
            phase = (phase + math.tau * (start + (end - start) * progress) / rate) % math.tau
    # RIFF exige relleno para chunks impares; una muestra de silencio lo evita.
    if len(output) & 1:
        output.append(128)
    return bytes(output)


def compile_bank(recipe: Path, destination: Path) -> list[Path]:
    """Valida el banco completo; cachea por receta, generador y contenido del WAV."""
    bank = json.loads(recipe.read_text(encoding="utf-8"))
    if (not isinstance(bank, dict) or set(bank) != {"version", "sample_rate", "sounds"} or
            type(bank["version"]) is not int or bank["version"] != 1 or
            type(bank["sample_rate"]) is not int or bank["sample_rate"] != 22050):
        raise ValueError("Banco: version=1, sample_rate=22050 y sounds son obligatorios.")
    sounds = bank["sounds"]
    if not isinstance(sounds, dict) or not sounds or len(sounds) > 16:
        raise ValueError("sounds debe contener entre 1 y 16 efectos.")
    for name in sounds:
        if (not re.fullmatch(r"[A-Z][A-Z0-9_]{0,7}", name) or
                re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", name)):
            raise ValueError(f"Nombre DOS 8.3 invalido: {name}")
    # Validar incluso al reutilizar cache; una receta invalida no debe pasar al build.
    rendered = {name: render_sound(segments, bank["sample_rate"])
                for name, segments in sounds.items()}
    if sum(map(len, rendered.values())) > MAX_BANK_SAMPLES:
        raise ValueError("Banco demasiado grande para precarga en memoria DOS.")
    destination.mkdir(parents=True, exist_ok=True)
    manifest = destination / "BANK.DAT"
    try:
        previous = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = {}
    if not isinstance(previous, dict):
        previous = {}
    generator_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    current, changed = {}, []
    for name, samples in rendered.items():
        path = destination / (name + ".WAV")
        fingerprint = hashlib.sha256((generator_hash + json.dumps(
            [bank["sample_rate"], sounds[name]], sort_keys=True)).encode()).hexdigest()
        old = previous.get(name, {})
        if (isinstance(old, dict) and old.get("recipe") == fingerprint and path.is_file() and
                old.get("wav") == hashlib.sha256(path.read_bytes()).hexdigest()):
            current[name] = old
            continue
        stream = io.BytesIO()
        with wave.open(stream, "wb") as output:
            output.setparams((1, 1, bank["sample_rate"], 0, "NONE", "not compressed"))
            output.writeframes(samples)
        content = stream.getvalue()
        temporary = path.with_suffix(".TMP")
        temporary.write_bytes(content)
        temporary.replace(path)
        current[name] = {"recipe": fingerprint, "wav": hashlib.sha256(content).hexdigest()}
        changed.append(path)
    content = json.dumps(current, sort_keys=True) + "\n"
    if not manifest.is_file() or manifest.read_text(encoding="utf-8") != content:
        manifest.write_text(content, encoding="utf-8")
    return changed


def main() -> int:
    """Entrada opcional para generar el banco sin compilar C ni abrir DOSBox."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        changed = compile_bank(args.recipe, args.destination)
        print(f"Audio: {len(changed)} WAV generados; los demas se reutilizan.")
        return 0
    except (OSError, ValueError) as error:
        print(f"Error de audio: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
