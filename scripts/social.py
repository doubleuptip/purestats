"""Contenuti per Instagram e Facebook (PureStats, dal 28/11/2026, scelta di Valerio).

Prepara le immagini (1080×1350) e i reel dai dati PUBBLICI del sito e le mette in una coda; il server le propone a
Valerio su Telegram e le pubblica solo dopo il suo ✅ (server/purestats_social.py). Niente scommesse, niente Charlie,
niente linee: solo i dati che il sito mostra a tutti.

Contenuti (una volta ciascuno, chiave in «fatti»):
  guida|<data>            guida «NFL in TV in Italia» dalle 9 di oggi alle 9 di domani (giorni con partite)
  carte|<data>            le carte 2187 uscite oggi (fronte e retro) + reel della prima carta (8 secondi, si gira)
  leggenda|<id>           racconto nuovo delle Leggende (copertina, numeri, grafico, chiusura)
  anteprima|<id>          anteprima NFL nuova (copertina con lo stadio, chi c'è in campo, meteo e link)
  cronaca|<id>            cronaca NFL nuova (risultato, protagonisti)
  speciale|<id>           presentazione dei bowl; anteprime e cronache dei bowl college come quelle NFL (15/12/2026)
  risultati|<st>|<week>   risultati di una week NFL completa (copertina, punteggi, migliori)
  accadde|<data>          accadde oggi (partita più importante della data dal 1999)
  corsa|<st>|<week>       corsa ai playoff, 5 slide «Campo» (01/01/2027): solo con data/playoff_ufficiale.json aggiornato e finché
                          c'è qualcosa da decidere
  tabellone|<st>|<week>   tabellone «Biglietti»: solo se playoff_ufficiale.json ha "tabellone": true
  draft|<data>            Draft 2027 «Lavagna»: solo se esiste data/draft/<data di oggi>.json

Uso:  python3 scripts/social.py <cartella del ramo «social»> [--prova]
Il workflow social.yml porta la cartella del ramo «social» (coda.json + file degli ultimi 7 giorni), lancia lo
script e ripubblica il ramo da zero (un solo commit: la storia non cresce). Con --prova rifà tutto in /tmp senza
guardare «fatti». Solo Chrome senza finestra e ffmpeg (presenti sui server di GitHub), libreria standard Python.
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pagine_statiche import Stemmi, VIETATE_NUOVE  # noqa: E402
import caroselli as K  # noqa: E402
import caroselli_nfl as N  # noqa: E402
import caroselli_2027 as Z  # noqa: E402

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(RADICE, "docs")
ROMA, EST = ZoneInfo("Europe/Rome"), ZoneInfo("America/New_York")
ADESSO = (datetime.fromisoformat(os.environ["SOCIAL_ADESSO"]) if os.environ.get("SOCIAL_ADESSO")   # prove
          else datetime.now(timezone.utc))
OGGI = ADESSO.astimezone(ROMA).date()
GIORNI_TENUTI = 7                         # file sul ramo «social»; le chiavi in «fatti» restano 60 giorni
SITO = "https://purestats.it"           # didascalie: link diretto (Facebook); su Instagram il server lo cambia in «link in bio» (19/12/2026)
FIRMA_AI = "Personaggio immaginario · immagine creata con AI"
ORO = "#E8B64C"
GIORNI = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
        "novembre", "dicembre"]
LOGO = ('<svg class="logo" viewBox="84 96 350 272"><g fill="#F5F7FB"><rect x="110" y="285" width="44" height="51" rx="5"/>'
        '<rect x="174" y="248" width="44" height="88" rx="5"/><rect x="302" y="164" width="44" height="172" rx="5"/>'
        '<rect x="90" y="344" width="337" height="16" rx="5"/></g><g fill="#EF4444" stroke="#EF4444">'
        '<rect x="238" y="208" width="44" height="128" rx="5"/><rect x="366" y="104" width="44" height="232" rx="5"/>'
        '<polyline points="95,172 133,172 150,147 170,190 190,116 210,186 228,162 258,162" fill="none" stroke-width="13" '
        'stroke-linejoin="round" stroke-linecap="round"/><circle cx="262" cy="163" r="13"/></g></svg>')
K.LOGO = LOGO
e = lambda x: html.escape(str(x))


def leggi(percorso, vuoto=None):
    try:
        with open(os.path.join(R, percorso), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as x:
        print(f"{percorso} non letto ({x}): i contenuti che ne dipendono saltano questo giro")
        return vuoto


D = leggi("data_nfl.json", {}) or {}
H = leggi("home_nfl.json", {}) or {}
_STEMMI = leggi("stemmi.json", {}) or {}
ST = Stemmi(_STEMMI.get("nfl"))
ST_COLLEGE = Stemmi(_STEMMI.get("college"))
Z.LOGO, Z.ST, Z.COL = LOGO, ST, _STEMMI.get("nfl") or {}
NOMI = {k: v.get("breve") or k for k, v in (D.get("loghi") or {}).items()}


def nome(s):
    return NOMI.get(s) or s


Z.NOME = nome


def quando(data_it):
    d = datetime.strptime(data_it, "%Y-%m-%d")
    return f"{GIORNI[d.weekday()]} {d.day} {MESI[d.month - 1]}"


def inizio(p):
    try:
        return datetime.fromisoformat(f"{p['data']}T{p.get('ora') or '13:00'}").replace(tzinfo=EST).astimezone(timezone.utc)
    except (KeyError, ValueError):
        return None


def stemma(s, px, lega="nfl"):
    return (ST_COLLEGE if lega == "college" else ST).svg(s).replace('class="st"', f'class="st" style="width:{px}px;height:{px}px"')


# ------------------------------------------------------------------ impaginazione e foto
BASE = """<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="file://%s/font/font.css"><style>
*{margin:0;padding:0;box-sizing:border-box}
body{width:%dpx;height:%dpx;overflow:hidden;background:#0B0F1A;color:#F5F7FB;font-family:Inter,sans-serif;position:relative}
.testa{position:absolute;top:0;left:0;right:0;display:flex;align-items:center;gap:16px;padding:44px 64px 0}
.logo{width:62px;height:48px}.marca{font:800 34px 'Barlow Condensed';letter-spacing:2px}.marca i{font-style:normal;color:#EF4444}
.etic{margin-left:auto;font:700 20px Inter;letter-spacing:3px;color:#A3ADC2;text-transform:uppercase}
.piede{position:absolute;left:64px;right:64px;bottom:48px;display:flex;justify-content:space-between;align-items:center;
 font:700 22px Inter;letter-spacing:2px;color:#A3ADC2;text-transform:uppercase}.piede b{color:#F5F7FB}
.piede .pag{display:flex;gap:8px}.piede .pag span{width:12px;height:12px;border-radius:6px;background:#232C42}
.piede .pag span.on{background:#EF4444;width:34px}
h1{font:800 104px/0.92 'Barlow Condensed';text-transform:uppercase;letter-spacing:1px}
.rosso{color:#EF4444}.sotto{font:600 30px/1.35 Inter;color:#A3ADC2}
.st{display:inline-block;width:64px;height:64px}.st svg{width:100%%;height:100%%}
%s</style></head><body>%s</body></html>"""


def testata(etichetta, colore=""):
    st = f' style="color:{colore}"' if colore else ""
    return f'<div class="testa">{LOGO}<div class="marca">PURE<i>STATS</i></div><div class="etic"{st}>{e(etichetta)}</div></div>'


def piede(n, tot):
    pag = "".join(f'<span class="{"on" if i == n else ""}"></span>' for i in range(1, tot + 1)) if tot > 1 else ""
    return f'<div class="piede"><div><b>purestats.it</b> · link in bio</div><div class="pag">{pag}</div></div>'


def chrome():
    for n in ("google-chrome", "chromium", "chromium-browser"):
        if shutil.which(n):
            return n
    sys.exit("Chrome non trovato: serve per fotografare le immagini")


def assicura_ffmpeg():
    """I server di GitHub (Ubuntu 24.04) non hanno più ffmpeg: si installa solo nei giri che preparano qualcosa."""
    if shutil.which("ffmpeg"):
        return True
    if os.environ.get("GITHUB_ACTIONS"):
        print("ffmpeg mancante: lo installo")
        subprocess.run("sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg >/dev/null", shell=True, check=True, timeout=600)
        return bool(shutil.which("ffmpeg"))
    return False


def fotografa(destinazione, css, corpo, larghezza=1080, altezza=1350):
    """Una pagina HTML → JPEG alla massima qualità (29/11/2026, Valerio): Chrome disegna al doppio della risoluzione in
    PNG, ffmpeg riduce con Lanczos (testi e stemmi più nitidi) e salva JPEG qualità massima senza sottocampionare il
    colore (il rosso dei titoli resta pulito anche dopo la ricompressione di Instagram). Senza ffmpeg: JPEG di Chrome."""
    with tempfile.TemporaryDirectory() as t:
        sorgente, png = os.path.join(t, "p.html"), os.path.join(t, "p.png")
        with open(sorgente, "w", encoding="utf-8") as f:
            f.write(BASE % (R, larghezza, altezza, css, corpo))
        doppio = assicura_ffmpeg()
        if not doppio:
            png = os.path.join(t, "p.jpeg")
        r = subprocess.run([chrome(), "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                            "--allow-file-access-from-files", f"--window-size={larghezza},{altezza}",
                            f"--force-device-scale-factor={2 if doppio else 1}",
                            "--run-all-compositor-stages-before-draw", "--virtual-time-budget=4000", "--screenshot=" + png, "file://" + sorgente],
                           capture_output=True, text=True, timeout=120)
        if not os.path.exists(png) or os.path.getsize(png) < 15000:
            raise RuntimeError(f"Chrome non ha prodotto {os.path.basename(destinazione)}: {r.stderr[-300:]}")
        if not doppio:
            shutil.move(png, destinazione)
            return
        jpg = os.path.join(t, "p.jpg")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", png, "-vf", f"scale={larghezza}:{altezza}:flags=lanczos",
                        "-pix_fmt", "yuvj444p", "-q:v", "1", jpg], check=True, timeout=120)
        if os.path.getsize(jpg) > 7_500_000:              # Instagram accetta immagini fino a 8 MB
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", png, "-vf", f"scale={larghezza}:{altezza}:flags=lanczos",
                            "-pix_fmt", "yuvj444p", "-q:v", "3", jpg], check=True, timeout=120)
        shutil.move(jpg, destinazione)


# ------------------------------------------------------------------ contenuti
class Voce:
    """Un contenuto da proporre: chiave unica, slide da fotografare, didascalia, scadenza."""

    def __init__(self, chiave, tipo, titolo, scade, didascalia, ai=False):
        self.chiave, self.tipo, self.titolo, self.scade, self.didascalia, self.ai = chiave, tipo, titolo, scade, didascalia, ai
        self.slide = []          # (css, corpo)
        self.video = None        # funzione(destinazione)
        self.grafica = 1         # se cresce, un contenuto già in coda e non scaduto si rifà con la stessa chiave

    def aggiungi(self, s):
        """Una slide dei caroselli: None = dati mancanti, la slide salta. Instagram accetta al massimo 10 immagini."""
        if s and len(self.slide) < 9:
            self.slide.append(s)

    def cartella(self):
        return re.sub(r"[^A-Za-z0-9_-]+", "_", self.chiave) + (f"_g{self.grafica}" if self.grafica > 1 else "")


def tag(*t):
    return " ".join("#" + x for x in t[:5])          # Instagram: al massimo 5 hashtag


# Contenuti che Valerio ha scartato su Telegram e poi ha voluto di nuovo, rifatti: il server non ripropone mai una chiave già
# scartata, quindi serve una chiave nuova (chiave → coda da aggiungere).
# 30/12/2026: anche le anteprime (Louisville-Auburn e Penn State-Kentucky preparate prima della grafica). La didascalia comincia in modo
# diverso, perché il server non ripubblica su Instagram un testo uguale a uno degli ultimi 3 giorni.
RIPROPOSTI = {"guida|2026-12-17": "|b", "anteprima|2026_01_Louisville_Auburn_anteprima": "|b",
              "anteprima|2026_01_Penn-State_Kentucky_anteprima": "|b"}


# Guida TV: nero e giallo (17/12/2026, Valerio), diversa da tutti gli altri post. Nessun logo del canale, solo il nome scritto.
NERO_TV, GIALLO_TV = "#0A0A0A", "#F7FF1A"


def testata_tv(et):
    logo = LOGO.replace("#F5F7FB", "#FFFFFF").replace("#EF4444", GIALLO_TV).replace('class="logo"', 'style="width:66px;height:51px"')
    return K.box(64, 48, 952, f'<div style="display:flex;align-items:center;gap:16px">{logo}<div style="{K.BC}font-size:38px;letter-spacing:1px;color:#fff">'
                 f'PURE<span style="color:{GIALLO_TV}">STATS</span></div></div><div style="{K.BC}font-size:38px;color:#fff">{e(et)}</div>',
                 "display:flex;align-items:center;justify-content:space-between;")


def guida_una(p, t, inclusa):
    """Guida TV con una sola partita: tutta la grafica è la partita. Stemmi giganti, nomi, ora enorme su fondo giallo."""
    o, c = p["ospite"], p["casa"]
    loc, est = t.astimezone(ROMA), t.astimezone(EST)
    fascia = ({3: "Thursday Night Football", 6: "Sunday Night Football", 0: "Monday Night Football"}.get(est.weekday())
              if est.hour >= 19 else "") or f"NFL, week {int(p['settimana'])}"
    foto, cred = foto_stadio(p.get("stadio"))
    bil = {x["squadra"]: x.get("bilancio") or "" for x in ((H.get("corsa") or {}).get("squadre") or [])}
    BC, IN = K.BC, K.IN
    px_n = min(K.adatta(nome(s), 150, 452) for s in (o, c))

    def lato(sq, x):
        return K.box(x, 178, 476, K.stemma(ST.svg(sq), 330) + f'<div style="{BC}font-size:{px_n}px;line-height:1;margin-top:22px;text-transform:uppercase;'
                     f'color:#fff">{e(nome(sq))}</div><div style="{BC}font-size:52px;line-height:1;color:{GIALLO_TV};margin-top:4px">{e(bil.get(sq, "").replace("-", "–"))}</div>',
                     "display:flex;flex-direction:column;align-items:center;")
    ora = f"{loc.hour}:{loc:%M}"
    quando_ = "Stanotte" if loc.hour < 6 else ("Stasera" if loc.hour >= 18 else "Oggi")
    px = K.adatta(ora, 430, 560)
    fondo = (f'<div style="position:absolute;left:0;top:0;width:1080px;height:800px;background:url(\'{foto}\') center/cover;filter:grayscale(1) contrast(1.1) brightness(.5)"></div>'
             f'<div style="position:absolute;left:0;top:0;width:1080px;height:800px;background:linear-gradient(180deg,{NERO_TV} 0,{NERO_TV} 11%,rgba(10,10,10,.25) 34%,'
             f'rgba(10,10,10,.45) 62%,{NERO_TV} 100%)"></div>' if foto else "")
    corpo = (fondo + testata_tv(fascia) + lato(o, 40) + lato(c, 564)
             + K.box(490, 290, 100, f'<div style="{BC}font-size:110px;line-height:1;color:{GIALLO_TV};text-align:center">@</div>')
             + K.box(0, 792, 1080, "", f"background:{GIALLO_TV};", 386)
             + K.box(50, 792 + (386 - int(px * .74)) // 2 - int(px * .055), 600, f'<div style="{BC}font-size:{px}px;line-height:.84;letter-spacing:-.015em;color:{NERO_TV}">{ora}</div>')
             + K.box(660, 832, 380, f'<div style="{BC}font-size:{K.adatta(quando_, 110, 356)}px;line-height:.95;text-transform:uppercase;color:{NERO_TV}">{quando_}</div>'
                     f'<div style="{BC}font-size:60px;line-height:1.05;color:{NERO_TV};margin-top:16px">{e(quando(loc.date().isoformat()))}</div>'
                     f'<div style="{IN}font-weight:700;font-size:32px;line-height:1.35;color:{NERO_TV};margin-top:14px">Ora italiana</div>')
             + K.box(64, 1204, 952, f'<div style="{BC}font-size:92px;line-height:1;text-transform:uppercase;color:#fff">In diretta su <span style="color:{GIALLO_TV}">DAZN</span></div>')
             + K.box(64, 1296, 952, f'<div style="{IN}font-weight:600;font-size:28px;white-space:nowrap;color:#D6D6D6">{"Inclusa negli abbonamenti e nel NFL Game Pass" if inclusa else "Con NFL Game Pass"}</div>')
             + K.box(64, 752, 952, f'<div style="display:flex;justify-content:space-between;align-items:flex-end;white-space:nowrap"><div style="{IN}font-weight:600;font-size:24px;color:#D6D6D6">'
                     f'{e(p.get("stadio") or "")}</div><div style="{IN}font-weight:500;font-size:16px;color:#9A9A9A">{e(cred)}</div></div>'))
    return K.CSS, f'<div style="position:absolute;inset:0;overflow:hidden;background:{NERO_TV}">{corpo}</div>'


def guida_lista(ps, incluse, sett):
    """Guida TV con più partite: righe alte quanto lo spazio permette; in giallo quelle incluse negli abbonamenti DAZN."""
    BC, IN = K.BC, K.IN
    giorni = []
    for t, p in ps:
        g = t.astimezone(ROMA).date()
        if not giorni or giorni[-1][0] != g:
            giorni.append((g, []))
        giorni[-1][1].append((t.astimezone(ROMA), p))
    pochi = len(ps) <= 4                                         # poche partite: ognuna è una scheda alta, le squadre una sotto l'altra
    alto_g = 70 if pochi else 62
    h = min(400, (940 - alto_g * len(giorni)) // len(ps))
    largo = [max(K.largo(nome(p[k]), 1) for _, p in ps) for k in ("ospite", "casa")]
    if pochi:
        st_, px = min(150, int(h * .40)), min(230, int(h * .62), int(430 / 1.9))
        pn = min(int(st_ * .86), int((952 - 2.2 * px - st_ - 60) / max(largo)))
    else:
        st_, px = int(h * .78), int(h * .76)
        pn = min(px, int((952 - 2.4 * px - 2 * st_ - 28 - 80) / sum(largo)))
    r = ""
    for g, voci in giorni:
        r += (f'<div style="height:{alto_g}px;display:flex;align-items:flex-end;padding-bottom:8px;{BC}font-size:42px;line-height:1;color:{GIALLO_TV}">'
              f'{e(quando(g.isoformat()))}{", notte" if voci[0][0].hour < 6 else ""}</div>')
        for loc, p in voci:
            inc = f'{p["ospite"]}@{p["casa"]}' in incluse
            sq = [f'<div style="display:flex;align-items:center;gap:{26 if pochi else 14}px;{"" if pochi or k else f"width:{st_ + 14 + int(largo[0] * pn) + 6}px"}">{K.stemma(ST.svg(s), st_)}'
                  f'<span style="{BC}font-size:{pn}px;line-height:1;text-transform:uppercase;white-space:nowrap">{e(nome(s))}</span></div>' for k, s in enumerate((p["ospite"], p["casa"]))]
            corpo = (f'<div style="display:flex;flex-direction:column;gap:{int(h * .06)}px">{"".join(sq)}</div>' if pochi else
                     f'<div style="{BC}font-size:{pn}px;line-height:1;width:72px;text-align:center;color:{NERO_TV if inc else GIALLO_TV}">@</div>'.join(sq))
            r += (f'<div style="height:{h}px;display:flex;align-items:center;border-top:2px solid {GIALLO_TV if inc else "#383838"};background:{GIALLO_TV if inc else "none"};'
                  f'color:{NERO_TV if inc else "#fff"};margin:0 -24px;padding:0 24px"><div style="{BC}font-size:{px}px;line-height:1;width:{(2.2 if pochi else 2.4) * px:.0f}px;flex:none">'
                  f'{loc.hour}:{loc:%M}</div>{corpo}</div>')
    c = (testata_tv(f"Week {sett}") + K.box(0, 128, 1080, f'<div style="{BC}font-size:132px;line-height:1;text-transform:uppercase;white-space:nowrap;color:{NERO_TV}">'
                                            f'La NFL su DAZN</div>', f"background:{GIALLO_TV};padding:0 64px;display:flex;align-items:center;", 146)
         + K.box(64, 288, 952, r)
         + K.box(64, 1262, 952, f'<span style="width:44px;height:44px;background:{GIALLO_TV};flex:none"></span><div style="{IN}font-weight:700;font-size:27px;line-height:1.35;color:#fff">'
                 f'Inclusa negli abbonamenti DAZN. Orari italiani.<br><span style="color:#B8B8B8">Tutte le partite sono visibili con NFL Game Pass.</span></div>', "display:flex;align-items:center;gap:20px;"))
    return K.CSS, f'<div style="position:absolute;inset:0;overflow:hidden;background:{NERO_TV}">{c}</div>'


def guida():
    da = datetime(OGGI.year, OGGI.month, OGGI.day, 9, tzinfo=ROMA)
    ps = sorted([(inizio(p), p) for p in D.get("ultimePartite") or [] if p.get("pc") is None and inizio(p)
                 and da <= inizio(p).astimezone(ROMA) < da + timedelta(days=1)], key=lambda x: x[0])
    if not ps or ADESSO >= ps[0][0]:
        return []
    tv = (leggi("tv_italia.json", {}) or {}).get("settimane") or {}
    sett = int(ps[0][1]["settimana"])
    v = Voce(f"guida|{OGGI.isoformat()}" + RIPROPOSTI.get(f"guida|{OGGI.isoformat()}", ""), "guida", f"Guida TV {quando(OGGI.isoformat())}", ps[0][0],
             f"📺 La NFL in TV in Italia: {quando(OGGI.isoformat()).lower()}, week {sett}.\n"
             f"Tutte su DAZN con NFL Game Pass; in giallo quelle incluse anche negli abbonamenti DAZN. Orari italiani.\n\n"
             f"Statistiche, anteprime e cronache su purestats.it (link in bio)\n\n{tag('NFL', 'NFLItalia', 'DAZN', 'FootballAmericano', 'PureStats')}")
    v.grafica = 3
    if len(ps) == 1:
        t, p = ps[0]
        inc = f'{p["ospite"]}@{p["casa"]}' in ((tv.get(f'{p["stagione"]}|{int(p["settimana"])}') or {}).get("incluse") or {})
        v.didascalia = (f"📺 {nome(p['ospite'])} @ {nome(p['casa'])}, week {sett}: {quando(t.astimezone(ROMA).date().isoformat()).lower()} alle "
                        f"{t.astimezone(ROMA).hour}:{t.astimezone(ROMA):%M}, ora italiana.\n"
                        + ("In diretta su DAZN: inclusa negli abbonamenti e nel NFL Game Pass.\n\n" if inc else "In diretta su DAZN con NFL Game Pass.\n\n")
                        + f"Statistiche, anteprime e cronache su purestats.it (link in bio)\n\n{tag('NFL', 'NFLItalia', 'DAZN', 'FootballAmericano', 'PureStats')}")
        v.slide.append(guida_una(p, t, inc))
        return [v]
    incluse = {x for _, p in ps for x in ((tv.get(f'{p["stagione"]}|{int(p["settimana"])}') or {}).get("incluse") or {})}
    v.slide.append(guida_lista(ps, incluse, sett))
    return [v]


def carte():
    lega = leggi("lega/lega.json", {}) or {}
    if not lega.get("pubblica"):
        return []
    oggi = [c for c in lega.get("carte") or [] if c.get("uscita") == OGGI.isoformat() and c.get("fronte")]
    if not oggi:
        return []
    css = f""".cop{{position:absolute;inset:0;background:radial-gradient(circle at 50% 45%,#3B2A0C 0,#0B0F1A 62%)}}
.k{{position:absolute;top:150px;left:64px;right:64px;display:flex;justify-content:space-between;align-items:flex-end}}
.k h1{{font-size:78px}}.k h1 span{{color:{ORO}}}.k .n{{font:800 30px 'Barlow Condensed';letter-spacing:3px;color:{ORO};border:2px solid {ORO};padding:8px 18px;border-radius:30px}}
.carta{{position:absolute;left:50%;top:300px;transform:translateX(-50%);height:820px;border-radius:26px;box-shadow:0 30px 80px rgba(0,0,0,.6),0 0 0 2px rgba(232,182,76,.35)}}
.sotto2{{position:absolute;left:64px;right:64px;top:1150px;text-align:center;font:600 25px/1.4 Inter;color:#C9D1E0}}
.ai{{position:absolute;left:64px;right:64px;top:1222px;text-align:center;font:600 18px Inter;letter-spacing:1px;color:#8A93A8}}"""
    oggi = oggi[:5]                                   # carosello: al massimo 10 immagini (fronte + retro)
    nomi = ", ".join(f'{c["nome"]} ({c["ruolo"]}, {c["squadra"]})' for c in oggi)
    v = Voce(f"carte|{OGGI.isoformat()}", "carte", f"Carte 2187 del {OGGI:%d/%m}", ADESSO + timedelta(days=2),
             f"⭐ 2187 · Lega della Terra Unita: {'la nuova carta' if len(oggi) == 1 else 'le nuove carte'} di oggi.\n{nomi}.\n\n"
             f"Il campionato di football del 2187 corre insieme alla stagione NFL: storie, Doni e carte qui:\n"
             f"👉 {SITO}/#{f'carta={oggi[0]["n"]}' if len(oggi) == 1 else 'vista=lega'}\n\n{FIRMA_AI}.\n\n{tag('2187', 'PureStats', 'FootballAmericano', 'Fantascienza', 'NFLItalia')}", ai=True)
    tot = 2 * len(oggi)
    for c in oggi:
        for lato in ("fronte", "retro"):
            img = f"file://{R}/" + c[lato].split("?")[0]
            testo = f'{e(c["nome"])} · {e(c["ruolo"])} · {e(c["squadra"])}' if lato == "fronte" else e(c.get("sintesi") or "")
            v.slide.append((css, '<div class="cop"></div>' + testata("2187 · Lega della Terra Unita", ORO) +
                            f'<div class="k"><h1>{"Nuova carta" if lato == "fronte" else "Il retro"} <span>2187</span></h1>'
                            f'<div class="n">Nº {c["n"]:03d} · {e(c.get("rarita") or "Comune")}</div></div><img class="carta" src="{img}">'
                            f'<div class="sotto2">{testo}</div><div class="ai">{FIRMA_AI}</div>' + piede(len(v.slide) + 1, tot)))
    c = oggi[0]
    r = Voce(f"reel|carta|{c['n']}", "reel", f"Reel carta Nº {c['n']:03d}", ADESSO + timedelta(days=2),
             f"⭐ Nuova carta 2187 · Nº {c['n']:03d}: {c['nome']}, {c['ruolo']} dei {c['squadra']}.\n{c.get('sintesi') or ''}\n\n"
             f"La carta sul sito:\n👉 {SITO}/#carta={c['n']}\n\n{FIRMA_AI}.\n\n{tag('2187', 'PureStats', 'FootballAmericano', 'Fantascienza')}", ai=True)
    r.video = lambda dest, c=c: reel_carta(c, dest)
    return [v, r]


def reel_carta(c, dest):
    """Reel 1080×1920 di 8 secondi con solo ffmpeg: la carta entra dal basso, a 3,4 s si gira (fronte → retro)."""
    if not assicura_ffmpeg():
        raise RuntimeError("ffmpeg non disponibile: il reel non si può fare")
    with tempfile.TemporaryDirectory() as t:
        fondo = os.path.join(t, "fondo.jpg")
        css = f""".t{{position:absolute;top:150px;left:0;right:0;text-align:center;font:800 120px/0.9 'Barlow Condensed';text-transform:uppercase}}
.t span{{color:{ORO}}}.s{{position:absolute;top:290px;left:0;right:0;text-align:center;font:700 30px Inter;letter-spacing:4px;color:{ORO};text-transform:uppercase}}
.p{{position:absolute;bottom:250px;left:0;right:0;text-align:center;font:800 54px 'Barlow Condensed';letter-spacing:2px}}.p i{{font-style:normal;color:#EF4444}}
.ai{{position:absolute;bottom:190px;left:0;right:0;text-align:center;font:600 24px Inter;color:#8A93A8}}
body{{background:radial-gradient(circle at 50% 45%,#3B2A0C 0,#0B0F1A 60%)}}"""
        fotografa(fondo, css, f'<div class="t">Nuova carta <span>2187</span></div><div class="s">Nº {c["n"]:03d} · {e(c["nome"])}</div>'
                              f'<div class="p">PURE<i>STATS</i>.IT · LINK NELLA DESCRIZIONE</div><div class="ai">{FIRMA_AI}</div>', 1080, 1920)
        fr, rt = (os.path.join(R, c[k].split("?")[0]) for k in ("fronte", "retro"))
        ch, cw = 1180, 843                              # carta 1125×1575 portata a 1180 di altezza
        giro = "abs(cos((t-3.4)*PI))"
        filtro = (f"[1:v]scale={cw}:{ch},format=rgba[f0];[2:v]scale={cw}:{ch},format=rgba[r0];"
                  f"[f0]scale=w='max(2,if(lt(t,3.4),{cw},{cw}*{giro}))':h={ch}:eval=frame[f];"
                  f"[r0]scale=w='max(2,if(lt(t,4.4),{cw}*{giro},{cw}))':h={ch}:eval=frame[r];"
                  f"[0:v][f]overlay=x='(W-w)/2':y='380+if(lt(t,0.8),700*pow(1-t/0.8,3),0)':enable='lt(t,3.9)':eval=frame[a];"
                  f"[a][r]overlay=x='(W-w)/2':y=380:enable='gte(t,3.9)':eval=frame,format=yuv420p[v]")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", "8", "-framerate", "30", "-i", fondo,
                        "-loop", "1", "-t", "8", "-framerate", "30", "-i", fr, "-loop", "1", "-t", "8", "-framerate", "30", "-i", rt,
                        "-filter_complex", filtro, "-map", "[v]", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high",
                        "-r", "30", "-movflags", "+faststart", dest], check=True, timeout=300)


def leggende():
    rr = leggi("leggende/racconti.json", []) or []
    rr = rr if isinstance(rr, list) else rr.get("racconti", [])
    out = []
    for r in rr:
        try:
            pub = datetime.fromisoformat(r.get("pubblicato") or "")
        except ValueError:
            continue
        if not (timedelta(0) <= ADESSO - pub <= timedelta(days=3)) or not r.get("numeri"):
            continue
        c1, c2 = (r.get("colori") or ["#1B2338", "#EF4444"])[:2]
        lega = "College" if r.get("lega") == "college" else "NFL"
        v = Voce(f"leggenda|{r['id']}", "leggenda", r["titolo"], ADESSO + timedelta(days=3),
                 f"📖 Leggende · {r['titolo']}.\n{r.get('occhiello') or ''}\n\nIl racconto completo, con il grafico e il video:\n"
                 f"👉 {SITO}/l/{r['id']}.html\n\n{tag(lega, 'Leggende', 'StoriaNFL' if lega == 'NFL' else 'CollegeFootball', 'FootballAmericano', 'PureStats')}")
        tot = 4 if r.get("grafico", {}).get("tipo") == "stagione" else 3
        css1 = f""".cop{{position:absolute;inset:0;background:linear-gradient(150deg,{c1} 0%,#0B1E2A 62%,{c2} 140%)}}
.big{{position:absolute;right:-20px;top:90px;font:800 900px/0.8 'Barlow Condensed';color:transparent;-webkit-text-stroke:5px rgba(255,255,255,.35)}}
.anni{{position:absolute;left:64px;top:170px;font:800 30px 'Barlow Condensed';letter-spacing:3px;background:rgba(0,0,0,.35);padding:10px 22px;border-radius:30px}}
.vetro{{position:absolute;left:48px;right:48px;bottom:130px;background:rgba(11,15,26,.55);backdrop-filter:blur(18px);border:1px solid rgba(255,255,255,.18);border-radius:30px;padding:44px 48px}}
.vetro .k{{font:800 24px Inter;letter-spacing:4px;color:#F5F7FB;opacity:.8;text-transform:uppercase}}.vetro h1{{font-size:88px;margin:12px 0 18px}}
.vetro p{{font:500 29px/1.4 Inter;color:#E5EAF2}}"""
        v.slide.append((css1, f'<div class="cop"></div><div class="big">{e(r.get("grande") or "")}</div>' + testata("Leggende") +
                        f'<div class="anni">{e(r.get("anni") or "")}{" · " + e(r["sottoGrande"]) if r.get("sottoGrande") else ""}</div>'
                        f'<div class="vetro"><div class="k">Leggende · i racconti</div><h1>{e(r["titolo"])}</h1><p>{e(r.get("occhiello") or "")}</p></div>'
                        + piede(1, tot)))
        num = "".join(f'<div class="n"><b>{e(a)}</b><span>{e(b)}</span></div>' for a, b in r["numeri"][:4])
        css2 = f""".tit{{position:absolute;top:150px;left:64px}}.tit h1{{font-size:96px}}
.griglia{{position:absolute;top:400px;left:64px;right:64px;display:grid;grid-template-columns:1fr 1fr;gap:26px}}
.n{{background:#131A2B;border:1px solid #232C42;border-left:8px solid {c1};border-radius:24px;padding:40px 36px;height:330px;display:flex;flex-direction:column;justify-content:flex-end}}
.n b{{font:800 110px/0.9 'Barlow Condensed'}}.n span{{font:600 25px/1.35 Inter;color:#A3ADC2;margin-top:12px}}"""
        v.slide.append((css2, testata("Leggende · i numeri") + '<div class="tit"><h1>La storia<br><span class="rosso">in numeri</span></h1></div>'
                        f'<div class="griglia">{num}</div>' + piede(2, tot)))
        g = r.get("grafico") or {}
        if g.get("tipo") == "stagione" and g.get("barre"):
            mx = max(b[1] for b in g["barre"]) or 1
            barre = "".join(f'<div class="b{" on" if b[2] else ""}"><em>{e(b[1])}</em><div style="height:{b[1] / mx * 560:.0f}px"></div>'
                            f'<span>{e(str(b[0])[-2:])}</span></div>' for b in g["barre"])
            fonte = (g.get("fonte") or {}).get("titolo") or ""
            css3 = """.tit{position:absolute;top:150px;left:64px;right:64px}.tit h1{font-size:80px}
.graf{position:absolute;left:64px;right:64px;top:440px;height:700px;display:flex;align-items:flex-end;gap:10px}
.b{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%}
.b div{width:100%;background:#2A3550;border-radius:8px 8px 0 0}.b.on div{background:#EF4444}
.b em{font:800 26px 'Barlow Condensed';font-style:normal;color:#A3ADC2;margin-bottom:8px}.b.on em{color:#fff;font-size:44px}
.b span{font:700 19px Inter;color:#A3ADC2;margin-top:12px}.b.on span{color:#fff}
.fonte{position:absolute;left:64px;right:64px;top:1190px;font:500 19px Inter;color:#6B7690}"""
            v.slide.append((css3, testata("Leggende · il grafico") + f'<div class="tit"><h1>{e(g.get("titolo") or "")}</h1></div>'
                            f'<div class="graf">{barre}</div><div class="fonte">{"Fonte: " + e(fonte) if fonte else ""}</div>' + piede(3, tot)))
        css4 = f""".cop{{position:absolute;inset:0;background:radial-gradient(circle at 50% 35%,{c1}55 0,#0B0F1A 62%)}}
.c{{position:absolute;left:64px;right:64px;top:380px;text-align:center}}.c h1{{font-size:120px}}
.btn{{display:inline-block;margin-top:70px;background:#EF4444;color:#fff;font:800 40px 'Barlow Condensed';letter-spacing:2px;padding:24px 54px;border-radius:18px;box-shadow:0 14px 40px rgba(239,68,68,.35)}}"""
        v.slide.append((css4, '<div class="cop"></div>' + testata("Leggende") + '<div class="c"><h1>La storia<br><span class="rosso">completa</span></h1>'
                        '<div class="btn">PURESTATS.IT · LINK NELLA DESCRIZIONE</div></div>' + piede(tot, tot)))
        out.append(v)
    return out


def articoli():
    out = []
    for a in leggi("articoli/indice.json", []) or []:
        if a.get("tipo") not in ("anteprima", "cronaca", "speciale"):
            continue
        try:
            pub = datetime.fromisoformat(a.get("pubblicato") or "")
        except ValueError:
            continue
        if not (timedelta(0) <= ADESSO - pub <= timedelta(days=2)):
            continue
        x = leggi(f"articoli/{a['id']}.json")
        # college solo se l'articolo lo chiede («social»: true, 13/12/2026, Valerio, cronaca di Army-Navy)
        # e sempre per la rubrica Bowl Game (15/12/2026, Valerio): presentazione, anteprime e cronache
        bowl = bool(x) and x.get("turno") == "Bowl Game"
        playoff = bool(x) and x.get("lega") == "college" and x.get("turno") == "Playoff"     # playoff college (18/12/2026, Valerio)
        if not x or (a.get("lega") != "nfl" and not bowl and not playoff and not (x.get("social") and x.get("tipo") == "cronaca")):
            continue
        if x["tipo"] == "speciale":
            if bowl:
                out.append(speciale(x))
            continue
        try:
            via = datetime.fromisoformat(x["inizioUtc"])
        except (KeyError, ValueError):
            via = ADESSO + timedelta(days=1)
        K.TEMA_SCURO = (x.get("lega") or "nfl") == "nfl" or playoff   # NFL nera; bowl, college e «Accadde oggi» chiari (17/12/2026, Valerio)
        K.TEMA_PLAYOFF = playoff                                       # playoff college: tema scuro ricolorato in viola (18/12/2026)
        try:
            v = None
            if x["tipo"] == "anteprima" and via > ADESSO + timedelta(hours=1):
                v = anteprima(x, via)
            elif x["tipo"] == "cronaca" and x.get("punti"):
                v = cronaca(x)
            if v:
                if playoff:
                    v.slide = [K.viola(sl) for sl in v.slide]
                out.append(v)
        finally:
            K.TEMA_SCURO = K.TEMA_PLAYOFF = False
    return out


def foto_di(a):
    return f"file://{R}/{a['foto']}" if a.get("foto") and os.path.exists(os.path.join(R, a["foto"])) else ""


def ai(a):
    cr = a.get("fotoCrediti")
    return isinstance(cr, dict) and bool(cr.get("ai"))


def partita_giocata(gid):
    """Fatti verificati della partita (scripts/articoli.py): marcature NFL dal play-by-play, momenti decisivi nel college."""
    return (leggi(f"../data/articoli/fatti_{gid}.json", {}) or {}).get("partitaGiocata") or {}


def marcature_articolo(fatti, _nome, casa_vince):
    """Marcature NFL dei fatti nello stesso formato di accadde.marcature. Lista vuota se qualcosa non si riconosce."""
    out, casa, osp = [], 0, 0
    for m in fatti.get("marcature") or []:
        pt = re.findall(r" (\d+)(?= - |$)", m.get("punteggioDopo") or "")
        if len(pt) != 2:
            return []
        o2, c2 = int(pt[0]), int(pt[1])
        sq = "c" if c2 > casa else "o"
        yd = re.search(r"(\d+) yard", m["azione"])
        chi, az = m.get("chi") or [], m["azione"].lower()
        cognome = lambda n: re.sub(r"^\S+\s+", "", n)
        ripreso = re.search(r"recuperato da ([^(:,]+?) \(", m["azione"])
        inglese = re.search(r"(?:up the middle|(?:left|right) (?:guard|tackle|end)) for (\d+) yard", m["azione"])
        if m["tipo"] == "safety":
            tipo, nm, come = "safety", "Safety", "Due punti alla difesa"
        elif m["tipo"] == "touchdown" and ripreso:
            tipo, nm, come = "td", ripreso[1], "Fumble riportato in touchdown"
        elif m["tipo"] == "touchdown" and inglese and m.get("giocatori"):        # snap diretto, che il racconto non traduce
            tipo, nm, come = "td", cognome(m["giocatori"][-1]), f"Corsa da {inglese[1]} yard"
        elif not chi:
            return []
        elif m["tipo"] == "field goal":
            tipo, nm, come = "fg", chi[0], f"Field goal da {yd[1]} yard" if yd else "Field goal"
        elif "intercett" in az:
            tipo, nm, come = "td", chi[-1], "Intercetto riportato in touchdown"
        elif "lancia" in az and len(chi) > 1 and yd:
            tipo, nm, come = "td", chi[1], f"Passaggio da {yd[1]} yard"
        elif "corre" in az and yd:
            tipo, nm, come = "td", chi[0], f"Corsa da {yd[1]} yard"
        else:
            return []                         # marcatura non riconosciuta: meglio nessuna lista che un nome sbagliato
        if tipo == "td" and (c2 - casa if sq == "c" else o2 - osp) == 8:
            come += " più due punti"
        mm, ss = (m.get("tempo") or "0:0").split(":")
        out.append({"q": int(re.sub(r"\D", "", str(m["quarto"])) or 5), "sec": int(mm) * 60 + int(ss), "squadra": sq, "tipo": tipo, "chi": nm,
                    "come": come, "pc": c2, "po": o2})
        casa, osp = c2, o2
    return out


def momenti(fatti, stemmi):
    """College: i momenti decisivi (probabilità di vittoria ESPN) al posto delle marcature, che i tabellini non danno."""
    out = []
    for m in fatti.get("momentiDecisivi") or []:
        g = m.get("giocatori") or []
        if not g:
            continue
        az = re.sub(r"\b[A-Z][\w'’.-]*\.\s?(?=[A-Z])", "", m["azione"])
        cog = [re.sub(r"^\S+\s+", "", x) for x in g]
        yd = re.search(r"(\d+) yard", az)
        td = " da touchdown" if "touchdown" in az else ""
        if "stop al quarto down" in (m.get("evento") or ""):
            nm, come = "Difesa", "Stop al quarto down"
        elif "sack" in az:
            nm, come = "Difesa", f"Sack su {cog[0]}"
        elif "intercett" in az:
            nm, come = cog[-1], "Intercetto"
        elif "fumble" in az:
            nm, come = cog[-1], "Fumble"
        elif "field goal" in az and yd:
            nm, come = cog[0], f"Field goal da {yd[1]} yard"
        elif "lancia" in az and len(cog) > 1 and yd:
            nm, come = cog[1], f"Ricezione da {yd[1]} yard{td}"
        elif "corre" in az and yd:
            nm, come = cog[0], f"Corsa da {yd[1]} yard{td}"
        else:
            continue
        out.append((f"{re.sub(chr(92) + 'D', '', str(m['quarto']))}º", nm, f"{come}, a {m['tempo'].lstrip('0') if not m['tempo'].startswith('0:') else m['tempo']} dalla fine del quarto",
                    stemmi.get(m["squadra"], "")))
    return out[-5:]


def migliore(s):
    """Il giocatore più incisivo di chi ha vinto, dal riquadro dell'articolo."""
    cand = []
    for g in (s or {}).get("giocatori") or []:
        d = {t: x for x, t in g["dati"]}
        n = lambda k: float(str(d.get(k) or 0).replace(".", "").replace(",", "."))
        if g["ruolo"] == "QB":
            det = [[d.get("completi", ""), "Passaggi completati"], [d.get("intercetti", "0"), "Intercetto" if d.get("intercetti") == "1" else "Intercetti"]]
            cand.append((n("yard lanciate") / 300, {"n": d.get("yard lanciate"), "cosa": "Yard lanciate", "dettagli": [det[0], [d.get("TD", "0"), "Touchdown"], det[1]]}, g))
            cand.append((n("TD") / 3, {"n": d.get("TD"), "cosa": "Touchdown lanciati", "dettagli": [det[0], [d.get("yard lanciate"), "Yard lanciate"], det[1]]}, g))
        elif g["ruolo"] in ("Corse", "Ricezioni"):
            occ, et = ("corse", "Corse") if g["ruolo"] == "Corse" else ("ricezioni", "Prese")
            media = f"{n('yard') / n(occ):.1f}".replace(".", ",") if n(occ) else "–"
            cand.append((n("yard") / 105, {"n": d.get("yard"), "cosa": "Yard di corsa" if occ == "corse" else "Yard ricevute",
                                           "dettagli": [[d.get(occ, ""), et], [media, "Yard di media"], [d.get("TD", "0"), "Touchdown"]]}, g))
        elif g["ruolo"] == "Difesa" and n("sack") >= 2:
            cand.append((n("sack") / 2.4, {"n": d["sack"], "cosa": "Sack", "dettagli": [[x, t[:1].upper() + t[1:]] for x, t in g["dati"] if t != "sack"]}, g))
    if not cand:
        return None
    _, m, g = max(cand, key=lambda c: c[0])
    return {**m, "nome": g["nome"]}


def credito(x):
    cr = x.get("fotoCrediti") or {}
    if isinstance(cr, dict) and cr.get("ai"):
        return "Grafica PureStats · immagine creata con AI"
    if isinstance(cr, str):                   # articoli più vecchi: credito già scritto come testo
        return cr if cr.startswith("Foto") else f"Foto: {cr}"
    return f'Foto: {cr.get("autore", "")} · {cr.get("licenza", "")} · Wikimedia Commons' if cr else ""


def speciale(a):
    """Articolo speciale dei bowl: copertina, numeri (campo «numeri» = [[valore, testo], ...]) e rimando al sito."""
    # «socialVersione» nell'articolo: rifà il post quando la grafica cambia dopo la prima uscita (15/12/2026)
    ver = f"|v{a['socialVersione']}" if a.get("socialVersione") else ""
    v = Voce(f"speciale|{a['id']}{ver}", "speciale", a["titolo"], ADESSO + timedelta(days=2),
             f"🏈 {a['titolo']}.\n{a.get('sommario', '')}\n\nStoria, regole e calendario completo in ora italiana:\n"
             f"👉 {SITO}/a/{a['id']}.html\n\n{tag('CollegeFootball', 'BowlSeason', 'FootballAmericano', 'PureStats')}", ai=True)
    et = "Bowl Game" if a.get("turno") == "Bowl Game" else "Speciale"
    v.slide.append(K.copertina(et, "Speciale college", [], f"file://{R}/{a['foto']}", "Immagine creata con AI", titolo=a["titolo"], viraggio=False))
    v.aggiungi(K.lista(et, ["I numeri"], [(x, "", t[:1].upper() + t[1:], "") for x, t in a.get("numeri") or []], K.PAP))
    v.slide.append(K.chiusura(et, ["Tutte le", "partite"], "Il calendario con l’ora italiana, anteprima e cronaca di ogni bowl.", "Link nella descrizione"))
    return v


def ultime(s, n=5):
    """Le ultime n partite giocate in stagione: (punti suoi, punti loro, stemma avversaria, in casa)."""
    g = sorted((p for p in D.get("ultimePartite") or [] if str(p["stagione"]) == str(D_STAGIONE()) and s in (p["casa"], p["ospite"]) and p.get("pc") is not None),
               key=lambda p: p["data"])[-n:]
    return [(p["pc"], p["po"], ST.svg(p["ospite"]), True) if p["casa"] == s else (p["po"], p["pc"], ST.svg(p["casa"]), False) for p in g]


def D_STAGIONE():
    return max((str(p["stagione"]) for p in D.get("ultimePartite") or []), default="")


def medie_squadre():
    """{sigla: [punti, yard su lancio, yard di corsa, e le stesse tre concesse]} a partita, con la posizione tra le 32 squadre."""
    st_, giocate, tot = D_STAGIONE(), {}, {}
    for i, (cat, col) in enumerate((("passaggi", "passing_yards"), ("corse", "rushing_yards"))):
        d = leggi(f"stats/nfl_{st_}_{cat}.json")
        if not d:
            return {}, {}
        k, sq = 4 + d["basi"].index(col), d["squadre"]
        for r in d["righe"]:
            x, y = sq[r[2]], sq[r[3]]
            giocate.setdefault(x, set()).add(r[1])
            tot.setdefault(x, [0] * 4)[i] += r[k] or 0
            tot.setdefault(y, [0] * 4)[i + 2] += r[k] or 0
    m = {}
    for s in D.get("squadre") or []:
        q, x = next((z for z in s["perStagione"] if z["stagione"] == st_), None), s["nome"]
        if q and giocate.get(x):
            t_ = [v / len(giocate[x]) for v in tot[x]]
            m[x] = [q["mediaFatti"], t_[0], t_[1], q["mediaSubiti"], t_[2], t_[3]]
    return m, {a: [1 + sum((m[b][i] > m[a][i]) if i < 3 else (m[b][i] < m[a][i]) for b in m) for i in range(6)] for a in m}


ORDINALI = ("", "primi", "secondi", "terzi", "quarti")


def anteprima_nfl(a, v):
    """Le 6 slide nere dell'anteprima NFL (17/12/2026, Valerio): mai quiz, mai la tv."""
    o, c = a["ospite"], a["casa"]
    et, so, sc = f"Anteprima, week {a['settimana']}", ST.svg(o), ST.svg(c)
    ora = f"{int(a['oraIt'][:2])}:{a['oraIt'][3:]}"
    bil = {o: a["bilanci"]["ospite"].replace("-", "–"), c: a["bilanci"]["casa"].replace("-", "–")}
    v.slide.append(N.copertina(et, foto_di(a), credito(a), quando(a["dataIt"]), [(so, nome(o), bil[o], None), (sc, nome(c), bil[c], None)], ora, a["titolo"],
                               (a["colori"]["ospite"], a["colori"]["casa"])))
    corsa_ = H.get("corsa") or {}
    esiti = next((x for x in corsa_.get("turno") or [] if x["ospite"] == o and x["casa"] == c and x["settimana"] == a["settimana"]), {})
    div = {x["squadra"]: x["division"] for x in corsa_.get("squadre") or []}
    perc = {s["nome"]: next((z["percVittorie"] for z in s["perStagione"] if z["stagione"] == D_STAGIONE()), 0) for s in D.get("squadre") or []}
    sq = []
    for s, k in ((o, "esitoOspite"), (c, "esitoCasa")):
        # a pari percentuale la posizione dipende dagli spareggi ufficiali, che non calcoliamo: non si scrive
        pari = [x for x in div if div[x] == div.get(s) and x != s and perc.get(x) == perc.get(s)]
        pos = 1 + sum(perc.get(x, 0) > perc.get(s, 0) for x in div if div[x] == div.get(s))
        riga = bil[s] + (f", alla pari con i {' e i '.join(nome(x) for x in pari)} nella {div[s]}" if len(pari) == 1 else f", {ORDINALI[pos]} nella {div[s]}" if s in div and not pari else "")
        x = esiti.get(k) or {}
        sq.append((ST.svg(s), nome(s), riga, x.get("ora"), x.get("seVince"), x.get("sePerde"), (a.get("posta") or {}).get(s)))
    v.aggiungi(N.posta(et, sq))
    v.aggiungi(N.arrivano(et, [(ST.svg(s), nome(s), ultime(s)) for s in (o, c)]))
    gioc = {x["sigla"]: x["giocatori"] for x in (a.get("riquadro") or {}).get("squadre") or []}
    righe = []
    for et_r, unita, prova in (("Quarterback", "yard su lancio", "quarterback"), ("Running back", "yard di corsa", "miglior corridore"),
                               ("Ricevitore", "yard ricevute", "ricevitore più produttivo"), ("Pass rusher", "sack", "miglior pass rusher")):
        coppia = []
        for s in (o, c):
            g = next((g for g in gioc.get(s) or [] if g["ruolo"].startswith(prova) and g.get("dati")), None)
            if g:
                n = g["dati"][0][0]
                det = ", ".join(f"{x} {'intercetto' if t == 'intercetti' and x == '1' else 'TD' if t == 'touchdown' else t}" for x, t in g["dati"][1:3])
                coppia.append((g["nome"], float(n.replace(".", "").replace(",", ".")), n, det or ("" if g.get("stato") else "in stagione"), g.get("stato") or ""))
        if len(coppia) == 2:
            righe.append((et_r, unita, *coppia))
    v.aggiungi(N.confronto(et, so, sc, righe))
    m, pos = medie_squadre()
    if o in m and c in m:
        val = lambda s, i: N.it(m[s][i]) if i % 3 == 0 else str(round(m[s][i]))
        v.aggiungi(N.scontro(et, [(ST.svg(x), nome(x), ST.svg(y), nome(y), [(lab, val(x, i), pos[x][i], val(y, i + 3), pos[y][i + 3])
                                                                          for i, lab in enumerate(("Punti", "Yard su lancio", "Yard di corsa"))]) for x, y in ((o, c), (c, o))]))
    ass = a.get("assenze") or {}
    giorno = quando(a["dataIt"]).split()[0]
    if ass:
        v.aggiungi(N.infortunati(et, [(ST.svg(s), nome(s), (ass.get(s) or {}).get("fuori") or [], (ass.get(s) or {}).get("dubbio") or []) for s in (o, c)],
                                 f"{giorno} alle {ora}", f"Ora italiana, {a['stadio']}"))
    else:
        v.slide.append(K.chiusura(et, [giorno, f"alle {ora}"], f"{nome(o)} contro {nome(c)}, ora italiana. L’anteprima completa è sul sito.", "Link nella descrizione"))
    return v


def anteprima(a, via):
    o, c = a["ospite"], a["casa"]
    lega = a.get("lega") or "nfl"
    college = lega == "college"
    turno = a.get("turno") or f"Week {a['settimana']}"
    etichette = (("CollegeFootball", "CFBPlayoff") if turno == "Playoff" else ("CollegeFootball", "BowlSeason")) if college else ("NFL", "NFLItalia")
    di_nuovo = RIPROPOSTI.get(f"anteprima|{a['id']}", "")
    sfida, giorno = f"{nome(o)} @ {nome(c)}", f"{quando(a['dataIt'])} alle {a['oraIt']} (ora italiana), {a['stadio']}"
    v = Voce(f"anteprima|{a['id']}{di_nuovo}", "anteprima", a["titolo"], via - timedelta(minutes=30),
             (f"🏈 {giorno}\n{sfida}. {a['titolo']}" if di_nuovo else f"🏈 L'anteprima · {sfida}\n{a['titolo']}.\n{giorno}") +
             f".\n\nL'anteprima completa:\n👉 {SITO}/a/{a['id']}.html\n\n"
             f"{tag(*etichette, *(re.sub('[^A-Za-z0-9]', '', nome(x)) for x in (o, c)), 'PureStats')}")
    if not college:
        return anteprima_nfl(a, v)
    et = f"Anteprima, {turno[:1].lower() + turno[1:] if turno.startswith('Week') else turno}"
    so, sc = stemma(o, 100, lega), stemma(c, 100, lega)
    ora = a["oraIt"].lstrip("0") if not a["oraIt"].startswith("00") else a["oraIt"][1:]
    v.slide.append(K.copertina(et, f"{quando(a['dataIt'])}, {ora}", [so, sc], foto_di(a), credito(a), titolo=a["titolo"],
                               colori=(a["colori"]["ospite"], a["colori"]["casa"]), viraggio=not ai(a)))
    sq = (a.get("riquadro") or {}).get("squadre") or []
    for s, fondo in zip(sq, (K.INK, K.PAP)):
        voci = [("", g["nome"], {"QB": "Quarterback", "RB": "Running back"}.get(g["ruolo"], g["ruolo"][:1].upper() + g["ruolo"][1:]), *(g["dati"][0] if g.get("dati") else ("", "")), g.get("stato") or "")
                for g in s["giocatori"][:4]]
        v.aggiungi(K.giocatori(et, s["nome"], voci, fondo, f"Bilancio {s['bilancio']}" if s.get("bilancio") else ""))
    if len(sq) == 2:
        val = lambda t: float(str(t).replace(".", "").replace(",", "."))
        righe = []
        for lab, k in (("Punti segnati a partita", "fatti"), ("Punti subiti a partita", "subiti")):
            p1, p2 = [(x.get("punti") or {}).get(k) for x in sq]
            if p1 and p2:
                righe.append((lab, p1, p2, val(p1), val(p2)))
        bil = [re.match(r"(\d+)-(\d+)", x.get("bilancio") or "") for x in sq]
        if all(bil):
            righe.insert(0, ("Vittorie", bil[0][1], bil[1][1], int(bil[0][1]), int(bil[1][1])))
        v.aggiungi(K.numeri(et, "A confronto", so, sc, righe))
    if not a.get("coperto"):
        v.aggiungi(K.meteo(et, a["stadio"], a.get("meteo") or {}))
    gg = quando(a["dataIt"]).split()
    v.slide.append(K.chiusura(et, [f"{gg[0]}", f"alle {ora}"], f"{nome(o)} contro {nome(c)}, ora italiana. L’anteprima completa è sul sito.",
                              "Link nella descrizione"))
    return v


def cronaca(a):
    o, c, p = a["ospite"], a["casa"], a["punti"]
    vo = p["ospite"] > p["casa"]
    lega = a.get("lega") or "nfl"
    college = lega == "college"
    etichette = (("CollegeFootball",) if college else ("NFL", "NFLItalia")) + tuple(re.sub("[^A-Za-z0-9]", "", nome(x)) for x in (o, c))
    etichette += ("FootballAmericano", "PureStats") if college else ("PureStats",)
    v = Voce(f"cronaca|{a['id']}", "cronaca", a["titolo"], ADESSO + timedelta(days=2),
             f"🏁 Finale · {nome(o)} {p['ospite']}, {nome(c)} {p['casa']}\n{a['titolo']}.\n\nLa cronaca completa{' e i numeri' if college else ', i numeri e gli highlights'}:\n"
             f"👉 {SITO}/a/{a['id']}.html\n\n{tag(*etichette)}")
    turno = a.get("turno") or ("College" if college else f"week {a['settimana']}")
    et, vc = f"Cronaca, {turno}", p["casa"] > p["ospite"]
    so, sc = stemma(o, 100, lega), stemma(c, 100, lega)
    (sv, nv, pv), (sp, np_, pp) = ((sc, nome(c), p["casa"]), (so, nome(o), p["ospite"])) if vc else ((so, nome(o), p["ospite"]), (sc, nome(c), p["casa"]))
    # il risultato sta già nella scheda sopra la foto: si toglie dalla coda del titolo («…: Bills-Packers 40-37»)
    titolo = re.sub(r":\s[^:]*\b\d+-\d+$", "", a["titolo"])
    titolo = re.sub(rf"\s(?:{pv}-{pp}|{pp}-{pv})(?=:|$)", "", titolo)
    if college:
        v.slide.append(K.copertina(et, f"{nv} {pv}, {np_} {pp}", [sv, sp], foto_di(a), credito(a), titolo=titolo,
                                   colori=(a["colori"]["casa" if vc else "ospite"], a["colori"]["ospite" if vc else "casa"]), viraggio=not ai(a)))
    else:
        b = a.get("bilanci") or {}
        v.slide.append(N.copertina(et, foto_di(a), credito(a), "Finale", [(so, nome(o), (b.get("ospite") or "").replace("-", "–"), p["ospite"]),
                                                                        (sc, nome(c), (b.get("casa") or "").replace("-", "–"), p["casa"])], "", titolo,
                                   (a["colori"]["ospite"], a["colori"]["casa"]), finale=True))
    fatti = partita_giocata(a["id"].rsplit("_", 1)[0])
    marc = marcature_articolo(fatti, nv if college else "", vc)
    v.aggiungi(K.numero_chiave(et, marc, vc, nv, np_, pv, pp, ot=len(fatti.get("parziali") or []) > 4))
    if marc:
        v.aggiungi(K.marcature(et, marc, vc, {"c": sc, "o": so}))
    else:
        v.aggiungi(K.lista(et, ["I momenti", "decisivi"], momenti(fatti, {o: so, c: sc})))
    sq = {s["sigla"]: s for s in (a.get("riquadro") or {}).get("squadre") or []}
    m = migliore(sq.get(c if vc else o))
    if m:
        v.slide.append(K.protagonista(et, m["n"], m["cosa"], m["nome"], sv, m["dettagli"]))
    altri = []
    for sig in ((c, o) if vc else (o, c)):
        for g in (sq.get(sig) or {}).get("giocatori") or []:
            if g["ruolo"] in ("QB", "Corse", "Ricezioni") and not (m and g["nome"] == m["nome"]):
                n, u = next(((x, t) for x, t in g["dati"] if "yard" in t), g["dati"][0])
                ruolo = {"QB": "Quarterback", "Corse": "Corse", "Ricezioni": "Ricezioni"}[g["ruolo"]]
                altri.append((sc if sig == c else so, g["nome"], ruolo, n, {"QB": "yard lanciate", "Corse": "yard di corsa", "Ricezioni": "yard ricevute"}[g["ruolo"]]
                              if "yard" in u else u, ""))
    righe = []
    for lab, t1, t2 in (a.get("riquadro") or {}).get("righeSquadra") or []:
        if re.fullmatch(r"\d+", str(t1)) and re.fullmatch(r"\d+", str(t2)):
            x1, x2 = (t2, t1) if vc else (t1, t2)
            righe.append(({"Yard totali": "Yard guadagnate", "Yard su lancio": "Yard lanciate"}.get(lab, lab), x1, x2, int(x1), int(x2)))
    v.aggiungi(K.numeri(et, "I numeri", sv, sp, righe))
    v.aggiungi(K.giocatori(et, "I protagonisti", altri))
    bil = a.get("bilanci") or {}
    bv, bp = (bil.get("casa"), bil.get("ospite")) if vc else (bil.get("ospite"), bil.get("casa"))
    v.slide.append(K.finale(et, [(sv, nv, pv), (sp, np_, pp)], (f"{nv} {bv}, {np_} {bp} in stagione. " if bv and bp else "") +
                            "La cronaca completa, quarto per quarto, è sul sito.", "Link nella descrizione"))
    return v


def risultati():
    tutte = [p for p in D.get("ultimePartite") or [] if p.get("tipo", "REG") == "REG"]
    if not tutte:
        return []
    st = max(str(p["stagione"]) for p in tutte)
    out = []
    for w in sorted({int(p["settimana"]) for p in tutte if str(p["stagione"]) == st})[-2:]:
        ps = sorted([p for p in tutte if str(p["stagione"]) == st and int(p["settimana"]) == w], key=lambda p: inizio(p) or ADESSO)
        if not ps or any(p.get("pc") is None for p in ps):
            continue
        fine = max(inizio(p) or ADESSO for p in ps) + timedelta(hours=4)
        if not (timedelta(0) <= ADESSO - fine <= timedelta(days=3)):
            continue
        tot = sum(p["pc"] + p["po"] for p in ps)
        vicine = sum(1 for p in ps if abs(p["pc"] - p["po"]) <= 8)
        v = Voce(f"risultati|{st}|{w}", "risultati", f"Risultati week {w}", ADESSO + timedelta(days=3),
                 f"🏈 NFL, week {w}: tutti i risultati e i migliori della settimana.\n\nClassifica, statistiche e cronache:\n"
                 f"👉 {SITO}/nfl/week/{st}-{w}.html\n\n{tag('NFL', 'NFLItalia', 'FootballAmericano', 'PureStats')}")
        css1 = """.cop{position:absolute;inset:0;background:radial-gradient(circle at 80% 20%,#3A1618 0,#0B0F1A 60%)}
.big{position:absolute;right:-30px;top:120px;font:800 760px/0.8 'Barlow Condensed';color:transparent;-webkit-text-stroke:3px #232C42}
.tit{position:absolute;left:64px;right:64px;bottom:250px}.tit h1{font-size:150px}
.num{position:absolute;left:64px;right:64px;bottom:120px;display:flex;gap:56px}
.num b{display:block;font:800 64px 'Barlow Condensed'}.num span{font:700 19px Inter;letter-spacing:2px;color:#A3ADC2;text-transform:uppercase}"""
        media = f"{tot / len(ps):.1f}".replace(".", ",")
        v.slide.append((css1, f'<div class="cop"></div><div class="big">{w}</div>' + testata("Risultati") +
                        f'<div class="tit"><div class="sotto">NFL · stagione {st}</div><h1>Week {w}<br><span class="rosso">i risultati</span></h1></div>'
                        f'<div class="num"><div><b>{len(ps)}</b><span>partite</span></div><div><b>{media}</b><span>punti a partita</span></div>'
                        f'<div><b>{vicine}</b><span>decise da 8 punti o meno</span></div></div>' + piede(1, 3)))
        alto = 78 if len(ps) <= 13 else 66
        righe = ""
        for p in ps:
            a_, b_ = p["po"] > p["pc"], p["pc"] > p["po"]
            righe += (f'<div class="r"><div class="lato">{ST.svg(p["ospite"])}<span class="n{" v" if a_ else ""}">{e(nome(p["ospite"]))}</span></div>'
                      f'<div class="pt"><b class="{"v" if a_ else ""}">{p["po"]}</b><i>–</i><b class="{"v" if b_ else ""}">{p["pc"]}</b></div>'
                      f'<div class="lato dx"><span class="n{" v" if b_ else ""}">{e(nome(p["casa"]))}</span>{ST.svg(p["casa"])}</div></div>')
        css2 = f""".lista{{position:absolute;top:150px;left:64px;right:64px}}
.r{{display:grid;grid-template-columns:1fr 210px 1fr;align-items:center;height:{alto}px;border-top:1px solid #232C42}}
.lato{{display:flex;align-items:center;gap:14px}}.lato.dx{{justify-content:flex-end}}.lato .st{{width:50px;height:50px}}
.n{{font:600 27px Inter;color:#A3ADC2}}.n.v{{color:#F5F7FB;font-weight:800}}
.pt{{display:flex;justify-content:center;gap:14px;font:800 46px 'Barlow Condensed';color:#A3ADC2}}.pt b.v{{color:#F5F7FB}}.pt i{{font-style:normal;color:#4B5563}}"""
        v.slide.append((css2, testata(f"Week {w} · punteggi") + f'<div class="lista">{righe}</div>' + piede(2, 3)))
        mig = {}
        for p in ps:
            for lato, sq in (("giocatoriCasa", p["casa"]), ("giocatoriOspite", p["ospite"])):
                for g in p.get(lato) or []:
                    if g.get("misura") in ("yard passate", "yard corse", "yard ricevute") and g["valore"] > mig.get(g["misura"], ({"valore": -1},))[0]["valore"]:
                        mig[g["misura"]] = (g, sq)
        schede = ""
        for misura, titolo in (("yard passate", "Il lancio"), ("yard corse", "La corsa"), ("yard ricevute", "La ricezione")):
            if misura not in mig:
                continue
            g, sq = mig[misura]
            schede += (f'<div class="sc">{stemma(sq, 96)}<div class="t"><div class="ti">{titolo}</div><div class="nm">{e(g["nome"])}</div>'
                       f'<div class="dt">{e(nome(sq))} · {e(g.get("ruolo", ""))}{" · " + e(", ".join(g["dettagli"])) if g.get("dettagli") else ""}</div></div>'
                       f'<div class="v"><b>{e(g["valore"])}</b><span>{e(misura)}</span></div></div>')
        css3 = """.tit{position:absolute;top:150px;left:64px}.tit h1{font-size:96px}
.lista{position:absolute;top:470px;left:64px;right:64px;display:flex;flex-direction:column;gap:30px}
.sc{display:flex;align-items:center;gap:28px;background:#131A2B;border:1px solid #232C42;border-radius:26px;padding:34px 36px}
.t{flex:1}.ti{font:800 24px 'Barlow Condensed';letter-spacing:3px;color:#EF4444;text-transform:uppercase}
.nm{font:800 46px/1.05 'Barlow Condensed';text-transform:uppercase;margin-top:4px}.dt{font:600 21px Inter;color:#A3ADC2;margin-top:6px}
.v{text-align:right}.v b{display:block;font:800 84px/0.9 'Barlow Condensed'}.v span{font:700 17px Inter;letter-spacing:2px;color:#A3ADC2;text-transform:uppercase}"""
        v.slide.append((css3, testata(f"Week {w} · migliori") + '<div class="tit"><h1>I migliori<br><span class="rosso">della week</span></h1></div>'
                        f'<div class="lista">{schede}</div>' + piede(3, 3)))
        out.append(v)
    return out


def accadde():
    """Accadde oggi (12/12/2026, Valerio: «non solo il risultato»): carosello di 3 slide con il perché, i protagonisti,
    i numeri e l'azione decisiva, tutti da scripts/accadde.py (nflverse). Dal 16/12/2026 carosello «Prima pagina» con quiz
    (scripts/caroselli.py); le voci di versioni vecchie restano a 1 slide finché il giro NFL non le rifà."""
    x = (H.get("accadde") or {}).get(f"{OGGI:%m-%d}")
    if not x:
        return []
    if int(x.get("versione") or 0) < 3:
        return accadde_semplice(x)
    # 01/01/2027 (Valerio): basta «Sotto di N e poi vincono»: il ricordo si racconta come le Leggende. Il testo lo scrive ogni
    # giorno l'attività programmata in data/accadde/<giorno di uscita>.json; senza racconto si aspetta fino alle 9, poi titolo neutro.
    rac = privato(f"accadde/{OGGI.isoformat()}.json")
    if rac and rac.get("data") != x["data"]:
        print(f"accadde: il racconto parla del {rac.get('data')}, la partita è del {x['data']}: non lo uso")
        rac = None
    if not rac and ADESSO.astimezone(ROMA).hour < 9:
        print("accadde: racconto di oggi non ancora pronto, aspetto fino alle 9")
        return []
    a, m, g = x["data"].split("-")
    vc = x["pc"] > x["po"]
    nv, np_ = (x["nomeCasa"], x["nomeOspite"]) if vc else (x["nomeOspite"], x["nomeCasa"])
    turno = {"SB": "nel Super Bowl", "CON": "nella finale di conference", "DIV": "nel turno di division",
             "WC": "nella wild card"}.get(x["tipo"], f"nella week {x['settimana']} della stagione {x['stagione']}")
    casa, osp = x["casa"], x["ospite"]
    sc, so = stemma(casa, 100), stemma(osp, 100)
    corto = lambda n: n.split()[-1] if n != "Washington Football Team" else "Washington"
    kv, kp = corto(nv), corto(np_)
    (sv, pv), (sp, pp) = ((sc, x["pc"]), (so, x["po"])) if vc else ((so, x["po"]), (sc, x["pc"]))
    et, marc, ot, pr = "Accadde oggi", x.get("marcature") or [], bool(x.get("supplementari")), x.get("prestazione")
    data_l = f"{int(g)} {MESI[int(m) - 1]} {a}"
    rim, u = x.get("rimonta") or 0, K.sorpasso(marc, vc)
    tardi = u and not ot and u["q"] == 4 and u["sec"] <= 120
    # titolo della copertina: dal motivo più forte, mai il numero che il quiz chiede di indovinare
    if rac:
        righe = [str(z) for z in rac["titolo"]]
    elif rim >= 33:
        righe = ["La rimonta", "più grande", "*di sempre"]
    elif x["tipo"] == "SB":
        righe = ["Il Super Bowl", "*dei " + kv]
    elif tardi:
        righe = ["Decisa a", f"*{u['sec']} secondi" if u["sec"] < 60 else f"*{u['sec'] // 60}:{u['sec'] % 60:02d}", "dalla fine"]
    elif ot:
        righe = ["Un’ora di gioco", "*non basta"]
    elif x["tipo"] in ("CON", "DIV", "WC"):
        righe = [{"CON": "La finale", "DIV": "Il turno", "WC": "La notte"}[x["tipo"]], {"CON": "*di conference", "DIV": "*di division", "WC": "*di wild card"}[x["tipo"]]]
    elif pv - pp <= 3:
        righe = ["Finisce", "*per un punto" if pv - pp == 1 else f"*per {K.NUMERI[pv - pp]} punti"]
    else:
        righe = [f"{pv + pp} punti", "*in una partita"]
    foto, cred = foto_stadio(x.get("stadio"))
    col = [(_STEMMI.get("nfl") or {}).get(s_, {}).get("c1") or "#1B2338" for s_ in ((casa, osp) if vc else (osp, casa))]
    # didascalia: solo fatti presenti nei dati, senza la risposta del quiz
    testo = [f"📅 Accadde oggi, {data_l}, {turno}: {x['nomeOspite']} {x['po']}, {x['nomeCasa']} {x['pc']}" + (" dopo i supplementari." if ot else ".")]
    if rac:
        testo = ["📅 " + rac["didascalia"].strip()]
    elif u and (tardi or ot):
        testo.append(f"Decide {u['chi']}: {u['come'][:1].lower() + u['come'][1:]}, {K.momento(u)}.")
    v = Voce(f"accadde|{OGGI.isoformat()}", "accadde", f"Accadde oggi {OGGI:%d/%m}",
             datetime(OGGI.year, OGGI.month, OGGI.day, 23, 59, tzinfo=ROMA), "")
    v.slide.append(K.copertina(et, data_l, [sv, sp], foto, cred, righe=righe, colori=col))
    if rac:
        v.aggiungi(K.slide(K.PAP, et, K.box(64, 190, 952, K.H("<br>".join(e(z) for z in rac["titoloRacconto"]), min(K.adatta(z, 112, 940) for z in rac["titoloRacconto"]), K.INK))
                           + K.box(64, 480, 930, "".join(K.P(e(p), 46, "#2B3448", 500, "margin-bottom:34px") for p in rac["paragrafi"][:3]))))
    else:
        v.aggiungi(K.numero_chiave(et, marc, vc, kv, kp, pv, pp, ot, escludi_scarto=True))
    b = x.get("basso")
    if b:
        stato = f"avanti {b['vince']}–{b['perde']}" if b["vince"] > b["perde"] else f"in parità, {b['vince']}–{b['perde']}" if b["vince"] == b["perde"] else f"sotto {b['vince']}–{b['perde']}"
        v.aggiungi(K.possibilita(et, b["p"], f"Le possibilità dei {kv} {stato}, a {b['tempo']} dalla fine {'del' if b['quarto'] != 4 else 'dell’'}{' ' if b['quarto'] != 4 else ''}{K.QUARTO[b['quarto']]}."))
    v.aggiungi(K.marcature(et, marc, vc, {"c": sc, "o": so}))
    if pr:
        chi = pr["nome"]
        dom, cosa, un = {"lancio": (f"Quante yard ha lanciato {chi}?", "Yard lanciate", "yard"), "corsa": (f"Quante yard ha corso {chi}?", "Yard di corsa", "yard"),
                         "ricezione": (f"Quante yard ha ricevuto {chi}?", "Yard ricevute", "yard"), "sack": (f"Quanti sack ha fatto {chi}?", "Sack", "sack")}[pr["stat"]]
        val, giusta = K.risposte(pr["valore"], x["data"], {"lancio": 530, "corsa": 280, "ricezione": 300}.get(pr["stat"], 99))
        v.aggiungi(K.domanda(et, dom, val, un))
        v.aggiungi(K.protagonista(et, pr["valore"], cosa, chi, stemma(pr["squadra"], 100), pr["dettagli"], giusta))
        testo.append(f"\n{dom} {', '.join(f'{l}) {n}' for l, n in zip('ABC', val))}. Scrivi la lettera nei commenti, poi scorri.")
    nu = x.get("numeri") or {}
    if nu.get("casa") and nu.get("ospite"):
        n1, n2 = (nu["casa"], nu["ospite"]) if vc else (nu["ospite"], nu["casa"])
        v.aggiungi(K.numeri(et, "I numeri", sv, sp, [(l, n1[k], n2[k], n1[k], n2[k]) for l, k in (
            ("Yard guadagnate", "yard"), ("Yard lanciate", "yardLancio"), ("Yard di corsa", "yardCorsa"), ("Primi down", "primiDown"), ("Palle perse", "pallePerse"))]))
    fine = (f"Ai supplementari, con {u['chi']}. " if ot and u and u["q"] >= 5 else "Ai supplementari. " if ot else f"Decide {u['chi']}, {K.momento(u)}. " if tardi else "")
    v.slide.append(K.finale(et, [(sv, kv, pv), (sp, kp, pp)], fine + ("Avevi indovinato? " if pr else "") + "Domani un’altra partita, un’altra domanda.", "Segui @purestats1"))
    v.didascalia = " ".join(testo) + f"\n\nOgni giorno una partita dalla storia della NFL. Segui @purestats1\n\n{tag('NFL', 'StoriaNFL', 'AccaddeOggi', 'NFLItalia', 'PureStats')}"
    return [v]


def privato(percorso):
    """File di lavoro in data/ (mai pubblicati sul sito): None se non c'è."""
    try:
        with open(os.path.join(RADICE, "data", percorso), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def foto_stadio(stadio):
    """Foto già usata dagli articoli, solo se è lo stesso impianto (anche con un nome di allora); altrimenti i colori delle squadre."""
    n = STADI_STORICI.get(stadio or "", stadio or "")
    f = re.sub(r"[^A-Za-z0-9]+", "_", n).strip("_") + ".jpg"
    cr = (leggi("articoli/stadi/crediti.json", {}) or {}).get(f)
    if not n or not isinstance(cr, dict) or not os.path.exists(os.path.join(R, "articoli/stadi", f)):
        return "", ""
    return f"file://{R}/articoli/stadi/{f}", credito({"fotoCrediti": cr})


# stadi che hanno cambiato nome restando lo stesso impianto
STADI_STORICI = {"Heinz Field": "Acrisure Stadium", "FedExField": "Northwest Stadium", "FedEx Field": "Northwest Stadium", "Paul Brown Stadium": "Paycor Stadium",
                 "CenturyLink Field": "Lumen Field", "Qwest Field": "Lumen Field", "Seahawks Stadium": "Lumen Field",
                 "Sports Authority Field at Mile High": "Empower Field at Mile High", "INVESCO Field at Mile High": "Empower Field at Mile High",
                 "Invesco Field at Mile High": "Empower Field at Mile High", "Broncos Stadium at Mile High": "Empower Field at Mile High",
                 "University of Phoenix Stadium": "State Farm Stadium", "Mercedes-Benz Superdome": "Caesars Superdome", "Louisiana Superdome": "Caesars Superdome",
                 "Reliant Stadium": "NRG Stadium", "Arrowhead Stadium": "GEHA Field at Arrowhead Stadium", "Cowboys Stadium": "AT&T Stadium",
                 "TIAA Bank Stadium": "EverBank Stadium", "TIAA Bank Field": "EverBank Stadium", "EverBank Field": "EverBank Stadium", "Alltel Stadium": "EverBank Stadium",
                 "Sun Life Stadium": "Hard Rock Stadium", "Dolphin Stadium": "Hard Rock Stadium", "Pro Player Stadium": "Hard Rock Stadium",
                 "Ericsson Stadium": "Bank of America Stadium", "New Meadowlands Stadium": "MetLife Stadium", "PSINet Stadium": "M&T Bank Stadium"}


def accadde_semplice(x):
    a, m, g = x["data"].split("-")
    vc = x["pc"] > x["po"]
    note = x.get("note") or []
    nota = note[-1] if note else ""
    nota = re.sub(r"^la partita", "La partita", nota)
    v = Voce(f"accadde|{OGGI.isoformat()}", "accadde", f"Accadde oggi {OGGI:%d/%m}",
             datetime(OGGI.year, OGGI.month, OGGI.day, 23, 59, tzinfo=ROMA),
             f"📅 Accadde oggi, {int(g)} {MESI[int(m) - 1]} {a}: {x['nomeOspite']} {x['po']}, {x['nomeCasa']} {x['pc']}.\n"
             f"{nota[:1].upper() + nota[1:] + '.' if nota else ''}\n\nOgni giorno una partita dalla storia della NFL:\n"
             f"👉 {SITO}\n\n{tag('NFL', 'StoriaNFL', 'AccaddeOggi', 'PureStats')}")
    css = """.cop{position:absolute;inset:0;background:radial-gradient(circle at 20% 15%,#3A1618 0,#0B0F1A 55%)}
.data{position:absolute;top:150px;left:64px;right:64px}.data .q{font:800 26px Inter;letter-spacing:5px;color:#EF4444}
.data h1{font-size:124px;margin-top:8px}.data .an{font:700 30px Inter;color:#A3ADC2;margin-top:6px}
.ris{position:absolute;left:64px;right:64px;top:540px;background:#131A2B;border:1px solid #232C42;border-radius:28px;padding:40px 44px}
.r{display:flex;align-items:center;gap:24px;padding:14px 0}.r .n{flex:1;font:800 48px 'Barlow Condensed';text-transform:uppercase;color:#A3ADC2}
.r .p{font:800 96px/1 'Barlow Condensed';color:#6B7690}.r.v .n,.r.v .p{color:#fff}.r .qb{font:600 19px Inter;color:#8A93A8;text-transform:none}
.note{position:absolute;left:64px;right:64px;top:1000px;font:600 38px/1.35 Inter;color:#C9D1E0}"""
    riga = lambda s, n, qb, pt, vv: (f'<div class="r{" v" if vv else ""}">{stemma(s, 90)}<div class="n">{e(n)}'
                                     f'{"<div class=qb>QB " + e(qb) + "</div>" if qb else ""}</div><div class="p">{pt}</div></div>')
    v.slide.append((css, '<div class="cop"></div>' + testata("Accadde oggi") +
                    f'<div class="data"><div class="q">ACCADDE OGGI</div><h1>{int(g)} {MESI[int(m) - 1]} {a}</h1>'
                    f'<div class="an">{x["anni"]} anni fa · {e(x.get("stadio", ""))}</div></div>'
                    f'<div class="ris">{riga(x["ospite"], x["nomeOspite"], x.get("qbOspite"), x["po"], not vc)}'
                    f'{riga(x["casa"], x["nomeCasa"], x.get("qbCasa"), x["pc"], vc)}</div>'
                    f'<div class="note">{e(nota[:1].upper() + nota[1:]) + "." if nota else ""}</div>' + piede(1, 1)))
    return [v]


def _ufficiale():
    """Teste di serie e qualificate ufficiali (attività programmata del martedì), solo se fresche: al massimo 3 giorni."""
    u = privato("playoff_ufficiale.json")
    if not u or (OGGI - datetime.fromisoformat(u["aggiornato"]).date()).days not in range(0, 4):
        return None
    if any(len(u[c]) != 7 for c in ("AFC", "NFC")):
        raise ValueError("playoff_ufficiale.json: servono 7 squadre per conference")
    return u


def corsa():
    """Corsa ai playoff (01/01/2027, Valerio: 5 slide «Campo»). Si ferma da sola quando non c'è più niente da decidere."""
    cs, u = H.get("corsa") or {}, _ufficiale()
    if not cs.get("squadre") or not u or int(cs.get("settimana") or 0) != u["settimanaGiocata"] + 1:
        return []
    w, data_l = u["settimanaGiocata"], f"{OGGI.day}{'°' if OGGI.day == 1 else ''} {MESI[OGGI.month - 1]}"
    slide = Z.corsa(cs, u, data_l, 18 - w)
    if not slide:
        return []
    vere, posti = [x for x in Z.in_lotta(cs, u) if x["p"] >= .01][:12], 14 - len(u["qualificate"])
    v = Voce(f"corsa|{cs['stagione']}|{w}|campo", "corsa", f"Corsa ai playoff dopo la week {w}", ADESSO + timedelta(days=3),
             f"📈 Dopo la Week {w} {'resta un posto' if posti == 1 else f'restano {Z.NUM[posti]} posti'} ai playoff e {Z.NUM[len(vere)]} squadre ci sperano ancora: "
             f"{', '.join(nome(x['squadra']) for x in vere)}. Tu chi vedi dentro?\n\nClassifiche e partite decisive:\n👉 {SITO}\n\n{tag('NFL', 'NFLPlayoffs', 'NFLItalia', 'PureStats')}")
    v.slide = slide
    return [v]


def tabellone():
    """Tabellone «Biglietti» (scelto da Valerio il 01/01/2027). Sfondo di Valerio (Gemini) in data/social/tabellone.jpg."""
    u = _ufficiale()
    if not u or not u.get("tabellone"):
        return []
    w, sf = u["settimanaGiocata"], os.path.join(RADICE, "data/social/tabellone.jpg")
    finale = w >= 18
    v = Voce(f"tabellone|{u['stagione']}|{w}", "tabellone", "Il tabellone dei playoff" + ("" if finale else f" dopo la week {w}"), ADESSO + timedelta(days=3),
             ("🎟️ Il tabellone dei playoff NFL è completo: 14 squadre, un solo Super Bowl. Chi arriva in fondo?" if finale else
              f"🎟️ Se i playoff cominciassero oggi, il tabellone sarebbe questo. Ma qualche biglietto è ancora in bilico: chi lo perde?")
             + f"\n\n👉 {SITO}\n\n{tag('NFL', 'NFLPlayoffs', 'SuperBowl', 'NFLItalia', 'PureStats')}")
    v.slide = Z.tabellone(H.get("corsa") or {}, u, "Playoff 2026" if finale else f"Dopo la Week {w}", f"file://{sf}" if os.path.exists(sf) else "")
    return [v]


def draft():
    """Draft 2027 «Lavagna» (01/01/2027): i contenuti li scrive l'attività del mercoledì, qui si disegnano soltanto."""
    ed = privato(f"draft/{OGGI.isoformat()}.json")
    if not ed:
        return []
    v = Voce(f"draft|{OGGI.isoformat()}", "draft", ed["titolo"], ADESSO + timedelta(days=2), ed["didascalia"].strip())
    v.slide = Z.draft(ed)
    return [v]


# ------------------------------------------------------------------ coda
def controlla(v):
    """Nessun termine da scommesse nelle didascalie e nelle slide (stessa regola delle pagine pubbliche)."""
    testo = v.didascalia + " " + re.sub(r"<[^>]+>|\{[^}]*\}", " ", " ".join(c for _s, c in v.slide))
    trovati = sorted({m.group(0).lower() for m in VIETATE_NUOVE.finditer(testo)})
    return trovati


def main():
    argomenti = [a for a in sys.argv[1:] if not a.startswith("--")]
    prova = "--prova" in sys.argv
    if len(argomenti) != 1:
        sys.exit("uso: python3 scripts/social.py <cartella del ramo social> [--prova]")
    ramo = tempfile.mkdtemp(prefix="social_prova_") if prova else argomenti[0]
    os.makedirs(ramo, exist_ok=True)
    percorso_coda = os.path.join(ramo, "coda.json")
    try:
        with open(percorso_coda, encoding="utf-8") as f:
            coda = json.load(f)
    except (OSError, ValueError):
        coda = {"voci": [], "fatti": {}}
    fatti = coda.get("fatti") or {}
    voci_nuove, saltati, ritoccate = [], [], 0
    for produttore in (guida, carte, leggende, articoli, risultati, accadde, corsa, tabellone, draft):
        try:
            candidati = produttore()
        except Exception as x:                     # noqa: BLE001 - un tipo che fallisce non ferma gli altri
            print(f"{produttore.__name__}: dati non leggibili ({type(x).__name__}: {x}), salto questo tipo")
            continue
        for v in candidati:
            vecchia = next((x for x in coda.get("voci") or [] if x["chiave"] == v.chiave), None)
            rifai = bool(vecchia) and v.grafica > (vecchia.get("grafica") or 1)   # il server pubblica una volta sola per chiave
            if v.chiave in fatti and not prova and not rifai:
                # già in coda con «link in bio»: solo la didascalia passa al link diretto (il server la rilegge all'uscita)
                if vecchia and v.tipo != "guida" and "link in bio" in vecchia["didascalia"] and "link in bio" not in v.didascalia and not controlla(v):
                    vecchia["didascalia"] = v.didascalia
                    ritoccate += 1
                    print(f"{v.chiave}: didascalia aggiornata con il link diretto")
                continue
            if v.scade <= ADESSO:
                continue
            vietate = controlla(v)
            if vietate:
                print(f"{v.chiave}: NON preparato, contiene termini vietati nella parte pubblica: {', '.join(vietate)}")
                continue
            cart = os.path.join(ramo, v.cartella())
            os.makedirs(cart, exist_ok=True)
            try:
                immagini = []
                for i, (css, corpo) in enumerate(v.slide, 1):
                    dest = os.path.join(cart, f"{i}.jpg")
                    fotografa(dest, css, corpo)
                    immagini.append(f"{v.cartella()}/{i}.jpg")
                video = None
                if v.video:
                    v.video(os.path.join(cart, "reel.mp4"))
                    video = f"{v.cartella()}/reel.mp4"
            except Exception as x:                 # noqa: BLE001
                shutil.rmtree(cart, ignore_errors=True)
                saltati.append(v.chiave)
                print(f"{v.chiave}: immagini non riuscite ({x}), riprovo al prossimo giro")
                continue
            voci_nuove.append({"chiave": v.chiave, "tipo": v.tipo, "titolo": v.titolo, "immagini": immagini, "video": video,
                               "didascalia": v.didascalia, "ai": v.ai, "grafica": v.grafica, "creato": ADESSO.isoformat(timespec="minutes"),
                               "scade": v.scade.astimezone(timezone.utc).isoformat(timespec="minutes")})
            fatti[v.chiave] = ADESSO.isoformat(timespec="minutes")
            print(f"{v.chiave}: pronto ({len(immagini)} immagini{', reel' if video else ''})")
    if prova:
        print(f"Prova: file in {ramo}, coda non toccata")
        return
    # pulizia: via le voci (e i loro file) più vecchie di GIORNI_TENUTI, «fatti» tenuti 60 giorni
    limite = ADESSO - timedelta(days=GIORNI_TENUTI)
    nuove = {x["chiave"] for x in voci_nuove}
    tenute = [x for x in coda.get("voci") or [] if datetime.fromisoformat(x["creato"]) >= limite and x["chiave"] not in nuove] + voci_nuove
    cartelle = {x["immagini"][0].split("/")[0] if x["immagini"] else (x["video"] or "/").split("/")[0] for x in tenute}
    for nome_c in os.listdir(ramo):
        p = os.path.join(ramo, nome_c)
        if os.path.isdir(p) and nome_c not in cartelle and not nome_c.startswith("."):
            shutil.rmtree(p)
    fatti = {k: t for k, t in fatti.items() if datetime.fromisoformat(t) >= ADESSO - timedelta(days=60)}
    if not voci_nuove and not ritoccate and len(tenute) == len(coda.get("voci") or []) and coda.get("voci") is not None:
        print("Nessuna novità: il ramo «social» resta com'è")
        return
    open(os.environ.get("SOCIAL_SEGNALE", os.path.join(tempfile.gettempdir(), "social_cambiato")), "w").close()
    with open(percorso_coda + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"aggiornato": ADESSO.isoformat(timespec="minutes"), "voci": tenute, "fatti": fatti}, f, ensure_ascii=False, indent=1)
    os.replace(percorso_coda + ".tmp", percorso_coda)
    print(f"Coda: {len(voci_nuove)} nuove, {len(tenute)} in tutto" + (f", {len(saltati)} da riprovare" if saltati else ""))


if __name__ == "__main__":
    main()
