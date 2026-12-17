"""Carosello NFL a tema nero (17/12/2026, Valerio): anteprime e cronache NFL sempre scure, per distinguersi su Instagram dai
post chiari di college, bowl e «Accadde oggi». Anteprima: 6 slide, mai quiz e mai il nome della tv (la guida TV è un post a parte).
Le slide della cronaca sono quelle di caroselli.py con il tema scuro acceso (K.TEMA_SCURO); qui c'è la loro copertina.
Se un dato manca la slide restituisce None e non si fa."""
import re

from caroselli import (BC, CHIARO, GR, IN, INK, LN, PAN, PAP, RED, CHIAVI, H, P, adatta, adatta_testo, box, e, largo, slide, stemma, testata)

GRIGIO = "#3A4663"
it = lambda x: f"{x:.1f}".replace(".", ",")


def sito(y=1262):
    return box(64, y, 952, f'<div style="{IN}font-weight:700;font-size:28px;color:{PAP}">purestats.it <span style="color:{GR}">· link nella descrizione</span></div>')


def copertina(et, foto, credito, sopra, squadre, centro, titolo, colori, finale=False):
    """Foto dello stadio a tutta pagina scurita, riquadro con le due squadre e l'ora (o il risultato), titolo bianco.
    squadre = [(stemma, nome, sotto, punti o None)] ospite e casa; centro = ora d'inizio."""
    if foto:
        fondo = (f'<div style="position:absolute;inset:0;background:url(\'{foto}\') center/cover;filter:brightness(.8)"></div>')
    else:
        fondo = (f'<svg style="position:absolute;inset:0" width="1080" height="1350"><rect width="1080" height="1350" fill="{colori[0]}"/>'
                 f'<path d="M700 0H1080V1350H380Z" fill="{colori[1]}"/></svg>')
    fondo += ('<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(11,15,26,.82) 0,rgba(11,15,26,.22) 20%,rgba(11,15,26,.35) 45%,'
              'rgba(11,15,26,.95) 66%,#0B0F1A 100%)"></div>')
    lato = lambda s, n, q: (f'<div style="width:270px;flex:none;display:flex;flex-direction:column;align-items:center">{stemma(s, 176)}<div style="{BC}font-size:'
                            f'{adatta(n, 54, 262)}px;line-height:1;text-transform:uppercase;margin-top:16px">{e(n)}</div><div style="{IN}font-weight:700;font-size:28px;'
                            f'color:{CHIARO};margin-top:6px">{e(q)}</div></div>')
    (s1, n1, q1, p1), (s2, n2, q2, p2) = squadre
    if finale:
        cifra = lambda p, v: f'<span style="color:{PAP if v else "#8A96B3"}">{e(p)}</span>'
        t = f"{p1}–{p2}"
        mezzo = f'<div style="{BC}font-size:{adatta(t, 220, 390)}px;line-height:1;white-space:nowrap">{cifra(p1, p1 >= p2)}<span style="color:{RED}">–</span>{cifra(p2, p2 >= p1)}</div>'
    else:
        mezzo = f'<div style="{BC}font-size:{adatta(centro, 220, 360)}px;line-height:1;white-space:nowrap">{e(centro)}</div>'
    c = fondo + testata(et, INK)
    c += box(64, 286, 952, f'<div style="background:{RED};color:{INK};{BC}font-size:50px;line-height:1;padding:12px 30px 14px">{e(sopra)}</div>', "display:flex;justify-content:center;")
    c += box(64, 362, 952, lato(s1, n1, q1) + mezzo + lato(s2, n2, q2),
             "background:rgba(11,15,26,.86);border-radius:0;padding:0 14px;display:flex;align-items:center;justify-content:space-between;", 344)
    titolo = re.sub(r"(\d+)-(\d+)", "\\1\u2011\\2", titolo)
    m = max(CHIAVI.finditer(titolo), key=lambda m: len(m.group(0)), default=None)
    t = (e(titolo[:m.start()]) + f'<span style="color:{RED}">{e(m.group(0))}</span>' + e(titolo[m.end():])) if m else e(titolo)
    px = adatta_testo(titolo.split(), 124, 940, 440, .98)
    c += box(64, 772, 952, H(t, px, PAP, .98))
    if credito:
        c += f'<div style="position:absolute;right:64px;bottom:64px;{IN}font-weight:500;font-size:17px;color:{GR}">{e(credito)}</div>'
    return slide(INK, et, c + sito(), testa=False)


