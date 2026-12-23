<#
.SYNOPSIS
    Compiles standalone ShadowHearts_Launcher.exe and ShadowHearts_Setup.exe
    with embedded custom icon (shadow_hearts.ico) and sidebar art (sidebar.png).
#>
$ErrorActionPreference = "Stop"
$Here   = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root   = Split-Path -Parent $Here
$Assets = Join-Path $Here "assets"
$Icon   = Join-Path $Assets "shadow_hearts.ico"
$Art    = Join-Path $Assets "sidebar.png"
$OutDir = Join-Path $Root "dist"
New-Item -ItemType Directory -Force $OutDir | Out-Null

$FxDir  = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319"
$Csc    = Join-Path $FxDir "csc.exe"
$WpfDir = Join-Path $FxDir "WPF"
if (-not (Test-Path $Csc)) { throw ".NET Framework csc.exe not found at $Csc" }

function Build-App($Name, $SrcFile, $OutName) {
    $OutExe = Join-Path $OutDir $OutName
    $argsList = @(
        "/nologo",
        "/target:winexe",
        "/optimize+",
        "/out:$OutExe",
        "/reference:$WpfDir\PresentationFramework.dll",
        "/reference:$WpfDir\PresentationCore.dll",
        "/reference:$WpfDir\WindowsBase.dll",
        "/reference:$FxDir\System.Xaml.dll",
        "/reference:$FxDir\System.IO.Compression.dll",
        "/reference:$FxDir\System.IO.Compression.FileSystem.dll"
    )
    if (Test-Path $Icon) {
        $argsList += "/win32icon:$Icon"
        $argsList += "/resource:$Icon,shadow_hearts.ico"
    }
    if (Test-Path $Art) {
        $argsList += "/resource:$Art,sidebar.png"
    }
    $argsList += $SrcFile

    Write-Host "Compiling $OutName..." -ForegroundColor Cyan
    & $Csc @argsList
    if ($LASTEXITCODE -ne 0) { throw "Compilation failed for $Name (exit $LASTEXITCODE)" }
    $kb = [math]::Round((Get-Item $OutExe).Length / 1KB, 1)
    Write-Host "Built: $OutExe ($kb KB)" -ForegroundColor Green
}

Build-App "Launcher"  (Join-Path $Here "ShadowHeartsLauncher.cs")  "ShadowHearts_Launcher.exe"
Build-App "Setup"     (Join-Path $Here "ShadowHeartsSetup.cs")     "ShadowHearts_Setup.exe"
Build-App "Uninstall" (Join-Path $Here "ShadowHeartsUninstall.cs") "ShadowHearts_Uninstall.exe"
