# Rewind installer for Windows (PowerShell).
#
#   powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/DD00031/rewind/main/install.ps1 | iex"
#
# Installs uv (the Python tool installer) if needed, then Rewind and the parts you pick:
# bundled ffmpeg + Node.js, better beat detection, a narration voice, local AI models, and Ollama.
#
# Non-interactive: set REWIND_INSTALL to "yes" (recommended parts), "all" or "minimal" first, e.g.
#   $env:REWIND_INSTALL = "yes"; irm https://raw.githubusercontent.com/DD00031/rewind/main/install.ps1 | iex
# Or pick extras yourself: $env:REWIND_EXTRAS = "video,audio,tts,ai" (and $env:REWIND_OLLAMA = "1").
$ErrorActionPreference = "Stop"

$Source = if ($env:REWIND_SOURCE) { $env:REWIND_SOURCE } else { "git+https://github.com/DD00031/rewind" }
$LlmModel = "qwen3:8b"
$Mode = if ($env:REWIND_INSTALL) { $env:REWIND_INSTALL.ToLower() } else { "ask" }
$Interactive = ($Mode -eq "ask") -and [Environment]::UserInteractive -and -not $env:REWIND_EXTRAS -and -not $env:CI

function Have($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function Info($msg) { Write-Host "  $msg" }
function Ask($question, [bool]$default) {
    if ($Mode -eq "all") { return $true }
    if ($Mode -eq "minimal") { return $false }
    if (-not $Interactive) { return $default }
    $hint = if ($default) { "[Y/n]" } else { "[y/N]" }
    while ($true) {
        $reply = (Read-Host "$question $hint").Trim().ToLower()
        if ($reply -eq "") { return $default }
        if ($reply -in @("y", "yes")) { return $true }
        if ($reply -in @("n", "no")) { return $false }
    }
}

Write-Host "Rewind installer" -ForegroundColor White
Write-Host ""

# 1. uv
if (-not (Have uv)) {
    Info "Installing uv (https://docs.astral.sh/uv/)..."
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex" | Out-Null
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
    if (-not (Have uv)) { throw "uv didn't install; see https://docs.astral.sh/uv/" }
}

# 2. what to install
$nodeOk = $false
if (Have node) {
    $major = [int](((node --version) -replace '^v', '').Split('.')[0])
    $nodeOk = $major -ge 18
}

if ($env:REWIND_EXTRAS) {
    $Extras = @($env:REWIND_EXTRAS.Split(',') | Where-Object { $_ })
    $WantOllama = $env:REWIND_OLLAMA -eq "1"
} else {
    $Extras = @()
    $WantOllama = $false
    if ($Interactive) { Write-Host "Rewind works on its own. These optional parts add to it; press Enter for the default."; Write-Host "" }
    if ((Have ffmpeg) -and $nodeOk) {
        Info "ffmpeg and Node.js 18+ found on this system."
    } elseif (Ask "Audio clips and video rendering need ffmpeg and Node.js. Install private copies for Rewind (~250 MB)?" $true) {
        $Extras += "video"
    }
    if (Ask "Better beat detection for slide cuts (librosa, ~100 MB)?" $true) { $Extras += "audio" }
    if (Ask "Narration: a voice that reads the captions (Kokoro, ~450 MB)?" $false) { $Extras += "tts" }
    if (Ask "Local AI: mood analysis of your music and generated card art (PyTorch; 3-10 GB with models)?" $false) { $Extras += "ai" }
    if (Have ollama) {
        Info "Ollama found: captions will use it if the model $LlmModel is pulled."
        $WantOllama = Ask "Download the caption-writing model $LlmModel now (~5 GB)?" $false
    } else {
        $WantOllama = Ask "AI-written captions: install Ollama and the $LlmModel model (~5 GB)?" $false
    }
}

# 3. Rewind
Write-Host ""
$list = $Extras -join ","
$spec = if ($list) { "rewind[$list] @ $Source" } else { "rewind @ $Source" }
Write-Host ("Installing Rewind" + $(if ($list) { " with $list" } else { "" }) + "...") -ForegroundColor White
uv tool install --force --quiet $spec
if ($LASTEXITCODE -ne 0) { throw "uv tool install failed" }
$bin = (uv tool dir --bin).Trim()
$rewind = Join-Path $bin "rewind.exe"
if (-not (Test-Path $rewind)) { $rewind = "rewind" }

# 4. renderer packages and models
Write-Host ""
Write-Host "Getting everything ready..." -ForegroundColor White
$setupArgs = @("setup")
if ($Extras -contains "tts" -or $Extras -contains "ai") { $setupArgs += "--models" }
& $rewind @setupArgs
if ($LASTEXITCODE -ne 0) { Info "(setup reported a problem; run 'rewind setup' again later to see it)" }

# 5. Ollama
if ($WantOllama) {
    Write-Host ""
    Write-Host "Ollama" -ForegroundColor White
    if (-not (Have ollama)) {
        if (Have winget) {
            winget install --id Ollama.Ollama -e --accept-source-agreements --accept-package-agreements
            $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
        } else {
            Info "Install Ollama from https://ollama.com/download, then run: ollama pull $LlmModel"
        }
    }
    if (Have ollama) {
        ollama pull $LlmModel
        if ($LASTEXITCODE -ne 0) { Info "Couldn't pull $LlmModel; try 'ollama pull $LlmModel' later." }
    }
}

# 6. done
Write-Host ""
Write-Host "Rewind is installed." -ForegroundColor White
if (-not (($env:Path -split ';') -contains $bin)) {
    uv tool update-shell | Out-Null
    Info "Open a new terminal so the 'rewind' command is found."
}
Write-Host ""
Info "Try it with made-up data:   rewind demo; rewind serve -c demo/config.yaml"
Info "Set up your own:            rewind init   (then see the README)"
Info "Add parts later:            run this installer again"
