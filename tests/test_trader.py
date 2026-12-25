"""Aufruf: python3 tests/test_trader.py (ohne Netz, ohne KI)."""
import copy, os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import trader as T

fehl = 0
def ok(b, t):
    global fehl
    print(("OK   " if b else "FEHL ") + t); fehl += not b

MO = datetime(2026, 12, 28, 17, 0, tzinfo=T.BERLIN)  # Montag, 11:00 New York
def Q(t=MO, **k): return {s.replace("_", "."): [v, T.iso(t)] for s, v in {"AAA": 100.0, "BBB": 50.0, **k}.items()} | {"EURUSD=X": [1.25, T.iso(t)], "^GSPC": [7000.0, T.iso(t)]}
def M(s, i=None, z=MO, **k): return dict({"id": i or f"m-{s}", "s": s, "n": s, "z": T.iso(z - timedelta(hours=1)), "typ": "deal", "titel": f"{s} Meldung", "k": 100.0, "quellen": []}, **k)
def E(s, a="kaufen", **k): return dict({"id": f"m-{s}", "aktion": a, "betrag_eur": 1000, "stopp_pct": 8, "ziel_pct": 15, "tage": 5, "grund": "Test"}, **k)
def lauf(st, ms, antwort, t=MO, q=None):
    rufe = []
    def frage(p): rufe.append(p); return antwort
    T.durchgang(st, {"meldungen": ms, "q": {}}, t, lambda s: q or Q(t), frage)
    return rufe

