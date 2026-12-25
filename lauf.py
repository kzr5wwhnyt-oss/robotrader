"""Dauerlauf in GitHub Actions: werktags von 8:55 bis 22:25 Uhr (Berlin) alle 5 Minuten ein Durchgang.
Das Depot liegt auf dem Zweig „depot“. Jede Entscheidung ist ein eigener Commit, die Historie bleibt nachprüfbar."""
import os, subprocess, sys, time
from datetime import datetime, timezone

import trader as T

DIR = os.environ.get("DEPOT_DIR", "depot")
PFAD, MAX = os.path.join(DIR, "depot.json"), 335 * 60


def git(*a):
    subprocess.run(["git", *a], cwd=DIR, check=True, capture_output=True, text=True)


def sichern(text):
    git("add", "depot.json")
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=DIR).returncode:
        git("commit", "-q", "-m", text)
    git("push", "-q", "origin", "HEAD:depot")


def main():
    los, fehler, gesichert = time.time(), 0, 0.0
    while time.time() - los < MAX:
        jetzt = datetime.now(timezone.utc)
        b = jetzt.astimezone(T.BERLIN)
        m = b.hour * 60 + b.minute
        if b.strftime("%Y-%m-%d") < T.START_AB:
            T.log(f"Die Challenge startet erst am {T.START_AB}")
            break
        if b.weekday() >= 5 or m >= 22 * 60 + 25 or m < 7 * 60:
            break
        if m >= 8 * 60 + 55:
            try:
                st = T.laden(PFAD, jetzt)
                if st.get("fertig"):
                    T.log("Challenge beendet")
                    break
                wichtig = T.durchgang(st, T.kursfalke(), jetzt)
                T.speichern(st, PFAD)
                if wichtig or time.time() - gesichert > 900:
                    sichern("Entscheidung" if wichtig else "Kurse")
                    gesichert = time.time()
                T.log(f"{b:%H:%M} Depot {st['wert']:.2f} €, {len(st['pos'])} Positionen, KI {st['tag']['ki']}/{T.KI_PRO_TAG}")
                fehler = 0
            except Exception as e:
                fehler += 1
                T.log(f"::warning::Durchgang {b:%H:%M}: {type(e).__name__} {str(e)[:160]}")
                if fehler >= 6:
                    sys.exit(1)
        time.sleep(300)
    if os.path.exists(PFAD):
        sichern("Stand")


main()
