"""Instagram e Pagina Facebook di PureStats (dal 28/11/2026, scelta di Valerio).

Legge la coda preparata da scripts/social.py (ramo «social» del repository, pubblico), propone ogni contenuto a
Valerio in privato con il bot PureStats (immagini + didascalia + bottoni) e lo pubblica SOLO dopo il suo ✅:
  ✅ Instagram + Facebook · 📸 Solo Instagram · ❌ Scarta
I bottoni li riceve il bot (purestats_canale.py, modo «bot»), che scrive la scelta in data/social_scelte.json;
questo script, a ogni giro, la esegue e aggiorna il messaggio con il risultato e i collegamenti.
Niente scommesse né Charlie: i contenuti vengono solo dai file pubblici del sito.

Configurazione in config.toml:
  [purestats_instagram]  token (della Pagina, senza scadenza), instagram_id, pagina_id  ← strumenti/instagram_token.py
                         automatici = []   tipi da pubblicare senza chiedere (es. ["accadde"]); vuoto = chiede sempre
  [purestats_canale]     token del bot PureStats;  [telegram] chat_id di Valerio
12/12/2026 (Valerio: «penso sia ora che vengano pubblicate da sole»): tutti i tipi escono DA SOLI, tranne i «manuali»
(carte 2187 e reel delle carte, che restano con i bottoni; i video di Charlie non passano di qui). Ogni contenuto nuovo
riceve un orario d'uscita: almeno PREAVVISO_MIN minuti dopo, almeno SPAZIO_MIN minuti dopo il precedente (Instagram,
account giovane), mai di notte (NOTTE: 23-7 ora italiana, si sposta alle 7). Nessun tetto giornaliero: il calendario
lo fa la coda. Il bot avvisa Valerio «esce alle HH:MM» con le immagini e il bottone ❌ Annulla. Prima escono i
contenuti che scadono prima (guida TV). [purestats_instagram] manuali = [...] cambia l'elenco dei manuali;
«automatici» non serve più.

Uso (crontab, ogni 2 minuti, con flock):
  python3 strumenti/purestats_social.py giro     propone i nuovi, esegue le scelte, segna gli scaduti
  python3 strumenti/purestats_social.py prova    controlla token e account e prova a preparare (non pubblica) un'immagine
Stato in data/social_stato.json, registro in data/social.log (ultime 300 righe).

08/12/2026 (Valerio: «correggiamo una volta per tutte»): Instagram rifiutava i post con «Application request limit
reached» (limite di richieste di Meta, molto basso per un account nuovo) perché il controllo «è pronto?» girava ogni
5 secondi, fino a 60 volte a post. Ora: attesa iniziale e controllo ogni 20 secondi con un tetto; prima di pubblicare
si legge quanto limite resta (intestazioni di Meta) e se è quasi finito Instagram aspetta; esito separato per
Instagram e Facebook («⚠️ Pubblicato solo su Facebook» con il bottone «Riprova Instagram»), nuovo tentativo da solo
fino a 2 volte quando il limite si libera; registro con il codice d'errore di Meta e l'uso del limite.
"""
import json
import re
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

CARTELLA = Path(__file__).resolve().parent.parent
STATO = CARTELLA / "data" / "social_stato.json"
SCELTE = CARTELLA / "data" / "social_scelte.json"     # scritto dal bot quando Valerio preme un bottone
REGISTRO = CARTELLA / "data" / "social.log"
RAMO = "https://raw.githubusercontent.com/doubleuptip/purestats/social"
GRAPH = "https://graph.facebook.com/v25.0"
VIDEO = "https://graph-video.facebook.com/v25.0"
ADESSO = datetime.now(timezone.utc)
UA = {"User-Agent": "purestats-social (pubblicazione PureStats)"}
NOMI_TIPO = {"guida": "📺 Guida TV", "carte": "⭐ Carte 2187", "reel": "🎬 Reel 2187", "leggenda": "📖 Leggende",
             "anteprima": "🏈 Anteprima", "cronaca": "🏁 Cronaca", "risultati": "📊 Risultati", "accadde": "📅 Accadde oggi",
             "corsa": "📈 Corsa ai playoff"}
NOMI_DOVE = {"ig": "Instagram", "fb": "Facebook"}
LIMITE_USO = 80              # % del limite di Meta oltre cui Instagram aspetta invece di provare
RIPROVE_AUTO = 2             # nuovi tentativi da soli dopo un errore temporaneo (poi resta il bottone)
CODICI_LIMITE = {4, 17, 32, 613, 80002}    # «troppe richieste» nelle risposte di Meta
BLOCCO_SPAM = 2207051        # codice 4 con questo sottocodice: Instagram frena le pubblicazioni dell'account (anti-spam)
IG_SPAZIO_MIN = 30           # 12/12/2026 (Valerio: «parti da 30»): almeno 30 minuti tra due post Instagram
SPAZIO_MIN = 30              # distanza tra due uscite automatiche programmate (Instagram e Facebook insieme)
PREAVVISO_MIN = 10           # l'avviso con ❌ Annulla arriva almeno 10 minuti prima dell'uscita
NOTTE = (23, 7)              # niente uscite automatiche dalle 23 alle 7 italiane
MANUALI = {"carte", "reel"}  # tipi che chiedono ancora i bottoni (carte 2187 spente fino al 31/12/2026)
ROMA = ZoneInfo("Europe/Rome")
IG_PAUSA_BLOCCO_ORE = 6      # dopo un blocco anti-spam Instagram non si riprova per 6 ore
USO = {}                     # ultime intestazioni di uso lette da Meta in questo giro


