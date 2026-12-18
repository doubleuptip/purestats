"""Caroselli social «Prima pagina» (16/12/2026, scelta di Valerio: versione B tra tre proposte).

Modello unico per i post automatici di Instagram e Facebook, usato da scripts/social.py:
  · Accadde oggi: con il quiz (domanda con tre risposte e, nella slide dopo, la risposta). Il quiz c'è SOLO qui.
  · Anteprime, cronache e bowl: stesso stile, MAI quiz (Valerio, 16/12/2026).
Ogni funzione restituisce una slide 1080×1350 come (css, corpo) per social.fotografa. Se un dato manca la slide non si fa.
Nessuno spazio sponsor, nessun logo ufficiale: solo stemmi PureStats e foto già usate dal sito, con i crediti.
"""
import html
import random
import re

INK, RED, PAP, GR, LN, PAN = "#0B0F1A", "#EF4444", "#F5F7FB", "#A3ADC2", "#232C42", "#131A2B"
CHIARO, ROSSO2, SCURO = "#C9D1E0", "#C81E1E", "#4A5468"          # testo su scuro, rosso su chiaro, grigio su chiaro
BC = "font-family:'Barlow Condensed',sans-serif;font-weight:800;"
IN = "font-family:Inter,sans-serif;"
CSS = "h1,h2,h3{letter-spacing:0;text-transform:none}"
NUMERI = ["zero", "una", "due", "tre", "quattro", "cinque", "sei", "sette", "otto"]
QUARTO = {1: "primo quarto", 2: "secondo quarto", 3: "terzo quarto", 4: "ultimo quarto"}
FRECCIA = ('<svg width="96" height="36" viewBox="0 0 84 36" fill="none" stroke="%s" stroke-width="6" stroke-linecap="round" '
           'stroke-linejoin="round" style="flex:none"><path d="M4 18H78M62 4l16 14-16 14"/></svg>')
e = lambda x: html.escape(str(x), quote=False)

TEMA_SCURO = False   # True solo mentre social.py prepara anteprime e cronache NFL (17/12/2026, Valerio: NFL nera, college/bowl/accadde oggi chiari)
T = lambda chiaro, scuro: scuro if TEMA_SCURO else chiaro
LOGO = ""            # lo imposta social.py (stesso disegno del sito)

# Playoff college (18/12/2026, Valerio): tema proprio «viola notte, lavanda e ghiaccio», diverso da NFL (nero), bowl/college
# (chiaro), Attacco contro Difesa (blu notte e rosso), Play of the Week (rosso) e guida TV (nero e giallo). social.py prepara le
# slide col tema scuro e poi le passa a viola(): i colori del tema scuro diventano quelli viola; il rosso resta solo nel logo.
TEMA_PLAYOFF = False
ROSSO_LOGO = "#EF4445"      # rosso del logo nei playoff: uguale a vista, ma viola() non lo tocca
VIOLA = {"#0B0F1A": "#0D0720", "#131A2B": "#1E1240", "#232C42": "#3B2A6B", "#A3ADC2": "#B9ADE6", "#C9D1E0": "#DDD6FE",
         "#EF4444": "#8B5CF6", "#C81E1E": "#6D28D9", "#F5F7FB": "#F3F0FF", "#4A5468": "#5B4E86", "#1E2740": "#2A1660",
         "#3A4663": "#4C3A85", "#2B3448": "#4B3F72", "#1B2338": "#24124F", "#2B3650": "#3B1E7A", "#C5CCDA": "#CFC5F2"}
FILO_PLAYOFF = ('<div style="position:absolute;left:0;right:0;top:0;height:10px;z-index:9;'
                'background:linear-gradient(90deg,#7C3AED,#C4B5FD,#67E8F9)"></div>')


def viola(sl):
    """Slide (css, corpo) nei colori dei playoff college, con il filo viola-ghiaccio in alto."""
    if not sl:
        return sl
    css, corpo = sl
    sostituisci = lambda t: re.sub("|".join(VIOLA), lambda m: VIOLA[m.group(0).upper()], t, flags=re.I)
    corpo = sostituisci(corpo)
    i = corpo.find(">") + 1                 # dentro il primo riquadro della slide, sopra tutto
    return sostituisci(css), corpo[:i] + FILO_PLAYOFF + corpo[i:]


