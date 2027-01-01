"""Draft 2027: simulazione dell'ordine di scelta (01/01/2027), per l'attività programmata del mercoledì.

Uso: python3 scripts/draft_sim.py   → JSON: per ogni squadra probabilità di scegliere 1ª, tra le prime 3, 5 e 10, e la scelta
mediana perdendo o vincendo tutte le partite rimaste. Ordine: squadre fuori dai playoff per bilancio, poi forza del
calendario (più facile = prima). La squadra è quella che PRODUCE la scelta: le scelte cedute vanno lette da NFL.com.
"""
import collections
import csv
import io
import json
import os
import random
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nfl_playoff as P  # noqa: E402

GIRI = 20000


def leggi(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "purestats"}), timeout=90).read().decode("utf-8")


def main():
    partite = leggi("https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv")
    squadre = leggi("https://github.com/nflverse/nflverse-data/releases/download/teams/teams_colors_logos.csv")
    x = P._prepara(partite, squadre)
    if not x:
        sys.exit("Stagione regolare finita: l'ordine delle prime 18 scelte è definitivo, leggilo da NFL.com")
    avv = collections.defaultdict(list)
    for r in csv.DictReader(io.StringIO(partite)):
        if r["season"] == str(x["stagione"]) and r["game_type"] == "REG":
            avv[r["home_team"]].append(r["away_team"])
            avv[r["away_team"]].append(r["home_team"])
    rnd, pos, cond, po = random.Random(7), collections.defaultdict(collections.Counter), {}, collections.Counter()
    resta = collections.Counter(s for g in x["future"] for s in (g["casa"], g["ospite"]))
    for _ in range(GIRI):
        v, h, vinte = {t: x["base"].get(t, 0.0) for t in x["squadre"]}, dict(x["h2h0"]), collections.Counter()
        for g, pc in zip(x["future"], x["pcasa"]):
            w, l = (g["casa"], g["ospite"]) if rnd.random() < pc else (g["ospite"], g["casa"])
            v[w] += 1
            h[(w, l)] = h.get((w, l), 0) + 1
            vinte[w] += 1
        dentro = set()
        for ss in x["per_conf"].values():
            dentro |= P._playoff(v, h, ss, x["division"], x["posti_wc"], rnd)
        sos = {t: sum(v[o] for o in avv[t]) for t in x["squadre"]}
        for k, t in enumerate(sorted((t for t in x["squadre"] if t not in dentro), key=lambda t: (v[t], sos[t], rnd.random())), 1):
            pos[t][k] += 1
            cond.setdefault((t, vinte[t]), []).append(k)
        po.update(dentro)
    med = lambda a: sorted(a)[len(a) // 2] if a else None
    out = {t: {"bilancioVittorie": x["base"].get(t, 0.0), "restano": resta[t], **{f"prime{k}": round(sum(c for p, c in pos[t].items() if p <= k) / GIRI, 4) for k in (1, 3, 5, 10)},
               "playoff": round(po[t] / GIRI, 4), "sePerdeTutte": med(cond.get((t, 0))), "seVinceTutte": med(cond.get((t, resta[t])))}
           for t in sorted(x["squadre"], key=lambda t: -sum(c / p for p, c in pos[t].items())) if po[t] < GIRI}
    print(json.dumps({"stagione": x["stagione"], "prossimaWeek": x["W"], "giri": GIRI, "squadre": out}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
