
### Comandi di caricamento

Il repository remoto contiene già un `README.md` di inizializzazione, quindi lo storico locale va unito a quello remoto prima del push.

```powershell
cd C:\Users\Admin0\Documents\StampaTalloncini

git init
git branch -M main

git add .
git status --short

git commit -m "feat: Talloncini Daemon - stampa singola per pezzo, chiusura serata, ristampa e manuale integrato"

git remote add origin https://github.com/Fenanti/stampe-appoggio-a-stand-gastronomico.git
git fetch origin
git merge origin/main --allow-unrelated-histories -X ours -m "merge: allineo lo storico iniziale del repository"

git push -u origin main