"""Motore dell'app BORIN Configuratore: compone l'armadio dai pezzi estratti e fa l'output di BORIN Batch 8.1
(preset «Già scontornata»), senza Photoshop.

Porting di `configuratore/estensione/com.borin.configuratore/jsx/borin_motore.jsx` (creaSagoma, togliResidui,
componi, creaOmbraSegue, livelliColore, esporta) con i valori di `js/preset.js`. Le funzioni hanno gli stessi nomi
del motore originale, per confrontarle riga per riga.

Uso da riga di comando (collaudi):
  python motore.py <tipo> <uscita senza estensione> [--scelta '{"EXTRA 3 · Serratura": "Pomolo"}'] [--colore #9D1D2D]
                   [--vuoto] [--formati jpg,png,webp]
"""
import json, math, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

QUI = Path(__file__).resolve().parent
DATI = QUI / "dati"
RIF = 5120

# ------------------------------------------------------------------ valori BORIN (preset.js, «Già scontornata»)
CFG = {
    "tela": {"larghezza": 5120, "altezza": 5120, "dpi": 300},
    "posizione": {"riempimento": 60, "correzioneY": 40, "margine": 16},
    "ombra": {"intensita": 100, "sogliaAlpha": 50, "togliResidui": True},
    "colore": {"mappa": True, "mappaOpacita": 15, "tonalita": True, "cianiSat": 10, "cianiLum": 10, "bluSat": 10, "bluLum": 10},
    "export": {"jpgQualita": 10, "webpQualita": 80},
}
OMBRA_COLORE = 18
ST = {"dB": 0.32, "dSX": 102, "dSY": 14, "dO": 18, "dBmin": 18, "dBmax": 58,          # stileOmbra("STANDARD")
      "cB": 0.12, "cSX": 98, "cSY": 22, "cO": 34, "cBmin": 6, "cBmax": 22, "mD": 1, "mC": 1}
PENDENZA_MAX = 1.0
LATO_PROFILO = 640


def limita(v, a, b):
    return max(a, min(b, v))


# ================================================================== composizione dai pezzi
def struttura(tipo):
    return json.loads((DATI / tipo / "struttura.json").read_text(encoding="utf-8"))


def _fondi(tela, rgba, x, y, metodo):
    """rgba: float 0..1, non premoltiplicato. Come Photoshop (e il canvas): W3C separabile."""
    h, w = rgba.shape[:2]
    H, W = tela.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    s = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    b = tela[y0:y1, x0:x1]
    cs, a_s = s[..., :3], s[..., 3:4]
    cb, a_b = b[..., :3], b[..., 3:4]
    if metodo == "multiply":
        cs = (1 - a_b) * cs + a_b * (cs * cb)
    a_o = a_s + a_b * (1 - a_s)
    co = np.where(a_o > 0, (cs * a_s + cb * a_b * (1 - a_s)) / np.maximum(a_o, 1e-9), 0)
    b[..., :3], b[..., 3:4] = co, a_o


def pezzi_scelti(st, scelta):
    """Elenco (pezzo, ruolo) dal basso verso l'alto. scelta = {opzioni: {nomePSD gruppo: nome opzione},
    contenuto: bool, colore: '#rrggbb' | None}. Regole del pannello 1.1 (LEGGIMI-SVILUPPO › Convenzione dei PSD)."""
    out, opz = [], scelta.get("opzioni") or {}

    def foglie(lista, acceso, regola=None):
        for f in lista:
            vis = f["visibile"]
            if regola:
                vis = regola(f, vis)
            if not (acceso and vis):
                continue
            if f.get("gruppo"):
                foglie(f["figli"], True, regola)
            else:
                out.append(f)

    for g in st["gruppi"]:
        if g["tipo"] == "extra":
            nome = opz.get(g["nomePSD"], g["proposta"])
            o = next((o for o in g["opzioni"] if o["nome"] == nome), None)
            if o is None:
                raise ValueError(f"Opzione «{nome}» che non c'è in «{g['nomePSD']}»")
            if not o.get("gruppo"):
                out.append(o)
                continue

            def regola(f, vis):
                n = f["nome"].strip()
                if n.startswith("Scomparto"):
                    return True
                if n.startswith("Contenuto"):
                    return scelta.get("contenuto", True)
                return vis
            foglie(o["figli"], True, regola)
        elif g["tipo"] == "colore":
            if scelta.get("colore"):                         # con «Bianco» il gruppo si spegne
                foglie(g["figli"], True)                     # i livelli come nel file, poi riempiti del colore
        else:
            foglie(g["figli"], g["visibile"])
    return out


