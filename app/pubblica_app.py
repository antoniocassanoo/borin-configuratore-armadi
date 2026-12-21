"""Pubblica una versione dell'app «BORIN Configuratore armadi» su GitHub: le app già installate la vedono e si
aggiornano da sole («Aggiorna adesso»). Solo Windows (l'exe si fa con PyInstaller).

    python app/pubblica_app.py 0.1.1 "Prima novità|Seconda novità"  [--prova]

Passi:
  1. VERSIONE in app/server.py;
  2. schermate, grafiche e PDF di riepilogo (docs/grafiche/schermate.py e crea_grafiche.py);
  3. exe in dist/app-<v>/ (app/win/crea-exe.ps1, senza toccare il Desktop);
  4. gli asset: BORIN-Configuratore-armadi-Windows.zip (l'app e il PDF, per chi la scarica),
     BORIN-Configuratore-armadi.exe e aggiornamento-app.json (sha256, byte, novità: per l'aggiornamento automatico);
  5. i link del README sulla release nuova;
  6. commit, tag «app-v<v>», push e release con «--latest=false».
Con --prova si ferma dopo il passo 5: niente commit, niente push, niente release.

Le release «vX.Y.Z» sono del pannello per Photoshop (pubblica.sh) e devono restare le «latest»: i pannelli leggono
releases/latest. Per questo la release dell'app non è mai la «latest» e il README punta al suo tag.
"""
import hashlib, json, os, re, shutil, subprocess, sys, zipfile
from datetime import datetime
from pathlib import Path

QUI = Path(__file__).resolve().parent
RADICE = QUI.parent
VENV = Path(os.environ["LOCALAPPDATA"]) / "borin-configuratore-build" / "venv" / "Scripts" / "python.exe"
REPO = "antoniocassanoo/borin-configuratore-armadi"
NOME = "BORIN Configuratore armadi"
PDF = RADICE / "docs" / "riepilogo" / "Cosa fa il Configuratore armadi.pdf"


def esegui(*cmd, **k):
    print("  >", " ".join(str(c) for c in cmd)[:160], flush=True)
    subprocess.run([str(c) for c in cmd], check=True, cwd=str(k.pop("cwd", RADICE)), **k)


def main():
    if len(sys.argv) < 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
        raise SystemExit(__doc__)
    v, novita = sys.argv[1], [x.strip() for x in (sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "").split("|") if x.strip()]
    prova = "--prova" in sys.argv
    tag = f"app-v{v}"
    if not prova:
        subprocess.run(["gh", "auth", "status"], check=True, capture_output=True)
        if subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], cwd=RADICE, capture_output=True).returncode == 0:
            raise SystemExit(f"Il tag {tag} c'è già: scegli una versione più alta.")

    print(f"1/6 · versione {v}")
    srv = QUI / "server.py"
    t = srv.read_text(encoding="utf-8")
    srv.write_text(re.sub(r'^VERSIONE = "[^"]+"', f'VERSIONE = "{v}"', t, count=1, flags=re.M), encoding="utf-8")

    print("2/6 · schermate, grafiche e riepilogo PDF")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    esegui(VENV, "-I", RADICE / "docs" / "grafiche" / "schermate.py", env=env)
    esegui(VENV, "-I", RADICE / "docs" / "grafiche" / "crea_grafiche.py", env=env)

    print("3/6 · exe")
    out = RADICE / "dist" / f"app-{v}"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    esegui("powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", QUI / "win" / "crea-exe.ps1", "-Dove", out, "-SenzaCollegamento")
    exe = out / f"{NOME}.exe"

    print("4/6 · asset")
    asset_exe = out / "BORIN-Configuratore-armadi.exe"
    shutil.copy2(exe, asset_exe)
    h = hashlib.sha256(asset_exe.read_bytes()).hexdigest()
    (out / "aggiornamento-app.json").write_text(json.dumps({"versione": v, "sha256": h, "byte": asset_exe.stat().st_size,
                                                            "data": datetime.now().isoformat(timespec="seconds"),
                                                            "novita": novita}, ensure_ascii=False, indent=2), encoding="utf-8")
    z = out / "BORIN-Configuratore-armadi-Windows.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        f.write(exe, f"{NOME}.exe")
        f.write(PDF, PDF.name)
    print(f"    {z.name}: {z.stat().st_size / 1e6:.0f} MB · exe sha256 {h[:16]}…")

    print("5/6 · README")
    rd = RADICE / "README.md"
    r = rd.read_text(encoding="utf-8")
    rd.write_text(re.sub(r"releases/download/app-v\d+\.\d+\.\d+/", f"releases/download/{tag}/", r), encoding="utf-8")
    if prova:
        print("Prova finita: niente commit, push e release. File in", out)
        return

    print("6/6 · git e release")
    esegui("git", "add", "-A")
    corpo = "\n".join("- " + n for n in novita) or "Aggiornamento."
    esegui("git", "commit", "-q", "-m", f"App {v}", "-m", corpo, "-m", "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    esegui("git", "tag", "-a", tag, "-m", f"BORIN Configuratore armadi, app {v}")
    esegui("git", "push", "-q", "origin", "HEAD", tag)
    note = (f"**App per Windows, versione {v}.** Senza Photoshop.\n\n{corpo}\n\n"
            "Scarica **BORIN-Configuratore-armadi-Windows.zip**, estrai e fai doppio clic su «BORIN Configuratore armadi». "
            "Chi ha già l'app riceve l'aggiornamento da sola: in alto compare «Aggiorna adesso».\n\n"
            "_Gli altri due file servono all'aggiornamento automatico._")
    esegui("gh", "release", "create", tag, z, asset_exe, out / "aggiornamento-app.json", "-R", REPO,
           "--title", f"Configuratore armadi · app {v} per Windows", "--notes", note, "--latest=false")
    print("Fatto:", f"https://github.com/{REPO}/releases/tag/{tag}")


if __name__ == "__main__":
    main()
