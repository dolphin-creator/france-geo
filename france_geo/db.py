"""Gestion de la base SQLite (compressée)."""

import csv
import gzip
import os
import platform
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from typing import Optional

from .normalize import normaliser_texte

_PACKAGE_DIR = Path(__file__).resolve().parent
_DATA_DIR = _PACKAGE_DIR / "data"
_GZ_PATH = _DATA_DIR / "villes.db.gz"
_CSV_PATH = _DATA_DIR / "communes_france_2025_geo.csv"
_PACKAGE_DB = _DATA_DIR / "villes.db"


# --- Cross-platform file lock ---

def _try_lock(lock_path: Path) -> Optional[object]:
    """Tente un lock exclusif non-bloquant. Retourne handle ou None."""
    if platform.system() != "Windows":
        try:
            import fcntl
            lf = open(lock_path, "w")
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return lf
        except (ImportError, IOError, OSError):
            pass
    # Fallback cross-platform : créer un fichier lock atomique
    try:
        lock_path.touch(exist_ok=False)
        return lock_path
    except FileExistsError:
        return None


def _release_lock(lock_handle: object, lock_path: Path) -> None:
    """Libère un lock obtenu par _try_lock."""
    if hasattr(lock_handle, 'fileno'):
        # fcntl file descriptor
        try:
            fcntl = __import__('fcntl')
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
            lock_handle.close()
        except Exception:
            pass
    else:
        # Windows: file-based lock (Path)
        lock_path.unlink(missing_ok=True)


# --- Cache utilisateur ---

def _get_user_cache_dir() -> Optional[Path]:
    """Retourne le répertoire cache utilisateur pour france-geo."""
    if platform.system() == "Windows":
        base = os.environ.get("LOCALAPPDATA")
        if not base:
            base = os.environ.get("APPDATA")
    elif platform.system() == "Darwin":
        base = os.environ.get("HOME")
        if base:
            return Path(base) / "Library" / "Caches"
    else:
        base = os.environ.get("XDG_CACHE_HOME")
        if not base:
            home = os.environ.get("HOME")
            if home:
                base = Path(home) / ".cache"
    if not base:
        return None
    return Path(base) / "france_geo"


def _is_writable(path: Path) -> bool:
    """Teste si un path est writable."""
    try:
        test_file = path / ".write_test"
        test_file.touch()
        test_file.unlink()
        return True
    except (OSError, PermissionError):
        return False


# Chemins de la DB décompressée (priorité: cache → package)
_USER_CACHE_DIR = _get_user_cache_dir()
_USER_CACHE_DB = _USER_CACHE_DIR / "villes.db" if _USER_CACHE_DIR else None
_CACHE_WRITABLE = _USER_CACHE_DIR is not None and _is_writable(_USER_CACHE_DIR.parent) if _USER_CACHE_DIR else False
_DB_PATH = _USER_CACHE_DB if (_CACHE_WRITABLE and _USER_CACHE_DB) else _PACKAGE_DB


# --- Colonnes ---

_COLS = [
    "code_insee", "nom_standard", "nom_sans_pronom", "nom_sans_accent",
    "dep_code", "dep_nom", "reg_code", "reg_nom",
    "canton_nom", "epci_nom", "academie_nom",
    "code_postal", "codes_postaux",
    "zone_emploi", "nom_unite_urbaine",
    "population", "superficie_hectare", "superficie_km2", "densite",
    "altitude_moyenne", "altitude_minimale", "altitude_maximale",
    "latitude_mairie", "longitude_mairie",
    "latitude_centre", "longitude_centre",
    "grille_densite_texte", "niveau_equipements_services_texte",
    "gentile",
]