def posta(et, squadre):
    """squadre = [(stemma, nome, riga, oggi, se vince, se perde, (titolo, testo) o None)]. Con (titolo, testo) niente percentuali."""
    if any(not x[6] and None in x[3:6] for x in squadre):
        return None
    pc = lambda x: "&gt;99%" if x >= .995 else ("&lt;1%" if x <= .005 else f"{round(x * 100)}%")   # una simulazione non dà mai certezze
    c = box(64, 152, 952, H("La posta in gioco", 124))
    for i, (s, n, riga, oggi, v, p, fisso) in enumerate(squadre):
        y = 302 + i * 478
        c += box(0, y, 1080, "", f"background:{PAN};", 454)
        c += box(64, y + 30, 952, f'{stemma(s, 108)}<div>{H(e(n), 80, lh=.95)}{P(e(riga), 31, CHIARO)}</div>', "display:flex;align-items:center;gap:26px;")
        if fisso:
            px = adatta(fisso[0], 140, 952)
            c += box(64, y + 166 + (140 - px) // 2, 952, H(e(fisso[0]), px, RED, .95) + P(e(fisso[1]), 36, PAP, extra="margin-top:14px"))
            continue
        for x, lab, val, col in ((64, "Oggi", oggi, PAP), (392, "Se vince", v, RED), (720, "Se perde", p, GR)):
            c += box(x, y + 158, 300, f'<div style="{BC}font-size:146px;line-height:1;color:{col}">{pc(val)}</div>{P(lab, 33, CHIARO, 700)}')
        yy = y + 388
        c += box(64, yy, 952, "", f"background:{GRIGIO};", 18) + box(64 + round(952 * p), yy, max(6, round(952 * (v - p))), "", f"background:{RED};", 18)
        c += box(64 + round(952 * oggi) - 5, yy - 12, 10, "", f"background:{PAP};", 42)
    if any(not x[6] for x in squadre):
        c += box(64, 1276, 952, P("Probabilità di andare ai playoff, simulazione PureStats", 27, GR))
        return slide(INK, et, c)
    return slide(INK, et, c + sito(1272))


def arrivano(et, squadre):
    """squadre = [(stemma, nome, [(punti suoi, punti loro, stemma avversaria, in casa)])] dalla più vecchia alla più recente."""
    if any(len(x[2]) < 3 for x in squadre):
        return None
    c = box(64, 152, 952, H("Come arrivano", 124))
    for i, (s, n, gare) in enumerate(squadre):
        y = 302 + i * 490
        v, p = sum(a > b for a, b, *_ in gare), sum(a < b for a, b, *_ in gare)
        pa = len(gare) - v - p
        c += box(64, y, 952, f'{stemma(s, 100)}<div style="flex:1">{H(e(n), 80, lh=.95)}</div><div style="{BC}font-size:80px;line-height:.95">{v}–{p}{f"–{pa}" if pa else ""}</div>',
                 "display:flex;align-items:center;gap:24px;")
        t = ""
        for a, b, so, casa in gare:
            w = a > b
            t += (f'<div style="flex:1;background:{PAN};height:268px;padding:16px 0 18px;display:flex;flex-direction:column;align-items:center;justify-content:space-between;'
                  f'border-top:12px solid {RED if w else GRIGIO}"><div style="{IN}font-weight:700;font-size:26px;color:{PAP if w else GR}">{"Vinta" if w else "Persa" if a < b else "Pari"}</div>'
                  f'<div style="{BC}font-size:70px;line-height:1;color:{PAP if w else GR}">{a}–{b}</div>{stemma(so, 72)}<div style="{IN}font-weight:600;font-size:24px;color:{CHIARO}">'
                  f'{"in casa" if casa else "fuori"}</div></div>')
        c += box(64, y + 114, 952, t, "display:flex;gap:12px;")
        c += box(64, y + 398, 952, P(f"Media: <b>{it(sum(g[0] for g in gare) / len(gare))}</b> punti segnati, <b>{it(sum(g[1] for g in gare) / len(gare))}</b> subiti", 34, CHIARO))
    return slide(INK, et, c)


def confronto(et, s1, s2, righe):
    """righe = [(ruolo, unità, (nome, valore, testo, dettaglio, stato), (…))]. Il valore più alto è in rosso."""
    if len(righe) < 3:
        return None
    c = box(64, 152, 952, H("I protagonisti", 112)) + box(64, 146, 952, stemma(s1, 108) + stemma(s2, 108), "display:flex;justify-content:flex-end;gap:16px;")
    passo = 1010 // len(righe)
    for i, (ruolo, u, a, b) in enumerate(righe):
        y = 278 + i * passo
        c += box(64, y, 952, "", f"background:{PAN};", passo - 14)
        c += box(64, y + 12, 952, e(ruolo), f"{IN}font-weight:700;font-size:28px;text-align:center;color:{GR};")
        for j, (nm, v, t, d, stato) in enumerate((a, b)):
            st_ = f'<span style="background:{RED};color:{INK};font-weight:800;padding:1px 10px;margin-left:10px">{e(stato)}</span>' if stato else ""
            c += box(88 if not j else 548, y + 46, 444, f'<div style="{BC}font-size:{adatta(nm, 54, 440)}px;line-height:1.05;text-transform:uppercase;white-space:nowrap">{e(nm)}</div>'
                     f'<div style="{BC}font-size:88px;line-height:1;color:{RED if v >= max(a[1], b[1]) else PAP}">{e(t)}<span style="{IN}font-weight:600;font-size:27px;color:{CHIARO};'
                     f'margin-left:12px">{e(u)}</span></div><div style="{IN}font-weight:600;font-size:26px;color:{CHIARO}">{e(d)}{st_}</div>', f"text-align:{'right' if j else 'left'};")
    return slide(INK, et, c)


def scontro(et, blocchi):
    """blocchi = due volte (stemma att., nome att., stemma dif., nome dif., [(etichetta, testo, posizione, testo, posizione)])."""
    c = box(64, 152, 952, H("Attacco contro difesa", adatta("Attacco contro difesa", 124, 945), extra="white-space:nowrap;"))
    for i, (sa, na, sd, nd, righe) in enumerate(blocchi):
        y = 290 + i * 486
        tit = lambda t, n: f'<div style="{BC}font-size:46px;line-height:1;text-transform:uppercase">{t}<br>{e(n)}</div>'
        c += box(64, y, 952, f'<div style="display:flex;align-items:center;gap:18px">{stemma(sa, 88)}{tit("Attacco", na)}</div><div style="display:flex;align-items:center;gap:18px;'
                 f'text-align:right">{tit("Difesa", nd)}{stemma(sd, 88)}</div>', "display:flex;justify-content:space-between;align-items:center;")

        def cella(v, p, destra):
            alto = p <= 10
            b = (f'<span style="background:{RED if alto else GRIGIO};color:{INK if alto else PAP};{BC}font-size:42px;line-height:1;padding:7px 12px;min-width:82px;'
                 f'text-align:center">{p}ª</span>')
            n = f'<span style="{BC}font-size:82px;line-height:1">{e(v)}</span>'
            return f'<div style="display:flex;align-items:center;gap:18px;width:330px;justify-content:{"flex-end" if destra else "flex-start"}">{b + n if destra else n + b}</div>'
        for k, (lab, va, pa, vb, pb) in enumerate(righe):
            c += box(64, y + 104 + k * 116, 952, cella(va, pa, False) + f'<div style="{IN}font-weight:700;font-size:30px;color:{CHIARO}">{e(lab)}</div>' + cella(vb, pb, True),
                     f"display:flex;justify-content:space-between;align-items:center;border-top:3px solid {LN};", 114)
    return slide(INK, et, c + box(64, 1276, 952, P("Medie a partita e posizione tra le 32 squadre. In rosso le prime dieci.", 27, GR)))


def infortunati(et, squadre, quando, dove):
    """squadre = [(stemma, nome, [(nome, dettaglio)] fuori, [(…)] in dubbio)]; sotto, quando e dove si gioca."""
    c = box(64, 152, 952, H("Gli infortunati", 124))
    for i, (s, n, fuori, dubbio) in enumerate(squadre):
        r = f'<div style="display:flex;align-items:center;gap:18px;margin-bottom:20px">{stemma(s, 84)}{H(e(n), adatta(n, 62, 350))}</div>'
        voci = [("Fuori", fuori[:4 if dubbio else 6], RED, INK), ("In dubbio", dubbio[:5 - len(fuori[:4]) if fuori else 6], GRIGIO, PAP)]   # con due titoletti ci stanno 5 nomi
        for t, l, bg, fg in voci:
            if not l:
                continue
            r += f'<div style="{IN}font-weight:800;font-size:28px;color:{fg};background:{bg};padding:8px 16px;margin:14px 0 10px">{t}</div>'
            r += "".join(f'<div style="margin-bottom:11px"><div style="{BC}font-size:{adatta(nm, 46, 455)}px;line-height:1.05;text-transform:uppercase;white-space:nowrap">{e(nm)}</div>'
                         f'<div style="{IN}font-weight:600;font-size:26px;line-height:1.2;color:{CHIARO}">{e(d)}</div></div>' for nm, d in l)
        if not fuori and not dubbio:
            r += P("Nessuna assenza segnalata", 32, CHIARO)
        c += box(64 + i * 492, 292, 460, r)
    c += box(0, 1050, 1080, "", f"background:{PAN};border-top:10px solid {RED};", 300)
    c += box(64, 1082, 952, H(e(quando), adatta(quando, 118, 952), PAP, .95) + P(e(dove), 34, CHIARO, 700, "margin-top:6px"))
    return slide(INK, et, c + sito(1272))
