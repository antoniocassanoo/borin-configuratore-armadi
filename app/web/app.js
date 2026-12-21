/* BORIN Configuratore armadi · app (senza Photoshop).
   Stessa scheda d'ordine del pannello 1.1: tipo, colore, scelte con il dettaglio, nome automatico, cartella e formati.
   Parla con server.py: /api/catalogo, /api/impostazioni, /api/crea, /api/lavoro, /api/ferma, /api/cartella, /api/apri. */
(function () {
  "use strict";
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // ------------------------------------------------------------------ intro col logo
  (function intro() {
    const el = $("#intro");
    if (!el) return;
    if (/senza-intro/.test(location.search) || document.hidden) { el.remove(); return; }
    const via = () => { if (el.isConnected) el.remove(); };
    el.addEventListener("animationend", e => { if (e.target === el) via(); });
    const salta = () => el.classList.add("salta");
    el.addEventListener("click", salta);
    window.addEventListener("keydown", salta, { once: true });
    setTimeout(via, 3200);
  })();

  // ------------------------------------------------------------------ errori in vista
  function mostraErrore(t) {
    const box = $("#erroreJS");
    $("span", box).textContent = t;
    box.hidden = false;
  }
  $("#erroreJS button").addEventListener("click", () => { $("#erroreJS").hidden = true; });
  window.addEventListener("error", e => mostraErrore("Errore nella pagina: " + e.message));

  async function api(via, dati) {
    const r = await fetch("/api/" + via, dati === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(dati) });
    const j = await r.json().catch(() => ({ ok: false, errore: "Risposta non valida (" + r.status + ")" }));
    if (!j.ok) throw new Error(j.errore || "Errore del motore");
    return j.dati;
  }

  // ------------------------------------------------------------------ stato
  const S = {
    cat: null, tipo: "doppio", colore: "bianco", scelte: {}, contenuti: {}, nomeManuale: null,
    uscita: "", formati: { jpg: true, png: true, webp: true }, struttura: "FORMATO", tema: "scuro", inCorso: false
  };
  let salvaTimer = null;
  function salva() {
    clearTimeout(salvaTimer);
    salvaTimer = setTimeout(() => api("impostazioni", { tipo: S.tipo, colore: S.colore, scelte: S.scelte, contenuti: S.contenuti,
      uscita: S.uscita, formati: S.formati, struttura: S.struttura, tema: S.tema }).catch(e => mostraErrore("Impostazioni non salvate: " + e.message)), 300);
  }

  // ------------------------------------------------------------------ catalogo: tipi, gruppi, opzioni dai PSD estratti
  const sigla = s => String(s).trim().toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  const MINUSCOLE = new Set(["a", "e", "di", "da", "con", "per", "in", "su", "il", "la", "le", "lo", "gli", "i", "del", "della"]);
  const pulito = s => String(s).trim().replace(/\s+/g, " ");
  const titolo = s => pulito(s).split(" ").map((w, i) => i && MINUSCOLE.has(w.toLowerCase()) ? w.toLowerCase() : w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
  const nomeSicuro = s => { let n = String(s).replace(/[<>:"\/\\|?*\x00-\x1f]/g, "_").replace(/\s+/g, " ").replace(/[. ]+$/, "").trim(); return n || "Armadio"; };

  function foglie(lista, out) {
    for (const f of lista) { if (f.gruppo) foglie(f.figli, out); else out.push(f); }
    return out;
  }
  // Dalla struttura del server: gruppi EXTRA con id (la sigla del nome: «serratura», «base», «scomparti-inferiori»).
  function prepara(tipo, st) {
    st.tipo = tipo;
    st.extra = st.gruppi.filter(g => g.tipo === "extra").map(g => ({
      id: sigla(g.nome), nome: g.nome, nomePSD: g.nomePSD, n: g.n, proposta: g.proposta,
      opzioni: g.opzioni.map(o => ({ nome: o.nome, nodo: o, haContenuto: !!o.gruppo && foglie(o.figli, []).some(f => /^Contenuto/.test(f.nome.trim())) }))
        .sort((a, b) => a.nome.localeCompare(b.nome, "it", { numeric: true }))
    })).sort((a, b) => a.n - b.n);
    st.haColore = st.gruppi.some(g => g.tipo === "colore");
    return st;
  }
  const tipoAttivo = () => S.cat.tipi.find(t => t.id === S.tipo) || S.cat.tipi[0];
  const strutturaDi = t => S.cat.strutture[t.id];
  const coloreScelto = () => S.cat.colori.find(c => c.id === S.colore) || S.cat.colori[0];
  const nomeColore = c => c.nome + (c.codice ? " " + c.codice.split(" · ")[0] : "");

  function sceltaDi(t) {
    const st = strutturaDi(t);
    const sc = S.scelte[t.id] || (S.scelte[t.id] = {});
    for (const g of st.extra) if (!g.opzioni.some(o => o.nome === sc[g.id])) sc[g.id] = g.proposta || g.opzioni[0].nome;
    const c = coloreScelto();
    return { opzioni: Object.assign({}, sc), contenuto: S.contenuti[t.id] !== false, colore: c && c.hex ? c : null };
  }
  function perIlMotore(t, sc) {                    // le scelte con i nomi dei gruppi del PSD
    const st = strutturaDi(t), opz = {};
    for (const g of st.extra) opz[g.nomePSD] = sc.opzioni[g.id];
    return { opzioni: opz, contenuto: sc.contenuto, colore: sc.colore ? sc.colore.hex : null };
  }
  function nomeAutomatico(t, sc) {
    const R = S.cat.regole, st = strutturaDi(t);
    const ordine = R.ordineNelNome || [], pos = g => { const i = ordine.indexOf(g.id); return i < 0 ? 100 + g.n : i; };
    const bianco = (S.cat.colori.find(c => !c.hex) || {}).nomeFile || R.colore || "Bianco";
    const parti = [t.nomeFile, sc.colore && st.haColore ? sc.colore.nomeFile : bianco];
    for (const g of st.extra.slice().sort((a, b) => pos(a) - pos(b))) {
      const o = g.opzioni.find(x => x.nome === sc.opzioni[g.id]);
      if (!o) continue;
      parti.push(((R.prefissi || {})[g.id] || "") + ((R.nomiNelFile || {})[sigla(o.nome)] || titolo(o.nome)));
      if (o.haContenuto && !sc.contenuto) parti.push(R.vuoto || "Vuoto");
    }
    return nomeSicuro(parti.join(" - "));
  }

  // ------------------------------------------------------------------ anteprima: i pezzi del PSD impilati
  function pezziVisibili(st, sc) {
    const out = [];
    const regola = f => { const n = f.nome.trim(); return n.startsWith("Scomparto") ? true : n.startsWith("Contenuto") ? sc.contenuto : f.visibile; };
    const giu = (lista, r) => { for (const f of lista) { if (!(r ? r(f) : f.visibile)) continue; if (f.gruppo) giu(f.figli, r); else out.push(f); } };
    for (const g of st.gruppi) {
      if (g.tipo === "extra") {
        const id = sigla(g.nome), o = g.opzioni.find(x => x.nome === sc.opzioni[id]);
        if (!o) continue;
        if (o.gruppo) giu(o.figli, regola); else out.push(o);
      } else if (g.tipo === "colore") {
        if (sc.colore) giu(g.figli);
      } else if (g.visibile) giu(g.figli);
    }
    return out;
  }
  function pareti(st) { return new Set(st.gruppi.filter(g => g.tipo === "colore").flatMap(g => foglie(g.figli, []))); }
  function creaPila(el, st) {
    el.innerHTML = "";
    el._st = st;
    const P = pareti(st);
    for (const f of foglie([].concat(...st.gruppi.map(g => g.tipo === "extra" ? g.opzioni : g.figli)), [])) {
      // Pareti da colorare: il colore con la forma del pezzo (maschera). Il filtro SVG di prima, nella vista grande,
      // in Edge riempiva tutto il rettangolo del pezzo.
      const src = "/dati/" + st.tipo + "/" + encodeURIComponent(f.file), tinta = P.has(f);
      const img = document.createElement(tinta ? "div" : "img");
      if (tinta) { img.className = "tinta"; img.style.webkitMaskImage = img.style.maskImage = `url("${src}")`; }
      else { img.src = src; img.alt = ""; img.draggable = false; }
      img.style.left = (f.x / st.larghezza * 100) + "%"; img.style.top = (f.y / st.altezza * 100) + "%";
      img.style.width = (f.w / st.larghezza * 100) + "%"; img.style.height = (f.h / st.altezza * 100) + "%";
      if (f.metodo === "multiply") img.style.mixBlendMode = "multiply";
      img.style.display = "none";
      img._f = f;
      el.appendChild(img);
    }
    // l'ordine del disegno è quello dei PSD: dal basso verso l'alto
    const ordine = new Map(); let i = 0;
    const giro = lista => { for (const f of lista) { if (f.gruppo) giro(f.figli); else ordine.set(f, i++); } };
    for (const g of st.gruppi) giro(g.tipo === "extra" ? g.opzioni : g.figli);
    for (const img of el.children) img.style.zIndex = ordine.get(img._f);
  }
  function mostraPila(el, st, sc) {
    const vis = new Set(pezziVisibili(st, sc));
    if (sc.colore) el.style.setProperty("--tinta", sc.colore.hex);
    for (const img of el.children) img.style.display = vis.has(img._f) ? "" : "none";
  }
  function inquadra(pila, box, st, r) {             // r in pixel del PSD
    const W = box.clientWidth, H = box.clientHeight;
    if (!W || !H || !r) return;
    const rw = r[2] - r[0], rh = r[3] - r[1], s = Math.min(W / rw, H / rh);
    pila.style.width = st.larghezza * s + "px"; pila.style.height = st.altezza * s + "px";
    pila.style.left = (W / 2 - (r[0] + rw / 2) * s) + "px"; pila.style.top = (H / 2 - (r[1] + rh / 2) * s) + "px";
  }
  function unione(lista) {
    const r = [Infinity, Infinity, -Infinity, -Infinity];
    for (const f of lista) { r[0] = Math.min(r[0], f.x); r[1] = Math.min(r[1], f.y); r[2] = Math.max(r[2], f.x + f.w); r[3] = Math.max(r[3], f.y + f.h); }
    return isFinite(r[0]) ? r : null;
  }
  function allarga(r, k, st) {
    const dx = (r[2] - r[0]) * k, dy = (r[3] - r[1]) * k;
    return [Math.max(0, r[0] - dx), Math.max(0, r[1] - dy), Math.min(st.larghezza, r[2] + dx), Math.min(st.altezza, r[3] + dy)];
  }
  function cornice(st) {                            // l'armadio intero senza le maschere a tutta tela: non salta fra le scelte
    const tutti = foglie([].concat(...st.gruppi.map(g => g.tipo === "extra" ? g.opzioni : g.figli)), [])
      .filter(f => !(f.x <= 0 && f.y <= 0 && f.w >= st.larghezza && f.h >= st.altezza));
    return allarga(unione(tutti), 0.04, st);
  }
  function rettOpzione(st, o) {                     // il dettaglio da mostrare nella casella dell'opzione
    const pezzi = o.nodo.gruppo ? foglie(o.nodo.figli, []) : [o.nodo];
    const cont = pezzi.filter(f => /^Contenuto/.test(f.nome.trim()));
    let r = unione((cont.length ? cont : pezzi).filter(f => !(f.w >= st.larghezza && f.h >= st.altezza)));
    if (!r) r = cornice(st);
    const w = r[2] - r[0], h = r[3] - r[1];
    if (w > h * 2.2) r = [r[0], r[1], r[0] + h * 1.4, r[3]];
    return allarga(r, 0.16, st);
  }

  // ------------------------------------------------------------------ disegno
  function prospettoSVG(ante) {
    const w = 14 + ante * 15, h = 46, x0 = (60 - w) / 2, lw = w / ante;
    let s = `<svg viewBox="0 0 60 52" aria-hidden="true"><path class="fondo" d="M${x0} 9 L${x0 + w} 4 L${x0 + w} ${h} L${x0} ${h} Z"/>` +
      `<path class="linea" d="M${x0} 9 L${x0 + w} 4 L${x0 + w} ${h} L${x0} ${h} Z"/>`;
    for (let i = 1; i < ante; i++) s += `<path class="linea" d="M${x0 + lw * i} ${9 - 5 * (lw * i) / w} L${x0 + lw * i} ${h}"/>`;
    for (let i = 0; i < ante; i++) s += `<rect class="pieno" x="${x0 + lw * i + lw - 4}" y="25" width="1.6" height="5" rx=".8"/>`;
    return s + `<path class="linea" d="M${x0 + 3} ${h} v3 M${x0 + w - 3} ${h} v3"/></svg>`;
  }
  function disegnaTipi() {
    $("#tipi").innerHTML = S.cat.tipi.map(t => `<button class="tipo" role="radio" data-tipo="${esc(t.id)}" aria-checked="${t.id === S.tipo}">` +
      prospettoSVG(t.ante) + `<b>${esc(t.nome)}</b><small>${t.ante} ${t.ante === 1 ? "anta" : "ante"}</small></button>`).join("");
  }
  function altezzaPiatto() {
    const main = $("#contenuto"), piatto = $("#piatto");
    if (!piatto.offsetParent || window.innerWidth < 400) { piatto.style.height = ""; return; }
    // dal banco, che non scorre con la colonna «sticky»: più si scende, più il piatto può crescere
    const sopra = $(".banco").getBoundingClientRect().top - main.getBoundingClientRect().top + main.scrollTop;
    piatto.style.height = Math.round(Math.max(240, Math.min(980, main.clientHeight - Math.max(0, sopra - main.scrollTop) - 12))) + "px";
  }
  function disegnaAnteprima() {
    altezzaPiatto();
    const t = tipoAttivo(), st = strutturaDi(t), pila = $("#pila");
    if (pila._st !== st) creaPila(pila, st);
    mostraPila(pila, st, sceltaDi(t));
    inquadra(pila, $("#piatto"), st, cornice(st));
  }
  function sezioneColore(st) {
    if (!st.haColore || S.cat.colori.length < 2) return "";
    const c = coloreScelto();
    return `<section class="riga-gruppo" data-sezione="colore"><h3>Colore<span class="dx">${esc(nomeColore(c))}</span></h3>` +
      `<div class="colori" role="radiogroup" aria-label="Colore delle pareti">` + S.cat.colori.map(k =>
        `<button class="colore-opz" role="radio" data-colore="${esc(k.id)}" aria-checked="${k.id === c.id}" title="${esc(k.nome + (k.codice ? " · " + k.codice : ""))}">` +
        `<span class="campione" style="background:${esc(k.hex || "#ffffff")}"></span><small>${esc((k.codice || "").split(" · ")[0].replace(/^(RAL|Pantone)\s+/, "") || k.nome)}</small></button>`).join("") +
      `</div><p class="nota piccola" style="margin:6px 0 0">Tetto, fianchi e ante; gli interni restano bianchi.</p></section>`;
  }
  function etichettaContenuto(o) {
    const t = foglie(o.nodo.figli || [], []).filter(f => /^Contenuto/.test(f.nome.trim())).map(f => f.nome.toLowerCase()).join(" ");
    return /stival/.test(t) ? "Con gli stivali dentro" : /scarp/.test(t) ? "Con le scarpe dentro" : "Con il contenuto";
  }
  function disegnaGruppi() {
    const t = tipoAttivo(), st = strutturaDi(t), sc = sceltaDi(t), box = $("#gruppi");
    box.innerHTML = sezioneColore(st) + st.extra.map(g => {
      const o = g.opzioni.find(x => x.nome === sc.opzioni[g.id]);
      return `<section class="riga-gruppo" data-gruppo="${esc(g.id)}"><h3>${esc(g.nome)}<span class="dx">${esc(o ? o.nome : "")}</span></h3>` +
        `<div class="opzioni" role="radiogroup" aria-label="${esc(g.nome)}" style="--colonne:${g.opzioni.length === 4 ? 2 : Math.min(3, g.opzioni.length)}">` +
        g.opzioni.map(x => `<button class="opz" role="radio" data-gruppo="${esc(g.id)}" data-opzione="${esc(x.nome)}" aria-checked="${x.nome === sc.opzioni[g.id]}" title="${esc(x.nome)}">` +
          `<span class="dett"><span class="pila"></span></span><b>${esc(x.nome)}</b></button>`).join("") + `</div>` +
        (o && o.haContenuto ? `<label class="spunta contenuto-spunta"><input type="checkbox" data-contenuto="1" ${sc.contenuto ? "checked" : ""}><span>${esc(etichettaContenuto(o))}</span></label>` : "") +
        `</section>`;
    }).join("");
    const n = st.extra.reduce((x, g) => x * g.opzioni.length, 1);
    $("#contaCombinazioni").textContent = n + " combinazioni";
    $$(".opz", box).forEach(b => {
      const g = st.extra.find(x => x.id === b.dataset.gruppo), o = g.opzioni.find(x => x.nome === b.dataset.opzione);
      const pila = $(".pila", b), dett = $(".dett", b);
      creaPila(pila, st);
      mostraPila(pila, st, Object.assign({}, sc, { opzioni: Object.assign({}, sc.opzioni, { [g.id]: o.nome }) }));
      inquadra(pila, dett, st, rettOpzione(st, o));
    });
  }
  function disegnaNome() {
    const t = tipoAttivo(), auto = nomeAutomatico(t, sceltaDi(t)), inp = $("#nomeFile");
    if (document.activeElement !== inp) inp.value = S.nomeManuale || auto;
    inp.classList.toggle("manuale", !!S.nomeManuale);
    $("#bNomeAuto").hidden = !S.nomeManuale;
  }
  const nomeAttuale = () => nomeSicuro($("#nomeFile").value || nomeAutomatico(tipoAttivo(), sceltaDi(tipoAttivo())));
  function disegnaUscita() {
    $("#viaUscita").textContent = S.uscita || "Nessuna cartella scelta";
    $("#viaUscita").classList.toggle("vuota", !S.uscita);
    $$("#chipFormati input").forEach(i => { i.checked = !!S.formati[i.dataset.k]; });
    $$("#sceltaStruttura button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.v === S.struttura)));
    const n = nomeAttuale(), f = Object.keys(S.formati).filter(k => S.formati[k]);
    const es = f.length ? (S.struttura === "FORMATO" ? f[0].toUpperCase() + "/" : S.struttura === "PER_PRODOTTO" ? n + "/" : "") + n + "." + f[0] : "nessun formato scelto";
    $("#esempioUscita").textContent = "Esempio: " + es;
    $("#rUscite").textContent = { FORMATO: "per formato", PER_PRODOTTO: "per armadio", UNICA: "tutti insieme" }[S.struttura];
    const pronto = !!(S.uscita && f.length) && !S.inCorso;
    $("#bCrea").disabled = !pronto; $("#bTutte").disabled = !pronto;
    $("#bCrea").title = !S.uscita ? "Scegli prima la cartella" : !f.length ? "Scegli almeno un formato" : "";
  }
  function disegnaTutto() { disegnaTipi(); disegnaGruppi(); disegnaAnteprima(); disegnaNome(); disegnaUscita(); }
  function applicaTema() {
    document.documentElement.dataset.tema = S.tema === "chiaro" ? "chiaro" : "scuro";
    $$("#sceltaTema button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.v === S.tema)));
  }

  // ------------------------------------------------------------------ eventi
  $$(".schede [data-scheda]").forEach(b => b.addEventListener("click", () => {
    $$(".schede [data-scheda]").forEach(x => x.setAttribute("aria-selected", String(x === b)));
    $$(".scheda").forEach(s => s.classList.toggle("attiva", s.id === "s-" + b.dataset.scheda));
    if (b.dataset.scheda === "armadio") disegnaAnteprima();
  }));
  $("#tipi").addEventListener("click", e => {
    const b = e.target.closest("[data-tipo]");
    if (!b || S.inCorso) return;
    S.tipo = b.dataset.tipo; S.nomeManuale = null; salva(); disegnaTutto();
  });
  $("#gruppi").addEventListener("click", e => {
    if (S.inCorso) return;
    const t = tipoAttivo(), c = e.target.closest("[data-colore]"), o = e.target.closest(".opz");
    if (c) { S.colore = c.dataset.colore; }
    else if (o) { S.scelte[t.id][o.dataset.gruppo] = o.dataset.opzione; }
    else return;
    S.nomeManuale = null; salva(); disegnaGruppi(); disegnaAnteprima(); disegnaNome(); disegnaUscita();
  });
  $("#gruppi").addEventListener("change", e => {
    if (!e.target.matches("[data-contenuto]")) return;
    S.contenuti[tipoAttivo().id] = e.target.checked;
    S.nomeManuale = null; salva(); disegnaGruppi(); disegnaAnteprima(); disegnaNome(); disegnaUscita();
  });
  $("#nomeFile").addEventListener("input", e => {
    const auto = nomeAutomatico(tipoAttivo(), sceltaDi(tipoAttivo()));
    S.nomeManuale = e.target.value && e.target.value !== auto ? e.target.value : null;
    $("#bNomeAuto").hidden = !S.nomeManuale; e.target.classList.toggle("manuale", !!S.nomeManuale); disegnaUscita();
  });
  $("#bNomeAuto").addEventListener("click", () => { S.nomeManuale = null; $("#nomeFile").blur(); disegnaNome(); disegnaUscita(); });
  $("#chipFormati").addEventListener("change", e => { S.formati[e.target.dataset.k] = e.target.checked; salva(); disegnaUscita(); });
  $("#sceltaStruttura").addEventListener("click", e => { const b = e.target.closest("[data-v]"); if (!b) return; S.struttura = b.dataset.v; salva(); disegnaUscita(); });
  $("#sceltaTema").addEventListener("click", e => { const b = e.target.closest("[data-v]"); if (!b) return; S.tema = b.dataset.v; salva(); applicaTema(); });
  $("#bUscita").addEventListener("click", async () => {
    try { const c = await api("cartella", { iniziale: S.uscita }); if (c) { S.uscita = c; salva(); disegnaUscita(); } }
    catch (e) { mostraErrore(e.message); }
  });
  $("#bApriUscita").addEventListener("click", () => S.uscita && api("apri", { percorso: S.uscita }).catch(e => mostraErrore(e.message)));
  $("#bCartellaDati").addEventListener("click", () => api("apri", { percorso: "dati" }).catch(e => mostraErrore(e.message)));
  window.addEventListener("resize", () => { if (S.cat) disegnaAnteprima(); });   // la finestra può cambiare misura prima del catalogo
  let rafScorri = 0;
  $("#contenuto").addEventListener("scroll", () => {
    if (rafScorri || !S.cat) return;
    rafScorri = requestAnimationFrame(() => { rafScorri = 0; const st = strutturaDi(tipoAttivo()); altezzaPiatto(); inquadra($("#pila"), $("#piatto"), st, cornice(st)); });
  }, { passive: true });

  // lente: la composizione grande
  $("#piatto").addEventListener("click", () => {
    const t = tipoAttivo(), st = strutturaDi(t), l = $("#lente"), p = $("#pilaLente");
    l.hidden = false; creaPila(p, st); mostraPila(p, st, sceltaDi(t)); inquadra(p, l, st, cornice(st));
  });
  $("#lente").addEventListener("click", () => { $("#lente").hidden = true; });

  // ------------------------------------------------------------------ creare le immagini
  function lavori(tutte) {
    const t = tipoAttivo(), base = sceltaDi(t);
    if (!tutte) return [{ tipo: t.id, nome: nomeAttuale(), scelta: perIlMotore(t, base) }];
    const st = strutturaDi(t);
    let combo = [base.opzioni];
    for (const g of st.extra) combo = combo.flatMap(c => g.opzioni.map(o => Object.assign({}, c, { [g.id]: o.nome })));
    return combo.map(o => { const sc = Object.assign({}, base, { opzioni: o }); return { tipo: t.id, nome: nomeAutomatico(t, sc), scelta: perIlMotore(t, sc) }; });
  }
  function avanzamento(L) {
    const av = $("#avanzamento");
    av.hidden = !L;
    $("#pulsanti").hidden = !!L; $("#pulsantiCorsa").hidden = !L;
    if (!L) return;
    const tot = L.totale || 1, fatti = L.fatti || 0, quota = (fatti + (L.quota || 0)) / tot;
    $("#avTesto").textContent = (tot > 1 ? `Immagine ${Math.min(fatti + 1, tot)} di ${tot}` : "Preparo l'immagine") + (L.ferma ? " · mi fermo dopo questa" : "");
    $("#avTempo").textContent = L.secondi ? Math.round(L.secondi) + " s" : "";
    $("#avBarra").style.width = Math.round(quota * 100) + "%";
    $("#avFase").textContent = L.fase || "";
  }
  async function crea(tutte) {
    const elenco = lavori(tutte);
    if (tutte && !confirm(`Creo ${elenco.length} immagini (${elenco.length} combinazioni del ${tipoAttivo().nome.toLowerCase()}, colore ${coloreScelto().nome.toLowerCase()}). Ogni immagine richiede qualche secondo. Vado?`)) return;
    try {
      await api("crea", { lavori: elenco, uscita: S.uscita, formati: S.formati, struttura: S.struttura });
    } catch (e) { mostraErrore(e.message); return; }
    S.inCorso = true; disegnaUscita();
    const t0 = Date.now();
    while (true) {
      await new Promise(r => setTimeout(r, 600));
      let L;
      try { L = await api("lavoro"); } catch (e) { mostraErrore(e.message); break; }
      L.secondi = (Date.now() - t0) / 1000;
      avanzamento(L);
      if (!L.attivo) { mostraEsito(L); break; }
    }
    S.inCorso = false; avanzamento(null); disegnaUscita();
  }
  function mostraEsito(L) {
    const b = $("#bloccoEsito"), fatte = L.esiti.filter(x => x.ok), errori = L.esiti.filter(x => !x.ok);
    b.hidden = false;
    $("#esitoTitolo").textContent = errori.length && !fatte.length ? "Non riuscito" : errori.length ? "Fatto, con errori" : "Fatto";
    $("#esitoDurata").textContent = Math.round(L.secondi) + " s";
    const ultima = fatte[fatte.length - 1];
    $("#esitoImg").innerHTML = ultima && ultima.anteprima ? `<img src="/file?p=${encodeURIComponent(ultima.anteprima)}&t=${Date.now()}" alt="">` : "";
    let h = fatte.length === 1 ? `<b>${esc(fatte[0].nome)}</b><ul>` + fatte[0].uscite.map(u => `<li>${esc(u.formato)}: ${esc(u.percorso)}</li>`).join("") + "</ul>"
      : `<b>${fatte.length} immagini create</b> in ${esc(S.uscita)}`;
    const avvisi = [...new Set(fatte.flatMap(x => x.avvisi || []))];
    if (avvisi.length) h += "<ul>" + avvisi.map(a => `<li>${esc(a)}</li>`).join("") + "</ul>";
    if (errori.length) h += `<p style="color:var(--errore)">${errori.length} non riuscite: ` + errori.map(x => esc(x.nome + ": " + x.errore)).join("; ") + "</p>";
    if (L.fermato) h += `<p class="nota">Fermato su richiesta.</p>`;
    $("#esitoTesto").innerHTML = h;
    $("#esitoImg img") && $("#esitoImg img").addEventListener("click", () => api("apri", { percorso: ultima.uscite[0].percorso }));
  }
  $("#bCrea").addEventListener("click", () => crea(false));
  $("#bTutte").addEventListener("click", () => crea(true));
  $("#bFerma").addEventListener("click", () => api("ferma", {}).catch(e => mostraErrore(e.message)));
  $("#bEsitoCartella").addEventListener("click", () => api("apri", { percorso: S.uscita }).catch(e => mostraErrore(e.message)));

  // ------------------------------------------------------------------ aggiornamenti da GitHub (server.py › Aggiornamento)
  function mostraAgg(r) {
    $("#barraAgg").hidden = !r.nuova;
    if (!r.nuova) { $("#aggInfo").textContent = `Versione ${r.attuale}: è l'ultima.`; return; }
    $("#aggVer").textContent = r.ultima;
    $("#aggNovita").textContent = (r.novita || []).join(" · ");
    $("#aggInfo").textContent = `Versione ${r.attuale}. È uscita la ${r.ultima}: premi «Aggiorna adesso» in alto.`;
    if (!r.puoAggiornare) { $("#bAggiorna").disabled = true; $("#bAggiorna").textContent = "Si aggiorna dall'app (exe)"; }
  }
  async function controllaAgg(forza) {
    $("#aggInfo").textContent = "Controllo su GitHub…";
    try { mostraAgg(await api("aggiornamento" + (forza ? "?forza=1" : ""))); }
    catch (e) { $("#aggInfo").textContent = "Non riesco a controllare gli aggiornamenti (" + e.message + "). Senza internet l'app funziona lo stesso."; }
  }
  async function aggiorna() {
    const b = $("#bAggiorna");
    if (S.inCorso) return mostraErrore("Aspetta che finisca l'immagine in corso, poi aggiorna.");
    b.disabled = true; b.textContent = "Scarico…";
    try {
      await api("aggiorna", {});
      for (;;) {
        await new Promise(r => setTimeout(r, 500));
        const st = await api("aggiornamento/stato");
        if (st.fase === "scarico") b.textContent = `Scarico… ${Math.round((st.quota || 0) * 100)} %`;
        else if (st.fase === "errore") throw new Error(st.errore || "aggiornamento non riuscito");
        else if (st.fase === "pronto") break;
      }
      b.textContent = "Riavvio…";
      $("#aggNovita").textContent = "L'app si chiude e si riapre da sola fra qualche secondo.";
      await api("riavvia", {});
    } catch (e) {
      b.disabled = false; b.textContent = "Riprova";
      mostraErrore("Aggiornamento non riuscito: " + e.message);
    }
  }
  $("#bAggiorna").addEventListener("click", aggiorna);
  $("#bCercaAgg").addEventListener("click", () => controllaAgg(true));

  // ------------------------------------------------------------------ avvio
  (async function avvio() {
    try {
      const [cat, imp] = await Promise.all([api("catalogo"), api("impostazioni")]);
      for (const t of cat.tipi) prepara(t.id, cat.strutture[t.id]);
      S.cat = cat;
      Object.assign(S, imp || {});
      if (!cat.tipi.some(t => t.id === S.tipo)) S.tipo = "doppio";
      if (!cat.colori.some(c => c.id === S.colore)) S.colore = cat.colori[0].id;
      $("#versione").textContent = cat.versione;
      $("#statoServer").classList.add("vivo"); $("#statoServer span").textContent = "Pronto";
      $("#diagnostica").innerHTML = Object.entries(cat.diagnostica || {}).map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join("");
      applicaTema(); disegnaTutto();
      controllaAgg(false);
    } catch (e) {
      $("#statoServer").classList.add("morto"); $("#statoServer span").textContent = "Non collegato";
      mostraErrore("Il motore dell'app non risponde: " + e.message);
    }
  })();
})();
