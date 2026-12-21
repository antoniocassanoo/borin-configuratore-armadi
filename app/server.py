"""BORIN Configuratore armadi · app a sé stante (senza Photoshop).

Server locale (127.0.0.1) che dà la pagina (web/), i pezzi degli armadi (dati/) e il motore (motore.py), e apre la
finestra dell'app (Edge o Chrome in modalità app, con un profilo suo). Quando la finestra si chiude, il server si ferma.

Si aggiorna da GitHub: all'avvio la pagina chiede /api/aggiornamento; se nelle release del repository c'è un'app più
nuova (tag «app-vX.Y.Z», con l'exe e aggiornamento-app.json), «Aggiorna adesso» scarica l'exe, controlla sha256 e
dimensione, lo mette al posto di quello in uso e riavvia l'app. Le release «vX.Y.Z» sono del pannello per Photoshop e
qui non contano.

Uso:  python server.py [--porta 47110] [--senza-finestra] [--attendi PID]
Prove: BORIN_AGG_URL=<url di un elenco di release finto> al posto di quello di GitHub.
"""
import hashlib, json, os, subprocess, sys, threading, time, traceback, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSIONE = "0.1.0"
RADICE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
WEB, DATI = RADICE / "web", RADICE / "dati"
sys.path.insert(0, str(RADICE))
import motore  # noqa: E402

REPO = "antoniocassanoo/borin-configuratore-armadi"
URL_RILASCI = os.environ.get("BORIN_AGG_URL") or f"https://api.github.com/repos/{REPO}/releases?per_page=40"
ASSET_EXE, ASSET_INFO = "BORIN-Configuratore-armadi.exe", "aggiornamento-app.json"
CONGELATA = bool(getattr(sys, "frozen", False))               # True nell'exe; dai sorgenti non si aggiorna
CARTELLA_DATI = Path(os.environ.get("APPDATA", Path.home())) / "BORIN" / "Configuratore armadi app"
FILE_IMP = CARTELLA_DATI / "impostazioni.json"
TIPI_MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
             ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml", ".otf": "font/otf",
             ".json": "application/json; charset=utf-8", ".ico": "image/x-icon"}


def leggi_json(p, d=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))   # anche con il BOM
    except Exception:
        return d


def scrivi_json(p, v):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
    t.replace(p)


def log_errore(testo):
    try:
        CARTELLA_DATI.mkdir(parents=True, exist_ok=True)
        with open(CARTELLA_DATI / "errori.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + testo + "\n")
    except Exception:
        pass


def catalogo():
    cfg = leggi_json(DATI / "armadi.json")
    col = leggi_json(DATI / "colori.json")
    strutture = {t["id"]: motore.struttura(t["id"]) for t in cfg["tipi"]}
    return {"versione": VERSIONE, "tipi": cfg["tipi"], "regole": {k: v for k, v in cfg.items() if k != "tipi"},
            "colori": col["colori"], "strutture": strutture,
            "diagnostica": {"Versione dell'app": VERSIONE, "Cartella dei dati": str(CARTELLA_DATI),
                            "Pezzi degli armadi": str(DATI), "Motore": "BORIN Batch 8.1 rifatto in Python (preset «Già scontornata»)"}}


def nome_sicuro(s):
    import re
    n = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(s))
    n = re.sub(r"\s+", " ", n).strip().rstrip(". ")
    return n or "Armadio"


def percorsi_uscita(radice, nome, formati, struttura):
    P = {}
    for k in ("jpg", "png", "webp"):
        if not formati.get(k):
            continue
        c = Path(radice) / k.upper() if struttura == "FORMATO" else Path(radice) / nome if struttura == "PER_PRODOTTO" else Path(radice)
        P[k] = str(c / (nome + "." + k))
    return P


