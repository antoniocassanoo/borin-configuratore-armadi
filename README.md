<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/immagini/banner-scuro.png">
  <img alt="BORIN Configuratore armadi: componi l'armadio spogliatoio e scarica l'immagine e-commerce pronta, senza Photoshop" src="docs/immagini/banner-chiaro.png" width="100%">
</picture>

# BORIN Configuratore armadi

Componi l'armadio spogliatoio BORIN (singolo, doppio o triplo) e scarica l'immagine e-commerce pronta. **Senza Photoshop.**

## Scarica l'app

<a href="https://github.com/antoniocassanoo/borin-configuratore-armadi/releases/download/app-v0.1.0/BORIN-Configuratore-armadi-Windows.zip"><img alt="Scarica l'app per Windows" src="docs/immagini/scarica-windows.png" width="420"></a>

**[BORIN-Configuratore-armadi-Windows.zip](https://github.com/antoniocassanoo/borin-configuratore-armadi/releases/download/app-v0.1.0/BORIN-Configuratore-armadi-Windows.zip)** · Windows 10 e 11 · nello zip ci sono l'app e il riepilogo
[«Cosa fa il Configuratore armadi»](docs/riepilogo/Cosa%20fa%20il%20Configuratore%20armadi.pdf) (PDF, 4 pagine).
Il recap in breve, da leggere qui su GitHub: [docs/recap.md](docs/recap.md).

1. Scarica lo zip con il pulsante qui sopra.
2. Clic destro sullo zip › **Estrai tutto**. Metti «BORIN Configuratore armadi» sul Desktop o in una cartella tua.
3. Doppio clic su **BORIN Configuratore armadi**. Non si installa niente: l'app si apre nella sua finestra.
   La prima volta Windows può scrivere «Windows ha protetto il PC»: **Ulteriori informazioni › Esegui comunque**.

**Si aggiorna da sola.** A ogni apertura controlla qui se è uscita una versione nuova. Se c'è, in alto compare
**Aggiorna adesso**: l'app scarica la versione nuova, controlla che sia integra, la mette al posto di quella vecchia e
si riapre. Si può controllare anche a mano: scheda Info › Aggiornamenti.

Sul Mac l'app per ora non c'è: si usa il [pannello per Photoshop](#il-pannello-per-photoshop).

## Come funziona

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/immagini/come-funziona-scuro.png">
  <img alt="1 Scegli l'armadio, 2 scegli i dettagli, 3 crea l'immagine" src="docs/immagini/come-funziona-chiaro.png" width="100%">
</picture>

1. **Scegli l'armadio**: singolo, doppio o triplo, in uno degli 11 colori della tabella MTS HPL.
2. **Scegli i dettagli**: scomparti inferiori, base e serratura. L'anteprima cambia subito.
3. **Crea l'immagine**: pochi secondi, con il nome del file già scritto. «Tutte le combinazioni» le crea tutte in fila.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/immagini/app-scuro.png">
  <img alt="La finestra dell'app: tipo, colore, scomparti, base e serratura con l'anteprima dell'armadio" src="docs/immagini/app-chiaro.png" width="100%">
</picture>

## Che cosa esce

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/immagini/colori-scuro.png">
  <img alt="Lo stesso armadio doppio in sei colori: bianco, giallo, verde, azzurro, blu e rosso" src="docs/immagini/colori-chiaro.png" width="100%">
</picture>

- **Tela 5120 × 5120 pixel a 300 DPI**, armadio al 60 % e centrato, ombra morbida che segue la base, colore BORIN:
  le stesse regole di BORIN Batch per le foto del sito.
- **JPG** su fondo bianco, **PNG** e **WebP** trasparenti.
- **Nome automatico**, per esempio «Armadio Doppia Anta - Rosso RAL 3001 - Serratura Pomolo - Base Perimetrale - Scarpe 2 Paia».
- **27 combinazioni** per tipo e colore: 891 immagini diverse in tutto.

## Il pannello per Photoshop

La versione di prima, dentro Photoshop 2022 (23.0) o successivo, su Mac e Windows. Serve a chi vuole anche il PSD a
livelli per ritoccare.

- **Mac**: [BORIN-Configuratore-Mac.zip](https://github.com/antoniocassanoo/borin-configuratore-armadi/releases/latest/download/BORIN-Configuratore-Mac.zip)
- **Windows**: [BORIN-Configuratore-Windows.zip](https://github.com/antoniocassanoo/borin-configuratore-armadi/releases/latest/download/BORIN-Configuratore-Windows.zip)

1. Estrai lo zip, chiudi Photoshop e fai doppio clic su **Installa BORIN Configuratore**. Quando la finestra scrive «Fatto», premi un tasto.
2. In Photoshop: **Finestra › Estensioni (precedenti) › BORIN Configuratore**.
3. Alla prima apertura il pannello scarica da solo i tre progetti PSD (circa 65 MB).

Se il sistema blocca l'installatore: sul Mac clic destro › Apri › Apri (su macOS 15 anche Impostazioni di Sistema ›
Privacy e sicurezza › «Apri comunque»); su Windows «Ulteriori informazioni › Esegui comunque».
Anche il pannello si aggiorna da solo, PSD compresi.

## Per chi lo sviluppa

- **App**: `app/` (motore `motore.py`, server `server.py`, pagina `web/`), piano e comandi in [app/PIANO.md](app/PIANO.md).
  Collaudi in `app/test/`. Versione nuova: `python app/pubblica_app.py 0.1.1 "novità|altra"`.
- **Pannello**: note tecniche, struttura dei PSD e pubblicazione in [LEGGIMI-SVILUPPO.md](LEGGIMI-SVILUPPO.md).
- **Grafiche e riepilogo PDF**: `docs/grafiche/` (`campioni.py`, `schermate.py`, `crea_grafiche.py`).
