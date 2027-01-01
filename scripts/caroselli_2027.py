"""Caroselli social del 2027 (Valerio, 01/01/2027): corsa ai playoff «Campo», tabellone «Biglietti», Draft «Lavagna».

Usato da scripts/social.py. Ogni funzione restituisce una lista di slide (css, corpo) 1080×1350 per social.fotografa.
Dati: docs/home_nfl.json (probabilità), data/playoff_ufficiale.json (teste di serie e qualificate UFFICIALI, scritte
dall'attività programmata: la simulazione non riproduce gli spareggi), data/draft_2027.json. Caratteri OFL in font_social/.
"""
import html
import os
import random
import re

QUI = os.path.dirname(os.path.abspath(__file__))
e = lambda x: html.escape(str(x), quote=False)
LOGO, ST, COL, NOME = "", None, {}, (lambda s: s)            # li imposta social.py


def _ff(n, f, w="400", extra=""):
    return f"@font-face{{font-family:'{n}';src:url('file://{QUI}/font_social/{f}');font-weight:{w};{extra}}}"


FONT = (_ff("SX", "saira-extra-condensed-latin-600-normal.woff2", 600) + _ff("SX", "saira-extra-condensed-latin-800-normal.woff2", 800)
        + _ff("AR", "archivo-latin-standard-normal.woff2", "100 900", "font-stretch:62% 125%")
        + _ff("LG", "league-gothic-latin-400-normal.woff2") + _ff("AF", "abril-fatface-latin-400-normal.woff2"))
COMUNE = FONT + ".a{position:absolute}.c{text-align:center}.q,.q svg{display:block;width:100%;height:100%}"


def b(x, y, w, h, s="", i="", c=""):
    return f"<div class='a {c}' style='left:{x}px;top:{y}px;width:{w}px;height:{h}px;{s}'>{i}</div>"


def sv(t, x, y, d, s=""):
    svg = re.sub(r'class="st"( style="[^"]*")?', 'style="width:100%;height:100%;display:block"', ST.svg(t), count=1)
    return b(x, y, d, d, s, svg, "q")


def logo(x, y, h, col="#F5F7FB", red="#EF4444", f="SX"):
    dis = LOGO.replace("#F5F7FB", "@@").replace("#EF4444", red).replace("@@", col)
    dis = dis.replace('class="logo"', f'style="height:{h}px;width:{h * 1.29}px;display:block"')
    return b(x, y, h * 1.3, h, "", dis) + b(x + h * 1.45, y, 400, h, f"font:800 {h * .86}px/{h}px {f};color:{col}",
                                            f"PURE<span style='color:{red}'>STATS</span>")


def _lum(c):
    return sum(int(c[i:i + 2], 16) * k for i, k in ((1, .3), (3, .59), (5, .11)))


def vivo(t):
    """Il colore della squadra che si legge sul blu notte."""
    return next((COL[t][k] for k in ("c1", "c2") if _lum(COL[t][k]) > 62), "#5B7FC7")


NUM = ["zero", "un", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici", "dodici", "tredici",
       "quattordici", "quindici", "sedici", "diciassette", "diciotto"]


# ------------------------------------------------------------------ corsa ai playoff · stile Campo
R, B, NV = "#EF4444", "#1F5FC4", "#10254B"
CSS_C = COMUNE + "body{background:#081226;color:#fff;font:800 40px/1 SX}.pill{background:#10254B;padding:0 14px;display:inline-block}"


def perc(p):
    return "99%" if p > .99 else f"{p * 100:.0f}%" if p >= .01 else "sotto 1%"


def _testa_c():
    return logo(50, 44, 54) + b(530, 44, 500, 54, "font:600 40px/54px SX;color:#C9D3E8;text-align:right", "Corsa ai playoff")


