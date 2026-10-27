#requires -Version 7.0
<# Install and audit the locked backend dependencies and pinned NLP assets. #>
[CmdletBinding()]
param([string]$Python = 'python')

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    & $Python -c 'import platform,sys,sysconfig; assert sys.version_info[:2] == (3,14) and sys.maxsize > 2**32 and not sysconfig.get_config_var("Py_GIL_DISABLED") and platform.machine().lower() in ("amd64","x86_64") and sys.platform in ("win32","linux"), "Use standard CPython 3.14 on Windows/Linux x64, or the documented Compose path."'
    if ($LASTEXITCODE -ne 0) { throw 'Unsupported host Python/platform.' }
    & $Python -m pip install --no-cache-dir -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) { throw 'Build-tool installation failed.' }
    & $Python -m pip install --no-cache-dir --no-build-isolation -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Locked dependency installation failed.' }
    & $Python -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Installed dependency conflict; use a clean Python installation.' }
    & $Python -m app.installation
    if ($LASTEXITCODE -ne 0) { throw 'Dependency/model verification failed.' }
}
finally { Pop-Location }
