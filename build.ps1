#Requires -Version 5.1
<#
    Build del Talloncini Daemon.
    1. valida la sintassi di tutti i moduli (un modulo rotto non deve mai
       diventare un exe che crasha all'avvio con ModuleNotFoundError)
    2. chiude l'eventuale istanza in esecuzione
    3. attende lo sblocco del file e compila
    4. verifica che l'exe contenga i moduli del progetto

    Uso:  powershell -ExecutionPolicy Bypass -File build.ps1
#>
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$nome = "Talloncini_Chiusura"
$exe = Join-Path $PSScriptRoot "dist\$nome.exe"
$python = Join-Path $PSScriptRoot "venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    throw "Interpreter del venv non trovato: $python"
}

# 1. validazione sintattica e delle importazioni reciproche
$moduli = @(
    "main.py", "gui.py", "worker.py", "ristampa.py", "chiusura.py",
    "stampante.py", "database.py", "configurazione.py", "logger.py",
    "percorsi.py", "tema.py", "wiki.py"
)
$mancanti = $moduli | Where-Object { -not (Test-Path $_) }
if ($mancanti) { throw "Moduli mancanti: $($mancanti -join ', ')" }

Write-Host "Valido la sintassi..." -ForegroundColor Cyan
& $python -m py_compile @moduli
if ($LASTEXITCODE -ne 0) { throw "Sintassi non valida: correggi prima di compilare." }

Write-Host "Valido le importazioni..." -ForegroundColor Cyan
& $python -c "import main, gui, worker, ristampa, chiusura, stampante, database, configurazione, logger, percorsi, tema, wiki; print('IMPORT OK')"
if ($LASTEXITCODE -ne 0) { throw "Importazione fallita: correggi prima di compilare." }

# 2. chiudi l'istanza in esecuzione, con uscita pulita prima di forzare
Get-Process -Name $nome -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Host "Chiudo $nome (PID $($_.Id))..." -ForegroundColor Yellow
    $_.CloseMainWindow() | Out-Null
    if (-not $_.WaitForExit(3000)) {
        $_.Kill()
        $_.WaitForExit(3000) | Out-Null
    }
}

# 3. attendi che il file sia davvero rimuovibile
if (Test-Path $exe) {
    $rimosso = $false
    for ($i = 0; $i -lt 20; $i++) {
        try {
            Remove-Item $exe -Force
            $rimosso = $true
            break
        }
        catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $rimosso) {
        throw ("$exe resta bloccato. Chiudi l'applicazione e, se persiste, " +
               "escludi la cartella dist dalla scansione in tempo reale dell'antivirus.")
    }
}

Write-Host "Compilo $nome..." -ForegroundColor Cyan
& $python -m PyInstaller `
    --onefile --noconsole --clean --noconfirm `
    --name $nome `
    --icon favicon.ico `
    --add-data "favicon.ico;." `
    --collect-all customtkinter `
    --hidden-import psycopg2.extras `
    --hidden-import stampante `
    --hidden-import chiusura `
    --hidden-import ristampa `
    --hidden-import worker `
    --hidden-import wiki `
    --hidden-import tema `
    main.py

if ($LASTEXITCODE -ne 0) {
    throw "Build fallita (exit code $LASTEXITCODE). Leggi il log qui sopra."
}

# 4. verifica che i moduli del progetto siano finiti nel pacchetto
$warn = Join-Path $PSScriptRoot "build\$nome\warn-$nome.txt"
if (Test-Path $warn) {
    $persi = Select-String -Path $warn -Pattern "missing module named (stampante|chiusura|gui|worker|ristampa|wiki|tema|database|configurazione|logger|percorsi)\b"
    if ($persi) {
        $persi | ForEach-Object { Write-Host $_.Line -ForegroundColor Red }
        throw "Moduli del progetto non risolti da PyInstaller: exe incompleto."
    }
}

$esito = Get-Item $exe
Write-Host ("OK  {0}  ({1:N1} MB, {2})" -f `
        $esito.FullName, ($esito.Length / 1MB), $esito.LastWriteTime) -ForegroundColor Green