# ------------------------------------------------------------------ mattoni
def stemma(st, px):
    """st = SVG dello stemma PureStats già pronto (social.stemma)."""
    return re.sub(r'class="st"( style="[^"]*")?', f'style="display:block;flex:none;width:{px}px;height:{px}px"', st, count=1)


def box(x, y, w, c, extra="", h=None):
    return f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;{f"height:{h}px;" if h else ""}{extra}">{c}</div>'


def unito(t):
    """I punteggi (13–30) non si spezzano mai a fine riga."""
    return re.sub(r"(\d+[–-]\d+)", r'<span style="white-space:nowrap">\1</span>', t)


def H(t, px, col=PAP, lh=.92, extra=""):
    return f'<h2 style="margin:0;{BC}font-size:{px}px;line-height:{lh};text-transform:uppercase;color:{col};text-wrap:balance;{extra}">{t}</h2>'


def P(t, px=38, col=CHIARO, w=600, extra=""):
    return f'<p style="margin:0;{IN}font-weight:{w};font-size:{px}px;line-height:1.35;color:{col};text-wrap:pretty;{extra}">{unito(t)}</p>'


# larghezza di ogni carattere (in em) di Barlow Condensed 800, dal file docs/font/barlow-condensed-latin-800-normal.woff2
LARGHEZZE = {'A': 0.508,
 'B': 0.477,
 'C': 0.47,
 'D': 0.48,
 'E': 0.441,
 'F': 0.427,
 'G': 0.473,
 'H': 0.483,
 'I': 0.235,
 'J': 0.462,
 'K': 0.505,
 'L': 0.437,
 'M': 0.558,
 'N': 0.522,
 'O': 0.479,
 'P': 0.474,
 'Q': 0.467,
 'R': 0.481,
 'S': 0.454,
 'T': 0.485,
 'U': 0.48,
 'V': 0.506,
 'W': 0.707,
 'X': 0.49,
 'Y': 0.492,
 'Z': 0.419,
 'À': 0.508,
 'È': 0.441,
 'É': 0.441,
 'Ì': 0.235,
 'Ò': 0.479,
 'Ù': 0.48,
 '0': 0.456,
 '1': 0.294,
 '2': 0.451,
 '3': 0.446,
 '4': 0.508,
 '5': 0.45,
 '6': 0.451,
 '7': 0.422,
 '8': 0.446,
 '9': 0.446,
 ' ': 0.2,
 '.': 0.235,
 ',': 0.223,
 ':': 0.298,
 ';': 0.246,
 "'": 0.188,
 '’': 0.211,
 '-': 0.337,
 '–': 0.383,
 '/': 0.444,
 '%': 0.761,
 '?': 0.462,
 '!': 0.289,
 '(': 0.343,
 ')': 0.343,
 '°': 0.359,
 'º': 0.301,
 'ª': 0.298}


def largo(t, px):
    """Larghezza di un testo maiuscolo in Barlow Condensed 800."""
    return sum(LARGHEZZE.get(c, .5) for c in re.sub(r"<[^>]+>", "", t).upper()) * px


def adatta(t, px, w):
    """Corpo più grande, fino a px, con cui una riga sta in w."""
    return min(px, int(px * w / max(largo(t, px), 1)))


def adatta_testo(parole, px, w, h, lh=.94):
    """Corpo più grande con cui le parole, mandate a capo, stanno in w × h."""
    while px > 50:
        righe, x = 1, 0
        for p in parole:
            l = largo(p, px)
            if x and x + .2 * px + l > w:
                righe, x = righe + 1, 0
            x += l + (.2 * px if x else 0)
        if righe * px * lh <= h and max(largo(p, px) for p in parole) <= w:
            return px
        px -= 2
    return px