def _campo(x0, x1, y0, y1):
    s = (f"<svg class='a' style='left:0;top:0' width='1080' height='1350'><rect x='{x0}' y='{y0}' width='{x1 - x0}' height='{y1 - y0}' fill='{NV}'/>")
    for i in range(10):
        x = x0 + (x1 - x0) * i / 10
        if i % 2 == 0:
            s += f"<rect x='{x}' y='{y0}' width='{(x1 - x0) / 10}' height='{y1 - y0}' fill='#132B57'/>"
        if i:
            s += f"<line x1='{x}' x2='{x}' y1='{y0}' y2='{y1}' stroke='#fff' stroke-opacity='{.5 if i == 5 else .18}' stroke-width='3'/>"
    for i in range(1, 50):
        if i % 5:
            x = x0 + (x1 - x0) * i / 50
            for y in (y0 + 5, y1 - 19):
                s += f"<line x1='{x}' x2='{x}' y1='{y}' y2='{y + 14}' stroke='#fff' stroke-opacity='.3' stroke-width='3'/>"
    return s + f"<rect x='{x0}' y='{y0}' width='{x1 - x0}' height='{y1 - y0}' fill='none' stroke='#fff' stroke-width='6'/></svg>"


def in_lotta(cs, uff, conf=None):
    """Squadre non ancora qualificate né eliminate, dalla più probabile. Vuota = non c'è più niente da decidere."""
    fuori = set(uff["qualificate"]) | set(uff.get("eliminate") or [])
    return sorted([s for s in cs["squadre"] if s["squadra"] not in fuori and s["p"] > 0 and (not conf or s["conference"] == conf)],
                  key=lambda s: -s["p"])