def componi_armadio(tipo, scelta):
    """Composizione alla misura del PSD, RGBA float 0..1 non premoltiplicato (= la «copia unita» del configuratore)."""
    st = struttura(tipo)
    tela = np.zeros((st["altezza"], st["larghezza"], 4))
    colori = {id(f) for g in st["gruppi"] if g["tipo"] == "colore" for f in _tutte_le_foglie(g["figli"])}
    hexcol = scelta.get("colore")
    for f in pezzi_scelti(st, scelta):
        a = np.asarray(Image.open(DATI / tipo / f["file"]).convert("RGBA")).astype(np.float64) / 255
        if id(f) in colori and hexcol:
            a = a.copy()
            a[..., :3] = [int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5)]   # cambia solo il colore, non la tecnica
        _fondi(tela, a, f["x"], f["y"], f["metodo"])
    return tela


def _tutte_le_foglie(lista):
    for f in lista:
        if f.get("gruppo"):
            yield from _tutte_le_foglie(f["figli"])
        else:
            yield f


# ================================================================== sagoma e residui
def _erodi(m, r):
    p = np.pad(m, r, constant_values=False)
    out = np.ones_like(m)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out &= p[r + dy:r + dy + m.shape[0], r + dx:r + dx + m.shape[1]]
    return out


def _dilata(m, r):
    p = np.pad(m, r, constant_values=False)
    out = np.zeros_like(m)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= p[r + dy:r + dy + m.shape[0], r + dx:r + dx + m.shape[1]]
    return out


def crea_sagoma(alfa, avvisi):
    """creaSagoma: soglia al 50 %, poi Minimo e Massimo (via i puntini isolati). Maschera booleana."""
    soglia = limita(round(CFG["ombra"]["sogliaAlpha"] * 2.55), 1, 254)
    raggio = max(1, round(max(alfa.shape) / 2500))
    m = (alfa * 255) >= soglia
    m = _dilata(_erodi(m, raggio), raggio)
    if not m.any():
        avvisi.append("Pulizia della sagoma: soggetto quasi tutto semitrasparente, uso l'alpha originale.")
        m = alfa > 0
    return m


def _bbox(m):
    ys, xs = np.nonzero(m)
    if not len(xs):
        return None
    return {"l": int(xs.min()), "t": int(ys.min()), "r": int(xs.max()) + 1, "b": int(ys.max()) + 1}


def _ridotta(m, B, lato, scala=None):
    """sagomaRidotta: ritaglio al riquadro, riduzione bilineare, sagoma scura (18) su bianco, in grigio 0..255."""
    crop = m[B["t"]:B["b"], B["l"]:B["r"]].astype(np.uint8) * 255
    w, h = crop.shape[1], crop.shape[0]
    s = min(1, lato / max(w, h)) if scala is None else scala
    img = Image.fromarray(crop)
    if s < 1:
        nw = max(8, round(w * s))
        img = img.resize((nw, max(1, round(h * nw / w))), Image.BILINEAR)
    cop = np.asarray(img).astype(np.float64) / 255
    grigio = 255 - cop * (255 - OMBRA_COLORE)
    return grigio, img.width / w, img.height / h


def _pezzi_profilo(p):
    out, i = [], 0
    while i < len(p):
        while i < len(p) and p[i] == 0:
            i += 1
        if i >= len(p):
            break
        da, area, mx = i, 0, 0
        while i < len(p) and p[i] > 0:
            area += p[i]; mx = max(mx, p[i]); i += 1
        out.append({"da": da, "a": i, "area": area, "max": mx})
    return out


