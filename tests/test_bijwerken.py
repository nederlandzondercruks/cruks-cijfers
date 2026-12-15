"""Tests voor scripts/bijwerken.py en voor de samenhang van data/cijfers.json."""
import csv
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("bijwerken", ROOT / "scripts" / "bijwerken.py")
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)
RIJEN = json.loads((ROOT / "data" / "cijfers.json").read_text(encoding="utf-8"))


class Gegevens(unittest.TestCase):
    def test_opbouw_in_orde(self):
        self.assertEqual(bw.valideer(RIJEN), [])

    def test_csv_hoort_bij_json(self):
        with open(ROOT / "data" / "cijfers.csv", encoding="utf-8", newline="") as f:
            rijen = list(csv.DictReader(f))
        self.assertEqual({r["id"] for r in rijen}, {r["id"] for r in RIJEN})
        self.assertEqual(list(rijen[0]), bw.VELDEN)

    def test_slechte_rij_wordt_geweigerd(self):
        slecht = dict(RIJEN[0], aantal=-5, omschrijving="vrijwel", pdf_url="https://example.org/x.pdf", peildatum="2099-01")
        fouten = bw.valideer([RIJEN[0], dict(RIJEN[0]), slecht])
        for woord in ("dubbel", "aantal", "omschrijving", "pdf_url", "na de publicatie"):
            self.assertTrue(any(woord in f for f in fouten), woord)

    def test_reeks_loopt_op_in_de_tijd(self):
        precies = [r for r in sorted(RIJEN, key=lambda r: r["peildatum"]) if r["peildatum"] >= "2023-05"]
        waarden = [r["aantal"] for r in precies]
        self.assertEqual(waarden, sorted(waarden))

    def test_pdf_bron_heeft_pdf_url(self):
        for r in RIJEN:
            if r["bron_type"] == "pdf":
                self.assertTrue(r["pdf_url"].endswith(".pdf"), r["id"])


class Controle(unittest.TestCase):
    def test_zin_en_pdf_link_gevonden(self):
        rij = dict(RIJEN[0], controle_zin="Het aantal is  GESTEGEN", pdf_url="https://kansspelautoriteit.nl/sites/default/files/x%20y.pdf")
        pagina = '<p>het aantal is gestegen</p><a href="/sites/default/files/x y.pdf">pdf</a>'
        uit = bw.controleer_rij(rij, lambda u: (200, pagina))
        self.assertTrue(uit["zin_gevonden"] and uit["pdf_gelinkt"])

    def test_pdf_niet_gelinkt_geeft_probleem(self):
        rij = dict(RIJEN[0], controle_zin="aantal", pdf_url="https://kansspelautoriteit.nl/sites/default/files/weg.pdf")
        self.assertIn("pdf", bw.controleer_rij(rij, lambda u: (200, "<p>aantal</p>"))["probleem"])

    def test_zin_in_script_telt_niet(self):
        rij = dict(RIJEN[0], controle_zin="geheime zin", pdf_url="")
        self.assertFalse(bw.controleer_rij(rij, lambda u: (200, "<script>geheime zin</script>"))["zin_gevonden"])


if __name__ == "__main__":
    unittest.main()
