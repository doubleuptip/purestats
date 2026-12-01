"""Inattivi NFL dall'articolo ufficiale della squadra (01/12/2026, strada C scelta da Valerio).

Le squadre pubblicano gli inattivi circa 90 minuti prima del via sul proprio sito. Qui si legge l'RSS delle notizie
del sito ufficiale (robots.txt rispettato), si prende l'articolo degli inattivi uscito nelle ultime 5 ore e si
leggono le righe «ruolo Nome». Ogni nome deve trovarsi nella rosa della partita (lista ESPN, nomi completi da
players.csv nflverse): nessun cognome da solo. Gli elenchi pubblicati solo come immagine qui non si leggono: per
quelle squadre resta ESPN come riserva «non confermata» (fetch_duelli.applica_inattivi). Stesso metodo del bot.
Solo libreria standard; nessuna chiave; 1 richiesta RSS + 1 articolo per squadra che gioca entro 90 minuti.
"""
from __future__ import annotations

import html as H
import re
import unicodedata
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

UA = "purestats (statistiche personali; https://purestats.it)"
SITI = {
    "ARI": "azcardinals.com", "ATL": "atlantafalcons.com", "BAL": "baltimoreravens.com", "BUF": "buffalobills.com",
    "CAR": "panthers.com", "CHI": "chicagobears.com", "CIN": "bengals.com", "CLE": "clevelandbrowns.com",
    "DAL": "dallascowboys.com", "DEN": "denverbroncos.com", "DET": "detroitlions.com", "GB": "packers.com",
    "HOU": "houstontexans.com", "IND": "colts.com", "JAX": "jaguars.com", "KC": "chiefs.com", "LV": "raiders.com",
    "LAC": "chargers.com", "LA": "therams.com", "MIA": "miamidolphins.com", "MIN": "vikings.com", "NE": "patriots.com",
    "NO": "neworleanssaints.com", "NYG": "giants.com", "NYJ": "newyorkjets.com", "PHI": "philadelphiaeagles.com",
    "PIT": "steelers.com", "SF": "49ers.com", "SEA": "seahawks.com", "TB": "buccaneers.com",
    "TEN": "tennesseetitans.com", "WAS": "commanders.com",
}
ELENCO_COMPLETO = 5       # le squadre dichiarano di solito 5-7 inattivi: sotto 5 nomi l'elenco letto è incompleto

_NOME = r"[A-Z][A-Za-z'.\-]+(?:\s(?:[A-Z][A-Za-z'.\-]+|Jr\.?|Sr\.?|II|III|IV))+"
_RUOLO = r"(?:QB|RB|WR|TE|FB|OL|OT|OG|LT|LG|RT|RG|T|G|C|C/G|G/C|DL|DE|DT|NT|EDGE|OLB|ILB|MLB|LB|CB|S|FS|SS|DB|K|P|LS)"
RUOLI_PAROLE = {"quarterback": "QB", "running back": "RB", "wide receiver": "WR", "receiver": "WR",
                "tight end": "TE", "fullback": "FB", "tackle": "T", "offensive tackle": "T", "guard": "G",
                "center": "C", "guard/center": "G", "offensive lineman": "OL", "defensive end": "DE",
                "defensive tackle": "DT", "defensive lineman": "DL", "nose tackle": "NT", "edge rusher": "EDGE",
                "outside linebacker": "OLB", "inside linebacker": "ILB", "linebacker": "LB", "cornerback": "CB",
                "safety": "S", "kicker": "K", "punter": "P", "long snapper": "LS"}
_RUOLO_P = "(?i:" + "|".join(sorted((re.escape(w) for w in RUOLI_PAROLE), key=len, reverse=True)) + ")"
_SALTA = re.compile(r"elevat|activat|will start|backed up|sign|placed|waive|promot|return|claim", re.I)
_RIGA = re.compile(rf"^(?:(?P<pos>{_RUOLO})|(?P<posw>{_RUOLO_P}))\s+(?P<nome>{_NOME})\b")

_robots: dict = {}


def chiave_nome(nome: str) -> str:
    """Nome confrontabile: minuscole, senza accenti, punteggiatura né Jr/Sr/II/III."""
    s = unicodedata.normalize("NFKD", str(nome or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", s)
    return re.sub(r"[^a-z]", "", s)


def _scarica(url: str) -> bytes | None:
    """Scarica rispettando il robots.txt del sito (letto una volta per giro)."""
    host = urllib.parse.urlparse(url).netloc
    rp = _robots.get(host)
    if rp is None:
        rp = urllib.robotparser.RobotFileParser()
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{host}/robots.txt", headers={"User-Agent": UA}),
                                        timeout=15) as r:
                rp.parse(r.read().decode("utf-8", "replace").splitlines())
        except Exception:      # noqa: BLE001 - robots.txt assente: nessun divieto dichiarato
            rp.parse([])
        _robots[host] = rp
    if not rp.can_fetch(UA, url):
        print(f"  Inattivi ufficiali: {url} escluso dal robots.txt, non lo leggo")
        return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=25) as r:
            return r.read()
    except Exception as e:     # noqa: BLE001 - resta ESPN come riserva
        print(f"  Inattivi ufficiali: {url} non raggiungibile ({e})")
        return None


