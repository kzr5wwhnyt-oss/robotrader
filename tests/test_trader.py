"""Aufruf: python3 tests/test_trader.py (ohne Netz, ohne KI)."""
import copy, os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import trader as T
T.log = lambda *a: None
echt_plan, T.plan = T.plan, lambda j: None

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
def lauf(st, ms, antwort, t=MO, q=None, tk=lambda s, tag: {}):
    rufe = []
    def frage(p): rufe.append(p); return antwort
    T.durchgang(st, {"meldungen": ms, "q": {}}, t, lambda s: q or Q(t), frage, tk)
    return rufe
def raus(st, t):
    for o in st["orders"]: o.update(raus=T.iso(t), commit="abc", gemeldet=T.iso(t))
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
ok(not z["pos"] and z["geschlossen"][0]["anlass"] == "boden", "Eigenkapital fast weg: alles wird sofort verkauft")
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
a = copy.deepcopy(st); t = MO.replace(hour=22, minute=8); T.ENDE = "2026-12-28"
T.durchgang(a, {}, t, lambda s: Q(t), lambda p: {"lektionen": [{"text": "Echt", "belege": ["T1", "T99"]}, {"text": "Ohne", "belege": ["T77"]}], "fazit": "x"})
ok([(l["text"], l["belege"]) for l in a["lektionen"]] == [("Echt", ["T1"])] and a.get("fertig"), "Lektionen nur mit echten Belegen, nach dem letzten Tag abgeschlossen"); T.ENDE = "2027-01-29"
ok(a["tagesfazit"] == {"2026-12-28": "x"}, "Tagesfazit wird je Tag aufgehoben")
DI = datetime(2026, 12, 29, 17, 0, tzinfo=T.BERLIN); x = T.neu(MO); x.update(zielgeld=5000.0, ende="2027-01-04", cash=2916.0, verlauf=[[T.iso(MO), 2916.0, 3000.0]], wert=2916.0)
r = lauf(x, [M("AAA", DI)], {"meldungen": []}, DI, Q(DI))
ok((x["zielgeld"], x["ende"], x["wert"], len(x["ziel_wechsel"])) == (4000.0, "2027-01-29", 2916.0, 1) and '"bisher_eur": -84.0' in r[0] and '"fehlt_noch_eur": 284' in r[0], "neues Ziel übernommen, Verlust zählt mit, Wechsel festgehalten")
lauf(x, [], {}, DI + 3 * MIN, Q(DI + 3 * MIN)); ok(len(x["ziel_wechsel"]) == 1, "Wechsel nur einmal")
w1, w2 = T.woche(x, DI), T.woche(x, datetime(2027, 1, 5, 12, tzinfo=T.BERLIN))
ok(w1["nr"] == 1 and w1["start"] == 3000 and w1["rest"] == ["2026-12-29", "2026-12-30", "2026-12-31"] and w2["nr"] == 2 and w2["start"] == 2916 and len(w2["rest"]) == 4, "Wochen: Neujahr frei, neue Woche startet beim neuen Depotwert")
ok(len(T.handelstage(MO, T.ENDE)) == 23 and T.woche(x, datetime(2027, 1, 29, 12, tzinfo=T.BERLIN))["nr"] == 5, "5 Wochen, 23 Handelstage")
ok(lauf(T.neu(MO), [M("SAP.DE", datetime(2027, 1, 18, 11, tzinfo=T.BERLIN))], {}, datetime(2027, 1, 18, 11, tzinfo=T.BERLIN), Q(datetime(2027, 1, 18, 11, tzinfo=T.BERLIN), SAP_DE=150.)) == [], "an US-Feiertagen keine neuen Trades")
st2 = T.neu(MO)
def kaputt(p): raise ValueError("x")
T.durchgang(st2, {"meldungen": [M("AAA")]}, MO, lambda s: Q(), kaputt, lambda s, tag: {})
ok(not st2["gesehen"] and st2["tag"]["ki"] == 1, "KI-Ausfall: Meldung kommt später wieder")
# Plan und Zeitfenster
T.plan = echt_plan; t = MO.replace(hour=15, minute=46); q = Q(t, AGLT=18., MP=42., IONQ=30., UUUU=7.3, MU=720., RCL=296.); x = T.neu(t); x["tag"] = {"datum": "2026-12-28", "ki": 0}
ok({m["s"] for m in T.kandidaten(x, {}, t)} == {"AGLT", "MP", "IONQ", "UUUU", "MU", "RCL"} and T.kandidaten(x, {}, t.replace(minute=44)) == [], "Plan-Ideen kommen ab 15:45 Uhr zur Prüfung")
r = lauf(x, [], {"meldungen": [{"id": m["id"], "aktion": "kaufen" if m["s"] in ("AGLT", "MP") else "lassen", "betrag_eur": 1800, "stopp_pct": 6, "ziel_pct": 12, "grund": "Plan"} for m in T.plan_meldungen(x, t)]}, t, q)
ok("dein_plan_fuer_heute" in r[0] and "17,86" in r[0] and [o["s"] for o in x["orders"]] == ["MP", "AGLT"] or [o["s"] for o in x["orders"]] == ["AGLT", "MP"], "Plan steht im Auftrag, Orders entstehen")
ok(T.kandidaten(x, {}, t + 5 * MIN) == [] and {m["s"] for m in T.kandidaten(x, {}, t.replace(hour=16, minute=31))} == {"IONQ", "UUUU", "MU", "RCL"}, "Offenes wird später noch einmal geprüft, Gekauftes nicht")
ok(T.plan(MO + timedelta(days=1)) is None and T.kandidaten(T.neu(t), {}, t + timedelta(days=1)) == [], "Plan gilt nur am Montag"); T.plan = lambda j: None
ok(T.seit(MO).strftime("%d.%m") == "24.12" and T.seit(datetime(2027, 1, 4, 16, tzinfo=T.BERLIN)).strftime("%d.%m") == "31.12", "Meldungen über Feiertage und Wochenende gehen nicht verloren")
ok(T.kandidaten(T.neu(MO), {"meldungen": [M("ANT")]}, MO) == [], "keine Anthropic-Aktien")
# ohne Mitteilung kein Kauf
x = T.neu(MO); lauf(x, [M("AAA")], {"meldungen": [E("AAA")]}); raus(x, MO); x["orders"][0].pop("gemeldet"); lauf(x, [], {}, MO + 5 * MIN); ok(not x["pos"] and len(x["orders"]) == 1, "ohne zugestellte Mitteilung wird nicht gekauft")
y = copy.deepcopy(x); y["orders"][0]["gemeldet"] = T.iso(MO + 5 * MIN); lauf(y, [], {}, MO + 8 * MIN); ok(y["pos"]["AAA"]["bar"] > (MO + 5 * MIN).timestamp(), "späte Mitteilung: gekauft wird erst danach")
t = MO + 40 * MIN; lauf(x, [], {}, t); ok(not x["pos"] and not x["orders"] and "Mitteilung" in x["entscheidungen"][-1]["grund"], "bleibt die Mitteilung aus, verfällt der Kauf")
# Mehrere Trades am Tag
x = T.neu(MO); t = MO
for i, s in enumerate(["AAA", "BBB", "AAA", "BBB", "AAA"]):  # kaufen, Ziel erreicht, nächste Idee
    lauf(x, [M(s, id=f"n{i}")], {"meldungen": [dict(E(s), id=f"n{i}")]}, t); raus(x, t + MIN / 2); lauf(x, [], {}, t + 2 * MIN)
    k = {"AAA": 100., "BBB": 50.}[s] * 1.08; q = Q(t + 6 * MIN); q[s][-3] = [q[s][-3][0]] + [k] * 4; lauf(x, [], {}, t + 6 * MIN, q); t += 21 * MIN