st = T.neu(MO); r = lauf(st, [M("AAA")], {"meldungen": [E("AAA")]})
p = st["pos"]["AAA"]
ok(len(r) == 1 and abs(p["n"] * p["ek"] - 1000) < .01 and abs(st["cash"] - 1999) < .01, "Kauf 1000 € plus 1 € Gebühr")
ok(abs(p["ek"] - 80 * 1.002) < 1e-6 and abs(p["stopp"] / p["ek"] - .92) < 1e-6, "Einstand in Euro mit Spanne, Stopp 8 % darunter")
ok(not lauf(st, [M("AAA")], {}, MO + timedelta(minutes=40)), "beurteilte Meldung wird nicht erneut gefragt")
ok(lauf(copy.deepcopy(st), [M("BBB")], {}, MO + timedelta(minutes=10)) == [], "mindestens 20 Minuten zwischen zwei Runden")
s2 = copy.deepcopy(st); lauf(s2, [], {}, MO + timedelta(minutes=5), Q(MO + timedelta(minutes=5), AAA=80.0))
ok(not s2["pos"] and s2["geschlossen"][0]["anlass"] == "stopp" and abs(s2["geschlossen"][0]["vk"] - 64 * .998) < 1e-3, "Stopp: Verkauf zum echten Kurs, Lücke trifft voll")
ok(abs(s2["cash"] - 3000 - s2["geschlossen"][0]["pnl"]) < .02, "Bargeld und Gewinnrechnung stimmen überein")
s3 = copy.deepcopy(st); lauf(s3, [], {}, MO + timedelta(minutes=5), Q(MO + timedelta(minutes=5), AAA=120.0))
ok(s3["geschlossen"][0]["anlass"] == "ziel" and s3["geschlossen"][0]["pnl"] > 0, "Ziel erreicht")
s4 = copy.deepcopy(st); t = MO + timedelta(minutes=60); lauf(s4, [], {}, t, Q(MO, AAA=80.0))
ok("AAA" in s4["pos"], "alter Kurs löst keinen Stopp aus (Feiertag, Handelsstopp)")
st = T.neu(MO); lauf(st, [M("AAA"), M("BBB")], {"meldungen": [E("AAA", betrag_eur=99999, stopp_pct=3), E("BBB", betrag_eur=99999, stopp_pct=20)]})
g = {s: p["n"] * p["ek"] for s, p in st["pos"].items()}
ok(abs(g["AAA"] - 3000) < 1 and 1190 < g["BBB"] < 1201, "Größe gedeckelt: höchstens 1 × Depot je Position, 8 % Risiko am Stopp")
st = T.neu(MO); lauf(st, [M("AAA")], {"meldungen": [E("AAA", stopp_pct=0)]})
ok(not st["pos"] and not st["entscheidungen"][0]["ok"], "ohne Stopp kein Trade, Ablehnung steht im Tagebuch")
st = T.neu(MO); lauf(st, [M("AAA")], {"meldungen": [E("ZZZ"), {"id": "m-AAA", "aktion": "alles rein"}, "quatsch"], "positionen": [{"aktie": ["x"], "aktion": "schliessen"}]})
ok(not st["pos"] and not st["gesehen"], "unbekannte Meldung und Aktion ignoriert")
st = T.neu(MO); r = lauf(st, [M("1813.T"), M("IMB.L"), M(None), M("BTC-USD")], {})
ok(r == [], "nur US- und Xetra-Aktien")
ok(lauf(T.neu(MO), [M("SAP.DE")], {}, MO.replace(hour=20), Q(MO.replace(hour=20), SAP_DE=200.)) == [], "Xetra zu: keine Runde")
st = T.neu(MO); lauf(st, [M(f"S{x}") for x in "ABCDE"], {"meldungen": [E(f"S{x}", "short", stopp_pct=5, betrag_eur=3000) for x in "ABCDE"]}, q=Q(**{f"S{x}": 10. for x in "ABCDE"}))
ok(len(st["pos"]) == 2 and abs(T.wert(st, Q(**{f"S{x}": 10. for x in "ABCDE"})) - 2989) < 1.5, "Shorts zusammen höchstens 1,5 × Depot, Depotwert stimmt")
st = T.neu(MO); namen = [f"L{x}" for x in "ABCDEFGHIJ"]; q = Q(**{n: 10. for n in namen})
lauf(st, [M(n) for n in namen], {"meldungen": [E(n, stopp_pct=5, betrag_eur=9999) for n in namen]}, q=q)
ok(T.brutto(st, q) <= 3 * 3000 and len(st["pos"]) <= 4, f"Hebel gedeckelt (Positionen {T.brutto(st, q):.0f} € bei {T.wert(st, q):.0f} € Depot)")
s5 = copy.deepcopy(st); t = MO + timedelta(days=1); T.durchgang(s5, {}, t, lambda s: Q(t, **{n: 10. for n in namen}), None)
ok(1 < s5["zinsen"] < 1.4, f"Zinsen auf Geliehenes ({s5['zinsen']} €)")
s6 = copy.deepcopy(st); t = MO + timedelta(minutes=5); T.durchgang(s6, {}, t, lambda s: Q(t, **{n: 7.2 for n in namen}), None)
ok(not s6["pos"] and s6["geschlossen"][0]["anlass"] == "zwang", "Zwangsverkauf, wenn das Eigenkapital fast weg ist")
ok(T.ende_tag(MO) == "2027-01-04", "5 Handelstage ab 28.12., Neujahr zählt nicht: Ende am 4.1.")
s7 = copy.deepcopy(st); t = datetime(2027, 1, 4, 21, 45, tzinfo=T.BERLIN); s7["tag"] = {"datum": "2027-01-04", "wert": 3000, "ki": 0}
r7 = lauf(s7, [M("AAA", z=t)], {}, t, Q(t, **{n: 10. for n in namen}))
ok(not s7["pos"] and s7["geschlossen"][0]["anlass"] == "ende" and not r7, "am letzten Tag alles verkauft, keine neuen Trades")
t = t.replace(hour=22, minute=6); T.durchgang(s7, {}, t, lambda s: Q(t), lambda p: {"lektionen": [], "fazit": "Ende"})
ok(s7.get("fertig") and s7["fazit"]["text"] == "Ende", "nach dem letzten Rückblick ist die Challenge abgeschlossen")
st = T.neu(MO); st["tag"] = {"datum": "2026-12-28", "wert": 4000, "ki": 0}; lauf(st, [M("AAA")], {"meldungen": [E("AAA")]})
ok(not st["pos"] and "Tagesbremse" in st["entscheidungen"][0]["hinweis"], "Tagesbremse ab −20 %")
st = T.neu(MO); lauf(st, [M("AAA")], {"meldungen": [E("AAA")]}); alt = st["pos"]["AAA"]["stopp"]
T.anwenden(st, {"positionen": [{"aktie": "AAA", "aktion": "anpassen", "stopp_pct": 19}]}, [], Q(), MO); a = st["pos"]["AAA"]["stopp"]
T.anwenden(st, {"positionen": [{"aktie": "AAA", "aktion": "anpassen", "stopp_pct": 3}]}, [], Q(), MO)
ok(a == alt and st["pos"]["AAA"]["stopp"] > alt, "Stopp lässt sich nur enger ziehen")
st = T.neu(MO); st["tag"] = {"datum": "2026-12-28", "wert": 3000, "ki": 10}
ok(lauf(st, [M("AAA")], {}) == [], "KI-Grenze: zwei Fragen bleiben für den Abend")
st = T.neu(MO); lauf(st, [M("AAA")], {"meldungen": [E("AAA", "lassen")]}); sp = MO + timedelta(days=1); lauf(st, [], {}, sp, Q(sp, AAA=130.))
ok(st["entscheidungen"][0]["folge"] == 30.0, "ausgelassene Meldung wird am nächsten Tag nachgemessen")
st = s2; ab = MO.replace(hour=22, minute=6)
def fr(p): return {"lektionen": [{"text": "Echt", "belege": ["T1", "T99"]}, {"text": "Ohne Beleg", "belege": ["T77"]}], "fazit": "x"}
T.durchgang(st, {"meldungen": []}, ab, lambda s: Q(ab), fr)
ok([(l["text"], l["belege"]) for l in st["lektionen"]] == [("Echt", ["T1"])], "Lektionen nur mit echten Belegen")
ok(not T.handelszeit("AAA", MO.replace(hour=15, minute=35)) and T.handelszeit("AAA", MO.replace(hour=15, minute=50)), "US-Werte erst 15 Minuten nach Eröffnung")
st = T.neu(MO)
def kaputt(p): raise ValueError("x")
T.durchgang(st, {"meldungen": [M("AAA")]}, MO, lambda s: Q(), kaputt)
ok(not st["gesehen"] and st["tag"]["ki"] == 1, "KI-Ausfall: Meldung kommt später wieder")
print("Fehler:", fehl); sys.exit(bool(fehl))
