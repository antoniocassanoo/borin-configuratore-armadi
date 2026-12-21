"""Grafiche della pagina GitHub e PDF di riepilogo dell'app «BORIN Configuratore armadi».

    python docs/grafiche/crea_grafiche.py            (venv dell'app: Pillow e websocket-client)

Prima: docs/grafiche/campioni.py (armadi fatti dal motore vero) e docs/grafiche/schermate.py (schermate dell'app).
Escono:
  - docs/immagini/*-chiaro.png e *-scuro.png: banner, come funziona, colori, schermata; per i <picture> del README.
    Il pulsante «Scarica» è uno solo, va bene su tutti e due i fondi.
  - docs/riepilogo/Cosa fa il Configuratore armadi.pdf: il riepilogo A4 che va anche nello zip dell'app.
Stile della famiglia BORIN (../../../BORIN/DESIGN.md): tavolozza ufficiale, Gotham, quote da disegno tecnico,
prodotto su bianco come nel catalogo, una sola sfumatura ufficiale per schermata. Edge senza finestra, pilotato con
il protocollo DevTools, fa PNG a 2x e il PDF (Chrome se c'è: Edge senza finestra qui non stampa).
"""
import base64, json, os, re, subprocess, tempfile, time, urllib.request
from pathlib import Path

import websocket
from PIL import Image, ImageDraw

QUI = Path(__file__).resolve().parent
RADICE = QUI.parents[1]
PAN = RADICE / "estensione" / "com.borin.configuratore"
CAMP = QUI / "campioni"
OUT = RADICE / "docs" / "immagini"
RIEP = RADICE / "docs" / "riepilogo"
TMP = Path(tempfile.mkdtemp(prefix="borin-grafiche-"))
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
BROWSER = CHROME if os.path.exists(CHROME) else EDGE   # Edge senza finestra qui non stampa i PDF
PORTA = 9334
VERSIONE = re.search(r'^VERSIONE = "([^"]+)"', (QUI.parents[1] / "app" / "server.py").read_text(encoding="utf-8"), re.M).group(1)
REPO = "github.com/antoniocassanoo/borin-configuratore-armadi"
OUT.mkdir(parents=True, exist_ok=True)
RIEP.mkdir(parents=True, exist_ok=True)

COLORI = json.load(open(RADICE / "app" / "dati" / "colori.json", encoding="utf-8-sig"))["colori"]
MARCHIO = (RADICE / "estensione" / "sorgenti" / "logo_marchio.html").read_text(encoding="utf-8")
url = lambda p: Path(p).resolve().as_uri()


# ---------------------------------------------------------------- immagini di partenza
def ritaglia(nome, margine=0.04):
    """Armadio di esempio ritagliato sull'oggetto con la sua ombra, trasparente."""
    im = Image.open(CAMP / f"{nome}.png").convert("RGBA")
    a = im.split()[3].point(lambda v: 255 if v > 6 else 0)
    l, t, r, b = a.getbbox()
    m = int((b - t) * margine)
    p = TMP / f"{nome}.png"
    im.crop((max(0, l - m), max(0, t - m), min(im.width, r + m), min(im.height, b + m))).save(p)
    return url(p)


def ritaglio_app(tema, box, nome):
    """Un pezzo della schermata dell'app (coordinate CSS, la schermata è a 2x)."""
    im = Image.open(CAMP / f"app-{tema}.png")
    p = TMP / f"{nome}-{tema}.png"
    im.crop(tuple(v * 2 for v in box)).save(p)
    return url(p)


def angoli(src, dst, larghezza, raggio):
    im = Image.open(src).convert("RGBA")
    im = im.resize((larghezza, round(im.height * larghezza / im.width)), Image.LANCZOS)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), raggio, fill=255)
    im.putalpha(m)
    im.save(dst, optimize=True)


