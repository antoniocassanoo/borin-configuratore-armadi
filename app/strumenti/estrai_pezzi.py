"""Estrae dai PSD del configuratore i pezzi per l'app (senza Photoshop).

Uso:  python estrai_pezzi.py <cartella PSD> <cartella uscita> [--controllo]

Per ogni tipo scrive <uscita>/<tipo>/:
  - un PNG per livello con pixel, ritagliato al suo riquadro, maschera già applicata;
  - struttura.json: gruppi (STANDARD, EXTRA n · Nome, COLORE · Nome), opzioni e pezzi,
    dal basso verso l'alto, con metodo, opacità, visibilità e posizione.
Con --controllo ricompone lo stato salvato nel PSD e lo confronta con l'immagine unita del file.
"""
import json, re, sys, unicodedata
from pathlib import Path

import numpy as np
from psd_tools import PSDImage

TIPI = {"singolo": "Armadio Singolo.psd", "doppio": "Armadio Doppio.psd", "triplo": "Armadio Triplo.psd"}
METODI = {"NORMAL": "normal", "MULTIPLY": "multiply", "PASS_THROUGH": "pass"}


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60] or "pezzo"


def gruppo_radice(nome):
    m = re.match(r"^(EXTRA\s*\d+|COLORE|STANDARD)\s*(?:[·•\-–]\s*(.*))?$", nome.strip())
    if not m:
        return None
    tag = m.group(1).upper().replace(" ", "")
    if tag == "STANDARD":
        return {"tipo": "standard", "nome": "Standard"}
    if tag == "COLORE":
        return {"tipo": "colore", "nome": (m.group(2) or "Pareti").strip()}
    return {"tipo": "extra", "n": int(re.sub(r"\D", "", tag)), "nome": (m.group(2) or "").strip()}


class Estrattore:
    def __init__(self, psd, cartella):
        self.psd, self.out, self.usati = psd, cartella, set()
        self.out.mkdir(parents=True, exist_ok=True)

    def nome_file(self, base):
        n, i = slug(base), 2
        cand = n
        while cand in self.usati:
            cand, i = f"{n}-{i}", i + 1
        self.usati.add(cand)
        return cand + ".png"

    def pezzo(self, layer, prefisso, avvisi):
        """Un livello con pixel -> dizionario del pezzo (None se vuoto)."""
        if layer.kind not in ("pixel", "smartobject", "shape", "type"):
            avvisi.append(f"livello saltato (tipo {layer.kind}): {prefisso}{layer.name}")
            return None
        img = layer.composite(apply_icc=False, layer_filter=lambda q: True)         # maschera e ritagli applicati, riquadro del livello
        if img is None:
            return None
        l, t = layer.offset if layer.mask is None else (layer.bbox[0], layer.bbox[1])
        img = img.convert("RGBA")
        bb = img.getbbox()
        if not bb:
            return None
        img = img.crop(bb)
        x, y = l + bb[0], t + bb[1]
        f = self.nome_file(prefisso + layer.name)
        img.save(self.out / f, optimize=True)
        return {"nome": layer.name, "file": f, "x": x, "y": y, "w": img.width, "h": img.height,
                "metodo": METODI.get(layer.blend_mode.name, layer.blend_mode.name.lower()),
                "opacita": 1, "opacitaPSD": round(layer.opacity / 255, 4), "visibile": bool(layer.visible)}  # composite() mette già l opacità nei pixel

    def figli(self, gruppo, prefisso, avvisi):
        """Figli di un gruppo, dal basso verso l'alto. I livelli in ritaglio vengono già cotti nel loro livello."""
        out = []
        for l in gruppo:
            if getattr(l, "clipping", False) and not l.is_group():
                continue                                   # cotto nel livello sotto da composite()
            if l.is_group():
                out.append({"nome": l.name, "gruppo": True, "visibile": bool(l.visible),
                            "metodo": METODI.get(l.blend_mode.name, "pass"), "opacita": round(l.opacity / 255, 4),
                            "figli": self.figli(l, prefisso + l.name + " ", avvisi)})
            else:
                p = self.pezzo(l, prefisso, avvisi)
                if p:
                    out.append(p)
        return out

    def struttura(self):
        avvisi, gruppi = [], []
        for l in self.psd:
            g = gruppo_radice(l.name)
            if not g or not l.is_group():
                avvisi.append(f"fuori dai gruppi, ignorato: {l.name}")
                continue
            g.update({"nomePSD": l.name, "visibile": bool(l.visible), "figli": self.figli(l, l.name + " ", avvisi)})
            if g["tipo"] == "extra":
                g["opzioni"] = g.pop("figli")
                g["proposta"] = next((o["nome"] for o in g["opzioni"] if o["visibile"]), g["opzioni"][0]["nome"])
            gruppi.append(g)
        return {"larghezza": self.psd.width, "altezza": self.psd.height, "gruppi": gruppi, "avvisi": avvisi}


