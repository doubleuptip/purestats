"""Pagine statiche per Google (22/11/2026).

Il sito è una pagina unica: articoli e racconti si aprono con indirizzi #articolo=… e #leggenda=…,
che Google non indicizza come pagine separate. Questo script scrive, dagli stessi file pubblici:

  docs/a/<id>.html     una pagina per ogni articolo (docs/articoli/<id>.json)
  docs/l/<id>.html     una pagina per ogni racconto (docs/leggende/racconti.json)
  docs/sitemap.xml     elenco delle pagine da indicizzare
  docs/robots.txt      con l'indirizzo della sitemap (vale solo alla radice del dominio)
  docs/404.html        pagina «non trovata»
  docs/archivio.html   tutti gli articoli e i racconti, dal più recente (25/11/2026)
  docs/chi-siamo.html  chi fa il sito, fonti, come sono fatti gli articoli (25/11/2026)
  docs/charlie.html    Charlie Ardenzi, il conduttore virtuale dei reel (29/11/2026, da docs/charlie/charlie.json)
  docs/nfl/...         pagine NFL (25/11/2026, solo NFL: il college dopo il passaggio a CollegeFootballData):
                       week/<stagione>-<N>.html, squadre/<sigla>.html, classifica.html, calendario.html

Le pagine NFL leggono solo file pubblici già in docs/ (data_nfl.json, home_nfl.json, tv_italia.json, stemmi.json,
indici di articoli e racconti): nessuna fonte nuova, nessuna chiamata. Ogni pagina nuova ha dateModified, e la data
(anche il lastmod della sitemap) cambia SOLO se il contenuto è cambiato rispetto al file già scritto: i giri ripetuti
non cambiano nulla. Si rifanno nel workflow NFL (update-nfl.yml) e in pagine-statiche.yml.

L'indirizzo di base viene da docs/CNAME (dominio proprio) o, se manca, da quello di GitHub Pages:
aggiungendo il CNAME le pagine si aggiornano da sole al giro successivo.

Legge SOLO file già pubblici (articoli e racconti): niente dati della parte privata. Un controllo si
ferma se nel testo compaiono parole della parte privata (Charlie Quote, Matchup, spread...). Dal 29/11/2026 «Charlie»
da solo è permesso: è Charlie Ardenzi, il conduttore virtuale pubblico; restano vietati i nomi dello strumento privato
(«Charlie Quote», charlie_bot, td_charlie, difesa_charlie...).
Scrive tutto in una cartella temporanea e sostituisce i file solo se è andato tutto bene.

Uso: python scripts/pagine_statiche.py
"""
import html
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(RADICE, "docs")
BASE_GITHUB = "https://doubleuptip.github.io/purestats/"
VIETATE = re.compile(r"\b(charlie[\s_]*quote|\w*_?charlie_\w+|td_charlie|difesa_charlie|matchup|spread|bet365|snai|sisal|bookmaker|mercato americano|scommess\w*|over/under|contro la linea)\b", re.I)


def base_sito():
    """Dominio proprio da docs/CNAME, altrimenti l'indirizzo di GitHub Pages (sempre con / finale)."""
    try:
        with open(os.path.join(DOCS, "CNAME"), encoding="utf-8") as f:
            dominio = f.read().strip()
        if dominio:
            return "https://" + dominio.strip("/") + "/"
    except FileNotFoundError:
        pass
    return BASE_GITHUB


def leggi_json(percorso):
    with open(percorso, encoding="utf-8") as f:
        return json.load(f)


def e(testo):
    return html.escape(str(testo or ""), quote=True)


def descrizione(paragrafi, massimo=155):
    testo = " ".join(paragrafi or []).strip()
    if len(testo) <= massimo:
        return testo
    taglio = testo[:massimo].rsplit(" ", 1)[0]
    return taglio.rstrip(",.;:") + "…"


def nomi_squadre():
    """Sigla → nome completo dai dati pubblici del sito (NFL e college)."""
    nomi = {}
    for lega, file in (("nfl", "data_nfl.json"), ("college", "data_college.json")):
        try:
            dati = leggi_json(os.path.join(DOCS, file))
        except (FileNotFoundError, json.JSONDecodeError) as err:
            print(f"Avviso: {file} non leggibile ({err}), uso le sigle al posto dei nomi.")
            continue
        for s in dati.get("squadre") or []:
            if s.get("nome"):
                nomi[(lega, s["nome"])] = s.get("nomeCompleto") or s["nome"]
    return nomi


def credito_foto(c):
    if not c:
        return ""
    if isinstance(c, str):
        return "Foto dello stadio: " + e(c)
    autore, lic = e(c.get("autore")), e(c.get("licenza"))
    if c.get("licenzaUrl"):
        lic = f'<a href="{e(c["licenzaUrl"])}" rel="license noopener">{lic}</a>'
    testo = f"Foto dello stadio: {autore} · {lic}"
    if c.get("pagina"):
        testo += f' · <a href="{e(c["pagina"])}" rel="noopener">Wikimedia Commons</a>'
    return testo


# Tema (22/11/2026, scelta di Valerio): scuro per tutti, bottone per il chiaro, scelta ricordata in localStorage
# «purestats_tema» (stesso codice di index.html, duelli.html, accesso.html e privacy.html).
TEMA_TESTA = '<meta name="theme-color" content="#0B0F1A" id="coloreTema">\n<script>/* Tema (22/11/2026, scelta di Valerio): scuro per tutti; il bottone passa al chiaro e la scelta resta su questo dispositivo (localStorage «purestats_tema», seconda eccezione alla regola). */\n(function(){var t="scuro";try{if(localStorage.getItem("purestats_tema")==="chiaro")t="chiaro"}catch(e){}document.documentElement.dataset.tema=t;if(t==="chiaro")document.getElementById("coloreTema").content="#E9EDF2"})();\nfunction cambiaTema(){var r=document.documentElement,t=r.dataset.tema==="chiaro"?"scuro":"chiaro";r.dataset.tema=t;try{localStorage.setItem("purestats_tema",t)}catch(e){}document.getElementById("coloreTema").content=t==="chiaro"?"#E9EDF2":"#0B0F1A";document.dispatchEvent(new Event("tema"))}</script>\n'
TEMA_BOTTONE = '<button type="button" class="tema-btn" onclick="cambiaTema()" aria-label="Passa dal tema scuro al chiaro e viceversa" title="Tema chiaro / scuro"><svg class="t-sole" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/></svg><svg class="t-luna" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7z"/></svg></button>'


# Testata (25/11/2026, scelta di Valerio: «A» su PC, parte alta di «C» sul telefono). Stessa in duelli.html,
# accesso.html e privacy.html (copiata a mano: se cambia qui, cambiarla anche lì). Barra di 60 px ferma in cima sul PC;
# sul telefono logo, tema e «Apri il sito» con la linea rossa di 3 px sotto (niente barra in basso nelle pagine statiche).
TESTATA_SIMBOLO = '<svg class="t-simbolo" viewBox="84 96 350 272" aria-hidden="true"><g class="lt"><rect x="110" y="285" width="44" height="51" rx="5"/><rect x="174" y="248" width="44" height="88" rx="5"/><rect x="302" y="164" width="44" height="172" rx="5"/><rect x="90" y="344" width="337" height="16" rx="5"/></g><g class="lr"><rect x="238" y="208" width="44" height="128" rx="5"/><rect x="366" y="104" width="44" height="232" rx="5"/><polyline points="95,172 133,172 150,147 170,190 190,116 210,186 228,162 258,162" fill="none" stroke-width="13" stroke-linejoin="round" stroke-linecap="round"/><circle cx="262" cy="163" r="13"/></g></svg>'
TESTATA_STILE = """
:root{--ts-bg:#E9EDF2;--ts-testo:#111827;--ts-muto:#4B5563;--ts-bordo:#CDD4DE;--ts-acc:#B91C1C;--ts-pill:#E5E7EB;--logo-testo:#0B1428;--logo-rosso:#B91C1C}
html:not([data-tema="chiaro"]){--ts-bg:#0B0F1A;--ts-testo:#F5F7FB;--ts-muto:#A3ADC2;--ts-bordo:#232C42;--ts-acc:#EF4444;--ts-pill:#1B2338;--logo-testo:#F5F7FB;--logo-rosso:#EF4444}
header.testata{position:sticky;top:0;z-index:40;max-width:none;margin:0;padding:0;display:block;background:color-mix(in srgb,var(--ts-sfondo,var(--ts-bg)) 94%,transparent);border-bottom:1px solid var(--ts-bordo);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px)}
html body header.testata{max-width:none;margin:0;padding:0}
.testata .t-barra{display:flex;align-items:center;gap:18px;height:60px;max-width:1232px;margin:0 auto;padding:0 16px}
.t-logo{display:flex;align-items:center;gap:8px;flex:none;text-decoration:none;color:var(--logo-testo);font:800 26px/1 "Barlow Condensed",Inter,sans-serif;letter-spacing:.02em}
html[data-tema="chiaro"] .t-logo{font-family:Archivo,Inter,sans-serif;font-size:23px;letter-spacing:0}
.t-logo b{color:var(--logo-rosso);font-weight:inherit}
.t-simbolo{height:30px;width:auto;display:block;flex:none}
.t-simbolo .lt{fill:var(--logo-testo)}.t-simbolo .lr{fill:var(--logo-rosso);stroke:var(--logo-rosso)}.t-simbolo .lr rect,.t-simbolo .lr circle{stroke:none}
.t-sezione{display:flex;align-items:center;height:60px;padding:0 4px;font:600 14px/1 Inter,sans-serif;color:var(--ts-testo);box-shadow:inset 0 -3px 0 var(--ts-acc);white-space:nowrap}
.t-destra{margin-left:auto;display:flex;align-items:center;gap:14px}
.t-apri{color:var(--ts-acc);font:600 14px/1 Inter,sans-serif;text-decoration:none;white-space:nowrap}
.t-apri:hover{text-decoration:underline}
.testata .tema-btn{position:static;color:var(--ts-testo)}
.t-socs{display:flex;gap:6px}.soc-ig{--sc:#E1306C}.soc-fb{--sc:#1877F2}.soc-yt{--sc:#FF0000}.soc-tg{--sc:#27A7E7}
.t-soc{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;color:var(--ts-muto);background:var(--ts-pill);transition:background .15s,color .15s}
.t-soc svg{width:18px;height:18px;display:block}.t-soc:hover,.t-soc:focus-visible{color:#fff;background:var(--sc)}
.testata a:focus-visible,.testata button:focus-visible{outline:2px solid var(--ts-acc);outline-offset:2px}
@media (max-width:899.98px){
header.testata{position:relative;background:var(--ts-sfondo,var(--ts-bg));border-bottom:3px solid var(--ts-acc);-webkit-backdrop-filter:none;backdrop-filter:none}
.testata .t-barra{height:56px;gap:12px}
.t-logo{font-size:23px}html[data-tema="chiaro"] .t-logo{font-size:21px}.t-simbolo{height:26px}
.t-sezione{display:none}
.t-destra{gap:10px}.t-soc{width:30px;height:30px}.t-soc svg{width:16px;height:16px}
}
@media (max-width:520px){.t-apri{display:none}}
"""


# Social (28/11/2026, scelta di Valerio; YouTube dal 05/12/2026): Instagram, Facebook, YouTube e Telegram nella testata, come in index.html (icone
# disegnate da noi, non i loghi ufficiali). Sono collegamenti semplici: nessun codice dei social nella pagina.
SOCIAL = [("ig", "Instagram", "https://www.instagram.com/purestats1/",
           '<rect x="3.5" y="3.5" width="17" height="17" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.2" cy="6.8" r="1" fill="currentColor" stroke="none"/>'),
          ("fb", "Facebook", "https://www.facebook.com/purestats",
           '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><circle cx="12" cy="10" r="2.8"/><path d="M7 17.5c1-2.4 2.8-3.5 5-3.5s4 1.1 5 3.5"/>'),
          ("yt", "YouTube", "https://www.youtube.com/@purestatsit", '<rect x="2.5" y="5.5" width="19" height="13" rx="4"/><path d="M10 9.2v5.6l4.8-2.8z" fill="currentColor" stroke="none"/>'),
          ("tg", "Telegram", "https://t.me/purestats1", '<path d="M21 4 3 11l6.5 2.3L12 20l3-5 6-11z"/><path d="M9.5 13.3 21 4"/>')]
SOCIAL_TESTATA = '<span class="t-socs">' + "".join(
    f'<a class="t-soc soc-{k}" href="{u}" target="_blank" rel="noopener" title="PureStats su {n}" aria-label="PureStats su {n}">'
    f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{d}</svg></a>'
    for k, n, u, d in SOCIAL) + '</span>'


def testata(radice, apri=None, sezione=None, extra="", menu=""):
    """Testata comune: logo (torna alla pagina principale), sezione facoltativa, «Apri il sito →», tema."""
    # 01/12/2026: per le pagine nella cartella principale «radice» è vuota: senza «./» il collegamento ricaricava la
    # pagina stessa (charlie.html, chi-siamo.html) o restava nella pagina (archivio.html#vista=articoli)
    base = radice or "./"
    link = f'<a class="t-apri" href="{base}{e(apri or "")}">Apri il sito →</a>' if apri is not None else ""
    sez = f'<span class="t-sezione" aria-current="page">{e(sezione)}</span>' if sezione else ""
    return (f'<header class="testata"><div class="t-barra"><a class="t-logo" href="{base}" aria-label="PureStats, pagina principale">'
            f'{TESTATA_SIMBOLO}<span>PURE<b>STATS</b></span></a>{sez}{menu}<div class="t-destra">{SOCIAL_TESTATA}{link}{extra}{TEMA_BOTTONE}</div></div></header>')

