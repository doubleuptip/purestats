"""Sezione privata NFL e College: partite, giocatori chiave, reparti e vantaggi dati dalle difese.

Uso: python scripts/fetch_duelli.py nfl|college, subito dopo fetch_nfl.py / fetch_college.py nello stesso
workflow: legge il file locale data/privato_<lega>.json (prossimo turno, indici, giocatori chiave, mai
committato), scarica il play-by-play della stagione e calcola con scripts/reparti.py:
  - per ogni reparto (corse, passaggi, pressione, giocate lunghe) la posizione di attacco e difesa;
  - i vantaggi: difesa tra le peggiori (vantaggio per l'attacco) o tra le migliori (vantaggio per la difesa);
  - per ogni giocatore chiave la previsione di yard: media della stagione + effetto della difesa che trova;
  - margine e totale attesi per effetto delle due difese, in punti tarati sullo storico 2019–2025;
  - la "forza" di ogni vantaggio (effetto diviso la variabilità normale) per la classifica dei migliori.
Solo statistiche: nessuna quota, nessuna indicazione di gioco. I bookmaker tengono già conto di tutto questo
(verificato sulle linee NFL di chiusura): i vantaggi sono un quadro per il giudizio, non un vantaggio sulla quota.

Il risultato viene CIFRATO con la password nel secret DUELLI_PASSWORD e scritto in docs/duelli_<lega>.dat.
Il repository è pubblico: i dati in chiaro non vengono mai scritti su disco né stampati nei log.
Senza password lo script si ferma senza toccare nulla.

Cifratura (verificabile, solo libreria standard):
  chiave = PBKDF2-HMAC-SHA256(password, sale casuale, ITERAZIONI) -> 64 byte: 32 cifratura + 32 controllo
  flusso = SHA-256(chiave_cifratura || nonce || contatore a 4 byte), blocco dopo blocco, in XOR coi dati
  controllo = HMAC-SHA256(chiave_controllo, nonce || dati cifrati): una password sbagliata viene riconosciuta
La pagina rifà gli stessi passaggi nel browser con WebCrypto.

Fonti (gratuite, nessuna chiave): play-by-play nflverse (CC BY 4.0) per l'NFL e cfbfastR
(sportsdataverse-data) per il college.
"""
from __future__ import annotations

import base64
import csv
from collections import defaultdict
import gzip
import hashlib
import hmac
import io
import json
import os
import secrets
import shutil
import sys
import tempfile
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reparti as RP  # noqa: E402
import contesto as C  # noqa: E402
import mercato as MK  # noqa: E402
import difesa_charlie as DC  # noqa: E402
import td_charlie as TD  # noqa: E402
import duelli_uno as DU  # noqa: E402

TD_RACCOLTA = TD.Raccolta()      # touchdown dei giocatori: si riempie mentre si legge il play-by-play NFL
DU_RACCOLTA = None               # duelli «Uno contro uno» (duelli_uno.py): creata in main per il campionato

RADICE = Path(__file__).resolve().parent.parent
LEGHE = {"nfl": "NFL", "college": "College"}
ITERAZIONI = 200_000
VERSIONE = 2
PBP = {"nfl": "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{s}.csv.gz",
       "college": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/cfbfastR_cfb_pbp/play_by_play_{s}.csv"}
UA = {"User-Agent": "purestats (statistiche personali)"}
REPARTO_GIOCATORE = {"QB": "passaggi", "WR": "passaggi", "TE": "passaggi", "RIC": "passaggi", "RB": "corse",
                     "QB CORSE": "corse"}   # college: le corse del QB che corre (dal 19/11/2026)
csv.field_size_limit(10**8)



# ------------------------------------------------------------------ cifratura
def cifra(testo: bytes, password: str) -> dict:
    sale, nonce = secrets.token_bytes(16), secrets.token_bytes(16)
    chiave = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), sale, ITERAZIONI, dklen=64)
    k_cif, k_mac = chiave[:32], chiave[32:]
    flusso = bytearray()
    contatore = 0
    while len(flusso) < len(testo):
        flusso += hashlib.sha256(k_cif + nonce + contatore.to_bytes(4, "big")).digest()
        contatore += 1
    cifrato = bytes(a ^ b for a, b in zip(testo, flusso))
    mac = hmac.new(k_mac, nonce + cifrato, hashlib.sha256).digest()
    b64 = lambda x: base64.b64encode(x).decode("ascii")
    return {"versione": VERSIONE, "iterazioni": ITERAZIONI, "sale": b64(sale), "nonce": b64(nonce),
            "mac": b64(mac), "dati": b64(cifrato)}


def decifra(pacchetto: dict, password: str) -> bytes:
    """Usata solo per verificare il file appena scritto (stessa procedura della pagina)."""
    d = lambda k: base64.b64decode(pacchetto[k])
    chiave = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), d("sale"), pacchetto["iterazioni"], dklen=64)
    nonce, cifrato = d("nonce"), d("dati")
    if not hmac.compare_digest(hmac.new(chiave[32:], nonce + cifrato, hashlib.sha256).digest(), d("mac")):
        raise ValueError("controllo non superato")
    flusso = bytearray()
    i = 0
    while len(flusso) < len(cifrato):
        flusso += hashlib.sha256(chiave[:32] + nonce + i.to_bytes(4, "big")).digest()
        i += 1
    return bytes(a ^ b for a, b in zip(cifrato, flusso))


# ------------------------------------------------------------------ partite e orari
def leggi_json(percorso: Path) -> dict:
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"Non riesco a leggere {percorso.name} ({e}): quel campionato resta senza duelli in questo giro.")
        return {}


def orario_roma(data: str, ora: str) -> tuple[str, str]:
    """Data e ora come le scrive PureStats (ora della costa est USA) -> data e ora italiane.
    Senza ora resta solo la data."""
    if not data:
        return "", ""
    if not ora:
        return data, ""
    try:
        from zoneinfo import ZoneInfo
        t = datetime.fromisoformat(f"{data}T{ora}").replace(tzinfo=ZoneInfo("America/New_York"))
        t = t.astimezone(ZoneInfo("Europe/Rome"))
        return t.strftime("%Y-%m-%d"), t.strftime("%H:%M")
    except Exception:                # noqa: BLE001 - fuso non disponibile: si lascia l'ora originale
        return data, ora




# ------------------------------------------------------------------ play-by-play
def azioni_stagione(lega: str, stagione: int, cartella: str) -> list:
    """Scarica il play-by-play della stagione su disco (il college pesa ~400 MB) e lo riduce alle azioni."""
    url = PBP[lega].format(s=stagione)
    percorso = Path(cartella) / f"pbp_{lega}_{stagione}"
    print(f"{LEGHE[lega]}: scarico il play-by-play {stagione}...")
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=600) as r, open(percorso, "wb") as out:
        shutil.copyfileobj(r, out, length=1 << 20)
    apri = (lambda: io.TextIOWrapper(gzip.open(percorso), encoding="utf-8", newline="")) if lega == "nfl" \
        else (lambda: open(percorso, encoding="utf-8", newline=""))
    punti = {}
    with apri() as fh:
        righe = _con_punti(csv.DictReader(fh), lega, punti)
        if lega == "nfl":
            righe = TD_RACCOLTA.passa(righe)
        if DU_RACCOLTA is not None:
            righe = DU_RACCOLTA.passa(righe)
        azioni = list(RP.azioni_nflverse(righe) if lega == "nfl" else RP.azioni_cfbfastr(righe))
    percorso.unlink()
    print(f"{LEGHE[lega]}: {len(azioni)} azioni di corsa e passaggio, {len(punti)} partite con il punteggio.")
    return azioni, punti