class ErroreMeta(RuntimeError):
    """Errore HTTP con il codice di Meta (quando c'è): serve a distinguere limite, token e il resto."""
    def __init__(self, testo, codice=None, sottocodice=None, dopo=None):
        super().__init__(testo)
        self.codice, self.sottocodice, self.dopo = codice, sottocodice, dopo


def _leggi_uso(intestazioni):
    """Intestazioni X-App-Usage e X-Business-Use-Case-Usage: percentuale più alta e minuti per tornare liberi."""
    if not intestazioni:
        return
    for nome in ("x-app-usage", "x-business-use-case-usage"):
        v = intestazioni.get(nome)
        if not v:
            continue
        try:
            j = json.loads(v)
        except ValueError:
            continue
        voci = [j] if "call_count" in j else [x for lst in j.values() if isinstance(lst, list) for x in lst]
        for x in voci:
            pc = max(float(x.get(k) or 0) for k in ("call_count", "total_cputime", "total_time"))
            USO["percento"] = max(USO.get("percento", 0), pc)
            USO["minuti"] = max(USO.get("minuti", 0), float(x.get("estimated_time_to_regain_access") or 0))


def e_blocco(x):
    return getattr(x, "sottocodice", None) == BLOCCO_SPAM


def didascalia_ig(voce):
    """19/12/2026 (Valerio): su Instagram i link nella didascalia non si toccano; al loro posto «link in bio», che porta a
    purestats.it/ig (la griglia dei post con il collegamento a ognuno). Facebook tiene il link diretto."""
    return re.sub(r"https://purestats\.it[^\s)]*", "link in bio", voce["didascalia"])


def chiave_testo(t):
    """Didascalia ridotta a lettere e cifre (primi 80): per riconoscere un post già uscito."""
    return "".join(c for c in (t or "").lower() if c.isalnum())[:80]


def e_limite(x):
    return getattr(x, "codice", None) in CODICI_LIMITE or "request limit" in str(x).lower() or "too many calls" in str(x).lower()


def e_token(x):
    t = str(x).lower()
    return getattr(x, "codice", None) == 190 or "access token" in t or "session has been invalidated" in t


def scrivi(riga):
    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    righe = REGISTRO.read_text(encoding="utf-8").splitlines()[-299:] if REGISTRO.exists() else []
    righe.append(f"{ADESSO:%Y-%m-%d %H:%M} UTC  {riga}")
    REGISTRO.write_text("\n".join(righe) + "\n", encoding="utf-8")


def leggi_json(p, vuoto):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return vuoto


def salva_json(p, dati):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def http(url, dati=None, intestazioni=None, corpo=None, attesa=60):
    """POST se ci sono dati o corpo, altrimenti GET. Errori HTTP → RuntimeError con il messaggio di Meta/Telegram."""
    if dati is not None:
        corpo = urllib.parse.urlencode(dati).encode()
    req = urllib.request.Request(url, data=corpo, headers={**UA, **(intestazioni or {})})
    try:
        with urllib.request.urlopen(req, timeout=attesa) as r:
            _leggi_uso(r.headers)
            testo = r.read()
    except urllib.error.HTTPError as err:
        _leggi_uso(err.headers)
        dettaglio, codice, sotto = err.read().decode("utf-8", "replace"), None, None
        try:
            j = json.loads(dettaglio)
            e = j.get("error") or {}
            codice = e.get("code") if isinstance(e, dict) else None
            sotto = e.get("error_subcode") if isinstance(e, dict) else None
            dettaglio = (e.get("message") if isinstance(e, dict) else None) or j.get("description") or dettaglio
        except ValueError:
            pass
        raise ErroreMeta(f"HTTP {err.code}" + (f" (codice {codice}" + (f"/{sotto}" if sotto else "") + ")" if codice else "")
                         + f": {str(dettaglio)[:300]}", codice, sotto) from None
    try:
        return json.loads(testo.decode("utf-8"))
    except ValueError:
        return testo


def file_pronto(url, tentativi=4):
    """Controlla che il file del ramo «social» sia davvero raggiungibile come immagine o video prima di darlo a Meta.
    08/12/2026: subito dopo che il workflow ripubblica il ramo, raw.githubusercontent può rispondere per qualche
    minuto senza il file e Meta rifiuta il post (codice 9004 «Only photo or video can be accepted»), sprecando
    richieste del limite. Questo controllo non conta sul limite di Meta: fino a 4 prove, 30 secondi l'una dall'altra."""
    for i in range(tentativi):
        try:
            req = urllib.request.Request(f"{url}?t={int(time.time())}", headers={**UA, "Range": "bytes=0-1023"})
            with urllib.request.urlopen(req, timeout=30) as r:
                tipo = (r.headers.get("Content-Type") or "").lower()
                if r.status in (200, 206) and (tipo.startswith(("image/", "video/")) or url.lower().endswith((".jpg", ".mp4"))):
                    return
                motivo = f"tipo {tipo or 'sconosciuto'}"
        except (urllib.error.URLError, TimeoutError) as x:
            motivo = str(x)
        if i < tentativi - 1:
            time.sleep(30)
    raise RuntimeError(f"il file {url.rsplit('/', 2)[-2]}/{url.rsplit('/', 1)[-1]} non è ancora raggiungibile su GitHub ({motivo})")


