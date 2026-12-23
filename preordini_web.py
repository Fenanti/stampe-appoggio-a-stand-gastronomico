"""Asset della pagina preordini: HTML/CSS/JS come costanti.

Tre schermate distinte, una per volta:
  menu       -> logo (se presente), dati del cliente, menu a tendina, riepilogo a fianco
  riepilogo  -> chi ordina + pietanze ordinate + totale, con conferma
  esito      -> codice da mostrare in cassa

La conferma chiama la stessa API di sempre (api/preordine). Il logo e' un file
logo.png nella cartella della pagina: se manca, il riquadro non compare.

Stanno in un modulo Python: PyInstaller li include senza --add-data.
"""

INDEX_HTML = """<!DOCTYPE html>
<html lang="it"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sagra - Pre-ordine</title>
<link rel="stylesheet" href="assets/stile.css">
</head><body data-sch="menu">
<div class="topbar">
  <span id="titolo">Ordini Sagra</span>
  <span class="sotto">Scegli i piatti, poi paga in cassa</span>
</div>

<div class="wrap" id="sch-menu">
  <aside class="col-side">
    <div class="card riepilogo">
      <div class="etichetta">Il tuo ordine</div>
      <div class="cliente" id="r-cliente">&mdash;</div>
      <div id="r-righe"></div>
      <div class="r-tot"><span>Totale</span><b id="r-tot">0,00 &euro;</b></div>
      <button class="btn pieno" id="btn-riepilogo">Vai al riepilogo &rarr;</button>
      <button class="btn link" id="btn-svuota">Svuota ordine</button>
    </div>
  </aside>

  <main class="col-main">
    <div class="card logo" id="card-logo" hidden><img id="logo" alt="Logo della sagra"></div>

    <div class="card form">
      <div class="etichetta">I tuoi dati</div>
      <div class="griglia">
        <label>Nome<input id="cliente" maxlength="40" placeholder="Nome e cognome"></label>
        <label>Tavolo<input id="tavolo" maxlength="10" placeholder="N&deg; o codice"></label>
        <label><span id="txt-coperti">Coperti</span>
          <input id="coperti" type="number" min="0" max="50" placeholder="Quanti?"></label>
      </div>
      <label class="nota">Note<textarea id="note" maxlength="200" rows="2"
        placeholder="Allergie, richieste particolari..."></textarea></label>
      <label class="ck"><input id="asporto" type="checkbox">
        <span id="txt-asporto">Per asporto</span></label>
      <p class="errore" id="errore-menu"></p>
    </div>

    <div id="cats" class="cats"></div>
    <div id="lista"></div>
  </main>
</div>

<div class="wrap uno" id="sch-riepilogo" hidden>
  <main class="col-main">
    <div class="card form">
      <div class="etichetta">Chi ordina</div>
      <div class="griglia tre">
        <div class="campo"><span class="k">Nome</span><b id="c-cliente">&mdash;</b></div>
        <div class="campo"><span class="k">Tavolo</span><b id="c-tavolo">&mdash;</b></div>
        <div class="campo"><span class="k">Coperti</span><b id="c-coperti">&mdash;</b></div>
      </div>
      <div class="extra" id="c-extra"></div>
    </div>

    <div class="card">
      <div class="etichetta dentro">Pietanze ordinate</div>
      <div id="p-righe"></div>
      <div class="p-tot"><span>Totale</span><span id="p-pezzi">0</span><b id="p-tot">0,00 &euro;</b></div>
    </div>
    <p class="errore" id="errore"></p>
  </main>
</div>

<div class="wrap uno" id="sch-esito" hidden>
  <main class="col-main">
    <div class="card esito">
      <div class="etichetta">Ordine pronto!</div>
      <p>Mostra questo codice in cassa.</p>
      <div class="codice" id="codice">-</div>
      <p class="tot-esito" id="esito-tot"></p>
    </div>
  </main>
</div>

<div class="barra">
  <div class="b-tot"><span>Totale</span><b id="b-tot">0,00 &euro;</b></div>
  <button class="btn ghost" id="btn-indietro" hidden>&larr; Modifica</button>
  <button class="btn pieno" id="btn-azione">Vai al riepilogo</button>
</div>
<script src="assets/app.js"></script>
</body></html>
"""