# ---------- controllo: ricomposizione come Photoshop (W3C, che è anche quello del canvas) ----------
def fondi(sotto, img, x, y, metodo, opacita):
    h, w = img.shape[:2]
    H, W = sotto.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    s = img[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float64) / 255
    b = sotto[y0:y1, x0:x1]
    cs, a_s = s[..., :3], s[..., 3:4] * opacita
    cb, a_b = b[..., :3], b[..., 3:4]
    if metodo == "multiply":
        cs = (1 - a_b) * cs + a_b * (cs * cb)
    a_o = a_s + a_b * (1 - a_s)
    co = np.where(a_o > 0, (cs * a_s + cb * a_b * (1 - a_s)) / np.maximum(a_o, 1e-9), 0)
    b[..., :3], b[..., 3:4] = co, a_o


def componi(cartella, st, scelte=None):
    from PIL import Image
    tela = np.zeros((st["altezza"], st["larghezza"], 4))

    def disegna(lista, acceso):
        for f in lista:
            if not (acceso and f["visibile"]):
                continue
            if f.get("gruppo"):
                disegna(f["figli"], True)
            else:
                a = np.asarray(Image.open(cartella / f["file"]).convert("RGBA"))
                fondi(tela, a, f["x"], f["y"], f["metodo"], f["opacita"])

    for g in st["gruppi"]:
        if g["tipo"] == "extra":
            scelta = (scelte or {}).get(g["nomePSD"])
            for o in g["opzioni"]:
                vis = (o["nome"] == scelta) if scelta else o["visibile"]
                if g["visibile"] and vis:                 # l'opzione scelta si accende anche se nel file è spenta
                    disegna(o["figli"] if o.get("gruppo") else [dict(o, visibile=True)], True)
        else:
            disegna(g["figli"], g["visibile"])
    return tela


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    controllo = "--controllo" in sys.argv
    for tipo, nome in TIPI.items():
        psd = PSDImage.open(src / nome)
        e = Estrattore(psd, dst / tipo)
        st = e.struttura()
        st["psd"] = nome
        (dst / tipo / "struttura.json").write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{tipo}: {len(e.usati)} pezzi, {len(st['avvisi'])} avvisi")
        for a in st["avvisi"]:
            print("   avviso:", a)
        if controllo:
            mia = componi(dst / tipo, st)
            rif = np.asarray(psd.topil(apply_icc=False).convert("RGBA")).astype(np.float64) / 255   # immagine unita salvata nel PSD
            # confronto su sfondo bianco (il PSD unito può avere alfa diverso ai bordi)
            def su_bianco(a):
                return a[..., :3] * a[..., 3:4] + (1 - a[..., 3:4])
            d = np.abs(su_bianco(mia) - su_bianco(rif)) * 255
            print(f"   controllo: differenza media {d.mean():.3f}, massima {d.max():.0f}, "
                  f"pixel oltre 2 livelli {(d.max(axis=2) > 2).sum()}")
            from PIL import Image
            ctl = dst.parent / "controllo"; ctl.mkdir(exist_ok=True)
            Image.fromarray((su_bianco(mia) * 255).round().astype(np.uint8)).save(ctl / f"{tipo}_mia.png")
            Image.fromarray((np.minimum(d.max(axis=2) * 20, 255)).astype(np.uint8)).save(ctl / f"{tipo}_diff.png")


if __name__ == "__main__":
    main()
