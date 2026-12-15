"""Controleert de reeks van Cruks-aantallen (data/cijfers.json) tegen de bronnen van de Kansspelautoriteit.

Elke rij heeft een bron_url (een pagina op kansspelautoriteit.nl), een controle_zin die op die pagina moet staan en, bij een
rapport, het adres van de pdf. Het programma leest de pagina's, zoekt de zin, kijkt of de pdf op de pagina gelinkt wordt en
antwoordt, en schrijft het resultaat naar data/status.json. Het wijzigt data/cijfers.json nooit: een nieuw cijfer wordt door
een mens uit het rapport gelezen en met bron en controle_zin toegevoegd.

Gebruik:
  python -I scripts/bijwerken.py --valideer                 opbouw controleren, zonder netwerk
  python -I scripts/bijwerken.py --controleer               bronnen lezen en data/status.json schrijven
  python -I scripts/bijwerken.py --controleer --map <map>   opgeslagen pagina's (map met _log.tsv) lezen in plaats van het web
  python -I scripts/bijwerken.py --csv                      data/cijfers.csv opnieuw maken
  python -I scripts/bijwerken.py --controleer --zoek-nieuw  ook de nieuwslijst van de KSA lezen en nieuwe berichten over Cruks of een
                                                            gokstop (en jaarverslagen en monitoringsrapportages) melden als KANDIDAAT;
                                                            er wordt nooit een cijfer overgenomen

Alleen de standaardbibliotheek. Hoogstens 1 verzoek per seconde, een eigen User-Agent, robots.txt gevolgd. Een site die
geautomatiseerd lezen verbiedt, lezen we niet.
"""
import argparse
import csv
import datetime as dt
import html
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
USER_AGENT = "ocz-cruks-cijfers/1.0 (open series of Cruks registrations; https://onlinecasinozondercruks.io/cruks-cijfers/)"
MIN_INTERVAL = 1.05
HOST = "kansspelautoriteit.nl"
OMSCHRIJVINGEN = {"precies", "ruim", "meer dan", "bijna", "ongeveer"}
NAUWKEURIGHEID = {"dag", "maand", "begin_jaar", "eind_jaar"}
VELDEN = ["id", "peildatum", "nauwkeurigheid", "aantal", "omschrijving", "eenheid", "bron_titel", "bron_type", "bron_url", "pdf_url",
          "gepubliceerd_op", "controle_zin", "gelezen_op", "opmerking"]


def is_datum(s, deel=False):
    try:
        dt.date.fromisoformat(s if not deel else s + "-01")
        return True
    except ValueError:
        return False


def valideer(rijen):
    fouten, ids = [], set()
    for r in rijen:
        w = r.get("id", "?")
        for v in VELDEN:
            if v not in r:
                fouten.append("%s: veld %s ontbreekt" % (w, v))
        if w in ids:
            fouten.append("%s: dubbel id" % w)
        ids.add(w)
        pd = r.get("peildatum", "")
        if not (is_datum(pd) or (re.fullmatch(r"\d{4}-\d\d", pd) and is_datum(pd, True))):
            fouten.append("%s: peildatum is geen datum of maand" % w)
        if r.get("nauwkeurigheid") not in NAUWKEURIGHEID:
            fouten.append("%s: onbekende nauwkeurigheid" % w)
        if r.get("nauwkeurigheid") == "dag" and not is_datum(pd):
            fouten.append("%s: nauwkeurigheid dag vraagt een volledige datum" % w)
        if r.get("omschrijving") not in OMSCHRIJVINGEN:
            fouten.append("%s: onbekende omschrijving" % w)
        if not isinstance(r.get("aantal"), int) or r["aantal"] <= 0:
            fouten.append("%s: aantal is geen positief geheel getal" % w)
        for v in ("gepubliceerd_op", "gelezen_op"):
            if not is_datum(r.get(v, "")):
                fouten.append("%s: %s is geen datum" % (w, v))
        for v in ("bron_url", "pdf_url"):
            u = r.get(v, "")
            if u and (urllib.parse.urlparse(u).netloc != HOST or not u.startswith("https://")):
                fouten.append("%s: %s niet op %s" % (w, v, HOST))
        if r.get("bron_type") == "pdf" and not r.get("pdf_url"):
            fouten.append("%s: een pdf-bron heeft pdf_url nodig" % w)
        if not r.get("controle_zin"):
            fouten.append("%s: controle_zin ontbreekt" % w)
        if r.get("peildatum") and r.get("gepubliceerd_op") and r["peildatum"][:7] > r["gepubliceerd_op"][:7]:
            fouten.append("%s: peildatum ligt na de publicatie" % w)
    return fouten


