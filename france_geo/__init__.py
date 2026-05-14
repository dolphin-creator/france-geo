"""
france-geo — Données géographiques françaises en local.
Autocomplete villes, calcul de distances, zéro dépendance externe.
"""

from .core import Villes
from .distance import haversine
from .normalize import normaliser_texte
from .db import _DB_PATH, _CSV_PATH
from .types import Ville

__version__ = "0.3.0"
__all__ = ["Villes", "haversine", "normaliser_texte", "Ville"]