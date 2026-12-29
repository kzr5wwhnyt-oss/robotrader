# Robotrader
Claude handelt mit Spielgeld: seit 28.12.2026 mit 3.000 €. Ziel (vom Nutzer am 29.12. geändert): 5 Wochen lang je +200 €, also 4.000 € bis 29.01.2027. Vorher galt 5.000 € in 5 Handelstagen. Verluste zählen mit, nie zurücksetzen. Eigenes Projekt, getrennt von Kursfalke.
- Entscheidungen nur aus Kursfalkes öffentlicher `live.json`. Yahoo liefert Ausführungskurse, Bewertung und die Kennzahlen in `technik.py` (vom Nutzer am 28.12.2026 gewünscht; Zusatzwissen, nie alleiniger Auslöser). Kursfalke wird nie verändert.
- `trader.py`: Regeln, Ausführung, KI-Auftrag, Rückblick. `lauf.py`: Dauerlauf in GitHub Actions (`handel.yml`). `index.html`: die App.
- Das Depot liegt auf dem Zweig `depot` (`depot.json`), jede Entscheidung ist ein Commit. Nie von Hand ändern, nie zurücksetzen.
- Normalfall Daytrade. Seit 29.12.2026 vom Nutzer erlaubt: länger behalten, wenn es schlauer ist. Aktion `halten` nur in der Abendrunde (40 bis 15 Min. vor Zwangsschluss), gilt je eine Nacht, sonst Verkauf; zusammen ≤ 1 × Depot, `nacht_pruefen` schützt die 1.500 €. Aktiensplits über Nacht erkennt der Code nicht.
- Nie im Nachhinein: Order erst per Commit veröffentlichen, dann zur ersten Minutenkerze danach ausführen (ausdrücklicher Wunsch des Nutzers). Kein Force-Push auf `depot`.
- Untergrenze (Vorgabe des Nutzers): Depot nie unter 1.500 €. `reserve`/`hoechstens` begrenzen Käufe, `NOTBREMSE` verkauft bei 1.650 € alles.
- Während der Challenge keine Regeln lockern: das würde das Ergebnis verfälschen.
- `plan.json`: vorab veröffentlichter Tagesplan mit gesicherten Kursfalke-Meldungen, gilt nur am `datum`. Bestehende Ideen nie ändern; neue nur als öffentlicher Nachtrag vor ihrer Prüfzeit (am 28.12.2026 vom Nutzer für UUUU, MU, RCL erlaubt). Web-Recherche dafür hat der Nutzer erlaubt.
- Test: `python3 tests/test_trader.py` (ohne Netz und KI). Secrets: `CLAUDE_CODE_OAUTH_TOKEN`, `PUSH_ABO`.
- `melder.py`, `sw.js`: Mitteilungen aufs Handy. Ankündigung vor jedem Kauf; ohne zugestellte Mitteilung kein Kauf (ausdrückliche Vorgabe des Nutzers). Dazu Kauf, Verkauf, Stopp, Tagesbilanz. Beleg in `gemeldet`.
