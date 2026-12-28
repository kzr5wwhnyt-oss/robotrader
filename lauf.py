"""Dauerlauf in GitHub Actions, werktags bis 22:25 Uhr (Berlin): jede Minute bei offenen Trades oder Orders, sonst alle 3 Minuten.
Das Depot liegt auf dem Zweig „depot“. Jede Order wird zuerst als eigener Commit veröffentlicht und erst danach ausgeführt.
Es gibt keinen Force-Push: Was einmal in der Historie steht, bleibt dort stehen."""
import json, os, subprocess, sys, time
from datetime import datetime, timezone

import requests

import trader as T
import melder

DIR = os.environ.get("DEPOT_DIR", "depot")
PFAD, MAX = os.path.join(DIR, "depot.json"), 335 * 60


def git(*a):
    return subprocess.run(["git", *a], cwd=DIR, check=True, capture_output=True, text=True).stdout.strip()


def sichern(text):
    git("add", "depot.json")
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=DIR).returncode:
        git("commit", "-q", "-m", text)
    git("push", "-q", "origin", "HEAD:depot")
    return git("rev-parse", "HEAD")


def veroeffentlichen(st, wichtig):
    """Schiebt den Stand hoch. Erst nach erfolgreichem Push bekommen neue Orders ihren Zeitstempel und dürfen ausgeführt werden."""
    T.speichern(st, PFAD)
    neu = [o for o in st["orders"] if not o["raus"]]
    text = "Angekündigt: " + ", ".join(f"{'Verkauf' if o['art'] == 'zu' else o['seite']} {o['s']}" for o in neu) if neu else "Trades" if wichtig else "Kurse"
    sha = sichern(text)
    if neu:
        jetzt = T.iso(datetime.now(timezone.utc))
        for o in neu:
            o["raus"], o["commit"] = jetzt, sha
        T.speichern(st, PFAD)
        sichern("Beleg zur Ankündigung")


def plan_holen():
    """Ein vorab veröffentlichter Plan gilt auch, wenn er nach dem Start dieses Laufs dazukam."""
    try:
        r = requests.get("https://raw.githubusercontent.com/kzr5wwhnyt-oss/robotrader/main/plan.json", headers={"User-Agent": "robotrader"}, timeout=15)
        p = r.json()
        if r.ok and p["datum"] and all(isinstance(p[k], list) for k in ("ideen", "meldungen", "regeln")):
            with open("plan.json", "w", encoding="utf-8") as f:
                json.dump(p, f, ensure_ascii=False)
    except Exception as e:
        T.log(f"Plan nicht aktualisiert: {type(e).__name__}")


def main():
    los, fehler, gesichert = time.time(), 0, 0.0
    while time.time() - los < MAX:
        jetzt, warten = datetime.now(timezone.utc), 180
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
                offen = [o for o in st["orders"] if not o["raus"]]  # nach einem Absturz zuerst veröffentlichen
                if offen:
                    veroeffentlichen(st, True)
                plan_holen()
                wichtig = T.durchgang(st, T.kursfalke(), jetzt)
                aktiv = bool(st["pos"] or st["orders"])
                if wichtig or st["orders"] or time.time() - gesichert > (300 if aktiv else 900):
                    veroeffentlichen(st, wichtig)
                    gesichert = time.time()
                else:
                    T.speichern(st, PFAD)
                try:  # erst öffentlich, dann aufs Handy; der Kauf folgt frühestens im nächsten Durchgang
                    melder.melden(st)
                    T.speichern(st, PFAD)
                except Exception as e:
                    T.log(f"::warning::Mitteilungen: {type(e).__name__}")
                warten = 60 if aktiv else 180
                T.log(f"{b:%H:%M} Depot {st['wert']:.2f} €, {len(st['pos'])} Positionen, {len(st['orders'])} Orders, KI {st['tag']['ki']}/{T.KI_PRO_TAG}")
                fehler = 0
            except Exception as e:
                fehler += 1
                T.log(f"::warning::Durchgang {b:%H:%M}: {type(e).__name__} {str(e)[:160]}")
                if fehler >= 10:
                    sys.exit(1)
        time.sleep(warten)
    if os.path.exists(PFAD):
        sichern("Stand")


main()
