"""Tests pour france-geo."""

import os
import tempfile
from pathlib import Path

import pytest

from france_geo import Villes, haversine, normaliser_texte


@pytest.fixture(scope="module")
def villes():
    """Crée une base temporaire et retourne Villes."""
    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / "villes.db"
        v = Villes(db_path=db_path)
        yield v
        v.__del__()


class TestNormalisation:
    """Test la normalisation de texte."""

    def test_normalise_accent(self):
        """Les accents sont retirés."""
        assert normaliser_texte("Évreux") == "evreux"
        assert normaliser_texte("Lyon") == "lyon"
        assert normaliser_texte("Île-de-France") == "ile de france"

    def test_normalise_majuscule(self):
        """Les majuscules sont converties en minuscules."""
        assert normaliser_texte("PARIS") == "paris"
        assert normaliser_texte("Paris") == "paris"

    def test_normalise_whitespace(self):
        """Les espaces sont supprimés."""
        assert normaliser_texte("  paris  ") == "paris"

    def test_normalise_tiret_espace(self):
        """Les tirets sont remplacés par des espaces."""
        assert normaliser_texte("saint-etienne") == "saint etienne"
        assert normaliser_texte("saint etienne") == "saint etienne"
        assert normaliser_texte("Saint-Étienne") == "saint etienne"


class TestHaversine:
    """Test la formule Haversine."""

    def test_paris_lyon(self):
        """Paris → Lyon ≈ 392 km."""
        d = haversine(48.857, 2.352, 45.764, 4.836)
        assert 390 < d < 395, f"Expected ~392, got {d}"

    def test_meme_point(self):
        """Même point → 0 km."""
        d = haversine(48.857, 2.352, 48.857, 2.352)
        assert d == 0.0

    def test_paris_marseille(self):
        """Paris → Marseille ≈ 660 km."""
        d = haversine(48.857, 2.352, 43.296, 5.370)
        assert 650 < d < 670, f"Expected ~660, got {d}"


class TestRecherche:
    """Test la recherche de villes."""

    def test_recherche_nom(self, villes):
        """Recherche par nom de ville."""
        res = villes.rechercher("par")
        assert len(res) > 0
        noms = [r["nom"] for r in res]
        assert "Paris" in noms
        # Tri par population → Paris en premier
        assert res[0]["nom"] == "Paris"
        assert res[0]["population"] == 2133111

    def test_recherche_cp(self, villes):
        """Recherche par code postal."""
        res = villes.rechercher("750")
        assert len(res) > 0
        cps = {r["cp"] for r in res}
        assert "75000" in cps

    def test_recherche_dep(self, villes):
        """Recherche filtrée par département."""
        res = villes.rechercher("lyon", dep="69")
        assert len(res) > 0
        noms = [r["nom"] for r in res]
        assert "Lyon" in noms
        # Tous dans le 69
        assert all(r["dep_code"] == "69" for r in res)

    def test_recherche_dep_lyon(self, villes):
        """Recherche 'lyon' avec dep='69' ne doit PAS retourner des villes hors 69."""
        res = villes.rechercher("lyon", dep="69")
        assert len(res) > 0
        for r in res:
            assert r["dep_code"] == "69", f"Ville hors 69 détectée : {r['nom']} ({r['dep_code']})"

    def test_recherche_vide(self, villes):
        """Recherche trop courte → vide."""
        assert villes.rechercher("x") == []

    def test_recherche_limit(self, villes):
        """Limite de résultats."""
        res = villes.rechercher("a", limit=3)
        assert len(res) <= 3

    def test_recherche_max_limit(self, villes):
        """Limit supérieur à 100 est réduit."""
        res = villes.rechercher("a", limit=200)
        assert len(res) <= 100

    def test_recherche_mode_prefix(self, villes):
        """Mode prefix: LIKE 'x%'."""
        res = villes.rechercher("par", mode="prefix")
        assert len(res) > 0
        # Paris doit être premier
        assert res[0]["nom"] == "Paris"
        # Tous commencent par 'par'
        for r in res:
            assert r["nom_sans_accent"].startswith("par"), f"{r['nom']} ne commence pas par 'par'"

    def test_recherche_mode_contains(self, villes):
        """Mode contains: LIKE '%x%'."""
        res = villes.rechercher("par", mode="contains")
        assert len(res) > 0
        # Peux contenir 'par' n'importe où
        assert any("par" in r["nom_sans_accent"] for r in res)

    def test_recherche_accent(self, villes):
        """La recherche avec accents doit fonctionner."""
        r1 = villes.rechercher("evreux")
        r2 = villes.rechercher("Évreux")
        assert len(r1) > 0
        assert len(r2) > 0
        # Même résultat
        assert r1[0]["code_insee"] == r2[0]["code_insee"]

    def test_recherche_tiret_espace(self, villes):
        """Recherche avec tirets ou espaces doit donner les mêmes résultats."""
        r1 = villes.rechercher("saint etienne", mode="contains", limit=5)
        r2 = villes.rechercher("saint-etienne", mode="contains", limit=5)
        assert len(r1) == len(r2), f"Different lengths: {len(r1)} vs {len(r2)}"
        assert len(r1) > 0
        # Mêmes codes Insee dans le même ordre
        assert [r["code_insee"] for r in r1] == [r["code_insee"] for r in r2]


