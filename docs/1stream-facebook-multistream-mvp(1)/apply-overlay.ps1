param([string]$Repo = ".")
$ErrorActionPreference = "Stop"
$source = Split-Path -Parent $MyInvocation.MyCommand.Path
Get-ChildItem -Path $source -Recurse -File |
  Where-Object { $_.Name -notin @("APPLY.md", "apply-overlay.ps1") } |
  ForEach-Object {
    $relative = $_.FullName.Substring($source.Length + 1)
    $target = Join-Path $Repo $relative
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
    Copy-Item $_.FullName $target -Force
  }
Write-Host "Applied 1Stream Facebook multistream overlay to $Repo"