ok(len(x["geschlossen"]) == 5 and not x["pos"], "fünf Trades nacheinander am selben Tag möglich")
x = T.neu(MO); t = MO.replace(hour=11); x["tag"] = {"datum": "2026-12-28", "ki": 3}; r = lauf(x, [M("SAP.DE", t)], {}, t, Q(t, SAP_DE=150.)); y = T.neu(MO); y["tag"] = {"datum": "2026-12-28", "ki": 3}
z = T.neu(MO); z["tag"] = {"datum": "2026-12-28", "ki": 2}
ok(r == [] and len(lauf(z, [M("SAP.DE", t)], {}, t, Q(t, SAP_DE=150.))) == 1 and len(lauf(y, [M("AAA")], {})) == 1, "Vormittag höchstens 3 Runden, der Rest bleibt für die US-Börse")
# Technische Analyse
import technik as K
tk = [[(MO - timedelta(days=60 - i)).strftime("%Y-%m-%d"), 102., 98., 100., 1000.] for i in range(60)]
w = K.werte(tk, Q()["AAA"], "2026-12-28")
ok(w["tagesschwankung_pct"] == 4.1 and w["abstand_20_tage_linie_pct"] == 0 and w["rsi_14"] == 50 and w["widerstand_20_tage_hoch"] == 102 and w["erste_30_minuten"] == "innerhalb", "Kennzahlen stimmen")
ok(K.werte(tk + [["2026-12-28", 500., 1., 300., 9e9], ["2026-12-29", 900., 1., 800., 9e9]], Q()["AAA"], "2026-12-28") == w, "heutige und spätere Tageskerzen zählen nie mit")
ok(K.rsi([float(i) for i in range(1, 40)]) == 100 and K.rsi([float(i) for i in range(40, 1, -1)]) == 0 and K.werte(tk[:3], Q()["AAA"], "2026-12-28") is None and K.werte(tk, [], "2026-12-28") is None, "RSI-Grenzfälle, zu wenig Daten")
x = T.neu(MO); r = lauf(x, [M("AAA")], {"meldungen": [E("AAA")]}, tk=lambda s, tag: {"AAA": tk}); raus(x, MO + MIN / 2); lauf(x, [], {}, MO + 2 * MIN); p = copy.deepcopy(x["pos"]["AAA"])
lauf(x, [], {}, MO + 10 * MIN, Q(MO + 10 * MIN, bars={"AAA": {5: (90,) * 4}}))
ok('"tagesschwankung_pct": 4.1' in r[0] and p["technik"] == w == x["geschlossen"][0]["technik"], "Kennzahlen stehen im Auftrag und am Trade")
def netz_weg(s, tag): raise OSError("x")
x = T.neu(MO); lauf(x, [M("AAA")], {"meldungen": [E("AAA")]}, tk=netz_weg); ok(len(x["orders"]) == 1 and x["orders"][0]["technik"] is None, "fehlt die Technik, wird trotzdem entschieden")
# Über Nacht behalten
AB = MO.replace(hour=21, minute=10); TAG = timedelta(days=1); HALT = {"positionen": [{"aktie": "AAA", "aktion": "halten", "grund": "Wirkt nach."}]}
def abend(antwort=HALT, a="kaufen", betrag=2000, t=AB, **k):
    x = offen(a=a, betrag_eur=betrag); x.update(k); r = lauf(x, [], antwort, t); return x, r
