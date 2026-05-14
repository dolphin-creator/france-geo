"""Classe principale Villes."""

import math
from pathlib import Path
from typing import Optional

from .db import _COLS, _transform, _ensure_db
from .distance import haversine
from .normalize import normaliser_texte

__version__ = "0.3.0"

# Exposer les chemins globaux depuis db
from .db import _DB_PATH, _CSV_PATH


class Villes:
    """Interface pour rechercher des villes françaises et calculer des distances.

    Données : 34 935 communes de France métropolitaine + DOM-TOM,
    29 colonnes, base SQLite locale. Zéro dépendance externe.

    Args:
        db_path: Chemin vers la base SQLite. Par défaut utilise la DB embarquée.

    Usage:
        >>> v = Villes()
        >>> v.rechercher("par")
        [{'code_insee': '75056', 'nom': 'Paris', ...}]
        >>> v.distance("75056", "69123")
        391.56
    """

    def __init__(self, db_path: Optional[Path] = None):
        self._db_path = db_path
        self._conn = _ensure_db(db_path)
        self._closed = False

    def rechercher(
        self,
        query: str,
        dep: Optional[str] = None,
        mode: str = "contains",
        limit: int = 20,
    ) -> list[dict]:
        """Rechercher des villes par nom ou code postal."""
        if not query or len(query) < 2:
            return []

        query = normaliser_texte(query)

        if mode == "prefix":
            pattern1 = f"{query}%"
            pattern2 = f"{query}%"
        else:
            pattern1 = f"%{query}%"
            pattern2 = f"%{query}%"

        sql = """
            SELECT code_insee, nom_standard, nom_sans_pronom, nom_sans_accent,
                   dep_code, dep_nom, reg_code, reg_nom,
                   canton_nom, epci_nom, academie_nom,
                   code_postal, codes_postaux,
                   zone_emploi, nom_unite_urbaine,
                   population, superficie_hectare, superficie_km2, densite,
                   altitude_moyenne, altitude_minimale, altitude_maximale,
                   latitude_mairie, longitude_mairie,
                   latitude_centre, longitude_centre,
                   grille_densite_texte, niveau_equipements_services_texte,
                   gentile
            FROM villes
            WHERE (REPLACE(nom_sans_accent, '-', ' ') LIKE ?
               OR REPLACE(nom_sans_pronom, '-', ' ') LIKE ?
               OR code_postal LIKE ?)
        """
        params = [pattern1, pattern1, pattern2]

        if dep:
            sql += " AND dep_code = ?"
            params.append(dep)

        sql += """ ORDER BY
            CASE
                WHEN REPLACE(nom_sans_accent, '-', ' ') = ? THEN 0
                WHEN REPLACE(nom_sans_accent, '-', ' ') LIKE ? THEN 1
                WHEN code_postal LIKE ? THEN 2
                ELSE 3
            END,
            population DESC,
            nom_standard ASC
            LIMIT ?"""
        params.extend([query, f"{query}%", f"{query}%", min(limit, 100)])

        rows = self._conn.execute(sql, params).fetchall()
        result = [_transform(dict(zip(_COLS, r))) for r in rows]
        return result

    def autocomplete(self, query: str, dep: Optional[str] = None, limit: int = 10) -> list[dict]:
        """Autocomplete pour interface utilisateur."""
        results = self.rechercher(query, dep=dep, mode="prefix", limit=limit)
        output = []
        for r in results:
            cp = r.get("cp", "")
            label = f"{r['nom']} ({cp})" if cp else r["nom"]
            output.append({
                "label": label,
                "value": r["code_insee"],
                "nom": r["nom"],
                "code_postal": cp,
                "code_insee": r["code_insee"],
                "dep_code": r["dep_code"],
                "population": r.get("population", 0),
            })
        return output

    def par_code_postal(self, cp: str) -> list[dict]:
        """Recherche exacte par code postal."""
        if not cp or len(cp) < 3:
            return []
        rows = self._conn.execute(
            "SELECT * FROM villes WHERE code_postal = ? ORDER BY population DESC",
            (cp,)
        ).fetchall()
        return [_transform(dict(zip(_COLS, r))) for r in rows]

    def par_code_insee(self, code_insee: str) -> Optional[dict]:
        """Détail exact par code Insee."""
        row = self._conn.execute(
            "SELECT * FROM villes WHERE code_insee = ?",
            (code_insee,)
        ).fetchone()
        if not row:
            return None
        return _transform(dict(zip(_COLS, row)))

    def detail(self, code_insee: str) -> dict:
        """Détail complet d'une commune par code Insee."""
        result = self.par_code_insee(code_insee)
        if result is None:
            raise ValueError(f"Code Insee {code_insee} introuvé")
        return result

    def distance(self, code1: str, code2: str) -> float:
        """Distance en ligne droite entre deux communes (Haversine)."""
        r1 = self._conn.execute(
            "SELECT latitude_mairie, longitude_mairie FROM villes WHERE code_insee = ?",
            (code1,)
        ).fetchone()
        r2 = self._conn.execute(
            "SELECT latitude_mairie, longitude_mairie FROM villes WHERE code_insee = ?",
            (code2,)
        ).fetchone()
        if not r1:
            raise ValueError(f"Code Insee {code1} introuvé")
        if not r2:
            raise ValueError(f"Code Insee {code2} introuvé")

        lat1, lon1 = r1[0], r1[1]
        lat2, lon2 = r2[0], r2[1]
        if lat1 == 0:
            lat1, lon1 = self._get_centre_coords(code1)
        if lat2 == 0:
            lat2, lon2 = self._get_centre_coords(code2)

        return round(haversine(lat1, lon1, lat2, lon2), 2)

    def distance_villes(self, ville1: str, ville2: str) -> float:
        """Distance entre deux villes par leur nom."""
        q1 = normaliser_texte(ville1)
        q2 = normaliser_texte(ville2)
        r1 = self.rechercher(q1, mode="prefix", limit=1)
        r2 = self.rechercher(q2, mode="prefix", limit=1)
        if not r1:
            raise ValueError(f"Ville introuvable : {ville1}")
        if not r2:
            raise ValueError(f"Ville introuvable : {ville2}")
        return self.distance(r1[0]["code_insee"], r2[0]["code_insee"])

    def _get_centre_coords(self, code_insee: str):
        """Récupère les coordonnées du centre géographique."""
        r = self._conn.execute(
            "SELECT latitude_centre, longitude_centre FROM villes WHERE code_insee = ?",
            (code_insee,)
        ).fetchone()
        return r[0] or 0, r[1] or 0

    def proches(
        self,
        lat: float,
        lon: float,
        km: float = 50,
        limit: int = 20,
        min_pop: Optional[int] = None,
    ) -> list[dict]:
        """Villes dans un rayon donné depuis un point GPS."""
        lat_min = lat - km / 111
        lat_max = lat + km / 111
        lon_min = lon - km / (111.32 * math.cos(math.radians(lat)))
        lon_max = lon + km / (111.32 * math.cos(math.radians(lat)))

        sql = """
            SELECT code_insee, nom_standard, nom_sans_pronom, nom_sans_accent,
                   dep_code, dep_nom, reg_code, reg_nom,
                   canton_nom, epci_nom, academie_nom,
                   code_postal, codes_postaux,
                   zone_emploi, nom_unite_urbaine,
                   population, superficie_hectare, superficie_km2, densite,
                   altitude_moyenne, altitude_minimale, altitude_maximale,
                   latitude_mairie, longitude_mairie,
                   latitude_centre, longitude_centre,
                   grille_densite_texte, niveau_equipements_services_texte,
                   gentile
            FROM villes
            WHERE latitude_mairie BETWEEN ? AND ?
              AND longitude_mairie BETWEEN ? AND ?
        """
        params = [lat_min, lat_max, lon_min, lon_max]
        if min_pop:
            sql += " AND population >= ?"
            params.append(min_pop)

        rows = self._conn.execute(sql, params).fetchall()
        result = []
        for r in rows:
            d = _transform(dict(zip(_COLS, r)))
            d["distance_km"] = round(haversine(lat, lon, d["lat"], d["lon"]), 2)
            if d["distance_km"] <= km:
                result.append(d)
        result.sort(key=lambda x: x["distance_km"])
        return result[:limit]

    def stats(self) -> dict:
        """Statistiques globales de la base."""
        total = self._conn.execute("SELECT COUNT(*) FROM villes").fetchone()[0]
        by_reg = self._conn.execute(
            "SELECT reg_nom, COUNT(*), SUM(population), SUM(superficie_km2) "
            "FROM villes GROUP BY reg_code ORDER BY SUM(population) DESC LIMIT 10"
        ).fetchall()
        top_villes = self._conn.execute(
            "SELECT nom_standard, dep_nom, population FROM villes ORDER BY population DESC LIMIT 10"
        ).fetchall()
        return {
            "total_villes": total,
            "top_10_regions": [
                {"region": r[0], "communes": r[1], "population": r[2], "superficie_km2": round(r[3])}
                for r in by_reg
            ],
            "top_10_villes": [
                {"ville": r[0], "dep": r[1], "population": r[2]}
                for r in top_villes
            ],
        }

    def close(self):
        """Ferme la connexion SQLite."""
        try:
            self._conn.close()
            self._closed = True
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def __del__(self):
        """Ferme la connexion SQLite (fallback)."""
        if getattr(self, '_closed', False):
            return
        try:
            self._conn.close()
        except Exception:
            pass

    def __repr__(self):
        try:
            total = self._conn.execute("SELECT COUNT(*) FROM villes").fetchone()[0]
            return f"<Villes {total} villes, db={self._db_path or _DB_PATH}>"
        except Exception:
            return "<Villes (connection closed)>"