# ------------------------------------------------------------------ coda delle immagini (una alla volta)
class Lavoro:
    def __init__(self):
        self.lock = threading.Lock()
        self.stato = {"attivo": False, "esiti": []}
        self.ferma = False

    def avvia(self, a):
        with self.lock:
            if self.stato.get("attivo"):
                raise RuntimeError("C'è già un lavoro in corso.")
            if not a.get("uscita"):
                raise RuntimeError("Scegli prima la cartella dove salvare.")
            self.ferma = False
            self.stato = {"attivo": True, "totale": len(a["lavori"]), "fatti": 0, "quota": 0, "fase": "", "esiti": [], "ferma": False}
        threading.Thread(target=self._giro, args=(a,), daemon=True).start()

    def _giro(self, a):
        anteprime = CARTELLA_DATI / "anteprime"
        anteprime.mkdir(parents=True, exist_ok=True)
        for i, L in enumerate(a["lavori"]):
            if self.ferma:
                self.stato["fermato"] = True
                break
            nome = nome_sicuro(L["nome"])
            self.stato.update(fase=nome, quota=0.1)
            t0 = time.time()
            try:
                usc = percorsi_uscita(a["uscita"], nome, a.get("formati") or {}, a.get("struttura") or "FORMATO")
                if not usc:
                    raise RuntimeError("Nessun formato scelto.")
                ant = anteprime / f"ultima-{i % 2}.png"
                R = motore.elabora(L["tipo"], L["scelta"], usc, anteprima=str(ant))
                self.stato["esiti"].append({"ok": True, "nome": nome, "uscite": R["uscite"], "avvisi": R["avvisi"],
                                            "anteprima": str(ant), "secondi": round(time.time() - t0, 1)})
            except Exception as e:
                log_errore(f"{nome}: {traceback.format_exc()}")
                self.stato["esiti"].append({"ok": False, "nome": nome, "errore": str(e)})
            self.stato["fatti"] = i + 1
        self.stato["attivo"] = False


LAVORO = Lavoro()


# ------------------------------------------------------------------ aggiornamenti da GitHub
def versione_tupla(v):
    try:
        return tuple(int(x) for x in str(v).strip().lstrip("v").split("."))
    except ValueError:
        return ()


