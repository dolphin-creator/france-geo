"""Normalisation de texte pour les recherches."""

import unicodedata


def normaliser_texte(s: str) -> str:
    """Normalise un texte pour la recherche : minuscule, sans accents, tirets/remplacés par espaces."""
    s = s.strip().lower()
    s = s.replace("-", " ")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s
