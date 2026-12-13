# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Genera una tabla seno/coseno compacta para los proyectos 3D de Turbo C."""

from pathlib import Path
import math


LUT_SIZE = 512
VALUES_PER_LINE = 4


def format_float(value: float) -> str:
    """Devuelve un literal float compatible con Turbo C y con precision estable."""
    if abs(value) < 0.0000005:
        value = 0.0
    return f"{value:.9f}f"


def format_array(name: str, values: list[float]) -> str:
    """Formatea un arreglo C evitando lineas demasiado largas para Turbo C."""
    lines = [f"static const float {name}[TRIG_LUT_SIZE] = {{"]
    for start in range(0, len(values), VALUES_PER_LINE):
        chunk = values[start:start + VALUES_PER_LINE]
        suffix = "," if start + VALUES_PER_LINE < len(values) else ""
        lines.append("    " + ", ".join(format_float(v) for v in chunk) + suffix)
    lines.append("};")
    return "\n".join(lines)


def build_header() -> str:
    """Construye el contenido completo del header compartido."""
    sin_values = [math.sin((math.tau * i) / LUT_SIZE) for i in range(LUT_SIZE)]
    cos_values = [math.cos((math.tau * i) / LUT_SIZE) for i in range(LUT_SIZE)]

    return f"""/*
   Tabla trigonometrica compartida para los proyectos 3D.
   Archivo generado por tools/generate_trig_lut.py. No editar a mano.
*/
#ifndef TRIGLUT_H
#define TRIGLUT_H

#define TRIG_LUT_SIZE {LUT_SIZE}
#define TRIG_TWO_PI 6.2831853071795864769f
#define TRIG_INDEX_SCALE {LUT_SIZE / math.tau:.9f}f

{format_array("trigSinTable", sin_values)}

{format_array("trigCosTable", cos_values)}

static int trigFastIndex(float angle) {{
    long index;
    float scaled;

    /* Redondea al valor mas cercano de la tabla para reducir error visual. */
    scaled = angle * TRIG_INDEX_SCALE;
    if (scaled >= 0.0f) {{
        index = (long)(scaled + 0.5f);
    }} else {{
        index = (long)(scaled - 0.5f);
    }}

    /* {LUT_SIZE} pasos cubren una vuelta completa; el modulo acepta angulos negativos. */
    index = index % TRIG_LUT_SIZE;
    if (index < 0) {{
        index += TRIG_LUT_SIZE;
    }}

    return (int)index;
}}

static float trigFastSin(float angle) {{
    /* Sustituye sin() cuando la precision de la tabla es suficiente. */
    return trigSinTable[trigFastIndex(angle)];
}}

static float trigFastCos(float angle) {{
    /* Sustituye cos() cuando la precision de la tabla es suficiente. */
    return trigCosTable[trigFastIndex(angle)];
}}

static void trigFastSinCos(float angle, float *sinValue, float *cosValue) {{
    int index;

    /* Calcula el indice una sola vez cuando se necesitan seno y coseno. */
    index = trigFastIndex(angle);
    *sinValue = trigSinTable[index];
    *cosValue = trigCosTable[index];
}}

#endif
"""


def main() -> None:
    """Escribe el header en la carpeta compartida de proyectos 3D."""
    root = Path(__file__).resolve().parents[1]
    output_path = root / "projects" / "3D" / "TRIGLUT.H"
    output_path.write_text(build_header(), encoding="ascii")
    print(f"Generado: {output_path}")


if __name__ == "__main__":
    main()