# ------------------------------------------------------------------ Telegram (bot PureStats, chat di Valerio)
class Bot:
    def __init__(self, token, chat):
        self.base, self.chat = f"https://api.telegram.org/bot{token}/", chat

    def chiama(self, metodo, **dati):
        dati = {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v) for k, v in dati.items()}
        return http(self.base + metodo, dati=dati).get("result")

    def proponi(self, voce, numero):
        if voce.get("video"):
            self.chiama("sendVideo", chat_id=self.chat, video=f"{RAMO}/{voce['video']}", supports_streaming="true")
        elif len(voce["immagini"]) == 1:
            self.chiama("sendPhoto", chat_id=self.chat, photo=f"{RAMO}/{voce['immagini'][0]}")
        else:
            self.chiama("sendMediaGroup", chat_id=self.chat,
                        media=[{"type": "photo", "media": f"{RAMO}/{x}"} for x in voce["immagini"][:10]])
        bottoni = {"inline_keyboard": [[{"text": "✅ Instagram + Facebook", "callback_data": f"s|e|{numero}"}],
                                       [{"text": "📸 Solo Instagram", "callback_data": f"s|i|{numero}"},
                                        {"text": "❌ Scarta", "callback_data": f"s|x|{numero}"}]]}
        scade = datetime.fromisoformat(voce["scade"]).astimezone(ZoneInfo("Europe/Rome")).strftime("%d/%m alle %H:%M")
        return self.chiama("sendMessage", chat_id=self.chat, parse_mode="HTML", reply_markup=bottoni,
                           text=f"<b>{NOMI_TIPO.get(voce['tipo'], voce['tipo'])}</b> · da pubblicare?\n"
                                f"<i>Scade il {scade}</i>\n\n{esc(voce['didascalia'])}")["message_id"]

    def preavvisa(self, voce, numero, esce):
        """Contenuto automatico (12/12/2026): immagini + «esce alle HH:MM» + ❌ Annulla (stesso bottone «Scarta»)."""
        nota = ""
        try:
            self.mostra(voce)
        except Exception as x:               # noqa: BLE001
            # 02/01/2027: Telegram non scaricava un'immagine (WEBPAGE_CURL_FAILED) e il post restava fermo per ore:
            # l'avviso parte lo stesso, solo testo, e l'uscita si programma (i file li ricontrolla file_pronto prima di Meta)
            scrivi(f"{voce['chiave']}: immagini non mandate su Telegram ({x}), avviso solo con il testo")
            nota = "⚠️ <i>Telegram non ha caricato le immagini: il post esce lo stesso, completo.</i>\n"
        bottoni = {"inline_keyboard": [[{"text": "❌ Annulla", "callback_data": f"s|x|{numero}"}]]}
        return self.chiama("sendMessage", chat_id=self.chat, parse_mode="HTML", reply_markup=bottoni,
                           text=f"<b>{NOMI_TIPO.get(voce['tipo'], voce['tipo'])}</b> · esce da solo {quando_it(esce)}\n"
                                f"<i>Su Instagram e Facebook. Se non va bene premi Annulla prima di quell'ora.</i>\n{nota}\n"
                                f"{esc(voce['didascalia'])}")["message_id"]

    def mostra(self, voce):
        t = f"?t={int(time.time())}"         # indirizzo nuovo a ogni tentativo: Telegram ricorda quelli falliti (02/01/2027)
        if voce.get("video"):
            self.chiama("sendVideo", chat_id=self.chat, video=f"{RAMO}/{voce['video']}{t}", supports_streaming="true")
        elif len(voce["immagini"]) == 1:
            self.chiama("sendPhoto", chat_id=self.chat, photo=f"{RAMO}/{voce['immagini'][0]}{t}")
        else:
            self.chiama("sendMediaGroup", chat_id=self.chat,
                        media=[{"type": "photo", "media": f"{RAMO}/{x}{t}"} for x in voce["immagini"][:10]])

    def esito(self, msg_id, testo_vecchio, riga, bottone=None):
        """Riscrive il messaggio della proposta con il risultato (sostituisce quello di prima). bottone = (testo,
        numero) aggiunge «Riprova», altrimenti i bottoni spariscono."""
        tastiera = {"inline_keyboard": [[{"text": bottone[0], "callback_data": f"s|r|{bottone[1]}"}]] if bottone else []}
        try:
            self.chiama("editMessageText", chat_id=self.chat, message_id=msg_id, parse_mode="HTML", reply_markup=tastiera,
                        text=(testo_vecchio or "")[:3500] + "\n\n" + riga, disable_web_page_preview="true")
        except RuntimeError:
            self.chiama("sendMessage", chat_id=self.chat, parse_mode="HTML", text=riga, reply_markup=tastiera)


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ------------------------------------------------------------------ Meta
class Meta:
    def __init__(self, c):
        self.token, self.ig, self.pagina = c["token"], c["instagram_id"], c["pagina_id"]

    def g(self, percorso, **parametri):
        return http(f"{GRAPH}/{percorso}?" + urllib.parse.urlencode({**parametri, "access_token": self.token}))

    def p(self, percorso, base=GRAPH, **dati):
        return http(f"{base}/{percorso}", dati={**dati, "access_token": self.token}, attesa=180)

    def aspetta(self, contenitore, video=False, prima=None, controlli=None):
        """Meta prepara il contenuto in background: si aspetta FINISHED. Ogni controllo è una richiesta che conta sul
        limite: attesa iniziale (immagini 10 s, video 30 s), poi un controllo ogni 20 s, al massimo 9 (immagini, circa
        3 minuti) o 15 (video, circa 5 minuti). Prima era ogni 5 s fino a 60 volte."""
        time.sleep(prima if prima is not None else (30 if video else 10))
        n = controlli or (15 if video else 9)
        for i in range(n):
            r = self.g(contenitore, fields="status_code,status")
            st = r.get("status_code")
            if st == "FINISHED":
                return
            if st in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Instagram non ha accettato il contenuto ({r.get('status')})")
            if i < n - 1:
                time.sleep(20)
        raise RuntimeError(f"Instagram non ha finito di preparare il contenuto in {n} controlli")

    def gia_pubblicato(self, voce):
        """Collegamento al post Instagram con la stessa didascalia uscito negli ultimi 3 giorni, se c'è. Meta a volte
        risponde con un errore a media_publish ma il post esce lo stesso: senza questo controllo si rischia il doppione."""
        k = chiave_testo(didascalia_ig(voce))
        for m in self.g(f"{self.ig}/media", fields="caption,permalink,timestamp", limit="12").get("data") or []:
            try:
                recente = (ADESSO - datetime.strptime(m.get("timestamp", ""), "%Y-%m-%dT%H:%M:%S%z")).days < 3
            except ValueError:
                recente = True
            if recente and k and chiave_testo(m.get("caption")) == k:
                return m.get("permalink") or "https://www.instagram.com/purestats1/"
        return None

    def spazio(self):
        """Una richiesta leggera per leggere quanto limite resta. Minuti da aspettare se è oltre LIMITE_USO, altrimenti 0."""
        USO.clear()
        self.g(self.ig, fields="id")
        if USO.get("percento", 0) >= LIMITE_USO:
            return max(60, USO.get("minuti", 0))
        return 0

    def instagram(self, voce):
        ai = {"is_ai_generated": "true"} if voce.get("ai") else {}
        for x in ([] if voce.get("video") else voce["immagini"][:10]):
            file_pronto(f"{RAMO}/{x}")
        if voce.get("video"):
            dati = http(f"{RAMO}/{voce['video']}", attesa=120)
            c = self.p(f"{self.ig}/media", media_type="REELS", upload_type="resumable", caption=didascalia_ig(voce),
                       share_to_feed="true", **ai)
            http(c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/v25.0/{c['id']}", corpo=dati, attesa=300,
                 intestazioni={"Authorization": f"OAuth {self.token}", "offset": "0", "file_size": str(len(dati))})
            contenitore = c["id"]
            self.aspetta(contenitore, video=True)
        elif len(voce["immagini"]) == 1:
            contenitore = self.p(f"{self.ig}/media", image_url=f"{RAMO}/{voce['immagini'][0]}", caption=didascalia_ig(voce), **ai)["id"]
            self.aspetta(contenitore)
        else:
            figli = []
            for x in voce["immagini"][:10]:
                figli.append(self.p(f"{self.ig}/media", image_url=f"{RAMO}/{x}", is_carousel_item="true")["id"])
            time.sleep(10)                    # di solito bastano: un controllo a immagine, non un giro di attese
            for f in figli:
                self.aspetta(f, prima=0, controlli=4)
            contenitore = self.p(f"{self.ig}/media", media_type="CAROUSEL", children=",".join(figli),
                                 caption=didascalia_ig(voce), **ai)["id"]
            self.aspetta(contenitore)
        mid = self.p(f"{self.ig}/media_publish", creation_id=contenitore)["id"]
        try:
            return self.g(mid, fields="permalink").get("permalink") or "https://www.instagram.com/purestats1/"
        except RuntimeError:
            return "https://www.instagram.com/purestats1/"

    def facebook(self, voce):
        for x in ([] if voce.get("video") else voce["immagini"][:10]):
            file_pronto(f"{RAMO}/{x}")
        if voce.get("video"):
            r = self.p(f"{self.pagina}/videos", base=VIDEO, file_url=f"{RAMO}/{voce['video']}", description=voce["didascalia"])
            return f"https://www.facebook.com/{r.get('id')}"
        foto = [self.p(f"{self.pagina}/photos", url=f"{RAMO}/{x}", published="false")["id"] for x in voce["immagini"][:10]]
        dati = {"message": voce["didascalia"]}
        for i, f in enumerate(foto):
            dati[f"attached_media[{i}]"] = json.dumps({"media_fbid": f})
        r = self.p(f"{self.pagina}/feed", **dati)
        return f"https://www.facebook.com/{r.get('id')}"


