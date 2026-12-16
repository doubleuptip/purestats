"""
Accadde oggi (12/12/2026, scelta di Valerio): la partita NFL più memorabile giocata in una data dal 1999, con
protagonisti, numeri e azione decisiva. Prima i risultati contavano solo i punti segnati: uscivano partite di dicembre
a caso con tanti punti e nessun motivo per ricordarle.

Scelta, in due passi (fonti nflverse, CC-BY 4.0, gratis):
  1. dal calendario, per ogni partita della data: turno di playoff, supplementari (poco), scarto (finale punto a punto),
     punti come spareggio; restano le prime CANDIDATE;
  2. per le candidate si legge il play-by-play della stagione e il tabellino dei giocatori della settimana:
     rimonta della squadra che vince, sorpasso decisivo negli ultimi 2 minuti o ai supplementari, prestazioni da
     record (400+ yard lanciate, 200+ di corsa o ricevute). Vince il punteggio più alto, con una penalità se il
     motivo è lo stesso del giorno prima (rimonta, supplementari, finale, record).
Ogni data si calcola una volta: se home_nfl.json ha già la voce con la stessa VERSIONE non si riscarica niente.
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import shutil
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nfl_indici import PBP_URL, GIOCATORI_URL                    # noqa: E402
import nfl_racconto                                              # noqa: E402

VERSIONE = 3
CANDIDATE = 6
RIPETIZIONE = 45                       # quanto perde una partita con lo stesso motivo del giorno prima
OGGI_SIGLA = {"SD": "LAC", "OAK": "LV", "STL": "LA"}
PESO_TURNO = {"SB": 400, "CON": 300, "DIV": 200, "WC": 150}
NOME_TURNO = {"SB": "Super Bowl", "CON": "finale di conference", "DIV": "turno di division", "WC": "wild card"}
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
        "novembre", "dicembre"]


def num(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def n_it(x) -> str:
    return f"{x:.1f}".replace(".", ",").replace(",0", "") if isinstance(x, float) else str(x)


def sec(t: str) -> int:
    try:
        m, s = (t or "0:0").split(":")
        return int(m) * 60 + int(s)
    except ValueError:
        return 0


def tempo(t: str) -> str:
    """«00:04» → «0:04», «12:30» resta."""
    m, _, ss = (t or "").partition(":")
    return f"{int(m)}:{ss}" if m.isdigit() else t


def quando_finale(f: dict) -> str:
    if f["quarto"] >= 5:
        return "ai supplementari"
    s = f.get("secondi", 999)
    return f"a {s} second{'o' if s == 1 else 'i'} dalla fine" if s < 60 else f"a {f['tempo']} dalla fine"


def base(r: dict) -> float:
    m = abs(num(r["result"]))
    tot = num(r["home_score"]) + num(r["away_score"])
    return (PESO_TURNO.get(r["game_type"], 0) + 20 * (r.get("overtime") == "1") + 40 * (m <= 3) + 15 * (m <= 7)
            + 0.3 * tot)


class Stagioni:
    """Play-by-play e tabellini per stagione: scaricati su disco una volta per giro e letti riga per riga
    (in memoria resta solo la partita che serve: una stagione intera occupa troppo)."""
    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="accadde_"))

    def _file(self, url: str, nome: str) -> Path | None:
        p = self.dir / nome
        if not p.exists():
            for i in range(3):
                try:
                    print(f"  GET {url}")
                    with urlopen(Request(url, headers={"User-Agent": "PureStats (purestats.it)"}), timeout=300) as r, open(p, "wb") as f:
                        shutil.copyfileobj(r, f)
                    break
                except (HTTPError, URLError, TimeoutError) as e:
                    print(f"    {e} — tentativo {i + 1}")
                    p.unlink(missing_ok=True)
            else:
                return None
        return p

    def _righe(self, p: Path):
        with open(p, "rb") as f:
            gz = f.read(2) == b"\x1f\x8b"
        apri = gzip.open if gz else open
        with apri(p, "rt", encoding="utf-8", newline="") as f:
            yield from csv.DictReader(f)

    def partita(self, stagione: int, gid: str) -> list[dict]:
        p = self._file(PBP_URL.format(s=stagione), f"pbp_{stagione}.csv.gz")
        return [x for x in self._righe(p) if x["game_id"] == gid] if p else []

    def giocatori(self, stagione: int, settimana: int, squadre: tuple) -> list[dict]:
        p = self._file(GIOCATORI_URL.format(s=stagione), f"giocatori_{stagione}.csv")
        if not p:
            return []
        return [x for x in self._righe(p) if str(x.get("week")) == str(settimana) and x.get("team") in squadre
                and x.get("season_type", "REG") in ("REG", "POST")]

    def chiudi(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def riga_qb(x) -> str:
    s = f"{int(num(x['completions']))}/{int(num(x['attempts']))}, {int(num(x['passing_yards']))} yard"
    td, it = int(num(x["passing_tds"])), int(num(x["passing_interceptions"]))
    return s + (f", {td} TD" if td else "") + (f", {it} intercett{'o' if it == 1 else 'i'}" if it else "")


def cognome(n: str) -> str:
    """«K.Cousins» → «Cousins», «A.St. Brown» → «St. Brown»."""
    return (n or "").split(".", 1)[-1].strip()


def marcature(pbp: list[dict], casa: str) -> list[dict]:
    """Tutte le marcature in ordine, con il punteggio dopo (trasformazione compresa), per il carosello social."""
    out, pc, po = [], 0, 0
    for x in pbp:
        if x["total_home_score"] == "" or x["total_away_score"] == "":
            continue
        c, o = int(num(x["total_home_score"])), int(num(x["total_away_score"]))
        if (c, o) == (pc, po):
            continue
        sq, punti = ("c", c - pc) if c > pc else ("o", o - po)
        pc, po = c, o
        conv = x.get("extra_point_attempt") == "1" or x.get("two_point_attempt") == "1"
        if conv and out and out[-1]["squadra"] == sq:
            out[-1].update(pc=c, po=o)
            if punti == 2:
                out[-1]["come"] += " più due punti"
            continue
        yd = int(num(x.get("yards_gained")))
        if x.get("touchdown") == "1":
            tipo, chi = "td", cognome(x.get("td_player_name"))
            if x.get("return_touchdown") == "1":
                come = ("Intercetto riportato in touchdown" if x.get("interception") == "1" else
                        "Punt bloccato e riportato in touchdown" if x.get("punt_blocked") == "1" else
                        "Punt riportato in touchdown" if x.get("play_type") == "punt" else
                        "Kickoff riportato in touchdown" if x.get("play_type") == "kickoff" else "Pallone recuperato e portato in touchdown")
            elif x.get("pass_touchdown") == "1":
                come = f"Passaggio da {yd} yard"
            elif x.get("rush_touchdown") == "1":
                come = f"Corsa da {yd} yard"
            else:
                come = "Pallone recuperato in touchdown"
        elif x.get("field_goal_result") == "made":
            tipo, chi, come = "fg", cognome(x.get("kicker_player_name")), f"Field goal da {int(num(x.get('kick_distance')))} yard"
        elif x.get("safety") == "1":
            tipo, chi, come = "safety", "Safety", "Due punti alla difesa"
        else:
            tipo, chi, come = "altro", "", "Punti"
        if not chi:
            return []                         # una marcatura non riconosciuta: meglio nessuna lista che una sbagliata
        out.append({"q": int(num(x["qtr"])), "sec": sec(x["time"]), "squadra": sq, "tipo": tipo, "chi": chi, "come": come, "pc": c, "po": o})
    return out


def punto_piu_basso(pbp: list[dict], casa: str, vince: str) -> dict | None:
    """Il momento con meno probabilità di vittoria per chi poi ha vinto (modello nflverse senza linee: home_wp)."""
    best = None
    for x in pbp:
        if x.get("home_wp") in ("", None, "NA") or x["total_home_score"] == "" or int(num(x["qtr"])) > 4:
            continue
        if x.get("play_type") not in ("pass", "run", "punt", "field_goal", "kickoff"):
            continue
        p = num(x["home_wp"]) if vince == casa else 1 - num(x["home_wp"])
        if best is None or p < best[0]:
            best = (p, x)
    if not best:
        return None
    x = best[1]
    # punteggio prima dell'azione: quello dopo può contare punti segnati nell'azione stessa
    c, o = x.get("posteam_score"), x.get("defteam_score")
    if c in ("", None, "NA") or o in ("", None, "NA"):
        return None
    pos, dif = int(num(c)), int(num(o))
    v, p_ = (pos, dif) if x["posteam"] == vince else (dif, pos)
    return {"p": round(best[0], 5), "quarto": int(num(x["qtr"])), "tempo": tempo(x["time"]), "vince": v, "perde": p_}


def prestazione(G: list[dict], vince: str | None) -> dict | None:
    """La prestazione individuale più forte della partita: numero del protagonista e domanda del quiz."""
    cand = []
    for x in G:
        n = lambda k: int(num(x.get(k)))
        a = {"nome": x["player_display_name"], "squadra": x["team"]}
        peso = 1.05 if x["team"] == vince else 1
        if n("attempts") >= 10:
            cand.append((n("passing_yards") / 300 * peso, {**a, "stat": "lancio", "valore": n("passing_yards"), "dettagli": [
                [f"{n('completions')}/{n('attempts')}", "Passaggi completati"], [str(n("passing_tds")), "Touchdown"],
                [str(n("passing_interceptions")), "Intercetto" if n("passing_interceptions") == 1 else "Intercetti"]]}))
        for k, st, occ, et in (("rushing", "corsa", "carries", "Corse"), ("receiving", "ricezione", "receptions", "Prese")):
            if n(occ):
                cand.append((n(f"{k}_yards") / 115 * peso, {**a, "stat": st, "valore": n(f"{k}_yards"), "dettagli": [
                    [str(n(occ)), et], [n_it(round(n(f"{k}_yards") / n(occ), 1)), "Yard di media"], [str(n(f"{k}_tds")), "Touchdown"]]}))
        sk = num(x.get("def_sacks"))
        if sk >= 2 and sk == int(sk):
            cand.append((sk / 2.6 * peso, {**a, "stat": "sack", "valore": int(sk), "dettagli": [
                [str(n("def_tackles_solo") + n("def_tackles_with_assist")), "Placcaggi"], [str(n("def_qb_hits")), "Colpi al quarterback"],
                [str(n("def_fumbles_forced")), "Fumble forzati"]]}))
    return max(cand, key=lambda c: c[0])[1] if cand else None


def arricchisci(r: dict, S: Stagioni, nomi: dict) -> dict:
    stg, sett, gid = int(r["season"]), int(r["week"]), r["game_id"]
    casa, osp = r["home_team"], r["away_team"]
    pc, po = int(num(r["home_score"])), int(num(r["away_score"]))
    vince = casa if pc > po else osp if po > pc else None
    pbp = S.partita(stg, gid)
    # le squadre trasferite nel play-by-play e nei tabellini hanno la sigla di oggi (LAC, LV, LA), nel calendario quella di allora
    allora = {OGGI_SIGLA[s]: s for s in (casa, osp) if s in OGGI_SIGLA}
    for x in pbp:
        x["posteam"] = allora.get(x["posteam"], x["posteam"])
    out = {"rimonta": 0, "finale": None, "decisiva": None, "numeri": {}, "protagonisti": [], "record": [],
           "prestazioni": [], "marcature": [], "basso": None, "prestazione": None}
    if pbp and vince:
        out["marcature"] = marcature(pbp, casa)
        if out["marcature"] and (out["marcature"][-1]["pc"], out["marcature"][-1]["po"]) != (pc, po):
            out["marcature"] = []
        out["basso"] = punto_piu_basso(pbp, casa, vince)
        # rimonta: il massimo svantaggio recuperato da chi vince
        peggio = 0
        for x in pbp:
            if x["total_home_score"] == "" or x["total_away_score"] == "":
                continue
            d = num(x["total_home_score"]) - num(x["total_away_score"])
            peggio = max(peggio, -d if vince == casa else d)
        out["rimonta"] = int(peggio)
        # sorpasso decisivo: l'ultima volta che chi vince passa in vantaggio senza più perderlo
        prima, sorpasso, ultimo_td = 0.0, None, None
        for x in pbp:
            if x.get("touchdown") == "1":
                ultimo_td = x
            if x["total_home_score"] == "" or x["total_away_score"] == "":
                continue
            d = num(x["total_home_score"]) - num(x["total_away_score"])
            d = d if vince == casa else -d
            if prima <= 0 < d:
                sorpasso = (x, ultimo_td)
            prima = d
        if sorpasso:
            sp, td = sorpasso
            q = int(num(sp["qtr"]))
            resto = sec(sp["time"])
            if q >= 5 or (q == 4 and resto <= 120):
                testo, _, _ = nfl_racconto.traduci(sp["desc"])
                # il sorpasso arriva con la trasformazione: si racconta anche il touchdown che la precede
                conv = sp.get("extra_point_attempt") == "1" or sp.get("two_point_attempt") == "1"
                if conv and td is not None and td is not sp and td.get("game_id") == sp.get("game_id"):
                    t_td, _, _ = nfl_racconto.traduci(td["desc"])
                    testo = f"{t_td.rstrip('.')}; poi {testo[:1].lower() + testo[1:]}"
                out["finale"] = {"quarto": q, "tempo": tempo(sp["time"]), "secondi": resto, "testo": testo}
        # azione decisiva: quella che sposta di più la probabilità di vittoria verso chi vince
        mig, best, best_testo = 0.0, None, ""
        for x in pbp:
            desc = x["desc"] or ""
            if any(k in desc for k in ("No Play", "Timeout", "kneels", "END QUARTER", "END GAME")):
                continue
            if x.get("extra_point_attempt") == "1" or x.get("two_point_attempt") == "1":
                continue                      # le trasformazioni si raccontano col touchdown, nel sorpasso
            dw = num(x.get("vegas_home_wpa"), None)
            if dw is None:
                dw = num(x.get("wpa"), None)
                if dw is not None and x.get("posteam") != casa:
                    dw = -dw
            if dw is None:
                continue
            dw = dw if vince == casa else -dw
            if dw > mig:
                testo, _, ok = nfl_racconto.traduci(desc)
                if ok:                        # solo azioni che sappiamo raccontare in italiano
                    mig, best, best_testo = dw, x, testo
        if best is not None:
            out["decisiva"] = {"quarto": int(num(best["qtr"])), "tempo": tempo(best["time"]), "testo": best_testo,
                               "peso": round(mig * 100)}
        for sq, lato in ((osp, "ospite"), (casa, "casa")):
            az = [x for x in pbp if x["posteam"] == sq and x["play_type"] in ("pass", "run") and "No Play" not in (x["desc"] or "")]
            out["numeri"][lato] = {"yard": int(sum(num(x["yards_gained"]) for x in az)),
                                   "yardLancio": int(sum(num(x["passing_yards"]) for x in az if x["play_type"] == "pass")),
                                   "yardCorsa": int(sum(num(x["rushing_yards"]) for x in az if x["play_type"] == "run")),
                                   "primiDown": sum(1 for x in pbp if x["posteam"] == sq and x["first_down"] == "1"),
                                   "pallePerse": sum(1 for x in pbp if x["posteam"] == sq and (x["interception"] == "1" or x["fumble_lost"] == "1"))}
    G = S.giocatori(stg, sett, (casa, osp, *allora))
    for x in G:
        x["team"] = allora.get(x["team"], x["team"])
    for x in G:            # prestazioni forti ma sotto la soglia del record: altri motivi per ricordarla
        n = x["player_display_name"]
        if 350 <= num(x["passing_yards"]) < 400:
            out["prestazioni"].append(f"{n}: {int(num(x['passing_yards']))} yard lanciate")
        if 130 <= num(x["rushing_yards"]) < 200:
            out["prestazioni"].append(f"{n}: {int(num(x['rushing_yards']))} yard di corsa")
        if 130 <= num(x["receiving_yards"]) < 200:
            out["prestazioni"].append(f"{n}: {int(num(x['receiving_yards']))} yard ricevute")
        if num(x.get("def_sacks")) >= 3:
            out["prestazioni"].append(f"{n}: {n_it(num(x['def_sacks']))} sack")
        if num(x.get("def_interceptions")) >= 2:
            out["prestazioni"].append(f"{n}: {int(num(x['def_interceptions']))} intercetti")
    if G:
        out["prestazione"] = prestazione(G, vince)
        presi = set()
        for sq in ([vince] if vince else []) + [s for s in (osp, casa) if s != vince]:
            q = [x for x in G if x["team"] == sq and num(x["attempts"]) >= 10]
            if q:
                q = max(q, key=lambda x: num(x["attempts"]))
                presi.add(q["player_id"])
                out["protagonisti"].append({"nome": q["player_display_name"], "squadra": sq, "ruolo": "QB", "riga": riga_qb(q)})
                if num(q["passing_yards"]) >= 400:
                    out["record"].append(f"{q['player_display_name']}: {int(num(q['passing_yards']))} yard lanciate")
        c = [x for x in G if x["player_id"] not in presi and num(x["rushing_yards"]) >= 40]
        if c:
            c = max(c, key=lambda x: num(x["rushing_yards"]))
            presi.add(c["player_id"])
            td = int(num(c["rushing_tds"]))
            out["protagonisti"].append({"nome": c["player_display_name"], "squadra": c["team"], "ruolo": "Corse",
                                        "riga": f"{int(num(c['carries']))} corse, {int(num(c['rushing_yards']))} yard" + (f", {td} TD" if td else "")})
            if num(c["rushing_yards"]) >= 200:
                out["record"].append(f"{c['player_display_name']}: {int(num(c['rushing_yards']))} yard di corsa")
        rr = [x for x in G if x["player_id"] not in presi and num(x["receiving_yards"]) >= 50]
        if rr:
            rr = max(rr, key=lambda x: num(x["receiving_yards"]))
            presi.add(rr["player_id"])
            td = int(num(rr["receiving_tds"]))
            out["protagonisti"].append({"nome": rr["player_display_name"], "squadra": rr["team"], "ruolo": "Ricezioni",
                                        "riga": f"{int(num(rr['receptions']))} prese, {int(num(rr['receiving_yards']))} yard" + (f", {td} TD" if td else "")})
            if num(rr["receiving_yards"]) >= 200:
                out["record"].append(f"{rr['player_display_name']}: {int(num(rr['receiving_yards']))} yard ricevute")
        dd = [x for x in G if x["player_id"] not in presi and (num(x.get("def_sacks")) >= 2 or num(x.get("def_interceptions")) >= 1)]
        if dd:
            d = max(dd, key=lambda x: num(x.get("def_sacks")) * 3 + num(x.get("def_interceptions")) * 4)
            pz = []
            if num(d.get("def_sacks")):
                pz.append(f"{n_it(num(d['def_sacks']))} sack")
            if num(d.get("def_interceptions")):
                i = int(num(d["def_interceptions"]))
                pz.append(f"{i} intercett{'o' if i == 1 else 'i'}")
            out["protagonisti"].append({"nome": d["player_display_name"], "squadra": d["team"], "ruolo": "Difesa", "riga": ", ".join(pz)})
    return out


def punteggio(r: dict, x: dict) -> float:
    """16/12/2026 (Valerio): i supplementari pesavano 100 punti in tutto e uscivano ogni giorno. Ora 20; il sorpasso nei
    tempi regolamentari ne vale 40, una prestazione da record 50, la rimonta 4 a punto."""
    tardi = bool(x["finale"]) and x["finale"]["quarto"] == 4
    return base(r) + (4 * x["rimonta"] if x["rimonta"] >= 10 else 0) + 40 * tardi + 50 * bool(x["record"])


def motivo(tipo: str, supplementari: bool, x: dict) -> str:
    """Il motivo principale per cui si ricorda: serve ad alternare i giorni."""
    if tipo in PESO_TURNO:
        return "playoff"
    if x.get("rimonta", 0) >= 14:
        return "rimonta"
    if x.get("record"):
        return "record"
    if supplementari:
        return "supplementari"
    return "finale" if x.get("finale") else "altro"


def perche(r: dict, x: dict, nomi: dict) -> list[str]:
    vince = r["home_team"] if num(r["result"]) > 0 else r["away_team"]
    nv = nomi.get(vince, vince)
    out = []
    if r["game_type"] in NOME_TURNO:
        out.append(NOME_TURNO[r["game_type"]].capitalize())
    if x["rimonta"] >= 10:
        out.append(f"I {nv} rimontano {x['rimonta']} punti di svantaggio")
    if r.get("overtime") == "1":
        f = x.get("finale")
        out.append("Decisa ai supplementari" + (f" · {f['testo'].replace(': ', ', ', 1)}" if f and len(f["testo"]) <= 60 else ""))
    elif x["finale"]:
        out.append(f"Sorpasso decisivo {quando_finale(x['finale'])}")
    elif abs(num(r["result"])) <= 3:
        out.append(f"Finisce con {int(abs(num(r['result'])))} punt{'o' if abs(num(r['result'])) == 1 else 'i'} di scarto")
    out += x["record"] + x.get("prestazioni", [])
    if not out:
        out.append(f"{int(num(r['home_score']) + num(r['away_score']))} punti in tutto")
    return out


def calcola(righe: list[dict], oggi: dt.date, nomi: dict, vecchio: dict, giorni: int = 4) -> dict:
    per_giorno = {}
    for r in righe:
        if r.get("result") in ("", None, "NA") or not r.get("gameday"):
            continue
        per_giorno.setdefault(r["gameday"][5:], []).append(r)
    S, out, ieri = Stagioni(), {}, None
    for k in range(giorni):
        g = oggi + dt.timedelta(days=k)
        chiave = g.strftime("%m-%d")
        prima = vecchio.get(chiave) or {}
        if prima.get("versione") == VERSIONE and prima.get("perGiorno") == g.isoformat():
            out[chiave] = prima
            ieri = prima.get("motivo")
            continue
        cand = [r for r in per_giorno.get(chiave, []) if int(r["gameday"][:4]) < g.year]
        if not cand:
            continue
        migliori = sorted(cand, key=base, reverse=True)[:CANDIDATE]
        valutate = [(r, arricchisci(r, S, nomi)) for r in migliori]
        mot = lambda v: motivo(v[0]["game_type"], v[0].get("overtime") == "1", v[1])
        r, x = max(valutate, key=lambda v: punteggio(*v) - RIPETIZIONE * (mot(v) == ieri))
        ieri = mot((r, x))
        anno = int(r["gameday"][:4])
        out[chiave] = {"versione": VERSIONE, "perGiorno": g.isoformat(), "data": r["gameday"], "anni": g.year - anno,
                       "stagione": int(r["season"]), "settimana": int(r["week"]), "tipo": r["game_type"],
                       "casa": r["home_team"], "ospite": r["away_team"], "nomeCasa": nomi.get(r["home_team"]),
                       "nomeOspite": nomi.get(r["away_team"]), "pc": int(num(r["home_score"])), "po": int(num(r["away_score"])),
                       "supplementari": r.get("overtime") == "1", "qbCasa": r.get("home_qb_name") or None,
                       "qbOspite": r.get("away_qb_name") or None, "allenatoreCasa": r.get("home_coach") or None,
                       "allenatoreOspite": r.get("away_coach") or None, "stadio": r.get("stadium") or None,
                       "motivo": ieri, "perche": perche(r, x, nomi), "note": perche(r, x, nomi)[:2], **x}
        print(f"  accadde {chiave}: {r['away_team']} {r['away_score']} @ {r['home_team']} {r['home_score']} ({r['season']}) — "
              f"{'; '.join(out[chiave]['perche'])}")
    S.chiudi()
    return out
