"""Mitteilungen aufs Handy (Web Push). Die Ankündigung geht raus, bevor gekauft wird, danach Kauf und Verkauf.
Secret PUSH_ABO: ein oder mehrere Codes aus der App. Jeder enthält die Geräteanmeldung und den Schlüssel, den genau dieses Gerät erzeugt hat."""
import base64, json, os, re
from datetime import datetime, timezone
from urllib.parse import urlparse

import trader as T

DIENSTE = ("push.apple.com", "fcm.googleapis.com", "push.services.mozilla.com", "notify.windows.com")
MAX_ALTER = 12 * 3600
ANLASS = {"stopp": "Stopp erreicht", "ziel": "Ziel erreicht", "entscheidung": "Meine Entscheidung", "tagesende": "Tagesende", "zwang": "Zwangsverkauf", "boden": "Notbremse für die 1.500-€-Grenze"}


def geraete(text=None):
    out = []
    for c in re.sub(r"\s", "", os.environ.get("PUSH_ABO", "") if text is None else text).split("RT1.")[1:]:
        try:
            d = json.loads(base64.urlsafe_b64decode(c + "=" * (-len(c) % 4)))
            u = urlparse(d["s"]["endpoint"])
            if u.scheme == "https" and any(u.hostname == x or u.hostname.endswith("." + x) for x in DIENSTE) and d["s"]["keys"]["auth"] and d["s"]["keys"]["p256dh"]:
                out.append(({"endpoint": d["s"]["endpoint"], "keys": d["s"]["keys"]}, d["k"]))
        except Exception:
            T.log("::warning::Ein Mitteilungs-Code ist unlesbar")
    return out


def senden(titel, text, tag, abos=None):
    """True, wenn mindestens ein Gerät die Mitteilung angenommen hat. Adresse und Schlüssel kommen nie ins Protokoll."""
    from pywebpush import webpush
    gut = 0
    for sub, key in geraete() if abos is None else abos:
        try:
            webpush(subscription_info=sub, data=json.dumps({"title": titel, "body": text[:300], "tag": tag}, ensure_ascii=False), vapid_private_key=key,
                    vapid_claims={"sub": "https://kzr5wwhnyt-oss.github.io"}, ttl=6 * 3600, timeout=15, headers={"Urgency": "high"})
            gut += 1
        except Exception as e:
            T.log(f"::warning::Mitteilung nicht zugestellt: {type(e).__name__} {getattr(getattr(e, 'response', None), 'status_code', '')}")
    return gut > 0


def z(v, d=2):
    return f"{abs(v):,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def geld(v):
    return ("+" if v >= 0 else "−") + z(v) + " €"


def preis(s, k):
    return z(k, 3 if abs(k) < 5 else 2) + (" €" if T.ist_de(s) else " $")


def uhr(iso):
    return datetime.fromisoformat(iso).astimezone(T.BERLIN).strftime("%H:%M")


def seit(auf, bezug):
    """Uhrzeit, bei einem anderen Tag mit Datum davor."""
    a, b = (datetime.fromisoformat(x).astimezone(T.BERLIN) for x in (auf, bezug))
    return ("" if a.date() == b.date() else f"am {a:%d.%m.} ") + f"um {a:%H:%M} Uhr"