# ------------------------------------------------------------------ giro
def configurazione():
    cfg = tomllib.load(open(CARTELLA / "config.toml", "rb"))
    ig, can = cfg.get("purestats_instagram") or {}, cfg.get("purestats_canale") or {}
    chat = str((cfg.get("telegram") or {}).get("chat_id") or "").strip()
    mancano = [n for n, v in (("[purestats_instagram] token/instagram_id/pagina_id",
                               ig.get("token") and ig.get("instagram_id") and ig.get("pagina_id")),
                              ("[purestats_canale] token", can.get("token")), ("[telegram] chat_id", chat)) if not v]
    if mancano:
        scrivi("configurazione incompleta, manca: " + "; ".join(mancano))
        sys.exit(1)
    return ig, Bot(can["token"], chat), Meta(ig)


def ora_it(t):
    return t.astimezone(ROMA).strftime("%H:%M")


def quando_it(t):
    """«alle 14:30» oggi, «domani alle 7:00», altrimenti «il 14/12 alle 9:00» (ora italiana)."""
    r, oggi = t.astimezone(ROMA), ADESSO.astimezone(ROMA).date()
    if r.date() == oggi:
        return f"alle {r:%H:%M}"
    if r.date() == oggi + timedelta(days=1):
        return f"domani alle {r:%H:%M}"
    return f"il {r:%d/%m} alle {r:%H:%M}"