def _con_punti(righe, lega: str, punti: dict):
    """Lascia passare le righe e intanto annota il punteggio finale di ogni partita:
    {game_id: {"w": settimana, squadra: punti}}. NFL: home_score/away_score (finali, su ogni riga);
    college: il massimo dei punti visti per squadra nella partita (i punti non scendono mai)."""
    for r in righe:
        g = r.get("game_id")
        try:
            if lega == "nfl":
                if r.get("season_type") in ("REG", "POST") and g not in punti and r.get("home_score") not in ("", "NA", None):
                    punti[g] = {"w": int(float(r["week"])), r["home_team"]: float(r["home_score"]),
                                r["away_team"]: float(r["away_score"])}
            elif r.get("pos_team") and r.get("def_pos_team"):
                d = punti.setdefault(g, {"w": int(float(r["week"]))})
                for sq, col in ((r["pos_team"], "pos_team_score"), (r["def_pos_team"], "def_pos_team_score")):
                    v = RP._f(r.get(col))
                    if v is not None:
                        d[sq] = max(d.get(sq, 0.0), v)
        except (KeyError, ValueError):
            pass
        yield r


def norma_punti(punti: dict, settimana: int) -> dict:
    """Punti segnati in media da ogni squadra nelle partite PRIMA della settimana (la «norma» della verifica)."""
    fatti = defaultdict(list)
    for d in punti.values():
        if d.get("w", 99) >= settimana:
            continue
        for sq, v in d.items():
            if sq != "w":
                fatti[sq].append(v)
    return {sq: sum(v) / len(v) for sq, v in fatti.items() if len(v) >= RP.MIN_PARTITE}


def norma_corretta(punti: dict, settimana: int, prima_divisione: set) -> dict:
    """Punti segnati corretti per le difese affrontate (misura del 14/11, protocollo 5): ogni partita vale i punti
    segnati meno quanto quella difesa concede in più della media. Solo partite con almeno una squadra di prima
    divisione (come il play-by-play) e solo avversari con almeno 2 partite note prima della settimana.
    Serve per il margine del college; la media generale si annulla nella differenza tra le due squadre."""
    storia = defaultdict(list)          # squadra -> [(fatti, subiti, avversario)]
    for d in punti.values():
        if d.get("w", 99) >= settimana:
            continue
        sq = [k for k in d if k != "w"]
        if len(sq) != 2 or not (sq[0] in prima_divisione or sq[1] in prima_divisione):
            continue
        a, b = sq
        storia[a].append((d[a], d[b], b))
        storia[b].append((d[b], d[a], a))
    concessi = {sq: sum(x[1] for x in v) / len(v) for sq, v in storia.items() if len(v) >= 2}
    base = [v for sq, v in concessi.items() if sq in prima_divisione]
    if not base:
        return {}
    media = sum(base) / len(base)
    out = {}
    for sq, v in storia.items():
        valori = [x[0] - (concessi[x[2]] - media) for x in v if x[2] in concessi]
        if len(v) >= RP.MIN_PARTITE and len(valori) >= 3:
            out[sq] = sum(valori) / len(valori)
    return out


def campi_neutri(lega: str, stagione: int) -> set:
    """{(casa, ospite)} delle partite in campo neutro della stagione: lì il fattore campo non si applica.
    NFL: colonna location del calendario nflverse (partite all'estero, Super Bowl); college: archivio
    data/college.csv (CampoNeutro da CollegeFootballData: bowl, partite in stadi terzi)."""
    out = set()
    if lega == "nfl":
        testo = C._get("https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv", 60)
        for r in csv.DictReader(io.StringIO(testo)):
            if r.get("season") == str(stagione) and r.get("location") == "Neutral":
                out.add((r["home_team"], r["away_team"]))
    else:
        # l'archivio può essere scritto senza riga d'intestazione: si usano le colonne di fetch_college
        from fetch_college import COLONNE
        with open(RADICE / "data" / "college.csv", encoding="utf-8", newline="") as fh:
            righe = list(csv.reader(fh))
        if righe and righe[0] and righe[0][0] == "Stagione":
            intest, righe = righe[0], righe[1:]
        else:
            intest = COLONNE
        for valori in righe:
            r = dict(zip(intest, valori))
            if r.get("Stagione") == str(stagione) and r.get("CampoNeutro") == "1":
                out.add((r["Casa"], r["Ospite"]))
        if not righe:
            raise RuntimeError("archivio college vuoto")
    return out


def segna_fuori_playoff(schede: list) -> None:
    """Indizio di Charlie (Protocollo 11, gruppo B): squadre già fuori dai playoff nella settimana in corso.
    Simulazione del resto della stagione (scripts/nfl_playoff.py) con calendario e anagrafica nflverse."""
    import nfl_playoff
    from nfl_indici import SQUADRE_URL
    partite = C._get("https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv", 60)
    squadre = C._get(SQUADRE_URL, 60)
    if not partite or not squadre:
        raise RuntimeError("calendario o anagrafica nflverse non scaricati")
    st = nfl_playoff.stato(partite, squadre)
    if not st:
        print("NFL: indizio playoff non applicabile (prima della settimana "
              f"{nfl_playoff.SETTIMANA_MINIMA} o stagione regolare finita).")
        return
    n = 0
    for sc in schede:
        x = st["partite"].get(f"{sc['ospite']}@{sc['casa']}")
        if x:
            sc["playoff"] = {**x, "settimana": st["settimana"]}
            n += x["casa"]["fuori"] != x["ospite"]["fuori"]
    print(f"NFL: playoff simulati ({st['simulazioni']} volte) per la settimana {st['settimana']}: "
          f"{n} partite con una sola squadra già fuori (indizio in Charlie).")


PESO_TITOLARI = {"QB": 3.0, "RB": 1.0, "REC": 1.0, "DIF": 0.5}       # Protocollo 12
POSTI_TITOLARI = {"QB": 1, "RB": 1, "REC": 3, "DIF": 3}


def _numero_tabellino(x) -> float:
    try:
        return float(str(x).split("/")[-1])
    except ValueError:
        return 0.0


def titolari_college(stagione: int) -> dict:
    """{squadra: [[nome, ruolo, peso], ...]}: i titolari della stagione regolare dai tabellini ESPN, con le
    definizioni del Protocollo 12 (QB con più tentativi, RB con più corse, 3 ricevitori per yard, 3 difensori per
    placcaggi). Solo squadre con almeno 8 partite."""
    from fetch_college import carica_tabellini
    somma = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    nomi, partite = {}, defaultdict(int)
    for v in carica_tabellini(stagione).values():
        if v.get("tipo") != "regular":
            continue
        et = v.get("etichette") or {}
        for sq, cats in (v.get("squadre") or {}).items():
            partite[sq] += 1
            for cat, col, ruolo in (("passing", "C/ATT", "QB"), ("rushing", "CAR", "RB"),
                                    ("receiving", "YDS", "REC"), ("defensive", "TOT", "DIF")):
                lab = et.get(cat) or []
                if col not in lab:
                    continue
                i = lab.index(col)
                for r in cats.get(cat) or []:
                    if len(r) > 2 + i:
                        somma[sq][ruolo][r[0]] += _numero_tabellino(r[2 + i])
                        nomi[r[0]] = r[1]
    out = {}
    for sq, ruoli in somma.items():
        if partite[sq] < 8:
            continue
        lista = []
        presi = set()
        for ruolo in ("QB", "RB", "REC", "DIF"):
            # nessuno due volte: nel college il QB che corre è spesso anche il primo per corse (19/11/2026);
            # RB solo chi corre più di quanto lanci
            candidati = [(pid, v) for pid, v in ruoli.get(ruolo, {}).items() if pid not in presi and v > 0
                         and not (ruolo == "RB" and ruoli.get("QB", {}).get(pid, 0) > v)]
            migliori = sorted(candidati, key=lambda x: -x[1])[:POSTI_TITOLARI[ruolo]]
            presi |= {pid for pid, _v in migliori}
            lista += [[nomi.get(pid, ""), ruolo, PESO_TITOLARI[ruolo]] for pid, _v in migliori]
        out[sq] = lista
    return out


def segna_titolari_bowl(schede: list, stagione: int) -> None:
    """Indizio di Charlie per le rinunce ai bowl (Protocollo 12, conferma non superata: si spunta a mano).
    Bowl = partita dal 13 dicembre in poi (dopo le finali di conference)."""
    bowl = [sc for sc in schede if (sc.get("data") or "")[5:] >= "12-13" or (sc.get("data") or "")[5:7] == "01"]
    if not bowl:
        return
    tit = titolari_college(stagione)
    for sc in bowl:
        if sc["casa"] in tit and sc["ospite"] in tit:
            sc["titolari"] = {"casa": tit[sc["casa"]], "ospite": tit[sc["ospite"]]}
    print(f"College: titolari per le rinunce in {sum(1 for sc in bowl if 'titolari' in sc)} bowl su {len(bowl)}.")


