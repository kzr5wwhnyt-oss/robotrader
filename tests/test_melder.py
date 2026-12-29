"""Mitteilungen ohne Netz: verschlüsselt wirklich, entschlüsselt wie das Handy. Braucht pywebpush. Sendet nichts."""
import base64, copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timedelta, timezone
import http_ece, requests
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
import melder as N, trader as T
fehl = 0
def ok(b, t):
    global fehl; fehl += not b; print("OK  " if b else "FEHL", t)
b64 = lambda b: base64.urlsafe_b64encode(b).decode().rstrip("=")
h = ec.generate_private_key(ec.SECP256R1()); auth = os.urandom(16)
pub = h.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
key = b64(ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value.to_bytes(32, "big"))
code = lambda u: "RT1." + b64(json.dumps({"s": {"endpoint": u, "keys": {"p256dh": b64(pub), "auth": b64(auth)}}, "k": key}).encode())
post, status = [], [201]
class A:
    text = ""; headers = {}; reason = ""; content = b""
    def __init__(s): s.status_code = status[0]
def falsch(self, url, data=None, headers=None, **k): post.append((url, json.loads(http_ece.decrypt(data, private_key=h, auth_secret=auth)), headers)); return A()
requests.Session.post = falsch; requests.post = lambda url, **k: falsch(None, url, **k)
G = code("https://web.push.apple.com/abc")
ok(len(N.geraete(G[:80] + "\n " + G[80:] + "\n" + code("https://fcm.googleapis.com/x"))) == 2, "zwei Codes, auch mit Umbruch")
ok(N.geraete(code("https://boese.example/x") + code("http://web.push.apple.com/x") + code("https://xpush.apple.com/") + "RT1.quatsch") == [] and N.geraete("") == [], "fremde Adressen und Unsinn abgelehnt")
t = datetime(2026, 12, 28, 15, 0, tzinfo=timezone.utc); os.environ["PUSH_ABO"] = G
st = T.neu(t); st["wert"] = 3000
o = {"art": "auf", "id": "T1", "s": "SA", "name": "Seabridge Gold", "seite": "long", "betrag": 4500.0, "stopp_pct": 3.0, "ziel_pct": 5.0, "raus": None, "grund": "Fund bestätigt.", "kurs_vorher": 24.7}
st["orders"] = [o]; ok(not N.melden(st, t) and not post, "nichts vor der Veröffentlichung")
o["raus"] = T.iso(t); status[0] = 500; ok(not N.melden(st, t) and not st["gemeldet"], "Fehler beim Zustellen gilt nicht als gemeldet, Kauf bleibt gesperrt"); ok("gemeldet" not in o and st["push_ok"] is False, "App zeigt die Störung")
post.clear(); status[0] = 201; ok(N.melden(st, t) and post[0][1]["title"] == "Ich kaufe gleich: Seabridge Gold" and "4.500 €" in post[0][1]["body"] and post[0][2]["Urgency"] == "high" and o["gemeldet"], "Ankündigung mit Betrag kommt entschlüsselbar an"); print("    ", post[0][1])
ok(post[0][1]["body"].startswith("16:00 Uhr · Trade 1 · Für bis zu") and "letzter Kurs 24,70 $" in post[0][1]["body"] and st["protokoll"][0]["text"] == post[0][1]["body"], "Ankündigung nennt Uhrzeit, Trade-Nummer und Kurs, App hat denselben Wortlaut")
ok(not N.melden(st, t) and len(post) == 1, "jede Mitteilung nur einmal")
p = {"id": "T1", "name": "Seabridge Gold", "seite": "long", "n": 194.2, "ek": 23.17, "kurs": 24.74, "auf": T.iso(t + timedelta(minutes=1)), "angekuendigt": T.iso(t)}
st["orders"] = []; st["pos"] = {"SA": p}; N.melden(st, t); st["pos"] = {}
st["geschlossen"] = [{**p, "s": "SA", "einsatz": 4500.0, "zu": T.iso(t + timedelta(hours=1)), "kurs_zu": 25.98, "pnl": 213.71, "anlass": "ziel"}]
st["entscheidungen"] = [{"aktion": "verfallen", "trade": "T2", "z": T.iso(t), "name": "IonQ", "grund": "Kein Kurs."}]
N.melden(st, t + timedelta(hours=1)); T_ = [x[1]["title"] for x in post]
ok(T_[1:] == ["Gekauft: Seabridge Gold für 4.500 €", "Doch nicht gekauft: IonQ", "Verkauft: Seabridge Gold +213,71 €"], "Kauf, Verfall und Verkauf je einmal"); [print("    ", x[1]) for x in post[1:]]
import re
ok([x[1]["body"][:9] for x in post] == ["16:00 Uhr", "16:01 Uhr", "16:00 Uhr", "17:00 Uhr"], "jede Mitteilung beginnt mit der Uhrzeit des Ereignisses")
a = copy.deepcopy(st); a["gemeldet"] = {}; n = len(post); N.melden(a, t + timedelta(hours=14)); ok(len(post) == n, "Altes wird nicht nachträglich gemeldet")
post.clear(); a["orders"] = [{"art": "zu", "id": "T5", "name": "IonQ", "seite": "long", "raus": T.iso(t), "grund": "These hinfällig."}]; a["geschlossen"] = []; a["stand"] = T.iso(t); a["tag"] = {"datum": "2026-12-28", "wert": 2950.0, "rueckblick": True}
a["entscheidungen"] = [{"aktion": "anpassen", "trade": "T5", "z": T.iso(t), "s": "SA", "name": "IonQ", "alt": 24.0, "neu": 24.5, "grund": "Gewinn sichern."}]; N.melden(a, t)
ok(sorted(x[1]["title"] for x in post) == ["Ich verkaufe gleich: IonQ", "Stopp nachgezogen: IonQ", "Tagesbilanz: +50,00 €"], "Verkaufsabsicht, Stopp und Tagesbilanz"); ok(all(re.match(r"\d\d:\d\d Uhr · ", x[1]["body"]) for x in post), "auch Verkaufsabsicht, Stopp und Tagesbilanz mit Uhrzeit"); [print("    ", x[1]) for x in post]
os.environ["PUSH_ABO"] = G; post.clear(); do = datetime(2026, 12, 31, 21, 10, tzinfo=timezone.utc); b = T.neu(t); b.update(wert=3210.0, stand=T.iso(do), tag={"datum": "2026-12-31", "wert": 3100.0, "rueckblick": True}); N.melden(b, do)
ok([x[1]["title"] for x in post] == ["Tagesbilanz: +110,00 €", "Woche 1 von 5: +210,00 €"] and "geschafft" in post[1][1]["body"], "Wochenbilanz am letzten Handelstag"); [print("    ", x[1]) for x in post]
post.clear(); c = T.neu(t); di = t + timedelta(days=1); c.update(wert=3050.0, stand=T.iso(di), entscheidungen=[{"aktion": "halten", "ok": o_, "trade": "T7", "z": T.iso(di), "s": "SA", "name": "Seabridge Gold", "k": 25.1, "grund": "Fund wirkt nach."} for o_ in (True, False)], geschlossen=[{**p, "s": "SA", "einsatz": 4500.0, "zu": T.iso(di), "kurs_zu": 25.98, "pnl": 213.71, "anlass": "ziel"}], gemeldet={"T1:auf": "x"}); N.melden(c, di)
ok(sorted(x[1]["title"] for x in post) == ["Ich behalte über Nacht: Seabridge Gold", "Verkauft: Seabridge Gold +213,71 €"] and any("Eröffnet am 28.12. um 16:01 Uhr" in x[1]["body"] for x in post), "über Nacht: Mitteilung und Datum beim Verkauf"); [print("    ", x[1]) for x in post]
os.environ["PUSH_ABO"] = ""; ok(not N.melden(a, t), "ohne Code wird nichts verschickt")
print("Fehler:", fehl); sys.exit(bool(fehl))
