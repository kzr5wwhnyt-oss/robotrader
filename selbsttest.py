"""Nur bei einem Start von Hand: prüft Claude-Zugang, Kursfalke, Yahoo und schickt eine Test-Mitteilung. Handelt nicht und schreibt nichts."""
import sys
import trader as T
import melder

fehler = 0
for name, fn in (("Claude-Schlüssel", lambda: T.frage_claude('Antworte nur mit JSON: {"ok": true}')["ok"] is True),
                 ("Kursfalke-Nachrichten", lambda: len(T.kursfalke()["meldungen"]) > 0),
                 ("Yahoo-Minutenkurse", lambda: {"AAPL", "SAP.DE", "^GSPC", "EURUSD=X"} <= set(T.yahoo(["AAPL", "SAP.DE"]))),
                 ("Technische Analyse", lambda: {"AAPL", "SAP.DE"} <= set(T.technik_fuer({"AAPL", "SAP.DE"}, T.yahoo(["AAPL", "SAP.DE"]), T.datetime.now(T.timezone.utc)))),
                 ("Mitteilung aufs Handy", lambda: melder.senden("Mitteilungen funktionieren", "Ab jetzt sage ich dir vor jedem Kauf, was ich kaufe und für wie viel.", "test"))):
    try:
        gut = bool(fn())
    except Exception as e:
        gut = False
        T.log(f"{name}: {type(e).__name__}")
    print(f"::notice::{name}: funktioniert" if gut else f"::error::{name}: funktioniert nicht", flush=True)
    fehler += not gut
sys.exit(bool(fehler))