# ------------------------------------------------------------------ scheda partita
def reparti_partita(st: dict, casa: str, ospite: str) -> list[dict]:
    """Ogni reparto nei due versi, con posizioni e verdetto basato sulla difesa (la parte verificata)."""
    out = []
    for area in RP.AREE:
        for att, dif in ((ospite, casa), (casa, ospite)):
            a, d = st.get(att), st.get(dif)
            if not a or not d or area not in d["rango_dif"] or area not in a["rango_att"]:
                continue
            n = d["n"]
            migl, pegg = RP.soglie(n)
            rd = d["rango_dif"][area]
            verso = "attacco" if rd >= pegg else "difesa" if rd <= migl else None
            out.append({"area": area, "att": att, "dif": dif, "ra": a["rango_att"][area], "rd": rd, "n": n,
                        "verso": verso})
    return out


# ------------------------------------------------------------------ giudizio scritto
# Parole per lo sbilanciamento, relative al campionato: sotto la mediana delle coppie possibili = lieve,
# fino all'85° percentile = moderato, oltre = forte (misurato il 13/11 su tutte le coppie NFL 2026 sett. 11
# e college 2026 sett. 13). Il college ha valori più alti perché le squadre sono molto più diverse.
SCALA = {"NFL": {"totale": (0.10, 0.20), "margine": (0.07, 0.14)},
         "College": {"totale": (0.20, 0.43), "margine": (0.22, 0.45)}}
# Percentuali MISURATE sullo storico 2019-2025 (misure/percentuali.py e percentuali_gioc.py, 13/11):
# quante volte la partita è finita dalla parte indicata dalle difese rispetto alla norma delle due squadre,
# per livello di sbilanciamento (1.409 partite NFL, 2.979 college). Contro la linea di chiusura NFL: 47-51%.
# Rifatte il 14/11 (misure/finale.py) con il riferimento nuovo: norme + fattore campo + correzione del totale college
# + norma corretta per il margine college. Stesse soglie di forza.
PCT_PARTITA = {"NFL": {"totale": {"lieve": 50, "moderato": 57, "forte": 63},
                       "margine": {"lieve": 55, "moderato": 56, "forte": 54}},
               "College": {"totale": {"lieve": 56, "moderato": 63, "forte": 71},
                           "margine": {"lieve": 55, "moderato": 62, "forte": 74}}}
# Giocatori (9.997 prestazioni NFL, 19.924 college): con la difesa tra le peggiori, % di partite SOPRA la sua media;
# con la difesa tra le migliori, % di partite SOTTO la sua media. Le yard sono sbilanciate (poche partite enormi
# alzano la media), quindi di solito si sta sotto la media più spesso che sopra.
PCT_GIOCATORE = {"NFL": {"QB": (52, 53), "RB": (51, 61), "WR": (43, 60), "TE": (48, 61)},
                 "College": {"QB": (51, 59), "RB": (54, 60), "WR": (45, 61), "TE": (45, 67)}}
GIOCO = {"corse": "il gioco di corse", "passaggi": "il gioco sui passaggi", "pressione": "la protezione del QB",
         "esplosive": "le giocate lunghe"}
DIFESA = {"corse": "difesa contro le corse", "passaggi": "difesa sui passaggi", "pressione": "pressione sul QB",
          "esplosive": "difesa sulle giocate lunghe"}


def _num(x, dec=1):
    return f"{abs(x):.{dec}f}".replace(".", ",")


def parola(campionato: str, tipo: str, forza: float) -> str:
    basso, alto = SCALA[campionato][tipo]
    return "lieve" if forza < basso else "moderato" if forza < alto else "forte"


def giudizio(campionato: str, s: dict) -> str:
    """Due-quattro frasi dai numeri della scheda, sempre uguali per gli stessi numeri (niente AI esterna)."""
    nome = {s["casa"]: s["nomeCasa"], s["ospite"]: s["nomeOspite"]}
    frasi = []
    P = s.get("partita")
    if P and P.get("attesoCasa") is not None:
        ac, ao = P["attesoCasa"], P["attesoOspite"]
        nc, no = P["normaCasa"], P["normaOspite"]
        if abs(ac - ao) < 1:
            chi = "partita alla pari"
        else:
            fav = s["casa"] if ac > ao else s["ospite"]
            chi = f"{nome[fav]} avanti di {_num(ac - ao)}"
        if P.get("neutro"):
            campo = "campo neutro, nessun vantaggio di casa"
        elif P.get("campo"):
            campo = f"{_num(P['campo'])} punti di vantaggio a {nome[s['casa']]} per il campo"
        else:
            campo = "senza vantaggio del campo"
        frasi.append(f"Punteggio atteso dai numeri: {nome[s['ospite']]} {round(ao)} – {nome[s['casa']]} {round(ac)} "
                     f"({chi}; di solito segnano {_num(no)} e {_num(nc)}, {campo}).")
    if P:
        t = P["totale"]
        if abs(t) < 0.5:
            frasi.append("Per le difese il totale è in linea con la norma delle due squadre.")
        else:
            liv = parola(campionato, "totale", P["forzaTotale"])
            frasi.append(f"Partita spinta verso {'più' if t > 0 else 'meno'} punti del solito: {'+' if t > 0 else '−'}"
                         f"{_num(t)} rispetto alla norma delle due squadre, sbilanciamento {liv} (nello storico "
                         f"{PCT_PARTITA[campionato]['totale'][liv]}% delle volte {'sopra' if t > 0 else 'sotto'} la norma).")
        m = P["margine"]
        if abs(m) < 0.5:
            frasi.append("Sul margine le due difese si equivalgono.")
        else:
            fav = s["casa"] if m > 0 else s["ospite"]
            liv = parola(campionato, "margine", P["forzaMargine"])
            frasi.append(f"Sul margine le difese favoriscono {nome[fav]} di {_num(m)} punti rispetto alla norma "
                         f"(sbilanciamento {liv}, nello storico {PCT_PARTITA[campionato]['margine'][liv]}% delle volte "
                         f"da quella parte).")
    # assenze: chi è colpito di più (peso totale delle assenze; college con la posizione nazionale)
    for lato, sq in (("assenzeOspite", s["ospite"]), ("assenzeCasa", s["casa"])):
        a = s.get(lato)
        if not a or not a.get("giocatori"):
            continue
        fuori = [g for g in a["giocatori"] if g["stato"].upper() in ("O", "OFS", "OUT", "D", "DOUBTFUL", "S", "INATTIVO")]
        nomi = ", ".join(f"{g['nome']} ({g['ruolo']})" for g in fuori[:3])
        nuovi = [g for g in a["giocatori"] if g.get("nuovo")]
        pezzi = []
        if campionato == "College" and a.get("rango"):
            # 21/11/2026: «d'America» si leggeva come un nome; ora dice chiaro di cosa è la classifica
            pezzi.append(f"assenze tra le più pesanti del college: {int(a['rango'])}ª squadra su 138, "
                         f"{int(a['n'] or 0)} giocatori in lista" if a["rango"] <= 15 else
                         f"{int(a['n'] or 0)} giocatori in lista, peso delle assenze {int(a['rango'])}ª squadra su 138")
        elif a.get("impatto"):
            pezzi.append(f"assenti per circa il {round(a['impatto'] * 10)}% della produzione")
        if nomi:
            pezzi.append("fuori " + nomi)
        if nuovi:
            pezzi.append(f"novità della settimana: {', '.join(g['nome'] for g in nuovi[:3])}")
        if pezzi:
            frasi.append(f"{nome[sq]}: " + "; ".join(pezzi) + ".")
    m = s.get("meteo")
    if m and m.get("coperto"):
        frasi.append("Stadio coperto: il meteo non conta.")
    elif m:
        if m.get("effetto"):
            frasi.append(f"Meteo: {m['effetto']['testo']}.")
        elif m.get("tempC") is not None and m["tempC"] <= 0:
            frasi.append(f"Meteo: {m['tempC']} °C, vento debole; il freddo da solo nello storico non sposta i punti.")
    fc, fo = s.get("forzaCasa"), s.get("forzaOspite")
    if fc and fo:
        n = fc["n"]
        for att, dif, sa, sd in ((fc, fo, s["casa"], s["ospite"]), (fo, fc, s["ospite"], s["casa"])):
            ra, rd = att["att"]["rango_successo"], dif["dif"]["rango_successo"]
            if ra <= n * 0.2 and rd >= n * 0.65:
                frasi.append(f"Incastro favorevole: l'attacco di {nome[sa]} è {ra}° per success rate, la difesa di "
                             f"{nome[sd]} {rd}ª su {n}.")
            elif ra >= n * 0.75 and rd <= n * 0.25:
                frasi.append(f"Incastro sfavorevole: l'attacco di {nome[sa]} è {ra}° per success rate contro una difesa "
                             f"{rd}ª su {n}.")
    netti = [r for r in s.get("reparti") or [] if r["verso"]]
    if netti:
        r = max(netti, key=lambda r: abs((r["rd"] - 1) / max(r["n"] - 1, 1) - 0.5))
        dove = "tra le più deboli" if r["verso"] == "attacco" else "tra le migliori"
        frasi.append(f"Il confronto più netto: {GIOCO[r['area']]} di {nome.get(r['att'], r['att'])} contro la "
                     f"{DIFESA[r['area']]} di {nome.get(r['dif'], r['dif'])}, {r['rd']}ª su {r['n']}, {dove}.")
    gioc = [v for v in s.get("vantaggi") or [] if v["tipo"] == "giocatore" and v.get("effetto") is not None]
    if gioc:
        v = max(gioc, key=lambda v: v["forza"])
        frasi.append(f"Tra i giocatori spicca {v['nome']} ({v['ruolo']}, {nome.get(v['squadra'], v['squadra'])}): "
                     f"{round(v['previsione'])} {v.get('misura') or 'yard'} previste contro una media di "
                     f"{round(v['media'])} ({'+' if v['effetto'] > 0 else '−'}{_num(v['effetto'])} per la difesa che trova"
                     + (f"; nello storico {v['pct']}% delle volte {'sopra' if v['verso'] == 'attacco' else 'sotto'} la sua media"
                        if v.get("pct") else "") + ").")
    if not frasi:
        return ""
    frasi.append("È una lettura della partita, non un consiglio: contro la linea del bookmaker queste indicazioni "
                 "finiscono dalla parte giusta circa una volta su due.")
    return " ".join(frasi)