def ereignisse(st):
    """(Schlüssel, Zeitpunkt, Titel, Text) für alles, was das Handy erfahren muss."""
    for o in st["orders"]:
        if o["art"] == "auf" and o["raus"]:
            kurs = f", letzter Kurs {preis(o['s'], o['kurs_vorher'])}" if o.get("kurs_vorher") else ""
            yield (f"{o['id']}:an", o["raus"], f"{'Ich setze gleich auf fallend' if o['seite'] == 'short' else 'Ich kaufe gleich'}: {o['name']}",
                   f"Für bis zu {z(o['betrag'], 0)} € Spielgeld{kurs}. Stopp {z(o['stopp_pct'], 1)} %, Ziel {z(o['ziel_pct'], 1)} %. {o['grund']}")
        if o["art"] == "zu" and o["raus"]:
            yield f"{o['id']}:zuan", o["raus"], f"Ich verkaufe gleich: {o['name']}" if o["seite"] != "short" else f"Ich kaufe gleich zurück: {o['name']}", o["grund"]
    for s, p in [*st["pos"].items(), *((t["s"], t) for t in st["geschlossen"])]:
        betrag = p["einsatz"] if "einsatz" in p else abs(p["n"]) * p["ek"]
        yield (f"{p['id']}:auf", p["auf"], f"{'Leerverkauft' if p['seite'] == 'short' else 'Gekauft'}: {p['name']} für {z(betrag, 0)} €",
               f"{z(p['n'], 2 if abs(p['n']) < 100 else 0)} Stück zu {preis(s, p['kurs'])}. Angekündigt um {uhr(p['angekuendigt'])} Uhr. Spielgeld.")
    for t in st["geschlossen"]:
        yield (f"{t['id']}:zu", t["zu"], f"{'Zurückgekauft' if t['seite'] == 'short' else 'Verkauft'}: {t['name']} {geld(t['pnl'])}",
               f"{ANLASS.get(t['anlass'], t['anlass'])}, Kurs {preis(t['s'], t['kurs_zu'])}. Eröffnet {seit(t['auf'], t['zu'])}." + (f" Depot jetzt {z(st['wert'], 0)} €." if st.get("wert") else ""))
    for e in st["entscheidungen"]:
        if e["aktion"] == "verfallen":
            yield f"{e['trade']}:weg", e["z"], f"Doch nicht gekauft: {e['name']}", e["grund"]

        elif e["aktion"] == "halten" and e["ok"]:
            yield f"{e['trade']}:nacht:{e['z']}", e["z"], f"Ich behalte über Nacht: {e['name']}", f"Kurs {preis(e['s'], e['k'])}. {e['grund']}"

        elif e["aktion"] == "anpassen":
            yield f"{e['trade']}:stopp:{e['z']}", e["z"], f"Stopp nachgezogen: {e['name']}", f"Von {preis(e['s'], e['alt'])} auf {preis(e['s'], e['neu'])}. {e['grund']}"
    tag = st["tag"]
    if tag.get("rueckblick") and tag.get("wert") and st.get("wert"):
        T_ = [t for t in st["geschlossen"] if datetime.fromisoformat(t["zu"]).astimezone(T.BERLIN).strftime("%Y-%m-%d") == tag["datum"]]
        plus, w = st["wert"] - tag["wert"], T.woche(st, datetime.fromisoformat(st["stand"]))
        yield (f"tag:{tag['datum']}", st["stand"], f"Tagesbilanz: {geld(plus)}", f"Depot {z(st['wert'], 0)} €. " + (f"Über Nacht: {', '.join(p['name'] for p in st['pos'].values())}. " if st["pos"] else "") + (f"{len(T_)} Trade{'s' if len(T_) != 1 else ''}, {sum(t['pnl'] > 0 for t in T_)} mit Gewinn." if T_ else "Heute kein Trade verkauft." if st["pos"] else "Heute kein Trade.")
               + f" Woche bisher {geld(w['ergebnis'])}, Ziel +{z(T.WOCHENZIEL, 0)} €.")
        if w["rest"] == [tag["datum"]]:  # letzter Handelstag der Woche
            yield (f"woche:{w['nr']}", st["stand"], f"Woche {w['nr']} von {T.WOCHEN}: {geld(w['ergebnis'])}",
                   ("Wochenziel geschafft." if w["ergebnis"] >= T.WOCHENZIEL else f"Wochenziel verfehlt, es fehlten {z(T.WOCHENZIEL - w['ergebnis'], 0)} €.") + f" Depot {z(st['wert'], 0)} €, Endziel {z(T.ZIEL, 0)} €.")


def melden(st, jetzt=None, abos=None):
    """Schickt alles Neue genau einmal. Was scheitert, wird bei jedem Durchgang erneut versucht. Rückgabe: ob etwas zugestellt wurde."""
    abos, jetzt, was = geraete() if abos is None else abos, jetzt or datetime.now(timezone.utc), False
    if not abos:
        st["push_ok"] = False
        return False
    fertig = st.setdefault("gemeldet", {})
    for k, wann, titel, text in sorted(ereignisse(st), key=lambda e: e[1]):
        if k in fertig or (jetzt - datetime.fromisoformat(wann)).total_seconds() > MAX_ALTER:
            continue
        nr = re.match(r"T(\d+):", k)  # jede Mitteilung beginnt mit der Uhrzeit des Ereignisses und der Trade-Nummer
        text = f"{uhr(wann)} Uhr{f' · Trade {nr[1]}' if nr else ''} · {text}"[:300]
        st["push_ok"] = senden(titel, text, k, abos)
        if st["push_ok"]:
            fertig[k] = T.iso(jetzt)
            st.setdefault("protokoll", []).append({"z": wann, "raus": fertig[k], "titel": titel, "text": text})  # zum Vergleichen in der App
            for o in st["orders"]:
                if k == f"{o['id']}:an" and o["art"] == "auf":
                    o["gemeldet"] = fertig[k]  # erst jetzt darf gekauft werden
            was = True
    return was