def scarica(url, timeout=20):
    r = urllib.request.Request(url, headers={"User-Agent": "BORIN-Configuratore-armadi", "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(r, timeout=timeout)


class Aggiornamento:
    def __init__(self):
        self.stato = {"fase": "", "attuale": VERSIONE, "puoAggiornare": CONGELATA}
        self.ultimo = None                  # (ora, esito del controllo)
        self.finestra = None                # il processo della finestra, da chiudere al riavvio
        self.argomenti = []                 # da ripassare all'app nuova

    def controlla(self, forza=False):
        if self.ultimo and not forza and time.time() - self.ultimo[0] < 600:
            return self.ultimo[1]
        rilasci = json.loads(scarica(URL_RILASCI, 10).read())
        app = []
        for r in rilasci:
            tag = r.get("tag_name") or ""
            if not tag.startswith("app-v") or r.get("draft") or r.get("prerelease"):
                continue
            assets = {a["name"]: a["browser_download_url"] for a in r.get("assets", [])}
            if ASSET_EXE in assets and ASSET_INFO in assets and versione_tupla(tag[5:]):
                app.append((versione_tupla(tag[5:]), tag[5:], assets, r.get("html_url")))
        esito = {"attuale": VERSIONE, "ultima": VERSIONE, "nuova": False, "puoAggiornare": CONGELATA}
        if app:
            vt, v, assets, pagina = max(app)
            esito["ultima"] = v
            if vt > versione_tupla(VERSIONE):
                info = json.loads(scarica(assets[ASSET_INFO]).read())
                esito.update(nuova=True, novita=info.get("novita") or [], pagina=pagina,
                             _exe=assets[ASSET_EXE], _sha=info["sha256"], _byte=int(info["byte"]))
        self.ultimo = (time.time(), esito)
        return esito

    def pubblico(self, esito):
        return {k: v for k, v in esito.items() if not k.startswith("_")}

    def avvia(self):
        if not CONGELATA:
            raise RuntimeError("L'aggiornamento si fa dall'app (l'exe), non dai sorgenti.")
        if LAVORO.stato.get("attivo"):
            raise RuntimeError("Aspetta che finisca l'immagine in corso.")
        if self.stato.get("fase") in ("scarico", "pronto"):
            return
        esito = self.controlla(forza=True)
        if not esito.get("nuova"):
            raise RuntimeError("Non c'è una versione più nuova.")
        self.stato = {"fase": "scarico", "quota": 0, "versione": esito["ultima"], "attuale": VERSIONE, "puoAggiornare": True}
        threading.Thread(target=self._scarica, args=(esito,), daemon=True).start()

    def _scarica(self, esito):
        exe = Path(sys.executable)
        nuovo = exe.with_name(exe.name + ".nuovo")
        try:
            h, n = hashlib.sha256(), 0
            with scarica(esito["_exe"], 60) as r, open(nuovo, "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b); h.update(b); n += len(b)
                    self.stato["quota"] = min(0.99, n / max(1, esito["_byte"]))
            if n != esito["_byte"] or h.hexdigest() != esito["_sha"]:
                raise RuntimeError("Il file scaricato non è integro: riprova.")
            vecchio = exe.with_name(exe.name + ".vecchio")
            try:
                vecchio.unlink(missing_ok=True)
            except OSError:
                pass
            os.replace(exe, vecchio)        # Windows lascia rinominare l'exe in uso, non sovrascriverlo
            try:
                os.replace(nuovo, exe)
            except OSError:
                os.replace(vecchio, exe)    # rimette com'era
                raise
            self.stato.update(fase="pronto", quota=1)
        except Exception as e:
            log_errore("aggiornamento: " + traceback.format_exc())
            try:
                nuovo.unlink(missing_ok=True)
            except OSError:
                pass
            self.stato.update(fase="errore", errore=str(e))

    def riavvia(self):
        """Avvia l'exe nuovo (aspetta che questo processo finisca), chiude la finestra ed esce."""
        if self.stato.get("fase") != "pronto":
            raise RuntimeError("Prima scarica l'aggiornamento.")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"   # l'exe nuovo non deve riusare la cartella temporanea di questo
        flag = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen([sys.executable, *self.argomenti, "--attendi", str(os.getpid())], env=env, close_fds=True,
                         creationflags=flag, cwd=str(Path(sys.executable).parent))

        def esci():
            time.sleep(0.6)
            try:
                if self.finestra:
                    self.finestra.terminate()
            except Exception:
                pass
            os._exit(0)
        threading.Thread(target=esci, daemon=True).start()


AGG = Aggiornamento()


def attendi_processo(pid, secondi=30):
    if sys.platform != "win32":
        return
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x00100000, False, int(pid))          # SYNCHRONIZE
    if h:
        k.WaitForSingleObject(h, int(secondi * 1000))
        k.CloseHandle(h)


def pulisci_vecchio():
    if CONGELATA:
        try:
            Path(sys.executable).with_name(Path(sys.executable).name + ".vecchio").unlink(missing_ok=True)
        except OSError:
            pass


def scegli_cartella(iniziale):
    """Finestra di Windows per scegliere la cartella (tkinter, in primo piano)."""
    import tkinter as tk
    from tkinter import filedialog
    r = tk.Tk()
    r.withdraw()
    r.attributes("-topmost", True)
    try:
        c = filedialog.askdirectory(parent=r, initialdir=iniziale or str(Path.home() / "Desktop"),
                                    title="Dove salvo le immagini degli armadi?", mustexist=False)
    finally:
        r.destroy()
    return str(Path(c)) if c else None


def apri(percorso):
    if percorso == "dati":
        percorso = str(CARTELLA_DATI)
    p = Path(percorso)
    if not p.exists():
        p.mkdir(parents=True, exist_ok=True) if not p.suffix else None
    if sys.platform == "win32":
        if p.is_file():
            subprocess.Popen(["explorer.exe", "/select,", str(p)])
        else:
            os.startfile(str(p))
    else:
        subprocess.Popen(["open", "-R" if p.is_file() else "", str(p)])


# ------------------------------------------------------------------ HTTP
class Gestore(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _invia(self, codice, corpo, tipo="application/json; charset=utf-8"):
        self.send_response(codice)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, dati, ok=True, errore=None):
        self._invia(200, json.dumps({"ok": ok, "dati": dati, "errore": errore}, ensure_ascii=False).encode("utf-8"))

    def _file(self, p):
        p = Path(p)
        if not p.is_file():
            return self._invia(404, b"non trovato", "text/plain")
        self._invia(200, p.read_bytes(), TIPI_MIME.get(p.suffix.lower(), "application/octet-stream"))

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        via = urllib.parse.unquote(u.path)
        try:
            if via == "/api/versione":
                return self._json({"app": "borin-configuratore-armadi", "versione": VERSIONE})
            if via == "/api/catalogo":
                return self._json(catalogo())
            if via == "/api/impostazioni":
                return self._json(leggi_json(FILE_IMP, {}))
            if via == "/api/lavoro":
                return self._json(LAVORO.stato)
            if via == "/api/aggiornamento":                          # ?forza=1 per «Cerca aggiornamenti»
                forza = urllib.parse.parse_qs(u.query).get("forza", ["0"])[0] == "1"
                return self._json(AGG.pubblico(AGG.controlla(forza)))
            if via == "/api/aggiornamento/stato":
                return self._json(AGG.stato)
            if via == "/file":                                       # solo le anteprime dell'app
                p = Path(urllib.parse.parse_qs(u.query).get("p", [""])[0]).resolve()
                if CARTELLA_DATI.resolve() not in p.parents:
                    return self._invia(403, b"no", "text/plain")
                return self._file(p)
            base, rel = (DATI, via[len("/dati/"):]) if via.startswith("/dati/") else (WEB, via.lstrip("/") or "index.html")
            p = (base / rel).resolve()
            if base.resolve() not in p.parents:
                return self._invia(403, b"no", "text/plain")
            return self._file(p)
        except Exception as e:
            log_errore(traceback.format_exc())
            return self._json(None, False, str(e))

    def do_POST(self):
        via = urllib.parse.urlparse(self.path).path
        try:
            n = int(self.headers.get("Content-Length") or 0)
            a = json.loads(self.rfile.read(n) or b"{}")
            if via == "/api/impostazioni":
                scrivi_json(FILE_IMP, a)
                return self._json(True)
            if via == "/api/crea":
                LAVORO.avvia(a)
                return self._json(True)
            if via == "/api/ferma":
                LAVORO.ferma = True
                LAVORO.stato["ferma"] = True
                return self._json(True)
            if via == "/api/cartella":
                return self._json(scegli_cartella(a.get("iniziale")))
            if via == "/api/aggiorna":
                AGG.avvia()
                return self._json(True)
            if via == "/api/riavvia":
                AGG.riavvia()
                return self._json(True)
            if via == "/api/apri":
                apri(a["percorso"])
                return self._json(True)
            return self._invia(404, b"{}")
        except Exception as e:
            log_errore(traceback.format_exc())
            return self._json(None, False, str(e))


def finestra(url, nuova=False):
    """Edge o Chrome in modalità app, con un profilo dell'app: il processo resta finché la finestra è aperta."""
    profilo = CARTELLA_DATI / "finestra"                     # con nuova=True non si aspetta: basta riaprire la finestra
    cand = [Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
            Path(os.environ.get("ProgramFiles", "")) / "Microsoft/Edge/Application/msedge.exe",
            Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe"]
    for exe in cand:
        if exe.is_file():
            return subprocess.Popen([str(exe), f"--app={url}", f"--user-data-dir={profilo}", "--window-size=1280,900",
                                     "--no-first-run", "--no-default-browser-check", "--disable-features=Translate"])
    import webbrowser
    webbrowser.open(url)
    return None


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=47110)
    ap.add_argument("--senza-finestra", action="store_true")
    ap.add_argument("--attendi", type=int, help="dopo un aggiornamento: aspetta che finisca l'app vecchia")
    a = ap.parse_args()
    if a.attendi:
        attendi_processo(a.attendi)
    pulisci_vecchio()
    AGG.argomenti = [f"--porta={a.porta}"] + (["--senza-finestra"] if a.senza_finestra else [])
    # Già aperta? Il secondo doppio clic riapre la finestra sulla stessa app.
    try:
        import urllib.request
        v = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{a.porta}/api/versione", timeout=1).read())
        if v.get("dati", {}).get("app") == "borin-configuratore-armadi":
            finestra(f"http://127.0.0.1:{a.porta}/", nuova=True)
            return
    except Exception:
        pass
    srv = None
    for tentativo in range(40 if a.attendi else 1):          # dopo un aggiornamento la porta si libera fra poco
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", a.porta), Gestore)
            break
        except OSError:
            if a.attendi:
                time.sleep(0.25)
    for porta in ([] if srv else range(a.porta, a.porta + 20)):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", porta), Gestore)
            break
        except OSError:
            continue
    if srv is None:
        raise SystemExit("Nessuna porta libera.")
    url = f"http://127.0.0.1:{srv.server_port}/"
    if sys.stdout:                                             # nell'exe senza console non c'è
        print("BORIN Configuratore armadi:", url, flush=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    if a.senza_finestra:
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return
    p = AGG.finestra = finestra(url)
    if p is None:
        while True:
            time.sleep(3600)
    p.wait()
    while LAVORO.stato.get("attivo"):                          # finestra chiusa a metà: finisce l'immagine in corso
        time.sleep(1)


if __name__ == "__main__":
    main()