def togli_residui(m, avvisi):
    """togliResidui: pezzi staccati da righe o colonne vuote, con meno del 3 % dell'area del pezzo principale."""
    B0 = _bbox(m)
    if B0["r"] - B0["l"] < 16 or B0["b"] - B0["t"] < 16:
        return m, 0
    H, W = m.shape
    grigio, sx, sy = _ridotta(m, B0, 480)
    scuro = grigio < 250
    mh, mw = scuro.shape
    tagli, sotto = [], 0
    for verso in (0, 1):
        righe = verso == 0
        lung = mh if righe else mw
        if lung < 8:
            continue
        N = limita(round(lung / 5), 8, 56 if righe else 40)
        passo = lung / N
        p = []
        for i in range(N):
            a, c = math.floor(i * passo), math.ceil((i + 1) * passo)
            p.append(int(scuro[a:c, :].sum()) if righe else int(scuro[:, a:c].sum()))
        pz = _pezzi_profilo(p)
        if len(pz) < 2:
            continue
        princ = max(pz, key=lambda z: z["area"])
        for i, z in enumerate(pz):
            if z is princ or z["area"] >= 0.03 * princ["area"]:
                continue
            da = (pz[i - 1]["a"] + z["da"]) / 2 if i > 0 else -1e6
            fino = (z["a"] + pz[i + 1]["da"]) / 2 if i < len(pz) - 1 else 1e6
            a1, a2 = da * passo, fino * passo
            if righe:
                scuro[max(0, int(a1)):min(mh, math.ceil(a2)), :] = False
                tagli.append((0, max(0, math.floor(B0["t"] + a1 / sy)), W, min(H, math.ceil(B0["t"] + a2 / sy))))
                if z["da"] > princ["da"]:
                    sotto += 1
            else:
                scuro[:, max(0, int(a1)):min(mw, math.ceil(a2))] = False
                tagli.append((max(0, math.floor(B0["l"] + a1 / sx)), 0, min(W, math.ceil(B0["l"] + a2 / sx)), H))
    m = m.copy()
    for l, t, r, b in tagli:
        m[t:b, l:r] = False
    if not m.any():
        raise RuntimeError("La pulizia della sagoma ha tolto tutto.")
    if tagli:
        avvisi.append(f"Ignorati {len(tagli)} pezzi staccati attorno all'oggetto" + (", anche sotto la base" if sotto else "") +
                      ": centratura e ombra seguono l'oggetto vero.")
    return m, len(tagli)


# ================================================================== composizione sulla tela (componi)
def geometria(dw, dh, box):
    """componi(): scala e finestra finale, nelle coordinate del documento. Restituisce la trasformazione."""
    P, W, H = CFG["posizione"], CFG["tela"]["larghezza"], CFG["tela"]["altezza"]
    kRif = math.sqrt(W * H) / RIF
    bw, bh = box["r"] - box["l"], box["b"] - box["t"]
    f = limita(P["riempimento"], 1, 100) / 100
    s = min(W * f / bw, H * f / bh)
    cx = (box["l"] + box["r"]) / 2
    cy = (box["t"] + box["b"]) / 2
    yc = (P["correzioneY"] or 0) * H / RIF
    fw, fh = W / s, H / s
    fl, ft = cx - fw / 2, cy - (H / 2 + yc) / s
    m = (P["margine"] or 0) * kRif / s
    if bh + 2 * m <= fh:
        if box["t"] - ft < m: ft = box["t"] - m
        if ft + fh - box["b"] < m: ft = box["b"] + m - fh
    if bw + 2 * m <= fw:
        if box["l"] - fl < m: fl = box["l"] - m
        if fl + fw - box["r"] < m: fl = box["r"] + m - fw
    # 1) ritaglio preventivo
    cl, ct = max(0, math.floor(fl)), max(0, math.floor(ft))
    cr, cb = min(dw, math.ceil(fl + fw)), min(dh, math.ceil(ft + fh))
    fl -= cl; ft -= ct
    w0, h0 = cr - cl, cb - ct
    # 2) una sola scala (Photoshop: larghezza arrotondata, altezza in proporzione)
    nw = max(1, round(w0 * s)) if abs(s - 1) > 0.0005 else w0
    nh = max(1, round(h0 * nw / w0)) if abs(s - 1) > 0.0005 else h0
    sx, sy = nw / w0, nh / h0
    fl *= sx; ft *= sy
    # 3) margine trasparente
    pad = math.ceil(max(0, -fl, -ft, fl + W - nw, ft + H - nh))
    if pad > 0:
        pad += 2
        fl += pad; ft += pad
    L, T = round(fl), round(ft)
    return {"s": s, "crop": (cl, ct, cr, cb), "nuova": (nw, nh), "sx": sx, "sy": sy, "pad": pad, "L": L, "T": T}


def _ridimensiona_rgba(rgba, nw, nh):
    """Ricampionamento bicubico sui valori premoltiplicati (niente aloni di colore ai bordi trasparenti)."""
    pm = rgba.copy()
    pm[..., :3] *= pm[..., 3:4]
    canali = []
    for c in range(4):
        im = Image.fromarray(pm[..., c].astype(np.float32), mode="F")
        canali.append(np.asarray(im.resize((nw, nh), Image.BICUBIC)))
    out = np.clip(np.stack(canali, axis=-1), 0, 1)
    a = out[..., 3:4]
    out[..., :3] = np.where(a > 1e-6, out[..., :3] / np.maximum(a, 1e-6), 0)
    return np.clip(out, 0, 1)