STILE = """
:root{--fondo:#E9EDF2;--carta:#fff;--testo:#0B1428;--tenue:#5B6476;--acc:#C8102E;--bordo:#D5DBE3}
html:not([data-tema="chiaro"]){--fondo:#0B1428;--carta:#121D35;--testo:#E8ECF3;--tenue:#9AA5B8;--acc:#EF4444;--bordo:#22304F}
*{box-sizing:border-box}
body{margin:0;background:var(--fondo);color:var(--testo);font:17px/1.65 Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header,main,footer{max-width:760px;margin:0 auto;padding:0 16px}
body.largo header,body.largo main,body.largo footer{max-width:900px}
h1,h2,.marchio{font-family:"Barlow Condensed",Inter,sans-serif;letter-spacing:.01em}
html[data-tema="chiaro"] h1,html[data-tema="chiaro"] h2,html[data-tema="chiaro"] .marchio{font-family:Archivo,Inter,sans-serif;letter-spacing:0}
header{display:flex;justify-content:space-between;align-items:center;gap:14px;padding-top:18px;padding-bottom:18px}
.apri{margin-left:auto}
.tema-btn{flex:none;width:34px;height:34px;border-radius:50%;border:1px solid currentColor;background:transparent;color:inherit;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;padding:0;margin:0;opacity:.55;transition:opacity .15s}.tema-btn:hover,.tema-btn:focus-visible{opacity:1}.tema-btn svg{width:17px;height:17px;display:block}html:not([data-tema="chiaro"]) .t-luna,html[data-tema="chiaro"] .t-sole{display:none}
.marchio{font-weight:800;letter-spacing:.06em;color:var(--testo);text-decoration:none;font-size:20px}
.marchio span{color:var(--acc)}
.apri{color:var(--acc);font-weight:600;text-decoration:none;font-size:15px}
article{background:var(--carta);border:1px solid var(--bordo);border-radius:14px;overflow:hidden}
.copertina{height:10px}
.foto{width:100%;max-height:340px;object-fit:cover;display:block}
.corpo{padding:22px 24px 26px}
.occhiello{color:var(--acc);font-size:13px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;margin:0 0 6px}
h1{font-size:30px;line-height:1.2;margin:0 0 10px}
.info{color:var(--tenue);font-size:14px;margin:0 0 18px}
.aggiornamento{border-left:3px solid #EF4444;padding:8px 12px;margin:0 0 16px;font-size:15px}.aggiornamento b{color:#EF4444;font-size:12px;letter-spacing:1px;text-transform:uppercase}
.punteggio{font-size:22px;font-weight:800;margin:0 0 14px}
p{margin:0 0 16px}
.numeri{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:8px 0 20px;padding:0;list-style:none}
.numeri li{border:1px solid var(--bordo);border-radius:10px;padding:10px 12px;font-size:14px;color:var(--tenue)}
.numeri b{display:block;font-size:24px;color:var(--testo)}
.piede{font-size:13px;color:var(--tenue);border-top:1px solid var(--bordo);padding-top:14px;margin-top:8px}
.piede a,.corpo a{color:var(--acc)}
.bottone{display:inline-block;margin:6px 0 18px;padding:10px 16px;border-radius:10px;background:var(--acc);color:#fff!important;text-decoration:none;font-weight:600}
footer{color:var(--tenue);font-size:13px;padding-top:22px;padding-bottom:30px}
footer a{color:var(--tenue)}
h2{font-size:22px;line-height:1.25;margin:26px 0 10px}
.naviga{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:14px;margin:0 0 16px}
.naviga a{color:var(--acc);text-decoration:none;font-weight:600}
.elenco{list-style:none;padding:0;margin:0 0 8px}
.elenco li{border-top:1px solid var(--bordo);padding:10px 0}
.elenco li:first-child{border-top:0}
.elenco a{color:var(--testo);font-weight:600;text-decoration:none}
.elenco a:hover{color:var(--acc)}
.elenco small{display:block;color:var(--tenue);font-size:13px}
.gara{display:grid;grid-template-columns:1fr auto;gap:4px 12px;align-items:center}
.squadre-gara{display:flex;flex-direction:column;gap:4px}
.sq{display:flex;align-items:center;gap:8px;font-weight:600}
.sq a{color:var(--testo);text-decoration:none}
.sq a:hover{color:var(--acc)}
.sq.vince{font-weight:800}
.sq .pt{margin-left:auto;font-variant-numeric:tabular-nums;font-weight:800;min-width:2ch;text-align:right}
.st{display:inline-block;width:26px;height:26px;flex:none}
.st svg{width:100%;height:100%;display:block}
.st.grande{width:72px;height:72px}
.quando{color:var(--tenue);font-size:13px;text-align:right}
.dett{grid-column:1/-1;color:var(--tenue);font-size:13px;display:flex;flex-wrap:wrap;gap:4px 12px;align-items:center}
.dett a{color:var(--acc)}
.bollino{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.04em;padding:2px 7px;border-radius:999px;border:1px solid var(--acc);color:var(--acc)}
.tabella{width:100%;border-collapse:collapse;font-size:15px;font-variant-numeric:tabular-nums;margin:0 0 10px}
.tabella th{font-size:12px;color:var(--tenue);text-align:right;font-weight:600;padding:6px 6px;border-bottom:1px solid var(--bordo)}
.tabella td{text-align:right;padding:8px 6px;border-bottom:1px solid var(--bordo)}
.tabella th:first-child,.tabella td:first-child{text-align:left}
.tabella td:first-child a{color:var(--testo);text-decoration:none;font-weight:600;display:inline-flex;align-items:center;gap:8px}
.tabella td:first-child a:hover{color:var(--acc)}
.scorri{overflow-x:auto}
.testa-squadra{display:flex;align-items:center;gap:16px;margin:0 0 12px}
.testa-squadra h1{margin:0}
.nota{color:var(--tenue);font-size:14px}
@media (max-width:520px){h1{font-size:24px}.corpo{padding:18px 16px 20px}.tabella{font-size:14px}.tabella .facolt{display:none}.gara{grid-template-columns:1fr}.quando{text-align:left;grid-row:2}.st.grande{width:56px;height:56px}}
"""


def radice_di(percorso):
    """Prefisso relativo per tornare alla radice del sito da una pagina («a/x.html» → «../»)."""
    return "../" * percorso.count("/")


def pagina(base, percorso, titolo, desc, corpo, ld=None, immagine=None, tipo_og="article", apri=None,
           fonti=None, largo=False, articolo=None, racconto=None):
    """Pagina completa. «apri» = indirizzo nel sito (relativo alla radice, es. «#vista=partite»);
    «fonti» = riga delle fonti nel piede; largo = colonna più ampia (tabelle)."""
    url = base + percorso
    r = radice_di(percorso)
    img = immagine or base + "brand/anteprima-link-scuro.png"
    ld_txt = ""
    if ld:
        ld_txt = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    piede_fonti = f"<br>{fonti}" if fonti else ""
    modificato = '<br>Pagina aggiornata il @@MODIFICATO_IT@@' if "@@MODIFICATO@@" in json.dumps(ld or {}) else ""
    return f"""<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titolo)} · PureStats</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="{tipo_og}">
<meta property="og:site_name" content="PureStats">
<meta property="og:title" content="{e(titolo)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(img)}">
<meta property="og:locale" content="it_IT">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{r}icona.svg" type="image/svg+xml">
<link href="{r}font/font.css" rel="stylesheet">
{TEMA_TESTA}<style>{STILE}{TESTATA_STILE}{ARTICOLO_STILE if articolo or racconto else ""}{RACCONTO_STILE if racconto else ""}:root{{--ts-sfondo:var(--fondo)}}</style>
{ld_txt}</head>
<body{' class="largo"' if largo else ' class="articolo"' if articolo or racconto else ''}>
{testata(r, apri or "", menu=_menu_sito(r, articolo) if articolo else _menu_sito(r, racconto, "Leggende") if racconto else "")}
<main>
{corpo}
</main>
<footer>PureStats · statistiche NFL e college football · <a href="{r or './'}">pagina principale</a> · <a href="{r}nfl/calendario.html">calendario NFL</a> · <a href="{r}nfl/classifica.html">classifica NFL</a> · <a href="{r}archivio.html">archivio</a> · <a href="{r}chi-siamo.html">chi siamo</a> · <a href="{r}privacy.html">privacy</a>{piede_fonti}{modificato}</footer>
</body>
</html>
"""


def _par_speciale(x):
    """Paragrafo degli articoli speciali: «## » intertitolo, «**Testo.**» in grassetto all'inizio."""
    if x.startswith("## "):
        return f"<h2>{e(x[3:])}</h2>"
    m = re.match(r"^\*\*(.+?)\*\*\s*(.*)$", x)
    return f"<p><b>{e(m.group(1))}</b> {e(m.group(2))}</p>" if m else f"<p>{e(x)}</p>"