def prossima_uscita(stato):
    """Orario d'uscita del prossimo contenuto automatico: dopo il preavviso, dopo l'ultima uscita programmata o fatta su
    Instagram + SPAZIO_MIN, dopo un'eventuale pausa di Instagram, fuori dalla notte."""
    t = ADESSO + timedelta(minutes=PREAVVISO_MIN)
    for k in ("ultima_uscita", "ig_ultimo"):
        if stato.get(k):
            t = max(t, datetime.fromisoformat(stato[k]) + timedelta(minutes=SPAZIO_MIN))
    if stato.get("ig_pausa"):
        t = max(t, datetime.fromisoformat(stato["ig_pausa"]))
    r = t.astimezone(ROMA)
    if r.hour >= NOTTE[0] or r.hour < NOTTE[1]:
        giorno = r.date() + timedelta(days=1 if r.hour >= NOTTE[0] else 0)
        t = datetime(giorno.year, giorno.month, giorno.day, NOTTE[1], 0, tzinfo=ROMA).astimezone(timezone.utc)
    return t.replace(second=0, microsecond=0)


def pubblica(voce, dove, meta, stato):
    """Pubblica su ciascuna piattaforma di `dove` («ig», «fb») e restituisce {piattaforma: (riuscito, link o errore)}.
    Un errore su una non ferma l'altra. Instagram (08/12/2026):
    - non si prova durante una pausa (limite pieno o blocco anti-spam, stato["ig_pausa"]);
    - account nuovo: almeno IG_SPAZIO_MIN minuti tra due post, gli altri restano in coda ed escono da soli;
    - prima di pubblicare e dopo un errore si guarda se il post è già uscito (mai doppioni);
    - con il blocco anti-spam (codice 4/2207051) pausa di IG_PAUSA_BLOCCO_ORE ore."""
    esiti = {}
    for d in dove:
        try:
            if d == "ig":
                pausa = stato.get("ig_pausa")
                if pausa and datetime.fromisoformat(pausa) > ADESSO:
                    raise ErroreMeta(f"{stato.get('ig_pausa_motivo') or 'limite di richieste di Meta'}: pausa fino alle "
                                     f"{ora_it(datetime.fromisoformat(pausa))}", 4, stato.get("ig_pausa_sotto"),
                                     datetime.fromisoformat(pausa))
                ultimo = stato.get("ig_ultimo")
                if ultimo and ADESSO - datetime.fromisoformat(ultimo) < timedelta(minutes=IG_SPAZIO_MIN):
                    dopo = datetime.fromisoformat(ultimo) + timedelta(minutes=IG_SPAZIO_MIN)
                    raise ErroreMeta(f"in coda, per non pubblicare troppo di fila su un account nuovo: esce alle {ora_it(dopo)}",
                                     "coda", None, dopo)
                minuti = meta.spazio()
                if minuti:
                    stato["ig_pausa"] = (ADESSO + timedelta(minutes=minuti)).isoformat(timespec="minutes")
                    stato["ig_pausa_motivo"], stato["ig_pausa_sotto"] = "limite di richieste di Meta quasi finito", None
                    raise ErroreMeta(f"limite di richieste di Meta quasi finito ({USO.get('percento', 0):.0f}%)", 4)
                gia = meta.gia_pubblicato(voce)
                if gia:
                    scrivi(f"{voce['chiave']}: su Instagram c'era già (uscito a un tentativo precedente), nessun doppione")
                    esiti[d] = (True, gia)
                else:
                    esiti[d] = (True, meta.instagram(voce))
                stato["ig_ultimo"] = ADESSO.isoformat(timespec="minutes")
            else:
                esiti[d] = (True, meta.facebook(voce))
        except Exception as x:               # noqa: BLE001
            if d == "ig" and getattr(x, "codice", None) not in ("coda",) and not getattr(x, "dopo", None):
                if e_blocco(x) or e_limite(x):
                    try:                     # a volte il post esce lo stesso
                        gia = meta.gia_pubblicato(voce)
                    except Exception:        # noqa: BLE001
                        gia = None
                    if gia:
                        scrivi(f"{voce['chiave']}: Instagram ha risposto con un errore ma il post è uscito ({x})")
                        stato["ig_ultimo"] = ADESSO.isoformat(timespec="minutes")
                        esiti[d] = (True, gia)
                        continue
                if e_blocco(x):
                    stato["ig_pausa"] = (ADESSO + timedelta(hours=IG_PAUSA_BLOCCO_ORE)).isoformat(timespec="minutes")
                    stato["ig_pausa_motivo"] = "Instagram ha frenato le pubblicazioni automatiche (protezione anti-spam)"
                    stato["ig_pausa_sotto"] = BLOCCO_SPAM
                elif e_limite(x):
                    stato["ig_pausa"] = (ADESSO + timedelta(minutes=max(60, USO.get("minuti", 0)))).isoformat(timespec="minutes")
                    stato["ig_pausa_motivo"], stato["ig_pausa_sotto"] = "limite di richieste di Meta", None
            esiti[d] = (False, x)
            scrivi(f"{voce['chiave']}: {NOMI_DOVE[d]} non riuscito ({x}; uso del limite {USO.get('percento', 0):.0f}%)")
    return esiti