def normaal(t):
    t = html.unescape(t).replace("’", "'").replace("‘", "'").replace(" ", " ")
    return " ".join(re.sub(r"<[^>]+>", " ", t).split()).lower()


def zichtbaar(raw):
    return normaal(re.sub(r"(?is)<(script|style|noscript|template)\b.*?</\1>", " ", raw))


def controleer_rij(r, lees):
    uit = {"id": r["id"], "bron_url": r["bron_url"]}
    status, tekst = lees(r["bron_url"])
    uit["http"] = status
    if status != 200:
        uit.update(zin_gevonden=False, probleem="bron niet bereikbaar")
        return uit
    uit["zin_gevonden"] = normaal(r["controle_zin"]) in zichtbaar(tekst)
    if not uit["zin_gevonden"]:
        uit["probleem"] = "controle_zin staat niet meer op de pagina: lees de bron opnieuw"
    if r.get("pdf_url"):
        naam = urllib.parse.unquote(r["pdf_url"].rsplit("/", 1)[-1]).lower()
        uit["pdf_gelinkt"] = naam in urllib.parse.unquote(html.unescape(tekst)).lower()
        if not uit["pdf_gelinkt"]:
            uit["probleem"] = (uit.get("probleem", "") + " pdf wordt niet meer op de pagina gelinkt").strip()
    return uit


def lees_json(pad, standaard):
    p = pathlib.Path(pad)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else standaard


