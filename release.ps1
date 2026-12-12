# --- CONFIGURAZIONE ---
$version = "2.32"
$tagName = "v$version"
$releaseNotesFile = "NOTE_RELEASE_$tagName.md"
$exePath = "dist\Talloncini_Chiusura.exe"
$commitMsg = "v$version: fix bug sezione Omaggio (Asporto/Coperto)"

Write-Host "🚀 Avvio procedura di rilascio per $tagName..." -ForegroundColor Cyan

# --- 1. BUILD ---
Write-Host "`n[1/4] Esecuzione build..." -ForegroundColor Yellow
# Eseguiamo la build. Se il tuo ambiente richiede il bypass, decommenta la riga sotto e commenta .\build.ps1
# powershell -ExecutionPolicy Bypass -File .\build.ps1
.\build.ps1

if ($LASTEXITCODE -ne 0) {
    Write-Error "❌ Build fallita. Rilascio annullato."
    exit 1
}

if (-not (Test-Path $exePath)) {
    Write-Error "❌ File $exePath non trovato. La build potrebbe aver fallito silenziosamente."
    exit 1
}
Write-Host "✅ Build completata con successo." -ForegroundColor Green

# --- 2. NOTE DI RILASCIO ---
Write-Host "`n[2/4] Generazione note di rilascio..." -ForegroundColor Yellow
# Uso il here-string per mantenere la formattazione
$notes = @"
## Novità $tagName

- Correzione bug su sezione Omaggio 
	- Asporto 
	- Coppto 
"@
$notes | Out-File -FilePath $releaseNotesFile -Encoding utf8

# --- 3. GIT COMMIT & PUSH ---
Write-Host "`n[3/4] Commit e Push su GitHub..." -ForegroundColor Yellow
git add -A

# Controlliamo se ci sono effettivamente modifiche da committare
$status = git status --porcelain
if ($status) {
    git commit -m $commitMsg
    git push origin main
    Write-Host "✅ Codice inviato su 'main'." -ForegroundColor Green
} else {
    Write-Host "⚠️ Nessuna modifica locale da committare. Procedo comunque con la release." -ForegroundColor DarkYellow
}

# --- 4. GITHUB RELEASE ---
Write-Host "`n[4/4] Creazione Release su GitHub..." -ForegroundColor Yellow
gh release create $tagName $exePath --target main --title "Talloncini Chiusura $version" --notes-file $releaseNotesFile --latest

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n🎉 Rilascio $tagName completato con successo!" -ForegroundColor Green
} else {
    Write-Error "❌ Errore durante la creazione della release su GitHub."
    exit 1
}

# --- PULIZIA ---
Remove-Item $releaseNotesFile -ErrorAction SilentlyContinue
Write-Host "🧹 File temporanei rimossi. Buon lavoro!" -ForegroundColor Cyan