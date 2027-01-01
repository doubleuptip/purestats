# PureStats

Archivio statistico di calcio che cresce nel tempo. Raccoglie risultati,
statistiche di squadra, cartellini e dati arbitrali per Premier League e
Serie A, li conserva su Git e li pubblica come sito statico.

Le risposte vanno scritte in **italiano**.

## Struttura

```
scripts/
  fetch_premier.py     Premier League: scarica, unisce, calcola
  fetch_serie_a.py     Serie A: come sopra + designazioni arbitrali
  designazioni.py      Interpreta il testo delle designazioni (solo parsing)
  query.py             Costruisce SQLite dal CSV ed esegue query
data/
  premier_league.csv   Archivio Premier (fonte di verità)
  serie_a.csv          Archivio Serie A (fonte di verità)
  designazioni.txt     Testo incollato a mano, una giornata per blocco
  designazioni_serie_a.json  Designazioni interpretate
docs/
  index.html           Dashboard (pagina unica, nessun build)
  data.json            Statistiche Premier calcolate
  data_serie_a.json    Statistiche Serie A calcolate
.github/workflows/     Due workflow, uno per campionato
```

## Come funziona

1. GitHub Actions esegue gli script su cadenza fissa
2. Gli script scaricano i dati, li uniscono all'archivio **senza duplicati**
3. Ricalcolano tutte le medie e scrivono i JSON in `docs/`
4. Il commit automatico aggiorna GitHub Pages

I CSV in `data/` sono la fonte di verità: sono testo, si versionano bene
e non si corrompono. Il database SQLite viene rigenerato da lì su richiesta
e non va versionato.

## Fonti dati

**football-data.co.uk** — licenza PDDL, nessuna chiave, nessun limite.
URL prevedibili: `mmz4281/<stagione>/<lega>.csv` dove stagione è `2627`
e lega è `E0` (Premier) o `I1` (Serie A).
Il campo `Referee` è popolato per l'Inghilterra, **vuoto per la Serie A**.

**Designazioni arbitrali Serie A** — inserite a mano in `data/designazioni.txt`.
Non sono automatizzabili: il sito della Lega è un'applicazione JavaScript
con endpoint non più validi, il sito AIA blocca gli accessi automatici e usa
URL con identificativi imprevedibili. Sono già stati tentati entrambi.

## Sezione privata Matchup, NFL e College (duelli.html)

- Contesto (scripts/contesto.py): assenze college da CFBDepth (robots consente, solo stato/ruolo/peso, mai le note),
  NFL da ESPN (riserva nflverse injuries, spesso una settimana indietro); meteo NWS + Open-Meteo, effetto del vento
  misurato per campionato (NFL avviso da 15 mph; college nessun effetto sotto 20 mph, sopra solo 14 casi), niente
  meteo in campo neutro (lo stadio non è quello di casa); forza squadre dalle azioni. `aggiorna_contesto.py` rifà solo
  assenze e meteo (workflow update-contesto.yml, ogni ora giovedì-domenica). Percentuali e meteo: misure del 13/11

