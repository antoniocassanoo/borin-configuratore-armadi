"""Sonda: PhotoCraft (senza finestra, `photocraft-cli serve`) come motore del configuratore.

Uso: python sonda_photocraft.py <cartella di prova>
Copia il PSD del doppio nella cartella (PhotoCraft legge e scrive solo lì), lo apre, elenca i livelli,
cambia serratura e base, riempie una parete di rosso ed esporta PNG; poi confronta con la ricomposizione di
estrai_pezzi.py sugli stessi livelli.
"""
import json, shutil, sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
RG = Path.home() / "Documents" / "PhotoCraft Riempimento Generativo" / "strumenti"
sys.path.insert(0, str(RG))
from prova_photocraft_headless import Serve  # noqa: E402

PROGETTI = QUI.parents[2] / "progetti"


def main(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PROGETTI / "Armadio Doppio.psd", root / "doppio.psd")
    s = Serve(root)
    try:
        r = s.call("doc.open", {"path": str(root / "doppio.psd"), "approveHighMemory": True})
        print("doc.open:", json.dumps(r, ensure_ascii=False)[:300])
        d = s.ex("document.inspect")
        (root / "inspect.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        res = d.get("result", d)
        layers = res.get("layers") or res.get("layerTree") or []
        print("chiavi inspect:", list(res.keys())[:40])

        def giro(ls, prof=0):
            for l in ls:
                print("  " * prof + f"{l.get('id')} {l.get('name')} vis={l.get('visible')} blend={l.get('blend')} "
                      f"op={l.get('opacity')} kind={l.get('kind') or l.get('type')}")
                giro(l.get("children") or l.get("layers") or [], prof + 1)
        giro(layers)

        # scelte diverse da quelle salvate: Pomolo, Piedi tondi, Scarpe 1 paio; pareti rosso RAL 3001
        def tutti(ls):
            for l in ls:
                yield l
                yield from tutti(l.get("children") or [])
        per_nome = {}
        for l in tutti(layers):
            per_nome.setdefault(l["name"], []).append(l["id"])
        vis = {"Antiscasso": False, "Pomolo": True, "Base perimetrale": False, "Piedi tondi": True,
               "Scarpe 2 paia": False, "Stivali": False, "Scarpe 1 paio": True}
        for nome, v in vis.items():
            r = s.ex("layer.setProps", {"layers": per_nome[nome][:1], "visible": v})
            assert r.get("ok"), r
        pareti = [l for l in tutti(layers) if l["name"] in ("Tetto", "Anta 2", "Fianco", "Anta aperta")]
        for l in pareti:
            s.ex("layer.select", {"layer": l["id"]})
            r = s.ex("edit.fill", {"contents": "color", "color": "#9D1D2D", "preserveTransparency": True})
            assert r.get("ok"), r
        r = s.call("doc.save", {"path": str(root / "pc_rosso.png")})
        print("doc.save:", json.dumps(r, ensure_ascii=False)[:300])
        for est, extra in ((".jpg", {"quality": 10}), (".webp", {"quality": 80}), (".psd", {})):
            r = s.call("doc.save", dict({"path": str(root / ("pc_rosso" + est))}, **extra))
            print("doc.save", est, json.dumps(r, ensure_ascii=False)[:260])
    finally:
        s.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
