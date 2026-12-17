# Third-Party Notices

## NumPy

The optional native NAVIA trainer installs NumPy 2.3.5 into the project-local
virtual environment. NumPy uses the BSD 3-Clause license; binary wheels also
include notices for bundled libraries such as OpenBLAS. These binaries are not
included in this repository or source exports. Consult the installed
`numpy-2.3.5.dist-info/licenses/` directory and
https://numpy.org/doc/2.3/license.html before redistributing an installation.

## Turbo C / Turbo C++ / Borland / Embarcadero

This project can use a local Turbo C 3 compatible DOS toolchain, but that
toolchain is not licensed by this repository.

Do not redistribute the `TURBOC3/` folder, compiler binaries, proprietary
headers, proprietary libraries, proprietary documentation, or other vendor
files unless you have a valid license that permits redistribution.

The automation scripts expect a local installation at:

```text
TURBOC3/
```

That folder is intentionally ignored by Git.

## DOSBox and Python

DOSBox is installed separately by the user. The project launchers download a
local CPython 3.12.12 distribution using uv 0.9.18 from Astral's GitHub releases.
Python, uv, virtual environments and caches live under `environments/windows/`
or `environments/linux/`; their binaries are excluded from this repository and
its source export. Consult the notices supplied with those installations.

uv: https://github.com/astral-sh/uv (MIT or Apache-2.0).
Python distributions: https://github.com/astral-sh/python-build-standalone.
Python: https://www.python.org/psf/license/.
