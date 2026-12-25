"""Aufruf: python3 tests/test_trader.py (ohne Netz, ohne KI)."""
import copy, os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import trader as T
T.log = lambda *a: None

fehl = 0
def ok(b, t):
    global fehl
    print(("OK   " if b else "FEHL ") + t); fehl += not b

MO = datetime(2026, 12, 28, 17, 0, tzinfo=T.BERLIN)  # Montag, 11:00 New York
MIN = timedelta(minutes=1)
def Q(t=MO, zurueck=30, bars=None, **k):
    """flache Minutenkerzen bis t; bars={"AAA": {minute_relativ_zu_MO: (o,h,l,c)}} überschreibt einzelne"""
    e = int(t.timestamp()) // 60 * 60; out = {}
    for s, v in {"AAA": 100.0, "BBB": 50.0, "EURUSD=X": 1.25, "^GSPC": 7000.0, **{a.replace("_", "."): b for a, b in k.items()}}.items():
        out[s] = [[x, *((bars or {}).get(s, {}).get((x - int(MO.timestamp())) // 60, (v,) * 4))] for x in range(e - zurueck * 60, e + 1, 60)]
    return out
def M(s, z=MO, **k): return dict({"id": f"m-{s}", "s": s, "n": s, "z": T.iso(z - timedelta(hours=1)), "typ": "deal", "titel": f"{s} Meldung", "k": 100.0, "quellen": []}, **k)
def E(s, a="kaufen", **k): return dict({"id": f"m-{s}", "aktion": a, "betrag_eur": 3000, "stopp_pct": 4, "ziel_pct": 6, "grund": "Test"}, **k)
def lauf(st, ms, antwort, t=MO, q=None):
    rufe = []
    def frage(p): rufe.append(p); return antwort
    T.durchgang(st, {"meldungen": ms, "q": {}}, t, lambda s: q or Q(t), frage)
    return rufe
def raus(st, t):
    for o in st["orders"]: o.update(raus=T.iso(t), commit="abc")
def offen(s="AAA", a="kaufen", **k):
    st = T.neu(MO); lauf(st, [M(s)], {"meldungen": [E(s, a, **k)]}); raus(st, MO + MIN / 2); lauf(st, [], {}, MO + 2 * MIN); return st

st = T.neu(MO); r = lauf(st, [M("AAA")], {"meldungen": [E("AAA")]})
ok(len(r) == 1 and len(st["orders"]) == 1 and not st["pos"] and st["cash"] == 3000, "Entscheidung ist erst nur eine Ankündigung, noch kein Kauf")
lauf(st, [], {}, MO + 5 * MIN); ok(not st["pos"], "unveröffentlicht wird nie ausgeführt")
raus(st, MO + 5.5 * MIN); q = Q(MO + 5 * MIN, bars={"AAA": {i: (80,) * 4 for i in range(-30, 6)}})
lauf(st, [], {}, MO + 6 * MIN, q); ok(not st["pos"], "billigere Kurse von VOR der Ankündigung zählen nicht")
q = Q(MO + 9 * MIN, bars={"AAA": {6: (101, 102, 100.5, 101.5), 7: (105, 105, 104, 105)}})
lauf(st, [], {}, MO + 9 * MIN, q); p = st["pos"]["AAA"]
ok(p["kurs"] == 101 and p["auf"] == T.iso(MO + 6 * MIN) and p["auf"] > p["angekuendigt"], "Kauf zur Eröffnung der ersten Minute NACH der Ankündigung, auch wenn der Lauf später kommt")
ok(abs(p["n"] * p["ek"] - 3000) < .01 and abs(p["ek"] - 101 * 1.002 / 1.25) < 1e-4 and p["commit"] == "abc", "Größe, Spanne, Euro und Beleg stimmen")
st = offen(); a = copy.deepcopy(st); t = MO + 10 * MIN
lauf(a, [], {}, t, Q(t, bars={"AAA": {5: (99, 99, 90, 98)}})); g = a["geschlossen"][0]
ok(g["anlass"] == "stopp" and g["kurs_zu"] == st["pos"]["AAA"]["stopp"] and g["zu"] == T.iso(MO + 5 * MIN), "Stopp mitten in der Minute erkannt")
ok(abs(a["cash"] - 3000 - g["pnl"]) < .02, "Bargeld und Gewinnrechnung stimmen überein")
a = copy.deepcopy(st); lauf(a, [], {}, t, Q(t, bars={"AAA": {5: (85, 86, 84, 85)}}))
ok(a["geschlossen"][0]["kurs_zu"] == 85, "Kurslücke unter dem Stopp: es zählt der schlechtere Kurs")
a = copy.deepcopy(st); lauf(a, [], {}, t, Q(t, bars={"AAA": {5: (100, 120, 80, 100)}}))
ok(a["geschlossen"][0]["anlass"] == "stopp", "Stopp und Ziel in derselben Minute: Stopp zählt")
a = copy.deepcopy(st); lauf(a, [], {}, t, Q(t, bars={"AAA": {5: (100, 108, 99, 107)}}))
ok(a["geschlossen"][0]["anlass"] == "ziel" and a["geschlossen"][0]["pnl"] > 0, "Ziel erreicht")
s = offen(a="short"); lauf(s, [], {}, t, Q(t, bars={"AAA": {5: (100, 105, 99, 104)}}))
ok(s["geschlossen"][0]["anlass"] == "stopp" and s["geschlossen"][0]["pnl"] < 0, "Short: Stopp oben")
a = copy.deepcopy(st); t = MO.replace(hour=21, minute=47); lauf(a, [], {}, t)
ok(a["geschlossen"][0]["anlass"] == "tagesende" and a["geschlossen"][0]["zu"] == T.iso(MO.replace(hour=21, minute=45)), "Daytrade: um 21:45 wird verkauft")
a = copy.deepcopy(st); t = MO.replace(hour=22, minute=6); lauf(a, [], {}, t, Q(MO.replace(hour=19), 100))
ok(not a["pos"] and a["geschlossen"][0]["anlass"] == "tagesende", "verkürzter Handelstag: trotzdem nichts über Nacht")
a = copy.deepcopy(st); t = MO + 30 * MIN; r = lauf(a, [], {"positionen": [{"aktie": "AAA", "aktion": "schliessen", "grund": "x"}]}, t)
ok(not r, "Positionen ohne neue Meldung nur stündlich überdenken")
t = MO + 61 * MIN; lauf(a, [], {"positionen": [{"aktie": "AAA", "aktion": "schliessen", "grund": "x"}]}, t); n = len(a["pos"]); raus(a, t + MIN / 2)
lauf(a, [], {}, t + 3 * MIN, Q(t + 3 * MIN, bars={"AAA": {60: (110,) * 4 , 62: (101,) * 4}} and {"AAA": {62: (101,) * 4}}))
ok(n == 1 and a["geschlossen"][0]["kurs_zu"] == 101 and a["geschlossen"][0]["commit_zu"] == "abc" and not a["orders"], "auch der Verkauf wird erst angekündigt, dann ausgeführt")
st2 = T.neu(MO); lauf(st2, [M("AAA")], {"meldungen": [E("AAA")]}); raus(st2, MO + MIN / 2); lauf(st2, [], {}, MO + 40 * MIN, Q(MO))
ok(not st2["orders"] and not st2["pos"] and st2["entscheidungen"][-1]["aktion"] == "verfallen", "kein neuer Kurs: Order verfällt")
st2 = T.neu(MO); lauf(st2, [M("AAA"), M("BBB")], {"meldungen": [E("AAA", betrag_eur=99999, stopp_pct=1), E("BBB", betrag_eur=99999, stopp_pct=8)]})
ok([o["betrag"] for o in st2["orders"]] == [7500, 3000], "Größe gedeckelt: 2,5 × Depot je Position, 8 % Risiko am Stopp")
nam = [f"L{x}" for x in "ABCDEF"]; k = {n: 10. for n in nam}; st2 = T.neu(MO); lauf(st2, [M(n) for n in nam], {"meldungen": [E(n, betrag_eur=9e4, stopp_pct=2) for n in nam]}, q=Q(**k))
ok(sum(o["betrag"] for o in st2["orders"]) <= 15000 and len(st2["orders"]) <= 4, "Hebel zusammen höchstens 5 ×, höchstens 4 Positionen")
raus(st2, MO + MIN / 2); lauf(st2, [], {}, MO + 2 * MIN, Q(MO + 2 * MIN, **k)); z = copy.deepcopy(st2)
for p in z["pos"].values(): p["stopp"] = 1
t = MO + 5 * MIN; lauf(z, [], {}, t, Q(t, bars={n: {4: (8.6,) * 4, 5: (8.6,) * 4} for n in nam}, **k))
ok(not z["pos"] and z["geschlossen"][0]["anlass"] == "zwang", "Zwangsverkauf, wenn das Eigenkapital fast weg ist")
st2 = T.neu(MO); lauf(st2, [M("AAA")], {"meldungen": [E("AAA", stopp_pct=0)]})
ok(not st2["orders"] and not st2["entscheidungen"][0]["ok"], "ohne Stopp kein Trade")
st2 = T.neu(MO); lauf(st2, [M("AAA")], {"meldungen": [E("ZZZ"), {"id": "m-AAA", "aktion": "alles rein"}, "quatsch"], "positionen": [{"aktie": ["x"], "aktion": "schliessen"}]})
ok(not st2["orders"] and not st2["gesehen"], "unbekannte Meldung und Aktion ignoriert")
ok(lauf(T.neu(MO), [M("1813.T"), M("IMB.L"), M(None), M("BTC-USD")], {}) == [], "nur US- und Xetra-Aktien")
ok(lauf(T.neu(MO), [M("AAA")], {}, q=Q(MO - timedelta(hours=1))) == [], "alter Kurs (Feiertag, Handelsstopp): keine Runde")
ok(not T.handelszeit("AAA", MO.replace(hour=21, minute=5)) and not T.handelszeit("SAP.DE", MO) and T.handelszeit("AAA", MO.replace(hour=15, minute=36)), "keine neuen Trades kurz vor Schluss")
st2 = T.neu(MO); st2["tag"] = {"datum": "2026-12-28", "wert": 4000, "ki": 0}; lauf(st2, [M("AAA")], {"meldungen": [E("AAA")]})
ok(not st2["orders"] and "Tagesbremse" in st2["entscheidungen"][0]["hinweis"], "Tagesbremse ab −20 %")
a = copy.deepcopy(st); alt = a["pos"]["AAA"]["stopp"]; T.anwenden(a, {"positionen": [{"aktie": "AAA", "aktion": "anpassen", "stopp_pct": 12}]}, [], Q(), MO + 3 * MIN); w = a["pos"]["AAA"]["stopp"]
T.anwenden(a, {"positionen": [{"aktie": "AAA", "aktion": "anpassen", "stopp_pct": 2}]}, [], Q(), MO + 3 * MIN)
ok(w == alt and a["pos"]["AAA"]["stopp"] == 98 and a["pos"]["AAA"]["geprueft"] >= (MO + 3 * MIN).timestamp(), "Stopp nur enger, und er gilt nicht rückwirkend")
st2 = T.neu(MO); st2["tag"] = {"datum": "2026-12-28", "wert": 3000, "ki": 11}; ok(lauf(st2, [M("AAA")], {}) == [], "KI-Grenze: der Rückblick bleibt frei")
st2 = T.neu(MO); lauf(st2, [M("AAA")], {"meldungen": [E("AAA", "lassen")]}); t = MO.replace(hour=22, minute=8); lauf(st2, [], {}, t, Q(t, AAA=130.))
ok(st2["entscheidungen"][0]["folge"] == 30.0, "Ausgelassenes wird am Tagesende nachgemessen")
a = copy.deepcopy(st); t = MO.replace(hour=22, minute=8); a["ende"] = "2026-12-28"
T.durchgang(a, {}, t, lambda s: Q(t), lambda p: {"lektionen": [{"text": "Echt", "belege": ["T1", "T99"]}, {"text": "Ohne", "belege": ["T77"]}], "fazit": "x"})
ok([(l["text"], l["belege"]) for l in a["lektionen"]] == [("Echt", ["T1"])] and a.get("fertig"), "Lektionen nur mit echten Belegen, Woche danach abgeschlossen")
ok(a["tagesfazit"] == {"2026-12-28": "x"}, "Tagesfazit wird je Tag aufgehoben")
ok(T.ende_tag(MO) == "2027-01-04", "5 Handelstage ab 28.12., Neujahr zählt nicht")
st2 = T.neu(MO)
def kaputt(p): raise ValueError("x")
T.durchgang(st2, {"meldungen": [M("AAA")]}, MO, lambda s: Q(), kaputt)
ok(not st2["gesehen"] and st2["tag"]["ki"] == 1, "KI-Ausfall: Meldung kommt später wieder")
import json, tempfile
f = os.path.join(tempfile.mkdtemp(), "depot.json"); open(f, "w").write('{"wartet": true}')
ok(T.laden(f, MO)["cash"] == 3000, "Wartedatei wird am Montag zum frischen Depot")
T.speichern(st, f); ok(T.laden(f, MO) == json.loads(json.dumps(st)), "laufendes Depot wird unverändert weitergeführt")
print("Fehler:", fehl); sys.exit(bool(fehl))
