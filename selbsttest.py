"""Nur bei einem Start von Hand: prüft Claude-Zugang, Kursfalke und Yahoo. Handelt nicht und schreibt nichts."""
import sys
import trader as T

fehler = 0
for name, fn in (("Claude-Schlüssel", lambda: T.frage_claude('Antworte nur mit JSON: {"ok": true}')["ok"] is True),
                 ("Kursfalke-Nachrichten", lambda: len(T.kursfalke()["meldungen"]) > 0),
                 ("Yahoo-Minutenkurse", lambda: {"AAPL", "SAP.DE", "^GSPC", "EURUSD=X"} <= set(T.yahoo(["AAPL", "SAP.DE"])))):
    try:
        gut = bool(fn())
    except Exception as e:
        gut = False
        T.log(f"{name}: {type(e).__name__}")
    print(f"::notice::{name}: funktioniert" if gut else f"::error::{name}: funktioniert nicht", flush=True)
    fehler += not gut
sys.exit(bool(fehler))