x, r = abend(); ok(len(r) == 1 and '"jetzt_entscheiden_ob_ueber_nacht": ["AAA"]' in r[0] and x["pos"]["AAA"]["nacht"] == "2026-12-28", "kurz vor Schluss wird gefragt, behalten wird vermerkt")
ok(not lauf(x, [], HALT, AB + 3 * MIN), "nur eine Abendrunde je Aktie")
lauf(x, [], {}, AB.replace(minute=50)); lauf(x, [], {}, AB.replace(hour=22, minute=6)); ok(x["pos"] and not x["geschlossen"], "mit Entscheidung bleibt die Aktie über Nacht")
c0 = x["cash"]; frueh = (MO + TAG).replace(hour=9, minute=0); lauf(x, [], {}, frueh, Q(AB.replace(hour=21, minute=59)) | {k: v for k, v in Q(frueh).items() if k in ("EURUSD=X", "^GSPC")})
ok(x["pos"] and x["cash"] == c0 and x["tag"]["wert"] == x["wert"], "morgens vor der US-Börse passiert nichts")
auf = (MO + TAG).replace(hour=15, minute=33); y = copy.deepcopy(x); w0 = x["pos"]["AAA"]["weg"]; lauf(y, [], {}, auf, Q(auf, 3, AAA=104.0)); p = y["pos"]["AAA"]
ok(p["naechte"] == 1 and abs(c0 - y["cash"] - 2000 * .0002) < .011 and p["weg"][:len(w0)] == w0 and [k[0] for k in p["weg"]] == sorted(k[0] for k in p["weg"]), "nächster Tag: Haltekosten, Kursweg läuft lückenlos weiter")
z = copy.deepcopy(y); t = AB + TAG; z["runde"] = T.iso(t); r = lauf(z, [], {"positionen": []}, t, Q(t, AAA=104.0)); lauf(z, [], {}, t.replace(minute=47), Q(t.replace(minute=47), AAA=104.0)); g = z["geschlossen"][0]
ok(len(r) == 1 and g["anlass"] == "tagesende" and g["naechte"] == 1 and abs(z["cash"] - 3000 - g["pnl"]) < .03 and [k[0] for k in g["weg"]] == sorted(k[0] for k in g["weg"]), "zweiter Abend ohne neue Entscheidung: verkauft, Rechnung stimmt")
y = copy.deepcopy(x); lauf(y, [], {}, auf, Q(auf, 3, AAA=80.0)); g = y["geschlossen"][0]; ok(g["anlass"] == "stopp" and g["kurs_zu"] == 80 and abs(y["cash"] - 3000 - g["pnl"]) < .03, "Kurssprung über Nacht: es zählt der echte, schlechtere Kurs")
y, r = abend({"positionen": []}); lauf(y, [], {}, AB.replace(minute=47)); ok(len(r) == 1 and y["geschlossen"][0]["anlass"] == "tagesende", "ohne Entscheidung wird verkauft")
y = offen(betrag_eur=2000); y["runde"] = T.iso(AB); T.durchgang(y, {"meldungen": [], "q": {}}, AB, lambda s: Q(AB), lambda p: 1 / 0, lambda s, tag: {}); lauf(y, [], {}, AB.replace(minute=47)); ok(not y["pos"], "Claude fällt aus: es wird verkauft")
y, r = abend(betrag=6000); ok("nacht" not in y["pos"]["AAA"] and "Einfache" in y["entscheidungen"][-1]["hinweis"], "mit Hebel nicht über Nacht")
y, r = abend(a="short", betrag=2900, cash=0); y = offen(a="short", betrag_eur=2300); y["cash"] -= 500; lauf(y, [], HALT, AB); ok("nacht" not in y["pos"]["AAA"] and "Untergrenze" in y["entscheidungen"][-1]["hinweis"], "Kurssprung könnte 1.500 € gefährden: nicht über Nacht")
y, r = abend(t=MO + 62 * MIN); ok("nacht" not in y["pos"]["AAA"], "nachmittags gilt die Entscheidung noch nicht")
y = offen(betrag_eur=2000); y["ende"] = "2026-12-28"; T.ziel_angleichen, zi = lambda *a: None, T.ziel_angleichen; r = lauf(y, [], HALT, AB); lauf(y, [], {}, AB.replace(minute=47)); T.ziel_angleichen = zi; ok(not y["pos"], "am letzten Tag bleibt nichts liegen")
y = offen(betrag_eur=2000); y["tag"]["ki"] = 10; r = lauf(y, [M("BBB")], HALT, AB); ok(len(r) == 1 and y["tag"]["ki"] == 11, "für den Abend bleibt immer eine Runde übrig")
FR = datetime(2026, 12, 31, 17, 0, tzinfo=T.BERLIN); y = copy.deepcopy(x); y["pos"]["AAA"].update(tag="2026-12-31", nacht="2026-12-31"); fe = datetime(2027, 1, 1, 22, 10, tzinfo=T.BERLIN); q = Q(FR.replace(hour=21, minute=59)); r = lauf(y, [], {}, fe, q)
ok(y["pos"] and not r, "Feiertag: Aktie bleibt liegen, kein Verkauf zu alten Kursen"); mo = datetime(2027, 1, 4, 15, 33, tzinfo=T.BERLIN); lauf(y, [], {}, mo, Q(mo, 3)); ok(y["pos"]["AAA"]["naechte"] == 4, "Wochenende: vier Nächte gezählt")
tief = 9e9
for i in range(3000):  # behaltene Positionen springen alle zugleich um das angenommene Maß gegen mich
    random_ = __import__("random"); random_.seed(i); y = T.neu(MO); y["cash"] = random_.uniform(1700, 4000); q = Q(AB); g0 = 0
    for s in ("AAA", "BBB"):
        v = random_.choice([1, -1]); k = T.letzter(s, q) / 1.25; n = random_.uniform(150, 3000) / k * v; y["cash"] -= n * k
        y["pos"][s] = {"n": n, "ek": k, "bar": q[s][0][0], "seite": "long" if v > 0 else "short", "name": s, "typ": "deal", "titel": "", "url": None, "id": s, "kurs": k, "stopp": 1}
    T.anwenden(y, {"positionen": [{"aktie": s, "aktion": "halten", "grund": ""} for s in ("AAA", "BBB")]}, [], q, AB)
    w = T.wert(y, q) - sum(abs(p["n"]) * p["ek"] * T.NACHT_SPRUNG[p["seite"]] for p in y["pos"].values() if p.get("nacht")); 
    if any(p.get("nacht") for p in y["pos"].values()): tief = min(tief, w)