def giocatori_contro(campionato: str, giocatori: list, avversario: str, st: dict) -> list[dict]:
    """Previsione di yard = media della stagione + effetto della difesa avversaria nel suo reparto."""
    out = []
    tar = RP.TARATURA_GIOCATORI[campionato]
    for p in giocatori or []:
        q = dict(p)
        ruolo = str(p.get("ruolo", "")).upper()
        ruolo = "WR" if ruolo == "RIC" else ruolo
        area = REPARTO_GIOCATORE.get(ruolo)
        d = st.get(avversario)
        q.update({"previsione": None, "effetto": None, "forza": 0.0, "vantaggio": None, "errore": None})
        if area and d and area in d["rango_dif"] and ruolo in tar and p.get("mediaStagione") is not None:
            pieno, variab, errore = tar[ruolo]
            rd, n = d["rango_dif"][area], d["n"]
            migl, pegg = RP.soglie(n)
            effetto = pieno * (d["pct_dif"][area] - 0.5)
            verso = "attacco" if rd >= pegg else "difesa" if rd <= migl else None
            # percentuali storiche solo dove misurate (le corse del QB non lo sono ancora)
            pa, pd = PCT_GIOCATORE[campionato].get(ruolo, (None, None))
            q["pct"] = pa if verso == "attacco" else pd if verso == "difesa" else None
            q.update({"areaDifesa": area, "rangoDifesa": rd, "squadreTotali": n,
                      "effetto": round(effetto, 1), "previsione": round(p["mediaStagione"] + effetto),
                      "errore": errore, "forza": round(abs(effetto) / variab, 3),
                      "vantaggio": "attacco" if rd >= pegg else "difesa" if rd <= migl else None})
        out.append(q)
    return out


def indice_squadra(indici: dict, squadra: str):
    for x in (indici or {}).get("squadre") or []:
        if x.get("squadra") == squadra:
            return {"posizione": x.get("posizione"), "netto": x.get("netto"),
                    "attacco": x.get("attacco"), "difesa": x.get("difesa")}
    return None


def scheda(campionato: str, g: dict, extra: dict | None, st: dict, loghi: dict, indici: dict,
           norma: dict | None = None, norma_margine: dict | None = None) -> dict | None:
    casa, ospite = g.get("casa"), g.get("ospite")
    if casa not in st or ospite not in st:
        return None
    data, ora = orario_roma(g.get("data") or "", g.get("ora") or "")
    inizio = C.kickoff_utc(g.get("data") or "", g.get("ora") or "")
    lc, lo = loghi.get(casa) or {}, loghi.get(ospite) or {}
    extra = extra or {}
    gc = giocatori_contro(campionato, extra.get("giocatoriCasa"), ospite, st)
    go = giocatori_contro(campionato, extra.get("giocatoriOspite"), casa, st)
    tp = RP.TARATURA_PUNTI[campionato]
    pc, po = RP.punti_difesa(st, casa, ospite), RP.punti_difesa(st, ospite, casa)
    partita = None
    if pc is not None and po is not None:
        tot, marg = tp["totale"] * (pc + po), tp["margine"] * (pc - po)
        partita = {"totale": round(tot, 1), "margine": round(marg, 1),
                   "forzaTotale": round(abs(tot) / tp["var_totale"], 3),
                   "forzaMargine": round(abs(marg) / tp["var_margine"], 3),
                   "puntiCasa": round(tp["totale"] * pc, 1), "puntiOspite": round(tp["totale"] * po, 1)}
        for tipo, forza in (("totale", partita["forzaTotale"]), ("margine", partita["forzaMargine"])):
            liv = parola(campionato, tipo, forza)
            partita["livello" + tipo.capitalize()] = liv
            partita["pct" + tipo.capitalize()] = PCT_PARTITA[campionato][tipo][liv]
        # punteggio atteso: totale = norme + correzione del campionato + effetto difese; margine = differenza delle
        # norme (college: corrette per le difese affrontate) + fattore campo + effetto difese. Le due squadre
        # si dividono totale e margine in modo che somma e differenza tornino (misura del 14/11).
        neutro = bool(g.get("neutro"))
        campo = 0.0 if neutro else tp["campo"]
        partita.update({"campo": campo, "neutro": neutro})
        if norma and casa in norma and ospite in norma:
            nm = norma_margine if tp["norma_margine"] and norma_margine else None
            diff = (nm[casa] - nm[ospite]) if nm and casa in nm and ospite in nm else norma[casa] - norma[ospite]
            T = norma[casa] + norma[ospite] + tp["costante_totale"] + tot
            M = diff + campo + marg
            partita.update({"normaCasa": round(norma[casa], 1), "normaOspite": round(norma[ospite], 1),
                            "correzioneTotale": tp["costante_totale"],
                            "attesoCasa": round((T + M) / 2, 1), "attesoOspite": round((T - M) / 2, 1)})
    rep = reparti_partita(st, casa, ospite)
    # vantaggi in evidenza: giocatori con difesa agli estremi, poi reparti agli estremi
    vantaggi = []
    for squadra, gruppo in ((casa, gc), (ospite, go)):
        for p in gruppo:
            if p["vantaggio"]:
                vantaggi.append({"tipo": "giocatore", "verso": p["vantaggio"], "squadra": squadra,
                                 "difesa": ospite if squadra == casa else casa, "nome": p.get("nome"),
                                 "ruolo": p.get("ruolo"), "misura": p.get("misura"), "media": p.get("mediaStagione"),
                                 "previsione": p["previsione"], "effetto": p["effetto"], "forza": p["forza"],
                                 "areaDifesa": p["areaDifesa"], "rangoDifesa": p["rangoDifesa"], "n": p["squadreTotali"],
                                 "pct": p.get("pct")})
    for r in rep:
        if r["verso"]:
            # ordine tra i reparti: prima le difese più agli estremi (non entra nei 3 migliori)
            vantaggi.append({"tipo": "reparto", **r, "forza": round(abs((r["rd"] - 1) / max(r["n"] - 1, 1) - 0.5) / 100, 5)})
    vantaggi.sort(key=lambda v: (v["tipo"] != "giocatore", -v["forza"]))
    out = {"campionato": campionato, "data": data, "ora": ora, "casa": casa, "ospite": ospite,
           "inizioUtc": inizio.isoformat() if inizio else None,
            "nomeCasa": lc.get("breve") or casa, "nomeOspite": lo.get("breve") or ospite,
            "logoCasa": lc.get("logo") or "", "logoOspite": lo.get("logo") or "",
            "coloreCasa": lc.get("colore") or "", "coloreOspite": lo.get("colore") or "",
            "conferenceCasa": g.get("confCasa"), "conferenceOspite": g.get("confOspite"),
            "indiceCasa": indice_squadra(indici, casa), "indiceOspite": indice_squadra(indici, ospite),
            "giocatoriCasa": gc, "giocatoriOspite": go, "partita": partita,
            "vantaggi": vantaggi, "reparti": rep}
    out["giudizio"] = giudizio(campionato, out)
    return out