def corsa(cs, uff, data_l, giornate):
    sq = {s["squadra"]: s for s in cs["squadre"]}
    vere = [s for s in in_lotta(cs, uff) if s["p"] >= .01][:12]
    posti = 14 - len(uff["qualificate"])
    if not vere or posti <= 0:
        return []
    pie = b(50, 1278, 980, 40, "font:600 32px/40px SX;color:#8FA0C0", f"Calcolo PureStats su risultati nflverse, 4.000 simulazioni. Dati al {data_l}")
    a_due = f"a {NUM[giornate]} giornate" if giornate != 1 else "a una giornata"
    out = []
    # 1 copertina: la distanza dalla end zone
    n = len(vere)
    h = _testa_c() + b(50, 128, 980, 290, "font-size:168px;line-height:140px", f"{NUM[n].capitalize()} squadre,<br><span style='color:#FF5A5A'>{NUM[posti]} post{'o' if posti == 1 else 'i'}</span>")
    h += b(50, 422, 980, 50, "font:600 46px/50px SX;color:#C9D3E8", f"Quanto manca alla end zone {a_due} dalla fine")
    h += b(40, 490, 1000, 110, f"background:{R};border:6px solid #fff;font-size:88px;line-height:98px;letter-spacing:22px", "PLAYOFF", "c")
    h += (f"<svg class='a' style='left:0;top:0' width='1080' height='1350'><rect x='40' y='600' width='1000' height='650' fill='{NV}'/>"
          + "".join(f"<rect x='40' y='{600 + i * 65}' width='1000' height='65' fill='#132B57'/>" for i in range(0, 10, 2))
          + "".join(f"<line x1='40' x2='1040' y1='{600 + i * 65}' y2='{600 + i * 65}' stroke='#fff' stroke-opacity='{.5 if i == 5 else .2}' stroke-width='3'/>" for i in range(1, 10))
          + "<rect x='40' y='600' width='1000' height='650' fill='none' stroke='#fff' stroke-width='6'/></svg>")
    passo, d = 1000 / n, min(88, 1000 / n - 10) if n > 8 else 104
    for i, s in enumerate(vere):
        t, p = s["squadra"], s["p"]
        cx, yy = 40 + passo * (i + .5), 612 + (1 - p) * (568 - d)
        h += (f"<svg class='a' style='left:0;top:0' width='1080' height='1350'><line x1='{cx}' x2='{cx}' y1='1244' y2='{yy + d}' stroke='{vivo(t)}' stroke-width='12'/></svg>"
              + sv(t, cx - d / 2, yy, d) + b(cx - 50, yy + d + 4, 100, 44, "font-size:40px;line-height:44px", f"<span style='background:#081226;padding:0 8px'>{perc(p)}</span>", "c"))
    out.append((CSS_C, h + pie))
    # 2-3 conference (solo se c'è ancora un posto da decidere)
    for c in ("AFC", "NFC"):
        dentro = [t for t in uff[c] if t in uff["qualificate"]]
        lot = [s for s in in_lotta(cs, uff, c) if s["p"] >= .01][:7]
        liberi = 7 - len(dentro)
        if not lot or liberi <= 0:
            continue
        bit = [s["squadra"] for s in in_lotta(cs, uff, c) if s["p"] < .01][:7]
        fu = [t for t, s in sq.items() if s["conference"] == c and t not in dentro and t not in bit and t not in {x["squadra"] for x in lot}][:7]
        col, x0, x1, y, hh = R if c == "AFC" else B, 40, 800, 300, 640 if bit and fu else 780
        r = hh / len(lot)
        tit = f"{NUM[len(lot)]} per {NUM[liberi]} post{'o' if liberi == 1 else 'i'}"
        h = _testa_c() + b(50, 126, 980, 150, f"font-size:{118 if len(tit) > 20 else 136}px;line-height:140px", f"<span style='color:{'#FF5A5A' if c == 'AFC' else '#6FA8FF'}'>{c}</span>, {tit}") + _campo(x0, x1, y, y + hh)
        h += b(x1 - 3, y, 243, hh, f"background:{col};border:6px solid #fff") + b(x1, y + 14, 237, 50, "font-size:46px;line-height:50px", "Già dentro", "c")
        dd = min(104, (hh - 90) / max(1, len(dentro)) - 20)
        for i, t in enumerate(dentro):
            yy = y + 76 + i * ((hh - 80) / len(dentro))
            h += sv(t, x1 + 20, yy, dd) + b(x1 + 26 + dd, yy, 210 - dd, dd, "font-size:33px;line-height:37px;display:flex;align-items:center", f"<div>{e(NOME(t))}<br><span style='font-weight:600;font-size:32px'>{e(sq[t].get('bilancio', ''))}</span></div>")
        for i, s in enumerate(lot):
            t, p = s["squadra"], min(1, s["p"])
            yy, bh = y + i * r, min(92, r * .56)
            off, w, z = 54 if r > 110 else 46, max(.13, p) * (x1 - x0 - 70), min(90, bh + 8)
            h += b(x0 + 14, yy + 8, 520, 42, "font-size:40px;line-height:42px", f"<span class='pill'>{e(NOME(t))} <span style='font-weight:600;color:#C9D3E8'>{e(s.get('bilancio', ''))}</span></span>")
            h += b(x0 + 6, yy + off, w, bh * .72, f"background:{vivo(t)};border-right:10px solid #fff") + sv(t, x0 + w - z / 2, yy + off + bh * .36 - z / 2, z)
            h += b(x0 + w + z / 2 + 12 if p < .72 else x0 + 22, yy + off, 180, bh * .72, f"font-size:{min(70, bh * .7):.0f}px;line-height:{bh * .72}px;color:{'#081226' if p >= .72 and _lum(vivo(t)) > 140 else '#fff'}", perc(s["p"]))
        yy = y + hh + 42
        for et, l, op in (("Sotto l'1%", bit, 1), ("Fuori", fu, .45)):
            if l:
                h += b(50, yy, 240, 80, "font:600 42px/80px SX;color:#C9D3E8", et) + "".join(sv(a, 290 + i * 104, yy, 80, f"opacity:{op}") for i, a in enumerate(l))
                yy += 108
        out.append((CSS_C, h + pie))
    # 4 le partite che decidono: per ogni partita, la squadra che rischia di più
    gio = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]
    righe = []
    import datetime as dt
    nomi_l = {s["squadra"] for s in in_lotta(cs, uff)}
    for g in cs.get("turno") or []:
        lati = [(g[k]["seVince"] - g[k]["sePerde"], g[l], g[a], g[k]) for l, a, k in (("casa", "ospite", "esitoCasa"), ("ospite", "casa", "esitoOspite")) if g[l] in nomi_l]
        if lati:
            m = max(lati, key=lambda x: x[0])
            if m[0] >= .03:
                righe.append((m, g))
    righe = sorted(righe, key=lambda x: -x[0][0])[:4]
    if righe:
        h = _testa_c() + b(50, 126, 980, 150, "font-size:136px;line-height:140px", "Le partite che decidono") + b(50, 276, 980, 50, "font:600 44px/50px SX;color:#C9D3E8", "Come cambia la probabilità di playoff")
        for i, ((_d, t, o, es), g) in enumerate(righe):
            y = 350 + i * 228
            h += b(40, y, 1000, 206, f"background:{NV};border:5px solid rgba(255,255,255,.85)") + sv(t, 62, y + 22, 112) + sv(o, 186, y + 66, 68)
            h += b(60, y + 146, 360, 44, "font:600 36px/44px SX;color:#C9D3E8", f"{gio[dt.date.fromisoformat(g['dataIt']).weekday()]} {g['oraIt']}")
            for j, (lab, p, c) in enumerate((("Se vince", es["seVince"], "#22A35A"), ("Se perde", es["sePerde"], R))):
                yy, wb = y + 22 + j * 86, max(.02, p) * 500
                tx = f"{min(99, max(1, round(p * 100)))}%"
                h += (b(276, yy, 150, 74, "font-size:40px;line-height:74px;text-align:right", lab) + b(444, yy, 500, 74, "background:#0A1833")
                      + b(444, yy, wb, 74, f"background:{c};border-right:8px solid #fff") + b(444 + wb + 14 if p < .75 else 458, yy, 140, 74, "font-size:62px;line-height:76px", tx))
        out.append((CSS_C, h + pie))
    # 5 chiusura
    ezv = lambda x, c, t, r: b(x, 230, 149, 900, f"background:{c};border:6px solid #fff;display:flex;align-items:center;justify-content:center", f"<span style='transform:rotate({r}deg);white-space:nowrap;font-size:150px;letter-spacing:10px'>{t}</span>")
    una = posti == 1
    h = _campo(186, 894, 230, 1130) + ezv(40, R, "AFC", -90) + ezv(891, B, "NFC", 90) + _testa_c() + b(190, 360, 700, 280, "font-size:150px;line-height:138px", "Chi entra<br>secondo te?", "c")
    h += b(190, 720, 700, 140, "font:600 54px/66px SX", f"<span class=pill>Scrivi {'la tua squadra' if una else 'le tue ' + NUM[posti] + ' squadre'}</span><br><span class=pill>nei commenti</span>", "c")
    h += b(290, 930, 500, 110, f"background:{R};font-size:62px;line-height:110px", "purestats.it", "c") + b(40, 1168, 1000, 60, "font:600 46px/60px SX;color:#C9D3E8", "Classifiche e partite decisive sul sito", "c")
    out.append((CSS_C, h))
    return out


