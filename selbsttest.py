"""Nur bei einem Start von Hand oder über testmitteilung.txt: prüft Claude-Zugang, Kursfalke, Yahoo und schickt eine Test-Mitteilung. Handelt nicht und schreibt nichts."""
import sys
import trader as T
import melder

fehler = 0
for name, fn in (("Claude-Schlüssel", lambda: T.frage_claude('Antworte nur mit JSON: {"ok": true}')["ok"] is True),
                 ("Kursfalke-Nachrichten", lambda: len(T.kursfalke()["meldungen"]) > 0),
                 ("Yahoo-Minutenkurse", lambda: {"AAPL", "SAP.DE", "^GSPC", "EURUSD=X"} <= set(T.yahoo(["AAPL", "SAP.DE"]))),
                 ("Technische Analyse", lambda: {"AAPL", "SAP.DE"} <= set(T.technik_fuer({"AAPL", "SAP.DE"}, T.yahoo(["AAPL", "SAP.DE"]), T.datetime.now(T.timezone.utc)))),
                 ("Mitteilung aufs Handy", lambda: melder.senden("Test: Mitteilungen funktionieren", f"{melder.uhr(T.iso(T.datetime.now(T.timezone.utc)))} Uhr · Nur ein Test, kein Kauf. So kommt später jeder Kauf und Verkauf bei dir an.", "test"))):
    try:
        gut = bool(fn())
    except Exception as e:
        gut = False
        T.log(f"{name}: {type(e).__name__}")
    print(f"::notice::{name}: funktioniert" if gut else f"::error::{name}: funktioniert nicht", flush=True)
    fehler += not gut
sys.exit(bool(fehler))