def metti_sulla_tela(rgba, G):
    W, H = CFG["tela"]["larghezza"], CFG["tela"]["altezza"]
    cl, ct, cr, cb = G["crop"]
    x = rgba[ct:cb, cl:cr]
    nw, nh = G["nuova"]
    if (nw, nh) != (x.shape[1], x.shape[0]):
        x = _ridimensiona_rgba(x, nw, nh)
    ox, oy = G["pad"] - G["L"], G["pad"] - G["T"]           # dove va l'angolo del documento ridimensionato
    a = x[..., 3]
    ys, xs = np.nonzero(a > 0)                               # solo il riquadro con pixel, ritagliato alla tela
    x0, y0 = max(int(xs.min()), -ox), max(int(ys.min()), -oy)
    x1, y1 = min(int(xs.max()) + 1, W - ox), min(int(ys.max()) + 1, H - oy)
    return x[y0:y1, x0:x1].astype(np.float32), ox + x0, oy + y0


def mappa_punto(G, x, y):
    """Coordinate del documento (misura PSD) -> coordinate della tela finale."""
    cl, ct = G["crop"][:2]
    return (x - cl) * G["sx"] + G["pad"] - G["L"], (y - ct) * G["sy"] + G["pad"] - G["T"]


# ================================================================== ombra che segue la base
def leggi_sagoma(sag, G):
    """leggiSagoma: copia ridotta (lato lungo 640) della sagoma già sulla tela finale. Restituisce S."""
    B = _bbox(sag)
    l, t = mappa_punto(G, B["l"], B["t"])
    r, b = mappa_punto(G, B["r"], B["b"])
    lf, tf = max(0, math.floor(l)), max(0, math.floor(t))
    rf, bf = math.ceil(r), math.ceil(b)
    s = min(1, LATO_PROFILO / max(rf - lf, bf - tf))
    nw = max(8, round((rf - lf) * s))
    nh = max(1, round((bf - tf) * nw / (rf - lf)))
    crop = sag[B["t"]:B["b"], B["l"]:B["r"]].astype(np.uint8) * 255
    img = Image.fromarray(crop).resize((nw, nh), Image.BILINEAR)
    grigio = 255 - np.asarray(img).astype(np.float64) / 255 * (255 - OMBRA_COLORE)
    return {"w": nw, "h": nh, "scuro": grigio < 128, "ox": lf, "oy": tf, "sx": nw / (rf - lf), "sy": nh / (bf - tf),
            "B": {"l": l, "t": t, "r": r, "b": b, "w": r - l, "h": b - t}}


def pezzi_sagoma(S):
    """pezziSagoma: pezzi 8-connessi e, per ognuno, fondo, cima e pieni di ogni colonna."""
    w, h, sc = S["w"], S["h"], S["scuro"]
    runs, padre, inizio = [], [], []

    def radice(a):
        while padre[a] != a:
            padre[a] = padre[padre[a]]
            a = padre[a]
        return a

    for y in range(h):
        riga = sc[y]
        da = len(runs)
        d = np.diff(np.concatenate(([0], riga.astype(np.int8), [0])))
        for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0] - 1):
            padre.append(len(runs)); runs.append((y, int(a), int(b)))
        inizio.append(da)
        if y > 0:
            j, k = inizio[y - 1], da
            while j < da and k < len(runs):
                A, C = runs[j], runs[k]
                if A[2] + 1 >= C[1] and C[2] + 1 >= A[1]:
                    ra, rc = radice(j), radice(k)
                    if ra != rc:
                        padre[rc] = ra
                if A[2] < C[2]:
                    j += 1
                else:
                    k += 1
    mappa, pezzi = {}, []
    for i in range(len(runs) - 1, -1, -1):
        y, a, b = runs[i]
        rid = radice(i)
        p = mappa.get(rid)
        if p is None:
            p = mappa[rid] = {"x0": a, "x1": b, "y0": y, "y1": y, "area": 0, "fondo": {}, "cima": {}, "pieni": {}}
            pezzi.append(p)
        p["area"] += b - a + 1
        p["x0"], p["x1"], p["y0"] = min(p["x0"], a), max(p["x1"], b), min(p["y0"], y)
        for x in range(a, b + 1):
            if x not in p["fondo"]:
                p["fondo"][x] = y; p["pieni"][x] = 0
            p["cima"][x] = y
            p["pieni"][x] += 1
    pezzi.sort(key=lambda q: -q["area"])
    return pezzi


def pende_sopra(p, g):
    sopra = tot = 0
    soglia = 0.05 * (g["y1"] - g["y0"] + 1)
    for x in range(max(p["x0"], g["x0"]), min(p["x1"], g["x1"]) + 1):
        if x not in p["fondo"] or x not in g["fondo"]:
            continue
        tot += 1
        if p["fondo"][x] < g["fondo"][x] - soglia:
            sopra += 1
    return tot > 0 and sopra >= 0.5 * tot