# ------------------------------------------------------------------ tabellone · stile Biglietti
def tabellone(cs, uff, etichetta, sfondo=""):
    """Le 14 squadre come biglietti. sfondo = immagine 1080×1350 fatta da Valerio con Gemini; senza, il rosso disegnato."""
    css = COMUNE + "body{background:#5E0F1C;color:#F7EDDC;font:400 40px/1 LG}"
    rnd, ok = random.Random(4), set(uff["qualificate"])
    if sfondo:
        h = f'<img class="a" src="{sfondo}" style="left:0;top:0;width:1080px;height:1350px;object-fit:cover">' + b(0, 0, 1080, 1350, "background:linear-gradient(180deg,rgba(30,2,8,.45),rgba(30,2,8,0) 30%,rgba(30,2,8,.35))")
    else:
        grana = "".join(f"<circle cx='{rnd.randint(0, 1080)}' cy='{rnd.randint(0, 1350)}' r='{rnd.choice((1, 1.5, 2))}' fill='{rnd.choice(('#3d0811', '#7d1a2a'))}'/>" for _ in range(2600))
        h = (f"<svg class='a' width='1080' height='1350'><defs><radialGradient id='g' cx='.5' cy='.28' r='.85'><stop offset='0' stop-color='#A31D33'/>"
             f"<stop offset='1' stop-color='#4A0A15'/></radialGradient></defs><rect width='1080' height='1350' fill='url(#g)'/>{grana}</svg>")

    def biglietto(x, y, n1, t1, n2, t2, rot):
        w, hh = 470, 222

        def lato(xx, n, t):
            stato = "qualificata" if t in ok else "<span style='color:#B3203A'>in bilico</span>"
            return b(xx, 0, w / 2 - 26, hh, "", sv(t, (w / 2 - 26) / 2 - 52, 20, 104) + b(0, 128, w / 2 - 26, 54, "font-size:50px;line-height:54px;color:#1A1210", e(NOME(t)), "c")
                     + b(0, 184, w / 2 - 26, 34, "font:700 25px/34px AR;font-stretch:88%;color:#6B5A4C", f"n. {n}, {stato}" if len(ok) < 14 else f"n. {n}", "c"))
        fori = "".join(f"<circle cx='{w / 2}' cy='{8 + i * 15}' r='3.4' fill='#5E0F1C'/>" for i in range(1, 14))
        corpo = (f"<svg class='a' width='{w}' height='{hh}'><path d='M14 0H{w / 2 - 15}a15 15 0 0 0 30 0H{w - 14}a14 14 0 0 1 14 14V{hh - 14}a14 14 0 0 1 -14 14H{w / 2 + 15}"
                 f"a15 15 0 0 0 -30 0H14a14 14 0 0 1 -14 -14V14a14 14 0 0 1 14 -14Z' fill='#F7EDDC'/><rect x='0' y='16' width='12' height='{hh - 32}' fill='{COL[t1]['c1']}'/>"
                 f"<rect x='{w - 12}' y='16' width='12' height='{hh - 32}' fill='{COL[t2]['c1']}'/>{fori}</svg>")
        return b(x, y, w, hh, f"filter:drop-shadow(0 12px 16px rgba(20,0,4,.5));transform:rotate({rot}deg)", corpo + lato(13, n1, t1) + lato(w / 2 + 13, n2, t2)
                 + b(w / 2 - 31, hh / 2 - 31, 62, 62, "background:#B3203A;color:#F7EDDC;border-radius:50%;font-size:36px;line-height:62px", "VS", "c"))
    h += logo(54, 46, 50, "#F7EDDC", "#FF8A7A", "LG") + b(560, 46, 466, 50, "font-size:42px;line-height:50px;text-align:right", e(etichetta))
    h += b(40, 122, 1000, 150, "font:400 124px/140px AF;color:#F7EDDC", "Chi ha il biglietto", "c")
    for x, c, rr in ((54, "AFC", (-.8, .6, -.5)), (556, "NFC", (.7, -.6, .8))):
        s = uff[c]
        h += b(x, 284, 470, 56, "font-size:52px;line-height:56px;color:#F2C14E", c, "c")
        h += b(x, 350, 470, 148, "background:linear-gradient(100deg,#D99A1C,#FFE08A 48%,#D99A1C);border-radius:14px;color:#2A1606;box-shadow:0 12px 20px rgba(20,0,4,.5)",
               sv(s[0], 22, 18, 112) + b(154, 18, 300, 64, "font-size:66px;line-height:64px", e(NOME(s[0]))) + b(154, 86, 310, 40, "font:800 29px/40px AR;font-stretch:82%", "N. 1, salta il primo turno"))
        for i, (m, n) in enumerate(((2, 7), (3, 6), (4, 5))):
            h += biglietto(x, 522 + i * 236, m, s[m - 1], n, s[n - 1], rr[i])
    h += b(40, 1240, 1000, 44, "font:700 30px/44px AR;font-stretch:88%", "In casa gioca sempre la testa di serie più alta", "c")
    h += b(40, 1286, 1000, 44, "font-size:40px;line-height:44px;color:#F2C14E", "Super Bowl LXI, Los Angeles. purestats.it", "c")
    return [(css, h)]