def applica_esito(chiave, s, voce, dove, esiti, bot, stato, automatica=False):
    """Aggiorna lo stato della voce e il messaggio su Telegram: chi è riuscito, chi no e perché, quando si riprova."""
    fatti = set(s.get("fatti") or [])
    for d, (ok, val) in esiti.items():
        if ok:
            fatti.add(d)
            s.setdefault("link", {})[d] = val
    manca = [d for d in dove if d not in fatti]
    s["fatti"], s["manca"] = sorted(fatti), manca
    s["stato"] = "pubblicato" if not manca else ("parziale" if fatti else "errore")
    s["quando"] = ADESSO.isoformat(timespec="minutes")
    link = " · ".join(f'{"📸" if d == "ig" else "📘"} <a href="{s["link"][d]}">{NOMI_DOVE[d]}</a>'
                      for d in ("ig", "fb") if d in fatti)
    if not manca:
        s.pop("riprova", None)
        s["bottone"] = False
        riga = f"✅ <b>Pubblicato su {' e '.join(NOMI_DOVE[d] for d in ('ig', 'fb') if d in fatti)}</b> · {link}"
        bot.esito(s["msg"], s.get("testo"), riga) if s.get("msg") else bot.chiama(
            "sendMessage", chat_id=bot.chat, parse_mode="HTML", disable_web_page_preview="true", text=riga)
        scrivi(f"{chiave}: pubblicato ({' + '.join(NOMI_DOVE[d] for d in sorted(fatti))})"
               + (" al nuovo tentativo automatico" if automatica else ""))
        return
    errori = {d: esiti[d][1] for d in manca if d in esiti and not esiti[d][0]}
    token = any(e_token(x) for x in errori.values())
    coda = bool(errori) and all(getattr(x, "codice", None) == "coda" for x in errori.values())
    s["coda"] = coda
    attese = [x.dopo for x in errori.values() if getattr(x, "dopo", None)]
    if any(e_blocco(x) for x in errori.values()) and stato.get("ig_pausa"):
        attese.append(datetime.fromisoformat(stato["ig_pausa"]))
    if coda:
        dopo = max(attese) if attese else ADESSO + timedelta(minutes=IG_SPAZIO_MIN)
        s["riprova"] = dopo.isoformat(timespec="minutes")
        quando = f"Esce da solo su Instagram alle {ora_it(dopo)}."
    elif token:
        s.pop("riprova", None)          # col token rotto riprovare da soli non serve: si rinnova e si preme Riprova
        quando = "Rinnova il token, poi premi Riprova."
    elif s.get("tentativi", 0) < RIPROVE_AUTO and datetime.fromisoformat(voce["scade"]) > ADESSO:
        dopo = max([ADESSO + timedelta(hours=1)] + attese
                   + ([datetime.fromisoformat(stato["ig_pausa"])] if "ig" in manca and stato.get("ig_pausa") else []))
        s["riprova"] = dopo.isoformat(timespec="minutes")
        quando = f"Riprovo da solo alle {ora_it(dopo)}."
    else:
        s.pop("riprova", None)
        quando = "Tentativi automatici finiti: premi Riprova quando vuoi."
    motivi = " · ".join((f"⏳ {NOMI_DOVE[d]} {esc(str(x)[:200])}" if getattr(x, "codice", None) == "coda" else
                         f"⚠️ {NOMI_DOVE[d]} non riuscito: " + ("Instagram ha frenato le pubblicazioni automatiche dell'account "
                          "(protezione anti-spam per gli account nuovi, codice 4/2207051)" if e_blocco(x) else esc(str(x)[:200])))
                         for d, x in errori.items())
    testa = ((f"📘 <b>Pubblicato su Facebook</b> · {link}" if coda else
              f"⚠️ <b>Pubblicato solo su {' e '.join(NOMI_DOVE[d] for d in sorted(fatti))}</b> · {link}") if fatti
             else ("⏳ <b>In coda</b>" if coda else "❌ <b>Non pubblicato</b>"))
    bottone = ("🔁 Riprova " + " e ".join(NOMI_DOVE[d] for d in manca), s["numero"])
    riga = f"{testa}\n{motivi}\n<i>{quando}</i>"
    if s.get("msg"):
        bot.esito(s["msg"], s.get("testo"), riga, bottone)
    else:
        s["msg"] = bot.chiama("sendMessage", chat_id=bot.chat, parse_mode="HTML", disable_web_page_preview="true", text=riga,
                              reply_markup={"inline_keyboard": [[{"text": bottone[0], "callback_data": f"s|r|{bottone[1]}"}]]}
                              )["message_id"]
        s["testo"] = f"<b>{NOMI_TIPO.get(voce['tipo'], voce['tipo'])}</b> (automatico)"
    s["bottone"] = True
    scrivi(f"{chiave}: {s['stato']} (riuscito: {', '.join(NOMI_DOVE[d] for d in sorted(fatti)) or 'niente'}; "
           f"manca: {', '.join(NOMI_DOVE[d] for d in manca)})" + (f"; nuovo tentativo alle {ora_it(datetime.fromisoformat(s['riprova']))}"
                                                                  if s.get("riprova") else ""))


