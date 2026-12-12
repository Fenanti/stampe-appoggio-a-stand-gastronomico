cd C:\Users\Admin0\Documents\StampaTalloncini
# 2. ricompila con la modifica dell'a capo
powershell -ExecutionPolicy Bypass -File build.ps1

# 3. verifica che il binario sia nuovo
Get-Item dist\Talloncini_Chiusura.exe | Select-Object Name, Length, LastWriteTime

# 4. commit e push dei sorgenti (il tag v2.32 NON si muove)
git add -A
git commit -m "v2.32: a capo nella nota omaggi del pannello Chiusura"
git push origin main

# 5. sostituisci l'asset sulla release ESISTENTE
gh release upload v2.32 dist\Talloncini_Chiusura.exe --clobber

# 6. conferma
gh release view v2.32 --json assets --jq ".assets[] | {name, size, updatedAt}"