# ------------------------------------------------------------------ Draft 2027 · stile Lavagna
CR, INK, AR_ = "#F3EDDD", "#14211C", "#FF7A2F"
CSS_D = COMUNE + f"body{{background:#0F3B31;color:{CR};font:700 36px/1.1 AR;font-stretch:84%}}.t{{font-weight:900!important;font-stretch:62%;letter-spacing:-.01em}}"


def _testa_d():
    rnd = random.Random(2)
    tr = "".join(f"<path d='M{rnd.randint(-100, 1000)} {rnd.randint(0, 1350)} q{rnd.randint(120, 400)} {rnd.randint(-50, 50)} {rnd.randint(300, 700)} {rnd.randint(-70, 70)}' stroke='#fff' "
                 f"stroke-opacity='.02' stroke-width='{rnd.randint(30, 90)}' fill='none'/>" for _ in range(16))
    return (f"<svg class='a' width='1080' height='1350'><defs><radialGradient id='g' cx='.5' cy='.4' r='.9'><stop offset='0' stop-color='#17503F'/><stop offset='1' stop-color='#0A2A23'/>"
            f"</radialGradient></defs><rect width='1080' height='1350' fill='url(#g)'/>{tr}<rect x='14' y='14' width='1052' height='1322' fill='none' stroke='#B98A54' stroke-width='14' rx='10'/></svg>"
            + logo(56, 50, 46, CR, AR_, "AR") + b(524, 50, 500, 46, "font-size:32px;line-height:46px;text-align:right;color:#BFD3C6", "Draft 2027"))


