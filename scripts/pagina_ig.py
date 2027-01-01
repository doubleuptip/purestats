#!/usr/bin/env python3
"""Pagina «Dal nostro Instagram» (19/12/2026, Valerio): docs/ig.html, il link della bio di @purestats1.

Su Instagram i link nelle didascalie non si possono toccare: chi vede un post apre la bio, trova la griglia con le
stesse copertine e tocca quella che ha visto per andare al contenuto. La lancia social.yml dopo social.py:

  python3 scripts/pagina_ig.py ramo

Legge ramo/coda.json (i post preparati da social.py), tiene gli ultimi MASSIMO, salva una miniatura della prima slide
in docs/ig/ (le immagini del ramo social spariscono dopo 7 giorni) e l'elenco in docs/ig/elenco.json. Il collegamento
di ogni post è l'indirizzo purestats.it scritto nella sua didascalia; senza indirizzo, la Home.
Solo libreria standard (ffmpeg per le miniature). Se qualcosa manca la pagina resta com'era.
"""
import json
import os
import re
import subprocess
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RADICE, "scripts"))
import pagine_statiche as P  # noqa: E402

DOCS = os.path.join(RADICE, "docs")
CARTELLA = os.path.join(DOCS, "ig")
ELENCO = os.path.join(CARTELLA, "elenco.json")
MASSIMO = 24
ETICHETTE = {"anteprima": ("Anteprima", "Leggi l'anteprima"), "cronaca": ("Cronaca", "Leggi la cronaca"),
             "speciale": ("Speciale", "Leggi lo speciale"), "leggenda": ("Leggende", "Leggi il racconto"),
             "guida": ("Guida TV", "Tutte le partite in TV"), "accadde": ("Accadde oggi", "Vai al sito"),
             "risultati": ("Risultati", "Tutti i risultati"), "corsa": ("Corsa ai playoff", "Classifiche e partite"),
             "tabellone": ("Playoff", "Classifiche e partite"), "draft": ("Draft 2027", "Vai al sito"),
             "carta": ("2187", "Vedi la carta"), "reel": ("2187", "Vedi la carta")}
STILE = """<style>.ig-top{padding:20px 0 6px}.ig-top h1{font:800 32px/1.05 "Barlow Condensed",sans-serif;margin:0 0 6px}
.ig-top p{color:var(--tenue);font-size:15px;margin:0 0 14px}.ig-fissi{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px}
.ig-fissi a{font:600 14px Inter,sans-serif;padding:10px 14px;border-radius:10px;background:color-mix(in srgb,var(--tenue) 16%,transparent);color:var(--testo);text-decoration:none}
.ig-fissi a.pieno{background:#C8102E;color:#fff}.ig-g{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}
@media(min-width:760px){.ig-g{grid-template-columns:repeat(3,1fr)}}
.ig-c{display:block;background:var(--carta);border:1px solid var(--bordo);border-radius:12px;overflow:hidden;text-decoration:none;color:var(--testo)}
.ig-c img{display:block;width:100%;height:auto;aspect-ratio:4/5;object-fit:cover}.ig-t{display:block;padding:10px 11px 12px}
.ig-t small{display:block;font:700 11px Inter,sans-serif;text-transform:uppercase;letter-spacing:.6px;color:#EF4444}
.ig-t b{font:600 14px/1.3 Inter,sans-serif;margin:3px 0 7px;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.ig-t i{font:700 13px Inter,sans-serif;font-style:normal;color:#EF4444}</style>"""


def nome_file(chiave):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", chiave).strip("_")[:90] + ".jpg"


def miniatura(sorgente, dest):
    import social
    if not social.assicura_ffmpeg():
        return False
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", sorgente, "-vf", "scale=360:-2:flags=lanczos",
                        "-q:v", "5", dest], capture_output=True, timeout=60)
    return r.returncode == 0 and os.path.exists(dest)


def main(ramo):
    try:
        coda = json.load(open(os.path.join(ramo, "coda.json"), encoding="utf-8"))["voci"]
    except (OSError, ValueError, KeyError) as x:
        print(f"Pagina Instagram: coda non leggibile ({x}), resta com'era")
        return
    os.makedirs(CARTELLA, exist_ok=True)
    try:
        elenco = json.load(open(ELENCO, encoding="utf-8"))
    except (OSError, ValueError):
        elenco = []
    noti = {x["chiave"] for x in elenco}
    for v in coda:
        if v["chiave"] in noti or not v.get("immagini"):
            continue
        img = nome_file(v["chiave"])
        if not miniatura(os.path.join(ramo, v["immagini"][0]), os.path.join(CARTELLA, img)):
            print(f"{v['chiave']}: miniatura non riuscita, salto")
            continue
        url = re.findall(r"https://purestats\.it[^\s)]*", v.get("didascalia") or "")
        elenco.append({"chiave": v["chiave"], "tipo": v["tipo"], "titolo": v["titolo"], "creato": v["creato"],
                       "immagine": img, "url": url[-1] if url else "https://purestats.it/"})
    elenco = sorted(elenco, key=lambda x: x["creato"], reverse=True)[:MASSIMO]
    tenute = {x["immagine"] for x in elenco}
    for f in os.listdir(CARTELLA):
        if f.endswith(".jpg") and f not in tenute:
            os.remove(os.path.join(CARTELLA, f))
    schede = ""
    for x in elenco:
        eti, azione = ETICHETTE.get(x["tipo"], ("PureStats", "Apri"))
        u = x["url"].replace("https://purestats.it/", "") or "./"
        schede += (f'<a class="ig-c" href="{P.e(u)}"><img src="ig/{P.e(x["immagine"])}" alt="" loading="lazy" width="360" '
                   f'height="450"><span class="ig-t"><small>{eti}</small><b>{P.e(x["titolo"])}</b><i>{azione} →</i></span></a>')
    corpo = STILE + f"""<div class="ig-top"><p class="occhiello">Dal nostro Instagram</p><h1>Tocca il post che hai visto</h1>
<p>Ogni post di @purestats1 porta al contenuto completo sul sito.</p></div>
<div class="ig-fissi"><a class="pieno" href="./">Apri PureStats</a><a href="bowl-assenze.html">Chi non gioca i bowl</a><a href="charlie.html">I video di Charlie</a></div>
<div class="ig-g">{schede}</div>"""
    testo = P.pagina(P.base_sito(), "ig.html", "Dal nostro Instagram",
                     "Gli ultimi post di PureStats su Instagram, con il collegamento al contenuto completo.", corpo, tipo_og="website")
    P.controlla_nuova(testo, "ig.html")
    json.dump(elenco, open(ELENCO + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(ELENCO + ".tmp", ELENCO)
    with open(os.path.join(DOCS, "ig.html.tmp"), "w", encoding="utf-8") as f:
        f.write(testo)
    os.replace(os.path.join(DOCS, "ig.html.tmp"), os.path.join(DOCS, "ig.html"))
    print(f"Pagina Instagram: {len(elenco)} post")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ramo")
