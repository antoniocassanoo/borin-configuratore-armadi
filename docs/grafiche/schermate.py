"""Schermate dell'app per la pagina GitHub e il documento di riepilogo: tema scuro e chiaro, a 2x.
Avvia il server dell'app con dati temporanei (niente percorsi personali nelle immagini), lo apre in Edge senza
finestra e fotografa la finestra a 1440 × 900.

    python docs/grafiche/schermate.py        (servono websocket-client e il venv dell'app per il server)
"""
import base64, json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

QUI = Path(__file__).resolve().parent
APP = QUI.parents[1] / "app"
sys.path.insert(0, str(APP / "test"))
PY = Path(os.environ["LOCALAPPDATA"]) / "borin-configuratore-build" / "venv" / "Scripts" / "python.exe"
PORTA_APP = 47188
sys.argv = ["sonda", f"http://127.0.0.1:{PORTA_APP}", tempfile.mkdtemp()]
import sonda  # noqa: E402  (CDP, EDGE, PORTA)

dati = tempfile.mkdtemp()
srv = subprocess.Popen([str(PY), "-I", str(APP / "server.py"), "--porta", str(PORTA_APP), "--senza-finestra"],
                       env=dict(os.environ, APPDATA=dati), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
prof = tempfile.mkdtemp()
edge = None
try:
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORTA_APP}/api/versione"); break
        except Exception:
            time.sleep(0.2)
    sonda.post("/api/impostazioni", {"uscita": r"C:\Immagini\Armadi BORIN", "formati": {"jpg": True, "png": True, "webp": True},
                                     "struttura": "FORMATO", "tema": "scuro", "tipo": "doppio"})
    edge = subprocess.Popen([sonda.EDGE, "--headless=new", "--disable-gpu", f"--remote-debugging-port={sonda.PORTA}",
                             f"--user-data-dir={prof}", "--hide-scrollbars", f"http://127.0.0.1:{PORTA_APP}/?senza-intro"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    c = sonda.CDP()
    c.cmd("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=2, mobile=False)
    for _ in range(100):
        if c.js("document.querySelector('#statoServer span')?.textContent") == "Pronto":
            break
        time.sleep(0.2)
    c.clic('[data-colore="rosso"]'); c.clic('.opz[data-opzione="Pomolo"]'); c.clic('.opz[data-opzione="Base perimetrale"]')
    c.clic('.opz[data-opzione="Scarpe 2 paia"]')
    print("nome:", c.js("document.querySelector('#nomeFile').value"))
    for tema in ("scuro", "chiaro"):
        c.js(f"document.querySelector('#sceltaTema [data-v=\"{tema}\"]').click()")
        c.js("window.scrollTo(0,0); document.querySelector('main') && document.querySelector('main').scrollTo(0,0)")
        time.sleep(1.2)
        png = base64.b64decode(c.cmd("Page.captureScreenshot", format="png")["data"])
        (QUI / "campioni" / f"app-{tema}.png").write_bytes(png)
        print("schermata", tema, flush=True)
finally:
    if edge: edge.kill()
    srv.kill()