ok(1500 <= tief < 1600, f"3.000 Nächte mit Kurssprung gegen alle Positionen: tiefster Stand {tief:.0f} €")
# Untergrenze 1.500 €
def arm(c, **k): x = T.neu(MO); x["cash"] = float(c); x.update(k); return x
x = arm(1640); lauf(x, [M("AAA")], {"meldungen": [E("AAA")]}); ok(not x["orders"] and "Untergrenze" in x["entscheidungen"][0]["hinweis"], "unter 1.650 € kein neuer Kauf")
x = arm(1800); lauf(x, [M("AAA")], {"meldungen": [E("AAA")]}); b_ = x["orders"][0]["betrag"]; ok(1800 - b_ * (.08 + .004) - 2 >= 1499.9 and b_ > 3000 * .99 or 1800 - b_ * .084 - 2 >= 1499.9, "bei 1.800 € bleibt auch der doppelte Verlust über 1.500 €")
raus(x, MO); x["cash"] = 1600.0; t = MO + 2 * MIN; lauf(x, [], {}, t); ok(not x["pos"] and x["entscheidungen"][-1]["aktion"] == "verfallen", "vor dem Kauf wird noch einmal geprüft")
x = arm(1900); lauf(x, [M("AAA")], {"meldungen": [E("AAA", stopp_pct=10, betrag_eur=1500)]}); raus(x, MO); lauf(x, [], {}, MO + 2 * MIN); x["cash"] -= 125; vorher = len(x["pos"])
t = MO + 4 * MIN; lauf(x, [], {}, t, Q(t, bars={"AAA": {3: (91.5,) * 4, 4: (91.5,) * 4}})); ok(vorher == 1 and not x["pos"] and x["geschlossen"][0]["anlass"] == "boden" and x["cash"] >= 1500, "Notbremse verkauft alles rechtzeitig")
import random
tiefst = 9e9; trades = 0
for woche in range(400):  # Pechsträhne: jeder Trade läuft in den Stopp, jeder dritte springt bis zum Doppelten darüber hinaus
    random.seed(woche); x = T.neu(MO)
    for k in range(40):
        x["tag"] = {"datum": "2026-12-28", "ki": 0}; x["orders"] = []; q0 = Q(MO, AAA=100., BBB=50., CCC=20., DDD=10.); n0 = len(x["geschlossen"]); hebel = []
        for s in ("AAA", "BBB", "CCC", "DDD"): T.order_pruefen(x, {"aktion": random.choice(["kaufen", "short"]), "betrag_eur": 99999, "stopp_pct": random.uniform(1, 15), "ziel_pct": 9}, M(s), q0, MO)
        raus(x, MO - MIN); T.ausfuehren(x, q0, MO)
        if not x["pos"]: break
        q1 = copy.deepcopy(q0); neu_t = int((MO + MIN).timestamp())
        for s, p in x["pos"].items():
            f = 2.0 if random.random() < .33 else random.uniform(1, 1.3); v = 1 if p["n"] > 0 else -1; preis = p["kurs"] * (1 - v * f * p["stopp_pct"] / 100); q1[s].append([neu_t] + [preis] * 4)
        for s in ("EURUSD=X", "^GSPC"): q1[s].append([neu_t] + q1[s][-1][1:])
        T.waechter(x, q1, MO + 3 * MIN); trades += len(x["geschlossen"]) - n0; tiefst = min(tiefst, T.wert(x, q1))
ok(tiefst >= 1500 and trades > 300, f"400 Pechwochen mit {trades} Verlusttrades: tiefster Stand {tiefst:.0f} €")
import json, tempfile
f = os.path.join(tempfile.mkdtemp(), "depot.json"); open(f, "w").write('{"wartet": true}')
ok(T.laden(f, MO)["cash"] == 3000, "Wartedatei wird am Montag zum frischen Depot")
T.speichern(st, f); ok(T.laden(f, MO) == json.loads(json.dumps(st)), "laufendes Depot wird unverändert weitergeführt")
print("Fehler:", fehl); sys.exit(bool(fehl))
