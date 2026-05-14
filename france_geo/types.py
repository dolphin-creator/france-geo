"""Types pour l'autocomplétion IDE."""

from typing import TypedDict


class Ville(TypedDict):
    """Type d'une ville dans la base.

    Usage:
        from france_geo.types import Ville
        v: Ville = {...}  # IDE autocomplete sur tous les champs
    """
    code_insee: str
    nom: str
    nom_sans_pronom: str
    nom_sans_accent: str
    dep_code: str
    dep_nom: str
    reg_code: str
    reg_nom: str
    canton: str
    epci: str
    academie: str
    cp: str
    codes_postaux: list[str]
    zone_emploi: str
    unite_urbaine: str
    population: int
    superficie_hectare: float
    superficie_km2: float
    densite: float
    altitude_moyenne: float
    altitude_min: float
    altitude_max: float
    lat: float
    lon: float
    lat_centre: float
    lon_centre: float
    grille_densite: str
    niveau_equipements: str
    gentile: str
