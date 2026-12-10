cd C:\Users\Admin0\Documents\StampaTalloncini

@'
## Novita' v2.29

- Asporto riconciliato con il gestionale: i conteggi leggono la bandiera dell'ordine (colonna esportazione), gli importi la colonna totale_asporto.
- Gli asporti in omaggio non spariscono piu': compaiono nella sezione OMAGGI con la riga ASPORTO (quantita' x prezzo, importo 0.00 perche' gratuiti).
- Il totale asporto dello scontrino (paganti + omaggio) coincide ora con il "Totale Asporto" di Gestione Stand Gastronomico.
- Nel pannello a schermo, accanto agli ordini omaggio esclusi, compare la nota "di cui N da asporto, gratuiti".
'@ | Out-File -Encoding utf8 NOTE_RELEASE_v2.35.md

git add -A
git commit -m "v2.29: asporto contato sulla bandiera del gestionale; asporti omaggio visibili nella sezione omaggi"
git push origin main

gh release create v2.29 dist\Talloncini_Chiusura.exe --target main --title "Talloncini Chiusura 2.35" --notes-file NOTE_RELEASE_v2.35.md --latest
Remove-Item NOTE_RELEASE_v2.29.md