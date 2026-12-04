#Requires -Version 5.1
<#
    Pubblica l'eseguibile nelle Releases di GitHub.
    Il repo resta leggero e il link di download non cambia mai.

    Uso:
      powershell -ExecutionPolicy Bypass -File release.ps1 -Versione 1.0.1
      powershell -ExecutionPolicy Bypass -File release.ps1 -Versione 1.0.1 -Build
      powershell -ExecutionPolicy Bypass -File release.ps1 -Versione 1.0.1 -Sostituisci
#>
param(
    [Parameter(Mandatory = $true)][string]$Versione,
    [switch]$Build,
    [switch]$Sostituisci
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$repo = "Fenanti/stampe-appoggio-a-stand-gastronomico"
$nome = "Talloncini_Chiusura"
$tag = "v$($Versione.TrimStart('v'))"
$exe = Join-Path $PSScriptRoot "dist\$nome.exe"

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    throw "GitHub CLI non trovata. Installa con: winget install --id GitHub.cli -e"
}
& gh auth status 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "Non autenticato. Esegui: gh auth login --hostname github.com --git-protocol https --web"
}

# 1. i commit devono essere pubblicati: il tag punta a un commit remoto
$locali = (& git rev-parse HEAD).Trim()
$remoti = (& git rev-parse origin/main 2>$null)
if ($LASTEXITCODE -ne 0 -or $locali -ne $remoti.Trim()) {
    throw "HEAD non coincide con origin/main. Esegui 'git push' prima di pubblicare."
}

# 2. compila se richiesto, altrimenti verifica che l'exe esista
if ($Build) {
    & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "build.ps1")
    if ($LASTEXITCODE -ne 0) { throw "Build fallita: release annullata." }
}
if (-not (Test-Path $exe)) {
    throw "$exe non trovato. Compila prima con build.ps1 o usa -Build."
}

$mb = (Get-Item $exe).Length / 1MB
Write-Host ("Pubblico {0} ({1:N1} MB) su {2}..." -f $tag, $mb, $repo) -ForegroundColor Cyan

# 3. aggiorna la release esistente oppure creane una nuova
& gh release view $tag --repo $repo 2>$null | Out-Null
$esiste = $LASTEXITCODE -eq 0

if ($esiste) {
    if (-not $Sostituisci) {
        throw "La release $tag esiste gia'. Usa -Sostituisci per aggiornare l'eseguibile."
    }
    & gh release upload $tag $exe --repo $repo --clobber
    if ($LASTEXITCODE -ne 0) { throw "Upload fallito." }
    & gh release edit $tag --repo $repo --latest | Out-Null
}
else {
    & gh release create $tag $exe `
        --repo $repo `
        --target main `
        --title "Talloncini Chiusura $($Versione.TrimStart('v'))" `
        --generate-notes `
        --latest
    if ($LASTEXITCODE -ne 0) { throw "Creazione della release fallita." }
}

Write-Host "`nRelease pubblicata." -ForegroundColor Green
Write-Host "Pagina:  https://github.com/$repo/releases/tag/$tag"
Write-Host "Download stabile (da dare agli utenti):"
Write-Host "https://github.com/$repo/releases/latest/download/$nome.exe" -ForegroundColor Green