def _tit(t):
    px = min(112, int(112 * 21 / max(21, len(t))))
    return b(56, 120, 968, 130, f"font-size:{px}px;line-height:114px;white-space:nowrap", e(t), "t")


_sot = lambda t, y=238: b(56, y, 968, 90, "font-size:34px;line-height:44px;color:#BFD3C6", e(t))
_pie = lambda t: b(56, 1268, 968, 40, "font-size:25px;line-height:34px;color:#9DB8AA;white-space:nowrap", e(t))


def _mag(x, y, w, h, t, i, rot=0):
    return b(x, y, w, h, f"background:{CR};color:{INK};border-radius:7px;border-left:16px solid {COL[t]['c1']};box-shadow:0 7px 0 rgba(0,0,0,.28);transform:rotate({rot}deg)", i)


def _adatta(t, px, largo):
    return min(px, int(largo / (.44 * max(1, len(t)))))


def d_copertina(s):
    t, h = s["squadra"], _testa_d()
    px = min(218, int(968 / (.415 * max(len(r) for r in s["titolo"]))))
    h += b(56, 150, 968, 420, f"font-size:{px}px;line-height:{px * .92:.0f}px;white-space:nowrap", "<br>".join(e(r) for r in s["titolo"]), "t") + _sot(s["sotto"], 590)
    h += _mag(56, 690, 968, 330, t, sv(t, 40, 65, 200) + b(280, 42, 420, 60, "font-size:40px;line-height:60px;color:#5B6B62", e(s["etichetta"]))
              + b(280, 104, 420, 120, f"font-size:{_adatta(NOME(t), 112, 370)}px;line-height:120px", e(NOME(t)), "t") + b(280, 232, 420, 50, "font-size:40px;line-height:50px", e(s["riga"]))
              + b(650, 78, 284, 180, f"font-size:{_adatta(s['numero'], 166, 270)}px;line-height:180px;color:#C7430A;text-align:right", e(s["numero"]), "t"), -1.2)
    return h + b(56, 1070, 920, 160, "font-size:42px;line-height:54px", e(s["testo"]))