STILE_CSS = """*{box-sizing:border-box;margin:0;padding:0}
/* le schermate e il logo si nascondono con l'attributo hidden: senza questa
   regola il display delle card lo vincerebbe e resterebbero tutte visibili */
[hidden]{display:none !important}
body{background:#f4f5f7;color:#1f2937;font:15px/1.45 system-ui,"Segoe UI",sans-serif;
 -webkit-text-size-adjust:100%;padding-bottom:86px}
.topbar{background:#1f2937;color:#f4f5f7;padding:10px 16px;display:flex;gap:10px;
 align-items:baseline;flex-wrap:wrap}
.topbar #titolo{font-weight:700;font-size:16px}
.topbar .sotto{color:#9ca3af;font-size:12px}
.wrap{max-width:1180px;margin:0 auto;padding:14px 12px;display:grid;
 grid-template-columns:320px minmax(0,1fr);gap:14px;align-items:start}
.wrap.uno{grid-template-columns:minmax(0,1fr);max-width:820px}
.col-side{position:sticky;top:14px}
.card{background:#fff;border-radius:14px;box-shadow:0 1px 3px rgba(16,24,40,.08);
 margin-bottom:12px;overflow:hidden}
.card.form,.card.riepilogo,.card.esito{padding:14px 16px}
.etichetta{font:700 11px/1 inherit;letter-spacing:.08em;text-transform:uppercase;
 color:#6b7280;margin-bottom:10px}
.etichetta.dentro{padding:14px 16px 0;margin-bottom:8px}
.logo{display:flex;justify-content:center;padding:14px}
.logo img{max-height:150px;max-width:100%;object-fit:contain}
.griglia{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
label{display:block;font:600 11px/1.3 inherit;letter-spacing:.06em;
 text-transform:uppercase;color:#6b7280}
label.nota{margin-top:10px}
input,textarea{width:100%;margin-top:6px;border:1px solid #e5e7eb;border-radius:10px;
 padding:10px;font:15px/1.35 inherit;color:#1f2937;background:#fff;
 text-transform:none;letter-spacing:normal}
input:focus,textarea:focus{outline:2px solid #c7d2fe;border-color:#a5b4fc}
textarea{resize:vertical}
label.ck{display:flex;align-items:center;gap:10px;margin-top:12px;
 font:600 14px/1.3 inherit;text-transform:none;letter-spacing:normal;color:#1f2937}
label.ck input{width:20px;height:20px;margin:0;flex:none}
.prezzino{color:#f4511e;font-weight:700}
.errore{color:#dc2626;font-size:13px;min-height:18px;margin-top:8px}
.campo .k{display:block;font:600 11px/1 inherit;letter-spacing:.06em;
 text-transform:uppercase;color:#6b7280;margin-bottom:4px}
.campo b{font-size:15px}
.extra{margin-top:10px;font-size:13px;color:#6b7280}
.extra .riga-extra{display:flex;justify-content:space-between;gap:10px;padding:3px 0}
.cats{display:flex;gap:8px;overflow-x:auto;padding:2px 2px 10px}
.cats button{display:flex;align-items:center;gap:6px;border:1px solid #e5e7eb;
 background:#fff;color:#374151;border-radius:999px;padding:8px 14px;
 font:600 13px inherit;white-space:nowrap;cursor:pointer}
.cats button.on{background:#1f2937;color:#fff;border-color:#1f2937}
.cats .n{background:#3f51b5;color:#fff;border-radius:999px;min-width:18px;height:18px;
 font:700 11px/18px inherit;text-align:center;padding:0 5px}
.acc-head{width:100%;display:flex;align-items:center;gap:8px;background:none;border:none;
 padding:15px 16px;font:700 15px inherit;color:#1f2937;cursor:pointer;text-align:left}
.acc-head .nome{flex:1}
.acc-head .n{background:#3f51b5;color:#fff;border-radius:999px;min-width:20px;height:20px;
 font:700 11px/20px inherit;text-align:center;padding:0 6px}
.chev{color:#9ca3af;font-size:12px}
.acc-body{border-top:1px solid #f1f2f4}
.riga{display:flex;align-items:center;gap:10px;padding:12px 16px;
 border-bottom:1px solid #f1f2f4}
.riga:last-child{border-bottom:none}
.riga.sel{background:#eef1fb}
.info{flex:1;min-width:0}
.nome{font-weight:600;font-size:14px}
.prezzo{color:#f4511e;font-weight:700;font-size:13px;margin-top:2px}
.stepper{display:flex;align-items:center;gap:10px}
.stepper button{width:34px;height:34px;border-radius:50%;border:none;background:#e8eaf6;
 color:#3f51b5;font-size:18px;line-height:1;cursor:pointer}
.stepper button:active{transform:scale(.94)}
.stepper button:disabled{opacity:.45;cursor:default}
.stepper .q{min-width:20px;text-align:center;color:#6b7280;font-weight:700}
.vuoto{padding:22px 16px;text-align:center;color:#6b7280;font-size:14px}
.cliente{font-weight:700;font-size:15px;padding-bottom:8px;border-bottom:1px solid #f1f2f4;
 margin-bottom:8px;word-break:break-word}
.r-cat{font:700 10px/1 inherit;letter-spacing:.08em;text-transform:uppercase;
 color:#3f51b5;margin:10px 0 4px}
.r-riga{display:flex;align-items:baseline;gap:8px;font-size:13px;padding:3px 0}
.r-riga .n{flex:1;min-width:0}
.r-riga .q{color:#9ca3af;white-space:nowrap}
.r-riga .p{color:#f4511e;font-weight:700;white-space:nowrap}
.r-tot{display:flex;justify-content:space-between;align-items:baseline;
 border-top:1px solid #e5e7eb;margin-top:10px;padding-top:10px;font-weight:700}
.r-tot b{font-size:18px}
.p-cat{background:#e8eaf6;color:#3f51b5;font:700 11px/1 inherit;letter-spacing:.08em;
 text-transform:uppercase;padding:9px 16px}
.p-riga{display:flex;align-items:baseline;gap:10px;padding:11px 16px;
 border-bottom:1px solid #f1f2f4;font-size:14px}
.p-riga .n{flex:1;min-width:0}
.p-riga .q{color:#9ca3af;white-space:nowrap}
.p-riga .p{color:#f4511e;font-weight:700;white-space:nowrap}
.p-tot{display:flex;align-items:baseline;gap:12px;background:#1f2937;color:#fff;
 padding:14px 16px;font-weight:700}
.p-tot span:first-child{flex:1}
.p-tot span{color:#d1d5db}
.p-tot b{font-size:17px;color:#fff}
.btn{border:none;border-radius:10px;padding:13px 18px;font:700 14px inherit;cursor:pointer}
.btn.pieno{background:#f4511e;color:#fff;width:100%;margin-top:12px}
.btn.pieno:disabled{opacity:.55;cursor:default}
.btn.ghost{background:#eef0f3;color:#374151}
.btn.link{background:none;color:#dc2626;width:100%;margin-top:6px;padding:8px;
 font:600 13px inherit}
.esito{text-align:center}
.codice{font:800 32px/1 Consolas,monospace;color:#f4511e;background:#fff7ed;
 border:2px dashed #fdba74;border-radius:12px;padding:20px;margin:14px 0;letter-spacing:2px}
.tot-esito{font-weight:700;font-size:17px}
.barra{position:fixed;left:0;right:0;bottom:0;background:#fff;border-top:1px solid #e5e7eb;
 padding:10px 14px;display:flex;align-items:center;gap:10px;
 box-shadow:0 -2px 10px rgba(16,24,40,.06)}
.barra .b-tot{display:flex;flex-direction:column;font-size:11px;color:#6b7280}
.barra .b-tot b{font-size:18px;color:#1f2937}
.barra .btn{margin:0;width:auto}
.barra .btn.pieno{flex:1}
body[data-sch="esito"] .barra .b-tot{display:none}
@media (min-width:981px){
  body[data-sch="menu"] .barra{display:none}
}
@media (max-width:980px){
  .wrap{grid-template-columns:minmax(0,1fr);padding:12px 10px}
  .col-side{display:none}
  .griglia{grid-template-columns:minmax(0,1fr)}
  .griglia.tre{grid-template-columns:repeat(3,minmax(0,1fr))}
}
@media (max-width:420px){
  .btn{padding:12px 12px;font-size:13px}
  .codice{font-size:26px}
}
"""

