"""Tests voor het melden van nieuwe KSA-berichten (--zoek-nieuw), zonder netwerk. Er wordt nooit een cijfer overgenomen."""
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("bijwerken", ROOT / "scripts" / "bijwerken.py")
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)
RIJEN = json.loads((ROOT / "data" / "cijfers.json").read_text(encoding="utf-8"))


def artikel(slug, titel, dag):
    return ('<article class="node node--news node--teaser"><a href="/%s" class="x node--teaser__link">%s</a><time datetime="%sT09:00:00Z"></time></article>'
            % (slug, titel, dag))


def lezer(pagina, berichten, geblokkeerd=()):
    gevraagd = []

    def lees(url):
        gevraagd.append(url)
        if "/nieuws?page=" in url:
            return (200, pagina if url.endswith("=0") else "")
        slug = url.rsplit("/", 1)[1]
        if slug in geblokkeerd:
            return 403, "robots.txt verbiedt dit of geeft een serverfout"
        return (200, "<main>" + berichten.get(slug, "") + "</main>")
    lees.gevraagd = gevraagd
    return lees


class Zoek(unittest.TestCase):
    def test_meldt_titel_of_tekst_over_cruks_en_slaat_de_rest_over(self):
        pagina = "".join([
            artikel("monitoringsrapportage-najaar-2027", "Monitoringsrapportage najaar 2027", "2027-10-01"),
            artikel("cruks-storing", "Cruks weer beschikbaar", "2027-09-01"),
            artikel("markt-stabiel", "Markt stabiel", "2027-08-01"),
            artikel("iets-anders", "Iets heel anders", "2027-07-01"),
            artikel("oud", "Oud bericht over Cruks", "2020-01-01"),
        ])
        lees = lezer(pagina, {"markt-stabiel": "Er staan meer dan 120 duizend mensen in Cruks.", "iets-anders": "Niets."})
        kandidaten, fouten = bw.zoek_nieuw(RIJEN, lees)
        self.assertEqual(sorted(k["url"].rsplit("/", 1)[1] for k in kandidaten), ["cruks-storing", "markt-stabiel", "monitoringsrapportage-najaar-2027"])
        self.assertEqual(fouten, [])
        self.assertFalse(any(u.endswith("/oud") for u in lees.gevraagd))

    def test_bekende_bron_is_geen_kandidaat(self):
        pad = RIJEN[-1]["bron_url"].replace("https://kansspelautoriteit.nl", "")
        pagina = artikel(pad.lstrip("/"), "Jaarverslag 2025", RIJEN[-1]["gepubliceerd_op"])
        self.assertEqual(bw.zoek_nieuw(RIJEN, lezer(pagina, {}))[0], [])

    def test_een_pagina_die_robots_verbiedt_wordt_niet_gelezen_en_is_geen_fout(self):
        pagina = artikel("rapport", "Een nieuw bericht", "2027-10-01")
        kandidaten, fouten = bw.zoek_nieuw(RIJEN, lezer(pagina, {"rapport": "Cruks"}, geblokkeerd=("rapport",)))
        self.assertEqual((kandidaten, fouten), ([], []))

    def test_data_blijft_onaangeroerd(self):
        before = (ROOT / "data" / "cijfers.json").read_bytes()
        bw.zoek_nieuw(RIJEN, lezer("", {}))
        self.assertEqual((ROOT / "data" / "cijfers.json").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