def testata(et, fondo):
    fg, acc, sec = {INK: (PAP, RED, GR), PAP: (INK, ROSSO2, SCURO), RED: (INK, PAP, INK)}[fondo]
    if TEMA_PLAYOFF and acc in (RED, ROSSO2):
        acc = ROSSO_LOGO                    # nei playoff il rosso resta solo nel logo
    logo = LOGO.replace("#F5F7FB", "@@").replace("#EF4444", acc).replace("@@", fg).replace('class="logo"', 'style="width:66px;height:51px"')
    return box(64, 52, 952, f'<div style="display:flex;align-items:center;gap:16px">{logo}<div style="{BC}font-size:38px;letter-spacing:1px;'
               f'color:{fg}">PURE<span style="color:{acc}">STATS</span></div></div><div style="{IN}font-weight:700;font-size:26px;color:{sec}">'
               f'{e(et)}</div>', "display:flex;align-items:center;justify-content:space-between;")


def slide(fondo, et, c, testa=True):
    return (CSS, f'<div style="position:absolute;inset:0;overflow:hidden;background:{fondo};color:{INK if fondo != INK else PAP}">'
            f'{testata(et, fondo) if testa else ""}{c}</div>')


def evidenzia(t, dentro=False):
    return (f'<span style="display:inline-block;white-space:nowrap;background:{RED};color:{INK};line-height:.98;padding:2px 18px 4px;'
            f'margin:6px 0 6px {0 if dentro else -18}px">{t}</span>')


def bottone(t, y=1130):
    return box(64, y, 952, f'<div style="background:{T(INK, RED)};color:{T(PAP, INK)};padding:0 48px;height:124px;display:flex;align-items:center;{BC}'
               f'font-size:60px">{e(t)}</div>', "display:flex;")


# ------------------------------------------------------------------ slide
CHIAVI = re.compile(r"(?:la |una )?(?:rimonta\w*|sorpasso)|ultimo minuto|intercetto finale|fumble forzato|\w+ vittoria di fila|serie positiva|"
                    r"un punto|passo falso|una notte sola|di corsa|la difesa|\d+[ªº] sfida", re.I)


def copertina(et, scheda, stemmi, foto="", credito="", righe=None, titolo="", colori=None, viraggio=True):
    """righe = titolo già diviso (una riga tra asterischi è evidenziata); titolo = testo libero, con una parola chiave evidenziata."""
    if foto:
        filtro = ('<svg width="0" height="0" style="position:absolute"><filter id="duo" color-interpolation-filters="sRGB"><feColorMatrix values='
                  '".33 .5 .17 0 0 .33 .5 .17 0 0 .33 .5 .17 0 0 0 0 0 1 0"/><feComponentTransfer><feFuncR type="table" tableValues=".043 .2 .45 .86"/>'
                  '<feFuncG type="table" tableValues=".059 .24 .5 .89"/><feFuncB type="table" tableValues=".102 .34 .62 .94"/>'
                  '</feComponentTransfer></filter></svg>') if viraggio else ""
        alto = filtro + box(0, 148, 1080, "", f"background:url('{foto}') center/cover;{'filter:url(#duo);' if viraggio else ''}", 652)
    else:                                   # senza foto: i colori delle due squadre, divisi in diagonale
        c1, c2 = colori or ("#1B2338", "#2B3650")
        alto = (f'<svg style="position:absolute;left:0;top:148px" width="1080" height="652" viewBox="0 0 1080 652"><rect width="1080" height="652" '
                f'fill="{c1}"/><path d="M640 0H1080V652H440Z" fill="{c2}"/><path d="M640 0L440 652" stroke="{INK}" stroke-width="14"/></svg>'
                + box(130, 300, 300, stemma(stemmi[0], 290)) + box(650, 300, 300, stemma(stemmi[1], 290)))
    # playoff college: parte bassa scura (viola notte) con il titolo chiaro, come la proposta approvata il 18/12/2026
    basso, tit_col, fr_col, cr_col = (("background:radial-gradient(900px 500px at 50% 0%,#2A1660 0%,#0D0720 80%);", "#FFFFFE", "#67E8F9", "#B9ADE7")
                                      if TEMA_PLAYOFF else (f"background:{PAP};", INK, INK, SCURO))
    c = box(0, 0, 1080, "", f"background:{INK};", 148) + alto + box(0, 800, 1080, "", basso, 550)
    c += testata(et, INK)
    pxs = min(50, int(50 * 600 / max(largo(scheda, 50) * .93, 1)))
    c += box(64, 706, 760, f'<div style="background:{PAP};color:{INK};padding:0 30px;height:96px;display:flex;align-items:center;{BC}'
             f'font-size:{pxs}px">{e(scheda)}</div>', "display:flex;")
    if foto:
        c += box(776, 678, 240, "".join(stemma(s, 110) for s in stemmi), "display:flex;justify-content:flex-end;gap:14px;")
    if righe:
        px = min(adatta(r.strip("*"), 144, 930) for r in righe)
        t = "<br>".join(evidenzia(e(r.strip("*"))) if r.startswith("*") else e(r) for r in righe)
    else:
        m = max(CHIAVI.finditer(titolo), key=lambda m: len(m.group(0)), default=None)
        prima, dentro, dopo = (titolo[:m.start()], m.group(0), titolo[m.end():]) if m else (titolo, "", "")
        # la punteggiatura resta attaccata alla parola evidenziata
        coda = re.match(r"[,.:;]*", dopo).group(0)
        parole = prima.split() + ([dentro + coda + "n"] if dentro else []) + dopo[len(coda):].split()
        px = adatta_testo(parole, 130, 940, 385, 1.0)
        prima, dopo = (re.sub(r"(\d+)-(\d+)", "\\1\u2011\\2", z) for z in (prima, dopo))
        t = e(prima) + (evidenzia(e(dentro + coda), True) if dentro else "") + e(dopo[len(coda):])
    c += box(64, 826, 952, H(t, px, tit_col, .96, "text-wrap:wrap;" if not righe else ""))
    if credito:
        c += f'<div style="position:absolute;left:64px;bottom:34px;width:830px">{P(e(credito), max(17, min(22, int(22 * 72 / len(credito)))), cr_col, 500, "white-space:nowrap")}</div>'
    c += box(916, 1272, 100, FRECCIA % fr_col)
    return slide(INK, et, c, testa=False)


