# BORIN Configuratore armadi · recap

L'app compone gli armadi spogliatoio BORIN e prepara le immagini e-commerce pronte da pubblicare, senza Photoshop.
È pensata per chi prepara le immagini dei prodotti.

- **Versione**: app 0.1.0 per Windows 10 e 11, dicembre 2026.
- **Scarica**: [BORIN-Configuratore-armadi-Windows.zip](https://github.com/antoniocassanoo/borin-configuratore-armadi/releases/download/app-v0.1.0/BORIN-Configuratore-armadi-Windows.zip).
  Nello zip ci sono l'app e il PDF «Cosa fa il Configuratore armadi».
- **Pagina**: [github.com/antoniocassanoo/borin-configuratore-armadi](https://github.com/antoniocassanoo/borin-configuratore-armadi)

## Che cosa fa

| | |
|---|---|
| **Compone** | Scegli tipo, colore, scomparti, base e serratura: l'anteprima mostra subito l'armadio con i pezzi scelti. Un clic sull'anteprima la apre in grande. |
| **Prepara** | Crea l'immagine e-commerce finita: 5120 × 5120 pixel, armadio centrato, con ombra e colore BORIN. |
| **Dà il nome** | Scrive da solo il nome del file con tutte le scelte, per esempio «Armadio Doppia Anta - Rosso RAL 3001 - Serratura Pomolo - Base Perimetrale - Scarpe 2 Paia». |
| **Lavora in serie** | «Tutte le combinazioni» crea in fila le 27 immagini di un tipo e di un colore. Si può fermare quando si vuole. |
| **Si aggiorna da sola** | A ogni apertura controlla su GitHub se c'è una versione nuova e la installa con «Aggiorna adesso». |
| **Basta un doppio clic** | Non serve Photoshop e non si installa niente: l'app è un file solo. |

## Come si usa

1. Doppio clic su **BORIN Configuratore armadi**: si apre la finestra dell'app.
2. In **1 Tipo** scegli singolo, doppio o triplo.
3. In **2 Scelte** scegli colore, scomparti inferiori, base e serratura. La casella «Con le scarpe dentro» toglie o
   rimette scarpe e stivali.
4. In **3 Nome e cartella** controlla il nome, scegli dove salvare e in quali formati.
5. Premi **Crea l'immagine**. Quando compare «Fatto», **Apri la cartella** mostra i file.

## Le scelte

| Gruppo | Opzioni |
|---|---|
| Tipo | Singolo (1 anta) · Doppio (2 ante) · Triplo (3 ante) |
| Scomparti inferiori | Scarpe 1 paio · Scarpe 2 paia · Stivali (con o senza il contenuto; senza, il nome finisce con «Vuoto») |
| Base | Piedi tondi · Base perimetrale · Piedini avvitati |
| Serratura | Pomolo · Farfalla · Antiscasso |

Ogni tipo ha **27 combinazioni** per colore (3 × 3 × 3). Con 11 colori e 3 tipi fanno **891 immagini** diverse.

**Colori delle pareti**: 11, dalla tabella colori MTS HPL. Si colorano tetto, fianchi e ante; gli interni restano
bianchi.

| Colore | Codice |
|---|---|
| Bianco | RAL 9016 · MKB0101 |
| Verde | Pantone 368 C · MKCO491 |
| Rosso | RAL 3001 · MKR0361 |
| Giallo | RAL 1003 · MK8601 |
| Grigio scuro | RAL 7024 · MKG0591 |
| Grigio | RAL 7040 · MKG0031 |
| Grigio chiaro | RAL 7035 · MKG0291 |
| Blu | RAL 5023 · MKC0181 |
| Blu | RAL 5015 · MKB0011 |
| Azzurro | Pantone 644 C · MKB0481 |
| Beige | RAL 1015 · MKC0171 |

## Che cosa esce

| | |
|---|---|
| **Tela** | 5120 × 5120 pixel a 300 DPI, con l'armadio centrato al 60 %, come le foto del sito. |
| **Ombra** | Morbida, segue la forma della base: piedi tondi, base perimetrale o piedini avvitati. |
| **Colore BORIN** | La stessa correzione delle foto del sito, come in BORIN Batch. |
| **Formati** | JPG su fondo bianco; PNG e WebP con il fondo trasparente. Se ne sceglie uno, due o tutti e tre. |
| **Cartelle** | Per formato (JPG, PNG, WEBP), per armadio, oppure tutti i file insieme. |

## Da sapere

- La prima volta Windows può scrivere «Windows ha protetto il PC»: **Ulteriori informazioni › Esegui comunque**.
- L'app si apre in una finestra di Microsoft Edge, che c'è già in Windows. Chiudendo la finestra si chiude anche l'app.
- Ricorda le ultime scelte: tipo, cartella, formati e tema chiaro o scuro.
- Le immagini nascono dai PSD ufficiali degli armadi e seguono le regole di BORIN Batch.
- Per gli aggiornamenti tienila sul Desktop o in una cartella tua, dove si può scrivere. Senza internet funziona lo
  stesso, ma non si aggiorna.
- Se qualcosa non va: scheda **Info › Diagnostica**.

## Il pannello per Photoshop

C'è ancora la versione di prima, dentro Photoshop 2022 o successivo, per Mac e Windows. Serve a chi vuole anche il PSD
a livelli da ritoccare, e a chi lavora sul Mac, dove l'app per ora non c'è. Si scarica dalla stessa pagina GitHub e si
aggiorna da solo, PSD compresi.