def articoli_inattivi(rss: bytes, adesso: datetime, ore: int = 5) -> list[str]:
    """Link degli articoli «inactive» dell'RSS ufficiale usciti nelle ultime `ore`, dal più recente."""
    try:
        radice = ET.fromstring(rss)
    except ET.ParseError:
        return []
    trovati = []
    for it in radice.iter("item"):
        titolo = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        if not link or not re.search(r"(?i)\binactive", titolo + " " + link):
            continue
        try:
            quando = parsedate_to_datetime(it.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        if quando.tzinfo is None:
            quando = quando.replace(tzinfo=timezone.utc)
        if adesso - timedelta(hours=ore) <= quando <= adesso + timedelta(hours=1):
            trovati.append((quando, link))
    return [l for _q, l in sorted(trovati, reverse=True)]


def righe_testo(pagina: bytes) -> list[str]:
    """Blocchi di testo brevi (voci di elenco e paragrafi, anche spezzati da <br>) di un articolo HTML."""
    t = pagina.decode("utf-8", "replace")
    t = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", t)
    out = []
    for b in re.findall(r"(?is)<(?:li|p|h[2-6])[^>]*>(.*?)</(?:li|p|h[2-6])>", t):
        for riga in re.split(r"(?i)<br\s*/?>", b):
            s = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", riga))).strip()
            if s:
                out.append(s)
    return out


def elenco_da_pagina(pagina: bytes) -> list[tuple[str, str]]:
    """[(ruolo, nome)] dalle righe brevi «ruolo Nome» come le scrivono i siti delle squadre."""
    out = []
    for b in righe_testo(pagina):
        if len(b.split()) > 9 or _SALTA.search(b):
            continue
        m = _RIGA.match(b)
        if m:
            ruolo = m.group("pos") or RUOLI_PAROLE.get((m.group("posw") or "").lower(), "")
            nome = re.sub(r"\s*\(.*$", "", m.group("nome")).strip()
            if (ruolo.upper(), nome) not in out:
                out.append((ruolo.upper(), nome))
    return out


def assegna(elenco: list[tuple[str, str]], rose: dict[str, set[str]]) -> dict[str, list[list[str]]]:
    """Assegna ogni nome letto alla squadra nella cui rosa compare (nome completo). I nomi che non tornano si
    scartano: nell'articolo possono esserci righe che non sono giocatori."""
    out: dict[str, list[list[str]]] = {}
    for ruolo, nome in elenco:
        k = chiave_nome(nome)
        squadre = [sq for sq, nomi in rose.items() if k in nomi]
        if len(squadre) == 1 and [ruolo, nome] not in out.get(squadre[0], []):
            out.setdefault(squadre[0], []).append([ruolo, nome])
    return out


def ufficiali(schede: list, nome_da_id) -> int:
    """Per le partite NFL con la lista ESPN già letta (mercato.inattivi: da 90 minuti prima del via) cerca
    l'articolo ufficiale degli inattivi di ciascuna squadra. Scrive sc["inattiviUfficiali"] = {lato: {nomi, link}}.
    nome_da_id(id ESPN) -> nome completo. Restituisce le squadre trovate."""
    adesso = datetime.now(timezone.utc)
    trovate = 0
    rss_letti: dict[str, bytes | None] = {}
    for sc in schede:
        lista = sc.get("inattivi") or {}
        if not lista:
            continue
        rose = {}
        for lato in ("casa", "ospite"):
            voci = (lista.get(lato) or {})
            nomi = {chiave_nome(nome_da_id(pid)) for _c, pid in (voci.get("inattivi") or []) + (voci.get("attivi") or [])
                    if nome_da_id(pid)}
            if nomi:
                rose[sc[lato]] = nomi
        uff = sc.get("inattiviUfficiali") or {}
        for lato in ("casa", "ospite"):
            sq = sc[lato]
            if (uff.get(lato) or {}).get("nomi") or sq not in SITI or not rose:
                continue
            if sq not in rss_letti:
                rss_letti[sq] = _scarica(f"https://www.{SITI[sq]}/rss/news")
            for link in articoli_inattivi(rss_letti[sq] or b"", adesso)[:2]:
                pagina = _scarica(link)
                if not pagina:
                    continue
                per_squadra = assegna(elenco_da_pagina(pagina), rose)
                # l'articolo di una squadra elenca spesso anche gli inattivi dell'avversaria
                for lato2 in ("casa", "ospite"):
                    nomi = per_squadra.get(sc[lato2])
                    if nomi and not (uff.get(lato2) or {}).get("nomi"):
                        uff[lato2] = {"nomi": nomi, "link": link, "ora": adesso.isoformat(timespec="minutes")}
                        trovate += 1
                if (uff.get(lato) or {}).get("nomi"):
                    break
        if uff:
            sc["inattiviUfficiali"] = uff
    return trovate