# ------------------------------------------------------------------ contesto: forza, assenze, meteo
ASSENTI_MOSTRATI = 6


def _assenze_brevi(d: dict | None) -> dict | None:
    if not d:
        return None
    gio = [g for g in d.get("giocatori") or [] if g.get("stato", "").upper() not in ("P", "PROBABLE", "A")]
    return {**{k: d.get(k) for k in ("n", "nuovi", "impatto", "rango")}, "giocatori": gio[:ASSENTI_MOSTRATI],
            "altri": max(0, len(gio) - ASSENTI_MOSTRATI)}


IN_DUBBIO = ("Q", "QUESTIONABLE", "D", "DOUBTFUL", "O", "OUT")


def applica_inattivi(sc: dict, quote_nome: dict | None = None) -> None:
    """Corregge le assenze con gli inattivi del giorno (01/12/2026, strada C scelta da Valerio: mai «gioca» dedotto).
    Fonte 1, l'elenco ufficiale della squadra (sc["inattiviUfficiali"], inattivi_ufficiali.py): chi c'è è INATTIVO;
    se l'elenco è completo (almeno 5 nomi), chi era in dubbio o fuori nel rapporto e non c'è diventa ATTIVO
    («Gioca (non è tra gli inattivi ufficiali)»). Fonte 2, solo se l'elenco ufficiale manca: la lista ESPN della
    partita (sc["inattivi"], letta da 90 minuti prima del via), solo per chi è segnato inattivo, «secondo ESPN, non
    confermato»; ESPN non fa mai diventare ATTIVO nessuno. Confronto sul nome completo, mai sul solo cognome.
    Gli inattivi che non erano nel rapporto si aggiungono solo se producono (quota > 0): gli altri sono riserve di
    giornata. Le liste lunghe IR/PUP non cambiano: non giocano comunque.
    Errore corretto: fino al 30/11 la lista ESPN si leggeva da 2 ore e mezza prima e chi non era ancora segnato
    passava per «gioca» (TB-CAR: Dennis, inattivo, dato in campo in Charlie Quote e nel bot)."""
    import inattivi_ufficiali as IU
    lista = sc.get("inattivi") or {}
    uff = sc.get("inattiviUfficiali") or {}
    for lato, chiave in (("casa", "assenzeCasa"), ("ospite", "assenzeOspite")):
        ufficiale = (uff.get(lato) or {}).get("nomi") or []
        if ufficiale:
            fonte = "ufficiale"
            elenco = [(nome, ruolo) for ruolo, nome in ufficiale]
        else:
            r = lista.get(lato) or {}
            fonte = "espn"
            elenco = []
            for _cognome, pid in r.get("inattivi") or []:
                nome, ruolo = info_espn(pid)
                if nome:                    # senza nome completo non si confronta (niente cognome da solo)
                    elenco.append((nome, ruolo))
        if not elenco:
            continue
        completo = fonte == "ufficiale" and len(elenco) >= IU.ELENCO_COMPLETO
        inatt = {IU.chiave_nome(n): ruolo for n, ruolo in elenco}
        da_immagine = fonte == "ufficiale" and (uff.get(lato) or {}).get("fonte") == "immagine"
        etichetta = ("Inattivo (elenco ufficiale della squadra" + (", letto da immagine)" if da_immagine else ")")
                     if fonte == "ufficiale" else "Inattivo secondo ESPN (non confermato)")
        a = sc.get(chiave) or {"n": 0, "nuovi": 0, "impatto": 0.0, "rango": None, "giocatori": [], "altri": 0}
        visti = set()
        for x in a.get("giocatori") or []:
            n = IU.chiave_nome(x.get("nome"))
            visti.add(n)
            st = str(x.get("stato", "")).upper()
            if st in ("INATTIVO", "ATTIVO"):           # già corretto in un giro precedente
                continue
            if n in inatt and st not in ("INJURED RESERVE", "IR"):
                if st not in ("O", "OUT", "D", "DOUBTFUL", "S", "SUSPENSION"):
                    a["impatto"] = round((a.get("impatto") or 0) + (x.get("peso") or 0), 1)
                x.update(stato="INATTIVO", statoIt=etichetta)
            elif completo and n not in inatt and st in IN_DUBBIO:
                if st in ("O", "OUT", "D", "DOUBTFUL"):
                    a["impatto"] = round(max(0.0, (a.get("impatto") or 0) - (x.get("peso") or 0)), 1)
                x.update(stato="ATTIVO", statoIt="Gioca (non è tra gli inattivi ufficiali)", nuovo=False)
        sigla = sc[lato]
        for n0, ruolo in elenco:
            n = IU.chiave_nome(n0)
            q = (quote_nome or {}).get((sigla, C.norm(n0)), 0.0)
            if n in visti or q <= 0:
                continue
            nota = ("Inattivo (elenco ufficiale, non era nel rapporto)" if fonte == "ufficiale"
                    else "Inattivo secondo ESPN (non confermato, non era nel rapporto)")
            a.setdefault("giocatori", []).append({"nome": n0, "stato": "INATTIVO", "statoIt": nota,
                "ruolo": ruolo, "nuovo": True, "valutazione": None,
                "peso": round(q * 10, 1), "data": (lista.get("ora") or "")[:10]})
            a["impatto"] = round((a.get("impatto") or 0) + q * 10, 1)
            a["n"] = (a.get("n") or 0) + 1
        a["giocatori"].sort(key=lambda g: (g.get("stato") == "ATTIVO", -(g.get("peso") or 0)))
        a["listaDelGiorno"] = (uff.get(lato) or {}).get("ora") or lista.get("ora")
        a["fonteInattivi"] = fonte
        a["daImmagine"] = da_immagine
        a["elencoCompleto"] = completo
        sc[chiave] = a


_RIGHE_NFL: dict = {}


def righe_giocatori_nfl(stagione: int) -> list:
    """Statistiche settimanali nflverse della stagione, scaricate una volta per esecuzione."""
    if stagione not in _RIGHE_NFL:
        url = f"https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_{stagione}.csv"
        _RIGHE_NFL[stagione] = list(csv.DictReader(io.StringIO(C._get(url, 120))))
    return _RIGHE_NFL[stagione]


_PRESSIONI: dict = {}


def pressioni_nfl(stagione: int) -> dict:
    """Pressioni per difensore e partita da Pro Football Reference via nflverse (advstats_week_def, gratis):
    {(stagione, settimana, squadra, nome normalizzato): pressioni}. Arrivano circa una settimana dopo."""
    if stagione not in _PRESSIONI:
        url = f"https://github.com/nflverse/nflverse-data/releases/download/pfr_advstats/advstats_week_def_{stagione}.csv"
        out = {}
        for r in csv.DictReader(io.StringIO(C._get(url, 120))):
            try:
                out[(str(r["season"]), str(int(float(r["week"]))), r["team"],
                     DC._norm(r.get("pfr_player_name")))] = float(r.get("def_pressures") or 0)
            except (ValueError, KeyError):
                continue
        _PRESSIONI[stagione] = out
    return _PRESSIONI[stagione]


