"""Asset della pagina preordini: HTML/CSS/JS come costanti.

Stile chiaro con menu a tendina (accordion) per categoria, come la pagina di
riferimento: chip in alto, sezioni collassabili, prezzo arancione, stepper -/+.
Stanno in un modulo Python: PyInstaller li include senza --add-data.
"""

INDEX_HTML = """<!DOCTYPE html>
<html lang="it"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sagra - Pre-ordine</title>
<link rel="stylesheet" href="assets/stile.css">
</head><body>
<header>
  <h1>Ordini Sagra</h1>
  <p>Scegli i piatti, poi paga in cassa</p>
</header>
<main>
  <section id="scr-menu" class="scr attiva">
    <input id="cerca" type="search" placeholder="Cerca un piatto...">
    <div id="cats" class="cats"></div>
    <div id="lista"></div>
  </section>
  <section id="scr-carrello" class="scr">
    <h2>Riepilogo carrello</h2>
    <div id="righe" class="card"></div>
  </section>
  <section id="scr-dati" class="scr">
    <h2>I tuoi dati</h2>
    <div class="card form">
      <label>Nome<input id="cliente" maxlength="40" placeholder="Nome e cognome"></label>
      <label>Tavolo<input id="tavolo" maxlength="10" placeholder="es. 12"></label>
      <label><span id="txt-coperti">Coperti</span>
        <input id="coperti" type="number" min="0" max="50" value="0"></label>
      <label>Note<textarea id="note" maxlength="200" rows="3"
        placeholder="Allergie, richieste particolari..."></textarea></label>
      <label class="ck"><input id="asporto" type="checkbox">
        <span id="txt-asporto">Per asporto</span></label>
    </div>
    <p id="errore" class="errore"></p>
  </section>
  <section id="scr-esito" class="scr">
    <div class="card esito">
      <h2>Ordine pronto!</h2>
      <p>Mostra questo codice in cassa.</p>
      <div id="codice" class="codice">-</div>
      <p id="esito-tot" class="tot-esito"></p>
    </div>
  </section>
</main>
<footer>
  <div class="tot">Totale<b id="totale">0,00 &euro;</b></div>
  <div class="azioni">
    <button id="btn2" class="btn sec" hidden>Indietro</button>
    <button id="btn1" class="btn">Riepilogo</button>
  </div>
</footer>
<script src="assets/app.js"></script>
</body></html>
"""

STILE_CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{background:#f4f5f7;color:#1f2937;font:15px/1.45 system-ui,"Segoe UI",sans-serif;
 padding-bottom:92px;-webkit-text-size-adjust:100%}
header{padding:14px 16px 4px;max-width:720px;margin:0 auto}
header h1{font-size:20px;font-weight:700}
header p{color:#6b7280;font-size:12px;margin-top:2px}
main{padding:0 12px;max-width:720px;margin:0 auto}
.scr{display:none}.scr.attiva{display:block}
h2{font-size:16px;margin:10px 2px}
.card{background:#fff;border-radius:14px;box-shadow:0 1px 3px rgba(16,24,40,.08);
 margin-bottom:10px;overflow:hidden}
#cerca{width:100%;border:1px solid #e5e7eb;background:#fff;border-radius:999px;
 padding:11px 16px;font:inherit;margin:8px 0 0}
#cerca:focus{outline:2px solid #c7d2fe}
.cats{position:sticky;top:0;z-index:5;background:#f4f5f7;display:flex;gap:8px;
 overflow-x:auto;padding:10px 2px}
.cats button{border:1px solid #e5e7eb;background:#fff;color:#374151;border-radius:999px;
 padding:8px 14px;font:600 13px inherit;white-space:nowrap;cursor:pointer}