# Articolo statico (04/12/2026, scelta di Valerio): stessa impaginazione dell'articolo dentro il sito (copertina con
# stemmi e ora o punteggio, titolo, firma, testo a sinistra e colonna a destra su PC) e il menu del sito in testata al
# posto del bottone «Leggi su PureStats». La pagina resta perché Google e le anteprime dei link leggono solo questa.
ARTICOLO_STILE = """
:root{--fb-text:var(--testo);--fb-muted:var(--tenue);--fb-border:var(--bordo);--fb-acc:var(--acc);--fb-card:var(--carta);--fb-pill:color-mix(in srgb,var(--tenue) 14%,transparent);--f-testo:Inter,system-ui,sans-serif;--f-tit:"Barlow Condensed",Inter,sans-serif}
html[data-tema="chiaro"]{--f-tit:Archivo,Inter,sans-serif}
body.articolo main{max-width:1152px}
.t-menu{display:flex;gap:18px;height:60px;align-items:stretch}
.t-menu a{display:flex;align-items:center;font:600 14px/1 Inter,sans-serif;color:var(--ts-testo);text-decoration:none;white-space:nowrap}
.t-menu a:hover{color:var(--ts-acc)}.t-menu a.on{box-shadow:inset 0 -3px 0 var(--ts-acc)}
@media (max-width:899.98px){.t-menu{position:static;height:auto;gap:4px;overflow-x:auto;padding:8px 16px;max-width:none;border-top:1px solid var(--ts-bordo)}.t-menu a{padding:7px 12px;border-radius:10px;background:var(--ts-pill)}.t-menu a.on{background:var(--ts-acc);color:#fff;box-shadow:none}.t-menu{order:3;width:100%;margin:0 -16px}.testata .t-barra{flex-wrap:wrap;height:auto;min-height:56px}}
article.ar{margin-top:18px;background:none;border:0;border-radius:0;overflow:visible}
.ar-torna{display:inline-block;margin-bottom:12px;font:600 14px var(--f-testo);color:var(--fb-muted);text-decoration:none}
.ar-cop{position:relative;border-radius:16px;overflow:hidden;aspect-ratio:16/9;background:#0B1428 center/cover no-repeat;color:#fff}
.ar-sfuma{position:absolute;inset:0}
.ar-cop:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.05) 40%,rgba(0,0,0,.7) 100%)}
.ar-cop-in{position:absolute;inset:0;z-index:1;display:flex;flex-direction:column;justify-content:space-between;padding:16px 18px}
.ar-cop-alto{display:flex;justify-content:space-between;font:700 12px var(--f-testo);letter-spacing:.08em;text-transform:uppercase}
.ar-cop-alto b{background:rgba(255,255,255,.18);padding:4px 8px;border-radius:6px}
.ar.cfp .ar-cop{box-shadow:inset 0 5px 0 #8B5CF6} .ar.cfp .ar-cop-alto b{background:linear-gradient(90deg,#7C3AED,#A78BFA);color:#fff} .ar.cfp .ar-cop-alto span{color:#C4B5FD}
.ar-cop-mezzo{display:flex;align-items:center;justify-content:center;gap:clamp(14px,5vw,44px)}
.ar-sq{display:flex;flex-direction:column;align-items:center;gap:6px;font:800 clamp(14px,2.6vw,20px) var(--f-tit);text-transform:uppercase;text-align:center}
.ar-sq small{font:600 12px var(--f-testo);opacity:.85}
.ar-sq .st{width:clamp(56px,13vw,104px);height:clamp(56px,13vw,104px);filter:drop-shadow(0 3px 10px rgba(0,0,0,.45))}
.ar-punti{font:800 clamp(40px,10vw,84px)/1 var(--f-tit);display:flex;gap:.25em;align-items:center;text-shadow:0 3px 14px rgba(0,0,0,.5)}
.ar-punti .perde{opacity:.6}.ar-punti i{font-style:normal;opacity:.6;font-size:.6em}
.ar-ora{display:flex;flex-direction:column;align-items:center;text-shadow:0 3px 14px rgba(0,0,0,.5)}
.ar-ora b{font:800 clamp(34px,8vw,64px)/1 var(--f-tit)}.ar-ora small{font:600 12px var(--f-testo);margin-top:6px;text-transform:uppercase;letter-spacing:.05em}
.ar-cop-basso{display:flex;justify-content:space-between;align-items:flex-end;gap:10px;font:600 12px var(--f-testo)}
.ar-cop-basso small{font-weight:400;font-size:10px;opacity:.75;text-align:right;max-width:50%}
.ar-cop-basso small a,.ar-crediti a{color:inherit;text-decoration:underline;text-underline-offset:2px}
.ar-occhiello{margin:18px 0 6px;font:700 13px var(--f-testo);letter-spacing:.06em;text-transform:uppercase;color:var(--fb-acc)}
.ar h1{margin:0 0 10px;font:800 clamp(28px,5vw,40px)/1.08 var(--f-tit)}
.ar-firma{font-size:13px;color:var(--fb-muted);margin-bottom:18px;padding-bottom:14px;border-bottom:1px solid var(--fb-border)}
.ar-agg-firma{color:var(--fb-acc);font-weight:700}
.ar-agg{border-left:3px solid var(--fb-acc);background:var(--fb-pill);padding:10px 14px;border-radius:0 10px 10px 0;margin:0 0 16px;font-size:15px;line-height:1.5}
.ar-agg b{display:block;font:700 12px var(--f-testo);letter-spacing:1px;text-transform:uppercase;color:var(--fb-acc);margin-bottom:4px}
.ar-testo p{font-size:18px;line-height:1.65;margin:0 0 16px}
/* Speciale dei bowl (15/12/2026, Valerio): scritta sulla copertina e calendario completo in alto */
.sp-scritta{display:flex;flex-direction:column;align-items:center;text-align:center;gap:6px;margin:auto 0 0;text-shadow:0 2px 16px rgba(0,0,0,.8)}
.sp-scritta b{font:800 clamp(34px,7vw,76px)/.95 var(--f-tit);text-transform:uppercase;letter-spacing:1px;color:#fff}
.sp-scritta span{font:700 clamp(12px,1.7vw,18px)/1.4 var(--f-testo);color:#E5E7EB}
.sp-cal{grid-column:1/-1;margin:22px 0 8px}
.sp-ass{grid-column:1/-1;display:flex;justify-content:space-between;align-items:center;gap:14px;margin:22px 0 0;padding:16px 18px;border-radius:12px;background:var(--fb-acc);color:#fff!important;text-decoration:none}
.sp-ass b{display:block;font:700 18px/1.25 var(--f-testo)}.sp-ass small{display:block;font:500 14px/1.4 var(--f-testo);margin-top:3px;color:#fff}.sp-ass i{font:700 24px var(--f-testo)}
.sp-cal h2{font:800 26px var(--f-tit);text-transform:uppercase;letter-spacing:1px;color:var(--fb-acc);margin:0 0 4px}
.sp-cal>p{font:500 14px var(--f-testo);color:var(--fb-muted);margin:0 0 14px}
.sp-giorni{columns:3 280px;column-gap:14px}
.sp-g{break-inside:avoid;background:var(--fb-card);border:1px solid var(--fb-border);border-radius:12px;padding:12px 14px;margin:0 0 14px}
.sp-g h3{font:800 18px var(--f-tit);text-transform:uppercase;letter-spacing:.5px;margin:0 0 4px;color:var(--fb-text)}
.sp-p{display:grid;grid-template-columns:50px 1fr;gap:10px;padding:8px 0;border-top:1px solid var(--fb-border);align-items:baseline}
.sp-p>b{font:800 17px var(--f-tit);color:var(--fb-acc)}
.sp-p small{display:block;font:600 12px/1.35 var(--f-testo);color:var(--fb-muted)}
.sp-p span{font:700 14.5px/1.35 var(--f-testo);color:var(--fb-text)}
.sp-apri,.sp-cal label{display:none}
@media (max-width:700px){
.sp-apri:not(:checked)~.sp-giorni .sp-g:nth-child(n+4){display:none}
.sp-cal label{display:block;text-align:center;background:var(--fb-acc);color:#fff;border-radius:10px;padding:12px;font:700 15px var(--f-testo);cursor:pointer}
.sp-apri:checked~label{display:none}
}
.ar-inter{font:800 26px var(--f-tit);text-transform:uppercase;letter-spacing:1px;color:var(--fb-acc);margin:28px 0 12px}
.ar-nw{white-space:nowrap}
.ar-video{display:inline-block;margin:6px 0 22px;padding:10px 16px;border-radius:10px;background:var(--acc);color:#fff!important;text-decoration:none;font-weight:600}
.ar-scheda{background:var(--fb-card);border:1px solid var(--fb-border);border-radius:12px;padding:14px 16px;margin:20px 0;font-size:15px}
.ar-scheda h2{margin:0 0 8px;font:800 18px var(--f-tit);text-transform:uppercase}
.ar-scheda div{padding:6px 0;border-top:1px solid var(--fb-border)}.ar-scheda div:first-of-type{border-top:0}.ar-scheda span{color:var(--fb-muted);display:block;font-size:13px}
.ar-crediti{font-size:12px;color:var(--fb-muted);margin-top:16px}
@media (max-width:899px){.ar-pc{display:none}}
@media (min-width:900px){
.ar{display:grid;grid-template-columns:minmax(0,1fr) 340px;column-gap:44px;align-items:start}
.ar-torna{grid-column:1/-1;justify-self:start}
.ar-cop{grid-column:1/-1;aspect-ratio:auto;height:300px}
.ar-spec .ar-cop{height:420px}
.ar-titolo,.ar-testo{grid-column:1}.ar-testo p{font-size:19px}
.ar-lato{grid-column:2;grid-row:3/span 2;position:sticky;top:80px;margin-top:18px}
.ar-lato>div:first-child{margin-top:0}
}
"""
RACCONTO_STILE = """
.leg-cop{position:relative;display:flex;flex-direction:column;justify-content:flex-end;overflow:hidden;border-radius:20px;color:#fff;isolation:isolate;padding:16px;text-align:left;
background:radial-gradient(120% 90% at 0% 0%,var(--c1) 0,transparent 62%),radial-gradient(90% 80% at 100% 100%,var(--c2) 0,transparent 55%),linear-gradient(135deg,color-mix(in srgb,var(--c1) 70%,#000),#0b0f1a)}
.leg-cop::before{content:"";position:absolute;inset:0;z-index:-2;background:repeating-linear-gradient(90deg,rgba(255,255,255,.05) 0 1px,transparent 1px 10%)}
.leg-cop-gr{position:absolute;z-index:-1;right:-3%;top:-4%;font:800 230px/.85 'Barlow Condensed',sans-serif;color:transparent;-webkit-text-stroke:2px rgba(255,255,255,.55);letter-spacing:-.03em;white-space:nowrap;pointer-events:none}
.leg-cop-gr.lungo{font-size:150px;top:8%}
.leg-cop-n{position:absolute;top:16px;left:18px;font:700 11px var(--f-testo);letter-spacing:.16em;z-index:1}
.leg-cop-anni{position:absolute;top:12px;right:14px;z-index:1;font:600 11.5px var(--f-testo);padding:5px 10px;border-radius:999px;background:rgba(255,255,255,.16);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.2)}
.leg-cop-vetro{display:block;padding:14px 16px;border-radius:16px;background:rgba(10,14,26,.45);backdrop-filter:blur(18px) saturate(1.4);-webkit-backdrop-filter:blur(18px) saturate(1.4);border:1px solid rgba(255,255,255,.14)}
.leg-cop-vetro small{display:block;font:600 11px var(--f-testo);letter-spacing:.08em;text-transform:uppercase;opacity:.88;line-height:1.4}
.leg-cop-vetro b,.leg-cop-vetro .leg-cop-h1{display:block;font:800 23px/1.05 'Barlow Condensed',sans-serif;text-transform:uppercase;margin:6px 0 0;letter-spacing:.005em;color:#fff}
.leg-cop-vetro span{display:block;margin-top:10px;font-size:14.5px;line-height:1.5;opacity:.9}
.leg-cop-vetro em{display:block;margin-top:6px;font:600 12.5px var(--f-testo);font-style:normal;opacity:.85}
.leg-cop-vetro em.vai{margin-top:12px;font-size:14px;opacity:1;color:#fff}
.leg-cop.testa{min-height:420px;padding:28px;margin-bottom:16px}.leg-cop.testa .leg-cop-gr{font-size:460px}.leg-cop.testa .leg-cop-gr.lungo{font-size:300px}
.leg-cop.testa .leg-cop-vetro{max-width:780px;padding:20px 22px}.leg-cop.testa .leg-cop-h1{font-size:54px}
.leg-fonte{font-size:12.5px;color:var(--fb-muted);margin:12px 0 0}
.leg-fonte a{color:inherit}
.leg-art{max-width:760px}
.leg-art-num{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:0 0 20px}
.leg-art-num div{background:var(--fb-card);border:1px solid var(--fb-border);border-radius:10px;padding:12px}
.leg-art-num b{display:block;font:800 30px var(--f-tit);color:var(--fb-text)}
.leg-art-num small{font-size:13px;color:var(--fb-muted);line-height:1.35;display:block;margin-top:2px}
.leg-art-testo p{font-size:18px;line-height:1.7;color:var(--fb-text);margin:0 0 18px}
.leg-video{display:flex;gap:14px;align-items:center;margin:4px 0 22px;padding:14px 16px;border-radius:12px;text-decoration:none;
background:var(--fb-card);border:1px solid var(--fb-border);border-left:6px solid var(--c1);color:var(--fb-text)}
.leg-video-play{flex:none;width:44px;height:44px;border-radius:50%;background:var(--fb-acc);color:#fff;display:grid;place-items:center;font-size:18px}
.leg-video b{display:block;font-size:16px} .leg-video small{display:block;color:var(--fb-muted);font-size:13px;margin-top:2px}
@media (max-width:760px){.leg-cop.testa{min-height:400px;padding:18px}.leg-cop.testa .leg-cop-gr{font-size:280px}.leg-cop.testa .leg-cop-gr.lungo{font-size:170px;top:10%}.leg-cop.testa .leg-cop-h1{font-size:32px}.leg-art-testo p{font-size:17px}}
article.leg-art{margin:18px auto 0;background:none;border:0;border-radius:0;overflow:visible}
"""
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]


def _menu_sito(r, lega, attiva="Articoli"):
    """Le voci principali del sito, come nella pagina principale (Articoli in evidenza)."""
    q = "&lega=college" if lega == "college" else ""
    casa = f"{r or './'}#lega=college" if lega == "college" else (r or "./")
    voci = [("Home", casa, False), ("Calendario", f"{r}#vista=partite{q}", False),
            ("Articoli", f"{r}#vista=articoli{q}", attiva == "Articoli"), ("Statistiche", f"{r}#vista=statistiche{q}", False),
            ("Leggende", f"{r}#vista=leggende{q}", attiva == "Leggende")]
    attivo = ' class="on" aria-current="page"'
    return '<nav class="t-menu" aria-label="Menu del sito">' + "".join(
        f'<a href="{e(u)}"{attivo if on else ""}>{t}</a>' for t, u, on in voci) + "</nav>"


def _rgba(colore, alfa):
    h = (colore or "#0B1428").lstrip("#")
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        r, g, b = 11, 20, 40
    return f"rgba({r},{g},{b},{alfa})"


def _quando_it(iso):
    try:
        d = datetime.fromisoformat(iso)
        return f"{d.day} {MESI[d.month - 1]} {d.year}, {d:%H:%M}"
    except (TypeError, ValueError):
        return ""


