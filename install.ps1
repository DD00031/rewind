# One-line install for Windows (PowerShell):
#   powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/DD00031/rewind/main/install.ps1 | iex"
$ErrorActionPreference = "Stop"
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Installing uv..."
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}
uv tool install --force git+https://github.com/DD00031/rewind
Write-Host "Done. Try:  rewind demo   then   rewind serve --config demo/config.yaml"
Write-Host "Video rendering (rewind render) also needs Node.js 18+: https://nodejs.org"
