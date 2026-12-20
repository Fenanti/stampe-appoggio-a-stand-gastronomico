"""Intestazioni e chip colorate con lo sfondo delle tipologie di GSG."""
import pathlib

p = pathlib.Path("preordini_web.py")
t = p.read_text(encoding="utf-8")
if "coloreCat" in t:
    raise SystemExit("Colori gia' presenti: non tocco nulla.")

vecchio1 = """function disegnaCats() {
  $("#cats").innerHTML = CATS.map((c, i) =>
    '<button data-i="' + i + '">' + c + '</button>').join("");"""
nuovo1 = """function coloreCat(c) {
  const a = MENU.find(x => x.categoria === c);
  return (a && a.colore) || "";
}

function disegnaCats() {
  $("#cats").innerHTML = CATS.map((c, i) => {
    const col = coloreCat(c);
    return '<button data-i="' + i + '"' +
      (col ? ' style="background:' + col + ';border-color:' + col + '"' : '') +
      '>' + c + '</button>';
  }).join("");"""

vecchio2 = """    const i = CATS.indexOf(cat), aperta = APERTE.has(cat);
    html += '<div class="card" id="cat-' + i + '">' +
      '<button class="acc-head" data-c="' + i + '"><span>' + cat + '</span>' +"""
nuovo2 = """    const i = CATS.indexOf(cat), aperta = APERTE.has(cat);
    const col = coloreCat(cat);
    html += '<div class="card" id="cat-' + i + '">' +
      '<button class="acc-head" data-c="' + i + '"' +
      (col ? ' style="background:' + col + '"' : '') + '><span>' + cat + '</span>' +"""

for vecchio, nuovo in ((vecchio1, nuovo1), (vecchio2, nuovo2)):
    if vecchio not in t:
        raise SystemExit("Ancoraggio non trovato: preordini_web.py diverso dal previsto.")
    t = t.replace(vecchio, nuovo, 1)

compile(t, "preordini_web.py", "exec")
p.write_text(t, encoding="utf-8")
print("OK: categorie colorate come in GSG.")