_COL_MAP = {
    "code_insee": "code_insee",
    "nom_standard": "nom",
    "nom_sans_pronom": "nom_sans_pronom",
    "nom_sans_accent": "nom_sans_accent",
    "dep_code": "dep_code",
    "dep_nom": "dep_nom",
    "reg_code": "reg_code",
    "reg_nom": "reg_nom",
    "canton_nom": "canton",
    "epci_nom": "epci",
    "academie_nom": "academie",
    "code_postal": "cp",
    "codes_postaux": "codes_postaux",
    "zone_emploi": "zone_emploi",
    "nom_unite_urbaine": "unite_urbaine",
    "population": "population",
    "superficie_hectare": "superficie_hectare",
    "superficie_km2": "superficie_km2",
    "densite": "densite",
    "altitude_moyenne": "altitude_moyenne",
    "altitude_minimale": "altitude_min",
    "altitude_maximale": "altitude_max",
    "latitude_mairie": "lat",
    "longitude_mairie": "lon",
    "latitude_centre": "lat_centre",
    "longitude_centre": "lon_centre",
    "grille_densite_texte": "grille_densite",
    "niveau_equipements_services_texte": "niveau_equipements",
    "gentile": "gentile",
}


def _transform(d: dict) -> dict:
    """Map SQLite column names → API-friendly names + cleanup."""
    result = {
        _COL_MAP[k]: v for k, v in d.items()
        if k in _COL_MAP
    }
    for k, v in d.items():
        if k not in _COL_MAP:
            result[k] = v
    cp = result.get("codes_postaux")
    if cp and isinstance(cp, str) and cp.strip():
        result["codes_postaux"] = [c.strip() for c in cp.split(",") if c.strip()]
    elif not cp:
        result["codes_postaux"] = []
    lat = result.get("lat", 0)
    lon = result.get("lon", 0)
    lat_c = result.get("lat_centre", 0)
    lon_c = result.get("lon_centre", 0)
    if lat == 0 and lat_c:
        result["lat"] = lat_c
        result["lon"] = lon_c if lon_c else lon
    return result


def _ensure_indexes(conn: sqlite3.Connection) -> None:
    """Crée les index pour optimiser les requêtes."""
    conn.executescript("""
        CREATE INDEX IF NOT EXISTS idx_villes_nom_sans_accent ON villes(nom_sans_accent);
        CREATE INDEX IF NOT EXISTS idx_villes_code_postal ON villes(code_postal);
        CREATE INDEX IF NOT EXISTS idx_villes_dep_code ON villes(dep_code);
        CREATE INDEX IF NOT EXISTS idx_villes_population ON villes(population);
        CREATE INDEX IF NOT EXISTS idx_villes_coords ON villes(latitude_mairie, longitude_mairie);
    """)