def pavimento_pezzo(p, S):
    n = p["x1"] - p["x0"] + 1
    X = [S["ox"] + (p["x0"] + i + 0.5) / S["sx"] for i in range(n)]
    Y = [S["oy"] + (p["fondo"][p["x0"] + i] + 1) / S["sy"] for i in range(n)]
    P = {"X": X, "Y": Y, "F": [None] * n, "colonna": 1 / S["sx"], "alt": (p["y1"] - p["y0"] + 1) / S["sy"],
         "larg": n / S["sx"], "inclinato": False, "punte": 0}
    r = max(1, round(n * 0.006))
    e = [min(Y[max(0, i - r):min(n - 1, i + r) + 1]) for i in range(n)]
    Yh = []
    for i in range(n):
        mx = max(e[max(0, i - r):min(n - 1, i + r) + 1])
        if Y[i] - mx > 0.08 * P["alt"]:
            Yh.append(mx); P["punte"] += 1
        else:
            Yh.append(Y[i])
    Hc = []
    for i in range(n):
        while len(Hc) >= 2:
            a, b = Hc[-2], Hc[-1]
            if (X[b] - X[a]) * (Yh[i] - Yh[a]) - (Yh[b] - Yh[a]) * (X[i] - X[a]) >= 0:
                Hc.pop()
            else:
                break
        Hc.append(i)
    F = P["F"]
    win, tol = max(2, round(n * 0.008)), 0.004 * P["alt"]

    def sopra(v):
        m = {"alto": 0, "pieno": 0}
        for q in range(max(0, v - 1), min(n - 1, v + 1) + 1):
            x = p["x0"] + q
            alto = p["fondo"][x] - p["cima"][x] + 1
            if alto > 0 and p["pieni"][x] / alto >= m["pieno"]:
                m = {"alto": alto / S["sy"], "pieno": p["pieni"][x] / alto}
        return m

    def appoggio(v):
        m = sopra(v)
        if m["pieno"] < 0.6 or m["alto"] < 0.25 * P["alt"]:
            return False
        if v == 0 or v == n - 1:
            return True
        for q in range(max(0, v - win), min(n - 1, v + win) + 1):
            if Yh[q] > Yh[v] + tol:
                return False
        return True

    devMin = 0.02 * P["alt"] + 2 / S["sy"]

    def riempi(a, b):
        for t in range(a, b):
            u, v = Hc[t], Hc[t + 1]
            ddx = max(X[v] - X[u], 1e-6)
            for q in range(u, v + 1):
                F[q] = Yh[u] + (Yh[v] - Yh[u]) * (X[q] - X[u]) / ddx

    def salto(da, verso):
        v = len(Hc) - 1 if verso > 0 else 0
        while v != da:
            a, b = min(da, v), max(da, v)
            ia, ib = Hc[a], Hc[b]
            dx = max(X[ib] - X[ia], 1e-6)
            dy = Yh[ib] - Yh[ia]
            pd = abs(dy) / dx
            ok = pd <= PENDENZA_MAX
            devMax = devMin + 0.02 * math.sqrt(dx * dx + dy * dy)
            t = a + 1
            while t < b and ok:
                if Yh[Hc[t]] - (Yh[ia] + dy * (X[Hc[t]] - X[ia]) / dx) > devMax:
                    ok = False
                t += 1
            disteso = dx >= 0.9 * P["larg"]
            if ok and pd > 0.04 and (dx < 0.12 * P["larg"] or not (disteso or appoggio(Hc[v]))):
                ok = False
            if ok:
                if pd > 0.04:
                    P["inclinato"] = True
                riempi(a, b)
                return v
            v -= verso
        return -1

    jMin = 0
    for j in range(1, len(Hc)):
        if Yh[Hc[j]] > Yh[Hc[jMin]]:
            jMin = j
    F[Hc[jMin]] = Yh[Hc[jMin]]
    jj = jMin
    while jj < len(Hc) - 1:
        v2 = salto(jj, 1)
        if v2 < 0:
            break
        jj = v2
    jj = jMin
    while jj > 0:
        v2 = salto(jj, -1)
        if v2 < 0:
            break
        jj = v2
    basso = max(Yh)
    sx = -1
    for i in range(n + 1):
        if i < n and F[i] is None:
            continue
        if i - sx > 1:
            for j in range(sx + 1, i):
                if sx < 0 and i >= n:
                    F[j] = basso
                elif sx < 0:
                    F[j] = F[i]
                elif i >= n:
                    F[j] = F[sx]
                else:
                    pend2 = abs(F[i] - F[sx]) / max(X[i] - X[sx], 1e-6)
                    F[j] = (F[sx] + (F[i] - F[sx]) * (X[j] - X[sx]) / (X[i] - X[sx])) if pend2 <= PENDENZA_MAX \
                        else (F[sx] if j - sx <= i - j else F[i])
        sx = i
    return P


