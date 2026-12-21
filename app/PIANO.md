# BORIN Configuratore armadi · app a sé stante (senza Photoshop)

Richieste dell'utente (21/12/2026), in ordine:
1. «fai anche una versione "app" che sia esterna a photoshop»;
2. «me lo colleghi a photocraft?»;
3. «non serve il motore photocraft»;
4. «fammi intanto un app a se stante che faccia in modo di configurarsi l'armadio come si vuole».

## Stato: versione 0.1.0 pubblicata su GitHub, con aggiornamento automatico (21/12)
- Dal 21/12 sera l'app sta **nel repository** (`configuratore/app/`), non più accanto.
- Download per i colleghi: release `app-v0.1.0`, file `BORIN-Configuratore-armadi-Windows.zip` (l'exe e il PDF
  `docs/riepilogo/Cosa fa il Configuratore armadi.pdf`). Il README lo mette come primo link.
- **Aggiornamento a distanza** (`server.py › Aggiornamento`): a ogni apertura chiede a GitHub le release `app-v*`.
  - Se ce n'è una più nuova, compare la barra «È uscita la versione… · Aggiorna adesso».
  - L'app scarica `BORIN-Configuratore-armadi.exe`, controlla sha256 e byte con `aggiornamento-app.json` e rinomina
    l'exe in uso in `.vecchio`. Poi mette quello nuovo al suo posto e lo avvia con `--attendi <pid>`, chiude la
    finestra ed esce. L'exe nuovo aspetta, riapre la finestra e cancella `.vecchio`.
  - Le release `v*` restano del pannello e sono le «latest»: l'app non è mai «latest».
  - Collaudo: `test/prova_aggiornamento.py`, con un GitHub finto che contiene anche una release del pannello da
    ignorare. Tutto OK il 21/12, anche con la finestra vera.
- Corretta la vista grande (clic sull'anteprima):
  - lo stile di BORIN Batch dava il fondo bianco alle immagini della lente, e ogni pezzo diventava un rettangolo:
    gambe e scarpe coperte, tetto a riquadro. La riga di correzione è in `estensione/.../armadi.css`;
  - le pareti si colorano con una maschera CSS e non più con il filtro SVG.

## Versione 0.1.0 (21/12, prima della pubblicazione)
`Desktop\BORIN Configuratore armadi.exe` (36 MB) e collegamento nel menu Start.
- Al doppio clic si apre una finestra di Edge in modalità app, con un profilo suo, e un server locale su 127.0.0.1:47110.
- Chiudendo la finestra, l'app si spegne. Un secondo doppio clic riapre la finestra sull'app già accesa.
- **Scheda d'ordine del pannello 1.1**, con la stessa grafica (borin.css, armadi.css, Gotham, intro col logo):
  - tipo e colore delle pareti (11 colori MTS HPL);
  - scomparti (con la casella «con le scarpe dentro»), base e serratura, ogni opzione con il suo dettaglio;
  - anteprima dal vivo con i pezzi impilati;
  - nome del file automatico, uguale al pannello;
  - cartella, formati (JPG, PNG, WebP) e ordine delle cartelle (per formato, per armadio, tutti insieme);
  - «Crea l'immagine» e «Tutte le combinazioni» (con «Ferma dopo questa»), esito con l'anteprima.
- **Motore** `motore.py`: è BORIN Batch 8.1 rifatto in Python, preset «Già scontornata», con le funzioni chiamate come
  in `borin_motore.jsx`.
  - Passaggi: composizione dai pezzi, sagoma, residui, tela 5120 × 5120 a 300 DPI, armadio al 60 %, correzione Y 40,
    margine 16, ombra che segue la base, mappa «BORIN 26» in luce soffusa al 15 %, tonalità/saturazione su ciani e
    blu +10/+10, poi JPG su bianco, PNG e WebP trasparenti.
  - Tempo: circa 5 s per immagine (prima 38 s; ottimizzato lavorando solo sul riquadro occupato: risultato uguale
    entro 1 livello).
- Collaudi: `test/sonda.py` (Edge senza finestra, clic veri): 10 controlli, «TUTTO OK» sia col server sia con l'exe.
  Controllati da vicino pomoli, gambe e ombra del doppio rosso. Doppio clic vero: finestra aperta, server vivo,
  app chiusa insieme alla finestra.

## Da sapere
- I pezzi vengono dai PSD dell'utente: `strumenti/estrai_pezzi.py` (venv psd-tools) → `dati/<tipo>/` più
  `struttura.json`. Se i PSD cambiano: rilanciare l'estrattore, poi `win/crea-exe.ps1`.
  - Controllo: ricomposti come Photoshop, coincidono con l'immagine unita dei PSD entro 2 livelli.
- `monta.py` copia logo, stile, Gotham, `armadi.json` e `colori.json` dall'estensione: la fonte resta una sola.
- Impostazioni e anteprime in `%APPDATA%\BORIN\Configuratore armadi app\`, errori in `errori.log`.
- PhotoCraft: la sonda (`strumenti/sonda_photocraft.py`) ha dimostrato che apre i PSD ed esporta uguale al pixel, ma
  **non si usa come motore** (decisione dell'utente).

## Prossimi passi
1. **Confronto con Photoshop**, il punto più importante: lo stesso armadio esportato dal configuratore 1.1 (Photoshop
   2026 su questo PC, MCP `photoshop_execute_script` con `armadi.jsx` e `borin_motore.jsx`) contro `motore.py`.
   - Da tarare: mappa sfumatura (curva «Uniforme», luminosità usata), tonalità/saturazione (formula di Photoshop),
     sfocatura dell'ombra, qualità JPG e WebP.
   - Oggi sono approssimazioni ragionate: le immagini sono credibili ma non ancora uguali al pixel.
   - (Opus `high`)
2. Prova dell'utente; poi Neon da revisore (XHigh) su `motore.py`, `server.py` (aggiornamento) e `web/app.js`.
2b. **Pannello per Photoshop 1.1.1** con la correzione della vista grande (`armadi.css`): `./pubblica.sh 1.1.1 "…"`
   dal Mac, perché lo script usa `sed -i ''` e `shasum`. Fino ad allora i pannelli installati hanno ancora l'errore.
3. Facoltativi da confermare:
   - «Apri in PhotoCraft», per ritoccare il risultato a livelli;
   - PSD a livelli fra le uscite;
   - versione Mac (.app);
   - aggiornamenti da GitHub.

## Comandi (dalla cartella `configuratore/`)
```
python app/pubblica_app.py 0.1.1 "novità|altra" [--prova]   # versione nuova su GitHub: le app si aggiornano da sole
python app/test/prova_aggiornamento.py <exe vecchio> <exe nuovo> 0.1.1 <cartella> [--finestra]   # collaudo dell'aggiornamento
python app/monta.py                                    # pagina e dati dai sorgenti del pannello
python app/server.py [--porta 47110] [--senza-finestra] # l'app dai sorgenti
python app/motore.py doppio <uscita> --colore #9D1D2D --formati png,jpg --scelta '{"EXTRA 3 · Serratura":"Pomolo"}'
python app/test/sonda.py http://127.0.0.1:47190 <cartella>   # collaudo (websocket-client)
& app\win\crea-exe.ps1 [-Dove <cartella>] [-SenzaCollegamento]   # exe sul Desktop + menu Start
python app/strumenti/estrai_pezzi.py ../progetti app/dati --controllo   # pezzi dai PSD (venv con psd-tools)
```
Venv: `%LOCALAPPDATA%\borin-configuratore-build\venv` (numpy, Pillow, psd-tools, PyInstaller).