def _build_db(conn: sqlite3.Connection) -> int:
    """Construit la base depuis le CSV. Retourne le nombre de lignes."""
    if not _CSV_PATH.exists():
        raise FileNotFoundError(
            f"CSV introuvable : {_CSV_PATH}\n"
            "Exécutez d'abord : france-geo-init"
        )

    conn.execute("DROP TABLE IF EXISTS villes")
    conn.execute("""
        CREATE TABLE villes (
            code_insee TEXT PRIMARY KEY,
            nom_standard TEXT,
            nom_sans_pronom TEXT,
            nom_sans_accent TEXT,
            dep_code TEXT, dep_nom TEXT,
            reg_code TEXT, reg_nom TEXT,
            canton_nom TEXT, epci_nom TEXT, academie_nom TEXT,
            code_postal TEXT, codes_postaux TEXT,
            zone_emploi TEXT, nom_unite_urbaine TEXT,
            population INTEGER,
            superficie_hectare REAL, superficie_km2 REAL, densite REAL,
            altitude_moyenne REAL, altitude_minimale REAL, altitude_maximale REAL,
            latitude_mairie REAL, longitude_mairie REAL,
            latitude_centre REAL, longitude_centre REAL,
            grille_densite_texte TEXT, niveau_equipements_services_texte TEXT,
            gentile TEXT
        )
    """)

    with open(_CSV_PATH, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            rows.append((
                row.get("code_insee"),
                row.get("nom_standard", ""),
                row.get("nom_sans_pronom", ""),
                row.get("nom_sans_accent", ""),
                row.get("dep_code"), row.get("dep_nom"),
                row.get("reg_code"), row.get("reg_nom"),
                row.get("canton_nom"), row.get("epci_nom"), row.get("academie_nom"),
                row.get("code_postal", ""), row.get("codes_postaux", ""),
                row.get("zone_emploi"), row.get("nom_unite_urbaine"),
                int(row.get("population", 0) or 0),
                float(row.get("superficie_hectare", 0) or 0),
                float(row.get("superficie_km2", 0) or 0),
                float(row.get("densite", 0) or 0),
                float(row.get("altitude_moyenne", 0) or 0),
                float(row.get("altitude_minimale", 0) or 0),
                float(row.get("altitude_maximale", 0) or 0),
                float(row.get("latitude_mairie", 0) or 0),
                float(row.get("longitude_mairie", 0) or 0),
                float(row.get("latitude_centre", 0) or 0),
                float(row.get("longitude_centre", 0) or 0),
                row.get("grille_densite_texte"),
                row.get("niveau_equipements_services_texte"),
                row.get("gentile", ""),
            ))
    conn.executemany(
        "INSERT INTO villes VALUES (" + ",".join(["?"] * len(_COLS)) + ")",
        rows
    )
    conn.commit()
    _ensure_indexes(conn)
    return len(rows)


def _decompress_db(db_path: Optional[Path] = None) -> Path:
    """Décompresse la DB gzip si nécessaire avec lock fichier. Retourne le path de la DB."""
    target = db_path if db_path else _DB_PATH
    if target.exists() and target.stat().st_size > 0:
        return target  # DB déjà décompressée

    if not _GZ_PATH.exists():
        raise FileNotFoundError(
            f"DB compressée introuvable : {_GZ_PATH}\n"
            "Exécutez : python -m france_geo init"
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    lock_path = target.with_suffix(".db.gz.lock")

    # Lock file pour éviter corruption multi-processus (cross-platform)
    lock_handle = _try_lock(lock_path)
    if lock_handle is None:
        # Un autre processus décompresse déjà → attendre
        for _ in range(30):
            if target.exists() and target.stat().st_size > 0:
                return target
            time.sleep(0.5)
        raise RuntimeError("Timeout: décompression DB en attente")

    try:
        with gzip.open(_GZ_PATH, "rb") as f_in:
            with open(target, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
    finally:
        _release_lock(lock_handle, lock_path)

    return target


def _ensure_db(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Assure que la base SQLite existe."""
    db = Path(db_path) if db_path else _DB_PATH

    # Si DB custom fournie et DB package existe → copier
    if db_path and _DB_PATH.exists():
        shutil.copy2(_DB_PATH, db)
        conn = sqlite3.connect(str(db))
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    # Vérifier cache user en premier
    if _USER_CACHE_DB and _USER_CACHE_DB.exists() and _USER_CACHE_DB.stat().st_size > 0:
        conn = sqlite3.connect(str(_USER_CACHE_DB))
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    # Vérifier package DB
    if _PACKAGE_DB.exists() and _PACKAGE_DB.stat().st_size > 0:
        conn = sqlite3.connect(str(_PACKAGE_DB))
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    # Décompresser dans le meilleur path disponible
    decompressed = _decompress_db(db)
    conn = sqlite3.connect(str(decompressed))
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def rebuild_from_csv(compress: bool = True) -> int:
    """Reconstruit la DB depuis le CSV, optionnellement compresse. Retourne le nombre de villes."""
    if not _CSV_PATH.exists():
        raise FileNotFoundError(f"CSV introuvable : {_CSV_PATH}")

    conn = sqlite3.connect(str(_DB_PATH))
    count = _build_db(conn)
    conn.close()

    if compress:
        with open(_DB_PATH, "rb") as f_in:
            with gzip.open(_GZ_PATH, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        _DB_PATH.unlink()  # supprime la DB décompressée
    else:
        _GZ_PATH.unlink(missing_ok=True)

    return count


def rebuild_and_keep() -> int:
    """Reconstruit la DB depuis le CSV (garde la DB décompressée). Retourne le nombre de villes."""
    if not _CSV_PATH.exists():
        raise FileNotFoundError(f"CSV introuvable : {_CSV_PATH}")

    count = _build_db(sqlite3.connect(str(_DB_PATH)))
    _GZ_PATH.unlink(missing_ok=True)  # supprime le gz si existe
    return count