_ESPN_GSIS: dict = {}


def espn_a_gsis() -> dict:
    """{id ESPN: gsis} dai giocatori nflverse (players.csv), per collegare le prop ESPN ai giocatori di Charlie.
    Scaricato una volta per esecuzione."""
    if not _ESPN_GSIS:
        url = "https://github.com/nflverse/nflverse-data/releases/download/players/players.csv"
        for r in csv.DictReader(io.StringIO(C._get(url, 120))):
            e, g = (r.get("espn_id") or "").strip(), (r.get("gsis_id") or "").strip()
            if e and e != "NA":
                e = e.split(".")[0]
                _ESPN_INFO[e] = ((r.get("display_name") or "").strip(), (r.get("position") or "").strip())
                if g and g != "NA":
                    _ESPN_GSIS[e] = g
    return _ESPN_GSIS


_ESPN_INFO: dict = {}
_GSIS_INFO: dict = {}


def touchdown_nfl(schede: list, stagione: int) -> int:
    """Quote dei giocatori nei touchdown della squadra (td_charlie), dalla raccolta fatta sul play-by-play della
    stagione e dall'archivio della stagione scorsa. Ruolo e nome da players.csv nflverse."""
    if not _GSIS_INFO:
        url = "https://github.com/nflverse/nflverse-data/releases/download/players/players.csv"
        for r in csv.DictReader(io.StringIO(C._get(url, 120))):
            g = (r.get("gsis_id") or "").strip()
            if g and g != "NA":
                _GSIS_INFO[g] = ((r.get("display_name") or "").strip(), (r.get("position") or "").strip())
    corrente = TD_RACCOLTA.righe()
    if not corrente:
        return 0
    ultima = {}
    for g, t, p, *_ in corrente:              # squadra della partita più recente (i ceduti passano alla nuova)
        w = TD_RACCOLTA.sett.get(g, 0)
        if p not in ultima or w >= ultima[p][0]:
            ultima[p] = (w, t)
    return TD.calcola(schede, corrente, TD.archivio_scorsa(stagione - 1),
                      {p: v[1] for p, v in _GSIS_INFO.items()}, {p: v[0] for p, v in _GSIS_INFO.items()},
                      {p: t for p, (_w, t) in ultima.items()})


def info_espn(pid: str) -> tuple:
    """(nome completo, ruolo) dall'id ESPN, da players.csv nflverse; ("", "") se non c'è."""
    if not _ESPN_INFO:
        try:
            espn_a_gsis()
        except Exception as e:     # noqa: BLE001
            print(f"NFL: players.csv non letto ({e}): inattivi riconosciuti solo dal cognome")
    return _ESPN_INFO.get(str(pid), ("", ""))


GIOCATORI_PER_SQUADRA = 12


def giocatori_prop(lega: str, stagione: int, squadre: set) -> dict:
    """Charlie, modalità Giocatori: chi si può scegliere per ogni squadra (QB, corridori, ricevitori), con l'id
    che serve al bot per controllare il risultato (gsis nflverse per l'NFL, id ESPN per il college).
    {squadra: [{n: nome, id, r: ruolo, g: partite}]}, i più coinvolti per primi."""
    uso = defaultdict(lambda: {"n": "", "r": "", "g": 0, "u": 0.0, "sq": ""})
    if lega == "nfl":
        for r in righe_giocatori_nfl(stagione):
            if r.get("season_type") != "REG" or r.get("position") not in ("QB", "RB", "FB", "WR", "TE"):
                continue
            x = uso[r["player_id"]]
            w = int(float(r.get("week") or 0))
            if w >= x.get("w", -1):   # squadra della partita più recente (i ceduti passano alla nuova squadra)
                x["sq"], x["w"] = r["team"], w
            x["n"], x["r"] = r.get("player_display_name") or "", r.get("position") or ""
            x["g"] += 1
            x["u"] += sum(RP._f(r.get(k)) or 0 for k in ("attempts", "carries", "targets"))
    else:
        f = RADICE / "data" / f"college_tabellini_{stagione}.json"
        if not f.exists():
            return {}
        for p in json.loads(f.read_text(encoding="utf-8")).values():
            et = p.get("etichette") or {}
            for sq, cats in (p.get("squadre") or {}).items():
                if sq not in squadre:
                    continue
                per = defaultdict(lambda: [0.0, 0.0, 0.0, ""])
                for cat, i, chi in (("passing", 0, "QB"), ("rushing", 1, "RB"), ("receiving", 2, "WR")):
                    lab = {"passing": "C/ATT", "rushing": "CAR", "receiving": "REC"}[cat]
                    if lab not in (et.get(cat) or []):
                        continue
                    j = et[cat].index(lab)
                    for riga in cats.get(cat) or []:
                        try:
                            v = float(str(riga[2 + j]).split("/")[-1])
                        except (ValueError, IndexError):
                            continue
                        pid = riga[0] or riga[1]
                        per[pid][i] += v
                        per[pid][3] = riga[1]
                for pid, (lanci, corse, ric, nome) in per.items():
                    x = uso[pid]
                    x["n"], x["sq"] = nome, sq
                    x["g"] += 1
                    x["u"] += lanci + corse + ric
                    x.setdefault("ruoli", [0.0, 0.0, 0.0])
                    x["ruoli"] = [a + b for a, b in zip(x["ruoli"], (lanci, corse, ric))]
        for x in uso.values():
            if "ruoli" in x:
                # QB chi lancia almeno 5 volte a partita, anche se corre di più (attacchi a opzione: Navy, Army,
                # Air Force, Rice); gli altri dal tipo di gioco più frequente
                x["r"] = "QB" if x["ruoli"][0] >= 5 * x["g"] else \
                    ("QB", "RB", "WR")[max(range(3), key=lambda k: x["ruoli"][k])]
    out = defaultdict(list)
    for pid, x in uso.items():
        if x["sq"] in squadre and x["g"] >= 2 and x["u"] > 0:
            out[x["sq"]].append((x["u"] / x["g"], {"n": x["n"], "id": pid, "r": x["r"], "g": x["g"]}))
    return {sq: [d for _, d in sorted(v, key=lambda t: -t[0])[:GIOCATORI_PER_SQUADRA]] for sq, v in out.items()}


def dati_charlie(lega: str) -> dict | None:
    """Tabelle di Charlie (data/charlie_tabelle.json, Protocolli 7-9) per il campionato, e il nome del bot per il
    bottone «Registra» (secret CHARLIE_BOT). Senza tabelle Charlie non si mostra."""
    f = RADICE / "data" / "charlie_tabelle.json"
    if not f.exists():
        return None
    t = json.loads(f.read_text(encoding="utf-8"))
    camp = LEGHE[lega]
    return {"versione": t.get("versione"), "fonte": t.get("fonte"),
            "partite": (t.get("partite") or {}).get(camp), "assenze": (t.get("assenze") or {}).get(camp),
            "prop": (t.get("prop") or {}).get(camp), "indiziProp": (t.get("indiziProp") or {}).get(camp) or {},
            "difesa": (t.get("difesa") or {}).get(camp),
            "margineBet365Prop": t.get("margineBet365Prop"),
            "bot": (os.environ.get("CHARLIE_BOT") or "").strip().lstrip("@") or None}