def d_ordine(s):
    """scelte = [[squadra, bilancio, "dai Colts" o ""], ...] (18)."""
    h = _testa_d() + _tit(s["titolo"]) + _sot(s["sotto"])
    for i, (t, r, v) in enumerate(s["scelte"][:18]):
        x, y = 56 + (i // 9) * 494, 346 + (i % 9) * 100
        h += b(x, y, 62, 84, "font-size:62px;line-height:84px;text-align:right;color:#FFB98F", str(i + 1), "t") + _mag(
            x + 76, y, 398, 84, t, sv(t, 12, 10, 64) + b(88, 6, 290, 44, "font-size:40px;line-height:44px", e(NOME(t)), "t")
            + b(88, 48, 290, 32, "font-size:25px;line-height:30px;color:#5B6B62;white-space:nowrap", e(r + (f", scelta {v}" if v else ""))))
    return h


def d_probabilita(s):
    """righe = [[squadra, asterisco, p1, p3, p5, p10], ...] con probabilità 0-1."""
    h = _testa_d() + _tit(s["titolo"]) + _sot(s["sotto"])
    for j, n in enumerate(("1ª", "Prime 3", "Prime 5", "Prime 10")):
        h += b(400 + j * 156, 318, 148, 46, "font-size:32px;line-height:46px;color:#FFB98F", n, "c")

    def colore(p):
        a, c = (18, 66, 54), (255, 122, 47)
        return "#%02X%02X%02X" % tuple(int(a[i] + (c[i] - a[i]) * p ** .8) for i in range(3))
    for i, (t, ast, *ps) in enumerate(s["righe"][:10]):
        y = 372 + i * 87
        h += sv(t, 56, y + 4, 70) + b(140, y, 250, 78, "font-size:42px;line-height:78px", e(NOME(t)) + ("*" if ast else ""), "t")
        for j, p in enumerate(ps):
            tx = "sì" if p > .995 else "no" if p < .0005 else "&lt;1%" if p < .01 else f"{p * 100:.0f}%"
            h += b(400 + j * 156, y, 148, 78, f"background:{colore(p)};border-radius:6px;font-size:48px;line-height:78px;color:{INK if p > .5 else CR}", tx, "c t")
    return h


def d_voti(s):
    """voci = [[nome, "Ruolo, college", voti, "testate"], ...] (max 3), su = quante previsioni, nota = [grassetto, testo]."""
    h = _testa_d() + _tit(s["titolo"]) + _sot(s["sotto"])
    for i, (n, r, v, f) in enumerate(s["voci"][:3]):
        h += _mag(56, 330 + i * 236, 968, 212, s["squadra"], b(30, 20, 690, 74, f"font-size:{_adatta(n, 74, 660)}px;line-height:74px", e(n), "t")
                  + b(30, 98, 690, 40, "font-size:33px;line-height:40px;color:#5B6B62", e(r)) + b(30, 146, 700, 40, f"font-size:{min(27, int(1400 / max(1, len(f))))}px;line-height:40px;white-space:nowrap", e(f))
                  + b(740, 18, 190, 130, "font-size:136px;line-height:130px;color:#C7430A;text-align:right", str(v), "t")
                  + b(740, 150, 190, 36, "font-size:28px;line-height:36px;color:#5B6B62;text-align:right", f"vot{'o' if v == 1 else 'i'} su {s['su']}"), (-.5, .4, -.3)[i])
    if s.get("nota"):
        h += b(56, 1050, 968, 190, "font-size:38px;line-height:48px", f"<span style='color:#FFB98F'>{e(s['nota'][0])}</span> {e(s['nota'][1])}")
    return h


def d_dove(s):
    """scelte = [[squadra, nome, ruolo, concordi], ...] (max 7), su = previsioni confrontate (max 5)."""
    h = _testa_d() + _tit(s["titolo"]) + _sot(s["sotto"])
    for i, (t, n, r, k) in enumerate(s["scelte"][:7]):
        y = 326 + i * 130
        h += b(56, y, 62, 112, "font-size:76px;line-height:112px;text-align:right;color:#FFB98F", str(i + 1), "t") + _mag(
            136, y, 888, 112, t, sv(t, 18, 13, 84) + b(126, 10, 520, 58, f"font-size:{_adatta(n, 56, 510)}px;line-height:58px", e(n), "t")
            + b(126, 68, 520, 36, "font-size:29px;line-height:36px;color:#5B6B62", e(f"{r}, per i {NOME(t)}"))
            + "".join(b(850 - (s["su"] - q) * 44, 40, 32, 32, f"border-radius:50%;background:{'#C7430A' if q < k else '#D8CFBA'}") for q in range(s["su"])))
    return h


def d_conviene(s):
    """righe = [[squadra, scelta se perde, scelta se vince], ...] (max 8)."""
    h = _testa_d() + _tit(s["titolo"]) + _sot(s["sotto"])
    xs = lambda k: 400 + (k - 1) * (590 / 17)
    h += b(360, 318, 300, 40, "font-size:29px;line-height:40px;color:#FFB98F", e(s.get("sinistra", "Se perde"))) + b(724, 318, 300, 40, "font-size:29px;line-height:40px;text-align:right;color:#BFD3C6", e(s.get("destra", "Se vince")))
    for i, (t, a, z) in enumerate(s["righe"][:8]):
        y = 366 + i * 108
        h += sv(t, 56, y + 6, 78) + b(150, y, 200, 90, f"font-size:{_adatta(NOME(t), 42, 190)}px;line-height:90px", e(NOME(t)), "t") + b(380, y + 41, 640, 8, "background:rgba(243,237,221,.16);border-radius:4px")
        h += b(xs(a), y + 33, max(0, xs(z) - xs(a)), 24, f"background:linear-gradient(90deg,{AR_},#BFD3C6)")
        h += b(xs(z) - 36, y + 9, 72, 72, f"border-radius:50%;background:{CR};color:{INK};font-size:42px;line-height:72px", f"{z}ª", "c t")
        h += b(xs(a) - 40, y + 5, 80, 80, f"border-radius:50%;background:{AR_};color:{INK};font-size:48px;line-height:80px", f"{a}ª", "c t")
    return h


def d_coppie(s):
    """coppie = [[squadra, riga, squadra, riga], ...] (max 4): scelte cedute, confronti. nota = [grassetto, testo]."""
    h = _testa_d() + _tit(s["titolo"]) + _sot(s["sotto"])
    for i, (t, r1, o, r2) in enumerate(s["coppie"][:4]):
        y = 336 + i * 190
        sch = lambda q, r: sv(q, 22, 32, 100) + b(138, 34, 250, 60, f"font-size:{_adatta(NOME(q), 56, 245)}px;line-height:60px", e(NOME(q)), "t") + b(138, 96, 250, 40, "font-size:29px;line-height:40px;color:#5B6B62;white-space:nowrap", e(r))
        h += _mag(56, y, 410, 164, t, sch(t, r1), -.5) + (f"<svg class='a' style='left:486px;top:{y + 52}px' width='110' height='60'><path d='M4 30H96M70 6l28 24-28 24' fill='none' stroke='{AR_}' "
             "stroke-width='10' stroke-linecap='round' stroke-linejoin='round'/></svg>") + _mag(614, y, 410, 164, o, sch(o, r2), .5)
    if s.get("nota"):
        h += b(56, 1110, 968, 130, "font-size:40px;line-height:50px", f"<span style='color:#FFB98F'>{e(s['nota'][0])}</span> {e(s['nota'][1])}")
    return h


def d_movimenti(s):
    """righe = [[squadra, scelta di prima, scelta di adesso, motivo breve], ...] (max 7): chi è salito e chi è sceso."""
    h = _testa_d() + _tit(s["titolo"]) + _sot(s["sotto"])
    for i, (t, a, z, m) in enumerate(s["righe"][:7]):
        y = 326 + i * 130
        su = z < a
        h += _mag(56, y, 968, 112, t, sv(t, 18, 13, 84) + b(126, 10, 470, 58, f"font-size:{_adatta(NOME(t), 56, 440)}px;line-height:58px", e(NOME(t)), "t")
                  + b(126, 68, 560, 36, "font-size:29px;line-height:36px;color:#5B6B62;white-space:nowrap", e(m))
                  + b(690, 14, 240, 84, f"font-size:66px;line-height:84px;text-align:right;color:{'#C7430A' if su else '#5B6B62'}", f"{a}ª → {z}ª", "t"))
    return h


def d_chiusura(s):
    h = _testa_d()
    px = min(190, int(968 / (.415 * max(len(r) for r in s["titolo"]))))
    h += b(56, 200, 968, 420, f"font-size:{px}px;line-height:{px * .93:.0f}px;white-space:nowrap", "<br>".join(e(r) for r in s["titolo"]), "t")
    for (t, n, r), (x, y, ro) in zip(s.get("nomi") or [], ((56, 640, -2), (560, 690, 1.6))):
        h += _mag(x, y, 464, 230, t, b(30, 40, 410, 90, f"font-size:{_adatta(n, 84, 400)}px;line-height:90px", e(n), "t") + b(30, 136, 410, 50, "font-size:38px;line-height:50px;color:#5B6B62", e(r)))
    return (h + b(56, 980, 968, 80, "font-size:42px;line-height:50px", e(s["testo"]))
            + b(56, 1090, 520, 106, f"background:{AR_};color:{INK};border-radius:7px;font-size:54px;line-height:106px", "Segui @purestats1", "c t"))


TIPI_D = {"copertina": d_copertina, "ordine": d_ordine, "probabilita": d_probabilita, "voti": d_voti, "dove": d_dove, "conviene": d_conviene,
          "coppie": d_coppie, "movimenti": d_movimenti, "chiusura": d_chiusura}


def draft(ed):
    return [(CSS_D, TIPI_D[s["tipo"]](s) + _pie(s.get("fonte") or "purestats.it")) for s in ed["slide"][:9]]
