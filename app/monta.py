"""Monta la pagina dell'app dai sorgenti del pannello 1.1, così stile, logo e Gotham restano uno solo.

Uso:  python monta.py
- web/index.html  <- web/index.modello.html + logo (../estensione/sorgenti/logo_*.html)
- web/css/borin.css, web/css/armadi.css, web/fonts/gotham/, web/img/  <- estensione (copiati senza modifiche)
- dati/armadi.json, dati/colori.json  <- estensione
"""
import shutil
from pathlib import Path

QUI = Path(__file__).resolve().parent
EST = QUI.parent / "estensione"
PAN = EST / "com.borin.configuratore"
SORG = EST / "sorgenti"
WEB = QUI / "web"

html = (WEB / "index.modello.html").read_text(encoding="utf-8")
html = html.replace("<!--INTRO-->", (SORG / "logo_intro.svg.html").read_text(encoding="utf-8").rstrip())
html = html.replace("<!--MARCHIO-->", (SORG / "logo_marchio.html").read_text(encoding="utf-8").rstrip())
assert "<!--INTRO-->" not in html and "<!--MARCHIO-->" not in html
(WEB / "index.html").write_text(html, encoding="utf-8")

(WEB / "css").mkdir(exist_ok=True)
for f in ("borin.css", "armadi.css"):
    shutil.copy2(PAN / "css" / f, WEB / "css" / f)
shutil.copytree(PAN / "fonts", WEB / "fonts", dirs_exist_ok=True)
shutil.copytree(PAN / "img", WEB / "img", dirs_exist_ok=True)
for f in ("armadi.json", "colori.json"):
    shutil.copy2(PAN / f, QUI / "dati" / f)
print("web/index.html:", len(html), "caratteri; css, fonts, img e dati/*.json copiati")