# ---------------------------------------------------------------- Edge
class Edge:
    def __init__(self):
        self.prof = tempfile.mkdtemp()
        self.p = subprocess.Popen([BROWSER, "--headless=new", "--disable-gpu", f"--remote-debugging-port={PORTA}",
                                   f"--user-data-dir={self.prof}", "--hide-scrollbars", "about:blank"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORTA}/json").read())
                pag = next(t for t in tabs if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.25)
        self.ws = websocket.create_connection(pag["webSocketDebuggerUrl"], max_size=None)
        self.n = 0
        self.cmd("Page.enable")

    def cmd(self, metodo, **p):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": metodo, "params": p}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(f"{metodo}: {m['error']}")
                return m.get("result", {})

    def apri(self, html, nome, w, h):
        f = TMP / f"{nome}.html"
        f.write_text(html, encoding="utf-8")
        self.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2, mobile=False)
        self.cmd("Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0})
        self.cmd("Page.navigate", url=url(f))
        for _ in range(100):
            r = self.cmd("Runtime.evaluate", expression="document.readyState === 'complete' && document.fonts.status === 'loaded'"
                         " && [...document.images].every(i => i.complete)", returnByValue=True)
            if r["result"].get("value"):
                break
            time.sleep(0.1)
        time.sleep(0.3)
        caratteri = self.cmd("Runtime.evaluate", expression="[...document.fonts].filter(f => f.status === 'loaded').map(f => f.family + ' ' + f.weight).join(', ')",
                             returnByValue=True)["result"].get("value")
        fuori = self.cmd("Runtime.evaluate", expression="[...document.querySelectorAll('body *')].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflow !== 'visible').map(e => e.className).slice(0,5).join(' | ')",
                         returnByValue=True)["result"].get("value")
        if fuori:
            print("   attenzione, testo tagliato in:", fuori)
        return caratteri

    def png(self, html, nome, w, h):
        c = self.apri(html, nome, w, h)
        d = self.cmd("Page.captureScreenshot", format="png", clip={"x": 0, "y": 0, "width": w, "height": h, "scale": 1})["data"]
        (OUT / f"{nome}.png").write_bytes(base64.b64decode(d))
        print("immagine", nome, "·", c)

    def pdf(self, html, dst):
        c = self.apri(html, "riepilogo", 794, 1123)
        d = self.cmd("Page.printToPDF", printBackground=True, preferCSSPageSize=True, marginTop=0, marginBottom=0,
                     marginLeft=0, marginRight=0)["data"]
        Path(dst).write_bytes(base64.b64decode(d))
        print("pdf", Path(dst).name, "·", c)

    def chiudi(self):
        self.p.kill()


# ---------------------------------------------------------------- stile
P = dict(acciaio="#3578A3", ametista="#414D9C", azzurro="#01A8D3", inox="#EAE8E9", ossidiana="#1F2121",
         bss="#00A19A", bt="#F49831", bianco="#FFFFFF")
TEMI = {
    "chiaro": dict(fondo=P["bianco"], piano="#F5F4F4", bordo="rgba(31,33,33,.12)", testo=P["ossidiana"],
                   sotto="rgba(31,33,33,.72)", filetto="rgba(31,33,33,.22)", goccia=P["acciaio"], accento="#2C6A92",
                   luce=f"radial-gradient(60% 90% at 92% 0%, rgba(1,168,211,.30), transparent 70%),"
                        f"radial-gradient(55% 80% at 70% 100%, rgba(65,77,156,.20), transparent 70%),"
                        f"radial-gradient(40% 70% at 45% 10%, rgba(0,164,182,.16), transparent 70%),"
                        f"radial-gradient(50% 80% at 0% 100%, rgba(255,246,234,.95), transparent 70%), #FBFBFB"),
    "scuro": dict(fondo=P["ossidiana"], piano="#292B2B", bordo="rgba(234,232,233,.12)", testo=P["inox"],
                  sotto="rgba(234,232,233,.74)", filetto="rgba(234,232,233,.28)", goccia=P["acciaio"], accento="#4FB8DE",
                  luce=f"radial-gradient(60% 90% at 92% 0%, rgba(1,168,211,.34), transparent 70%),"
                       f"radial-gradient(60% 90% at 12% 100%, rgba(65,77,156,.46), transparent 70%), {P['ossidiana']}"),
}


def css(T):
    f = lambda n: url(PAN / "fonts" / "gotham" / n)
    return f"""
@font-face {{ font-family: "Gotham BORIN"; font-weight: 300; src: url("{f('Gotham-Light.otf')}"); }}
@font-face {{ font-family: "Gotham BORIN"; font-weight: 400; src: url("{f('Gotham-Book.otf')}"); }}
@font-face {{ font-family: "Gotham BORIN"; font-weight: 500; src: url("{f('Gotham-Medium.otf')}"); }}
@font-face {{ font-family: "Gotham BORIN"; font-weight: 700; src: url("{f('Gotham-Bold.otf')}"); }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ background: transparent; }}
body {{ font-family: "Gotham BORIN"; color: {T['testo']}; -webkit-font-smoothing: antialiased; font-variant-numeric: tabular-nums; }}
.marchio {{ display: flex; align-items: center; gap: 10px; --logo-goccia: {T['goccia']}; --logo-testo: {T['testo']}; }}
.marchio .goccia {{ height: 34px; width: auto; }} .marchio .parola {{ height: 22px; width: auto; }}
.carta {{ border-radius: 20px; overflow: hidden; position: relative; }}
.piatto {{ background: #fff; border-radius: 14px; }}
.quota {{ position: relative; height: 1px; background: {T['filetto']}; }}
.quota::before, .quota::after {{ content: ""; position: absolute; top: -5px; width: 1px; height: 11px; background: {T['filetto']}; }}
.quota::before {{ left: 0; }} .quota::after {{ right: 0; }}
.piatto .quota, .piatto .quota::before, .piatto .quota::after {{ background: rgba(31,33,33,.28); }}
"""


def pagina(T, corpo, extra=""):
    return f'<!doctype html><html lang="it"><head><meta charset="utf-8"><style>{css(T)}{extra}</style></head><body>{corpo}</body></html>'


TRE = [("singolo-blu", "Singolo", "1 anta"), ("doppio-rosso", "Doppio", "2 ante"), ("triplo-grigio", "Triplo", "3 ante")]
SEI = ["doppio-bianco", "doppio-giallo", "doppio-verde", "doppio-azzurro", "doppio-blu5023", "doppio-rosso"]
COL_DI = {"doppio-bianco": "bianco", "doppio-giallo": "giallo", "doppio-verde": "verde", "doppio-azzurro": "azzurro",
          "doppio-blu5023": "blu-5023", "doppio-rosso": "rosso"}
NOME_ESEMPIO = "Armadio Doppia Anta - Rosso RAL 3001 - Serratura Pomolo - Base Perimetrale - Scarpe 2 Paia"


def prospetto(ante, w=30, h=44, colore="currentColor"):
    """Il prospetto frontale del catalogo: l'armadio di fronte, con le ante."""
    lw = w * ante
    linee = "".join(f'<line x1="{w * i}" y1="2" x2="{w * i}" y2="{h - 6}"/>' for i in range(1, ante))
    return (f'<svg width="{lw + 4}" height="{h + 2}" viewBox="-2 0 {lw + 4} {h + 2}" fill="none" stroke="{colore}" stroke-width="1.6">'
            f'<rect x="0" y="2" width="{lw}" height="{h - 8}" rx="1.5"/>{linee}'
            f'<line x1="3" y1="{h - 6}" x2="3" y2="{h}"/><line x1="{lw - 3}" y1="{h - 6}" x2="{lw - 3}" y2="{h}"/></svg>')


def tre_armadi(img, altezza):
    return "".join(f'''<figure><img src="{img[n]}" style="height:{altezza}px"><div class="quota"></div>
        <figcaption><b>{t}</b> {s}</figcaption></figure>''' for n, t, s in TRE)


# ---------------------------------------------------------------- grafiche
def banner(e, tema, img):
    T = TEMI[tema]
    corpo = f'''<div class="carta banner" style="background:{T['luce']}">
  <div class="testo">
    <div class="marchio">{MARCHIO}</div>
    <h1>Configuratore armadi</h1>
    <p>Componi l'armadio spogliatoio BORIN e scarica l'immagine e-commerce pronta. Senza Photoshop.</p>
    <dl class="dati">
      <div><dt>5120 px</dt><dd>per lato, 300 DPI</dd></div>
      <div><dt>11</dt><dd>colori MTS HPL</dd></div>
      <div><dt>27</dt><dd>combinazioni per tipo</dd></div>
    </dl>
  </div>
  <div class="piatto tre">{tre_armadi(img, 300)}</div>
</div>'''
    extra = f"""
.banner {{ width: 1200px; height: 500px; display: grid; grid-template-columns: 450px 1fr; gap: 36px; padding: 44px 44px 44px 52px; border: 1px solid {T['bordo']}; }}
.testo {{ display: flex; flex-direction: column; }}
h1 {{ font-weight: 700; font-size: 50px; line-height: 1.02; letter-spacing: -0.01em; margin-top: 62px; }}
.testo p {{ font-size: 19px; line-height: 1.45; color: {T['sotto']}; margin-top: 18px; max-width: 400px; }}
.dati {{ display: flex; gap: 0; margin-top: auto; border-top: 1px solid {T['filetto']}; }}
.dati div {{ white-space: nowrap; padding: 14px 20px 0 0; margin-right: 20px; border-right: 1px solid {T['filetto']}; }}
.dati div:last-child {{ border-right: 0; }}
.dati dt {{ font-weight: 300; font-size: 26px; }} .dati dd {{ font-weight: 500; font-size: 13px; color: {T['sotto']}; margin-top: 4px; }}
.tre {{ display: flex; align-items: flex-end; justify-content: space-around; padding: 26px 26px 22px; box-shadow: {'0 18px 40px rgba(31,33,33,.14)' if tema == 'chiaro' else 'none'}; }}
.tre figure {{ display: flex; flex-direction: column; align-items: center; }}
.tre .quota {{ width: 100%; margin-top: 12px; }}
.tre figcaption {{ font-size: 14px; color: rgba(31,33,33,.72); margin-top: 10px; }} .tre figcaption b {{ font-weight: 500; color: #1F2121; }}
"""
    e.png(pagina(T, corpo, extra), f"banner-{tema}", 1200, 500)


def scarica(e):
    T = TEMI["scuro"]
    freccia = ('<svg width="34" height="34" viewBox="0 0 34 34" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
               '<path d="M17 5v17M9.5 14.5 17 22l7.5-7.5"/><path d="M6 28h22"/></svg>')
    corpo = f'''<div class="bottone">{freccia}<div><b>Scarica l'app per Windows</b>
      <span>BORIN Configuratore armadi {VERSIONE} · zip con l'app e il riepilogo PDF</span></div></div>'''
    extra = f"""
.bottone {{ width: 640px; height: 96px; border-radius: 14px; background: {P['acciaio']}; color: #fff; display: flex; align-items: center; gap: 22px; padding: 0 30px; }}
.bottone b {{ display: block; font-weight: 700; font-size: 25px; }}
.bottone span {{ display: block; font-size: 14px; margin-top: 6px; color: rgba(255,255,255,.88); }}
"""
    e.png(pagina(T, corpo, extra), "scarica-windows", 640, 96)


def come_funziona(e, tema, img):
    T = TEMI[tema]
    campioni = "".join(f'<i style="background:{c["hex"] or "#fff"}"></i>' for c in COLORI)
    corpo = f'''<div class="carta flusso" style="background:{T['fondo']}">
  <section><h2><span>1</span>Scegli l'armadio</h2>
    <div class="vista"><div class="prosp">{prospetto(1)}{prospetto(2)}{prospetto(3)}</div><div class="campioni">{campioni}</div></div>
    <p>Singolo, doppio o triplo, in uno degli 11 colori. Tetto, fianchi e ante prendono il colore; gli interni restano bianchi.</p></section>
  <section><h2><span>2</span>Scegli i dettagli</h2>
    <div class="vista dett"><img src="{img['scarpe']}"><img src="{img['base']}"><img src="{img['piedi']}"></div>
    <p>Scomparti inferiori, base e serratura, tre scelte ciascuno. L'anteprima cambia subito, al pezzo.</p></section>
  <section><h2><span>3</span>Crea l'immagine</h2>
    <div class="vista"><div class="targa">{NOME_ESEMPIO}</div>
      <div class="chip"><em>JPG</em><em>PNG</em><em>WebP</em><small>5120 × 5120 px</small></div></div>
    <p>Pochi secondi per immagine, con il nome già scritto. «Tutte le combinazioni» le fa tutte in fila.</p></section>
</div>'''
    extra = f"""
.flusso {{ width: 1200px; height: 400px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); border: 1px solid {T['bordo']}; }}
section {{ padding: 32px 30px 30px; display: flex; flex-direction: column; border-right: 1px solid {T['bordo']}; }}
section:last-child {{ border-right: 0; }}
h2 {{ font-weight: 700; font-size: 22px; display: flex; align-items: center; gap: 12px; }}
h2 span {{ width: 30px; height: 30px; border-radius: 50%; border: 1.5px solid {T['accento']}; color: {T['accento']}; font-weight: 500; font-size: 15px; display: grid; place-items: center; }}
.vista {{ height: 170px; margin: 22px 0 20px; background: {T['piano']}; border-radius: 12px; border: 1px solid {T['bordo']}; padding: 18px; display: flex; flex-direction: column; justify-content: center; gap: 18px; }}
.prosp {{ display: flex; align-items: flex-end; justify-content: center; gap: 22px; color: {T['testo']}; }}
.campioni {{ display: grid; grid-template-columns: repeat(11, 1fr); gap: 5px; }}
.campioni i {{ height: 22px; border-radius: 4px; border: 1px solid {T['bordo']}; }}
.dett {{ flex-direction: row; gap: 8px; padding: 12px; }}
.dett img {{ flex: 1; min-width: 0; height: 100%; object-fit: cover; border-radius: 7px; }}
.targa {{ background: #fff; color: #1F2121; border-radius: 8px; padding: 12px 14px; font-weight: 500; font-size: 13px; line-height: 1.4; border-left: 3px solid {P['acciaio']}; }}
.chip {{ display: flex; gap: 8px; align-items: center; }}
.chip em {{ font-style: normal; font-weight: 500; font-size: 13px; padding: 6px 11px; border-radius: 999px; border: 1px solid {T['filetto']}; }}
.chip small {{ font-size: 13px; color: {T['sotto']}; margin-left: auto; }}
section p {{ font-size: 15px; line-height: 1.5; color: {T['sotto']}; }}
"""
    e.png(pagina(T, corpo, extra), f"come-funziona-{tema}", 1200, 400)


def colori(e, tema, img):
    T = TEMI[tema]
    per_id = {c["id"]: c for c in COLORI}
    figure = ""
    for n in SEI:
        c = per_id[COL_DI[n]]
        codice = c["codice"].split(" · ")[0]
        figure += f'''<figure><img src="{img[n]}"><div class="quota"></div>
          <figcaption><i style="background:{c['hex'] or '#fff'}"></i><span><b>{c['nome']}</b>{codice}</span></figcaption></figure>'''
    corpo = f'<div class="carta" style="background:{T["fondo"]};border:1px solid {T["bordo"]};padding:22px"><div class="piatto sei">{figure}</div></div>'
    extra = """
.carta { width: 1200px; height: 400px; }
.sei { height: 100%; display: grid; grid-template-columns: repeat(6, 1fr); align-items: end; padding: 24px 22px 24px; gap: 14px; }
.sei figure { display: flex; flex-direction: column; align-items: center; }
.sei img { height: 250px; }
.sei .quota { width: 92%; margin-top: 10px; }
.sei figcaption { display: flex; align-items: center; gap: 9px; margin-top: 12px; font-size: 13px; color: rgba(31,33,33,.72); }
.sei figcaption i { width: 18px; height: 18px; border-radius: 50%; border: 1px solid rgba(31,33,33,.2); flex: none; }
.sei figcaption b { display: block; font-weight: 500; color: #1F2121; font-size: 14px; }
"""
    e.png(pagina(T, corpo, extra), f"colori-{tema}", 1200, 400)


# ---------------------------------------------------------------- riepilogo PDF
def riepilogo(e, img):
    T = TEMI["chiaro"]
    per_id = {c["id"]: c for c in COLORI}
    righe_colori = "".join(f'<tr><td><i style="background:{c["hex"] or "#fff"}"></i></td><td>{c["nome"]}</td><td>{c["codice"]}</td></tr>' for c in COLORI)
    piede = lambda n: f'<footer><span>BORIN · Configuratore armadi · riepilogo</span><span class="num">{n} / 4</span></footer>'
    corpo = f'''
<section class="pag copertina">
  <div class="luce"></div>
  <div class="marchio">{MARCHIO}</div>
  <div class="titolo">
    <h1>Configuratore armadi</h1>
    <p>L'app che compone gli armadi spogliatoio BORIN e prepara le immagini e-commerce, senza Photoshop.</p>
  </div>
  <div class="piatto tre">{tre_armadi(img, 250)}</div>
  <dl class="scheda">
    <div><dt>Per chi</dt><dd>Chi prepara le immagini dei prodotti</dd></div>
    <div><dt>Dove</dt><dd>Windows 10 e 11, senza installare niente</dd></div>
    <div><dt>Versione</dt><dd>App {VERSIONE} · dicembre 2026</dd></div>
  </dl>
</section>

<section class="pag">
  <h2>Che cosa fa</h2>
  <dl class="righe">
    <div><dt>Compone</dt><dd>Scegli tipo, colore, scomparti, base e serratura: l'anteprima mostra subito l'armadio con i pezzi scelti.</dd></div>
    <div><dt>Prepara</dt><dd>Crea l'immagine e-commerce finita: 5120 × 5120 pixel, armadio centrato, ombra e colore BORIN.</dd></div>
    <div><dt>Dà il nome</dt><dd>Il nome del file si scrive da solo con tutte le scelte, per esempio «{NOME_ESEMPIO}».</dd></div>
    <div><dt>Lavora in serie</dt><dd>«Tutte le combinazioni» crea in fila le 27 immagini di un tipo e di un colore, e si può fermare.</dd></div>
    <div><dt>Basta un doppio clic</dt><dd>Niente Photoshop e niente da installare: l'app è un file solo.</dd></div>
  </dl>
  <h2 class="spazio">Come si usa</h2>
  <img class="schermata" src="{img['app']}">
  <ol class="passi">
    <li>Doppio clic su <b>BORIN Configuratore armadi</b>: si apre la finestra dell'app.</li>
    <li>In <b>1 Tipo</b> scegli singolo, doppio o triplo.</li>
    <li>In <b>2 Scelte</b> scegli colore, scomparti inferiori, base e serratura. «Con le scarpe dentro» toglie o rimette scarpe e stivali.</li>
    <li>In <b>3 Nome e cartella</b> controlla il nome, scegli dove salvare e i formati.</li>
    <li>Premi <b>Crea l'immagine</b>. Quando compare «Fatto», <b>Apri la cartella</b> mostra i file.</li>
  </ol>
  {piede(2)}
</section>

<section class="pag">
  <h2>Le scelte</h2>
  <div class="due">
    <div>
      <h3>Tipo</h3>
      <div class="tipi">
        <div>{prospetto(1, 26, 40)}<b>Singolo</b><span>1 anta</span></div>
        <div>{prospetto(2, 26, 40)}<b>Doppio</b><span>2 ante</span></div>
        <div>{prospetto(3, 26, 40)}<b>Triplo</b><span>3 ante</span></div>
      </div>
      <h3>Dettagli</h3>
      <table class="opz">
        <tr><th>Scomparti inferiori</th><td>Scarpe 1 paio · Scarpe 2 paia · Stivali</td></tr>
        <tr><th>Base</th><td>Piedi tondi · Base perimetrale · Piedini avvitati</td></tr>
        <tr><th>Serratura</th><td>Pomolo · Farfalla · Antiscasso</td></tr>
      </table>
      <p class="nota">Senza scarpe né stivali, il nome del file finisce con «Vuoto».</p>
      <div class="conto">
        <div><b>27</b><span>combinazioni per tipo e colore<br>(3 × 3 × 3)</span></div>
        <div><b>891</b><span>immagini diverse in tutto<br>(27 × 11 colori × 3 tipi)</span></div>
      </div>
    </div>
    <div>
      <h3>Colore delle pareti</h3>
      <table class="colori">{righe_colori}</table>
      <p class="nota">Dalla tabella colori MTS HPL. Prendono il colore tetto, fianchi e ante; gli interni restano bianchi.</p>
    </div>
  </div>
  <h2 class="spazio">Aggiornamenti</h2>
  <div class="agg">
    <ol class="passi">
      <li>A ogni apertura l'app controlla su GitHub se è uscita una versione nuova.</li>
      <li>Se c'è, in alto compare <b>«È uscita la versione…»</b> con il pulsante <b>Aggiorna adesso</b>.</li>
      <li>L'app scarica la versione nuova, controlla che sia integra, la mette al posto di quella vecchia e si riapre da sola, con le stesse impostazioni.</li>
    </ol>
    <p class="nota">Si può controllare anche a mano: scheda Info › Aggiornamenti › Cerca aggiornamenti. Senza internet l'app funziona lo stesso. Conviene tenerla sul Desktop o in una cartella propria, dove si può scrivere.</p>
  </div>
  {piede(3)}
</section>

<section class="pag">
  <h2>Che cosa esce</h2>
  <div class="piatto sei">{"".join(f'<img src="{img[n]}">' for n in SEI)}</div>
  <dl class="righe">
    <div><dt>Tela</dt><dd>5120 × 5120 pixel a 300 DPI, l'armadio al 60 % e centrato, come le foto del sito.</dd></div>
    <div><dt>Ombra</dt><dd>Morbida, segue la forma della base: piedi, base perimetrale o piedini.</dd></div>
    <div><dt>Colore BORIN</dt><dd>La correzione delle foto del sito: mappa sfumatura «BORIN 26» in luce soffusa al 15 %, con ciani e blu ritoccati.</dd></div>
    <div><dt>Formati</dt><dd>JPG su fondo bianco; PNG e WebP con il fondo trasparente. Si scelgono uno, due o tutti e tre.</dd></div>
    <div><dt>Cartelle</dt><dd>Per formato (JPG, PNG, WEBP), per armadio, oppure tutti i file insieme.</dd></div>
  </dl>
  <h2 class="spazio">Da sapere</h2>
  <ul class="sapere">
    <li>La prima volta Windows può scrivere «Windows ha protetto il PC»: <b>Ulteriori informazioni › Esegui comunque</b>.</li>
    <li>L'app si apre in una finestra di Microsoft Edge, che c'è già in Windows. Chiudendo la finestra si chiude l'app.</li>
    <li>Ricorda le ultime scelte: tipo, cartella, formati e tema, chiaro o scuro (scheda Info).</li>
    <li>Le immagini nascono dai PSD ufficiali degli armadi e seguono le regole di BORIN Batch.</li>
    <li>Per ritoccare un armadio a livelli c'è ancora il pannello per Photoshop, che si usa anche sul Mac.</li>
    <li>Se qualcosa non va: scheda Info › Diagnostica. Pagina dell'app, versioni e pannello per Photoshop: {REPO}</li>
  </ul>
  {piede(4)}
</section>'''
    extra = f"""
@page {{ size: A4; margin: 0; }}
.pag {{ width: 210mm; height: 297mm; padding: 18mm 17mm 16mm; position: relative; overflow: hidden; break-after: page; background: #fff; display: flex; flex-direction: column; }}
.pag:last-child {{ break-after: auto; }}
h2 {{ font-weight: 700; font-size: 25px; letter-spacing: -0.005em; padding-bottom: 10px; border-bottom: 1.5px solid #1F2121; }}
h2.spazio {{ margin-top: 26px; }}
h3 {{ font-weight: 500; font-size: 14px; margin: 18px 0 8px; }}
.copertina {{ padding: 20mm 18mm 18mm; }}
.copertina .luce {{ position: absolute; inset: 0; background: {T['luce']}; }}
.copertina > * {{ position: relative; }}
.copertina .marchio .goccia {{ height: 40px; }} .copertina .marchio .parola {{ height: 26px; }}
.titolo {{ margin-top: 34mm; }}
.titolo h1 {{ font-weight: 700; font-size: 52px; line-height: 1.02; letter-spacing: -0.01em; }}
.titolo p {{ font-size: 18px; line-height: 1.45; color: {T['sotto']}; margin-top: 14px; max-width: 135mm; }}
.tre {{ display: flex; align-items: flex-end; justify-content: space-around; padding: 26px 22px 20px; margin-top: auto; box-shadow: 0 16px 36px rgba(31,33,33,.12); }}
.tre figure {{ display: flex; flex-direction: column; align-items: center; }}
.tre .quota {{ width: 100%; margin-top: 10px; }}
.tre figcaption {{ font-size: 12px; color: rgba(31,33,33,.72); margin-top: 8px; }} .tre figcaption b {{ font-weight: 500; color: #1F2121; }}
.scheda {{ display: grid; grid-template-columns: repeat(3, 1fr); margin-top: 16mm; border-top: 1px solid rgba(31,33,33,.22); }}
.scheda div {{ padding-top: 10px; }} .scheda dt {{ font-weight: 500; font-size: 11px; color: rgba(31,33,33,.62); }} .scheda dd {{ font-size: 13px; margin-top: 4px; line-height: 1.35; padding-right: 10px; }}
.righe div {{ display: grid; grid-template-columns: 42mm 1fr; gap: 6mm; padding: 9px 0; border-bottom: 1px solid rgba(31,33,33,.14); }}
.righe dt {{ font-weight: 500; font-size: 13px; }} .righe dd {{ font-size: 13px; line-height: 1.45; color: rgba(31,33,33,.84); }}
.schermata {{ width: 100%; border-radius: 8px; border: 1px solid rgba(31,33,33,.14); margin-top: 14px; }}
.passi {{ list-style: none; counter-reset: p; margin-top: 10px; }}
.passi li {{ counter-increment: p; position: relative; padding: 6px 0 6px 30px; font-size: 13px; line-height: 1.45; }}
.passi li::before {{ content: counter(p); position: absolute; left: 0; top: 5px; width: 20px; height: 20px; border-radius: 50%; border: 1.3px solid {P['acciaio']}; color: {P['acciaio']}; font-weight: 500; font-size: 11px; display: grid; place-items: center; }}
.passi b, .sapere b {{ font-weight: 500; }}
.due {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10mm; }}
.tipi {{ display: flex; gap: 8mm; align-items: flex-end; color: #1F2121; }}
.tipi div {{ display: flex; flex-direction: column; gap: 4px; font-size: 12px; }} .tipi b {{ font-weight: 500; margin-top: 4px; }} .tipi span {{ color: rgba(31,33,33,.65); }}
table {{ border-collapse: collapse; width: 100%; font-size: 12.5px; }}
.opz th {{ text-align: left; font-weight: 500; width: 30mm; padding: 8px 8px 8px 0; vertical-align: top; }}
.opz td, .opz th {{ border-bottom: 1px solid rgba(31,33,33,.14); padding-top: 8px; padding-bottom: 8px; line-height: 1.4; }}
.colori td {{ padding: 6px 6px 6px 0; border-bottom: 1px solid rgba(31,33,33,.12); }}
.colori td:first-child {{ width: 26px; }} .colori td:last-child {{ color: rgba(31,33,33,.68); font-size: 11.5px; }}
.colori i {{ display: block; width: 20px; height: 20px; border-radius: 4px; border: 1px solid rgba(31,33,33,.2); }}
.nota {{ font-size: 11.5px; line-height: 1.45; color: rgba(31,33,33,.66); margin-top: 8px; }}
.conto {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; margin-top: 18px; padding-top: 12px; border-top: 1px solid rgba(31,33,33,.22); }}
.conto b {{ display: block; font-weight: 300; font-size: 32px; }} .conto span {{ font-size: 11.5px; line-height: 1.4; color: rgba(31,33,33,.7); }}
.sei {{ display: grid; grid-template-columns: repeat(6, 1fr); align-items: end; gap: 6px; padding: 16px 14px 12px; margin: 14px 0 6px; border: 1px solid rgba(31,33,33,.12); }}
.sei img {{ width: 100%; }}
.sapere {{ list-style: none; margin-top: 8px; }}
.sapere li {{ font-size: 12.5px; line-height: 1.45; padding: 6px 0 6px 16px; position: relative; }}
.sapere li::before {{ content: ""; position: absolute; left: 0; top: 13px; width: 7px; height: 2px; background: {P['acciaio']}; }}
footer {{ margin-top: auto; display: flex; justify-content: space-between; font-size: 10px; color: rgba(31,33,33,.55); padding-top: 8px; border-top: 1px solid rgba(31,33,33,.14); }}
"""
    e.pdf(pagina(T, corpo, extra), RIEP / "Cosa fa il Configuratore armadi.pdf")


# ---------------------------------------------------------------- via
if __name__ == "__main__":
    img = {n: ritaglia(n) for n in {*(t[0] for t in TRE), *SEI}}
    e = Edge()
    try:
        scarica(e)
        for tema in ("chiaro", "scuro"):
            banner(e, tema, img)
            dett = {"scarpe": ritaglio_app(tema, (1013, 405, 1192, 512), "scarpe"),
                    "base": ritaglio_app(tema, (815, 619, 994, 726), "base"),
                    "piedi": ritaglio_app(tema, (1013, 619, 1192, 726), "piedi")}
            come_funziona(e, tema, {**img, **dett})
            colori(e, tema, img)
            angoli(CAMP / f"app-{tema}.png", OUT / f"app-{tema}.png", 2000, 22)
            print("immagine", f"app-{tema}")
        riepilogo(e, {**img, "app": url(CAMP / "app-chiaro.png")})
    finally:
        e.chiudi()
