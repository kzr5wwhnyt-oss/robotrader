# Robotrader
Claude handelt mit Spielgeld: 3.000 € → 5.000 € in 5 Handelstagen (Start 28.12.2026, Ende 04.01.2027). Eigenes Projekt, getrennt von Kursfalke.
- Entscheidungen nur aus Kursfalkes öffentlicher `live.json`. Yahoo liefert Ausführungskurse, Bewertung und die Kennzahlen in `technik.py` (vom Nutzer am 28.12.2026 gewünscht; Zusatzwissen, nie alleiniger Auslöser). Kursfalke wird nie verändert.
- `trader.py`: Regeln, Ausführung, KI-Auftrag, Rückblick. `lauf.py`: Dauerlauf in GitHub Actions (`handel.yml`). `index.html`: die App.
- Das Depot liegt auf dem Zweig `depot` (`depot.json`), jede Entscheidung ist ein Commit. Nie von Hand ändern, nie zurücksetzen.
- Nur Daytrades. Nie im Nachhinein: Order erst per Commit veröffentlichen, dann zur ersten Minutenkerze danach ausführen (ausdrücklicher Wunsch des Nutzers). Kein Force-Push auf `depot`.
- Untergrenze (Vorgabe des Nutzers): Depot nie unter 1.500 €. `reserve`/`hoechstens` begrenzen Käufe, `NOTBREMSE` verkauft bei 1.650 € alles.
- Während der laufenden Woche keine Regeln lockern: das würde das Ergebnis verfälschen.
- `plan.json`: vorab veröffentlichter Tagesplan mit gesicherten Kursfalke-Meldungen, gilt nur am `datum`. Bestehende Ideen nie ändern; neue nur als öffentlicher Nachtrag vor ihrer Prüfzeit (am 28.12.2026 vom Nutzer für UUUU, MU, RCL erlaubt). Web-Recherche dafür hat der Nutzer erlaubt.
- Test: `python3 tests/test_trader.py` (ohne Netz und KI). Secrets: `CLAUDE_CODE_OAUTH_TOKEN`, `PUSH_ABO`.
- `melder.py`, `sw.js`: Mitteilungen aufs Handy. Ankündigung vor jedem Kauf; ohne zugestellte Mitteilung kein Kauf (ausdrückliche Vorgabe des Nutzers). Dazu Kauf, Verkauf, Stopp, Tagesbilanz. Beleg in `gemeldet`.
