"""Collaudo dell'app in Edge senza finestra (Chrome DevTools Protocol), con clic veri.

Uso:  python sonda.py <url dell'app> <cartella di prova>
Richiede websocket-client. Lascia le foto in <cartella di prova>/foto-*.png e chiude con «TUTTO OK».
"""
import base64, json, os, subprocess, sys, time, urllib.request
from pathlib import Path

import websocket

URL, CART = sys.argv[1].rstrip("/"), Path(sys.argv[2])
CART.mkdir(parents=True, exist_ok=True)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PORTA = 9333
esiti = []


def verifica(nome, ok, dett=""):
    esiti.append(ok)
    print(("OK   " if ok else "NO   ") + nome + (f"  ({dett})" if dett else ""), flush=True)


def post(via, dati):
    r = urllib.request.Request(URL + via, json.dumps(dati).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r).read())


class CDP:
    def __init__(self):
        for _ in range(50):
            try:
                tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORTA}/json").read())
                pag = next(t for t in tabs if t["type"] == "page" and "127.0.0.1" in t["url"])
                break
            except Exception:
                time.sleep(0.2)
        self.ws = websocket.create_connection(pag["webSocketDebuggerUrl"], max_size=None)
        self.n = 0

    def cmd(self, metodo, **p):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": metodo, "params": p}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n:
                return m.get("result", {})

    def js(self, codice):
        r = self.cmd("Runtime.evaluate", expression=codice, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(json.dumps(r["exceptionDetails"])[:500])
        return r["result"].get("value")

    def clic(self, selettore):
        b = self.js(f"(() => {{ const e = document.querySelector({json.dumps(selettore)}); if (!e) return null; e.scrollIntoView({{block:'center', behavior:'instant'}});"
                    " const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
        if not b:
            raise RuntimeError("non trovato: " + selettore)
        for t in ("mousePressed", "mouseReleased"):
            self.cmd("Input.dispatchMouseEvent", type=t, x=b[0], y=b[1], button="left", clickCount=1)
        time.sleep(0.25)

    def foto(self, nome):
        d = self.cmd("Page.captureScreenshot", format="png")["data"]
        (CART / f"foto-{nome}.png").write_bytes(base64.b64decode(d))


def main():
    uscita = CART / "uscita"
    post("/api/impostazioni", {"tipo": "doppio", "colore": "bianco", "uscita": str(uscita),
                               "formati": {"jpg": True, "png": True, "webp": False}, "struttura": "FORMATO", "tema": "scuro"})
    prof = CART / "profilo-edge"
    p = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu", f"--remote-debugging-port={PORTA}", f"--user-data-dir={prof}",
                          "--window-size=1280,900", URL + "/?senza-intro"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        c = CDP()
        c.cmd("Page.enable")
        for _ in range(50):
            if c.js("document.querySelector('#statoServer span')?.textContent") == "Pronto":
                break
            time.sleep(0.2)
        verifica("l'app si collega al motore", c.js("document.querySelector('#statoServer span').textContent") == "Pronto")
        n = c.js("document.querySelectorAll('.opz').length")
        verifica("opzioni del doppio: 9 caselle", n == 9, str(n))
        c.clic('[data-colore="rosso"]')
        dove = c.js("""(() => { const e = document.querySelector('.opz[data-opzione="Pomolo"]'); e.scrollIntoView({block:'center', behavior:'instant'});
            const r = e.getBoundingClientRect(), x = document.elementFromPoint(r.x + r.width/2, r.y + r.height/2);
            return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height), x ? x.className + ' ' + (x.closest('.opz')||{dataset:{}}).dataset.opzione : null, innerHeight]; })()""")
        print("   Pomolo:", dove)
        c.clic('.opz[data-opzione="Pomolo"]')
        c.clic('.opz[data-opzione="Piedi tondi"]')
        nome = c.js("document.querySelector('#nomeFile').value")
        atteso = "Armadio Doppia Anta - Rosso RAL 3001 - Serratura Pomolo - Piedi Tondi - Scarpe 1 Paio"
        verifica("nome automatico come il pannello", nome == atteso, nome)
        vis = c.js("[...document.querySelectorAll('#pila > *')].filter(i => i.style.display !== 'none').map(i => i._f ? i._f.nome : i.src.split('/').pop())")
        verifica("anteprima: pomolo e piedi tondi accesi, antiscasso spento",
                 any("Pomolo" in v for v in vis) and "Piedi tondi" in vis and not any(v == "Antiscasso" for v in vis), str(vis))
        verifica("pareti tinte di rosso", c.js("document.querySelector('#pila').style.getPropertyValue('--tinta')") == "#9D1D2D")
        c.clic('[data-contenuto]')
        verifica("senza scarpe: «Vuoto» nel nome", c.js("document.querySelector('#nomeFile').value").endswith("Scarpe 1 Paio - Vuoto"))
        c.clic('[data-contenuto]')
        c.foto("scelte")
        verifica("«Crea l'immagine» attivo con cartella e formati", c.js("!document.querySelector('#bCrea').disabled"))
        c.clic("#bCrea")
        t0 = time.time()
        while time.time() - t0 < 240:
            time.sleep(1)
            if not c.js("document.querySelector('#bloccoEsito').hidden") and c.js("document.querySelector('#avanzamento').hidden"):
                break
        verifica("esito «Fatto»", c.js("document.querySelector('#esitoTitolo').textContent") == "Fatto",
                 c.js("document.querySelector('#esitoTesto').innerText"))
        for k in ("JPG", "PNG"):
            f = uscita / k / (atteso + "." + k.lower())
            verifica(f"file {k} scritto", f.is_file(), str(f))
        c.foto("esito")
        c.clic('#piatto'); time.sleep(0.8)                  # vista grande: i pezzi senza fondo (prima erano rettangoli bianchi)
        fondi = c.js("[...document.querySelectorAll('#pilaLente img')].map(i => getComputedStyle(i).backgroundColor).filter(b => b !== 'rgba(0, 0, 0, 0)').length")
        verifica("vista grande: pezzi trasparenti", fondi == 0, f"{fondi} pezzi con il fondo")
        c.foto("lente")
        c.clic('#lente')
        c.clic('.schede [data-scheda="info"]')
        c.foto("info")
        verifica("nessun errore nella pagina", c.js("document.querySelector('#erroreJS').hidden"),
                 c.js("document.querySelector('#erroreJS span').textContent"))
    finally:
        p.terminate()
    print("TUTTO OK" if all(esiti) else f"{esiti.count(False)} controlli non passati")


if __name__ == "__main__":
    main()