def pagina_articolo(base, a, nomi, stemmi=None):
    lega = a.get("lega", "nfl")
    st = Stemmi((stemmi or {}).get(lega))
    nome = lambda s: nomi.get((lega, s), s)
    speciale = a.get("tipo") == "speciale"
    cronaca = a.get("tipo") == "cronaca"
    campionato = "College" if lega == "college" else "NFL"
    nw = lambda t: re.sub(r"(\d+)-(\d+)", r'<span class="ar-nw">\1-\2</span>', t)
    if speciale:
        par = [(f'<h2 class="ar-inter">{e(x[3:])}</h2>' if x.startswith("## ") else
                (lambda m: f"<p><b>{e(m.group(1))}</b> {nw(e(m.group(2)))}</p>" if m else f"<p>{nw(e(x))}</p>")(
                    re.match(r"^\*\*(.+?)\*\*\s*(.*)$", x))) for x in a.get("paragrafi") or []]
    else:
        par = [f"<p>{nw(e(x))}</p>" for x in a.get("paragrafi") or []]
    if cronaca and a.get("video"):
        bott = (f'<p><a class="ar-video" href="https://www.youtube.com/watch?v={e(a["video"])}" rel="noopener">'
                f'▶ Highlights ufficiali su YouTube</a></p>')
        par.insert(min(len(par), max(2, len(par) // 2)), bott)
    parole = len(" ".join(a.get("paragrafi") or []).split())
    minuti = max(1, round(parole / 200))
    pubbl, agg = a.get("pubblicato", ""), a.get("aggiornato") or ""
    firma = (f'<div class="ar-firma">PureStats · Pubblicato {e(_quando_it(pubbl))}'
             + (f' · <b class="ar-agg-firma">Aggiornato {e(_quando_it(agg))}</b>' if agg else "")
             + f' · lettura {minuti} minut{"o" if minuti == 1 else "i"}</div>')
    note = "".join(f'<div class="ar-agg"><b>Aggiornamento · {e(_quando_it(x.get("quando")))}</b>{e(x.get("nota"))}</div>'
                   for x in reversed(a.get("aggiornamenti") or []))
    fonte = "ESPN e SP+ (CollegeFootballData)" if lega == "college" else "nflverse (CC BY 4.0)"
    torna = '<a class="ar-torna" href="../archivio.html">← Tutti gli articoli</a>'
    if speciale:
        foto = f"../{a['foto']}" if a.get("foto") else ""
        sc = a.get("scritta") or []
        scritta = f'<div class="sp-scritta"><b>{e(sc[0])}</b><span>{e(sc[1])}</span></div>' if len(sc) == 2 else ""
        giorni = a.get("calendario") or []
        n_p = sum(len(g["partite"]) for g in giorni)
        cal = "" if not giorni else (
            f'<section class="sp-cal"><h2>Il calendario completo</h2><p>{n_p} bowl, ora italiana. Le partite dopo mezzanotte sono '
            f'segnate nella sera in cui cominciano.</p><input type="checkbox" id="spApri" class="sp-apri"><div class="sp-giorni">'
            + "".join(f'<div class="sp-g"><h3>{e(g["giorno"])}</h3>' + "".join(
                f'<div class="sp-p"><b>{e(p["ora"])}</b><div><span>{e(p["ospite"])}–{e(p["casa"])}</span>'
                f'<small>{e(p["bowl"])}{" · notte" if p.get("notte") else ""}</small></div></div>' for p in g["partite"]) + "</div>"
                for g in giorni)
            + f'</div><label for="spApri">Mostra tutti i {n_p} bowl</label></section>')
        ass = a.get("assenze") or {}
        assenze = "" if not ass else (
            f'<a class="sp-ass" href="../{e(ass["pagina"])}"><span><b>Chi non gioca: la lista aggiornata</b>'
            f'<small>{e(ass["quante"])} assenze confermate · {e(_quando_it(agg))}</small></span><i>→</i></a>')
        corpo = f"""<article class="ar ar-spec">
{torna}
<div class="ar-cop" style="background-image:url({e(foto)});background-position:center top"><div class="ar-cop-in" style="justify-content:flex-end">{scritta}
<div class="ar-cop-basso"><span></span><small>Immagine creata con AI</small></div></div></div>
<div class="ar-titolo"><div class="ar-occhiello">Speciale · {campionato} · {e(a.get("occhiello") or "")}</div>
<h1>{e(a.get("titolo"))}</h1>
{firma}</div>
{assenze}{cal}
<div class="ar-testo">{note}{chr(10).join(par)}</div>
<aside class="ar-lato"><div class="ar-crediti">Articolo scritto con l'aiuto di Claude (Anthropic) su dati {"ESPN" if lega == "college" else "nflverse (CC BY 4.0)"} elaborati da PureStats, verificati prima della pubblicazione. Immagine di copertina creata con AI.</div></aside>
</article>"""
    else:
        ospite, casa = a.get("ospite"), a.get("casa")
        col = a.get("colori") or {}
        sfuma = f"linear-gradient(90deg,{_rgba(col.get('ospite'), .86)} 0%,rgba(11,20,40,.45) 50%,{_rgba(col.get('casa'), .86)} 100%)"
        sfondo = f"background-image:url(../{e(a['foto'])})" if a.get("foto") else ""
        ai = isinstance(a.get("fotoCrediti"), dict) and a["fotoCrediti"].get("ai")      # 15/12/2026: grafiche dei bowl
        if ai:
            sfuma = "linear-gradient(180deg,rgba(6,10,20,.3),rgba(6,10,20,.15) 50%,rgba(6,10,20,.6))"
        d = datetime.strptime(a["dataIt"], "%Y-%m-%d") if a.get("dataIt") else None
        ora = a.get("oraIt") or ""
        if cronaca and a.get("punti"):
            p = a["punti"]
            po, pc = p.get("ospite"), p.get("casa")
            mezzo = (f'<div class="ar-punti"><span class="{"perde" if (po or 0) < (pc or 0) else ""}">{e(po)}</span><i>–</i>'
                     f'<span class="{"perde" if (pc or 0) < (po or 0) else ""}">{e(pc)}</span></div>')
        else:
            giorno = f"{GIORNI[d.weekday()][:3]} {d.day} {MESI[d.month - 1][:3]}" if d else ""
            mezzo = (f'<div class="ar-ora"><b>{e(str(int(ora[:2])) + ora[2:] if ora else "")}</b>'
                     f'<small>{e(giorno)}<span class="ar-pc"> · ora italiana</span></small></div>')
        bil = a.get("bilanci") or {}
        lato_sq = lambda s, k: (f'<div class="ar-sq">{st.svg(s)}<span>{e(nome(s))}</span>'
                                + (f"<small>{e(bil.get(k))}</small>" if not cronaca and bil.get(k) else "") + "</div>")
        stadio = e(a.get("stadio") or "") + (" · campo neutro" if a.get("campoNeutro") else "")
        quando = (f"{GIORNI[d.weekday()]} {d.day} {MESI[d.month - 1]} {d.year}" + (f", ore {e(ora)} italiane" if ora else "")) if d else ""
        scheda = (f'<div class="ar-scheda"><h2>La partita</h2><div><span>Squadre</span>{e(nome(ospite))} @ {e(nome(casa))}</div>'
                  + (f"<div><span>Quando</span>{quando}</div>" if quando else "")
                  + (f"<div><span>Dove</span>{stadio}</div>" if stadio else "") + "</div>")
        playoff = a.get("lega") == "college" and a.get("turno") == "Playoff"     # playoff college: tema viola (18/12/2026, Valerio)
        if a.get("locandina"):      # 12/12/2026: la locandina prende il posto della foto dello stadio (solo l'immagine)
            cop = (f'<div class="ar-cop" style="{sfondo}"><div class="ar-cop-in" style="justify-content:flex-end">'
                   '<div class="ar-cop-basso"><span></span><small>Locandina PureStats</small></div></div></div>')
        else:
            cop = f'''<div class="ar-cop" style="{sfondo}"><div class="ar-sfuma" style="background:{sfuma}"></div><div class="ar-cop-in">
<div class="ar-cop-alto"><b>{"Finale" if cronaca else "Anteprima"}</b><span>{"College Football Playoff" if playoff else f"{campionato} · " + e(a.get("turno") or f"Week {a.get('settimana')}")}</span></div>
<div class="ar-cop-mezzo">{lato_sq(ospite, "ospite")}{mezzo}{lato_sq(casa, "casa")}</div>
<div class="ar-cop-basso"><span>{stadio}</span><small>{("Grafica PureStats · immagine creata con AI" if ai else credito_foto(a.get("fotoCrediti"))) if a.get("foto") else ""}</small></div>
</div></div>'''
        corpo = f"""<article class="ar{' cfp' if playoff else ''}">
{torna}
{cop}
<div class="ar-titolo"><div class="ar-occhiello">{"Cronaca" if cronaca else "Anteprima"} · {e(nome(ospite))}–{e(nome(casa))}</div>
<h1>{e(a.get("titolo"))}</h1>
{firma}</div>
<div class="ar-testo">{note}{chr(10).join(par)}</div>
<aside class="ar-lato">{scheda}<div class="ar-crediti">Articolo scritto con l'aiuto di Claude (Anthropic) su dati {fonte}, verificati prima della pubblicazione.</div></aside>
</article>"""
    titolo = a.get("titolo") or f"{a.get('ospite')} @ {a.get('casa')}"
    desc = descrizione(a.get("paragrafi"))
    immagine = base + a["foto"] if a.get("foto") else None
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": titolo[:110],
          "description": desc, "inLanguage": "it", "datePublished": pubbl, "dateModified": agg or pubbl,
          "author": {"@type": "Organization", "name": "PureStats"},
          "publisher": {"@type": "Organization", "name": "PureStats"},
          "mainEntityOfPage": base + f"a/{a['id']}.html"}
    if immagine:
        ld["image"] = [immagine]
    return pagina(base, f"a/{a['id']}.html", titolo, desc, corpo, ld, immagine,
                  apri=f"#articolo={a['id']}", articolo=lega)


def pagina_racconto(base, r, numero=1):
    """Racconto delle Leggende con la stessa impaginazione del sito (04/12/2026, Valerio): copertina con il numero
    grande nei colori della squadra, numeri, testo con il video a metà, fonti; menu del sito in testata."""
    col = r.get("colori") or ["#1F2937", "#64748B"]
    c1, c2 = col[0], (col[1] if len(col) > 1 else "#64748B")
    g = str(r.get("grande") or "")
    numeri = "".join(f"<div><b>{e(n[0])}</b><small>{e(n[1])}</small></div>" for n in r.get("numeri") or [] if len(n) >= 2)
    v = r.get("video") or {}
    video = (f'<a class="leg-video" href="{e(v["url"])}" target="_blank" rel="noopener" style="--c1:{e(c1)}">'
             f'<span class="leg-video-play">▶</span><span><b>Guarda il video</b><small>{e(v.get("titolo") or "")} · '
             f'{e(v.get("fonte") or "")} ↗</small></span></a>') if v.get("url") else ""
    P = r.get("paragrafi") or []
    testo = "".join(f"<p>{e(x)}</p>" + (video if i == (len(P) - 1) // 2 else "") for i, x in enumerate(P))
    fonti = " · ".join(f'<a href="{e(f.get("url"))}" target="_blank" rel="noopener">{e(f.get("titolo"))}</a>' for f in r.get("fonti") or [])
    corpo = f"""<a class="ar-torna" href="../archivio.html" style="display:inline-block;margin-top:18px">← Tutti gli articoli e i racconti</a>
<article class="leg-art">
<div class="leg-cop testa" style="--c1:{e(c1)};--c2:{e(c2)}">
<span class="leg-cop-gr{" lungo" if len(g) > 2 else ""}" aria-hidden="true">{e(g)}</span>
<span class="leg-cop-n">LEGGENDE · Nº {numero:02d}</span>
<span class="leg-cop-anni">{e(r.get("anni") or "")}</span>
<span class="leg-cop-vetro"><small>{e(r.get("occhiello") or "")}</small><h1 class="leg-cop-h1">{e(r.get("titolo"))}</h1></span></div>
{f'<div class="leg-art-num">{numeri}</div>' if numeri else ""}
<div class="leg-art-testo">{testo}</div>
<p class="leg-fonte">Fonti: {fonti or "—"} (CC BY-SA 4.0). Testo scritto da PureStats. Il grafico del racconto è sul sito.</p>
</article>"""
    desc = descrizione(r.get("paragrafi"))
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": (r.get("titolo") or "")[:110],
          "description": desc, "inLanguage": "it",
          "author": {"@type": "Organization", "name": "PureStats"},
          "mainEntityOfPage": base + f"l/{r['id']}.html"}
    return pagina(base, f"l/{r['id']}.html", r.get("titolo") or r["id"], desc, corpo, ld,
                  apri=f"#leggenda={r['id']}", racconto=r.get("lega") or "nfl")


def pagina_404(base):
    # servita a qualunque profondità: i collegamenti sono assoluti
    radice = re.sub(r"^https://[^/]+", "", base)
    return f"""<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pagina non trovata · PureStats</title><meta name="robots" content="noindex">
<link rel="icon" href="{radice}icona.svg" type="image/svg+xml"><link href="{radice}font/font.css" rel="stylesheet">{TEMA_TESTA}<style>{STILE}{TESTATA_STILE}:root{{--ts-sfondo:var(--fondo)}}</style></head>
<body>{testata(radice, "")}
<main><article><div class="corpo"><p class="occhiello">Errore 404</p><h1>Questa pagina non esiste</h1>
<p>L'indirizzo potrebbe essere sbagliato o la pagina è stata spostata.</p>
<a class="bottone" href="{radice or './'}">Torna a PureStats</a> <a href="{radice}archivio.html">Archivio</a> · <a href="{radice}privacy.html">Privacy</a></div></article></main></body></html>
"""


# ---------------------------------------------------------------------------------------------------------------
# Pagine NFL, archivio e Chi siamo (25/11/2026, scelta di Valerio del 22/11: solo NFL, il college a dicembre)
# ---------------------------------------------------------------------------------------------------------------

# Controllo più severo per le pagine nuove (testo scritto da noi): nessun termine da scommesse.
VIETATE_NUOVE = re.compile(r"\b(linea|linee|totali?|over|under|quot[ae]|favorit[aeio]|bookmaker|mercato|"
                           r"scommess\w*|spread|charlie[\s_]*quote|\w*_?charlie_\w+|td_charlie|difesa_charlie|matchup|bet365|snai|sisal|pronostic\w*)\b", re.I)
SEGNAPOSTO = "@@MODIFICATO@@"
SEGNAPOSTO_IT = "@@MODIFICATO_IT@@"
FONTE_NFL = 'Dati: <a href="https://github.com/nflverse" rel="noopener">nflverse</a> (CC BY 4.0) · orari italiani calcolati da PureStats'
FONTE_TV = 'TV in Italia: notizie di DAZN Italia'
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
GIORNI_BREVI = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
        "novembre", "dicembre"]
TURNI_PLAYOFF = {"WC": "Wild Card", "DIV": "Divisional round", "CON": "Finali di conference", "SB": "Super Bowl"}


def controlla_nuova(testo, dove):
    """Pagine nuove: testo senza CSS, cercando anche i termini da scommesse più comuni."""
    pulito = re.sub(r"<style>.*?</style>", " ", testo, flags=re.S)
    pulito = re.sub(r"<script>/\* Tema.*?</script>", " ", pulito, flags=re.S)
    m = VIETATE_NUOVE.search(pulito) or VIETATE.search(pulito)
    if m:
        raise SystemExit(f"Fermato: «{m.group(0)}» in {dove}. Le pagine pubbliche non devono contenere "
                         "termini della parte privata o delle scommesse; nessun file è stato cambiato.")


def _lum(colore):
    h = (colore or "#555555").lstrip("#")
    try:
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    except ValueError:
        c = [1 / 3] * 3
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


class Stemmi:
    """Stemma PureStats «opzione B, pastiglia a due toni» come svgStemma in index.html (mai loghi ufficiali)."""

    def __init__(self, dati):
        self.dati = dati or {}
        self.n = 0

    def svg(self, sigla, grande=False):
        x = self.dati.get(sigla) or {}
        sig, c1, c2 = x.get("s") or sigla, x.get("c1") or "#555555", x.get("c2") or "#FFFFFF"
        t = "#111827" if _lum(c1) > 0.42 else "#FFFFFF"
        n = len(sig)
        self.n += 1
        ident = f"st{self.n}"
        fs = 44 if n <= 2 else 38 if n == 3 else 30 if n == 4 else 25
        y = 65 if n <= 2 else 63 if n == 3 else 61
        b = c2
        if abs(_lum(b) - _lum(c1)) < 0.06:
            b = "#111827" if _lum(c1) > 0.5 else "#FFFFFF"
        return (f'<span class="st{" grande" if grande else ""}"><svg viewBox="0 0 100 100" aria-hidden="true">'
                f'<defs><clipPath id="{ident}"><circle cx="50" cy="50" r="46"/></clipPath></defs>'
                f'<g clip-path="url(#{ident})"><rect width="100" height="100" fill="{e(c1)}"/>'
                f'<path d="M100 58 L100 100 L30 100 Z" fill="{e(b)}"/></g>'
                f'<circle cx="50" cy="50" r="46" fill="none" stroke="{e(b)}" stroke-width="4"/>'
                f'<text x="50" y="{y}" text-anchor="middle" font-family="\'Barlow Condensed\',sans-serif" font-weight="800" '
                f'font-size="{fs}" fill="{t}" letter-spacing="-1">{e(sig)}</text></svg></span>')


def data_lunga(data_it):
    d = datetime.strptime(data_it, "%Y-%m-%d")
    return f"{GIORNI[d.weekday()]} {d.day} {MESI[d.month - 1]} {d.year}"


def data_breve(data_it):
    d = datetime.strptime(data_it, "%Y-%m-%d")
    return f"{GIORNI_BREVI[d.weekday()]} {d.day:02d}/{d.month:02d}"


def quando_it(p, breve=True):
    if not p.get("dataIt"):
        return "data da definire"
    giorno = data_breve(p["dataIt"]) if breve else data_lunga(p["dataIt"])
    return giorno + (f", ore {p['oraIt']}" if p.get("oraIt") else ", orario da definire")


def inizio_iso(p):
    """Inizio con il fuso di Roma (ora legale compresa); senza zoneinfo o senza ora resta solo la data."""
    if not p.get("dataIt"):
        return None
    if not p.get("oraIt"):
        return p["dataIt"]
    try:
        from zoneinfo import ZoneInfo
        d = datetime.strptime(p["dataIt"] + " " + p["oraIt"], "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("Europe/Rome"))
        return d.isoformat()
    except Exception:
        return p["dataIt"]


def giocata(p):
    return p.get("pc") is not None and p.get("po") is not None


def nome_turno(tipo, settimana):
    return f"Week {settimana}" if tipo == "REG" else TURNI_PLAYOFF.get(tipo, f"Turno {settimana}")


class DatiNFL:
    """Tutto quello che serve alle pagine NFL, dai file pubblici già in docs/."""

    def __init__(self, indice_articoli):
        self.d = leggi_json(os.path.join(DOCS, "data_nfl.json"))
        try:
            self.tv = leggi_json(os.path.join(DOCS, "tv_italia.json")).get("settimane") or {}
        except (FileNotFoundError, json.JSONDecodeError) as err:
            print(f"Avviso: tv_italia.json non leggibile ({err}): pagine senza i bollini DAZN.")
            self.tv = {}
        try:
            self.stemmi = Stemmi(leggi_json(os.path.join(DOCS, "stemmi.json")).get("nfl"))
        except (FileNotFoundError, json.JSONDecodeError) as err:
            print(f"Avviso: stemmi.json non leggibile ({err}): stemmi grigi con la sola sigla.")
            self.stemmi = Stemmi({})
        self.squadre = {s["nome"]: s for s in self.d.get("squadre") or []}
        tutte = self.d.get("ultimePartite") or []
        self.stagione = max((p["stagione"] for p in tutte), default=None)
        self.partite = sorted([p for p in tutte if p["stagione"] == self.stagione],
                              key=lambda p: (int(p["settimana"]), p.get("dataIt") or "9", p.get("oraIt") or "99:99",
                                             p["ospite"]))
        self.settimane = []
        for p in self.partite:
            if p["settimana"] not in self.settimane:
                self.settimane.append(p["settimana"])
        # week in corso = la prima con partite ancora da giocare; le pagine arrivano fino a lei
        self.in_corso = next((w for w in self.settimane if any(not giocata(p) for p in self.della(w))), None)
        ultima = self.settimane.index(self.in_corso) if self.in_corso else len(self.settimane) - 1
        self.con_pagina = self.settimane[:ultima + 1]
        self.articoli = {}
        for a in indice_articoli:
            if a.get("lega", "nfl") != "nfl":
                continue
            chiave = (str(a.get("stagione")), str(a.get("settimana")), a.get("ospite"), a.get("casa"))
            self.articoli.setdefault(chiave, []).append(a)

    def della(self, settimana):
        return [p for p in self.partite if p["settimana"] == settimana]

    def tipo_di(self, settimana):
        return (self.della(settimana) or [{}])[0].get("tipo", "REG")

    def nome(self, sigla):
        return (self.squadre.get(sigla) or {}).get("nomeCompleto") or sigla

    def inclusa_dazn(self, p):
        s = self.tv.get(f"{p['stagione']}|{p['settimana']}") or {}
        return bool((s.get("incluse") or {}).get(f"{p['ospite']}@{p['casa']}"))

    def articoli_di(self, p):
        return self.articoli.get((p["stagione"], p["settimana"], p["ospite"], p["casa"]), [])

    def stagione_di(self, sigla):
        s = self.squadre.get(sigla) or {}
        return next((x for x in s.get("perStagione") or [] if x.get("stagione") == self.stagione), None)

    def ordine(self, sigle):
        """Ordine del sito (vista Classifica): % vittorie, poi differenza punti, poi nome."""
        def chiave(sig):
            x = self.stagione_di(sig) or {}
            return (-(x.get("percVittorie") or 0), -(x.get("differenza") or 0), sig)
        return sorted(sigle, key=chiave)


def riga_gara(n, p, r, con_week=False):
    """Una partita: squadre con stemma, punteggio se giocata, data e ora italiane, bollino DAZN, articoli."""
    fatta = giocata(p)
    righe = []
    for lato, punti, avv in (("ospite", p.get("po"), p.get("pc")), ("casa", p.get("pc"), p.get("po"))):
        sig = p[lato]
        vince = fatta and punti > avv
        pt = f'<span class="pt">{e(punti)}</span>' if fatta else ""
        righe.append(f'<div class="sq{" vince" if vince else ""}">{n.stemmi.svg(sig)}'
                     f'<a href="{r}nfl/squadre/{e(sig)}.html">{e(n.nome(sig))}</a>'
                     f'{"" if lato == "ospite" else " <small class=nota>(casa)</small>"}{pt}</div>')
    stato = "Finale" if fatta else quando_it(p)
    dett = []
    if fatta:
        dett.append(e(quando_it(p)))
    if con_week:
        w = p["settimana"]
        if w in n.con_pagina:
            dett.append(f'<a href="{r}nfl/week/{e(n.stagione)}-{e(w)}.html">{e(nome_turno(p.get("tipo", "REG"), w))}</a>')
        else:
            dett.append(e(nome_turno(p.get("tipo", "REG"), w)))
    if p.get("stadio"):
        dett.append(e(p["stadio"]))
    if n.inclusa_dazn(p):
        dett.append('<span class="bollino" title="Inclusa anche negli abbonamenti DAZN Sports, Full e Family">INCLUSA IN DAZN</span>')
    for a in sorted(n.articoli_di(p), key=lambda a: a.get("tipo") != "anteprima"):
        etichetta = "Leggi la cronaca" if a.get("tipo") == "cronaca" else "Leggi l'anteprima"
        dett.append(f'<a href="{r}a/{e(a["id"])}.html">{etichetta}</a>')
    return (f'<li class="gara"><div class="squadre-gara">{"".join(righe)}</div>'
            f'<div class="quando">{e(stato)}</div><div class="dett">{" · ".join(dett)}</div></li>')


def evento_ld(n, p, base):
    ev = {"@type": "SportsEvent", "name": f"{n.nome(p['ospite'])} @ {n.nome(p['casa'])}", "sport": "American football",
          "awayTeam": {"@type": "SportsTeam", "name": n.nome(p["ospite"]), "url": base + f"nfl/squadre/{p['ospite']}.html"},
          "homeTeam": {"@type": "SportsTeam", "name": n.nome(p["casa"]), "url": base + f"nfl/squadre/{p['casa']}.html"}}
    if inizio_iso(p):
        ev["startDate"] = inizio_iso(p)
    if p.get("stadio"):
        ev["location"] = {"@type": "Place", "name": p["stadio"]}
    return ev


def ld_pagina(base, percorso, tipo, nome, desc, **altro):
    ld = {"@context": "https://schema.org", "@type": tipo, "name": nome, "description": desc, "inLanguage": "it",
          "url": base + percorso, "dateModified": SEGNAPOSTO,
          "isPartOf": {"@type": "WebSite", "name": "PureStats", "url": base},
          "publisher": {"@type": "Organization", "name": "PureStats", "url": base}}
    ld.update(altro)
    return ld


def naviga(n, r, attuale=None):
    voci = [("nfl/calendario.html", "Calendario"), ("nfl/classifica.html", "Classifica")]
    if n.in_corso:
        voci.append((f"nfl/week/{n.stagione}-{n.in_corso}.html", f"Week {n.in_corso}"))
    voci.append(("archivio.html", "Articoli e racconti"))
    return '<nav class="naviga" aria-label="NFL">' + "".join(
        f'<a href="{r}{e(h)}">{e(t)}</a>' for h, t in voci if h != attuale) + "</nav>"


def pagina_week(base, n, w):
    percorso = f"nfl/week/{n.stagione}-{w}.html"
    r = radice_di(percorso)
    partite = n.della(w)
    turno = nome_turno(n.tipo_di(w), w)
    fatte = [p for p in partite if giocata(p)]
    titolo = f"NFL {turno} {n.stagione}: risultati e orari italiani"
    if len(fatte) == len(partite):
        stato = f"Tutte le {len(partite)} partite giocate."
    elif fatte:
        stato = f"{len(fatte)} partite giocate su {len(partite)}."
    else:
        stato = f"{len(partite)} partite in programma."
    giorni = sorted({p["dataIt"] for p in partite if p.get("dataIt")})
    periodo = f"dal {data_lunga(giorni[0])} al {data_lunga(giorni[-1])}" if len(giorni) > 1 else (
        f"il {data_lunga(giorni[0])}" if giorni else "")
    desc = (f"Tutte le partite della {turno} NFL {n.stagione} con data e ora italiane"
            + (", punteggi" if fatte else "") + ", articoli e partite incluse in DAZN. " + stato)
    i = n.settimane.index(w)
    prima = n.settimane[i - 1] if i > 0 else None
    dopo = n.settimane[i + 1] if i + 1 < len(n.settimane) and n.settimane[i + 1] in n.con_pagina else None
    frecce = []
    if prima:
        frecce.append(f'<a href="{r}nfl/week/{n.stagione}-{prima}.html">← {e(nome_turno(n.tipo_di(prima), prima))}</a>')
    if dopo:
        frecce.append(f'<a href="{r}nfl/week/{n.stagione}-{dopo}.html">{e(nome_turno(n.tipo_di(dopo), dopo))} →</a>')
    con_dazn = any(n.inclusa_dazn(p) for p in partite)
    nota_tv = ("In Italia tutte le partite NFL si vedono su DAZN con NFL Game Pass"
               + ("; il bollino «Inclusa in DAZN» segna quelle comprese anche negli abbonamenti DAZN Sports, Full e Family."
                  if con_dazn else "."))
    corpo = f"""<article><div class="corpo">
<p class="occhiello">NFL · Stagione {e(n.stagione)}</p>
<h1>{e(turno)} {e(n.stagione)}: risultati e orari italiani</h1>
<p class="info">{e(periodo)} · {e(stato)} Orari in ora italiana.</p>
{naviga(n, r)}
<ul class="elenco">{"".join(riga_gara(n, p, r) for p in partite)}</ul>
<p class="nota">{e(nota_tv)}</p>
<nav class="naviga">{"".join(frecce)}</nav>
</div></article>"""
    ld = ld_pagina(base, percorso, "CollectionPage", titolo, desc, mainEntity={
        "@type": "ItemList", "numberOfItems": len(partite),
        "itemListElement": [{"@type": "ListItem", "position": k + 1, "item": evento_ld(n, p, base)}
                            for k, p in enumerate(partite)]})
    return percorso, pagina(base, percorso, titolo, desc, corpo, ld, tipo_og="website", apri="#vista=partite",
                            fonti=FONTE_NFL + " · " + FONTE_TV)


def pagina_squadra(base, n, sig):
    percorso = f"nfl/squadre/{sig}.html"
    r = radice_di(percorso)
    s = n.squadre[sig]
    nome = n.nome(sig)
    st = n.stagione_di(sig) or {}
    sue = [p for p in n.partite if sig in (p["casa"], p["ospite"])]
    fatte = [p for p in sue if giocata(p)]
    future = [p for p in sue if not giocata(p)]
    div = s.get("division") or ""
    compagne = n.ordine([x for x, y in n.squadre.items() if y.get("division") == div]) if div else []
    pos = compagne.index(sig) + 1 if sig in compagne else None
    bil = ""
    if st:
        bil = f"{st.get('vittorie', 0)}-{st.get('sconfitte', 0)}" + (f"-{st['pareggi']}" if st.get("pareggi") else "")
    numeri = []
    if st:
        numeri = [(bil, "bilancio (vinte-perse" + ("-pari)" if st.get("pareggi") else ")")),
                  (st.get("puntiFatti"), f"punti fatti · {numIt(st.get('mediaFatti'))} a partita"),
                  (st.get("puntiSubiti"), f"punti subiti · {numIt(st.get('mediaSubiti'))} a partita"),
                  (("+" if (st.get("differenza") or 0) > 0 else "") + str(st.get("differenza")), "differenza punti")]
        if st.get("partiteCasa") is not None:
            numeri.append((f"{st.get('vittorieCasa')}/{st.get('partiteCasa')}", "vinte in casa"))
        if st.get("partiteFuori") is not None:
            numeri.append((f"{st.get('vittorieFuori')}/{st.get('partiteFuori')}", "vinte in trasferta"))
        if pos:
            numeri.append((f"{pos}ª", f"nella {div}"))
    lis = "".join(f"<li><b>{e(a)}</b>{e(b)}</li>" for a, b in numeri if a is not None)
    ultime = list(reversed(fatte))[:5]
    prossime = future[:5]
    articoli = sorted({a["id"]: a for p in sue for a in n.articoli_di(p)}.values(),
                      key=lambda a: a.get("pubblicato") or "", reverse=True)
    storia = "".join(
        f"<tr><td>{e(x['stagione'])}</td><td>{e(x.get('vittorie'))}-{e(x.get('sconfitte'))}"
        f"{'-' + e(x['pareggi']) if x.get('pareggi') else ''}</td><td>{numIt(x.get('mediaFatti'))}</td>"
        f"<td>{numIt(x.get('mediaSubiti'))}</td><td>{('+' if (x.get('differenza') or 0) > 0 else '') + str(x.get('differenza'))}</td></tr>"
        for x in s.get("perStagione") or [])
    div_righe = "".join(
        f'<li><a href="{r}nfl/squadre/{e(x)}.html">{e(n.nome(x))}</a> <small>{e(bilancio(n, x))}</small></li>'
        for x in compagne if x != sig)
    titolo = f"{nome}: risultati, calendario e orari italiani {n.stagione}"
    desc = (f"{nome} nella stagione NFL {n.stagione}" + (f": bilancio {bil}, {st.get('puntiFatti')} punti fatti e "
            f"{st.get('puntiSubiti')} subiti" if st else "") + ". Ultime partite, prossime partite in ora italiana e articoli.")
    corpo = f"""<article><div class="corpo">
<p class="occhiello">NFL · {e(div)} · Stagione {e(n.stagione)}</p>
<div class="testa-squadra">{n.stemmi.svg(sig, grande=True)}<h1>{e(nome)}</h1></div>
{naviga(n, r)}
{f'<ul class="numeri">{lis}</ul>' if lis else ''}
<h2>Ultime partite</h2>
{f'<ul class="elenco">{"".join(riga_gara(n, p, r, True) for p in ultime)}</ul>' if ultime else '<p class="nota">Nessuna partita giocata in questa stagione.</p>'}
<h2>Prossime partite</h2>
{f'<ul class="elenco">{"".join(riga_gara(n, p, r, True) for p in prossime)}</ul>' if prossime else '<p class="nota">Nessuna partita in programma.</p>'}
{('<h2>Articoli</h2><ul class="elenco">' + "".join(f'<li><a href="{r}a/{e(a["id"])}.html">{e(a.get("titolo"))}</a><small>{"Cronaca" if a.get("tipo") == "cronaca" else "Anteprima"} · Week {e(a.get("settimana"))}</small></li>' for a in articoli) + '</ul>') if articoli else ''}
{f'<h2>La {e(div)}</h2><ul class="elenco">{div_righe}</ul>' if div_righe else ''}
<h2>Stagione per stagione</h2>
<div class="scorri"><table class="tabella"><thead><tr><th>Stagione</th><th>V-S</th><th>Punti fatti a partita</th><th>Punti subiti a partita</th><th>Differenza</th></tr></thead><tbody>{storia}</tbody></table></div>
<p class="nota">Stagioni presenti nell'archivio PureStats ({e(n.d['stagioni'][-1] if n.d.get('stagioni') else '')}–{e(n.stagione)}).</p>
</div></article>"""
    ld = ld_pagina(base, percorso, "ProfilePage", titolo, desc, mainEntity={
        "@type": "SportsTeam", "name": nome, "sport": "American football", "url": base + percorso,
        "memberOf": {"@type": "SportsOrganization", "name": f"NFL · {div}" if div else "NFL"}},
        subjectOf=[evento_ld(n, p, base) for p in prossime[:3]])
    return percorso, pagina(base, percorso, titolo, desc, corpo, ld, tipo_og="website",
                            apri=f"#squadra={sig}", fonti=FONTE_NFL + " · " + FONTE_TV)


def numIt(x):
    if x is None:
        return "—"
    t = f"{float(x):.1f}".replace(".", ",")
    return t[:-2] if t.endswith(",0") else t


def bilancio(n, sig):
    st = n.stagione_di(sig) or {}
    if not st:
        return ""
    return f"{st.get('vittorie', 0)}-{st.get('sconfitte', 0)}" + (f"-{st['pareggi']}" if st.get("pareggi") else "")


def tabella_classifica(n, r, sigle):
    righe = []
    for k, sig in enumerate(n.ordine(sigle), 1):
        st = n.stagione_di(sig) or {}
        dif = st.get("differenza")
        righe.append(
            f'<tr><td><a href="{r}nfl/squadre/{e(sig)}.html">{n.stemmi.svg(sig)}{e(n.nome(sig))}</a></td>'
            f"<td>{e(st.get('vittorie'))}</td><td>{e(st.get('sconfitte'))}</td><td class=\"facolt\">{e(st.get('pareggi'))}</td>"
            f"<td>{numIt(st.get('percVittorie'))}</td><td class=\"facolt\">{e(st.get('puntiFatti'))}</td>"
            f"<td class=\"facolt\">{e(st.get('puntiSubiti'))}</td><td>{('+' if (dif or 0) > 0 else '') + str(dif) if dif is not None else '—'}</td></tr>")
    return ('<div class="scorri"><table class="tabella"><thead><tr><th>Squadra</th><th>V</th><th>S</th>'
            '<th class="facolt">P</th><th>% V</th><th class="facolt">PF</th><th class="facolt">PS</th><th>Diff</th>'
            '</tr></thead><tbody>' + "".join(righe) + "</tbody></table></div>")


def pagina_classifica(base, n):
    percorso = "nfl/classifica.html"
    r = radice_di(percorso)
    conf = n.d.get("conferences") or sorted({s.get("conference") for s in n.squadre.values() if s.get("conference")})
    blocchi = []
    for c in conf:
        dentro = [x for x, s in n.squadre.items() if s.get("conference") == c]
        divs = [d for d in (n.d.get("divisions") or []) if d.startswith(c)] or sorted(
            {n.squadre[x].get("division") for x in dentro})
        blocchi.append(f'<h2>{e(c)}</h2>' + "".join(
            f'<h3 class="occhiello" style="margin-top:16px">{e(d)}</h3>' +
            tabella_classifica(n, r, [x for x in dentro if n.squadre[x].get("division") == d]) for d in divs)
            + f'<h3 class="occhiello" style="margin-top:16px">{e(c)} · tutte le squadre</h3>' + tabella_classifica(n, r, dentro))
    titolo = f"Classifica NFL {n.stagione} per division e conference"
    desc = (f"Classifica NFL {n.stagione}: le 8 division e le due conference AFC e NFC con vittorie, sconfitte, "
            "percentuale di vittorie e punti fatti e subiti. Aggiornata dopo ogni giornata.")
    corpo = f"""<article><div class="corpo">
<p class="occhiello">NFL · Stagione {e(n.stagione)}</p>
<h1>Classifica NFL {e(n.stagione)}</h1>
<p class="info">V vinte · S perse · P pareggi · % V percentuale di vittorie · PF e PS punti fatti e subiti · Diff differenza punti.</p>
{naviga(n, r, percorso)}
{"".join(blocchi)}
<p class="nota">Ordine come nella pagina Classifica del sito: percentuale di vittorie, poi differenza punti. Gli spareggi ufficiali della NFL (scontri diretti, risultati nella division e nella conference) non sono applicati: a pari bilancio l'ordine può essere diverso da quello ufficiale.</p>
</div></article>"""
    ld = ld_pagina(base, percorso, "CollectionPage", titolo, desc, mainEntity={
        "@type": "ItemList", "numberOfItems": len(n.squadre),
        "itemListElement": [{"@type": "ListItem", "position": k + 1, "name": n.nome(x),
                             "url": base + f"nfl/squadre/{x}.html"} for k, x in enumerate(n.ordine(list(n.squadre)))]})
    return percorso, pagina(base, percorso, titolo, desc, corpo, ld, tipo_og="website", apri="#vista=squadre",
                            fonti=FONTE_NFL, largo=True)


def pagina_calendario(base, n):
    percorso = "nfl/calendario.html"
    r = radice_di(percorso)
    if n.in_corso:
        i = n.settimane.index(n.in_corso)
        settimane = n.settimane[i:i + 2]
    else:
        settimane = n.settimane[-1:]
    blocchi, eventi = [], []
    for w in settimane:
        partite = n.della(w)
        eventi += partite
        turno = nome_turno(n.tipo_di(w), w)
        tit = (f'<a href="{r}nfl/week/{e(n.stagione)}-{e(w)}.html">{e(turno)}</a>' if w in n.con_pagina else e(turno))
        per_giorno = {}
        for p in partite:
            per_giorno.setdefault(p.get("dataIt") or "", []).append(p)
        giorni = "".join(
            f'<h3 class="occhiello" style="margin-top:14px">{e(data_lunga(g) if g else "Data da definire")}</h3>'
            f'<ul class="elenco">{"".join(riga_gara(n, p, r) for p in ps)}</ul>' for g, ps in per_giorno.items())
        blocchi.append(f"<h2>{tit}</h2>{giorni}")
    nomi_w = " e ".join(nome_turno(n.tipo_di(w), w) for w in settimane)
    titolo = f"Calendario NFL {n.stagione} in ora italiana: {nomi_w}"
    desc = (f"Calendario NFL in ora italiana: tutte le partite della {nomi_w} {n.stagione} con giorno, orario, stadio "
            "e partite incluse in DAZN.")
    corpo = f"""<article><div class="corpo">
<p class="occhiello">NFL · Stagione {e(n.stagione)}</p>
<h1>Calendario NFL in ora italiana</h1>
<p class="info">La week in corso e la prossima, giorno per giorno. Orari in ora italiana.</p>
{naviga(n, r, percorso)}
{"".join(blocchi)}
<p class="nota">In Italia tutte le partite NFL si vedono su DAZN con NFL Game Pass; il bollino «Inclusa in DAZN» segna quelle comprese anche negli abbonamenti DAZN Sports, Full e Family, quando DAZN le ha annunciate.</p>
</div></article>"""
    ld = ld_pagina(base, percorso, "CollectionPage", titolo, desc, mainEntity={
        "@type": "ItemList", "numberOfItems": len(eventi),
        "itemListElement": [{"@type": "ListItem", "position": k + 1, "item": evento_ld(n, p, base)}
                            for k, p in enumerate(eventi)]})
    return percorso, pagina(base, percorso, titolo, desc, corpo, ld, tipo_og="website", apri="#vista=partite",
                            fonti=FONTE_NFL + " · " + FONTE_TV)


def pagina_archivio(base, articoli, racconti, nomi):
    percorso = "archivio.html"
    voci_a = sorted(articoli, key=lambda a: a.get("pubblicato") or "", reverse=True)
    voci_r = sorted(racconti, key=lambda x: x.get("pubblicato") or "", reverse=True)

    def quando(x):
        p = (x.get("pubblicato") or "")[:10]
        return data_lunga(p) if re.match(r"\d{4}-\d\d-\d\d$", p) else ""

    def riga_a(a):
        lega = a.get("lega", "nfl")
        camp = "College football" if lega == "college" else "NFL"
        tipo = "Speciale" if a.get("tipo") == "speciale" else "Cronaca" if a.get("tipo") == "cronaca" else "Anteprima"
        sq = a.get("occhiello") or "" if a.get("tipo") == "speciale" else \
            f"{nomi.get((lega, a.get('ospite')), a.get('ospite'))} @ {nomi.get((lega, a.get('casa')), a.get('casa'))}"
        sett = f" · {a['turno']}" if a.get("turno") else f" · Week {a['settimana']}" if a.get("settimana") else ""
        q = quando(a)
        return (f'<li><a href="a/{e(a["id"])}.html">{e(a.get("titolo"))}</a>'
                f'<small>{tipo} · {camp}{e(sett)} · {e(sq)}{(" · " + e(q)) if q else ""}</small></li>')

    def riga_r(x):
        camp = "College football" if x.get("lega") == "college" else "NFL"
        q = quando(x)
        return (f'<li><a href="l/{e(x["id"])}.html">{e(x.get("titolo"))}</a>'
                f'<small>Leggende · {camp}{(" · " + e(x["anni"])) if x.get("anni") else ""}{(" · " + e(q)) if q else ""}</small></li>')

    titolo = "Archivio: articoli e racconti di PureStats"
    desc = (f"Tutti gli articoli di PureStats ({len(voci_a)} tra anteprime e cronache di NFL e college football) e i "
            f"{len(voci_r)} racconti delle Leggende, dal più recente.")
    corpo = f"""<article><div class="corpo">
<p class="occhiello">Archivio</p>
<h1>Articoli e racconti</h1>
<p class="info">Dal più recente. {len(voci_a)} articoli · {len(voci_r)} racconti delle Leggende.</p>
<nav class="naviga"><a href="nfl/calendario.html">Calendario NFL</a><a href="nfl/classifica.html">Classifica NFL</a><a href="chi-siamo.html">Chi siamo</a></nav>
<h2>Articoli</h2>
<ul class="elenco">{"".join(riga_a(a) for a in voci_a)}</ul>
<h2>Leggende</h2>
<ul class="elenco">{"".join(riga_r(x) for x in voci_r)}</ul>
</div></article>"""
    elementi = [base + f"a/{a['id']}.html" for a in voci_a] + [base + f"l/{x['id']}.html" for x in voci_r]
    ld = ld_pagina(base, percorso, "CollectionPage", titolo, desc, mainEntity={
        "@type": "ItemList", "numberOfItems": len(elementi),
        "itemListElement": [{"@type": "ListItem", "position": k + 1, "url": u} for k, u in enumerate(elementi)]})
    return percorso, pagina(base, percorso, titolo, desc, corpo, ld, tipo_og="website", apri="#vista=articoli")


def pagina_chi_siamo(base):
    percorso = "chi-siamo.html"
    titolo = "Chi siamo"
    desc = ("PureStats è un sito italiano di statistiche su NFL e college football: chi lo cura, da dove vengono i dati "
            "e come sono fatti gli articoli.")
    corpo = """<article><div class="corpo">
<p class="occhiello">PureStats</p>
<h1>Chi siamo</h1>
<p>PureStats è un sito italiano di statistiche sul football americano: la NFL e il college football. Lo cura
Valerio La Rocca, che ne è il titolare. Per scrivere: <a href="mailto:info@purestats.it">info@purestats.it</a>.</p>
<h2>Cosa trovi</h2>
<p>Risultati e calendario di ogni settimana con gli orari italiani, le classifiche, le statistiche di squadre e
giocatori partita per partita, il riassunto della giornata, anteprime e cronache delle partite più importanti e la
sezione Leggende, con i record e i racconti delle grandi storie del football. Il sito non chiede registrazioni e non
ha pubblicità.</p>
<h2>Da dove vengono i dati</h2>
<p>I dati della NFL (calendario, risultati, statistiche, azione per azione) vengono da
<a href="https://github.com/nflverse" rel="noopener">nflverse</a>, un progetto aperto distribuito con licenza
CC BY 4.0. Le medie, le classifiche e gli orari italiani sono calcolati da PureStats su questi dati. I numeri e le
carriere delle Leggende vengono dalle voci di Wikipedia (CC BY-SA), citate in ogni racconto; per i giocatori dal 1999
li confrontiamo con i dati di nflverse. Le foto degli stadi vengono da Wikimedia Commons, solo con licenze libere, e
ogni foto riporta autore e licenza. Le fonti del college football sono elencate nella pagina principale, in «Fonti e
condizioni d'uso». Gli stemmi delle squadre sono disegnati da PureStats con sigla e colori: il sito non usa i loghi
ufficiali.</p>
<h2>Come sono fatti gli articoli</h2>
<p>Anteprime e cronache sono scritte con l'aiuto di Claude, l'intelligenza artificiale di Anthropic, partendo da un
elenco di fatti preparato dai dati. Prima della pubblicazione ogni numero e ogni nome viene controllato su quei dati,
e le notizie (infortuni, cambi di formazione) sulle fonti citate: un articolo che contiene un numero o un nome che non
torna non viene pubblicato. Ogni articolo è firmato PureStats e porta la data di pubblicazione.</p>
<h2>Dove seguirci</h2>
<p>Il canale <a href="https://t.me/purestats1" rel="noopener">PureStats su Telegram</a> avvisa quando escono anteprime,
cronache, racconti e carte di 2187, e ogni mattina dei giorni di partita pubblica la guida alle partite NFL in TV in
Italia. Su <a href="https://www.instagram.com/purestats1/" rel="noopener">Instagram</a> e sulla
<a href="https://www.facebook.com/purestats" rel="noopener">pagina Facebook</a> escono le stesse cose in immagini: guida TV, carte e reel di 2187,
anteprime, cronache, risultati della settimana e la corsa ai playoff. Sul canale
<a href="https://www.youtube.com/@purestatsit" rel="noopener">YouTube di PureStats</a> escono i video e gli Shorts con Charlie.</p>
<h2>Charlie Ardenzi, il conduttore virtuale</h2>
<p>Nei reel i numeri della settimana li racconta <a href="charlie.html">Charlie Ardenzi</a>, il conduttore virtuale di
PureStats. Non è una persona reale: volto e voce sono creati con l'intelligenza artificiale e ogni video lo dichiara.
I copioni partono dagli stessi dati del sito e vengono controllati prima della pubblicazione.</p>
<h2>Dove trovare tutto</h2>
<p><a href="archivio.html">Archivio di articoli e racconti</a> · <a href="charlie.html">Charlie Ardenzi</a> · <a href="nfl/calendario.html">Calendario NFL in ora
italiana</a> · <a href="nfl/classifica.html">Classifica NFL</a> · <a href="privacy.html">Informativa privacy</a></p>
</div></article>"""
    ld = ld_pagina(base, percorso, "AboutPage", titolo + " · PureStats", desc, mainEntity={
        "@type": "Organization", "name": "PureStats", "url": base, "email": "info@purestats.it",
        "logo": base + "icona-512.png", "founder": {"@type": "Person", "name": "Valerio La Rocca"},
        "sameAs": ["https://t.me/purestats1", "https://www.instagram.com/purestats1/", "https://www.facebook.com/purestats", "https://www.youtube.com/@purestatsit"]})
    return percorso, pagina(base, percorso, titolo, desc, corpo, ld, tipo_og="website", apri="")


CHARLIE_STILE = """<style>
.ch-eroe{position:relative;border-radius:16px;overflow:hidden;border:1px solid var(--bordo);margin:0 0 18px}
.ch-eroe img{display:block;width:100%;height:auto;aspect-ratio:4/5;max-height:620px;object-fit:cover;object-position:50% 20%}
.ch-eroe .ai{position:absolute;left:12px;top:12px;background:rgba(0,0,0,.62);color:#fff;font:600 12px Inter,sans-serif;
 letter-spacing:.03em;padding:6px 10px;border-radius:999px}
.ch-eroe .nome{position:absolute;left:0;right:0;bottom:0;padding:80px 20px 18px;background:linear-gradient(transparent,rgba(5,8,18,.92))}
.ch-eroe .nome p{margin:0;color:#EF4444;font:700 12px Inter,sans-serif;letter-spacing:.12em;text-transform:uppercase}
.ch-eroe .nome h1{margin:2px 0 0;color:#fff;font-size:46px;line-height:1}
.trasp{border:1px solid var(--bordo);border-left:4px solid var(--acc);border-radius:12px;padding:12px 14px;font-size:15px;margin:0 0 18px;background:var(--carta)}
.trasp b{display:block;color:var(--acc);font-size:12px;letter-spacing:.1em;text-transform:uppercase;margin-bottom:2px}
.ch-campo{display:block;width:100%;height:auto;border-radius:14px;border:1px solid var(--bordo);margin:4px 0 16px;aspect-ratio:4/3;object-fit:cover;object-position:50% 30%}
.fa{list-style:none;padding:0;margin:0 0 8px;display:grid;gap:10px}
.fa li{background:var(--carta);border:1px solid var(--bordo);border-radius:12px;padding:12px 14px;font-size:15px}
.fa li b{display:block;font-family:"Barlow Condensed",Inter,sans-serif;font-size:20px;text-transform:uppercase}
.citaz{font:800 28px/1.1 "Barlow Condensed",Inter,sans-serif;text-transform:uppercase;margin:6px 0 14px}
.citaz span{color:var(--acc)}
.corpo a.reel,.reel{display:flex;gap:14px;align-items:center;background:var(--carta);border:1px solid var(--bordo);border-radius:12px;padding:10px;text-decoration:none;color:var(--testo);margin:0 0 10px}
.reel img{width:84px;aspect-ratio:9/16;object-fit:cover;border-radius:8px;flex:none}
.reel small{display:block;color:var(--tenue);font-size:13px}
.reel b{display:block;font-size:16px;line-height:1.3}
.reel>span{min-width:0;flex:1}
.reel-dove{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.reel-dove a{display:inline-flex;align-items:center;gap:6px;padding:6px 10px;border-radius:9px;background:var(--fondo,rgba(127,127,127,.12));color:var(--testo);text-decoration:none;font-size:13px;font-weight:700}
.reel-dove svg{width:17px;height:17px;color:var(--sc)}
.reel-dove a:hover{background:var(--sc);color:#fff}.reel-dove a:hover svg{color:#fff}
.soc-ig{--sc:#E1306C}.soc-fb{--sc:#1877F2}.soc-yt{--sc:#FF0000}
.reel-art{display:inline-block;margin:-2px 0 16px 4px;font-weight:700;font-size:15px;color:var(--testo);text-decoration:none}
.dove{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}
.dove a{flex:1;min-width:100px;text-align:center;padding:12px;border-radius:10px;background:var(--carta);border:1px solid var(--bordo);color:var(--testo);text-decoration:none;font-weight:700}
.dove a:hover{border-color:var(--acc)}
</style>"""


def pagina_charlie(base):
    """Charlie Ardenzi (29/11/2026, scelta di Valerio): chi è il conduttore virtuale dei reel, sempre dichiarato come
    personaggio creato con AI. Reel e collegamenti da docs/charlie/charlie.json (senza file: pagina senza reel)."""
    percorso = "charlie.html"
    try:
        dati = leggi_json(os.path.join(DOCS, "charlie", "charlie.json"))
    except (OSError, ValueError) as err:
        print(f"Avviso: charlie/charlie.json non letto ({err}): la pagina di Charlie esce senza reel.")
        dati = {}
    reel = [r for r in (dati.get("reel") or []) if r.get("titolo") and r.get("url")][:6]

    def link_articolo(r):
        """Dove continua sul sito (02/12/2026, Valerio): pagina statica del racconto o dell'articolo, o una pagina del sito."""
        a = r.get("articolo") or {}
        if a.get("leggenda"):
            return f"l/{a['leggenda']}.html"
        if a.get("articolo"):
            return f"a/{a['articolo']}.html"
        if a.get("vista"):                # 30/12/2026: elenco degli articoli di un campionato
            return f"./#vista={a['vista']}&lega={a.get('lega') or 'nfl'}"
        return a.get("pagina") or ""

    def data_r(r):
        d = r.get("data") or ""
        return data_lunga(d) if re.match(r"\d{4}-\d\d-\d\d$", d) else ""

    ICO = {k: d for k, n, u, d in SOCIAL}

    def guarda(r):
        """Le piattaforme dove si vede il reel (09/12/2026, Valerio): un bottone per ognuna, solo se c'è il link."""
        dove = [("ig", "Instagram", r.get("url")), ("yt", "YouTube", r.get("youtube")), ("fb", "Facebook", r.get("facebook"))]
        return '<span class="reel-dove">' + "".join(
            f'<a class="soc-{k}" href="{e(u)}" target="_blank" rel="noopener" aria-label="Guarda su {n}">'
            f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{ICO[k]}</svg><span>{n}</span></a>'
            for k, n, u in dove if u) + '</span>'

    righe = "".join(
        f'<div class="reel"><img src="{e(r.get("copertina") or "charlie/quadrato.jpg")}" '
        f'alt="Copertina del reel: {e(r["titolo"])}" loading="lazy"><span><small>{e(r.get("occhiello") or "Reel")}'
        f'{(" · " + e(data_r(r))) if data_r(r) else ""}</small><b>{e(r["titolo"])}</b>{guarda(r)}</span></div>'
        + (f'<a class="reel-art" href="{e(link_articolo(r))}">{e((r.get("articolo") or {}).get("testo") or "Leggi su PureStats")} →</a>'
           if link_articolo(r) else "")
        for r in reel)
    titolo = "Charlie Ardenzi, il conduttore virtuale di PureStats"
    desc = ("Chi è Charlie Ardenzi, il conduttore virtuale che racconta nei reel di PureStats i numeri della NFL e del "
            "college football: un personaggio creato con AI, dichiarato in ogni video.")
    corpo = CHARLIE_STILE + f"""<div class="ch-eroe"><img src="charlie/ritratto.jpg" width="864" height="1080"
alt="Charlie Ardenzi, conduttore virtuale di PureStats (immagine creata con AI)">
<span class="ai">Personaggio creato con AI</span>
<div class="nome"><p>Il conduttore virtuale di PureStats</p><h1>Charlie Ardenzi</h1></div></div>
<article><div class="corpo">
<p>Ogni settimana racconta in mezzo minuto i numeri della NFL e del college football: i risultati che contano, i
record, le storie dietro le partite. Lo trovi nei reel di PureStats su Instagram e Facebook.</p>
<div class="trasp"><b>Trasparenza</b>Charlie non è una persona reale: volto e voce sono creati con l'intelligenza
artificiale e ogni video lo dichiara. I numeri che racconta invece sono veri: sono gli stessi che trovi su PureStats,
con le loro fonti.</div>
<h2>La sua storia</h2>
<img class="ch-campo" src="charlie/campo.jpg" width="864" height="1072" loading="lazy"
alt="Charlie a bordo campo con un pallone da football (immagine creata con AI)">
<p>Nella sua storia Carlo «Charlie» Ardenzi ha 31 anni ed è cresciuto con un pallone ovale in mano: giocava
ricevitore. A 22 anni un infortunio al ginocchio gli ha tolto il campo, non la passione. È ripartito dai numeri: ha
studiato statistica e ha scoperto che ogni partita nasconde una storia che i dati sanno raccontare.</p>
<p class="nota">È una storia immaginaria: le persone, le squadre e le città della sua vita non esistono.</p>
<h2>Cosa fa</h2>
<ul class="fa">
<li><b>Il video della week</b>Il lunedì il riepilogo della week appena giocata, il giovedì la presentazione della prossima.</li>
<li><b>I numeri che sorprendono</b>Record, serie, curiosità che non trovi nei riassunti.</li>
<li><b>Le leggende</b>Le grandi storie del football raccontate con i dati.</li>
</ul>
<h2>In cosa crede</h2>
<p class="citaz">«Il talento si allena,<br><span>come il fisico.»</span></p>
<p>Studia prima di parlare, rispetta avversari e arbitri, non urla e non esagera: lascia parlare i numeri. Non fa
testimonianze e non promuove prodotti per dimagrire né integratori.</p>
<h2>Perché un conduttore virtuale</h2>
<p>PureStats è un progetto piccolo e indipendente. Charlie ci permette di raccontare i numeri in video ogni settimana
senza uno studio televisivo. Non lo facciamo passare per una persona vera: lo diciamo in ogni video, in ogni
descrizione e in questa pagina, come chiedono le regole europee sui contenuti creati con l'intelligenza artificiale.
I copioni partono dai dati del sito e vengono controllati prima di ogni pubblicazione.</p>
{('<h2>Gli ultimi video</h2>' + righe) if righe else ''}
<h2>Dove vederlo</h2>
<div class="dove"><a href="https://www.instagram.com/purestats1/" rel="noopener">Instagram</a><a
href="https://www.facebook.com/purestats" rel="noopener">Facebook</a><a href="https://www.youtube.com/@purestatsit" rel="noopener">YouTube</a><a href="https://t.me/purestats1" rel="noopener">Telegram</a></div>
<p class="nota">Immagini di Charlie create con AI · copioni e dati di PureStats.</p>
</div></article>"""
    ld = ld_pagina(base, percorso, "WebPage", titolo, desc, primaryImageOfPage=base + "charlie/ritratto.jpg")
    return percorso, pagina(base, percorso, titolo, desc, corpo, ld, immagine=base + "charlie/anteprima.jpg",
                            tipo_og="website", apri="")


# ---------- «Chi non gioca i bowl» (17/12/2026, Valerio): assenze confermate, aggiornate ogni giorno ----------
ASSENZE_STILE = """<style>
.as-testa{padding-top:18px}.as-testa .ar-torna{display:inline-block;font:600 14px Inter,sans-serif;color:var(--tenue);text-decoration:none;margin:0 0 14px}.as-testa h1{font:800 36px/1.05 "Barlow Condensed",sans-serif;margin:4px 0 10px}.as-int{font-size:16px;color:var(--tenue);margin:0 0 14px}.as-agg{font-size:14px;color:var(--tenue);margin:0 0 16px}
.as-f{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 20px}.as-f button{font:600 14px Inter,sans-serif;padding:9px 14px;border:0;border-radius:10px;background:color-mix(in srgb,var(--tenue) 16%,transparent);color:var(--testo);cursor:pointer}
.as-f button[aria-pressed=true]{background:#C8102E;color:#fff}
.as-b{background:var(--carta);border:1px solid var(--bordo);border-radius:14px;padding:16px 16px 4px;margin:0 0 16px}
.as-b h2{font:800 24px/1.1 "Barlow Condensed",sans-serif;margin:0}.as-q{font-size:14px;color:var(--tenue);margin:4px 0 12px}
.as-s{display:flex;align-items:center;gap:10px;font:700 16px Inter,sans-serif;border-top:1px solid var(--bordo);padding:12px 0 4px}.as-s .st,.as-s .st svg{width:30px;height:30px;display:block}
.as-r{display:flex;justify-content:space-between;gap:10px;align-items:center;padding:7px 0 7px 40px}.as-t:last-child .as-r:last-child{padding-bottom:14px}
.as-r b{display:block;font-size:16px;line-height:1.3;font-weight:600}.as-r small{display:block;font-size:13.5px;line-height:1.35;color:var(--tenue)}
.as-m{font:700 12px/1.2 Inter,sans-serif;padding:6px 9px;border-radius:8px;white-space:nowrap}
.as-m.inf{background:#B4232F;color:#fff}.as-m.portal{background:#E5A50A;color:#1B1400}.as-m.draft{background:#2563EB;color:#fff}.as-m.altro{background:#5B6476;color:#fff}
.as-fatti{font:800 26px "Barlow Condensed",sans-serif;margin:28px 0 12px}.as-fine{font-size:14px;color:var(--tenue)}[hidden]{display:none!important}
</style>"""
ASSENZE_SCRIPT = """<script>(function(){var b=[].slice.call(document.querySelectorAll(".as-f button"));b.forEach(function(x){x.onclick=function(){b.forEach(function(y){y.setAttribute("aria-pressed",y===x)});var k=x.dataset.m;document.querySelectorAll(".as-b").forEach(function(s){var v=0;s.querySelectorAll(".as-r").forEach(function(r){r.hidden=!!k&&r.dataset.m!==k;if(!r.hidden)v++});s.querySelectorAll(".as-t").forEach(function(t){t.hidden=![].some.call(t.querySelectorAll(".as-r"),function(r){return !r.hidden})});s.hidden=!v});document.querySelectorAll(".as-gruppo").forEach(function(g){g.hidden=![].some.call(g.querySelectorAll(".as-b"),function(s){return !s.hidden})})}})})();</script>"""


def _quando_bowl(p):
    d, o = datetime.strptime(p["dataIt"], "%Y-%m-%d"), p.get("oraIt") or ""
    if o and o < "07:00":       # la notte italiana: si dicono tutti e due i giorni
        a = d - timedelta(days=1)
        return (f"Notte tra {GIORNI[a.weekday()]} {a.day} e {GIORNI[d.weekday()]} {d.day} {MESI[d.month - 1]}, "
                f"ore {int(o[:2])}{o[2:]}")
    return f"{GIORNI[d.weekday()].capitalize()} {d.day} {MESI[d.month - 1]}" + (f", ore {o}" if o else "")


def pagina_assenze(base):
    """docs/bowl-assenze.html da data/bowl_assenze.json; i bowl già giocati vanno in fondo. Le fonti non si mostrano."""
    import bowl_assenze as BA
    d = leggi_json(str(BA.DATI))
    st = Stemmi(leggi_json(os.path.join(DOCS, "stemmi.json")).get("college"))
    ordine = {"inf": 0, "draft": 1, "portal": 2, "altro": 3}
    gruppi, n, usate = {False: "", True: ""}, 0, set()
    for p in BA.bowl():
        sezione = ""
        for s in (p["ospite"], p["casa"]):
            voci = sorted(d["squadre"].get(s, []), key=lambda x: (x["ruolo"] != "Quarterback", ordine[x["motivo"]]))
            if not voci:
                continue
            usate.add(s)
            n += len(voci)
            righe = "".join(
                f'<div class="as-r" data-m="{x["motivo"]}"><div><b>{e(x["nome"])}</b><small>{e(x["ruolo"])}'
                + (f" · {e(x['dettaglio'])}" if x.get("dettaglio") else "")
                + f'</small></div><span class="as-m {x["motivo"]}">{BA.MOTIVI[x["motivo"]]}</span></div>' for x in voci)
            sezione += f'<div class="as-t"><div class="as-s">{st.svg(s)}{e(s)}</div>{righe}</div>'
        if sezione:
            gruppi[p["giocato"]] += (f'<section class="as-b"><h2>{e(p["nomeBowl"])}</h2><p class="as-q">{e(p["ospite"])} - '
                                     f'{e(p["casa"])}<br>{_quando_bowl(p)}</p>{sezione}</section>')
    for s in set(d["squadre"]) - usate:
        print(f"Avviso: {s} è in bowl_assenze.json ma non ha un bowl in data_college.json: saltata.")
    q = datetime.fromisoformat(d["aggiornato"])
    filtri = "".join(f'<button type="button" data-m="{k}" aria-pressed="{"false" if k else "true"}">{v}</button>'
                     for k, v in (("", "Tutti"), ("inf", "Infortunio"), ("draft", "Draft NFL"), ("portal", "Cambio università")))
    titolo = "Chi non gioca i bowl 2026"
    desc = ("I giocatori che saltano i bowl del college football 2026: infortuni, Draft NFL e cambio università. "
            "Lista aggiornata ogni giorno.")
    corpo = f"""{ASSENZE_STILE}<div class="as-testa"><a class="ar-torna" href="./#articolo=2026_bowl_speciale">← Speciale Bowl Game</a>
<p class="occhiello">Bowl Game 2026</p><h1>Chi non gioca i bowl</h1>
<p class="as-int">Titolari e riserve che saltano il bowl della loro squadra: perché sono infortunati, perché si preparano al Draft NFL o perché cambiano università.</p>
<p class="as-agg">Aggiornato {GIORNI[q.weekday()]} {q.day} {MESI[q.month - 1]} · {n} assenze confermate</p></div>
<div class="as-f" role="group" aria-label="Motivo">{filtri}</div>
<div class="as-gruppo">{gruppi[False]}</div>
{f'<div class="as-gruppo"><h2 class="as-fatti">Già giocati</h2>{gruppi[True]}</div>' if gruppi[True] else ""}
<p class="as-fine">Ci sono solo assenze confermate da squadre, allenatori o giocatori; «Non gioca» vuol dire che il motivo non è stato comunicato. Chi è in dubbio non è in elenco. La lista si aggiorna ogni giorno.</p>
{ASSENZE_SCRIPT}"""
    return "bowl-assenze.html", pagina(base, "bowl-assenze.html", titolo, desc, corpo,
                                       ld_pagina(base, "bowl-assenze.html", "WebPage", titolo, desc),
                                       base + "articoli/speciali/bowl_2026_v2.jpg", "website",
                                       apri="#vista=articoli&lega=college")


def con_data(percorso, testo, oggi):
    """Mette la data di modifica: quella del file già scritto se il contenuto è identico, altrimenti oggi."""
    vecchio_file = os.path.join(DOCS, percorso)
    if os.path.exists(vecchio_file):
        with open(vecchio_file, encoding="utf-8") as f:
            vecchio = f.read()
        m = re.search(r'"dateModified": "(\d{4}-\d\d-\d\d)"', vecchio)
        if m and metti_data(testo, m.group(1)) == vecchio:
            return vecchio, m.group(1)
        # solo la grafica è cambiata (stile o testata, 25/11/2026): si scrive la pagina nuova ma la data resta
        if m and senza_grafica(metti_data(testo, m.group(1))) == senza_grafica(vecchio):
            return metti_data(testo, m.group(1)), m.group(1)
    return metti_data(testo, oggi), oggi


def senza_grafica(testo):
    """Il testo della pagina senza <style>, <header> e <footer>: serve a non cambiare la data quando cambia solo l'aspetto."""
    # anche il piede (collegamenti del sito, come il canale Telegram dal 28/11/2026): non è contenuto della pagina
    testo = re.sub(r"<footer\b.*?</footer>", "", testo, flags=re.S)
    return re.sub(r"<header\b.*?</header>", "", re.sub(r"<style>.*?</style>", "", testo, flags=re.S), flags=re.S)


def metti_data(testo, data):
    g = datetime.strptime(data, "%Y-%m-%d")
    return testo.replace(SEGNAPOSTO_IT, f"{g.day:02d}/{g.month:02d}/{g.year}").replace(SEGNAPOSTO, data)


def pagine_nuove(base, indice, racconti, nomi):
    """Tutte le pagine nuove come lista (percorso, testo con segnaposto della data)."""
    pagine = [pagina_archivio(base, indice, racconti, nomi), pagina_chi_siamo(base), pagina_charlie(base)]
    if os.path.exists(os.path.join(os.path.dirname(DOCS), "data", "bowl_assenze.json")):
        pagine.append(pagina_assenze(base))
    try:
        n = DatiNFL(indice)
    except (FileNotFoundError, json.JSONDecodeError) as err:
        raise SystemExit(f"Fermato: data_nfl.json non leggibile ({err}); nessun file è stato cambiato.")
    if not n.partite:
        raise SystemExit("Fermato: data_nfl.json non ha partite della stagione in corso; nessun file è stato cambiato.")
    for w in n.con_pagina:
        pagine.append(pagina_week(base, n, w))
    for sig in sorted(n.squadre):
        pagine.append(pagina_squadra(base, n, sig))
    pagine.append(pagina_classifica(base, n))
    pagine.append(pagina_calendario(base, n))
    print(f"Pagine NFL: stagione {n.stagione}, {len(n.con_pagina)} week (in corso: {n.in_corso}), "
          f"{len(n.squadre)} squadre, classifica e calendario.")
    return pagine


def controlla(testo, dove):
    m = VIETATE.search(testo)
    if m:
        raise SystemExit(f"Fermato: «{m.group(0)}» in {dove}. Le pagine pubbliche non devono contenere "
                         "termini della parte privata o delle scommesse; nessun file è stato cambiato.")


def main():
    base = base_sito()
    nomi = nomi_squadre()
    oggi = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    indice = leggi_json(os.path.join(DOCS, "articoli", "indice.json"))
    racconti = leggi_json(os.path.join(DOCS, "leggende", "racconti.json")).get("racconti") or []

    tmp = tempfile.mkdtemp(prefix="pagine_")
    try:
        os.makedirs(os.path.join(tmp, "a"))
        os.makedirs(os.path.join(tmp, "l"))
        url_sitemap = [(base + "privacy.html", None)]

        for voce in indice:
            percorso = os.path.join(DOCS, "articoli", voce["id"] + ".json")
            if not os.path.exists(percorso):
                print(f"Avviso: {voce['id']} è nell'indice ma il file manca, saltato.")
                continue
            a = leggi_json(percorso)
            testo = pagina_articolo(base, a, nomi, leggi_json(os.path.join(DOCS, "stemmi.json")))
            controlla(" ".join([a.get("titolo") or ""] + (a.get("paragrafi") or [])), f"articolo {a['id']}")
            with open(os.path.join(tmp, "a", a["id"] + ".html"), "w", encoding="utf-8") as f:
                f.write(testo)
            url_sitemap.append((base + f"a/{a['id']}.html", (a.get("aggiornato") or a.get("pubblicato") or oggi)[:10]))

        for r in racconti:
            controlla(" ".join([r.get("titolo") or ""] + (r.get("paragrafi") or [])), f"racconto {r['id']}")
            with open(os.path.join(tmp, "l", r["id"] + ".html"), "w", encoding="utf-8") as f:
                stessa = [x["id"] for x in racconti if (x.get("lega") or "nfl") == (r.get("lega") or "nfl")]
                f.write(pagina_racconto(base, r, stessa.index(r["id"]) + 1))
            url_sitemap.append((base + f"l/{r['id']}.html", (r.get("pubblicato") or "")[:10] or None))

        # pagine nuove (25/11/2026): la data cambia solo se il contenuto è cambiato
        nuove = pagine_nuove(base, indice, racconti, nomi)
        for percorso, testo in nuove:
            controlla_nuova(testo, percorso)
            testo, data = con_data(percorso, testo, oggi)
            dest = os.path.join(tmp, percorso)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "w", encoding="utf-8") as f:
                f.write(testo)
            url_sitemap.append((base + percorso, data))
        # pagina principale: la data più recente fra le pagine (niente data nuova a ogni giro)
        url_sitemap.insert(0, (base, max(d for _, d in url_sitemap if d)))

        righe = "\n".join(f"  <url><loc>{html.escape(u)}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>"
                          for u, d in url_sitemap)
        with open(os.path.join(tmp, "sitemap.xml"), "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + righe + "\n</urlset>\n")
        with open(os.path.join(tmp, "robots.txt"), "w", encoding="utf-8") as f:
            f.write("User-agent: *\nAllow: /\n\nSitemap: " + base + "sitemap.xml\n")
        with open(os.path.join(tmp, "404.html"), "w", encoding="utf-8") as f:
            f.write(pagina_404(base))

        # tutto pronto: si sostituiscono le cartelle e i file
        for cartella in ("a", "l", "nfl"):
            dest = os.path.join(DOCS, cartella)
            if os.path.isdir(dest):
                shutil.rmtree(dest)
            shutil.move(os.path.join(tmp, cartella), dest)
        for nome in ("sitemap.xml", "robots.txt", "404.html", "archivio.html", "chi-siamo.html", "charlie.html", "bowl-assenze.html"):
            if os.path.exists(os.path.join(tmp, nome)):
                shutil.move(os.path.join(tmp, nome), os.path.join(DOCS, nome))
        cambiate = sum(1 for _, d in url_sitemap[1:] if d == oggi)
        print(f"Pagine statiche: {len(url_sitemap) - 1} ({len(indice)} articoli in indice, {len(racconti)} racconti, "
              f"{len(nuove)} pagine nuove di cui {sum(1 for p, _ in nuove if p.startswith('nfl/'))} NFL), base {base}. "
              f"Con data di oggi nella sitemap: {cambiate}.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