def _semplifica(l):
    if len(l) < 3:
        return l
    out = [l[0]]
    for i in range(1, len(l) - 1):
        a, b, c = out[-1], l[i], l[i + 1]
        dx, dy = c[0] - a[0], c[1] - a[1]
        L = math.hypot(dx, dy)
        if L > 0 and abs((b[0] - a[0]) * dy - (b[1] - a[1]) * dx) / L < 0.3:
            continue
        out.append(b)
    out.append(l[-1])
    return out


def poligoni_fascia(P, perc, minPx, maxPx, s, largX, scarto):
    n = len(P["X"])
    banda = limita(P["alt"] * perc, minPx, maxPx)
    D, a, b, poli = [], -1, -1, []
    for i in range(n):
        d = max(0, P["F"][i] - P["Y"][i])
        D.append(d if d <= banda else -1)
        if D[i] >= 0:
            if a < 0:
                a = i
            b = i
    if a < 0:
        return poli
    cx, kx, mezza = (P["X"][a] + P["X"][b]) / 2, largX / 100, P["colonna"] / 2
    xx = lambda v: round((cx + (v - cx) * kx) * 10) / 10
    yy = lambda v: round(v * 10) / 10
    i = 0
    while i < n:
        if D[i] < 0:
            i += 1
            continue
        da = i
        while i < n and D[i] >= 0:
            i += 1
        fino, sotto, sopra = i - 1, [], []
        for c in range(da, fino + 1):
            E = P["F"][c] - s * D[c] + scarto
            T = P["F"][c] - s * banda + scarto
            if c == da:
                sotto.append((xx(P["X"][c] - mezza), yy(E))); sopra.append((xx(P["X"][c] - mezza), yy(T)))
            sotto.append((xx(P["X"][c]), yy(E))); sopra.append((xx(P["X"][c]), yy(T)))
            if c == fino:
                sotto.append((xx(P["X"][c] + mezza), yy(E))); sopra.append((xx(P["X"][c] + mezza), yy(T)))
        punti = _semplifica(sotto) + list(reversed(_semplifica(sopra)))
        if len(punti) >= 3:
            poli.append(punti)
    return poli


def _livello_da_poligoni(poligoni, W, H, sfoc):
    """Riempimento a 18 dei poligoni (con antialias, come la selezione di Photoshop) e sfocatura gaussiana.
    Restituisce l'alfa 0..1 della tela intera (il colore è sempre 18)."""
    if not poligoni:
        return None
    xs = [p[0] for pl in poligoni for p in pl]; ys = [p[1] for pl in poligoni for p in pl]
    m = int(math.ceil(sfoc * 3)) + 4
    l, t = max(0, int(min(xs)) - m), max(0, int(min(ys)) - m)
    r, b = min(W, int(max(xs)) + m + 1), min(H, int(max(ys)) + m + 1)
    if r <= l or b <= t:
        return None
    k = 4                                                # sovracampionamento per l'antialias
    im = Image.new("L", ((r - l) * k, (b - t) * k), 0)
    dr = ImageDraw.Draw(im)
    for pl in poligoni:
        dr.polygon([((x - l) * k, (y - t) * k) for x, y in pl], fill=255)
    im = im.resize((r - l, b - t), Image.BOX)
    im = im.filter(ImageFilter.GaussianBlur(sfoc))
    return np.asarray(im).astype(np.float32) / 255, l, t


