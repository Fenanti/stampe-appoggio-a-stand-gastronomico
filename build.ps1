# Build dell'eseguibile Talloncini Chiusura.
#
# Rispetto al comando storico (--collect-all customtkinter, nessun exclude):
#   - --collect-data al posto di --collect-all: i moduli .py di customtkinter
#     vengono gia' seguiti dall'analisi degli import, collect-all aggiungeva
#     solo dati e submodule non necessari;
#   - --exclude-module per le librerie che a runtime non servono mai
#     (suite di test, binding Qt di Pillow, documentazione, idle, turtle);
#   - --optimize 2: bytecode senza docstring ne' assert, qualche centinaio di KB.
#
# Il peso residuo e' quasi tutto stdlib + tkinter + Pillow + psycopg2: quei
# quattro non si possono escludere senza rompere l'app, quindi il guadagno
# realistico e' nell'ordine di 1.5-3 MB, non di meta' file.
#
# Splash screen: se nella cartella c'e' splash_screen.jpg, l'exe lo mostra
# SUBITO al doppio click (prima ancora dell'estrazione dei file) e lo chiude
# quando la finestra del programma e' pronta (vedi main.py). L'immagine viene
# incorporata nell'exe: se la cambi, ricompila. Con -SenzaSplash si salta.
param([switch]$SenzaSplash)

Get-Process | Where-Object { $_.Path -like "*StampaTalloncini\dist\*" } | Select-Object Id, ProcessName
Stop-Process -Name "Talloncini_Chiusura" -Force -ErrorAction SilentlyContinue

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$nome = "Talloncini_Chiusura"
$exe = Join-Path $PSScriptRoot "dist\$nome.exe"

$argomenti = @(
    "--onefile",
    "--noconsole",
    "--clean",
    "--noconfirm",
    "--optimize", "2",
    "--name", $nome,
    "--icon", "favicon.ico",
    "--add-data", "favicon.ico;.",
    "--add-data", "manuale.json;.",
    "--add-data", "versione.txt;.",
    "--collect-data", "customtkinter",
    "--collect-submodules", "schede",
    "--hidden-import", "psycopg2.extras",
    "--exclude-module", "test",
    "--exclude-module", "tkinter.test",
    "--exclude-module", "unittest",
    "--exclude-module", "PIL.ImageQt",
    "--exclude-module", "pydoc_data",
    "--exclude-module", "lib2to3",
    "--exclude-module", "idlelib",
    "--exclude-module", "turtledemo",
    "--exclude-module", "ensurepip",
    "--exclude-module", "venv",
    "main.py"
)

$splash = Join-Path $PSScriptRoot "splash_screen.jpg"
if (-not $SenzaSplash) {
    if (Test-Path $splash) {
        $argomenti = @("--splash", "splash_screen.jpg") + $argomenti
        Write-Host "Splash screen: splash_screen.jpg" -ForegroundColor Cyan
    } else {
        Write-Host "splash_screen.jpg non trovato: l'exe partira' senza splash." -ForegroundColor Yellow
    }
}

python -m PyInstaller @argomenti
if ($LASTEXITCODE -ne 0) { throw "Build fallita: vedi l'output di PyInstaller qui sopra." }

$info = Get-Item $exe
Write-Host ("OK {0} ({1:N1} MB, {2})" -f $info.FullName, ($info.Length / 1MB), $info.LastWriteTime)