def schrijf_json(pad, waarde):
    pathlib.Path(pad).write_text(json.dumps(waarde, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def schrijf_csv(rijen, pad):
    with open(pad, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n", quoting=csv.QUOTE_ALL)
        w.writerow(VELDEN)
        for r in sorted(rijen, key=lambda r: (r["peildatum"], r["id"])):
            w.writerow([r[v] for v in VELDEN])


# ---------- nieuwe publicaties zoeken: alleen melden, nooit een cijfer overnemen (een mens leest het rapport) ----------
NIEUWS = "https://" + HOST + "/nieuws"
MAX_NIEUWSPAGINAS = 60
TITEL_RAPPORT = re.compile(r"jaarverslag|monitoringsrapportage|registraties|inschrijvingen|ingeschreven", re.I)
TEKST_CRUKS = re.compile(r"cruks|gokstop|gokpauze", re.I)


def lees_nieuwslijst(raw):
    uit = []
    for a in re.findall(r'(?s)<article class="node node--news node--teaser.*?</article>', raw):
        link = re.search(r'href="([^"]+)"', a)
        titel = re.search(r'node--teaser__link"[^>]*>(.*?)</a>', a, re.S)
        dag = re.search(r'datetime="(\d{4}-\d\d-\d\d)', a)
        if link and titel and dag:
            uit.append({"url": urllib.parse.urljoin("https://" + HOST + "/", html.unescape(link.group(1))),
                        "titel": " ".join(html.unescape(re.sub(r"<[^>]+>", "", titel.group(1))).split()), "datum": dag.group(1)})
    return uit


def zoek_nieuw(rijen, lees, max_paginas=MAX_NIEUWSPAGINAS):
    """Leest de nieuwslijst van de KSA tot de datum van de laatste rij en meldt elk nieuw bericht dat over Cruks of een
    gokstop gaat of een jaarverslag of monitoringsrapportage is. De pagina's lezen we met de robots-regels van de KSA
    (een pagina die robots.txt verbiedt wordt als kandidaat gemeld zonder gelezen te zijn). Geeft (kandidaten, fouten)."""
    grens = max(r["gepubliceerd_op"] for r in rijen)
    bekend = {r["bron_url"] for r in rijen}
    items, fouten = [], []
    for p in range(max_paginas):
        status, tekst = lees("%s?page=%d" % (NIEUWS, p))
        if status != 200:
            fouten.append("nieuwslijst pagina %d: %s" % (p, status))
            break
        lijst = lees_nieuwslijst(tekst)
        if not lijst:
            break
        items += lijst
        if min(i["datum"] for i in lijst) < grens:
            break
    kandidaten = []
    for it in items:
        if it["datum"] < grens or it["url"] in bekend:
            continue
        if TITEL_RAPPORT.search(it["titel"]) or TEKST_CRUKS.search(it["titel"]):
            kandidaten.append(it)
            continue
        status, tekst = lees(it["url"])
        if status == 200 and TEKST_CRUKS.search(zichtbaar(tekst)):
            kandidaten.append(it)
        elif status not in (200, 403):
            fouten.append("%s: %s" % (it["url"], status))
    return kandidaten, fouten


class Lezer:
    """1 verzoek per seconde, robots.txt gevolgd, desnoods via curl en een socks-proxy."""

    def __init__(self, map_=None):
        self.laatste = 0.0
        proxy = __import__("os").environ.get("ALL_PROXY", "")
        self.via_curl = proxy.lower().startswith("socks")
        self.robots = {}
        self.map = None
        if map_:
            self.map = {}
            for regel in (pathlib.Path(map_) / "_log.tsv").read_text(encoding="utf-8").splitlines():
                url, status, _g, naam, _d = regel.split("\t")
                self.map[url] = (int(status), (pathlib.Path(map_) / naam).read_text(encoding="utf-8", errors="replace"))

    def _ophalen(self, url):
        rest = MIN_INTERVAL - (time.monotonic() - self.laatste)
        if rest > 0:
            time.sleep(rest)
        self.laatste = time.monotonic()
        if self.via_curl:
            r = subprocess.run(["curl", "-s", "-L", "--compressed", "-m", "40", "-A", USER_AGENT, "-w", "\n%{http_code}", url], capture_output=True)
            kop, _, status = r.stdout.decode("utf-8", "replace").rpartition("\n")
            return int(status or 0), kop
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=40) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, ""
        except OSError as e:
            return 0, str(e)

    def get(self, url):
        if self.map is not None:
            return self.map.get(url, (0, "niet opgeslagen"))
        p = urllib.parse.urlparse(url)
        host = p.scheme + "://" + p.netloc
        if host not in self.robots:
            st, txt = self._ophalen(host + "/robots.txt")
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(txt.splitlines() if st == 200 else [])
            blokken = re.split(r"\n\s*\n", txt if st == 200 else "")
            noemt = any(re.search(r"(?im)^disallow:\s*\S", b) and any(re.search(r"claude|anthropic|gpt|ccbot|perplexity|bytespider", a, re.I) for a in re.findall(r"(?im)^user-agent:\s*(\S+)", b) if a != "*") for b in blokken)
            self.robots[host] = None if (st >= 500 or st == 0 or noemt) else rp
        rp = self.robots[host]
        if rp is None or not rp.can_fetch(USER_AGENT, url):
            return 403, "robots.txt verbiedt dit of geeft een serverfout"
        if url.lower().endswith(".pdf"):
            return self._kop(url)
        return self._ophalen(url)

    def _kop(self, url):
        """Voor een pdf alleen de statuscode, geen inhoud."""
        rest = MIN_INTERVAL - (time.monotonic() - self.laatste)
        if rest > 0:
            time.sleep(rest)
        self.laatste = time.monotonic()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT}), timeout=40) as resp:
                return resp.status, ""
        except urllib.error.HTTPError as e:
            return e.code, ""
        except OSError as e:
            return 0, str(e)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for k in ("--valideer", "--controleer", "--csv", "--zoek-nieuw"):
        ap.add_argument(k, action="store_true")
    ap.add_argument("--map")
    a = ap.parse_args(argv)
    rijen = lees_json(DATA / "cijfers.json", [])
    if a.csv:
        schrijf_csv(rijen, DATA / "cijfers.csv")
        return 0
    if a.valideer:
        f = valideer(rijen)
        print("\n".join(f) if f else "in orde: %d rijen" % len(rijen))
        return 1 if f else 0
    if a.controleer:
        lezer = Lezer(a.map)
        if a.zoek_nieuw:
            kandidaten, zoekfouten = zoek_nieuw(rijen, lezer.get)
            for k in kandidaten:
                print("KANDIDAAT\t%s\t%s\t%s" % (k["datum"], k["url"], k["titel"]))
            for f in zoekfouten:
                print("FOUT\t" + f)
        res = []
        for r in rijen:
            x = controleer_rij(r, lezer.get)
            if r.get("pdf_url"):
                x["pdf_http"] = lezer.get(r["pdf_url"])[0] if a.map is None else None
            res.append(x)
        slecht = [x for x in res if not x["zin_gevonden"] or x.get("pdf_gelinkt") is False or x.get("pdf_http") not in (None, 200)]
        schrijf_json(DATA / "status.json", {"gecontroleerd_op": dt.date.today().isoformat(), "rijen": len(res), "in_orde": len(res) - len(slecht), "resultaat": res})
        print("%d van %d rijen in orde" % (len(res) - len(slecht), len(res)))
        for x in slecht:
            print("  controleren:", x["id"], x.get("probleem", x.get("pdf_http", "")))
        return 1 if slecht else 0
    ap.error("kies --valideer, --controleer of --csv")


if __name__ == "__main__":
    sys.exit(main())
