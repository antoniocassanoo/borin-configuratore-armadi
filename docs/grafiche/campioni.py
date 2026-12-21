"""Armadi di esempio per le grafiche della pagina GitHub, fatti con il motore vero dell'app (app/motore.py).
Escono PNG trasparenti a 1600 px in docs/grafiche/campioni/ (la tela 5120 ridotta).

    python docs/grafiche/campioni.py          (con il venv dell'app: numpy, Pillow)
"""
import json, sys, tempfile
from pathlib import Path
from PIL import Image

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parents[1] / "app"))
import motore  # noqa: E402

COLORI = {c["id"]: c["hex"] for c in json.load(open(QUI.parents[1] / "app" / "dati" / "colori.json", encoding="utf-8-sig"))["colori"]}
CAMPIONI = [  # nome, tipo, colore, base, scomparti, serratura
    ("singolo-blu", "singolo", "blu-5015", "Piedi tondi", "Scarpe 1 paio", "Farfalla"),
    ("doppio-rosso", "doppio", "rosso", "Base perimetrale", "Scarpe 2 paia", "Pomolo"),
    ("triplo-grigio", "triplo", "grigio-chiaro", "Piedini avvitati", "Stivali", "Antiscasso"),
    ("doppio-bianco", "doppio", "bianco", "Piedi tondi", "Scarpe 1 paio", "Antiscasso"),
    ("doppio-giallo", "doppio", "giallo", "Piedi tondi", "Scarpe 1 paio", "Farfalla"),
    ("doppio-verde", "doppio", "verde", "Piedi tondi", "Scarpe 1 paio", "Farfalla"),
    ("doppio-azzurro", "doppio", "azzurro", "Piedi tondi", "Scarpe 1 paio", "Farfalla"),
    ("doppio-blu5023", "doppio", "blu-5023", "Piedi tondi", "Scarpe 1 paio", "Farfalla"),
]
solo = set(sys.argv[1:])
out = QUI / "campioni"; out.mkdir(exist_ok=True)
for nome, tipo, colore, base, scomp, serr in CAMPIONI:
    if solo and nome not in solo:
        continue
    st = motore.struttura(tipo)
    per_nome = {g["nome"]: g["nomePSD"] for g in st["gruppi"] if g["tipo"] == "extra"}
    scelta = {"opzioni": {per_nome["Base"]: base, per_nome["Scomparti inferiori"]: scomp, per_nome["Serratura"]: serr},
              "contenuto": True, "colore": COLORI[colore]}
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "a.png"
        motore.elabora(tipo, scelta, {"png": str(p)})
        im = Image.open(p).convert("RGBA")
        im.resize((1600, 1600), Image.LANCZOS).save(out / f"{nome}.png", optimize=True)
    print("fatto", nome, flush=True)
