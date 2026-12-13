# Prepara Python local sin depender del Python o del PATH del usuario.
$ErrorActionPreference = 'Stop'
$pythonArgs = @($args)
$projectRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$folder = Join-Path $projectRoot 'environments/windows'
$version = (Get-Content -LiteralPath (Join-Path $projectRoot 'environments/python-version') -Raw).Trim()
if ($version -notmatch '^3\.\d+\.\d+$') { throw 'Version de Python invalida.' }
$python = Join-Path $folder 'venv/Scripts/python.exe'
$base = Join-Path $folder 'python'

# -I evita PYTHONPATH, paquetes personales y opciones de otro entorno activo.
$probe = 'import pathlib,sys; expected=pathlib.Path(sys.argv[1]).resolve(); base=pathlib.Path(sys.base_prefix).resolve(); sys.exit(0 if sys.prefix != sys.base_prefix and base.is_relative_to(expected) and pathlib.Path(sys.prefix).resolve() == pathlib.Path(sys.argv[2]).resolve() and sys.version.split()[0] == sys.argv[3] else 1)'
$valid = $false
if (Test-Path -LiteralPath $python -PathType Leaf) {
    try {
        & $python -I -B -c $probe $base (Join-Path $folder 'venv') $version 2>$null
        $valid = $LASTEXITCODE -eq 0
    } catch {
        # Una copia incompleta o movida tampoco se considera reutilizable.
        $valid = $false
    }
}
if (-not $valid) {
    $architecture = $env:PROCESSOR_ARCHITEW6432
    if (-not $architecture) { $architecture = $env:PROCESSOR_ARCHITECTURE }
    if ($architecture -ne 'AMD64') { throw 'El entorno Windows requiere un equipo x64.' }
    $uv = Join-Path $folder 'uv/uv.exe'
    if (-not (Test-Path -LiteralPath $uv -PathType Leaf)) {
        # Version y huella del archivo oficial; no ejecutar instaladores remotos.
        $uvVersion = '0.9.18'
        $expected = '28cbe5d30907a774bfe27a517a39b494ec6f7d3816bda8bbf6f9645490449182'
        $temporary = Join-Path $folder ('download-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $temporary -Force | Out-Null
        try {
            $archive = Join-Path $temporary 'uv.zip'
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Write-Host 'Descargando uv local para preparar Python...'
            Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/astral-sh/uv/releases/download/$uvVersion/uv-x86_64-pc-windows-msvc.zip" -OutFile $archive
            if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) {
                throw 'La descarga de uv no coincide con su SHA-256.'
            }
            Expand-Archive -LiteralPath $archive -DestinationPath (Join-Path $temporary 'unpacked')
            New-Item -ItemType Directory -Path (Split-Path $uv -Parent) -Force | Out-Null
            Copy-Item -LiteralPath (Join-Path $temporary 'unpacked/uv.exe') -Destination $uv
        } finally {
            # Verificar la ruta absoluta antes de eliminar el temporal recursivo.
            $resolved = (Resolve-Path -LiteralPath $temporary).Path
            $allowed = [IO.Path]::GetFullPath($folder) + [IO.Path]::DirectorySeparatorChar
            if (-not $resolved.StartsWith($allowed, [StringComparison]::OrdinalIgnoreCase)) {
                throw 'El temporal de descarga esta fuera del entorno local.'
            }
            Remove-Item -LiteralPath $temporary -Recurse -Force
        }
    }
    $env:UV_PYTHON_INSTALL_DIR = $base
    $env:UV_CACHE_DIR = Join-Path $folder 'cache'
    & $uv --no-config python install --no-bin --no-registry $version
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $venv = Join-Path $folder 'venv'
    if (Test-Path -LiteralPath $venv) {
        # Conservar entornos averiados o movidos en lugar de borrarlos.
        if ((Resolve-Path -LiteralPath $venv).Path -ne [IO.Path]::GetFullPath($venv)) {
            throw 'La ruta del venv no corresponde a la carpeta local esperada.'
        }
        Move-Item -LiteralPath $venv -Destination ($venv + '.invalid-' + [guid]::NewGuid().ToString('N'))
    }
    & $uv --no-config venv --no-project --managed-python --python $version $venv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $python -I -B -c $probe $base $venv $version
    if ($LASTEXITCODE -ne 0) { throw 'El venv creado no corresponde al Python local.' }
}
if ($pythonArgs.Count -eq 0) { $pythonArgs = @('--version') }
& $python -I -B @pythonArgs
exit $LASTEXITCODE
