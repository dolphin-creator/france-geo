# france-geo

Données géographiques françaises en local. Zéro dépendance externe, fonctionne offline.

## Installation

```bash
pip install .
```

La base de données est **compressée** (`villes.db.gz`, ~3.6 MB) et décompressée automatiquement dans le cache utilisateur (`~/.cache/france_geo/` sur Linux/Mac, `%LOCALAPPDATA%/france_geo/` sur Windows) à la première utilisation. Fallback automatique sur le package si le cache n'est pas accessible.

## Usage Python

```python
from france_geo import Villes

# Context manager (recommandé)
with Villes() as v:
    # Recherche par nom
    results = v.rechercher("par")
    
    # Recherche avec filtre département
    lyons = v.rechercher("lyon", dep="69")
    
    # Autocomplete pour interface utilisateur
    auto = v.autocomplete("par")
    # → [{'label': 'Paris (75000)', 'value': '75056', ...}]
    
    # Recherche par code postal
    paris = v.par_code_postal("75000")
    
    # Recherche par code Insee
    city = v.par_code_insee("75056")
    
    # Distance entre deux villes par code Insee
    dist = v.distance("75056", "69123")  # → 391.56 km
    
    # Distance par nom de ville
    dist2 = v.distance_villes("Paris", "Lyon")  # → 391.56 km
    
    # Villes proches
    proches = v.proches(48.857, 2.352, km=50)  # autour de Paris
    
    # Statistiques
    stats = v.stats()
```

## CLI

```bash
# Recherche
python -m france_geo search paris
python -m france_geo search lyon --dep 69

# Code postal / Insee
python -m france_geo cp 75000
python -m france_geo insee 75056

# Distance
python -m france_geo distance Paris Lyon

# Villes proches
python -m france_geo near --km 50 --limit 5

# Stats
python -m france_geo stats

# Reconstruire la DB
python -m france_geo init
```

## Gestion de connexion

```python
# Context manager (recommandé)
with Villes() as v:
    print(v.rechercher("par"))

# Ou fermeture manuelle
v = Villes()
try:
    print(v.rechercher("par"))
finally:
    v.close()
```

## Source des données

INSEE 2025 — `communes_france_2025_geo.csv`
Reconstruire : `python -m france_geo init`

## Limites

- Mode `contains` non indexé (~5ms sur 35k lignes, OK pour usage personnel)
- Données statiques : mise à jour manuelle via `france-geo init`
