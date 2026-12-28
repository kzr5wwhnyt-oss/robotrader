"""Technische Analyse aus echten Yahoo-Kursen. Tageswerte rechnen nur mit abgeschlossenen Tagen VOR heute, nie mit späteren Kursen.
Sie sind Zusatzwissen für die Entscheidung. Fehlen sie, wird ohne sie entschieden.
Geprüft am 28.12.2026 (66 US-Aktien, 2 Jahre, je Hälfte): Tagesschwankung sagt die Spanne des nächsten Tages gut voraus (Rangkorrelation 0,76),
RSI, 20-/50-Tage-Linie und Abstand zum Hoch die Richtung praktisch nicht (0,00 bis 0,03)."""
from datetime import datetime

_cache = {}


def tageskerzen(symbole, tag):
    """{symbol: [[Datum, Hoch, Tief, Schluss, Umsatz], …]}, je Aktie und Tag nur einmal geladen."""
    fehlt = sorted(s for s in set(symbole) if (s, tag) not in _cache)
    if fehlt:
        import yfinance as yf
        df = yf.download(fehlt, period="6mo", interval="1d", group_by="ticker", threads=True, progress=False, auto_adjust=False, timeout=20)
        for s in fehlt:
            try:
                d = df[s][["High", "Low", "Close", "Volume"]].dropna()
            except KeyError:
                continue
            if len(d):
                _cache[(s, tag)] = [[t.strftime("%Y-%m-%d"), *map(float, z)] for t, z in zip(d.index, d.itertuples(index=False))]
    return {s: _cache[(s, tag)] for s in set(symbole) if (s, tag) in _cache}


def rsi(c, n=14):
    if len(c) < 2 * n:
        return None
    d = [b - a for a, b in zip(c, c[1:])]
    auf, ab = sum(max(x, 0) for x in d[:n]) / n, sum(max(-x, 0) for x in d[:n]) / n
    for x in d[n:]:
        auf, ab = (auf * (n - 1) + max(x, 0)) / n, (ab * (n - 1) + max(-x, 0)) / n
    return round(100 * auf / (auf + ab)) if auf + ab else 50


def werte(tage, minuten, heute):
    """Kennzahlen für eine Aktie. tage: Tageskerzen, minuten: Minutenkerzen [Unixzeit, Eröffnung, Hoch, Tief, Schluss], heute: Börsentag."""
    T = [k for k in tage or [] if k[0] < heute]
    if len(T) < 6 or not minuten:
        return None
    c, kurs = [k[3] for k in T], minuten[-1][4]
    pct = lambda x: round((kurs / x - 1) * 100, 1)
    spannen = [max(h, vor) / min(t, vor) - 1 for (_, h, t, _, _), vor in zip(T[1:], c)][-14:]
    schwankung = sum(spannen) / len(spannen) * 100
    if not schwankung > 0:
        return None
    out = {"tagesschwankung_pct": round(schwankung, 1), "rsi_14": rsi(c), "gestern_schluss": round(c[-1], 4), "seit_gestern_pct": pct(c[-1])}
    for n in (20, 50):
        if len(c) >= n:
            out[f"abstand_{n}_tage_linie_pct"] = pct(sum(c[-n:]) / n)
    if len(T) >= 20:
        out["widerstand_20_tage_hoch"], out["unterstuetzung_20_tage_tief"] = round(max(k[1] for k in T[-20:]), 4), round(min(k[2] for k in T[-20:]), 4)
        mittel = sum(k[4] for k in T[-20:]) / 20
        out["umsatz_gestern_mal_normal"] = round(T[-1][4] / mittel, 1) if mittel else None
    hoch, tief = max(b[2] for b in minuten), min(b[3] for b in minuten)
    out.update(heute_hoch=round(hoch, 4), heute_tief=round(tief, 4), heute_schon_gelaufen_mal_normal=round((hoch / tief - 1) * 100 / schwankung, 1) if tief > 0 else None)
    if minuten[-1][0] - minuten[0][0] >= 30 * 60:
        erste = [b for b in minuten if b[0] < minuten[0][0] + 30 * 60]
        h, t = max(b[2] for b in erste), min(b[3] for b in erste)
        out["erste_30_minuten"] = "darüber" if kurs > h else "darunter" if kurs < t else "innerhalb"
    return out