def quote_produzione_nfl(stagione: int) -> dict:
    """{gsis: (quota delle yard di squadra, ruolo)} dalla stagione nflverse: pesa l'assenza di un giocatore NFL.
    QB: quota dei lanci della squadra; gli altri: quota delle yard da corsa e ricezione."""
    righe = righe_giocatori_nfl(stagione)
    tot = defaultdict(lambda: [0.0, 0.0])
    gio = defaultdict(lambda: [0.0, 0.0, "", "", -1])
    for r in righe:
        if r.get("season_type") != "REG":
            continue
        att, yds = (RP._f(r.get("attempts")) or 0), (RP._f(r.get("rushing_yards")) or 0) + (RP._f(r.get("receiving_yards")) or 0)
        tot[r["team"]][0] += att
        tot[r["team"]][1] += max(yds, 0)
        x = gio[r["player_id"]]
        w = int(float(r.get("week") or 0))
        if w > (x[4] if len(x) > 4 else -1):          # ceduto: conta solo con la squadra di adesso
            if len(x) > 4 and x[3] != r["team"]:
                x[0], x[1] = 0.0, 0.0
            x[2], x[3] = r.get("position") or "", r["team"]
            x[4:] = [w]
        if r["team"] == x[3]:
            x[0] += att
            x[1] += max(yds, 0)
    out, per_nome = {}, {}
    nomi = {r["player_id"]: r.get("player_display_name") or "" for r in righe}
    for pid, (att, yds, pos, team, *_) in gio.items():
        t = tot[team]
        q = (att / t[0]) if pos == "QB" and t[0] else (yds / t[1] if t[1] else 0.0)
        out[pid] = (round(q, 3), pos)
        per_nome[(team, C.norm(nomi.get(pid, "")))] = round(q, 3)
    out["__per_nome__"] = per_nome
    return out


def arricchisci(campionato: str, lega: str, schede: list, forza: dict, stagione: int, settimana: int) -> None:
    """Aggiunge forza delle squadre, assenze e meteo alle schede e rifà il giudizio. Ogni pezzo può mancare."""
    for sc in schede:
        sc["forzaCasa"], sc["forzaOspite"] = forza.get(sc["casa"]), forza.get(sc["ospite"])
    aggiorna_contesto(campionato, lega, schede, stagione, settimana)


def aggiorna_contesto(campionato: str, lega: str, schede: list, stagione: int, settimana: int) -> None:
    """Assenze e meteo: si rifanno anche da soli (scripts/aggiorna_contesto.py) senza ricalcolare tutta la sezione."""
    ora = datetime.now(timezone.utc)
    # gentilezza verso le fonti: ogni ora solo le partite delle prossime 48 ore, ogni 6 ore tutta la settimana
    finestra = timedelta(days=8) if ora.hour % 6 == 0 or os.environ.get("CONTESTO_TUTTO") else timedelta(hours=48)
    vicine = [sc for sc in schede if sc.get("inizioUtc")
              and timedelta(hours=-4) < datetime.fromisoformat(sc["inizioUtc"]) - ora < finestra]
    squadre = {x for sc in vicine for x in (sc["casa"], sc["ospite"])}
    if lega == "college":
        inf = C.infortuni_college(squadre)
        stadi = C.stadi_college()          # dal file: nessuna chiamata
    else:
        # il rapporto infortuni NFL è per settimana: ogni partita prende quello della sua settimana
        per_sett, quote = {}, {}
        try:
            quote = quote_produzione_nfl(stagione)
        except Exception as e:     # noqa: BLE001
            print(f"NFL: produzione dei giocatori non letta ({e}): assenze senza peso")
        espn = None
        try:
            espn = C.infortuni_nfl_espn(quote.get("__per_nome__", {}))
            print(f"Infortuni NFL: rapporto ESPN corrente, {len(espn)} squadre")
        except Exception as e:     # noqa: BLE001
            print(f"Infortuni NFL: ESPN non letto ({e}): uso nflverse, che può essere in ritardo di una settimana")
        for w in {int(sc.get("settimana") or settimana) for sc in vicine}:
            per_sett[w] = espn if espn is not None else C.infortuni_nfl(stagione, w, quote)
        inf = {}
        stadi = C.STADI_NFL
    for sc in vicine:
        fonte = inf if lega == "college" else per_sett.get(int(sc.get("settimana") or settimana), {})
        sc["assenzeCasa"], sc["assenzeOspite"] = _assenze_brevi(fonte.get(sc["casa"])), _assenze_brevi(fonte.get(sc["ospite"]))
        s = stadi.get(sc["casa"])
        if (sc.get("partita") or {}).get("neutro"):
            sc["meteo"] = None          # campo neutro: lo stadio non è quello di casa, il meteo sarebbe di un'altra città
        elif s and s[2]:
            sc["meteo"] = {"coperto": True}
        elif s:
            sc["meteo"] = C.meteo(s[0], s[1], datetime.fromisoformat(sc["inizioUtc"]), campionato)
        sc["contestoAggiornato"] = ora.isoformat(timespec="minutes")
        sc["giudizio"] = giudizio(campionato, sc)
    try:
        n_linee = MK.linee(campionato, schede)
        print(f"{campionato}: linee del mercato americano (ESPN) per {n_linee} partite su {len(schede)}.")
    except Exception as e:     # noqa: BLE001 - Charlie usa la linea precedente o quella inserita a mano
        print(f"{campionato}: linee ESPN non lette ({e}): restano quelle del giro precedente.")
    if lega == "nfl":
        try:
            n_in = MK.inattivi(campionato, schede)
            try:
                import inattivi_ufficiali as IU
                n_uff = IU.ufficiali(schede, lambda pid: info_espn(pid)[0])
                if n_in:
                    print(f"NFL: elenchi ufficiali degli inattivi letti dai siti delle squadre: {n_uff}.")
            except Exception as e:     # noqa: BLE001 - resta ESPN come riserva non confermata
                print(f"NFL: elenchi ufficiali degli inattivi non letti ({e}): resta ESPN, non confermato.")
            for sc in schede:
                if sc.get("inattivi") or sc.get("inattiviUfficiali"):
                    applica_inattivi(sc, quote.get("__per_nome__", {}))
                    sc["giudizio"] = giudizio(campionato, sc)
            if n_in:
                print(f"NFL: lista del giorno (inattivi) letta per {n_in} partite.")
        except Exception as e:     # noqa: BLE001 - restano le assenze del rapporto infortuni
            print(f"NFL: lista degli inattivi non letta ({e}): restano le assenze del rapporto infortuni.")
        try:
            n_sost = DU.sostituti_nfl(vicine, DU.snap_nfl(stagione))
            print(f"NFL: duelli, sostituti degli assenti dagli snap per {n_sost} partite.")
        except Exception as e:     # noqa: BLE001 - i duelli escono senza la riga dei sostituti
            print(f"NFL: sostituti degli assenti non calcolati ({e}): duelli senza sostituti.")
    try:
        traduci = espn_a_gsis() if lega == "nfl" else None
        n_prop = MK.prop_usa(campionato, vicine, traduci)
        print(f"{campionato}: linee americane delle prop (ESPN) per {n_prop} partite su {len(vicine)}.")
    except Exception as e:     # noqa: BLE001 - Charlie usa le linee del giro precedente o quelle inserite a mano
        print(f"{campionato}: prop ESPN non lette ({e}): restano quelle del giro precedente.")
    if lega == "nfl":
        try:
            tab = json.loads((RADICE / "data" / "charlie_tabelle.json").read_text(encoding="utf-8"))
            try:
                press = pressioni_nfl(stagione)
            except Exception as e:     # noqa: BLE001 - senza pressioni il calcolo resta quello di prima
                print(f"NFL: pressioni PFR non lette ({e}): difensori senza pressioni")
                press = {}
            n_dif = DC.calcola(schede, righe_giocatori_nfl(stagione), tab, press)
            print(f"NFL: Charlie, difensori (sack, intercetti, placcaggi) per {n_dif} partite.")
        except Exception as e:     # noqa: BLE001 - la sezione Difesa resta quella del giro precedente
            print(f"NFL: difensori di Charlie non calcolati ({e}): resta il calcolo precedente.")
    n_ass = sum(1 for sc in vicine for k in ("assenzeCasa", "assenzeOspite") if sc.get(k))
    print(f"{campionato}: contesto aggiornato per {len(vicine)} partite (assenze per {n_ass} squadre, "
          f"meteo {sum(1 for sc in vicine if sc.get('meteo'))}).")