def numero(et, n, t, p):
    """Un numero enorme e la frase che lo spiega."""
    px = adatta(str(n), 900, 960)
    alto = int(px * .8)
    y = 140 + (720 - alto) // 2 + 20 if alto < 600 else 150
    pt = adatta_testo(t.split(), 112, 952, 210)
    yt = 905 if largo(t, pt) > 952 else 975
    return slide(T(PAP, INK), et, box(50, y, 1030, f'<div style="{BC}font-size:{px}px;line-height:.8;letter-spacing:-.012em;color:{RED}">{e(n)}</div>')
                 + box(64, yt, 952, H(e(t), pt, T(INK, PAP), .94) + P(e(p), 42, T("#2B3448", CHIARO), extra="margin-top:26px")))


def possibilita(et, wp, p):
    """Probabilità di vittoria di chi poi ha vinto, nel momento peggiore: un punto rosso su mille (o su cento)."""
    if wp > .10:
        return None
    mille = wp < .005
    tot = 1000 if mille else 100
    k = max(1, round(wp * tot))
    col, passo, alto_r, r = (40, 24, 24, 7) if mille else (10, 96, 60, 21)
    rossi = {int(tot * .61) + i for i in range(k)}
    dots = "".join(f'<circle cx="{passo / 2 + (i % col) * passo}" cy="{alto_r / 2 + (i // col) * alto_r}" r="{r + (12 if mille else 7) if i in rossi else r}" '
                   f'fill="{RED if i in rossi else "#3A4663"}"/>' for i in sorted(range(tot), key=lambda i: i in rossi))
    alto = (tot // col) * alto_r
    c = box(64, 150, 952, H(f"{k} su {'1.000' if mille else '100'}", 250, lh=.86) + P(e(p), 40, extra="margin-top:20px"))
    c += box(60, 590 + (600 - alto) // 2, 960, f'<svg width="960" height="{alto}" viewBox="0 0 960 {alto}">{dots}</svg>')
    return slide(INK, et, c + box(64, 1256, 952, P("Probabilità di vittoria in quel momento, modello nflverse", 28, GR)))


def lista(et, righe_titolo, voci, fondo=RED):
    """voci = [(grande, nome, dettaglio, stemma o '')]."""
    if not voci:
        return None
    fondo = T(fondo, INK)
    px = min(adatta(r, 124, 952) for r in righe_titolo)
    w = min(330, max(largo(str(v[0]), 88) for v in voci) + 34)
    r = ""
    for a, b, q, s in voci:
        lato = 952 - w - 30 - (130 if s else 0)
        r += (f'<div style="display:flex;align-items:center;gap:30px;flex:1;max-height:250px;border-top:4px solid {T(INK, LN)}"><div style="{BC}font-size:88px;line-height:1;color:{T(INK, RED)};'
              f'width:{w:.0f}px;white-space:nowrap;flex:none">{e(a)}</div><div style="flex:1">'
              + (f'<div style="{BC}font-size:{adatta(b, 62, lato)}px;line-height:1;text-transform:uppercase">{e(b)}</div>' if b else "") +
              f'<div style="{IN}font-weight:700;font-size:{30 if b else 38}px;line-height:1.25;margin-top:{8 if b else 0}px">{unito(e(q))}</div></div>'
              f'{stemma(s, 96) if s else ""}</div>')
    c = box(64, 160, 952, H("<br>".join(e(x) for x in righe_titolo), px, T(INK, PAP), .9))
    return slide(fondo, et, c + box(64, 190 + int(len(righe_titolo) * px * .9) + 20, 952, r, "display:flex;flex-direction:column;",
                                    1290 - 210 - int(len(righe_titolo) * px * .9)))


def domanda(et, testo, valori, unita):
    r = "".join(f'<div style="display:flex;align-items:center;gap:40px;background:{INK};height:196px;padding:0 40px"><div style="{BC}font-size:150px;'
                f'line-height:1;color:{RED};width:96px">{l}</div><div style="{BC}font-size:150px;line-height:1;color:{PAP}">{e(v)}</div><div style="{IN}'
                f'font-weight:700;font-size:34px;color:{CHIARO};flex:1;text-align:right">{e(unita)}</div></div>' for l, v in zip("ABC", valori))
    c = box(64, 160, 952, H(e(testo), adatta_testo(testo.split(), 124, 952, 310, .9), INK, .9))
    c += box(64, 520, 952, r, "display:flex;flex-direction:column;gap:22px;")
    c += box(64, 1222, 952, P("Scrivi la lettera nei commenti, poi gira.", 38, INK, 700) + FRECCIA % INK,
             "display:flex;justify-content:space-between;align-items:center;")
    return slide(PAP, et, c)


def protagonista(et, n, cosa, nome, st, dettagli, risposta=""):
    """Il numero di un giocatore, enorme, con tre dettagli. «risposta» = lettera giusta del quiz (solo Accadde oggi)."""
    px = adatta(str(n), 600, 900 if not risposta else 780)
    c = box(0, 150, 1080, "", f"background:{T(INK, PAN)};", 700)
    c += box(60, 190 + (520 - int(px * .86)) // 2 + 10, 1000, f'<div style="{BC}font-size:{px}px;line-height:.86;letter-spacing:-.01em;color:{PAP}">{e(n)}</div>')
    c += box(64, 752, 952, P(e(cosa), 46, PAP, 700))
    c += box(64, 908, 952, f'<div style="display:flex;align-items:center;gap:28px">{stemma(st, 120)}{H(e(nome), adatta(nome, 124, 800), T(INK, PAP), .9)}</div>')
    c += box(64, 1084, 952, "".join(f'<div style="flex:1;border-top:6px solid {RED};padding-top:18px"><div style="{BC}font-size:96px;line-height:1;'
                                    f'color:{T(INK, PAP)}">{e(a)}</div>{P(e(b), 30, T("#2B3448", CHIARO))}</div>' for a, b in dettagli[:3]), "display:flex;gap:28px;")
    if risposta:
        c += box(716, 178, 300, f'<div style="{IN}font-weight:700;font-size:34px;color:{PAP}">Risposta</div><div style="width:92px;height:92px;border-radius:50%;'
                 f'background:{RED};color:{INK};display:flex;align-items:center;justify-content:center;{BC}font-size:64px">{risposta}</div>',
                 "display:flex;align-items:center;justify-content:flex-end;gap:20px;")
    return slide(T(PAP, INK), et, c)


def giocatori(et, titolo, voci, fondo=PAP, sotto=""):
    """voci = [(stemma o '', nome, ruolo, numero, unità, stato)]."""
    if not voci:
        return None
    fondo = T(fondo, INK)
    fg, sec, filo = (INK, "#2B3448", "#C5CCDA") if fondo == PAP else (PAP, GR, LN)
    r = ""
    for s, nm, ruolo, n, u, stato in voci[:6]:
        st_ = (f'<span style="background:{RED};color:{INK};font-weight:800;padding:2px 12px;margin-left:14px">{e(stato)}</span>' if stato else "")
        r += (f'<div style="display:flex;align-items:center;gap:26px;flex:1;max-height:200px;border-top:3px solid {filo}">{stemma(s, 84) if s else ""}<div style="flex:1">'
              f'<div style="{BC}font-size:{adatta(nm, 60, 500 if s else 590)}px;line-height:1;text-transform:uppercase;color:{fg}">{e(nm)}</div>'
              f'<div style="{IN}font-weight:600;font-size:30px;color:{sec};margin-top:8px">{e(ruolo)}{st_}</div></div><div style="text-align:right;max-width:330px">'
              f'<div style="{BC}font-size:96px;line-height:.95;color:{fg}">{e(n)}</div><div style="{IN}font-weight:600;font-size:26px;line-height:1.2;color:{sec}">{e(u)}</div></div></div>')
    testa = H(e(titolo), adatta_testo(titolo.split(), 124, 952, 125), fg, .92) + (P(e(sotto), 36, sec, extra="margin-top:10px") if sotto else "")
    return slide(fondo, et, box(64, 160, 952, testa) + box(64, 370, 952, r, "display:flex;flex-direction:column;", 910))


def numeri(et, titolo, st1, st2, righe):
    """righe = [(etichetta, testo1, testo2, valore1, valore2)]: a sinistra la prima squadra, in rosso."""
    righe = righe[:5]
    if len(righe) < 2:
        return None
    passo = min(260, 840 // len(righe))
    r = f'<div style="display:flex;justify-content:space-between;align-items:center;height:120px">{stemma(st1, 100)}{stemma(st2, 100)}</div>'
    for l, t1, t2, a, b in righe:
        w = a / (a + b) * 100 if a + b else 50
        num = f'{BC}font-size:80px;line-height:1;width:230px'
        r += (f'<div style="height:{passo}px;padding-top:12px"><div style="display:flex;justify-content:space-between;align-items:flex-end"><div style="{num}">{e(t1)}</div>'
              f'<div style="{IN}font-weight:700;font-size:32px;color:{CHIARO};padding-bottom:10px">{e(l)}</div><div style="{num};text-align:right;color:{GR}">{e(t2)}</div></div>'
              f'<div style="display:flex;gap:{6 if 0 < w < 100 else 0}px;margin-top:6px"><div style="height:14px;width:{w:.1f}%;background:{RED}"></div><div style="height:14px;flex:1;'
              f'background:#3A4663"></div></div></div>')
    return slide(INK, et, box(64, 160, 952, H(e(titolo), 116)) + box(64, 310, 952, r))


def meteo(et, stadio, m):
    if m.get("tempC") is None:
        return None
    d = [(f'{m["ventoKmh"]}', "km/h di vento")] if m.get("ventoKmh") is not None else []
    d += [(f'{m["pioggia"]}%', "Pioggia")] if m.get("pioggia") is not None else []
    c = box(50, 190, 1000, f'<div style="{BC}font-size:760px;line-height:.8;letter-spacing:-.012em;color:{RED}">{e(m["tempC"])}°</div>')
    c += box(64, 880, 952, H(e(f"Il meteo a {stadio}" if re.search(r"Field|Bowl|Center|Dome", stadio) else f"Il meteo al {stadio}"), 84, INK, .94))
    c += box(64, 1084, 952, "".join(f'<div style="flex:1;border-top:6px solid {RED};padding-top:18px"><div style="{BC}font-size:96px;line-height:1">{e(a)}</div>'
                                    f'{P(e(b), 30, "#2B3448")}</div>' for a, b in d), "display:flex;gap:28px;")
    return slide(PAP, et, c)


def palette(n):
    cifre = "".join(f'<div style="position:relative;width:150px;height:234px;background:{T(INK, "#1E2740")};display:flex;align-items:center;justify-content:center;border-radius:14px">'
                    f'<div style="{BC}font-size:230px;line-height:1;color:{PAP}">{x}</div><div style="position:absolute;left:0;right:0;top:50%;height:5px;background:{RED}"></div></div>'
                    for x in str(n))
    return f'<div style="display:flex;gap:12px;flex:none">{cifre}</div>'


def finale(et, squadre, testo, azione):
    """Tabellone a palette con il risultato. squadre = [(stemma, nome, punti)] con chi vince sopra."""
    r = "".join(f'<div style="display:flex;align-items:center;gap:26px">{stemma(s, 120)}<div style="flex:1;{BC}font-size:{adatta(n, 84, 460)}px;line-height:1;'
                f'text-transform:uppercase">{e(n)}</div>{palette(p)}</div>' for s, n, p in squadre)
    c = box(64, 160, 952, H("Finisce così", 150, T(INK, PAP), .88)) + box(64, 340, 952, r, "display:flex;flex-direction:column;gap:22px;")
    return slide(T(RED, INK), et, c + box(64, 900, 952, P(e(testo), 42, T(INK, CHIARO), 700)) + bottone(azione))


def chiusura(et, righe, testo, azione):
    px = min(adatta(r, 230, 952) for r in righe)
    c = box(64, 200, 952, H("<br>".join(e(x) for x in righe), px, INK, .88)) + box(64, 240 + int(len(righe) * px * .88), 952, P(e(testo), 46, INK, 700))
    return slide(RED, et, c + bottone(azione))


# ------------------------------------------------------------------ racconto della partita dalle marcature
def analisi(marc, casa_vince):
    """marc = [{q, sec, squadra ('c'|'o'), tipo, chi, come, po, pc}] in ordine. Svantaggio massimo di chi vince e quando."""
    peggio, dove, punti = 0, -1, (0, 0)
    for i, m in enumerate(marc):
        d = (m["pc"] - m["po"]) if casa_vince else (m["po"] - m["pc"])
        if d < peggio:
            peggio, dove, punti = d, i, ((m["pc"], m["po"]) if casa_vince else (m["po"], m["pc"]))
    return {"svantaggio": -peggio, "indice": dove, "punti": punti}


def sorpasso(marc, casa_vince):
    """La marcatura con cui chi vince va avanti per non essere più ripreso (l'ultima della partita può essere di chi perde)."""
    prima, u = 0, None
    for m in marc:
        d = (m["pc"] - m["po"]) * (1 if casa_vince else -1)
        if prima <= 0 < d:
            u = m
        prima = d
    return u


def quando_svantaggio(marc, a):
    """«all'intervallo» solo se a metà partita lo svantaggio era proprio quello."""
    m = marc[a["indice"]]
    dopo = marc[a["indice"] + 1] if a["indice"] + 1 < len(marc) else None
    if m["q"] == 2 and (not dopo or dopo["q"] > 2):
        return "all’intervallo"
    return "ai supplementari" if m["q"] >= 5 else ("nell’ultimo quarto" if m["q"] == 4 else f"nel {QUARTO[m['q']]}")


def momento(m):
    if m["q"] >= 5:
        return "ai supplementari"
    if m["q"] == 4 and m["sec"] < 60:
        return f"a {m['sec']} second{'o' if m['sec'] == 1 else 'i'} dalla fine"
    if m["q"] == 4 and m["sec"] <= 120:
        return f"a {m['sec'] // 60}:{m['sec'] % 60:02d} dalla fine"
    return QUARTO[m["q"]]


def marcature(et, marc, casa_vince, st):
    """Le marcature della rimonta, oppure le ultime che decidono la partita. st = {'c': stemma, 'o': stemma}."""
    if not marc:
        return None
    a, v = analisi(marc, casa_vince), "c" if casa_vince else "o"
    punti = lambda m: f'{m["pc"]}–{m["po"]}' if casa_vince else f'{m["po"]}–{m["pc"]}'
    voce = lambda m, s: (punti(m), m["chi"], f'{m["come"]}, {momento(m)}', s)
    marg = lambda m: (m["pc"] - m["po"]) * (1 if casa_vince else -1)
    if a["svantaggio"] >= 8:
        dopo = marc[a["indice"] + 1:]
        arrivo = next((i for i, m in enumerate(dopo) if marg(m) >= 0), None)
        sue = [m for m in dopo[:arrivo + 1] if m["squadra"] == v] if arrivo is not None else []
        if 2 <= len(sue) <= 5 and all(marg(m) >= 0 for m in dopo[arrivo:]):       # ripresa e mai più persa
            cosa = "touchdown" if all(m["tipo"] == "td" for m in sue) else "colpi"
            n = "due" if len(sue) == 2 else NUMERI[len(sue)]
            return lista(et, [f"{n.capitalize()} {cosa}", "per riprenderla" if marg(sue[-1]) == 0 else "per ribaltarla"], [voce(m, "") for m in sue])
    return lista(et, ["Le marcature", "che decidono"], [voce(m, st[m["squadra"]]) for m in marc[-5:]])


def numero_chiave(et, marc, casa_vince, v, p, pv, pp, ot=False, escludi_scarto=False):
    """Il numero che racconta la partita: svantaggio recuperato, secondi alla fine, scarto. v, p = nomi di chi vince e di chi perde."""
    a = analisi(marc, casa_vince) if marc else {"svantaggio": 0}
    if a["svantaggio"] >= 8:
        return numero(et, a["svantaggio"], "Punti da recuperare", f"{p} avanti {a['punti'][1]}–{a['punti'][0]} {quando_svantaggio(marc, a)}. " + ("Poi cambia tutto.", "Sembra finita.", "E non basta.")[(pv + pp) % 3])
    if marc:
        u = sorpasso(marc, casa_vince)
        if u and not ot and u["q"] == 4 and u["sec"] <= 120:
            pv, pp = (u["pc"], u["po"]) if casa_vince else (u["po"], u["pc"])
            n, t = (u["sec"], "Secondi dalla fine") if 1 < u["sec"] < 60 else (f"{u['sec'] // 60}:{u['sec'] % 60:02d}", "Dalla fine")
            return numero(et, n, t, f"{u['chi']}, {u['come'][:1].lower() + u['come'][1:]}: {v} avanti {pv}–{pp}.")
    if ot:
        return numero(et, pv + pp, "Punti, e non basta un’ora di gioco", f"Alla fine dell’ultimo quarto è ancora parità. {v} e {p} vanno ai supplementari.")
    s = pv - pp
    if 4 <= s <= 13:                        # uno scarto qualunque non racconta niente: la slide salta
        return None
    return numero(et, s, "Punto di scarto" if s == 1 else "Punti di scarto", f"{v} {pv}, {p} {pp}" + (": la differenza è un field goal." if s == 3 else "."))


def risposte(giusto, chiave, tetto=10 ** 6):
    """Tre risposte in ordine crescente con quella giusta in posizione variabile, sempre uguali per la stessa data."""
    g = random.Random(chiave)
    pos = g.randrange(3)
    if giusto < 20:
        pos = min(pos, giusto - 1) if giusto <= 2 else pos
        val = [giusto + i - pos for i in range(3)]
    else:
        passo = max(12, giusto * .15)
        while pos < 2 and giusto + (2 - pos) * passo > tetto:          # mai una risposta sbagliata inverosimile
            pos += 1
        val = [giusto if i == pos else round(giusto + (i - pos) * passo + g.randint(-4, 4)) for i in range(3)]
    return val, "ABC"[pos]
