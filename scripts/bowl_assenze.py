#!/usr/bin/env python3
"""Pagina «Chi non gioca i bowl» (17/12/2026, Valerio): l'elenco delle assenze CONFERMATE, aggiornato ogni giorno.

  python3 scripts/bowl_assenze.py elenco              bowl ancora da giocare, con i nomi già in lista
  python3 scripts/bowl_assenze.py aggiorna [novita]   applica le novità e mette la data di oggi; senza file cambia solo la
                                                      data (controllo fatto, niente di nuovo)

novita = file JSON {"aggiungi": [{"squadra","nome","ruolo","motivo","dettaglio","conferma","fonte"}],
                    "togli": [{"squadra","nome"}]}
motivo: inf (infortunio), draft, portal (cambia università), altro (è fuori, motivo non detto: in pagina «Non gioca»).
Dati in data/bowl_assenze.json; la pagina docs/bowl-assenze.html la scrive pagine_statiche.py. La fonte resta nel file.
Solo libreria standard. Se un controllo fallisce non cambia nessun file.
"""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RADICE = Path(__file__).resolve().parent.parent
DATI = RADICE / "data" / "bowl_assenze.json"
SPECIALE = RADICE / "docs" / "articoli" / "2026_bowl_speciale.json"
COLLEGE = RADICE / "docs" / "data_college.json"
MOTIVI = {"inf": "Infortunio", "draft": "Draft NFL", "portal": "Cambio università", "altro": "Non gioca"}
CAMPI = ("nome", "ruolo", "motivo", "dettaglio", "conferma", "fonte")


def leggi(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def scrivi(p, d):
    Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def bowl():
    """I bowl fuori dai playoff in ordine di data, col nome breve del calendario dello speciale."""
    nomi = {(q["ospite"], q["casa"]): q["bowl"] for g in leggi(SPECIALE).get("calendario") or [] for q in g["partite"]}
    gare = [p for p in leggi(COLLEGE)["ultimePartite"]
            if p.get("tipo") == "postseason" and str(p["stagione"]) == "2026" and "Playoff" not in (p.get("evento") or "")]
    for p in gare:
        p["nomeBowl"] = nomi.get((p["ospite"], p["casa"])) or p.get("evento") or "Bowl"
        p["giocato"] = p.get("pc") is not None
    return sorted(gare, key=lambda p: (p["dataIt"], p.get("oraIt") or "99"))


def elenco():
    squadre = leggi(DATI)["squadre"]
    for p in bowl():
        if p["giocato"]:
            continue
        print(f"{p['dataIt']} {p.get('oraIt') or ''}  {p['nomeBowl']}: {p['ospite']} - {p['casa']}")
        for s in (p["ospite"], p["casa"]):
            print(f"    {s}: " + (", ".join(f"{x['nome']} ({x['motivo']})" for x in squadre.get(s, [])) or "nessuno"))


def aggiorna(novita):
    d, sq = leggi(DATI), {s for p in bowl() for s in (p["ospite"], p["casa"])}
    squadre, errori = d["squadre"], []
    for x in novita.get("togli") or []:
        prima = squadre.get(x["squadra"], [])
        dopo = [y for y in prima if y["nome"].lower() != x["nome"].lower()]
        if len(dopo) == len(prima):
            errori.append(f"da togliere ma non in lista: {x['nome']} ({x['squadra']})")
        squadre[x["squadra"]] = dopo
    for x in novita.get("aggiungi") or []:
        chi = f"{x.get('nome')} ({x.get('squadra')})"
        if x.get("squadra") not in sq:
            errori.append(f"{chi}: squadra non tra quelle dei bowl (nomi come in «elenco»)")
        if x.get("motivo") not in MOTIVI:
            errori.append(f"{chi}: motivo non valido, usa {', '.join(MOTIVI)}")
        if not all(x.get(k) for k in ("nome", "ruolo", "conferma")) or not str(x.get("fonte")).startswith("https://"):
            errori.append(f"{chi}: servono nome, ruolo, conferma (chi l'ha detto) e fonte https://")
        if errori:
            continue
        voce = {k: x.get(k) or "" for k in CAMPI}
        lista = squadre.setdefault(x["squadra"], [])
        i = next((i for i, y in enumerate(lista) if y["nome"].lower() == voce["nome"].lower()), None)
        if i is None:
            lista.append(voce)
        else:
            lista[i] = voce
    if errori:
        raise SystemExit("Fermato, nessun file cambiato:\n- " + "\n- ".join(errori))
    d["squadre"] = {s: v for s, v in squadre.items() if v}
    ora = datetime.now(ZoneInfo("Europe/Rome")).isoformat(timespec="minutes")
    d["aggiornato"] = ora
    quante = sum(len(v) for v in d["squadre"].values())
    sp = leggi(SPECIALE)
    sp["aggiornato"], sp["assenze"] = ora, {"pagina": "bowl-assenze.html", "quante": quante}
    scrivi(DATI, d)
    scrivi(SPECIALE, sp)
    sys.path.insert(0, str(RADICE / "scripts"))
    import articoli
    articoli.aggiorna_indice()
    print(f"Assenze confermate: {quante} in {len(d['squadre'])} squadre. Lista e speciale aggiornati al {ora}.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["elenco"]:
        elenco()
    elif sys.argv[1:2] == ["aggiorna"]:
        aggiorna(leggi(sys.argv[2]) if len(sys.argv) > 2 else {})
    else:
        raise SystemExit(__doc__)