def controlla_token(ig, bot, meta, stato):
    """Ogni 3 ore prova il token (1 chiamata gratuita). Se Meta lo rifiuta avvisa Valerio su Telegram, al massimo una
    volta al giorno, con il motivo e il comando per rifarlo: così non lo si scopre solo quando fallisce un post."""
    ct = stato.setdefault("token", {})
    if ct.get("provato") and (ADESSO - datetime.fromisoformat(ct["provato"])).total_seconds() < 3 * 3600:
        return
    ct["provato"] = ADESSO.isoformat(timespec="minutes")
    try:
        meta.g(meta.ig, fields="username")
        if ct.get("rotto"):
            bot.chiama("sendMessage", chat_id=bot.chat, text="✅ Instagram e Facebook: il token funziona di nuovo.")
        ct.pop("rotto", None); ct.pop("avvisato", None)
    except Exception as x:               # noqa: BLE001
        testo = str(x)
        if not any(k in testo.lower() for k in ("access token", "session", "oauth", "190")):
            scrivi(f"controllo token: errore non legato al token ({testo[:200]}), riprovo tra 3 ore")
            return
        ct["rotto"] = testo[:300]
        scrivi(f"controllo token: Meta lo rifiuta ({testo[:200]})")
        if not ct.get("avvisato") or (ADESSO - datetime.fromisoformat(ct["avvisato"])).days >= 1:
            sistema = ig.get("tipo_token") == "sistema"
            bot.chiama("sendMessage", chat_id=bot.chat, parse_mode="HTML", text=(
                "⚠️ <b>Instagram e Facebook: il token non vale più</b>\n" + esc(testo[:300]) + "\n\n"
                + ("È un token di utente di sistema: controlla in business.facebook.com che l'utente di sistema e le risorse "
                   "assegnate ci siano ancora, rigenera il token e lancia:" if sistema else
                   "Succede con il token di Graph API Explorer (cambio password, uscita da tutte le sessioni, controlli di "
                   "sicurezza). Soluzione definitiva: token di utente di sistema, poi:")
                + "\n<code>cd /home/ubuntu/radar-assenze &amp;&amp; python3 strumenti/instagram_token.py sistema</code>"))
            ct["avvisato"] = ADESSO.isoformat(timespec="minutes")


def giro():
    ig, bot, meta = configurazione()
    manuali = set(ig["manuali"]) if isinstance(ig.get("manuali"), list) else MANUALI
    try:
        coda = http(f"{RAMO}/coda.json?t={int(ADESSO.timestamp())}", attesa=30)
    except Exception as x:               # noqa: BLE001
        scrivi(f"coda non letta ({x}): riprovo al prossimo giro")
        return
    voci = {v["chiave"]: v for v in (coda.get("voci") if isinstance(coda, dict) else None) or []}
    stato = leggi_json(STATO, {"voci": {}, "numero": 0})
    sv = stato["voci"]
    try:
        controlla_token(ig, bot, meta, stato)
    except Exception as x:               # noqa: BLE001
        scrivi(f"controllo token non riuscito ({x})")
    salva_json(STATO, stato)

    # 1. scelte arrivate dai bottoni
    scelte = leggi_json(SCELTE, [])
    if scelte:
        SCELTE.unlink(missing_ok=True)
    per_numero = {s.get("numero"): k for k, s in sv.items()}
    for sc in scelte:
        chiave = per_numero.get(sc.get("numero"))
        s = sv.get(chiave or "")
        riprova = sc["scelta"] == "r"
        if not s or s["stato"] not in (("parziale", "errore") if riprova else ("proposto", "programmato")) or (riprova and not s.get("manca")):
            continue
        voce = voci.get(chiave)
        if sc["scelta"] == "x":
            s["stato"] = "scartato"
            bot.esito(s["msg"], s.get("testo"), "❌ Annullato: non esce" if s.get("esce") else "❌ Scartato")
            s["quando"] = ADESSO.isoformat(timespec="minutes")
        elif not voce or datetime.fromisoformat(voce["scade"]) <= ADESSO:
            s["stato"] = "scaduto" if not riprova else s["stato"]
            bot.esito(s["msg"], s.get("testo"), "⌛ Scaduto: non più pubblicabile")
            s["bottone"] = False
            s["quando"] = ADESSO.isoformat(timespec="minutes")
        else:
            dove = list(s.get("manca") or []) if riprova else (["ig", "fb"] if sc["scelta"] == "e" else ["ig"])
            if riprova:
                stato.pop("ig_pausa", None)    # l'ha chiesto Valerio: si prova davvero (il controllo del limite resta)
            applica_esito(chiave, s, voce, s.get("dove") or dove, pubblica(voce, dove, meta, stato), bot, stato)
            s.setdefault("dove", dove)
        salva_json(STATO, stato)

    # 2. nuovi contenuti: i manuali si propongono con i bottoni, gli altri ricevono un orario d'uscita e l'avviso
    #    con ❌ Annulla. Prima quelli che scadono prima (la guida TV del giorno prima di un'anteprima di domenica).
    for chiave, voce in sorted(voci.items(), key=lambda kv: kv[1]["scade"]):
        if chiave in sv or datetime.fromisoformat(voce["scade"]) <= ADESSO:
            continue
        stato["numero"] += 1
        s = sv[chiave] = {"numero": stato["numero"], "tipo": voce["tipo"], "stato": "proposto",
                          "quando": ADESSO.isoformat(timespec="minutes")}
        try:
            if voce["tipo"] not in manuali:
                esce = prossima_uscita(stato)
                if esce >= datetime.fromisoformat(voce["scade"]):
                    s["stato"] = "scaduto"
                    scrivi(f"{chiave}: non programmato, la coda arriva alle {ora_it(esce)} e il contenuto scade prima")
                    salva_json(STATO, stato)
                    continue
                s.update(stato="programmato", esce=esce.isoformat(timespec="minutes"), dove=["ig", "fb"])
                s["msg"] = bot.preavvisa(voce, s["numero"], esce)
                s["testo"] = (f"<b>{NOMI_TIPO.get(voce['tipo'], voce['tipo'])}</b> (automatico)\n\n{esc(voce['didascalia'])}")
                stato["ultima_uscita"] = s["esce"]
            else:
                s["msg"] = bot.proponi(voce, s["numero"])
                s["testo"] = (f"<b>{NOMI_TIPO.get(voce['tipo'], voce['tipo'])}</b>\n\n{esc(voce['didascalia'])}")
        except Exception as x:           # noqa: BLE001
            del sv[chiave]
            stato["numero"] -= 1
            scrivi(f"{chiave}: avviso non mandato ({x}), riprovo al prossimo giro")
            continue
        scrivi(f"{chiave}: {s['stato']}" + (f", esce {quando_it(datetime.fromisoformat(s['esce']))}" if s.get("esce") else ""))
        salva_json(STATO, stato)

    # 2b. uscite automatiche arrivate all'ora (una per giro: lo spazio tra i post lo dà già la programmazione)
    for chiave, s in sorted(sv.items(), key=lambda kv: kv[1].get("esce") or ""):
        if s["stato"] != "programmato" or datetime.fromisoformat(s["esce"]) > ADESSO:
            continue
        voce = voci.get(chiave)
        if not voce or datetime.fromisoformat(voce["scade"]) <= ADESSO:
            s["stato"], s["quando"] = "scaduto", ADESSO.isoformat(timespec="minutes")
            bot.esito(s["msg"], s.get("testo"), "⌛ Scaduto prima dell'uscita")
            scrivi(f"{chiave}: scaduto prima dell'uscita")
        else:
            ultimo = stato.get("ig_ultimo")
            if ultimo and ADESSO - datetime.fromisoformat(ultimo) < timedelta(minutes=IG_SPAZIO_MIN):
                break                    # il crontab ha ritardato l'ultimo post: si aspetta il giro dopo, insieme
            applica_esito(chiave, s, voce, s["dove"], pubblica(voce, s["dove"], meta, stato), bot, stato)
        salva_json(STATO, stato)
        break

    # 3. nuovi tentativi automatici (errori temporanei, al massimo RIPROVE_AUTO volte, mai col token rotto)
    for chiave, s in sv.items():
        voce = voci.get(chiave)
        if (s["stato"] in ("parziale", "errore") and s.get("riprova") and datetime.fromisoformat(s["riprova"]) <= ADESSO
                and voce and datetime.fromisoformat(voce["scade"]) > ADESSO):
            if not s.get("coda"):
                s["tentativi"] = s.get("tentativi", 0) + 1      # l'attesa in coda non è un tentativo fallito
            applica_esito(chiave, s, voce, s.get("dove") or ["ig", "fb"], pubblica(voce, list(s["manca"]), meta, stato),
                          bot, stato, automatica=True)
            salva_json(STATO, stato)

    # 4. proposte scadute senza risposta; bottone «Riprova» tolto quando il contenuto scade
    for chiave, s in sv.items():
        voce = voci.get(chiave)
        scaduta = not voce or datetime.fromisoformat(voce["scade"]) <= ADESSO
        if s.get("bottone") and scaduta and s.get("msg"):
            s["bottone"] = False
            s.pop("riprova", None)
            try:
                bot.chiama("editMessageReplyMarkup", chat_id=bot.chat, message_id=s["msg"], reply_markup={"inline_keyboard": []})
            except RuntimeError:
                pass
        if s["stato"] == "proposto" and scaduta:
            s["stato"] = "scaduto"
            if s.get("msg"):
                try:
                    bot.chiama("editMessageReplyMarkup", chat_id=bot.chat, message_id=s["msg"], reply_markup={"inline_keyboard": []})
                    bot.esito(s["msg"], s.get("testo"), "⌛ Scaduto senza risposta")
                except RuntimeError:
                    pass
    # stato: si tengono 30 giorni
    stato["voci"] = {k: s for k, s in sv.items()
                     if (ADESSO - datetime.fromisoformat(s["quando"])).days <= 30}
    salva_json(STATO, stato)