- Prossimo turno, indici, giocatori chiave e duelli attacco-difesa stanno **solo** in
  `docs/duelli_nfl.dat` e `docs/duelli_college.dat`, cifrati con il secret `DUELLI_PASSWORD`
  e aperti da `docs/duelli.html` con la password (pulsante MATCHUP nel sito; il file resta duelli.html perché il bot ne usa l'indirizzo)
- `fetch_nfl.py` / `fetch_college.py` scrivono questi blocchi in `data/privato_<lega>.json`
  (in .gitignore, mai committato); subito dopo, nello stesso workflow, `fetch_duelli.py <lega>`
  li unisce e li cifra. Il repository è pubblico: nessun dato della sezione in chiaro
- `scripts/reparti.py` calcola i reparti dal play-by-play (nflverse per l'NFL, cfbfastR per il college,
  gratuiti e senza chiave) con le definizioni e le tarature verificate sullo storico 2019–2025: conta solo
  la difesa avversaria; la forma delle ultime 3 partite non è un segnale. Le tarature (TARATURA_*) vanno
  rifatte con lo stesso metodo se cambiano le definizioni
- Punteggio atteso (misura del 14/11, stima 2019–22 e prova 2023–25): fattore campo NFL +1,95 e college +2,96
  (zero in campo neutro: NFL dalla colonna location di nflverse, college da CampoNeutro in data/college.csv),
  totale college corretto di −3,54, margine college dalle norme corrette per le difese affrontate.
  Provate e scartate: correzione avversari ripetuta (SRS, peggiora il college) e z-score dei giocatori
- Cambio password: aggiornare il secret e rilanciare i workflow NFL e College
- College, fonti (dal 14/11/2026): calendario, risultati, campo neutro, linee e tabellini da ESPN
  (`scripts/espn_college.py`, gratis, senza chiave; id partite e nomi squadre uguali a CollegeFootballData).
  CollegeFootballData (1.000 chiamate al mese, chiave condivisa con il bot) solo per SP+ al massimo ogni
  6 giorni (`data/college_sp.json`) e loghi una volta a stagione. Stadi per il meteo: `data/college_stadi.json`
  (nessuna chiamata). Linee chiuse in `data/college_linee.json`; i migliori di ogni partita (scheda pubblica)
  in `data/college_giocatori.json`
- Tabellini college completi (dal 14/11/2026): tutti i giocatori di ogni partita, tutte le tabelle ESPN (passaggi,
  corse, ricezioni, difesa, calci, ritorni), in `data/college_tabellini_<stagione>.json`, una partita per riga
  (`[id ESPN, nome, valori...]` + etichette per categoria). La stagione in corso la aggiorna fetch_college.py
  (partite mancanti e finite da meno di 3 giorni); le passate si scaricano una volta con
  `scripts/storico_tabellini.py 2019-2025` (workflow College lanciato a mano, campo «tabellini_storico»:
  circa 800 richieste ESPN a stagione, gratis). Servono allo storico delle assenze (chi sparisce dal tabellino)
- Bowl e playoff (16/12/2026): tabellini in `data/college_tabellini_<stagione>_postseason.json`, a parte perché ESPN riparte
  da «settimana 1»; li legge solo articoli.py per le cronache. Prima si scartavano: le cronache dei primi due bowl sono saltate

## Charlie Quote (scheda nella pagina Matchup, dal 15/11/2026)

- Nome (29/11/2026, Valerio): lo strumento privato delle quote si chiama «Charlie Quote» nella documentazione, per non
  confonderlo con Charlie Ardenzi, il conduttore virtuale pubblico (sezione «Charlie Ardenzi»). Nel codice e nel sito
  restano i nomi di prima (CHARLIE_BOT, /charlie, td_charlie.py, difesa_charlie.py, la scheda «Charlie» in duelli.html).

- Il prezzo giusto contro la quota del bookmaker italiano, due modalità: Partite (spread, totale, punti di una
  squadra) e Giocatori (prop). Tutto in `docs/duelli.html`, calcolato nel browser sui dati cifrati.
- Partite: probabilità dalla linea del mercato americano (`scripts/mercato.py`: DraftKings dalla lista partite ESPN,
  una richiesta per giro, aggiornata anche ogni ora dal contesto) e dagli scarti risultato − linea 2019-2025
  (`data/charlie_tabelle.json`, Protocollo 8). Il punteggio atteso della scheda Matchup NON entra: contro la linea
  di chiusura non aggiunge informazione. Assenze solo con i numeri del Protocollo 7 (spostamento della linea se non
  si è ancora mossa; indizi QB fresco e ricevitore college), vento solo con l'effetto misurato.
- Linea d'apertura (dal 15/11/2026): dalla stessa voce ESPN (pointSpread.home.open.line, total.over.open.line),
  nessuna chiamata in più. Charlie Quote mostra apertura → ora e, per ogni assenza, se la notizia è probabilmente già nel
  prezzo; spunta da sola «linea non ancora mossa» solo con linea ferma e notizia della settimana (Valerio controlla).
- Prop americane (dal 15/11/2026): `mercato.prop_usa` legge da ESPN («propBets» della casa della linea, di solito
  DraftKings; 1-2 richieste per partita, gratis) la linea principale di yard lanciate/corsa/ricevute, ricezioni e
  tentativi, con l'apertura; id ESPN → gsis da players.csv di nflverse. Principale = la linea presente due volte
  (over e under); con le quote (ESPN BET 2023-25) quella più vicina alla parità. Se i campi bet365 sono vuoti
  Charlie Quote usa questa al 50% (affidabilità B). Niente prop dei difensori su ESPN. Lo storico 2025 ha anche le quote.
- Inattivi (dal 01/12/2026, strada C scelta da Valerio: mai «gioca» dedotto, niente informazioni false al pubblico,
  a Charlie Quote e al bot): `mercato.inattivi` legge la lista della partita ESPN (competitors/<squadra>/roster,
  `rosa_squadra`) solo da 90 minuti prima del via a 30 dopo, a ogni giro (letture più anticipate si buttano);
  `inattivi_ufficiali.ufficiali` cerca nell'RSS del sito ufficiale di ogni squadra l'articolo «inactives» delle
  ultime 5 ore (robots.txt rispettato) e legge le righe «ruolo Nome», riconosciute sul nome completo nella rosa ESPN
  della partita (sc["inattiviUfficiali"]). Elenco solo in immagine: lo legge Gemini (secret GEMINI_API_KEY, piano
  gratuito, modello flash-lite, al massimo 2 immagini per articolo e 20 per giro, ogni articolo provato una volta:
  sc["inattiviProvati"]); vale solo se la lettura è sicura e TUTTI i nomi sono nelle rose, «letto da immagine».
  Senza il secret le immagini non si leggono e resta ESPN come riserva. `applica_inattivi`:
  nell'elenco ufficiale → INATTIVO; elenco ufficiale completo (≥ 5 nomi) → chi era in dubbio/fuori e non c'è diventa
  ATTIVO «Gioca (non è tra gli inattivi ufficiali)»; senza elenco ufficiale ESPN vale solo come riserva per chi è
  segnato, «Inattivo secondo ESPN (non confermato)», e non rende mai ATTIVO nessuno; mai confronto sul solo cognome.
  duelli.html scrive la fonte per squadra (`inattiviNota`). Il bot Radar Assenze 5.9.11 fa lo stesso.
- «Il tuo giudizio» (dal 16/11/2026): comando da −10 a +10 punti di probabilità con il motivo, in tutte le
  modalità; la carta mostra Charlie Quote e Charlie Quote con giudizio; il codice per il bot finisce con
  `_g<p|m><punti><motivo>` (o linea offensiva, a assenze, m meteo, v motivazioni, x altro).
- Giocatori: riferimento bet365.it (linea e quote over/under inserite a mano, senza margine) e forma della
  statistica per spostarsi alla linea italiana (Protocollo 9: affidabilità A yard ricevute, di corsa, ricezioni,
  tentativi di corsa; C yard lanciate e college). Indizio: under yard di corsa NFL. Elenco giocatori in
  `giocatoriProp` (nflverse per l'NFL, tabellini ESPN per il college).
- Le quote italiane (Snai, Sisal, ePlay24, Planetwin365, Lottomatica, Bet365) le inserisce Valerio: non si leggono in
  automatico. Bottone «Registra»: collegamento al bot (secret CHARLIE_BOT con il nome del bot) che tiene il registro
  e controlla esito e linea di chiusura (`/charlie` nel bot). Senza il secret il testo si copia da incollare.
- Difesa NFL (Giocatori → Difesa, solo bet365): `scripts/difesa_charlie.py` calcola per ogni difensore probabilità di
  almeno 0,5 sack (regola bet365), di almeno un intercetto e placcaggi attesi, con le formule del Protocollo 10
  (ritmi di attacco e difesa, andamento atteso dalla linea americana, quota del giocatore; intercetti ×1,28 con il QB
  titolare avversario fuori). Le assenze della linea offensiva NON entrano: sui sack non hanno effetto misurabile.
  Si ricalcola anche ogni ora: se una notizia sposta un numero di 2+ punti resta il valore di prima con il motivo.
  Dal 16/11/2026 la quota sui sack conta anche le pressioni PFR (advstats_week_def via nflverse, `pressioni_nfl`):
  quota = (sack + 0,3·colpi + 1,0·pressioni + 27·media ruolo) / (totale + 27), curva a = 1,05, b = 0,90
  (Protocollo 10, aggiunta: Brier sulla prova 2023-25 da 0,09418 a 0,09289). Le pressioni arrivano circa una
  settimana dopo; nomi abbinati per stagione, settimana, squadra e nome normalizzato.
- Touchdown di un giocatore (Giocatori → Touchdown, NFL, dal 21/11/2026, `scripts/td_charlie.py`): probabilità di
  almeno un touchdown di corsa o su ricezione = 1 − e^(−0,95 · (0,129 · punti attesi − 0,483) · quota del giocatore);
  punti attesi dalla linea americana del momento (nel browser); quota = 0,3 occasioni dentro le 10 yard + 0,3 touchdown
  + 0,4 palloni toccati (stagione; la scorsa pesa 0,3 a partita, da data/td_nfl_<stagione>.json; verso la media del
  ruolo con 2 partite). Misura 2019-2025: Brier prova 0,1592 contro 0,1728 (−7,9%), affidabilità C (ESPN non dà le
  quote dei touchdown: nessun confronto col mercato). Quota italiana a mano, estera facoltativa (margine 8% tolto, pesa
  metà). Raccolta nello stesso passaggio del play-by-play di fetch_duelli. Bot 5.9.10: stat «td», chiude sommando i TD
  di corsa, ricezione e ritorni del tabellino ESPN. A fine stagione salvare data/td_nfl_<stagione>.json.
- Le tabelle si rifanno con `misure/tabelle_charlie.py` (fuori dal repository) quando cambiano le misure.

## Charlie Ardenzi · conduttore virtuale (dal 29/11/2026, scelta di Valerio)

- Personaggio creato con AI e SEMPRE dichiarato (bio «Charlie è il conduttore virtuale di PureStats · personaggio creato con
  AI», sottotitolo nei video, etichetta AI delle piattaforme): AI Act art. 50 dal 2/8/2026, linee guida AGCOM (influencer anche
  tramite personaggi virtuali, #adv). Scheda completa (storia, aspetto e prompt, abbigliamento, voce, valori, format, primo
  copione): https://claude.ai/artifact/7DSyf65yyW5wEEk9THmG1o . Carlo «Charlie» Ardenzi, 31 anni, ex ricevitore, conduttore
  (mai «giornalista»); bianco, capelli neri, occhi celesti, fisico allenato, pelle naturale non ritoccata. Volto scelto il
  29/11 (n. 3 delle prove Gemini: sfumatura corta, barba scura, cicatrice sul sopracciglio DESTRO): ogni immagine nuova si
  fa su Gemini allegando quel volto («same man as in the reference image»).
- Strumenti (29/11/2026, al posto di Higgsfield): immagini con Gemini; voce con ElevenLabs, voce sua creata con Voice Design
  («Uomo medio da podcast», tono da podcast sportivo, usata senza abbassarla; piano a pagamento dal 30/11/2026: uso
  commerciale e API; l'audio fatto prima col piano gratuito resta da attribuire a ElevenLabs); gancio parlato con Hedra via API (develop, portafoglio prepagato in
  dollari, 20 USD caricati il 29/11; Hedra Avatar 9:16 1080p = 6,25 centesimi al secondo, circa 37 centesimi a gancio; si paga
  alla generazione, anche l'anteprima). Partendo da una foto 3:4 Hedra ignora il 9:16: la foto di partenza va fatta già
  verticale (studio podcast, microfono di lato, spazio sopra la testa).
- Reel = gancio Hedra 5-6 s + voce sopra le grafiche PureStats (stemmi, niente loghi) con sottotitoli impressi a 1-3 parole
  e la scritta «Charlie è un conduttore virtuale · creato con AI». Prova del primo reel (Week 12, pubblicato a mano il
  29/11 su Instagram e Facebook con etichetta AI): /home/claude/reel/charlie_reel.py, fuori dal repository finché non si
  automatizza (copione dall'attività programmata, voce ElevenLabs API con i tempi delle parole, Hedra API, montaggio su
  GitHub, proposta su Telegram con i bottoni come gli altri post).
- Sul sito (29/11/2026, scelta di Valerio): pagina statica `docs/charlie.html` (pagine_statiche.pagina_charlie: foto,
  «Trasparenza», storia dichiarata immaginaria, cosa fa, valori, perché un conduttore virtuale, ultimi reel, social), riquadro
  «Contenuti originali · con Charlie» nella Home NFL e College (`charlieH`, prima di «Segui PureStats»; dal 01/12/2026, scelta di
  Valerio, proposta A: l'ultimo contenuto in primo piano e gli altri, al massimo 3, in righe `.ch-riga` nella colonna
  `.ch-lato` a destra su PC, sotto da 1100 px in giù; con più di 4 contenuti «Tutti i video →» verso charlie.html; il
  carosello scorrevole è stato scartato perché con pochi video su PC restava vuoto), paragrafo in Chi siamo. Campo «tipo» in charlie.json: «Il video della week» (lunedì riepilogo, giovedì
  presentazione), «Play of the Week» (martedì), «Leggende» (mercoledì, reel noir che anticipa il racconto: dal 02/12/2026), «Attacco contro Difesa» (venerdì, dal
  04/12/2026: sigla stadio + voce di Charlie sopra duelli, mappe e verdetto dal play-by-play nflverse; link all'anteprima), «Reel».
- Play of the Week (dal 01/12/2026, scelta di Valerio): ogni martedì mattina la giocata più bella della week NFL rifatta da
  noi su una lavagna animata (mai immagini TV: la NFL rivendica anche pochi secondi). Intro di Charlie in studio con la
  lavagna (Hedra, circa 14 s), sigla corta con taglio netto, lavagna sincronizzata sulla voce, chiusura solo voce
  «Alla prossima settimana. Ci vediamo su PureStats.» e dissolvenza. Valerio sceglie la giocata e manda gli screenshot
  (schieramento, snap, traccia, presa); dati da play-by-play nflverse, FTN solo come indizio (sulla W12 sbagliava palla
  contesa e uscita dalla tasca), analisi video scritte quando ci sono. Script fuori dal repository, sul PC di Valerio
  (Charlie\strumenti\lavagna.py e potw_monta.py); procedura nel progetto claude.ai (claude/play_of_the_week.md).
  Dati in `docs/charlie/charlie.json` (reel dal più recente: id, data, occhiello, titolo, copertina in charlie/reel/, url del
  post Instagram); foto in docs/charlie/ (ritratto 4:5, quadrato, campo, anteprima dei link 1200×630). Un reel nuovo = una
  voce in charlie.json (con «articolo» dal 02/12/2026, Valerio: dove continua sul sito, {testo, leggenda|articolo|pagina|vista+lega = elenco degli articoli}; dal 15/12/2026, Valerio: solo se l'articolo
  esiste davvero, altrimenti il campo non si mette;
  nel riquadro della Home è il bottone principale, Instagram secondario; nelle righe il titolo porta lì e il ▶ rosso a Instagram;
  in charlie.html il collegamento sotto ogni reel) + la copertina: pagine-statiche.yml rifà la pagina da solo.
- Filtri delle pagine pubbliche (29/11/2026): «Charlie» da solo è permesso (è il conduttore pubblico, e ci sono giocatori
  veri che si chiamano Charlie); VIETATE e VIETATE_NUOVE fermano solo i nomi dello strumento privato («Charlie Quote»,
  charlie_bot e simili, td_charlie, difesa_charlie).
- Mai: scommesse, quote, Charlie Quote; prodotti per dimagrire o integratori; testimonianze («io lo uso», risultati
  personali); loghi NFL/universitari; persone, squadre o città reali nella sua storia. Sponsor ammessi: abbigliamento,
  attrezzatura, palestre, libri, prodotti PureStats, sempre #adv. Il 21/11 Valerio aveva detto «mai affiliazioni» per il
  sito: per il personaggio le affiliazioni coerenti sono ammesse, tenute separate dal sito.

## Duelli «Uno contro uno» in Matchup (dal 28/11/2026, scelta di Valerio)

- Materiale da leggere a vista, NON entra nelle probabilità di Charlie Quote (Protocollo 13 in misure/: contro il mercato il
  confronto attaccante-difesa non aggiunge nulla; «chi marca chi» non si prevede con dati gratuiti: il difensore
  principale stimato cambia nel 71-73% delle partite, zona 68% nel 2025, participation 2026 non pubblicata in stagione).
- `scripts/duelli_uno.py`: `Raccolta(lega)` si riempie mentre fetch_duelli legge il play-by-play (nessun download in più);
  `partita()` scrive `sc["duelli"]` = reparti (le 4 aree di reparti.py con valori e posizioni + terzi down e zona rossa NFL,
  corretti una volta per gli avversari), squilibri (distanza attacco-difesa ≥ 40% delle squadre, i 3 maggiori), stile
  (azioni a partita, passaggi in 1°-2° down a partita aperta, lanci da 20+ yard NFL) e mappe NFL (3 ricevitori più cercati
  per squadra: quota dei bersagli in 9 zone profondità × lato contro yard per bersaglio concesse dalla difesa lì, con
  posizione, min 8 azioni; RB principale: corse per direzione). College senza mappe né zona rossa né sostituti.
- Sostituti NFL (`sostituti_nfl`, nel contesto orario dopo assenze e inattivi): snap nflverse (snap_counts, fonte PFR,
  solo parte cifrata). Chi è cresciuto di più nelle partite già giocate senza l'assente; se non ce ne sono, il primo dietro
  ai titolari (QB/RB/TE 1, WR 3). Solo assenti con almeno il 25% degli snap.
- duelli.html: `bloccoDuelli` (al posto del vecchio «Tabellone reparti», che resta per i file senza duelli): squilibri in
  vista, poi a tendina «Reparto contro reparto» (barre speculari, lunga = migliore), «Dove gioca, dove concede la difesa»
  (`duMappa`: verde concede, rosso chiude, riquadro rosso = zona più usata, frase che spiega), «Assenze: chi entra»,
  «Stile di gioco». Charlie Quote → Giocatori: «⚔️ Vedi il duello di …» (`apriDuello`) apre la scheda sulla mappa del giocatore.
- Next Gen Stats e copertura (28/11/2026, `arricchisci_nfl`, dopo i duelli in fetch_duelli): NGS nflverse (ngs_receiving,
  ngs_passing, ngs_rushing: riga «settimana 0» = totale ufficiale, altrimenti media pesata; NGS scrive LAR, il resto LA)
  → separazione e cushion sulle mappe dei ricevitori, yard oltre l'atteso per corsa sugli RB, tempo di lancio del QB;
  PFR advstats_week_def (posizioni da players.csv, pfr_id) → «La secondaria avversaria» (i 4 CB/S più cercati: bersagli,
  yard per bersaglio con posizione tra chi ha 20+ bersagli, % completati, TD/INT) e pressioni a partita della difesa
  avversaria in «Quarterback contro pressione». EndZone API e stat-api valutati il 28/11: rivendono nflverse (stat-api a
  pagamento), niente di nuovo.

## Calendario e Matchup (dal 16/11/2026)

- Tema (22/11/2026, scelta di Valerio): scuro per tutti; bottone tondo sole/luna (`tema-btn`, `cambiaTema()`) in alto a
  destra in index, duelli, accesso, privacy e in tutte le pagine statiche (TEMA_TESTA / TEMA_BOTTONE in
  pagine_statiche.py). Script in <head> che mette `data-tema` su <html> prima del disegno; le regole scure hanno il
  prefisso `html:not([data-tema="chiaro"])` (niente più prefers-color-scheme); al cambio parte l'evento «tema»
  (index: aggiornaColori + render). Scelta ricordata in localStorage `purestats_tema`. Il calcio resta col suo stile.
- Stile unico per tutto il sito (calcio compreso): tema `fb` sempre attivo (Inter per il testo, Archivo in chiaro e
  Barlow Condensed in scuro per i titoli, colori --fb-*). Le regole usano `var(--f-testo)` e `var(--f-tit)`; i colori
  nel JavaScript (FLUO, MUTED, ... e i grafici) si leggono dal tema con `aggiornaColori()`. Le misure piccole scritte
  nel codice delle viste del calcio (font-size 8-11px) sono portate a 12-14px dal CSS.

- Menu (23/11/2026, scelta di Valerio): la voce PARTITE si chiama CALENDARIO in tutto il sito (vista interna sempre
  «partite», bottone `n-par`). Nel calcio prende il posto del vecchio CALENDARIO: la stessa vista mostra prima le
  prossime partite (vCalendario, calendario.dat) e sotto i risultati (vPartite); il vecchio bottone `n-cal` è tolto e
  «calendario» porta a «partite».
- Grafica (25/11/2026, scelta di Valerio: A su PC, C su telefono). index.html: `header.testata > .t-barra` con logo,
  interruttore del campionato (`#scelta-lega`, NFL | College; le voci del calcio, `data-calcio`, sul PC stanno nella
  tendina «Calcio ▾» `#lega-piu`/`#lega-tendina`), `nav.t-menu` (stessi id n-…, testo con iniziale maiuscola, attiva
  sottolineata in rosso), `.t-destra` (Matchup `n-due`, Esci `n-esci`, tema); `.sub-lega` sotto la barra. Da 900 px in giù:
  striscia scura con campionati e week (`#t-week`), logo e tema, linea rossa di 3 px; il menu diventa la barra fissa in
  basso (icone SVG `.n-ico` nel codice) con 4 voci principali (`MENU_PRINCIPALI`: football Home, Giornata, Calendario,
  Statistiche; calcio Arbitri, Squadre, Calendario) e «Altro» (`#n-altro`, pannello `#altroVelo` che sale dal basso:
  `apriAltro`, `chiudiAltro`, `sceltaAltro`; si chiude toccando fuori, con Esc o col tasto indietro, voce in cronologia
  con pushState). `aggiornaMenu()` (chiamata da render) mette aria-current, `data-altro` sulle voci che vanno in «Altro»
  e la week. render() sovrascrive className di n-… e lg-…: usare attributi data-, non classi. Contenuto con
  padding-bottom e «torna su» sopra la barra. Bottoni su tre livelli (index e duelli): principale pieno rosso con ombra
  (vid-btn Highlights, h-az a.pieno, gio-azione, su-in-cima; in duelli .ch-azioni button.on, Entra); secondario fondo
  --fb-pill senza bordo, raggio 10, attivo pieno rosso (sottomenu, stagioni, st-seg, st-cat, leg-ruoli/filtri, h-schede,
  h-az, ar-link, st-altri, back, toggle-gio, pie-apri; in duelli tutti i button tranne .top); collegamento testo con «→»
  (linkH, .h-st a, st-mini). Pagine accessorie (duelli, accesso, privacy, pagine statiche, 404): stessa testata da
  `pagine_statiche.testata()` / `TESTATA_STILE` (copiata a mano nelle tre pagine fisse: se cambia, cambiarla anche lì),
  sul telefono senza barra in basso. `con_data` ignora stile e testata (`senza_grafica`): cambiare solo l'aspetto non
  cambia dateModified né la sitemap. In duelli il logo e «Apri il sito» riportano al sito già sbloccato.
- Indirizzo della pagina (27/11/2026): `aggiornaIndirizzo()` (in render, solo football) scrive nella barra la pagina aperta
  con replaceState: `#articolo=`, `#leggenda=`, `#carta=`, `#squadra=` (NFL), `#vista=<vista>` e `&lega=college` (Home college =
  `#lega=college`, Home NFL = nessun #); all'avvio `CAMPIONATO_DAL_LINK` sceglie il campionato. Ricaricando si resta dove
  si era. Il calcio non va mai nell'indirizzo. Articolo dell'altro campionato: ci si sposta da soli solo se aperto da un
  collegamento (`ART_SEGUI`, come `LEG_SEGUI`); se chi legge preme NFL/College l'articolo si chiude e si va all'elenco
  (prima la pagina lo riportava indietro e il bottone sembrava morto). `vai()` chiude articolo e racconto aperti.
- Calendario week per week ordinato per orario d'inizio, con data e ora italiane (`dataIt`, `oraIt`): NFL dall'ora
  della costa est di nflverse, college dall'inizio ESPN in UTC (solo le stagioni lette da ESPN nel giro).
- Matchup: ogni partita è un riquadro chiuso (classe `riquadro`: striscia con i colori delle squadre, bordo,
  testata su fondo diverso). Attenzione: la classe `partita` esiste già per un altro uso.

## Giornata NFL (dal 16/11/2026)

- `scripts/nfl_giornata.py` (Raccolta): legge il play-by-play nflverse nello stesso passaggio di nfl_indici
  (`_riassunto_pbp(..., raccolta)`), nessun download in più. Blocchi in `giornata`: `giocate` (5 attacco e 5 difesa, dal 16/11/2026
  per WPA di chi le fa; difesa = sack, intercetto, fumble recuperato, stop al quarto down, safety; niente special
  team), `squadreSettimana` (EPA/azione corretto con le stime degli indici: attacco = EPA − (media − difesa
  avversaria), difesa = (media + attacco avversario) − EPA concesso), `ultimiDueMinuti` (punti dopo il two-minute
  warning, stagione) e `flag` (penalità accettate per squadra e per capo arbitro, colonna referee dei calendari).
- Le carte delle partite mostrano data e ora italiane (`dataIt`, `oraIt`) anche in Giornata e Prossimo turno.
- College (dal 16/11/2026): cfbfastR arriva circa una settimana dopo, quindi la Giornata college usa il summary ESPN
  già scaricato per i tabellini (`college_giornata.riassunto_partita`, voce «azioni» nell'archivio dei tabellini:
  giocate per probabilità di vittoria ESPN, flag dal boxscore, punti negli ultimi 2 minuti, yard e azioni).
  Squadre della week in yard per azione corrette per l'avversario (non EPA). Le partite già in archivio senza
  «azioni» si rileggono una volta, al massimo 800 per giro (RILETTURE_AZIONI); al cambio di college_giornata.VERSIONE si rileggono, gratis.

- Impaginazione della Giornata (16/11/2026, scelta di Valerio: «A» con la testata di «B»): numeri della week
  (partite, favorite oltre la linea, over/under, sorpresa) e podio delle 3 squadre; tabellone con tutte le partite in
  schede uguali (`schedaTabellone`: niente anteprima grande del video, «▶ Highlights» e momenti nel piede); sotto, le
  sezioni a schede una alla volta (`sezioniGiornata`, `schedaGiornata`): Giocate, Squadre, Leader, Sorprese, Ultimi 2
  minuti, Flag. Sempre a tutta larghezza o in due/tre metà uguali: niente buchi. Tasto «torna su» in tutte le pagine.
- Week già iniziata (27/11/2026, scelta di Valerio): finché la week successiva ha meno di metà partite giocate, la
  Giornata resta sulla precedente e mostra in cima, prima del titolo, la sezione «Week N · già giocate» (`weekIniziata`,
  `.gio-nuova`: stesse schede del tabellone, `schedaTabellone(p, {stagione, settimana})`, in ordine di data, al massimo 6 +
  «Altre N partite nel Calendario →»; linea di separazione sotto). Solo college: la Giornata NFL passa alla week nuova già
  alla prima partita (`nfl_indici.giornata_e_prossima`). Dati: `giornata.iniziata` {stagione, settimana, totale, partite}
  da `college_indici.calcola` (stesse righe `_riga` con linee e highlights, video con `video_college` nello stesso tetto
  di ricerche del giro: `massimo` = MAX_RICERCHE_VIDEO meno quelle già fatte); senza, la pagina usa ultimePartite.
  Le schede del tabellone mostrano «Migliori della partita» (giocatoriCasa/Ospite, `rosa`) quando la partita li ha.
- Indizi di Charlie Quote (16/11/2026), sempre da spuntare, affidabilità C:
  · squadra già fuori dai playoff (NFL, dalla settimana 12): `scripts/nfl_playoff.py` simula 4.000 volte il resto
    della stagione (linee note; per le settimane future linea stimata dalle forze di mercato), «fuori» = probabilità
    sotto 2% e partita che non la cambia (≤ 2 punti). −1,5 punti sulla linea alla squadra fuori (Protocollo 11, B).
  · rinunce ai bowl (college, partite dal 13/12): titolari della stagione dai tabellini (`titolari_college`, pesi
    QB 3, RB e 3 ricevitori 1, 3 difensori 0,5); Valerio spunta chi ha annunciato la rinuncia; −1 punto per punto di
    peso (Protocollo 12: conferma 2019-22 non superata). Il bot (5.9.8) avvisa delle rinunce da ESPN college.
- Leader della Giornata (16/11/2026): anche la difesa. NFL dalle stesse statistiche settimanali nflverse (sack,
  intercetti, placcaggi + assist, fumble forzati, passaggi deviati) e pressioni PFR (advstats_week_def) dell'ultima
  week pubblicata, con l'avviso «week N, non questa» perché arrivano circa 7 giorni dopo. College dai tabellini ESPN
  in archivio (`college_indici._difesa_college`: sack, intercetti, placcaggi, deviati; ESPN non dà i fumble forzati).
- Charlie Quote, Giocatori → Difesa → «Sack di squadra (over/under)» (16/11/2026): Poisson sui sack attesi della difesa
  con la correzione della prova 2023-25 (+4% oltre 2,2 attesi, +9% oltre 3,0); il bot 5.9.8 chiude la giocata
  sommando i sack della squadra nel tabellino ESPN (stat «sq», sigla nflverse; LA→LAR, WAS→WSH).
- Logo (16/11/2026, disegno di Valerio): simbolo vettoriale nel codice delle pagine (`logo-simbolo`, barre +
  battito) e scritta PURE/STATS con i caratteri del sito; colori `--logo-testo` / `--logo-rosso` (di notte rosso
  acceso #EF4444 per il contrasto). Dal 21/11/2026 (scelta di Valerio) anche bottoni e accenti notturni usano #EF4444
  (prima arancione #FF8A3D) in index.html, duelli.html e accesso.html: stesso rosso del logo giorno e notte. Icona della scheda `docs/icona.svg` (giorno/notte), schermata Home
  `docs/icona-180.png` (ricavata da rsvg-convert). Marchio completo in `docs/brand/` (logo orizzontale e simbolo
  trasparenti, anteprima dei link 1200×630, foto profilo 1080, copertina 1500×500, chiaro e scuro), `favicon.ico`,
  `icona-192/512.png` e `manifest.webmanifest`; anteprima dei link (og:image) = brand/anteprima-link-scuro.png.
  Si rifanno con `misure/genera_marchio.py` (Archivo e Inter installati, larghezze misurate con Pillow).

## 2187 · Lega della Terra Unita (dal 26/11/2026, scelta di Valerio)

- Campionato di football inventato, anno 2187, in parallelo alla stagione NFL (stesse week, finale il giorno del Super
  Bowl). Regole del mondo, squadre, Doni, calendario, metodo delle cronache, personaggi, carte e vendita nel documento
  https://claude.ai/artifact/JXLsSTYjucBd2ucadjoGvb : è la fonte di verità, ogni fatto nuovo si scrive lì prima di usarlo.
- Regole fisse: nessuna persona reale (né nomi né «somiglia a»), nessun marchio NFL/squadre vere, città inventate;
  ogni carta e pagina dice «Personaggio immaginario · immagine creata con AI». Mai quote, scommesse o premi in denaro.
- Menu «2187» (bottone `n-lega`, oro `--oro`, stellina) dopo Leggende, vista «lega» (`vLega`: Carte · Il mondo ·
  Squadre · Calendario · Cronache), indirizzi `#vista=lega` e `#carta=<n>`; post di presentazione nella Home NFL
  (`legaH`). Dati in `docs/lega/lega.json`; «pubblica»: true dal 26/11/2026 (Valerio); con false la sezione si vede solo
  con l'accesso privato (`legaVisibile`). Una carta compare dal giorno della sua «uscita» (ora italiana).
- Carte: dati in `lega/carte/<NNN>.json`, ritratto in `lega/immagini/<NNN>.jpg` (Valerio lo genera con Gemini e lo
  allega in chat; sempre con l'immagine di riferimento del personaggio), stemma in `lega/stemmi/`. `python3
  scripts/carte_lega.py <n>` compone fronte e retro con Chrome senza finestra (750×1050 a 1,5×, JPEG) in
  `docs/lega/carte/` e aggiorna la voce in lega.json. Colori della carta per squadra in `TEMI` (oggi solo Tempest).
- Impaginazione (26/11/2026, scelta di Valerio): Home con riquadro compatto (`legaH`: carta, titolo, «breve», tre
  «punti», bottone); Il mondo a tessere con icone (`LG_ICO`/`lgIco`, disegnate nel codice), «Che cos'è» apribile, linea
  del tempo da toccare (`legaAnno`), famiglie di Doni apribili, Codice in riquadri numerati; Calendario con barra della
  stagione (week da «settimana1») e strada dei playoff. Testi e dati in lega.json (tessere, presentazione, calendario).
- Attività programmata «PureStats: carta del giorno 2187» (dal 27/11/2026, ogni giorno alle 5:56 italiane, scelta di
  Valerio: le 6): sceglie e inventa il personaggio, scrive lega/carte/<NNN>.json, aggiorna il documento e manda a Valerio il
  prompt per Gemini; quando lui allega l'immagine nella stessa sessione compone, controlla e pubblica la carta.
- Stili per rarità (26/11/2026, scelta di Valerio dopo la prova di tre stili su Iskander, campioni fuori repository):
  Comune = A illustrazione semi-realistica, carta con ritratto in alto; Rara (momenti di partita) = C concept art
  cinematografica; Leggendaria ed Esclusiva = B render 3D stilizzato. Rara/Leggendaria/Esclusiva escono da sole «a immagine
  piena» (`css_piena`, `fronte_piena`, cornici in `CORNICI`: argento-ciano, oro, prisma); campi «rarita», «momento»
  {tipo, etichetta, titolo, testo}, «carriera.titolo». Toppa della bandiera sempre RETTANGOLARE. `carte_lega.py <n> --prova`
  fotografa in /tmp senza toccare lega.json. Formato unico (26/11/2026, Valerio): tutte le carte hanno la stessa parte bassa
  (`basso`: etichetta, nome con lo stemma alla sua destra, dettaglio di altezza fissa, 4 numeri) nella stessa posizione;
  cambia solo l'immagine (riquadro nelle Comuni, piena nelle speciali). Indirizzi delle foto con ?v= (memoria del browser). Sul sito le carte speciali hanno il riflesso olografico (`.holo`, segue dito e
  mouse con `legaRiflesso`; fermo con «riduci movimento») e il bollino della rarità nell'album. Nº 002 = Rara «La presa
  dell'Eco», uscita anticipata al 26/11/2026 (Valerio); Nº 003 = Leggendaria «Il ricevitore del futuro»
  (Esordiente dell'anno 2186, stile B), uscita 26/11/2026; il quarterback dei Tempest esce il 27/11 come Nº 004.
- Formato dei ritratti (27/11/2026, Valerio): Gemini in 5:4 orizzontale, figura dalla vita in su, Dono e oggetti in mano
  dentro l'inquadratura all'altezza di petto, spalle o viso. Il riquadro della carta è 706×600: i ritratti verticali 9:16
  ne perdevano braccia e Dono (005 e 006 rifatte così). Allenatori senza Dono: «dono» Nessuno con «prezzo» vuoto e
  «maglia» vuota (la carta toglie «Prezzo» e il sito «n.»).
- Loghi delle squadre della Lega (26/11/2026, Valerio): TUTTI fatti con Gemini, mai disegnati da Claude. Alla prima
  carta di una squadra senza file in lega/stemmi/ l'attività manda anche il prompt del logo (emblema circolare come quello
  dei Tempest); la carta non esce senza logo.
- Piano delle rose (26/11/2026, scelta di Valerio): 8 giocatori per squadra (QB, 2 ricevitori/TE, RB, 3 difensori,
  allenatore) = 128 carte; Iskander copre un ricevitore dei Tempest, ne restano 127. Dal 27/11 TRE carte al giorno
  («pacchetto del giorno», una squadra alla volta: Tempest, poi Monoliths, poi le altre), complete verso l'8/1/2027.
  Fino ai playoff della Lega (16/1/2027) solo Comuni: niente Rare né Leggendarie. L'attività del mattino si chiama ora
  «PureStats: carte del giorno 2187» e manda i 3 prompt (più il logo delle squadre nuove) in un solo messaggio.
- Ritmo (scelta di Valerio): l'immagine arriva in chat. Le cronache settimanali prendono le
  situazioni di gioco vere della week NFL (solo la dinamica, mai nomi) e le fanno vivere ai giocatori della Lega.

## Calcio e Matchup solo per Valerio (dal 17/11/2026)

- Il sito si apre su NFL (pagina HOME); per tutti si vedono solo NFL e College FB. Calcio (tutti i campionati e il calendario) e il
  pulsante MATCHUP compaiono solo con il collegamento privato `https://purestats.it/#k=<password>` (prima doubleuptip.github.io/purestats, che ora rimanda qui)
  (stessa password di Matchup, secret DUELLI_PASSWORD). La pagina legge la chiave, la toglie subito dalla barra degli
  indirizzi (history.replaceState) e la tiene solo in memoria; la passa a duelli.html (`#NFL&k=...`), che si apre da
  solo, e il logo di duelli.html riporta alla pagina principale già sbloccata. Chiave sbagliata: il calcio resta nascosto.
- I dati del calcio sono pubblicati solo cifrati: ogni workflow del calcio lancia `scripts/cifra_pagine.py docs/<file>.json`
  (stesso metodo di fetch_duelli.cifra), che scrive il .dat, lo verifica e cancella sempre il .json in chiaro; i .json
  del calcio sono in .gitignore. Senza password il chiaro non esce e resta il .dat precedente.
- Restano pubblici gli archivi grezzi in data/ (CSV di football-data.co.uk, già pubblici alla fonte).
- Pagina pubblica senza la parola calcio (22/11/2026): titolo, descrizioni (meta, og, manifest) solo NFL e college;
  «Fonti e condizioni d'uso» (FONTI in index.html, rifatta il 01/12/2026) elenca solo le fonti di NFL e College, anche con l'accesso privato.
- Il logo della pagina principale è un collegamento: riporta alla pagina iniziale (`tornaHome`).
- Accesso ricordato (17/11/2026, scelta di Valerio): `docs/accesso.html`, pagina non collegata da nessun menu, controlla
  la password su un file cifrato e la salva in localStorage (`purestats_accesso`) su quel dispositivo; index.html e
  duelli.html la leggono e si aprono già sbloccati. Anche il collegamento #k= la salva al primo uso. «ESCI» (nel menu
  e in Matchup) la toglie; se la password cambia, quella ricordata si cancella da sola. È l'UNICA eccezione alla
  regola «niente localStorage».

## Aggiornamenti a fine partita (dal 17/11/2026, scelta di Valerio)

- Principio: i controlli gratis vanno il più vicino possibile alla fine degli eventi, con riserve se saltano.
- `.github/workflows/sentinella.yml` ogni 15 minuti nelle finestre di gioco lancia `scripts/sentinella.py`: partite
  finite su ESPN (1 richiesta per campionato) senza punteggio sul sito → lancia update-nfl/update-college. NFL solo
  quando il play-by-play nflverse (rilascio pbp) e il calendario (nfldata games.csv) sono aggiornati dopo la fine
  stimata (inizio + 3h15); mai due giri insieme, pausa 30 min (NFL) / 60 min (college) se la fonte non ha ancora la
  partita. Lancia con GITHUB_TOKEN (workflow_dispatch è permesso).
- 26/11/2026: la sentinella gira tutti i giorni (minuti 7, 22, 37, 52, dalle 16 alle 23 e dalle 0 alle 7 UTC) e le riserve
  NFL e College ogni mattina alle 06:07 e 06:37 UTC (07:07 e 07:37 italiane). Motivo: 25-26/11 la partita del mercoledì
  sera (GB@LA) è rimasta senza risultato fino a mezzogiorno: GitHub non ha lanciato nessun giro della sentinella in quella
  finestra (gli orari automatici di GitHub vengono ritardati o saltati, soprattutto allo :00) e le riserve c'erano solo
  ven/lun/mar. CollegeFootballData non cambia: SP+ e loghi hanno i loro limiti interni. Orari scritti per l'ora solare:
  con l'ora legale vanno anticipati di un'ora. FATTO il 26/11: la sentinella parte anche dal server OVH
  del bot (crontab dell'utente ubuntu, minuti 4, 19, 34, 49 di ogni ora: `cd /home/ubuntu/radar-assenze && python3
  strumenti/sentinella_purestats.py`, copia in server/sentinella_purestats.py), con la chiave GitHub «Sentinella server
  PureStats» (fine-grained, solo purestats, Actions in scrittura, scade il 25/11/2027) nella sezione [github] di
  config.toml. Registro in data/sentinella_purestats.log; chiave scaduta o sbagliata → avviso Telegram una volta al giorno.

## Statistiche pubbliche (dal 18/11/2026)

- Vista «STATISTICHE» nella pagina principale (NFL e College): giocatori o squadre (fatte/concesse), stagione, periodo
  (tutta, ultime 3/5 week, una week), squadra, totali o a partita, ricerca, 7 categorie, tabella ordinabile con la
  colonna del nome ferma, scheda del giocatore (numeri con posizione nella lega, grafico, partite). Dati a richiesta:
  `docs/stats/<lega>_<stagione>_<categoria>.json` + `indice_<lega>.json`, preparati da `scripts/statistiche.py`
  (una riga per giocatore e partita; squadre come numeri; somme e derivati nel browser, `ST_COL`). Stagione in corso
  a ogni giro dei workflow NFL e College; storico 2019-2025 fatto una volta. Solo stagione regolare.
- Menu unico (21/11/2026, scelta di Valerio): nel football niente più SQUADRE; STATISTICHE ha le schede «Squadre»
  (Classifica = la vecchia pagina SQUADRE con la scheda di ogni squadra · Fatte · Concesse) e «Giocatori»
  (`testataStat`, `schedaStat`, `ultimaStat`). Classifica ordinata per % vittorie e differenza. NFL e College si
  aprono sulla HOME (dal 21/11/2026), la prima scheda a sinistra del menu. Il calcio tiene il suo menu SQUADRE.
- Fonti: NFL nflverse (CC-BY 4.0, va citato), College tabellini ESPN. Le pressioni PFR non si ripubblicano: tolte
  anche dai leader della Giornata, restano solo per Charlie Quote (cifrato).

## Articoli (dal 19/11/2026, scelta di Valerio)

- Anteprime e cronache delle 3 partite NFL e 3 college più importanti della settimana (playoff o cartello), scritte
  da Claude (attività programmate dell'abbonamento: nessuna API a pagamento; GitHub Models è chiuso, Gemini gratis
  vietato agli utenti UE, Mistral gratis senza chiavi API, Groq gratuito scrive un italiano non all'altezza).
- Metodo: `scripts/articoli.py fatti <game_id>` prepara i fatti verificati (nflverse) in `data/articoli/`; Claude scrive
  dalla guida `scripts/ARTICOLI_GUIDA.md`; `pubblica` rifiuta numeri e nomi che non sono nei fatti e scrive
  `docs/articoli/<id>.json` + `indice.json`. Il workflow `articoli-meteo.yml` aggiorna la scheda meteo (NWS/Open-Meteo,
  regola d'impatto generica e pubblica, non le misure di Charlie Quote). Foto degli stadi in `docs/articoli/stadi/` (Wikimedia,
  crediti in `crediti.json`).
- Cronache (dal 21/11/2026): a partita giocata `fatti` aggiunge «partitaGiocata» dal play-by-play nflverse (punteggio per
  quarto, marcature con nome e cognome, momenti decisivi con lo stesso metodo della Giornata, numeri di squadra,
  protagonisti dal tabellino settimanale, esito contro linea e totale solo a parole, bilancio dopo, id del video);
  `pubblica <id> cronaca` mette punteggio, video a metà testo e il riquadro «I numeri della partita» (riquadro_cronaca).
  Se nflverse non ha ancora il play-by-play della partita, `fatti` si ferma e lo dice.
- Attività programmata «PureStats: articoli del giorno» (dal 21/11/2026, ogni giorno alle 11:47 italiane, sessione
  nuova): `articoli.py da_fare` → per ogni voce fatti, verifica web (notizie_<id>.json / correzioni_<id>.json con fonte),
  bozza, pubblica, commit; meteo lanciato se ci sono anteprime. College: `fatti_college` (SP+, tabellini ESPN; cronache
  dalle «azioni» ESPN in archivio, video solo se ufficiale). Scelta: `scegli_nfl` / `scegli_college` (bilanci, SP+,
  linea, division, prima serata), salvata in scelte_<lega>_<stagione>_<week>.json.
- Aggiornamenti delle anteprime (25/11/2026, scelta di Valerio): `da_fare` propone le voci «aggiornamento» (anteprima
  pubblicata, partita fra più di 2 ore, ultimo controllo oltre 18 ore fa). Novità vere → bozza con il campo
  «aggiornamento» (nota ≤ 300 caratteri) e `pubblica`: restano `pubblicato`, si aggiungono `aggiornato`,
  `aggiornamenti` [{quando, nota}] e `versioni` (testo precedente); senza novità `articoli.py controllato <id>_anteprima`
  (campo `controllato`, non visibile). Sito: firma «Pubblicato … · Aggiornato …», riquadro rosso «Aggiornamento ·
  data, ora» in cima al testo, «Versione del …» in fondo (`quandoIt`); pagine statiche con le stesse date,
  dateModified e lastmod della sitemap = aggiornato. Regole in ARTICOLI_GUIDA, «Aggiornamenti delle anteprime».
- Prima serata sempre (26/11/2026, scelta di Valerio, dalla week 13): oltre alle 3 migliori, `scegli_nfl` aggiunge le
  partite del giovedì sera, della domenica sera e del lunedì (ora della costa est; campo «fissa»: Thursday Night, Sunday
  Night, Monday Night). Dal 02/12/2026 (Valerio) le 3 migliori si scelgono tra le partite non serali: ogni week 6 articoli
  distinti (3 migliori + le tre serali). Week 13: video di Charlie il giovedì prima, anteprime pubblicate subito dopo. Le scelte già salvate (fino alla week 12) restano.
- Momenti decisivi (21/11/2026): probabilità di vittoria dal mercato (vegas_home_wp/vegas_home_wpa), sotto 3 punti solo
  azioni chiave, peso pieno verso il risultato finale, al massimo 2 per quarto (nfl_indici, costanti MOMENTI_*).
- Foto degli stadi (21/11/2026): `docs/articoli/stadi/<Stadio>.jpg` per l'NFL (vale anche in campo neutro),
  `<Stadio>__<Casa>.jpg` per il college (i nomi come «Memorial Stadium» si ripetono); crediti in `crediti.json`. Quelle
  che mancano le scarica `articoli.py foto_mancanti` nel workflow articoli-meteo (Wikimedia Commons, solo licenze libere;
  dalla sandbox non si raggiunge); senza foto la copertina usa i colori delle squadre. Video: solo anteprima che apre
  YouTube, perché la NFL blocca la visione dei suoi video dentro altri siti.
- Meteo di tutte le partite (21/11/2026, scelta di Valerio): `articoli.py meteo_partite` nel workflow articoli-meteo scrive
  `docs/meteo/partite.json` (NFL e college, prossimi 7 giorni, chiave stagione|week|casa|ospite) con la regola d'impatto
  generica degli articoli; previsione rifatta ogni 3 ore, ogni ora nelle 12 ore prima del via; niente meteo in campo
  neutro; stadi coperti segnati. Nelle schede delle partite da giocare (`meteoPartita`).
- Articoli speciali (04/12/2026, primo: Championship Weekend college): più partite in un solo articolo, scritto e
  verificato in chat, file docs/articoli/<id>_speciale.json (tipo «speciale», «occhiello», niente squadre; paragrafi con
  «## » = intertitolo e «**Testo.**» in grassetto) e immagine propria in docs/articoli/speciali/ (creata con AI, dichiarato).
  Bozza in data/articoli/speciale_*.json; si pubblica copiando in docs/articoli con «pubblicato» e articoli.aggiorna_indice().
  Sito (`vSpeciale`, copertinaH), pagine statiche e canale Telegram (msg_articolo) lo gestiscono.
- Locandina al posto della foto dello stadio (12/12/2026, Valerio, primo caso Army-Navy): se esiste
  `docs/articoli/locandine/<id>.jpg` (id = <gid>_<tipo>), `pubblica` la usa come copertina (campo «locandina»: true,
  nessun credito foto) e il sito (`vArticolo`, pagine statiche) mostra la sola immagine senza stemmi e ora sovrapposti,
  con la dicitura «Locandina PureStats». Va disegnata con il fondo libero (il titolo delle carte della Home ci si
  sovrappone); sorgente in data/articoli/bozza_locandina_<gid>.py (stemmi PureStats, mai loghi). `aggiorna_foto` la lascia stare.
- Bowl Game (15/12/2026, Valerio): speciale di presentazione `2026_bowl_speciale` più anteprima e cronaca di ognuno dei 36 bowl
  fuori dai playoff (`articoli.py bowl`, regole in ARTICOLI_GUIDA), attività programmata di mezzogiorno fino al 3/1/2027.
  Home college: carosello come la NFL, «Da leggere» tolta. Grafica unica per partita in `docs/articoli/bowl/`, con il
  tabellone (ora o risultato) messo dal sito e da social.py. Campo «turno» al posto della week (`settArt` nel sito); in campo neutro la foto si cerca col solo nome dello stadio.
- «Chi non gioca i bowl» (17/12/2026, Valerio): pagina statica `docs/bowl-assenze.html` (`pagine_statiche.pagina_assenze`), solo
  bowl, titolari e riserve, solo assenze CONFERMATE da squadra, allenatore o giocatore (elenchi e siti di scommesse solo come
  indizio, mai citati); fuori senza motivo comunicato = «Non gioca». Dati in `data/bowl_assenze.json`, si cambiano SOLO con
  `scripts/bowl_assenze.py` (elenco / aggiorna), che data anche lo speciale e l'indice. Bottone rosso nello speciale (campo
  «assenze»). La aggiorna ogni giorno l'attività dei bowl (11:46); i bowl giocati scendono in fondo.
- Sintesi dei bowl e dei playoff (17/12/2026, Valerio): `college_indici.video_bowl`, a ogni giro del workflow College cerca su
  YouTube le partite finite del postseason (prima non si cercavano: la Giornata è solo stagione regolare). SOLO canali di
  CANALI_VERIFICATI, mai non ufficiali; nuovo tentativo dopo 3 ore; 100 unità a ricerca, dentro il tetto di 30 per giro. Il video ufficiale va in
  `ultimePartite[].video` (bottone «▶ Highlights» nel Calendario college, `videoPartita`) e nelle cronache dei bowl senza video.
- Speciale fissato (17/12/2026, Valerio): campo `fissoFino` (data) nello speciale e nell'indice = sempre primo nel carosello della
  Home del suo campionato fino a quel giorno, con «Aggiornato <giorno>»; lo speciale dei bowl fino al 3/1/2027.
- Sito: menu ARTICOLI, articolo con impaginazione B (testo a sinistra, colonna con meteo e numeri), collegamento
  «Leggi l'anteprima/la cronaca» dalle schede partita, indirizzo diretto `#articolo=<id>`.

## Pagine statiche e dominio (dal 22/11/2026)

- Dominio purestats.it ATTIVO dal 22/11/2026 (OVH, nameserver dns200/ns200.anycast.me; zona: 4 A 185.199.108-111.153,
  4 AAAA 2606:50c0:8000-8003::153, www CNAME doubleuptip.github.io.; tolti i record di parcheggio OVH). docs/CNAME =
  purestats.it; il vecchio indirizzo github.io/purestats rimanda qui da solo.
- `scripts/pagine_statiche.py` (workflow pagine-statiche.yml, a ogni push di articoli, racconti, CNAME o dello script):
  una pagina HTML per articolo (`docs/a/<id>.html`) e per racconto (`docs/l/<id>.html`) con canonical, og e dati
  strutturati, più `sitemap.xml`, `robots.txt` e `404.html`. Indirizzo di base da `docs/CNAME`, altrimenti GitHub
  Pages. Legge solo file pubblici; si ferma se trova termini della parte privata o delle scommesse. Le pagine
  rimandano al sito con `#articolo=` / `#leggenda=`.
- Pagine NFL, archivio e Chi siamo (25/11/2026, scelta di Valerio del 22/11; solo NFL, il college a dicembre dopo il
  passaggio a CollegeFootballData): lo stesso `pagine_statiche.py` scrive `docs/archivio.html` (tutti gli articoli e
  racconti, dal più recente), `docs/chi-siamo.html`, `docs/nfl/week/<stagione>-<N>.html` (week giocate e quella in corso:
  orari italiani, punteggi, bollino «Inclusa in DAZN», anteprima/cronaca), `docs/nfl/squadre/<sigla>.html` (32, sigle
  di data_nfl.json: i Rams sono LA; stemma PureStats in SVG come svgStemma, mai loghi), `docs/nfl/classifica.html`
  (division e conference, ordine del sito: % vittorie e differenza, senza spareggi ufficiali) e `docs/nfl/calendario.html`
  (week in corso e prossima). Legge solo data_nfl.json, tv_italia.json, stemmi.json e gli indici di articoli e racconti.
  `controlla_nuova` (VIETATE_NUOVE) rifiuta anche linea, totale, over/under, quote, favorite, mercato. dateModified e
  lastmod della sitemap cambiano SOLO se il contenuto della pagina cambia (`con_data` confronta col file già scritto):
  i giri ripetuti non cambiano nulla. Si rifanno nel workflow NFL (passo prima del commit: i commit con GITHUB_TOKEN non
  lanciano pagine-statiche.yml) e in pagine-statiche.yml. «Apri nel sito» usa `#vista=<partite|squadre|articoli…>` e
  `#squadra=<sigla>` (index.html, VISTA_DAL_LINK / SQUADRA_DAL_LINK). Piede di index.html: ARCHIVIO e CHI SIAMO (dal 26/11/2026 voci su una riga, `.pie-voci`: «Fonti e condizioni d'uso · Privacy ·
  Archivio · Chi siamo», sul telefono «Fonti»). Social (28/11/2026, scelta di Valerio «A + B»): Instagram, Facebook e Telegram NON
  più nel piede ma nella testata (`.t-socs`, icone nostre, non i loghi; index.html, pagine statiche con `SOCIAL_TESTATA`, privacy.html;
  sul telefono della pagina principale nel pannello «Altro», `.altro-soc`) e nel riquadro «Segui PureStats» della Home NFL e College
  (`seguiH`, `SOCIAL`); Facebook = https://www.facebook.com/purestats; YouTube = https://www.youtube.com/@purestatsit (dal 05/12/2026, canale dell'account Google PureStats, Valerio gestore; icona nostra soc-yt in testata, «Altro», «Segui PureStats», Chi siamo, charlie.html); «Dove seguirci» in Chi siamo, sameAs con i tre; `senza_grafica` ignora anche il
  <footer>, così cambiare i collegamenti del piede non cambia dateModified né la sitemap.
  Chi siamo va riletto da Valerio (può aggiungere 2-3 righe sue).
- Alla prima attivazione del dominio: docs/CNAME con `purestats.it`, og:url/og:image di index.html sul nuovo
  dominio, User-Agent degli script (articoli, leggende, tv_italia) e indirizzo di duelli.html nel bot. Le chiavi
  ricordate (localStorage) valgono per dominio: su purestats.it Valerio rifà l'accesso una volta.

## Leggende (dal 21/11/2026, scelta di Valerio)

- Menu LEGGENDE (solo NFL) accanto ad ARTICOLI, tre schede: «I più grandi» (squadra del centenario NFL, 2019, giuria di
  26 votanti, ordinabile per All-Pro, titoli, MVP, Pro Bowl; per gli allenatori titoli e allenatore dell'anno AP),
  «Record» (prime 10 di carriera in stagione regolare per ruolo; TE = i tight end presenti nelle classifiche dei
  ricevitori) e «Dinastie» (finestre e protagonisti scelti da noi in `leggende.DINASTIE`, finali dalla voce dei Super Bowl).
- `scripts/leggende.py aggiorna` (workflow leggende.yml, mercoledì 06:17 UTC): voci Wikipedia via API (citate, CC BY-SA)
  + stats_player_reg nflverse 1999-oggi; scrive `docs/leggende/leggende.json`. I numeri restano quelli ufficiali di
  Wikipedia; nflverse li conferma per i giocatori dal 1999 (✓ in pagina, tolleranza 2 o 0,5%: le statistiche
  ricostruite azione per azione differiscono di poco da quelle ufficiali). Una differenza più grande finisce nel
  registro come «ATTENZIONE ... da controllare». Se una voce cambia struttura lo script si ferma e il file resta com'era.
- Racconti (21/11/2026): `docs/leggende/racconti.json` scritto a mano (id, titolo, occhiello, grande = numero di maglia
  o cifra simbolo, colori della squadra dell'epoca, numeri, paragrafi, fonti). In cima alla pagina «Ultimo racconto», il più recente per «pubblicato»; sotto gli altri dal più nuovo (`legRacPerUscita`, 02/12/2026, Valerio; prima l'evidenza cambiava ogni giorno). Dalle Leggende i bottoni NFL | College portano alla Home del campionato, anche quello già attivo (`premiLega`); indirizzo diretto `#leggenda=<id>`. Ogni fatto si verifica sulla voce Wikipedia citata (scaricata
  dal ramo bozze, workflow bozze.yml) prima di pubblicare; testo nostro, niente frasi copiate. Fatti: Kurt Warner,
  Joe Montana, Dolphins 1972, rimonta 28-3 (Super Bowl LI), presa di Tyree (Super Bowl XLII), Barry Sanders, Dan Marino e il 1984, Brady e Belichick a New England, Jerry Rice, Gale Sayers, Immaculate Reception 1972, Ice Bowl 1967.
- Data di pubblicazione dei racconti (25/11/2026, Valerio): campo «pubblicato» (2026-11-25T09:26+01:00, come gli articoli);
  nella Home «Da leggere» mette le carte dalla più recente, racconto compreso (senza «pubblicato» conta come il più nuovo).
- «Mai battuto»: per ogni classifica il detentore e il migliore ancora in attività con la distanza (`maiBattuti` in
  leggende.json), più la stagione perfetta 17-0 dei Dolphins.
- Video (21/11/2026): ogni racconto ha «Guarda il video» a metà testo, un collegamento (non incorporato) a una pagina
  ufficiale: NFL.com (NFL Throwback, NFL Films, A Football Life) per la NFL; ESPN o il sito dell'università per il college.
  Si sceglie con WebSearch e si controlla con WebFetch che la pagina esista (YouTube non si legge dalla sandbox).
- College (21/11/2026): LEGGENDE anche nel College FB, solo la scheda Racconti (campo «lega» nei racconti; id «college-…»):
  Hail Flutie 1984, The Play 1982, Kick Six 2013, Boise State al Fiesta Bowl 2007. Il collegamento diretto a un
  racconto dell'altro campionato cambia campionato da solo (`LEG_SEGUI`).
- Un racconto nuovo ogni mercoledì (scelta di Valerio): attività programmata «PureStats: racconto delle Leggende».
  Racconto preparato in anticipo (01/12/2026, Valerio: il reel di Charlie esce prima e si basa sul testo vero): file
  `data/leggende/pronti/<id>.json` (il sito non lo legge); l'attività del mercoledì, se lo trova, lo ricontrolla, aggiunge
  «pubblicato», lo mette in racconti.json e lo sposta in data/leggende/pubblicati/, senza scriverne un altro.
- Copertine e grafici (21/11/2026, scelta di Valerio «A + E + F» tra sei proposte): ogni racconto ha una copertina
  (`legCopertina`: sfumatura nei due «colori», «grande» enorme in contorno, «LEGGENDE · Nº», anni in pastiglia, titolo
  su vetro smerigliato) usata in lista, in evidenza, in testa al racconto e nella Home; niente foto né maglie. Nel
  racconto aperto, sotto i numeri, «La carriera/partita/stagione in un grafico» (`legGrafico`, campo «grafico» in
  racconti.json): carriera = tappe (linea del tempo, verticale su telefono); partita = differenza di punteggio minuto
  per minuto (dal 1999 play-by-play nflverse, prima marcature della voce Wikipedia); sequenza = marcature in ordine
  quando la fonte non dà i minuti (Flutie, The Play); stagione = barre (Dolphins 1972, Sanders). Ogni grafico cita la
  sua fonte. L'attività del mercoledì prepara anche il grafico del racconto nuovo.

## Home (dal 21/11/2026, scelta di Valerio: opzione C «più professionale»)

- HOME è la prima voce del menu e la pagina d'apertura di NFL e College (`vHome`, funzioni `...H`). Dal 03/12/2026 (Valerio) nella Home NFL il riquadro grande è scorrevole (`caroselloH`): ultimi 8 tra articoli e racconti
  delle Leggende, dal più recente (dito, frecce su PC, pallini, avanti ogni 7 s fermo sotto il mouse/al tocco, indice in `CAR_I`);
  «Da leggere» tolta dalla Home NFL, resta nel College; le carte 2187 restano a parte. NFL: striscia della
  week con conto alla rovescia (ora italiana con `istanteRoma`), partita della settimana (articolo più recente) e ultima
  partita, poi Contenuti originali con Charlie e Segui PureStats; sotto (ordine scelto da Valerio il 01/12/2026) In TV in
  Italia, il meglio della week, la corsa (playoff AFC/NFC + ranking), la strada verso i playoff (partite decisive + meteo),
  da leggere, dal College, le carte 2187 (`legaH`), storia (accadde oggi, mai battuto, dinastie: le ultime due cambiano
  ogni giorno). College: striscia con le partite delle squadre in classifica (nei bowl tutte, col nome del bowl: 15/12/2026), carosello con accanto il turno dei playoff, «I playoff» (tabellone `CFP_TAB`, da rifare ogni dicembre; qualificate e risultati da soli), classifica CFP, il meglio, dalla NFL.
- Icone delle sezioni (21/11/2026, disegni di Valerio fatti con Gemini, piatti su fondo bianco): `docs/icone/<nome>_base.png`
  e `_rosso.png`, due maschere 128 px ricavate togliendo il bianco e separando il rosso; `iconaH(nome)` le colora con
  `--fb-text` e `--fb-acc`, quindi seguono da sole tema chiaro e scuro. tv, giornale, clessidra, casco, freccia,
  grafico, barre.
- Testata della pagina STATISTICHE: `docs/icone/statistiche_testata.jpg` (immagine di Valerio). La maglia disegnata
  per i racconti è stata tolta il 21/11/2026 (poco professionale secondo Valerio): vedi Leggende, copertine.
- `scripts/home_nfl.py` (workflow NFL, dopo fetch_duelli) → `docs/home_nfl.json`: corsa ai playoff con
  `nfl_playoff.corsa` (stessa simulazione di Charlie Quote, tutte le partite rimaste; `stato` di Charlie Quote invariato, verificato
  identico), partite decisive (somma dei salti vittoria/sconfitta), ranking (metà margini corretti per gli avversari,
  metà EPA degli indici se il giro li ha; movimento dalla settimana prima, `storico` nel file), il meglio della week
  (giocata dalla Giornata, giocatore per punti fantasy standard nflverse, squadra EPA; resta l'ultima week completa finché
  quella nuova ha solo il giovedì), accadde oggi (dal 12/12/2026, Valerio: «non solo 35-50», `scripts/accadde.py`: per le 3
  candidate migliori dal calendario si leggono play-by-play e tabellino della stagione, scaricati su disco e letti riga
  per riga; vince rimonta, sorpasso negli ultimi 2 minuti o ai supplementari, record 400/200/200 yard; voce con perche,
  protagonisti, numeri, finale/decisiva, versione 2; ogni data si calcola una volta e resta in home_nfl.json). Il post
  social (social.py) è un carosello di 3 slide: risultato e perché, protagonisti, numeri e azione decisiva.
- `scripts/home_college.py` (workflow College) → `docs/home_college.json`: classifica CFP (prima che esca, AP) e FPI
  ESPN (playoff %, finale %), 2 richieste ESPN gratis; nomi delle squadre dall'id nel logo. Il 22/11 era passato a
  CollegeFootballData + rating PureStats, ma la chiave CFBD esaurita fermava gli aggiornamenti: il 23/11 Valerio ha
  deciso di tornare a ESPN per tutti i dati college («il sito non ha ancora AdSense»); il rating PureStats resta nella
  storia git (commit d32ae69) se servirà.
- TV in Italia (`scripts/tv_italia.py`, workflow NFL) → `docs/tv_italia.json`. Tutte le partite NFL con NFL Game Pass su
  DAZN (bollino DAZN); cinque a settimana incluse anche negli abbonamenti DAZN Sports, Full e Family (conferma di Valerio,
  abbonato): Thursday Night, una delle 19:00, una delle 22:05/22:25, Sunday Night, Monday Night. Le partite con il via tra
  00:30 e 04:30 italiane sono incluse per regola, tranne il venerdì (Natale, Valerio 24/12/2026) e il sabato sera americani (solo NFL
  Game Pass, Valerio 17/12/2026); le due della domenica dall'articolo settimanale di DAZN Italia «… cinque
  partite da non perdere della Week N in ogni fascia oraria» (elenco notizie NFL Game Pass, robots.txt permette
  /it-IT/news; titoletti «X vs. Y» seguiti da «Kick-off Italia»), se manca dalle anteprime «… diretta su DAZN». Ogni
  articolo si legge una volta (`letti`). Prime Video non trasmette la NFL in Italia: nessun bollino.
  26/11/2026: le anteprime «… come guardarlo su DAZN» (indirizzi con «guarda») valgono come «diretta su DAZN», e anche
  per le partite delle feste fuori dalla notte (Ringraziamento 19:00 e 22:30, Black Friday, Natale): prima mancavano.
- Aspetto (27/11/2026, Valerio: le carte sembravano la barra dei risultati in alto): `tvH` è una guida TV (`.gt`): giorni
  italiani a sinistra («Oggi» in rosso), per ogni partita ora grande, canale DAZN, fascia (`fasciaTv` dall'ora della costa
  est: Thanksgiving, Black Friday, Natale, Thursday/Sunday/Monday Night Football, Domenica prima/seconda fascia, Partita in
  notturna), squadre e stadio, stato a destra: FINALE col punteggio, IN ONDA con pallino e barra di avanzamento (durata
  3h15), «tra N h» nelle 24 ore, PROSSIMA. Sul telefono i giorni diventano intestazioni e lo stato va sotto le squadre.
- Da controllare: se l'articolo DAZN delle cinque partite esce ogni settimana (trovato per la Week 11). Se manca spesso,
  riserva da fare: comando nel bot per segnarle a mano (serve un token GitHub nel config.toml del server).

## Stemmi, highlights e crediti delle foto (dal 22/11/2026, scelta di Valerio)

- Nessun logo ufficiale nel sito (marchi delle squadre): `stemma()` in index.html e duelli.html disegna lo stemma
  PureStats «opzione B, pastiglia a due toni» (scelta di Valerio il 22/11, dopo la C: cerchio nel colore principale,
  spicchio in basso a destra e anello nel secondo colore, sigla in Barlow Condensed; clipPath con id unico STEMMA_N). Sigle e colori in `docs/stemmi.json` da `scripts/stemmi.py` (workflow stemmi.yml: a mano e il 1° agosto rifà tutto; quando
  cambia lo script e ogni lunedì chiama CFBD solo se le sigle college non vengono ancora da lì, `fonteCollege`):
  NFL da nflverse, college dall'elenco squadre ESPN (2 richieste gratis, dal 23/11), riserva CollegeFootballData /teams. Errori dell'ultimo giro in
  `ultimiErrori` dentro stemmi.json (i log dei workflow non si leggono da fuori). Squadre che mancano: sigla dalle
  iniziali del nome, banda bianca. I campi `logo` nei dati restano ma il sito non li usa.
- Highlights senza anteprima (niente fotogrammi NFL da i.ytimg.com): bottone `bottoneHighlights` che apre YouTube.
- Foto degli stadi: crediti completi in `docs/articoli/stadi/crediti.json` (autore, licenza, licenzaUrl, file, pagina
  Commons); `creditoFoto` li mostra nella copertina e in fondo all'articolo (con collegamenti) e sulle copertine della
  Home (testo). `articoli.py foto_mancanti` scrive già il formato completo e `completa_crediti` aggiorna quelli vecchi
  in testo (stessa voce Wikipedia; se l'autore non coincide lo segnala «ATTENZIONE» e non tocca nulla).

## Pubblico e privato: fonti separate (22/11/2026, scelta di Valerio)

- Parte privata (Matchup, Charlie Quote, bot Radar Assenze): resta su ESPN (mercato.py, contesto.py, fetch_duelli.py,
  tabellini per chiudere le giocate). È cifrata o sul server: va bene così.
- Parte pubblica (pagine del sito in chiaro): solo fonti che ne permettono la ripubblicazione (nflverse,
  CollegeFootballData, Wikimedia, calcoli nostri). Quando si sposta il college pubblico da ESPN, ESPN continua ad
  alimentare la parte cifrata e il bot.
- Matchup usa anche lui gli stemmi PureStats (Valerio: «lascia così»).

## Strumenti a pagamento per i contenuti (dal 30/11/2026, regola di Valerio)

- Da oggi Valerio paga **ElevenLabs** (voce, uso commerciale e API), **Gemini** (immagini) e **Hedra** (video che parlano,
  portafoglio API prepagato: 20 USD il 29/11, Hedra Avatar 1080p circa 6,25 centesimi al secondo). Ogni progetto deve
  tenerne conto: usarli dove servono (voce, immagini e video dei contenuti, Charlie, carte 2187) invece di ripiegare su
  strumenti gratuiti peggiori, e contare per iscritto il consumo (caratteri ElevenLabs, secondi Hedra, immagini Gemini)
  rispetto ai crediti del piano prima di automatizzare o lanciare lavori in serie, come per le fonti a credito.
- Le chiavi API (ElevenLabs, Hedra) solo nei secret di GitHub o nel config.toml del server, mai in chat o nei log.
- La regola «nessuna fonte a pagamento» qui sotto resta per le FONTI DEI DATI: questi sono strumenti per creare contenuti.

## Fonti a credito (chiamate limitate)

Prima di scrivere o lanciare qualunque script o workflow che usa una fonte con un limite di chiamate
(CollegeFootballData, OddsPapi, YouTube, prop-line): contare per iscritto chiamate per giro × giri al mese,
confrontarle con il limite e con quelle rimaste, e dirlo prima di lanciare. I dati che non cambiano (stadi,
loghi, stagioni concluse) si scaricano una volta e si salvano nel repository.

## Vincoli da rispettare

- **Nessuna fonte a pagamento** e nessuno scraping di siti che lo vietano.
  Sono già stati valutati e scartati: WhoScored, Transfermarkt, Opta,
  API-Football (il piano gratuito non copre questi campionati).
- **I campi vuoti restano vuoti**, non diventano zero. Un campo assente
  significa "non rilevato": trattarlo come zero falserebbe le medie.
- **Il file remoto è autorevole**: se una statistica viene corretta a
  posteriori, l'aggiornamento successivo la sistema anche in archivio.
- **La dashboard non ha build step**: HTML, CSS e JavaScript in un unico
  file, Chart.js e caratteri ospitati sul sito (docs/vendor, docs/font: niente CDN esterni). Va servita così com'è da GitHub Pages.
- **Niente localStorage** nella dashboard, tranne la chiave dell'accesso privato (`purestats_accesso`) e la scelta
  del tema (`purestats_tema`, «chiaro»/«scuro», dal 22/11/2026, citata nella pagina privacy).

## Convenzioni

- Nomi di variabili, funzioni e commenti in italiano
- Solo libreria standard Python, nessuna dipendenza esterna
- Ogni script deve poter fallire senza corrompere l'archivio
- I messaggi di log devono dire cosa è successo e perché, non solo che
  qualcosa è andato storto

## Prima di considerare finito un lavoro

Verifica sempre, prima di dire che funziona:

```bash
python -c "import ast;ast.parse(open('scripts/fetch_serie_a.py').read())"
python scripts/query.py
node -e "const h=require('fs').readFileSync('docs/index.html','utf8');new Function(h.match(/<script>\n([\s\S]*?)<\/script>\s*<\/body>/)[1])"
```

Per la dashboard: aprire `docs/index.html` con Live Preview e controllare
davvero che si veda quello che deve vedersi.

## Errori già commessi, da non ripetere

- 17/11/2026 sera: ESPN ha risposto per un giro con tutte le partite college alla stessa data (1993-01-31) e gli
  stessi spettatori; l'archivio li ha presi per buoni (il giro dopo li ha corretti). Da allora
  `espn_college.risposta_plausibile` scarta le settimane con date fuori stagione o tutte uguali e l'archivio resta
  com'era. Orari non fissati dalla tv (`timeValid` falso): solo la data, la pagina scrive «orario da definire».
  Loghi delle squadre FCS dalle risposte ESPN in `loghiExtra` (non in `loghi`, che serve a riconoscere le FBS).

- Chiave CollegeFootballData esaurita a metà novembre 2026: gli stadi college venivano richiesti a ogni giro
  orario, l'archivio dei giocatori non era salvato e si riscaricava a ogni esecuzione (circa 30 chiamate),
  l'archivio partite (scritto senza intestazione) riscaricava ogni volta 5 stagioni, e un test sullo storico
  è stato lanciato senza contare le chiamate rimaste

- `salva_archivio` ordinava ma non restituiva la lista: le statistiche
  venivano calcolate su dati non ordinati
- Il separatore `·` sostituito da spazio faceva fondere il nome di un
  assistente con la squadra successiva
- Il filtro per data applicato a una stagione passata restituiva zero
  partite, perché la finestra cadeva fuori dal periodo giocato
- Designazioni di stagioni precedenti finite in archivio perché copiate
  da una pagina che conteneva anche notizie vecchie

- 19/11/2026: Josh Downs (ceduto ai Chiefs il 10/11) compariva ancora tra i giocatori dei Colts nell'articolo, perché
  la squadra si prendeva da tutte le righe della stagione. Da allora la squadra di un giocatore è quella della sua
  partita più recente (`articoli.squadra_attuale`, e lo stesso in `nfl_indici._chiave_squadra`,
  `fetch_duelli.giocatori_prop` e `fetch_duelli.quote_produzione_nfl`): i ceduti passano alla nuova squadra.

- 19/11/2026: nel college Gael Ochoa (Rice) compariva come QB e come RB nel bot e in Matchup, perché i tabellini ESPN
  danno il migliore per categoria (passaggi, corse, ricezioni), non il ruolo: il QB che corre diventava anche «RB»
  (17 squadre su 138, titolari dei bowl 19, ruoli prop 4). Da allora `college_indici._duelli` sceglie dai tabellini
  completi (QB = più lanci nelle ultime 3, RB = più corse escluso il QB, nessun nome due volte, medie su tutte le
  partite giocate) e il QB con almeno 15 yard di corsa a partita ha la riga «QB corse» (taratura «QB CORSE»,
  misura del 19/11); stesso principio in `titolari_college` e `giocatori_prop`; sul sito, nelle schede partita del
  college, le etichette sono PASS / CORSA / RIC.

- 22/11/2026: la Giornata del college era vuota (week 14, 3 partite da giocare). Causa: fetch_college conservava il
  punteggio già in archivio con la chiave (tipo, casa, ospite), ma nel Pac-12 a 8 squadre la stessa partita si gioca due
  volte: il risultato della prima finiva sulla seconda, futura, e la Giornata prendeva la week più alta con un risultato.
  Da allora la chiave ha anche la data, nessun risultato copiato su una partita futura, e `college_indici.calcola` sceglie
  l'ultima week con almeno metà delle partite giocate.

- 30/11/2026: TB-CAR, SirVocea Dennis (inattivo) dato «in campo» dal bot e da Charlie Quote. La lista ESPN della
  partita si leggeva fino a 2 ore e mezza prima del via, quando ESPN segna solo gli esclusi in settimana, e chi non
  era segnato diventava «gioca» (in più si confrontava il solo cognome). Corretto il 01/12 con la strada C (vedi
  Charlie Quote, «Inattivi»): fonte ufficiale della squadra, ESPN solo riserva non confermata, mai «gioca» dedotto.

## Stato attuale

- Premier League: funzionante, con arbitri
- Serie A: funzionante per le statistiche di squadra; gli arbitri
  dipendono dall'inserimento manuale delle designazioni
- Cartellini per singolo giocatore: non disponibili in nessuno dei due
  campionati con le fonti attuali

## Da controllare

- IN CANTIERE (21/11/2026, Valerio: «ne riparliamo più in là»): apertura al pubblico, Google e monetizzazione onesta
  (solo traffico e Google AdSense; mai scommesse, mai affiliazioni, niente scorciatoie). Verifica fatta il 21/11, rischi
  in ordine:
  1. Dati ESPN pubblicati (college quasi tutto, FPI e percentuali playoff, classifiche, loghi dal CDN ESPN): le
     condizioni Disney/ESPN vietano accesso automatico, uso commerciale e ripubblicazione. Sostituto: CollegeFootballData
     (uso commerciale consentito anche con pubblicità; quota 1.000 chiamate/mese condivisa col bot: stima 200-250 al mese
     in stagione + circa 250 una tantum per lo storico, da ricontare prima di lanciare). DECISO il 23/11 (Valerio): per
     ora tutti i dati college restano su ESPN, compresi classifica e FPI; loghi no (restano gli stemmi PureStats).
     Da riprendere prima di AdSense. La sentinella college oggi interroga ESPN ogni 15 minuti: con CFBD aggiornamenti a orari
     stimati + riserve. Charlie Quote e bot usano ESPN in privato (rischio solo blocco): decidere se spostarli.
  2. FATTO il 22/11: pagine pubbliche senza termini da scommesse. In index.html linee, totali, over/under, «Favorite
     oltre la linea», Sorprese e «Contro la linea» delle cronache si vedono solo con l'accesso privato (`privato()`);
     la Giornata pubblica mostra partite, punti a partita, partite decise da 8 punti o meno, vittoria più larga.
     Articoli e racconti riscritti senza «mercato americano»/bookmaker/punti di vantaggio; `articoli.controlla` e
     `pagine_statiche.py` rifiutano quei termini (ARTICOLI_GUIDA aggiornata). Nei racconti: «partono favoriti», mai
     i punti di vantaggio. I dati grezzi (linee nei JSON pubblici) restano: da spostare con il college (punto 1).
  3. FATTO il 22/11: loghi sostituiti dagli stemmi PureStats (vedi «Stemmi, highlights e crediti»).
  4. FATTO il 22/11: crediti completi delle foto degli stadi (autore, licenza con collegamento, pagina Commons).
  5. Privacy: FATTO il 22/11 caratteri e Chart.js sul sito (docs/font/font.css + woff2 latin/latin-ext da @fontsource,
     docs/vendor/chart.umd.min.js 4.4.1 con integrity; li scrive il workflow risorse-locali.yml con
     scripts/risorse_locali.py, da rilanciare solo se cambiano caratteri o versione: se cambia Chart.js aggiornare
     l'integrity in index.html da docs/vendor/integrita.json). index, duelli e accesso non chiamano più server esterni;
     anteprime YouTube e loghi ESPN già tolti. Pagina privacy FATTA il 22/11: `docs/privacy.html` (titolare Valerio
     La Rocca, info@purestats.it, casella Zimbra OVH), collegata dal piede di index.html, delle pagine statiche e della
     404, in sitemap. Da aggiornare PRIMA di aggiungere pubblicità o statistiche (oggi dice: niente cookie, analisi,
     pubblicità). Resta: banner di consenso certificato prima di AdSense.
  6. FATTO il 22/11: nflverse-data è CC BY 4.0 (LICENSE.md letto; nflreadr: «NFL data ... belong to their respective
     owners»); FTN è CC-BY-SA ma non lo usiamo, PFR/NGS/QBR senza licenza (PFR solo nel privato). Footer corretto.
  7. DECISO il 22/11 (Valerio: «restano, non creano problemi»): bollini DAZN letti in automatico come oggi, anche con
     la pubblicità (condizioni lette: uso «personale e non commerciale», nessun divieto di robot).
  8. DECISO il 22/11: i vecchi dati del calcio restano nella storia git (in chiaro fino al 17/11, medie da CSV pubblici).
  FATTO il 25/11: pagine statiche NFL (Chi siamo, archivio, week, squadre, classifica, calendario; college a dicembre).
  In attesa (Valerio: «aspetta», 22/11): GoatCounter; commercialista prima dei dati di pagamento AdSense (lo fa Valerio). Piano nel documento
  https://claude.ai/artifact/UBgHBMkY3GmWwFTGFMd4Xa
  Altro emerso: titolo della pagina «PureStats · Premier League» e descrizione che cita calcio/linee/arbitri (da
  correggere per vista); articoli e racconti con indirizzi #… non indicizzabili da Google (servono pagine HTML statiche
  per ogni articolo e racconto, sitemap.xml, robots.txt, 404, Search Console); AdSense richiede un dominio proprio
  (non *.github.io): Valerio lo compra, Claude prepara la configurazione DNS; password di Matchup lunga (14+ caratteri),
  perché i file cifrati sono pubblici. Nessun errore JavaScript né file mancante nelle viste (controllo del 21/11).
  Ordine proposto: messa in regola → Google (pagine statiche, sitemap) → dominio → AdSense con traffico.


- Canale Telegram ufficiale «PureStats» (informazione NFL e college collegata al sito) e bot pubblico dei comandi
  (28/11/2026, scelta di Valerio): `server/purestats_canale.py`, sul server OVH accanto alla sentinella (copia in
  radar-assenze/strumenti). «avvisi» ogni 15 minuti: guida «NFL in TV in Italia» alle 9 italiane nei giorni di partita
  (dalle 9 di oggi alle 9 di domani, ✅ = inclusa negli abbonamenti DAZN), meteo con impatto alto (NFL; college solo
  partite con articolo) nelle 36 ore prima, articoli nuovi (link alle pagine statiche /a/), aggiornamenti delle anteprime
  (dal 28/11, Valerio: «🔄 Aggiornamento» con la nota, una volta per ogni aggiornamento, chiave agg|id|aggiornato; quelli
  fatti prima dell'attivazione non escono), racconti (/l/), carte 2187
  (foto del fronte + «Personaggio immaginario · immagine creata con AI»). Ogni contenuto una volta sola (stato in
  data/canale_stato.json; il primo giro segna come visto il già pubblicato). «bot» ogni minuto (attesa 50 s, flock):
  risponde SOLO a Valerio (chat_id di [telegram]; scelta del 28/11: niente comandi pubblici, gli altri ignorati, menu dei
  comandi solo nella sua chat) con /tv /meteo /articoli /leggende /carte /sito /aiuto. Legge SOLO i file pubblici di
  purestats.it (prove: CANALE_LOCALE=docs). Bot diverso da Radar Assenze (che resta solo per Valerio). Config [purestats_canale] (non [canale], già del bot)
  token e canale in config.toml. CHARLIE QUOTE MAI NEL CANALE (Valerio, 28/11): Decreto Dignità art. 9 (pubblicità anche
  indiretta del gioco vietata anche sui social, sanzioni da 50.000 euro) e regola «niente scommesse nella parte pubblica».

- Instagram @purestats1 e Pagina Facebook «PureStats» (28/11/2026, scelta di Valerio; account Azienda, collegamento tramite
  Facebook): `scripts/social.py` (workflow social.yml, ogni ora alle :41 dalle 5 alle 23 UTC e a ogni push di lega.json,
  articoli/indice.json, racconti.json) prepara con Chrome senza finestra le immagini 1080×1350 (e con ffmpeg il reel 1080×1920
  della carta che si gira) dai SOLI file pubblici: guida TV del giorno, carte 2187 uscite oggi (+ reel della prima, etichetta
  AI), racconto nuovo delle Leggende, anteprime e cronache NFL, risultati della week completa, accadde oggi, corsa ai playoff
  (dalla week 10). Controllo VIETATE_NUOVE su didascalie e slide, massimo 5 hashtag. Tutto nel ramo «social» (coda.json +
  file degli ultimi 7 giorni, ripubblicato da zero a ogni novità: la storia non cresce), letto da raw.githubusercontent.
  Qualità massima (29/11/2026, Valerio): Chrome disegna al doppio, ffmpeg riduce con Lanczos e salva JPEG q1 4:4:4; reel
  H.264 crf 16 preset slow; ffmpeg installato sui server di GitHub solo nei giri che preparano qualcosa (`assicura_ffmpeg`).
  Sul server `server/purestats_social.py giro` (crontab ogni 2 minuti con flock) propone ogni contenuto a Valerio in privato
  con il bot PureStats (✅ Instagram + Facebook · 📸 Solo Instagram · ❌ Scarta; i bottoni li riceve purestats_canale.py «bot»
  e scrive data/social_scelte.json) e pubblica SOLO dopo la scelta; `automatici` in [purestats_instagram] per i tipi da
  pubblicare senza chiedere (vuoto). Reel caricati dal server (upload resumable, solo col collegamento Facebook). Chiavi in
  [purestats_instagram] (token della Pagina senza scadenza, instagram_id, pagina_id) da `server/instagram_token.py`: smette di
  valere se Valerio cambia la password di Facebook, toglie l'app o il ruolo sulla Pagina → rilanciare lo script.
  Modelli scelti da Valerio il 28/11 («bellissimi»); le prime settimane 1-2 post al giorno, account nuovo.
  12/12/2026 (Valerio: «vengano pubblicate da sole»): tutti i tipi escono da soli tranne i MANUALI (carte e reel 2187, spente
  fino al 31/12; Charlie non passa di qui). Ogni contenuto nuovo ha un orario d'uscita (prima quelli che scadono prima):
  almeno 10 minuti dopo l'avviso Telegram con ❌ Annulla, 30 minuti dopo il precedente (SPAZIO_MIN, IG_SPAZIO_MIN), mai dalle
  23 alle 7 italiane (si sposta alle 7). Nessun tetto giornaliero (Valerio: «lascia libero»). Restano pausa anti-spam,
  controllo dei doppioni e Riprova. «automatici» in config non serve più; [purestats_instagram] manuali = [...] cambia l'elenco.
  08/12/2026 (Valerio: «una volta per tutte»): il 6 e il 7/12 Instagram ha rifiutato i post con «Application request limit
  reached» (codice 4) mentre Facebook li pubblicava, e il bot scriveva comunque «pubblicato (Instagram + Facebook)». Causa: il
  controllo «è pronto?» ogni 5 s fino a 60 volte a post, con il limite molto basso di un account nuovo. Ora: attesa iniziale
  e controllo ogni 20 s (al massimo 9, video 15); prima di Instagram una richiesta legge l'uso del limite (intestazioni
  X-App-Usage / X-Business-Use-Case-Usage) e oltre l'80% aspetta (stato «ig_pausa»); esito per piattaforma (stati
  pubblicato / parziale / errore, campi dove, fatti, manca): «⚠️ Pubblicato solo su Facebook» con il bottone «🔁 Riprova
  Instagram» (callback s|r|n, gestita da purestats_canale.py) e fino a 2 nuovi tentativi da soli (dopo almeno 1 ora o quando
  Meta dice che il limite è libero), mai col token rotto; registro con codice di Meta e uso del limite. GitHub saltava molti
  giri orari di social.yml (il 7/12 solo 3 su 19): `sentinella_purestats.py social.yml` dal crontab del server (minuto 3,
  dalle 5 alle 22 UTC) lo avvia con la stessa chiave della sentinella.
  Prima di dare un'immagine a Meta il server controlla che sia raggiungibile su raw.githubusercontent (`file_pronto`, fino a
  4 prove a 30 s, non conta sul limite): l'8/12 la prova ha preso «codice 9004 Only photo or video» subito dopo che il
  workflow aveva ripubblicato il ramo. `prova` usa il contenuto più recente non scaduto.
  08/12/2026, stessa mattina: con il limite all'1% Instagram ha risposto ancora «codice 4» alle 4 cronache approvate insieme.
  Era il sottocodice 2207051 su media_publish: blocco anti-spam di Instagram per un account nuovo che pubblica più post di
  fila via API, non il nostro numero di richieste. Ora: sottocodice letto e mostrato; IG_SPAZIO_MIN = 60 minuti tra due post
  Instagram (gli altri «⏳ in coda», escono da soli e non contano come tentativi; Facebook esce subito); con 2207051 pausa
  di 6 ore (IG_PAUSA_BLOCCO_ORE); prima di pubblicare e dopo un errore `gia_pubblicato` guarda gli ultimi 12 post (stessa
  didascalia negli ultimi 3 giorni) perché Meta a volte dà errore ma il post esce: mai doppioni.

  16/12/2026 (Valerio), caroselli «Prima pagina»: `scripts/caroselli.py` (slide) usato da social.py per accadde, anteprime, cronache
  e speciali. Copertina con foto dello stadio virata nei colori PureStats (solo se è lo stadio della partita, `STADI_STORICI` per i
  nomi di allora; altrimenti colori e stemmi delle due squadre), numero gigante, marcature, protagonista, numeri, tabellone finale.
  Il QUIZ (domanda con tre risposte, risposta nella slide dopo) c'è SOLO in Accadde oggi: mai in articoli, cronache e bowl.
  Nessuno spazio sponsor. Niente carosello nella Home: Valerio non lo vuole. Al massimo 10 immagini; se un dato manca la slide
  salta. Le marcature delle cronache NFL vengono da data/articoli/fatti_<id>.json (una non riconosciuta = niente lista); college =
  momenti decisivi ESPN. Guida TV, risultati, corsa, Leggende e carte restano con la grafica di prima. accadde.py versione 3:
  marcature, punto più basso (home_wp nflverse, non le linee), prestazione per il quiz, 6 candidate, supplementari da 100 a 20
  punti e penalità se il motivo è quello del giorno prima; sigle di oggi nel play-by-play (LAC, LV, LA) riportate a quelle di allora.

  17/12/2026 (Valerio), guida TV in nero e GIALLO (`NERO_TV`, `GIALLO_TV`), diversa da tutti gli altri post: `social.guida_una` con una
  sola partita (giovedì e lunedì notte: stemmi giganti, ora enorme su fondo giallo), `social.guida_lista` con più partite (fino a 4 =
  schede alte; in giallo quelle incluse negli abbonamenti). Nessun logo DAZN, solo il nome. DAZN sta solo qui: mai nelle slide di
  articoli e cronache. `Voce.grafica`: se cresce, un contenuto già in coda e non uscito si rifà con la stessa chiave.

  17/12/2026 (Valerio), colori dei caroselli: NFL (anteprime e cronache) SEMPRE nera, college, bowl e «Accadde oggi» chiari, guida TV nero e giallo.
  `scripts/caroselli_nfl.py` = le 6 slide dell'anteprima (copertina con foto a tutta pagina, posta in gioco, come arrivano, protagonisti,
  attacco contro difesa, infortunati con l'ora) e la copertina della cronaca; le altre slide della cronaca sono quelle di caroselli.py con
  `K.TEMA_SCURO`. Mai quiz né nome della tv. Dati: home_nfl.json `corsa.turno` (probabilità oggi/se vince/se perde, mai 0% o 100%),
  docs/stats per le yard, e dalla bozza i campi «assenze» e «posta» (ARTICOLI_GUIDA). Chrome va lanciato con
  --run-all-compositor-stages-before-draw: senza, una foto su due poteva avere un pezzo nero in basso.

  17/12/2026 (Valerio), didascalie: sempre il link DIRETTO al contenuto (`SITO` in social.py: /a/<id>.html, /l/<id>.html, /nfl/week/<st>-<N>.html,
  #carta=<n>), mai più «link in bio»; nelle slide «link nella descrizione». Unica eccezione la guida TV, che resta com'era. Accadde oggi
  non ha un articolo sul sito: resta l'invito a seguire il profilo. Corsa ai playoff: la Home. Su Instagram il link nella didascalia non si può toccare.
  19/12/2026 (Valerio): su INSTAGRAM il link della didascalia diventa «link in bio» (`purestats_social.didascalia_ig`, solo sul server: Facebook tiene
  il link diretto) e nelle slide «purestats.it · link in bio». La bio di @purestats1 punta a https://purestats.it/ig.html: `scripts/pagina_ig.py`
  (passo di social.yml dopo social.py, commit su main) tiene gli ultimi 24 post con una miniatura 360 px della prima slide in docs/ig/ e
  l'indirizzo preso dalla didascalia (docs/ig/elenco.json). Elenca i post preparati, anche se poi annullati da Telegram.
  Facebook: da settembre 2026 Meta limita ALCUNE Pagine a 2 post con link al mese (Meta One a pagamento per averne di più): se su Telegram
  Facebook risulta «non riuscito» per i link, la causa è questa.

- 01/01/2027 (Valerio), caroselli nuovi in `scripts/caroselli_2027.py` (caratteri OFL in scripts/font_social/):
  · Corsa ai playoff, 5 slide «Campo»: esce il martedì SOLO con `data/playoff_ufficiale.json` fresco (max 3 giorni) e con `settimanaGiocata` uguale
    alla week appena finita; si ferma da sola quando non resta niente da decidere. Forma del file: {"stagione", "settimanaGiocata", "aggiornato":
    "AAAA-MM-GG", "fonte", "AFC": [7 sigle dalla n. 1 alla n. 7], "NFC": [7], "qualificate": [...], "eliminate": [...], "tabellone": true|false}.
    Teste di serie e qualificate sono quelle UFFICIALI (NFL.com): la simulazione non riproduce gli spareggi.
  · Tabellone «Biglietti» (scelta B): solo con "tabellone": true nello stesso file. Sfondo di Valerio (Gemini) in data/social/tabellone.jpg (messo il 1/1).
    Esce UNA volta sola, martedì 12 gennaio, completo dopo la Week 18 (Valerio): prima "tabellone" resta false.
  · Draft 2027 «Lavagna», da `data/draft/<data di uscita>.json` (forma in data/draft/esempio.json, mai pubblicato; tipi di slide:
    copertina, ordine, probabilita, voti, dove, conviene, coppie, movimenti, chiusura; massimo 9). Numeri da `scripts/draft_sim.py`. Due edizioni:
    1° gennaio (uscita) e martedì 12 gennaio (ordine definitivo), diverse tra loro; poi fermo fino al Draft vero (Valerio deciderà).
  · Accadde oggi: niente più «Sotto di N e poi vincono». Il ricordo si racconta come le Leggende: `data/accadde/<giorno di uscita>.json` {"data" della
    partita, "titolo": [3 righe, l'ultima con *], "titoloRacconto": [2 righe], "paragrafi": [3], "didascalia", "fonti": [...]}, scritto ogni giorno da
    un'attività programmata. Senza racconto social.py aspetta fino alle 9 italiane, poi esce con un titolo neutro.

- Dicembre 2026, rinunce ai bowl: i titolari si contano sull'intera stagione (Protocollo 12), quindi una squadra
  che ha cambiato QB a metà anno ha ancora il vecchio come titolare (Rice: Jacurri Brown, ora ricevitore; gioca
  Gael Ochoa). Prima di spuntare le rinunce, controllare a mano le squadre che hanno cambiato QB.

## Da fare da sabato 21/11/2026 (dopo il rinnovo dell'abbonamento, ore 5)

1. Sezione «LEGGENDE»: struttura, classifiche, «Mai battuto» e i primi 3 racconti fatti il 21/11 (vedi sopra); restano gli
   altri racconti e il college. (nome scelto al posto di «Hall of Fame», marchio del museo di Canton), stile del template
   mostrato il 19/11: menu accanto ad ARTICOLI; racconto in evidenza con il numero di maglia grande nei colori della
   squadra (niente foto dei giocatori); «I più grandi» per ruolo (QB, RB, WR, TE, difesa, allenatori) in due elenchi:
   Record (dati) e I più grandi (criteri dichiarati: titoli, MVP, All-Pro, record, Canton, squadra dei 100 anni NFL);
   Dinastie come linea del tempo (Steelers '70, 49ers '80, Cowboys '90, Patriots 2001-19, Dolphins di Shula e il 1972);
   schede «Mai battuto». Fonti: nflverse (dal 1999, draft con Hall of Fame, rose), Wikipedia per le carriere prima
   del 1999 (da citare), niente Pro Football Reference (vieta la raccolta). Video solo da canali ufficiali NFL / NFL
   Films, scelti a mano, incorporati con youtube-nocookie, senza API.
   Ordine: struttura + classifiche (2 sessioni), poi racconti 2-3 a sessione o con attività programmata, poi college.
   Racconti: Kurt Warner; Joe Montana (record, The Catch 1982, drive del Super Bowl XXIII); Dan Marino e il 1984;
   Brady-Belichick a New England; i più grandi TE e RB; Ice Bowl 1967; Immaculate Reception 1972; Dolphins 1972
   imbattuti; rimonta da 28-3 nel Super Bowl LI; presa di Tyree (Super Bowl XLII, fine del 18-0); Barry Sanders che
   si ritira al massimo; Jerry Rice; Lawrence Taylor. College: Hail Mary di Flutie 1984, «The Play» Cal-Stanford 1982,
   Kick Six 2013, Boise State al Fiesta Bowl 2007.
2. Ogni fatto e record va riverificato prima di pubblicare (stesso metodo degli articoli).