def main() -> int:
    lega = (sys.argv[1] if len(sys.argv) > 1 else "").lower()
    if lega not in LEGHE:
        print("Uso: python scripts/fetch_duelli.py nfl|college")
        return 1
    campionato = LEGHE[lega]
    uscita = RADICE / "docs" / f"duelli_{lega}.dat"
    password = os.environ.get("DUELLI_PASSWORD", "")
    if not password:
        print("DUELLI_PASSWORD non impostata nei secret: non scrivo nulla, perché il repository è pubblico "
              "e la sezione privata non deve finire in chiaro.")
        return 0
    if len(password) < 8:
        print("DUELLI_PASSWORD troppo corta (meno di 8 caratteri): non scrivo nulla. Usa una password più lunga.")
        return 1

    pubblico = leggi_json(RADICE / "docs" / f"data_{lega}.json")
    privato = leggi_json(RADICE / "data" / f"privato_{lega}.json")
    if not privato:
        print(f"Manca il file privato del campionato (lo scrive fetch_{lega}.py): lascio com'è la sezione pubblicata.")
        return 1
    prossima, giornata = privato.get("prossima") or {}, pubblico.get("giornata") or {}
    gruppi = []   # partite senza risultato: resto della giornata in corso, poi il turno successivo
    for blocco, giocatori in ((giornata, privato.get("duelliGiornata")), (prossima, prossima.get("duelli"))):
        resto = [p for p in blocco.get("partite") or [] if p.get("pc") is None]
        if resto and blocco.get("settimana") is not None:
            per_partita = {(d["casa"], d["ospite"]): d for d in giocatori or []}
            gruppi.append((int(blocco["settimana"]), resto, per_partita))
    stagione = prossima.get("stagione") or giornata.get("stagione")
    if not gruppi or not stagione:
        print(f"{campionato}: nessuna partita da giocare, la sezione resta com'è.")
        return 0

    global DU_RACCOLTA
    DU_RACCOLTA = DU.Raccolta(lega)
    with tempfile.TemporaryDirectory() as cartella:
        try:
            azioni, punti = azioni_stagione(lega, int(stagione), cartella)
            agg = RP.aggrega(azioni)
        except Exception as e:     # noqa: BLE001 - fonte giù: si tiene la versione pubblicata
            print(f"{campionato}: play-by-play {stagione} non scaricato ({e}): lascio com'è la sezione pubblicata.")
            return 1
    loghi, indici = pubblico.get("loghi") or {}, privato.get("indici") or {}
    try:
        neutri = campi_neutri(lega, int(stagione))
        print(f"{campionato}: {len(neutri)} partite in campo neutro nella stagione (lì niente fattore campo).")
    except Exception as e:     # noqa: BLE001 - senza l'elenco si applica il campo a tutte, e lo si dice
        neutri = set()
        print(f"{campionato}: elenco dei campi neutri non letto ({e}): fattore campo applicato a tutte le partite.")
    prima_divisione = {k[2] for k in agg} | {k[3] for k in agg}
    schede, saltate = [], []
    nomi_gioc = {}
    if lega == "nfl":
        try:
            nomi_gioc = {r["player_id"]: r.get("player_display_name") or "" for r in righe_giocatori_nfl(int(stagione))}
        except Exception as e:     # noqa: BLE001 - restano i nomi brevi del play-by-play
            print(f"NFL: nomi completi dei giocatori non letti ({e}): nei duelli i nomi brevi del play-by-play.")
    for w, resto, per_partita in gruppi:
        st = RP.stato(agg, w)
        try:
            st_du = DU_RACCOLTA.stato(w)
            zone_du = DU_RACCOLTA.zone(w) if lega == "nfl" else None
        except Exception as e:     # noqa: BLE001 - i duelli sono un di più: la scheda esce lo stesso
            print(f"{campionato}: duelli della settimana {w} non calcolati ({type(e).__name__}: {e}).")
            st_du, zone_du = None, None
        norma = norma_punti(punti, w)
        norma_m = norma_corretta(punti, w, prima_divisione) if RP.TARATURA_PUNTI[campionato]["norma_margine"] else None
        for g in resto:
            g = {**g, "neutro": (g.get("casa"), g.get("ospite")) in neutri}
            sc = scheda(campionato, g, per_partita.get((g["casa"], g["ospite"])), st, loghi, indici, norma, norma_m)
            if sc:
                sc["settimana"] = w
                if st_du is not None:
                    try:
                        sc["duelli"] = DU.partita(DU_RACCOLTA, st, st_du, zone_du, g["casa"], g["ospite"], nomi_gioc,
                                                  RP.AREE)
                    except Exception as e:     # noqa: BLE001
                        print(f"{campionato}: duelli di {g.get('ospite')} @ {g.get('casa')} non calcolati ({e}).")
                schede.append(sc)
            else:
                saltate.append(f"{g.get('ospite')} @ {g.get('casa')}")
    os.environ["CONTESTO_TUTTO"] = "1"          # il calcolo completo prende tutta la settimana
    try:
        arricchisci(campionato, lega, schede, C.forza_squadre(azioni), int(stagione),
                    max(w for w, _r, _p in gruppi))
    except Exception as e:     # noqa: BLE001 - il contesto non deve mai fermare la sezione
        print(f"{campionato}: contesto (assenze, meteo, forza) non calcolato ({e}): schede senza contesto.")
    if lega == "nfl":
        try:
            n_ngs = DU.arricchisci_nfl(schede, int(stagione))
            print(f"NFL: duelli, Next Gen Stats e copertura per {n_ngs} partite.")
        except Exception as e:     # noqa: BLE001 - i duelli escono senza questi numeri
            print(f"NFL: Next Gen Stats e copertura non aggiunte ai duelli ({e}).")
        try:
            n_td = touchdown_nfl(schede, int(stagione))
            print(f"NFL: Charlie, touchdown dei giocatori per {n_td} partite.")
        except Exception as e:     # noqa: BLE001 - il touchdown è un di più: la sezione esce lo stesso
            print(f"NFL: touchdown dei giocatori non calcolati ({type(e).__name__}: {e}): voce assente in Charlie.")
        try:
            segna_fuori_playoff(schede)
        except Exception as e:     # noqa: BLE001 - l'indizio è un di più: la sezione esce lo stesso
            print(f"NFL: squadre già fuori dai playoff non calcolate ({e}): indizio assente.")
    if lega == "college":
        try:
            segna_titolari_bowl(schede, int(stagione))
        except Exception as e:     # noqa: BLE001 - l'indizio è un di più: la sezione esce lo stesso
            print(f"College: titolari per le rinunce ai bowl non calcolati ({e}): indizio assente.")
    if saltate:
        print(f"{campionato}: {len(saltate)} partite senza dati di reparto (meno di {RP.MIN_PARTITE} partite giocate "
              f"o squadra fuori FBS), es. {', '.join(saltate[:5])}")
    if not schede:
        print(f"{campionato}: nessuna scheda calcolata: lascio com'è il file pubblicato.")
        return 1
    schede.sort(key=lambda g: (g["data"], g["ora"] or "99", g["ospite"]))
    contenuto = {"aggiornato": datetime.now(timezone.utc).isoformat(timespec="seconds"), "versione": VERSIONE,
                 "campionato": campionato,
                 "fonti": "nflverse (CC BY 4.0)" if lega == "nfl" else "cfbfastR / sportsdataverse",
                 "partite": schede, "indici": indici or None, "giovani": prossima.get("giovani"), "loghi": loghi}
    try:
        contenuto["charlie"] = dati_charlie(lega)
        contenuto["giocatoriProp"] = giocatori_prop(lega, int(stagione), {x for sc in schede for x in (sc["casa"], sc["ospite"])})
        print(f"{campionato}: Charlie, giocatori per le prop di {len(contenuto['giocatoriProp'])} squadre.")
    except Exception as e:     # noqa: BLE001 - Charlie è un di più: la sezione esce lo stesso
        print(f"{campionato}: dati di Charlie non preparati ({e}): la scheda Charlie resterà vuota.")
    testo = json.dumps(contenuto, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    pacchetto = cifra(testo, password)
    if decifra(pacchetto, password) != testo:
        print("Verifica della cifratura fallita: non scrivo il file.")
        return 1
    tmp = uscita.with_suffix(".tmp")
    tmp.write_text(json.dumps(pacchetto, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, uscita)          # mai un file a metà
    n_v = sum(len(g["vantaggi"]) for g in schede)
    print(f"{campionato}: scritto {uscita.name}, {len(schede)} partite, {n_v} vantaggi, {len(testo)} byte cifrati.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