def crea_ombra_segue(sag, G, avvisi):
    W, H = CFG["tela"]["larghezza"], CFG["tela"]["altezza"]
    k = math.sqrt(W * H) / RIF
    f = limita(CFG["ombra"]["intensita"], 0, 200) / 100
    S = leggi_sagoma(sag, G)
    pezzi = pezzi_sagoma(S)
    if not pezzi:
        return None, {}
    g = pezzi[0]
    gruppo = len(pezzi) > 1 and pezzi[1]["area"] >= 0.25 * g["area"]
    scelti = [p for p in pezzi if p["area"] >= 0.03 * g["area"] and (p is g or gruppo or not pende_sopra(p, g))]
    poliD, poliC, suolo, inclinata, punte = [], [], -1e9, False, 0
    for p in scelti:
        P = pavimento_pezzo(p, S)
        offD = limita(P["alt"] * 0.0030, 2 * k, 14 * k)
        offC = limita(P["alt"] * 0.0012, 0, 6 * k)
        poliD += poligoni_fascia(P, ST["dB"], 80 * k, 1400 * k, ST["dSY"] / 100, ST["dSX"], offD)
        poliC += poligoni_fascia(P, ST["cB"], 35 * k, 520 * k, ST["cSY"] / 100, ST["cSX"], offC)
        suolo = max(suolo, max(P["F"]))
        inclinata |= P["inclinato"]
        punte += P["punte"]
    B = S["B"]
    dimRif = max(B["w"], B["h"])
    sf = {"d": limita(dimRif * 0.010 * ST["mD"], ST["dBmin"] * k, ST["dBmax"] * k),
          "c": limita(dimRif * 0.0038 * ST["mC"], ST["cBmin"] * k, ST["cBmax"] * k)}
    d = _livello_da_poligoni(poliD, W, H, sf["d"])
    if d is None:
        return None, {}
    c = _livello_da_poligoni(poliC, W, H, sf["c"])
    if punte:
        avvisi.append("Una parte sottile pende sotto la base: l'ombra la ignora.")
    livelli = [d + (min(100, ST["dO"] * f) / 100,)]
    if c is not None:
        livelli.append(c + (min(100, ST["cO"] * f) / 100,))
    return livelli, {"suolo": round(suolo), "sfocatura": round(sf["d"]), "pezzi": len(scelti), "inclinata": inclinata,
                     "poligoniDiffusa": poliD, "poligoniContatto": poliC}


# ================================================================== livelli colore BORIN
def _lum(rgb):                                           # luminosità usata dalla mappa sfumatura (Rec. 601)
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


GRAD = [(0.0, (0x20, 0x2a, 0x3f)), (2173 / 4096, (0x35, 0x78, 0xa3)), (1.0, (0xea, 0xe8, 0xe9))]


def mappa_sfumatura(rgb):
    x = _lum(rgb)
    out = np.zeros_like(rgb)
    for (p0, c0), (p1, c1) in zip(GRAD, GRAD[1:]):
        sel = (x >= p0) & (x <= p1)
        u = (x[sel] - p0) / (p1 - p0)
        u = u * u * (3 - 2 * u)                          # «Uniforme» al 100 %: transizione morbida fra le soste
        for ch in range(3):
            out[..., ch][sel] = (c0[ch] + (c1[ch] - c0[ch]) * u) / 255
    return out


def luce_soffusa(base, sopra):                           # Soft Light di Photoshop
    return np.where(sopra <= 0.5, 2 * base * sopra + base * base * (1 - 2 * sopra),
                    2 * base * (1 - sopra) + np.sqrt(base) * (2 * sopra - 1))


def _tonalita(rgb):
    mx, mn = rgb.max(axis=-1), rgb.min(axis=-1)
    d = mx - mn
    h = np.zeros_like(mx)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    nz = d > 1e-9
    hr = nz & (mx == r); hg = nz & (mx == g) & ~hr; hb = nz & ~hr & ~hg
    h[hr] = ((g - b)[hr] / d[hr]) % 6
    h[hg] = (b - r)[hg] / d[hg] + 2
    h[hb] = (r - g)[hb] / d[hb] + 4
    return h * 60, d


def tonalita_saturazione(rgb, C):
    """Due intervalli come nell'azione: Ciani (135, 165, 195, 225) e Blu (195, 225, 255, 285), +sat/+lum."""
    h, croma = _tonalita(rgb)
    out = rgb.copy()
    for (a, b, c, d), sat, lum in (((135, 165, 195, 225), C["cianiSat"], C["cianiLum"]),
                                   ((195, 225, 255, 285), C["bluSat"], C["bluLum"])):
        hh = np.where(h < a - 60, h + 360, h)
        w = np.clip(np.minimum((hh - a) / (b - a), (d - hh) / (d - c)), 0, 1) * (croma > 1e-9)
        sel = np.nonzero(w > 0)[0]                           # solo i pixel ciano o blu
        if not len(sel):
            continue
        o, ww = out[sel], w[sel][:, None]
        if sat:
            grigio = (o.max(axis=-1, keepdims=True) + o.min(axis=-1, keepdims=True)) / 2
            o = np.clip(grigio + (o - grigio) * (1 + (sat / 100) * ww), 0, 1)
        if lum:
            o = o + (1 - o) * (lum / 100) * ww
        out[sel] = o
    return np.clip(out, 0, 1)


def livelli_colore(rgb):
    C = CFG["colore"]
    if C["mappa"]:
        op = C["mappaOpacita"] / 100
        rgb = rgb + (luce_soffusa(rgb, mappa_sfumatura(rgb)) - rgb) * op
    if C["tonalita"]:
        rgb = tonalita_saturazione(rgb, C)
    return rgb