APP_JS = """const $ = s => document.querySelector(s);
let MENU = [], CART = {}, CATS = [], APERTE = new Set();
let PREZZI = {coperto: 0, asporto: 0}, SCH = "menu";
const eur = n => (Math.round(n * 100) / 100).toFixed(2).replace(".", ",") + " \\u20ac";

/* ---------- stato persistente ---------- */
function salva() {
  localStorage.setItem("preordine", JSON.stringify({
    cart: CART,
    dati: {cliente: $("#cliente").value, tavolo: $("#tavolo").value,
           coperti: $("#coperti").value, note: $("#note").value,
           asporto: $("#asporto").checked}
  }));
}
function leggi() {
  try {
    const d = JSON.parse(localStorage.getItem("preordine")) || {};
    CART = d.cart || {};
    const t = d.dati || {};
    $("#cliente").value = t.cliente || "";
    $("#tavolo").value = t.tavolo || "";
    $("#coperti").value = t.coperti || "";
    $("#note").value = t.note || "";
    $("#asporto").checked = !!t.asporto;
  } catch (e) { CART = {}; }
}

/* ---------- logo: se il file non c'e', niente riquadro ---------- */
(function () {
  const prova = new Image();
  prova.onload = function () {
    $("#logo").src = "logo.png";
    $("#card-logo").hidden = false;
  };
  prova.src = "logo.png";
})();

/* ---------- menu ---------- */
async function caricaMenu() {
  try {
    const r = await fetch("api/menu");
    const d = await r.json();
    MENU = d.articoli || [];
    PREZZI = {coperto: d.coperto || 0, asporto: d.asporto || 0};
    CATS = [...new Set(MENU.map(a => a.categoria))];
    if (CATS.length) APERTE.add(CATS[0]);
    $("#txt-coperti").innerHTML = PREZZI.coperto > 0
      ? 'Coperti <span class="prezzino">&middot; ' + eur(PREZZI.coperto) + ' cad.</span>'
      : "Coperti";
    $("#txt-asporto").innerHTML = PREZZI.asporto > 0
      ? 'Per asporto <span class="prezzino">&middot; ' + eur(PREZZI.asporto) + ' a ordine</span>'
      : "Per asporto";
    disegnaCats(); disegnaMenu(); aggiorna();
  } catch (e) {
    $("#lista").innerHTML = '<div class="card vuoto">Errore connessione. Riprova.</div>';
  }
}

function pezziCategoria(cat) {
  return MENU.filter(a => a.categoria === cat)
             .reduce((s, a) => s + (CART[a.id] || 0), 0);
}

function disegnaCats() {
  $("#cats").innerHTML = CATS.map((c, i) => {
    const n = pezziCategoria(c);
    return '<button data-i="' + i + '" class="' + (APERTE.has(c) ? "on" : "") + '">' +
           c + (n ? '<span class="n">' + n + '</span>' : "") + '</button>';
  }).join("");
  $("#cats").querySelectorAll("button").forEach(b => b.onclick = () => {
    const cat = CATS[parseInt(b.dataset.i, 10)];
    APERTE.add(cat);
    disegnaCats(); disegnaMenu();
    const box = document.getElementById("cat-" + CATS.indexOf(cat));
    if (box) box.scrollIntoView({behavior: "smooth", block: "start"});
  });
}

function rigaArticolo(a) {
  const n = CART[a.id] || 0;
  return '<div class="riga' + (n ? " sel" : "") + '" id="riga-' + a.id + '">' +
    '<div class="info"><div class="nome">' + a.descrizione + '</div>' +
    '<div class="prezzo">' + eur(a.prezzo) + '</div></div>' +
    '<div class="stepper"><button data-m="' + a.id + '"' + (n ? "" : " disabled") +
    '>&#8722;</button><span class="q" id="q-' + a.id + '">' + n + '</span>' +
    '<button data-p="' + a.id + '">+</button></div></div>';
}

function collegaStepper(box) {
  box.querySelectorAll(".stepper button").forEach(b => b.onclick = () => {
    const id = b.dataset.p || b.dataset.m;
    const n = Math.max(0, (CART[id] || 0) + (b.dataset.p ? 1 : -1));
    if (n) { CART[id] = n; } else { delete CART[id]; }
    salva();
    const q = document.getElementById("q-" + id);
    if (q) q.textContent = n;
    const riga = document.getElementById("riga-" + id);
    if (riga) riga.classList.toggle("sel", n > 0);
    const meno = box.querySelector('[data-m="' + id + '"]');
    if (meno) meno.disabled = n === 0;
    aggiorna(); disegnaCats();
  });
}

function disegnaMenu() {
  if (!MENU.length) {
    $("#lista").innerHTML = '<div class="card vuoto">Il listino &egrave; vuoto.</div>';
    return;
  }
  let html = "";
  CATS.forEach((cat, i) => {
    const arts = MENU.filter(a => a.categoria === cat);
    if (!arts.length) return;
    const aperta = APERTE.has(cat), n = pezziCategoria(cat);
    html += '<div class="card" id="cat-' + i + '">' +
      '<button class="acc-head" data-c="' + i + '"><span class="nome">' + cat + '</span>' +
      (n ? '<span class="n">' + n + '</span>' : "") +
      '<span class="chev">' + (aperta ? "&#9650;" : "&#9660;") + '</span></button>';
    if (aperta) html += '<div class="acc-body">' + arts.map(rigaArticolo).join("") + '</div>';
    html += '</div>';
  });
  $("#lista").innerHTML = html;
  $("#lista").querySelectorAll(".acc-head").forEach(b => b.onclick = () => {
    const cat = CATS[parseInt(b.dataset.c, 10)];
    if (APERTE.has(cat)) { APERTE.delete(cat); } else { APERTE.add(cat); }
    disegnaCats(); disegnaMenu();
  });
  collegaStepper($("#lista"));
}

/* ---------- totali e riepiloghi ---------- */
function righe() {
  return MENU.filter(a => (CART[a.id] || 0) > 0).map(a => ({a: a, q: CART[a.id]}));
}
function gruppi(rs) {
  const m = new Map();
  rs.forEach(r => {
    if (!m.has(r.a.categoria)) m.set(r.a.categoria, []);
    m.get(r.a.categoria).push(r);
  });
  return m;
}
function coperti() { return parseInt($("#coperti").value || "0", 10) || 0; }
function totale() {
  let t = righe().reduce((s, r) => s + r.a.prezzo * r.q, 0);
  t += coperti() * PREZZI.coperto;
  if ($("#asporto").checked) t += PREZZI.asporto;
  return t;
}
function pezzi() { return righe().reduce((s, r) => s + r.q, 0); }

function disegnaRiepilogo() {
  const rs = righe();
  $("#r-cliente").textContent = $("#cliente").value.trim() || "\\u2014";
  if (!rs.length) {
    $("#r-righe").innerHTML = '<div class="vuoto">Il carrello &egrave; vuoto.</div>';
  } else {
    let html = "";
    gruppi(rs).forEach((v, cat) => {
      html += '<div class="r-cat">' + cat + '</div>';
      v.forEach(r => {
        html += '<div class="r-riga"><span class="n">' + r.a.descrizione + '</span>' +
                '<span class="q">&times;' + r.q + '</span>' +
                '<span class="p">' + eur(r.a.prezzo * r.q) + '</span></div>';
      });
    });
    if (coperti()) {
      html += '<div class="r-riga"><span class="n">Coperti</span><span class="q">&times;' +
              coperti() + '</span><span class="p">' + eur(coperti() * PREZZI.coperto) +
              '</span></div>';
    }
    if ($("#asporto").checked && PREZZI.asporto) {
      html += '<div class="r-riga"><span class="n">Asporto</span><span class="q"></span>' +
              '<span class="p">' + eur(PREZZI.asporto) + '</span></div>';
    }
    $("#r-righe").innerHTML = html;
  }
  $("#r-tot").textContent = eur(totale());
}

function disegnaPietanze() {
  const rs = righe();
  $("#c-cliente").textContent = $("#cliente").value.trim() || "\\u2014";
  $("#c-tavolo").textContent = $("#tavolo").value.trim() || "\\u2014";
  $("#c-coperti").textContent = coperti() || "\\u2014";
  let extra = "";
  if ($("#asporto").checked) {
    extra += '<div class="riga-extra"><span>Ordine per asporto</span><b>' +
             eur(PREZZI.asporto) + '</b></div>';
  }
  if ($("#note").value.trim()) {
    extra += '<div class="riga-extra"><span>Note</span><span>' +
             $("#note").value.trim() + '</span></div>';
  }
  $("#c-extra").innerHTML = extra;
  let html = "";
  gruppi(rs).forEach((v, cat) => {
    html += '<div class="p-cat">' + cat + '</div>';
    v.forEach(r => {
      html += '<div class="p-riga"><span class="n">' + r.a.descrizione + '</span>' +
              '<span class="q">&times; ' + r.q + '</span>' +
              '<span class="p">' + eur(r.a.prezzo * r.q) + '</span></div>';
    });
  });
  if (coperti()) {
    html += '<div class="p-cat">Servizio</div><div class="p-riga">' +
            '<span class="n">Coperti</span><span class="q">&times; ' + coperti() +
            '</span><span class="p">' + eur(coperti() * PREZZI.coperto) + '</span></div>';
  }
  if ($("#asporto").checked && PREZZI.asporto) {
    html += '<div class="p-riga"><span class="n">Asporto</span><span class="q"></span>' +
            '<span class="p">' + eur(PREZZI.asporto) + '</span></div>';
  }
  $("#p-righe").innerHTML = html || '<div class="vuoto">Nessuna pietanza.</div>';
  $("#p-pezzi").textContent = pezzi() + coperti();
  $("#p-tot").textContent = eur(totale());
}

function aggiorna() {
  $("#b-tot").textContent = eur(totale());
  disegnaRiepilogo();
  if (SCH === "riepilogo") disegnaPietanze();
}

/* ---------- navigazione: una schermata per volta ---------- */
function mostra(nome) {
  SCH = nome;
  document.body.dataset.sch = nome;
  ["menu", "riepilogo", "esito"].forEach(s => {
    $("#sch-" + s).hidden = (s !== nome);
  });
  const azione = $("#btn-azione"), indietro = $("#btn-indietro");
  indietro.hidden = (nome !== "riepilogo");
  if (nome === "menu") azione.textContent = "Vai al riepilogo";
  if (nome === "riepilogo") { azione.textContent = "SALVA E PAGA ALLA CASSA"; disegnaPietanze(); }
  if (nome === "esito") azione.textContent = "Nuovo ordine";
  window.scrollTo(0, 0);
  aggiorna();
}

function vaiRiepilogo() {
  $("#errore-menu").textContent = "";
  if (!$("#cliente").value.trim()) {
    $("#errore-menu").textContent = "Scrivi il nome di chi ordina.";
    $("#cliente").focus();
    return;
  }
  if (!righe().length) {
    $("#errore-menu").textContent = "Scegli almeno una pietanza.";
    return;
  }
  salva();
  mostra("riepilogo");
}

/* ---------- conferma: stessa API di sempre ---------- */
async function invia() {
  $("#errore").textContent = "";
  const rs = righe();
  if (!$("#cliente").value.trim()) { $("#errore").textContent = "Manca il nome."; return; }
  if (!rs.length) { $("#errore").textContent = "Il carrello è vuoto."; mostra("menu"); return; }
  $("#btn-azione").disabled = true;
  try {
    const r = await fetch("api/preordine", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        cliente: $("#cliente").value.trim(), tavolo: $("#tavolo").value.trim(),
        coperti: coperti(), note: $("#note").value.trim(),
        asporto: $("#asporto").checked,
        righe: rs.map(x => ({id: x.a.id, q: x.q}))
      })
    });
    const d = await r.json();
    if (!d.ok) { $("#errore").textContent = d.errore || "Salvataggio non riuscito."; return; }
    $("#codice").textContent = d.codice;
    $("#esito-tot").textContent = "Totale " + eur(d.totale);
    CART = {};
    $("#note").value = ""; $("#coperti").value = ""; $("#asporto").checked = false;
    salva(); disegnaMenu(); disegnaCats();
    mostra("esito");
  } catch (e) {
    $("#errore").textContent = "Connessione persa: riprova.";
  } finally {
    $("#btn-azione").disabled = false;
  }
}

/* ---------- eventi ---------- */
$("#btn-riepilogo").onclick = vaiRiepilogo;
$("#btn-svuota").onclick = () => {
  if (!righe().length) return;
  if (!confirm("Svuotare l'ordine?")) return;
  CART = {}; salva(); disegnaMenu(); disegnaCats(); aggiorna();
};
$("#btn-indietro").onclick = () => mostra("menu");
$("#btn-azione").onclick = () => {
  if (SCH === "menu") vaiRiepilogo();
  else if (SCH === "riepilogo") invia();
  else { $("#cliente").value = ""; $("#tavolo").value = ""; salva(); mostra("menu"); }
};
["cliente", "tavolo", "coperti", "note"].forEach(id => {
  $("#" + id).addEventListener("input", () => { salva(); aggiorna(); });
});
$("#asporto").addEventListener("change", () => { salva(); aggiorna(); });

leggi();
caricaMenu();
mostra("menu");
"""