class TestAutocomplete:
    """Test l'autocomplete."""

    def test_autocomplete(self, villes):
        """Retourne des résultats formatés."""
        res = villes.autocomplete("par")
        assert len(res) > 0
        assert len(res) <= 10
        assert "label" in res[0]
        assert "value" in res[0]
        assert res[0]["label"] == "Paris (75000)"

    def test_autocomplete_limit(self, villes):
        """Limite respectée."""
        res = villes.autocomplete("a", limit=3)
        assert len(res) <= 3

    def test_autocomplete_dep(self, villes):
        """Filtrage par département."""
        res = villes.autocomplete("lyon", dep="69")
        assert len(res) > 0
        assert all(r["dep_code"] == "69" for r in res)


class TestCodePostal:
    """Test la recherche par code postal."""

    def test_par_code_postal(self, villes):
        """Recherche exacte par code postal."""
        res = villes.par_code_postal("75000")
        assert len(res) > 0
        assert res[0]["nom"] == "Paris"
        assert all(r["cp"] == "75000" for r in res)

    def test_par_code_postal_invalide(self, villes):
        """Code postal invalide → vide."""
        assert villes.par_code_postal("99999") == []
        assert villes.par_code_postal("") == []

    def test_par_code_postal_69000(self, villes):
        """Lyon en 69000."""
        res = villes.par_code_postal("69000")
        assert len(res) > 0
        assert "Lyon" in [r["nom"] for r in res]


class TestCodeInsee:
    """Test la recherche par code Insee."""

    def test_par_code_insee(self, villes):
        """Recherche exacte par code Insee."""
        res = villes.par_code_insee("75056")
        assert res is not None
        assert res["nom"] == "Paris"
        assert res["dep_code"] == "75"

    def test_par_code_insee_invalide(self, villes):
        """Code Insee invalide → None."""
        assert villes.par_code_insee("999999") is None


class TestDistance:
    """Test le calcul de distances."""

    def test_paris_lyon(self, villes):
        """Paris → Lyon ≈ 391 km."""
        d = villes.distance("75056", "69123")
        assert 390 < d < 393, f"Expected ~391, got {d}"

    def test_meme_ville(self, villes):
        """Même ville → 0 km."""
        d = villes.distance("75056", "75056")
        assert d == 0.0

    def test_inconnu(self, villes):
        """Code inconnu → ValueError."""
        with pytest.raises(ValueError):
            villes.distance("75056", "999999")

    def test_distance_villes(self, villes):
        """Distance par noms de villes."""
        d = villes.distance_villes("Paris", "Lyon")
        assert 380 < d < 400, f"Expected ~391, got {d}"

    def test_distance_villes_accent(self, villes):
        """Distance avec accents dans les noms."""
        d = villes.distance_villes("Évreux", "Paris")
        assert d > 0

    def test_distance_ville_introuvable(self, villes):
        """Ville introuvable → ValueError."""
        with pytest.raises(ValueError):
            villes.distance_villes("VilleQuiNExistePas", "Paris")

    def test_distance_ville_introuvable2(self, villes):
        """Ville introuvable → ValueError."""
        with pytest.raises(ValueError):
            villes.distance_villes("Paris", "VilleQuiNExistePas")


class TestDetail:
    """Test le détail d'une ville."""

    def test_detail_paris(self, villes):
        """Paris (75056) a toutes ses infos."""
        d = villes.detail("75056")
        assert d["nom"] == "Paris"
        assert d["dep_code"] == "75"
        assert d["reg_nom"] == "Île-de-France"
        assert d["population"] == 2133111
        assert d["cp"] == "75000"
        assert abs(d["lat"] - 48.857) < 0.01
        assert abs(d["lon"] - 2.352) < 0.01

    def test_detail_inconnu(self, villes):
        """Code Insee inconnu → ValueError."""
        with pytest.raises(ValueError):
            villes.detail("999999")

    def test_detail_epci(self, villes):
        """Paris a Métropole du Grand Paris comme EPCI."""
        d = villes.detail("75056")
        assert "Grand Paris" in d["epci"] or d["epci"] == "Paris"


class TestProches:
    """Test la recherche de villes proches."""

    def test_proches_paris(self, villes):
        """Villes proches de Paris."""
        res = villes.proches(48.857, 2.352, km=10, limit=5)
        assert len(res) > 0
        # Triées par distance
        for i in range(len(res) - 1):
            assert res[i]["distance_km"] <= res[i + 1]["distance_km"]
        # Toutes dans le rayon
        assert all(r["distance_km"] <= 10 for r in res)
        # Paris en premier (distance 0)
        assert res[0]["nom"] == "Paris"
        assert res[0]["distance_km"] == 0.0

    def test_proches_min_pop(self, villes):
        """Filtrage par population minimale."""
        res = villes.proches(48.857, 2.352, km=50, limit=10, min_pop=100000)
        assert all(r["population"] >= 100000 for r in res)

    def test_proches_large(self, villes):
        """Grand rayon."""
        res = villes.proches(46.0, 3.0, km=300, limit=5)
        assert len(res) > 0


class TestStats:
    """Test les statistiques."""

    def test_stats(self, villes):
        """Stats retournent les bonnes structures."""
        s = villes.stats()
        assert "total_villes" in s
        assert s["total_villes"] == 34935
        assert "top_10_regions" in s
        assert len(s["top_10_regions"]) == 10
        assert "top_10_villes" in s
        assert len(s["top_10_villes"]) == 10
        # Paris en première position
        assert s["top_10_villes"][0]["ville"] == "Paris"
        assert s["top_10_villes"][0]["population"] == 2133111


class TestRepr:
    """Test la représentation."""

    def test_repr(self, villes):
        assert "Villes" in repr(villes)
        assert "34935" in repr(villes)
