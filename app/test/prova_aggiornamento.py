"""Collaudo dell'aggiornamento da GitHub, senza GitHub: un elenco di release finto su 127.0.0.1.

    python prova_aggiornamento.py <exe vecchio> <exe nuovo> <versione nuova> <cartella di prova> [--finestra]

Con --finestra l'app apre la sua finestra vera (Edge): dopo il riavvio deve esserci la finestra della versione nuova.

Copia l'exe vecchio nella cartella di prova, lo avvia senza finestra con BORIN_AGG_URL sull'elenco finto (dove c'è
anche una release del pannello, «v9.9.9», che deve essere ignorata), poi fa quello che fa la pagina: controlla,
«Aggiorna adesso», aspetta, riavvia. Alla fine l'exe al suo posto deve essere quello nuovo, rispondere con la versione
nuova, e la copia «.vecchio» deve sparire. Chiude con «TUTTO OK».
"""
import hashlib, json, os, shutil, subprocess, sys, threading, time, urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VECCHIO, NUOVO, V_NUOVA, CART = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
FINESTRA = "--finestra" in sys.argv[5:]
PORTA_FINTA, PORTA_APP = 47300, 47320
NOME = "BORIN Configuratore armadi.exe"
esiti = []


def verifica(nome, ok, dett=""):
    esiti.append(ok)
    print(("OK   " if ok else "NO   ") + nome + (f"  ({dett})" if dett else ""), flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def api(via, dati=None):
    r = urllib.request.Request(f"http://127.0.0.1:{PORTA_APP}/api/{via}", None if dati is None else json.dumps(dati).encode(),
                               {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=10).read())


shutil.rmtree(CART, ignore_errors=True)
finta, corsa, dati = CART / "github", CART / "app", CART / "appdata"
for c in (finta, corsa, dati):
    c.mkdir(parents=True)
shutil.copy2(NUOVO, finta / "BORIN-Configuratore-armadi.exe")
base = f"http://127.0.0.1:{PORTA_FINTA}"
(finta / "aggiornamento-app.json").write_text(json.dumps({"versione": V_NUOVA, "sha256": sha(NUOVO), "byte": NUOVO.stat().st_size,
                                                          "novita": ["Prova dell'aggiornamento"]}), encoding="utf-8")
asset = lambda n: {"name": n, "browser_download_url": f"{base}/{n}"}
(finta / "releases.json").write_text(json.dumps([
    {"tag_name": "v9.9.9", "draft": False, "prerelease": False, "assets": [asset("aggiornamento.json")]},
    {"tag_name": f"app-v{V_NUOVA}", "draft": False, "prerelease": False, "html_url": base,
     "assets": [asset("BORIN-Configuratore-armadi.exe"), asset("aggiornamento-app.json")]}]), encoding="utf-8")
srv = ThreadingHTTPServer(("127.0.0.1", PORTA_FINTA), partial(SimpleHTTPRequestHandler, directory=str(finta)))
srv.RequestHandlerClass.log_message = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()

exe = corsa / NOME
shutil.copy2(VECCHIO, exe)
env = dict(os.environ, BORIN_AGG_URL=f"{base}/releases.json", APPDATA=str(dati))
subprocess.Popen([str(exe), f"--porta={PORTA_APP}"] + ([] if FINESTRA else ["--senza-finestra"]), env=env, creationflags=0x00000008)


def finestre():
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"(Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object {{ $_.CommandLine -match 'app=http://127.0.0.1:{PORTA_APP}' }}).ProcessId"],
                       capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]
try:
    for _ in range(120):
        try:
            v0 = api("versione")["dati"]["versione"]; break
        except Exception:
            time.sleep(0.5)
    verifica("parte la versione vecchia", v0 != V_NUOVA, v0)
    if FINESTRA:
        time.sleep(3)
        prima = finestre()
        verifica("finestra della versione vecchia aperta", bool(prima), str(prima))
    c = api("aggiornamento")["dati"]
    verifica("vede la versione nuova (e ignora la release del pannello)", c["nuova"] and c["ultima"] == V_NUOVA, json.dumps(c, ensure_ascii=False))
    verifica("dall'exe si può aggiornare", c["puoAggiornare"] is True)
    api("aggiorna", {})
    for _ in range(240):
        st = api("aggiornamento/stato")["dati"]
        if st["fase"] in ("pronto", "errore"):
            break
        time.sleep(0.25)
    verifica("scaricato e controllato", st["fase"] == "pronto", st.get("errore", ""))
    verifica("l'exe al suo posto è quello nuovo", sha(exe) == sha(NUOVO))
    api("riavvia", {})
    v1 = None
    for _ in range(120):
        time.sleep(0.5)
        try:
            v1 = api("versione")["dati"]["versione"]
            if v1 == V_NUOVA:
                break
        except Exception:
            pass
    verifica("dopo il riavvio risponde la versione nuova", v1 == V_NUOVA, str(v1))
    time.sleep(1.5)
    if FINESTRA:
        time.sleep(3)
        dopo = finestre()
        verifica("finestra nuova aperta, quella vecchia chiusa", bool(dopo) and not (set(dopo) & set(prima)), f"prima {prima}, dopo {dopo}")
    verifica("la copia vecchia è stata tolta", not (corsa / (NOME + ".vecchio")).exists(), str(sorted(p.name for p in corsa.iterdir())))
    c2 = api("aggiornamento?forza=1")["dati"]
    verifica("adesso è l'ultima", not c2["nuova"], json.dumps(c2, ensure_ascii=False))
finally:
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"Get-CimInstance Win32_Process | Where-Object {{ $_.CommandLine -match '--porta={PORTA_APP}|app=http://127.0.0.1:{PORTA_APP}' }} | "
                    "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"])
    srv.shutdown()
print("TUTTO OK" if all(esiti) else "QUALCOSA NON VA")
