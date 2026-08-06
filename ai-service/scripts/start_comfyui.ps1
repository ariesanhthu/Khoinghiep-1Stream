param(
    [string]$ComfyRoot = "C:\AI\ComfyUI",
    [int]$Port = 8188
)

$ErrorActionPreference = "Stop"

$manualPython = Join-Path $ComfyRoot ".venv\Scripts\python.exe"
$manualMain = Join-Path $ComfyRoot "main.py"
$portablePython = Join-Path $ComfyRoot "python_embeded\python.exe"
$portableMain = Join-Path $ComfyRoot "ComfyUI\main.py"

if ((Test-Path -LiteralPath $manualPython) -and (Test-Path -LiteralPath $manualMain)) {
    $python = $manualPython
    $main = $manualMain
    $workingDirectory = $ComfyRoot
} elseif (
    (Test-Path -LiteralPath $portablePython) -and
    (Test-Path -LiteralPath $portableMain)
) {
    $python = $portablePython
    $main = $portableMain
    $workingDirectory = $ComfyRoot
} else {
    throw "ComfyUI not found at '$ComfyRoot'. Install it first, then rerun this script."
}

$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    Write-Output "ComfyUI (or another service) is already listening on port $Port."
} else {
    $arguments = @(
        "-s",
        $main,
        "--listen", "127.0.0.1",
        "--port", "$Port",
        "--lowvram",
        "--preview-method", "none"
    )
    $process = Start-Process `
        -FilePath $python `
        -ArgumentList $arguments `
        -WorkingDirectory $workingDirectory `
        -PassThru
    Write-Output "Started ComfyUI process $($process.Id). Waiting for health endpoint..."
}

$deadline = (Get-Date).AddMinutes(3)
do {
    try {
        $stats = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/system_stats" -TimeoutSec 3
        Write-Output "ComfyUI is ready at http://127.0.0.1:$Port"
        $stats | ConvertTo-Json -Depth 6
        exit 0
    } catch {
        Start-Sleep -Seconds 2
    }
} while ((Get-Date) -lt $deadline)

throw "ComfyUI did not become ready on port $Port within 3 minutes. Check its console output."