.cats button.on{background:#1f2937;color:#fff;border-color:#1f2937}
.acc-head{width:100%;display:flex;align-items:center;justify-content:space-between;
 background:none;border:none;padding:16px;font:700 15px inherit;color:#1f2937;
 cursor:pointer;text-align:left}
.chev{color:#9ca3af;font-size:12px}
.acc-body{border-top:1px solid #f1f2f4}
.riga{display:flex;align-items:center;gap:10px;padding:12px 16px;
 border-bottom:1px solid #f1f2f4}
.riga:last-child{border-bottom:none}
.info{flex:1;min-width:0}
.nome{font-weight:600;font-size:14px}
.prezzo{color:#f4511e;font-weight:700;font-size:13px;margin-top:2px}
.stepper{display:flex;align-items:center;gap:10px}
.stepper button{width:34px;height:34px;border-radius:50%;border:none;background:#e8eaf6;
 color:#3f51b5;font-size:18px;line-height:1;cursor:pointer}
.stepper button:active{transform:scale(.94)}
.stepper .q{min-width:18px;text-align:center;color:#9ca3af;font-weight:600}
.vuoto{padding:24px;text-align:center;color:#6b7280}
.form{padding:14px 16px}
label{display:block;margin-bottom:12px;font-size:13px;color:#6b7280;font-weight:600}
input,textarea{width:100%;border:1px solid #e5e7eb;border-radius:10px;padding:10px;
 font:inherit;color:#1f2937;margin-top:5px;background:#fff}
input:focus,textarea:focus{outline:2px solid #c7d2fe;border-color:#a5b4fc}
label.ck{display:flex;align-items:center;gap:10px;color:#1f2937;margin-bottom:0}
label.ck input{width:20px;height:20px;margin:0}
.errore{color:#dc2626;font-size:13px;min-height:20px;padding:0 4px 8px}
.esito{padding:22px 16px;text-align:center}
.codice{font:800 32px/1 Consolas,monospace;color:#f4511e;background:#fff7ed;
 border:2px dashed #fdba74;border-radius:12px;padding:20px;margin:14px 0;letter-spacing:2px}
.tot-esito{color:#1f2937;font-weight:700;font-size:17px}
footer{position:fixed;left:0;right:0;bottom:0;background:#fff;border-top:1px solid #e5e7eb;
 padding:10px 14px;display:flex;align-items:center;gap:12px;
 box-shadow:0 -2px 10px rgba(16,24,40,.06)}
footer .tot{font-size:12px;color:#6b7280;display:flex;flex-direction:column}
footer .tot b{color:#1f2937;font-size:18px}
.azioni{margin-left:auto;display:flex;gap:8px}
.btn{border:none;border-radius:10px;padding:13px 18px;font:700 14px inherit;
 cursor:pointer;background:#f4511e;color:#fff}
.btn.sec{background:#eef0f3;color:#374151}
.btn:disabled{opacity:.5}
@media(max-width:420px){.btn{padding:12px 12px;font-size:13px}}
"""

APP_JS = """const $ = s => document.querySelector(s);
let MENU = [], CART = {}, CATS = [], APERTE = new Set(), SCH = "menu";
let PREZZI = {coperto: 0, asporto: 0};
const eur = n => (Math.round(n * 100) / 100).toFixed(2).replace(".", ",") + " \\u20ac";

function salva() { localStorage.setItem("carrello", JSON.stringify(CART)); }
function leggi() { try { CART = JSON.parse(localStorage.getItem("carrello")) || {}; } catch (e) { CART = {}; } }

async function caricaMenu() {
  try {
    const r = await fetch("api/menu");
    const d = await r.json();
    MENU = d.articoli || [];
    PREZZI = {coperto: d.coperto || 0, asporto: d.asporto || 0};
    CATS = [...new Set(MENU.map(a => a.categoria))];
    if (CATS.length) APERTE.add(CATS[0]);
    $("#txt-coperti").textContent = PREZZI.coperto > 0
      ? "Coperti \\u00b7 " + eur(PREZZI.coperto) + " cad." : "Coperti";
    $("#txt-asporto").textContent = PREZZI.asporto > 0
      ? "Per asporto \\u00b7 " + eur(PREZZI.asporto) + " a ordine" : "Per asporto";
    disegnaCats(); disegnaMenu(); aggiorna();
  } catch (e) {
    $("#lista").innerHTML = '<div class="card vuoto">Errore connessione. Riprova.</div>';
  }
}

function disegnaCats() {
  $("#cats").innerHTML = CATS.map((c, i) =>
    '<button data-i="' + i + '">' + c + '</button>').join("");
  $("#cats").querySelectorAll("button").forEach(b => b.onclick = () => {
    const i = parseInt(b.dataset.i, 10);
    APERTE = new Set([CATS[i]]);
    disegnaCats(); disegnaMenu();
    const box = document.getElementById("cat-" + i);
    if (box) box.scrollIntoView({behavior: "smooth", block: "start"});
  });
}

function rigaArticolo(a) {
  const n = CART[a.id] || 0;
  return '<div class="riga"><div class="info"><div class="nome">' + a.descrizione +
    '</div><div class="prezzo">' + eur(a.prezzo) + '</div></div>' +
    '<div class="stepper"><button data-m="' + a.id + '">&#8722;</button>' +
    '<span class="q" id="q-' + a.id + '">' + n + '</span>' +
    '<button data-p="' + a.id + '">+</button></div></div>';
}

function collegaStepper(box, ridisegna) {
  box.querySelectorAll(".stepper button").forEach(b => b.onclick = () => {
    const id = b.dataset.p || b.dataset.m;
    const n = Math.max(0, (CART[id] || 0) + (b.dataset.p ? 1 : -1));
    if (n) { CART[id] = n; } else { delete CART[id]; }
    salva(); aggiorna();
    const span = document.getElementById("q-" + id);
    if (span) span.textContent = n;
    if (ridisegna) ridisegna();
  });
}

function disegnaMenu() {
  const q = $("#cerca").value.trim().toLowerCase();
  const voci = MENU.filter(a => !q || a.descrizione.toLowerCase().includes(q));
  if (!voci.length) {
    $("#lista").innerHTML = '<div class="card vuoto">Nessun articolo trovato.</div>';
    return;
  }
  const gruppi = new Map();
  voci.forEach(a => {
    if (!gruppi.has(a.categoria)) gruppi.set(a.categoria, []);
    gruppi.get(a.categoria).push(a);
  });
  if (q) APERTE = new Set(gruppi.keys());
  let html = "";
  for (const [cat, arts] of gruppi) {
    const i = CATS.indexOf(cat), aperta = APERTE.has(cat);
    html += '<div class="card" id="cat-' + i + '">' +
      '<button class="acc-head" data-c="' + i + '"><span>' + cat + '</span>' +
      '<span class="chev">' + (aperta ? "&#9650;" : "&#9660;") + '</span></button>';
    if (aperta) html += '<div class="acc-body">' + arts.map(rigaArticolo).join("") + '</div>';
    html += '</div>';
  }
  $("#lista").innerHTML = html;
  $("#lista").querySelectorAll(".acc-head").forEach(b => b.onclick = () => {
    const cat = CATS[parseInt(b.dataset.c, 10)];
    if (APERTE.has(cat)) { APERTE.delete(cat); } else { APERTE.add(cat); }
    disegnaMenu();
  });
  collegaStepper($("#lista"));
}

function righe() {
  return Object.keys(CART).filter(id => CART[id] > 0).map(id => {
    const a = MENU.find(x => String(x.id) === String(id));
    return a ? {a: a, q: CART[id]} : null;
  }).filter(Boolean);
}

function totale() {
  let t = righe().reduce((s, r) => s + r.a.prezzo * r.q, 0);
  t += (parseInt($("#coperti").value || "0", 10) || 0) * PREZZI.coperto;
  if ($("#asporto").checked) t += PREZZI.asporto;
  return t;
}

function disegnaCarrello() {
  const rs = righe();
  if (!rs.length) { $("#righe").innerHTML = '<div class="vuoto">Il carrello e vuoto.</div>'; return; }
  $("#righe").innerHTML = rs.map(r => rigaArticolo(r.a)).join("");
  collegaStepper($("#righe"), disegnaCarrello);
}

function mostra(nome) {
  SCH = nome;
  document.querySelectorAll(".scr").forEach(s => s.classList.remove("attiva"));
  $("#scr-" + nome).classList.add("attiva");
  const b1 = $("#btn1"), b2 = $("#btn2");
  b2.hidden = (nome === "menu" || nome === "esito");
  if (nome === "menu") b1.textContent = "Riepilogo";
  if (nome === "carrello") { b1.textContent = "Avanti"; b2.textContent = "Menu"; disegnaCarrello(); }
  if (nome === "dati") { b1.textContent = "SALVA E PAGA ALLA CASSA"; b2.textContent = "Carrello"; }
  if (nome === "esito") b1.textContent = "Nuovo ordine";
  window.scrollTo(0, 0);
  aggiorna();
}

function aggiorna() { $("#totale").textContent = eur(totale()); }

async function invia() {
  const cliente = $("#cliente").value.trim(), rs = righe();
  $("#errore").textContent = "";
  if (!cliente) { $("#errore").textContent = "Scrivi il nome del cliente."; return; }
  if (!rs.length) { $("#errore").textContent = "Il carrello e vuoto."; mostra("carrello"); return; }
  $("#btn1").disabled = true;
  try {
    const r = await fetch("api/preordine", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        cliente: cliente, tavolo: $("#tavolo").value.trim(),
        coperti: parseInt($("#coperti").value || "0", 10) || 0,
        note: $("#note").value.trim(), asporto: $("#asporto").checked,
        righe: rs.map(x => ({id: x.a.id, q: x.q}))
      })
    });
    const d = await r.json();
    if (!d.ok) { $("#errore").textContent = d.errore || "Salvataggio non riuscito."; return; }
    $("#codice").textContent = d.codice;
    $("#esito-tot").textContent = "Totale " + eur(d.totale);
    CART = {}; salva(); mostra("esito");
  } catch (e) {
    $("#errore").textContent = "Connessione persa: riprova.";
  } finally { $("#btn1").disabled = false; }
}

$("#btn1").onclick = () => {
  if (SCH === "menu") { if (righe().length) mostra("carrello"); }
  else if (SCH === "carrello") { if (righe().length) mostra("dati"); }
  else if (SCH === "dati") { invia(); }
  else {
    $("#cliente").value = ""; $("#note").value = ""; $("#coperti").value = 0;
    $("#asporto").checked = false; mostra("menu");
  }
};
$("#btn2").onclick = () => mostra(SCH === "carrello" ? "menu" : "carrello");
$("#cerca").oninput = disegnaMenu;
$("#coperti").oninput = aggiorna;
$("#asporto").onchange = aggiorna;
leggi(); caricaMenu(); mostra("menu");
"""