def prova():
    ig, bot, meta = configurazione()
    u = meta.g(meta.ig, fields="username,followers_count")
    pg = meta.g(meta.pagina, fields="name")
    print(f"Instagram @{u.get('username')} ({u.get('followers_count', 0)} follower) · Pagina Facebook «{pg.get('name')}»")
    coda = http(f"{RAMO}/coda.json", attesa=30)
    # il contenuto più recente non ancora scaduto (i vecchi possono essere già usciti dal ramo)
    voci = [v for v in (coda.get("voci") if isinstance(coda, dict) else None) or []
            if v.get("immagini") and datetime.fromisoformat(v["scade"]) > ADESSO]
    voce = voci[-1] if voci else None
    if voce:
        file_pronto(f"{RAMO}/{voce['immagini'][0]}")
        c = meta.p(f"{meta.ig}/media", image_url=f"{RAMO}/{voce['immagini'][0]}", is_carousel_item="true")["id"]
        meta.aspetta(c, prima=10, controlli=4)
        print(f"Instagram legge le immagini dal ramo «social»: contenitore di prova pronto (NON pubblicato, scade da solo in 24 ore)")
    else:
        print("Coda vuota o non ancora creata: controllo delle immagini rimandato")
    print(f"Uso del limite di richieste di Meta: {USO.get('percento', 0):.0f}%"
          + (f", libero tra circa {USO['minuti']:.0f} minuti" if USO.get("minuti") else "")
          + f" (Instagram aspetta da solo oltre il {LIMITE_USO}%)")
    bot.chiama("sendMessage", chat_id=bot.chat, text="Prova PureStats social: il bot può scriverti qui. Nessun post pubblicato.")
    print("Messaggio di prova mandato su Telegram. Tutto a posto.")


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else ""
    if modo == "giro":
        giro()
    elif modo == "prova":
        try:
            prova()
        except RuntimeError as x:
            sys.exit(f"Prova non riuscita: {x}")
    else:
        print(__doc__)