# ================================================================== elabora
def elabora(tipo, scelta, uscite, avvisi=None, anteprima=None):
    """uscite = {'jpg': percorso, 'png': percorso, 'webp': percorso} (quelli che servono);
    anteprima = PNG piccolo su bianco per l'esito nell'app."""
    avvisi = [] if avvisi is None else avvisi
    R = {"avvisi": avvisi, "uscite": []}
    doc = componi_armadio(tipo, scelta)                               # la «copia unita» del configuratore
    sag = crea_sagoma(doc[..., 3], avvisi)
    if CFG["ombra"]["togliResidui"]:
        sag, _ = togli_residui(sag, avvisi)
    box = _bbox(sag)
    G = geometria(doc.shape[1], doc.shape[0], box)
    ogg, ox, oy = metti_sulla_tela(doc, G)
    W, H = CFG["tela"]["larghezza"], CFG["tela"]["altezza"]
    ombra, info = crea_ombra_segue(sag, G, avvisi)
    # Si lavora solo nel riquadro occupato da oggetto e ombre: fuori la tela resta trasparente.
    rett = [(ox, oy, ox + ogg.shape[1], oy + ogg.shape[0])] + [(l, t, l + a.shape[1], t + a.shape[0]) for a, l, t, _ in (ombra or [])]
    L0, T0 = max(0, min(r[0] for r in rett)), max(0, min(r[1] for r in rett))
    R0, B0 = min(W, max(r[2] for r in rett)), min(H, max(r[3] for r in rett))
    zona = np.zeros((B0 - T0, R0 - L0, 4), np.float32)
    for alfa, l, t, op in (ombra or []):                              # sotto l'oggetto, in Moltiplica
        liv = np.empty(alfa.shape + (4,), np.float32)
        liv[..., :3] = OMBRA_COLORE / 255
        liv[..., 3] = alfa * op
        _fondi(zona, liv, l - L0, t - T0, "multiply")
    _fondi(zona, ogg, ox - L0, oy - T0, "normal")
    piena = zona[..., 3] > 0                                          # i livelli di regolazione in cima
    zona[..., :3][piena] = livelli_colore(zona[..., :3][piena])
    tela = np.zeros((H, W, 4), np.uint8)
    tela[T0:B0, L0:R0] = (np.clip(zona, 0, 1) * 255 + 0.5).astype(np.uint8)
    R["scala"] = round(G["s"], 3)
    R["ombra"] = {k: v for k, v in info.items() if not k.startswith("poligoni")}
    salva(tela, uscite, R)
    if anteprima:
        img = Image.fromarray(tela, "RGBA")
        img.thumbnail((480, 480), Image.LANCZOS)
        fondo = Image.new("RGB", img.size, (255, 255, 255))
        fondo.paste(img, mask=img.split()[3])
        fondo.save(anteprima)
    return R


def salva(tela, uscite, R):
    dpi = (CFG["tela"]["dpi"],) * 2
    rgba8 = Image.fromarray(tela, "RGBA")                   # tela: uint8 RGBA
    for fmt, p in uscite.items():
        p = Path(p)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.stem + ".tmp" + p.suffix)
        if fmt == "png":
            rgba8.save(tmp, "PNG", dpi=dpi, compress_level=6)
        elif fmt == "webp":
            rgba8.save(tmp, "WEBP", quality=CFG["export"]["webpQualita"], method=4)
        elif fmt == "jpg":
            bianco = Image.new("RGB", rgba8.size, (255, 255, 255))
            bianco.paste(rgba8, mask=rgba8.split()[3])
            # qualità 10 di Photoshop (scala 0–12) ≈ 92 nella scala 0–100 delle librerie
            bianco.save(tmp, "JPEG", quality=92, dpi=dpi, subsampling=0, optimize=True)
        else:
            continue
        tmp.replace(p)
        R["uscite"].append({"formato": fmt.upper(), "percorso": str(p)})


if __name__ == "__main__":
    import argparse, time
    ap = argparse.ArgumentParser()
    ap.add_argument("tipo"); ap.add_argument("uscita")
    ap.add_argument("--scelta", default="{}"); ap.add_argument("--colore"); ap.add_argument("--vuoto", action="store_true")
    ap.add_argument("--formati", default="png")
    a = ap.parse_args()
    t0 = time.time()
    r = elabora(a.tipo, {"opzioni": json.loads(a.scelta), "colore": a.colore, "contenuto": not a.vuoto},
                {f: a.uscita + "." + f for f in a.formati.split(",")})
    print(json.dumps(r, ensure_ascii=False, indent=1), f"\n{time.time() - t0:.1f} s")
