"""Interface en ligne de commande pour france-geo."""

import argparse
import json
import subprocess
import sys
import urllib.request
from typing import Optional

from .core import Villes
from .db import _DB_PATH, _CSV_PATH, _DATA_DIR, rebuild_from_csv

# URLs INSEE
_INSEE_CSV_URL = "https://www.insee.fr/fr/statistiques/fichier/8497005/communes_france_2025_geo.csv"
_DATA_GOUV_URL = "https://www.data.gouv.fr/fr/datasets/communes-2025/"


def cmd_search(args: argparse.Namespace) -> None:
    """Commande search : rechercher des villes."""
    v = Villes()
    results = v.rechercher(args.query, dep=args.dep, mode=args.mode, limit=args.limit)
    print(f"🔍 {len(results)} résultat(s) pour '{args.query}'")
    for r in results:
        cp = r.get("cp", "")
        dep = r.get("dep_code", "")
        print(f"  {r['nom']:30s}  CP:{cp:7s}  Dép:{dep:3s}  Pop:{r.get('population', 0)}")


def cmd_cp(args: argparse.Namespace) -> None:
    """Commande cp : recherche par code postal."""
    v = Villes()
    results = v.par_code_postal(args.cp)
    print(f"📮 {len(results)} ville(s) pour CP '{args.cp}'")
    for r in results:
        print(f"  {r['nom']:30s}  INSEE:{r['code_insee']}  Pop:{r.get('population', 0)}")


def cmd_insee(args: argparse.Namespace) -> None:
    """Commande insee : recherche par code Insee."""
    v = Villes()
    result = v.par_code_insee(args.code)
    if result:
        print(f"🏙️  {result['nom']} ({result['code_insee']})")
        print(f"   CP: {result.get('cp', 'N/A')}")
        print(f"   Dép: {result.get('dep_nom', 'N/A')} ({result.get('dep_code', 'N/A')})")
        print(f"   Rég: {result.get('reg_nom', 'N/A')} ({result.get('reg_code', 'N/A')})")
        print(f"   Pop: {result.get('population', 'N/A')}")
        print(f"   GPS: {result.get('lat', 'N/A')}, {result.get('lon', 'N/A')}")
    else:
        print(f"❌ Code Insee {args.code} introuvé")


def cmd_distance(args: argparse.Namespace) -> None:
    """Commande distance : calcul de distance."""
    v = Villes()
    try:
        d = v.distance_villes(args.ville1, args.ville2)
        print(f"📏 Distance {args.ville1} → {args.ville2}: {d} km")
    except ValueError as e:
        print(f"❌ {e}")


def cmd_near(args: argparse.Namespace) -> None:
    """Commande near : villes proches."""
    v = Villes()
    results = v.proches(48.857, 2.352, km=args.km, limit=args.limit)  # Paris par défaut
    print(f"📍 {len(results)} ville(s) autour de Paris ({args.km} km)")
    for r in results:
        print(f"  {r['nom']:30s}  {r['distance_km']:6.1f} km  Pop:{r.get('population', 0)}")


def cmd_stats(args: argparse.Namespace) -> None:
    """Commande stats : statistiques."""
    v = Villes()
    s = v.stats()
    print(f"📊 {s['total_villes']} villes en base")
    print()
    print("Top 10 régions:")
    for r in s["top_10_regions"]:
        print(f"  {r['region']:30s}  {r['communes']} communes  Pop:{r['population']}")
    print()
    print("Top 10 villes:")
    for v_item in s["top_10_villes"]:
        print(f"  {v_item['ville']:30s}  {v_item['dep']}  Pop:{v_item['population']}")


def cmd_init(args: argparse.Namespace) -> None:
    """Commande init : reconstruire la DB."""
    import sys
    print("📍 france-geo — Reconstruction de la base")
    print(f"   CSV : {_CSV_PATH}")
    print(f"   DB  : {_DB_PATH}")
    print()

    if not _CSV_PATH.exists():
        print(f"❌ CSV introuvable : {_CSV_PATH}")
        sys.exit(1)

    count = rebuild_from_csv(compress=True)
    gz_size = (_DATA_DIR / "villes.db.gz").stat().st_size
    print(f"✅ {count} villes installées (DB : {gz_size / 1024 / 1024:.1f} MB)")


def cmd_update(args: argparse.Namespace) -> None:
    """Commande update : télécharger le CSV INSEE le plus récent."""
    print("📍 france-geo — Mise à jour des données")
    print(f"   Source : {_INSEE_CSV_URL}")
    print()

    try:
        print("⬇️  Téléchargement du CSV INSEE...")
        urllib.request.urlretrieve(_INSEE_CSV_URL, str(_CSV_PATH))
        csv_size = _CSV_PATH.stat().st_size
        print(f"✅ CSV téléchargé ({csv_size / 1024 / 1024:.1f} MB)")
    except Exception as e:
        print(f"❌ Échec du téléchargement : {e}")
        print(f"🔗 URL alternative : {_DATA_GOUV_URL}")
        print("📦 Vous pouvez aussi copier manuellement le CSV dans france_geo/data/")
        sys.exit(1)

    print()
    count = rebuild_from_csv(compress=True)
    gz_size = (_DATA_DIR / "villes.db.gz").stat().st_size
    print(f"✅ {count} villes reconstruites (DB : {gz_size / 1024 / 1024:.1f} MB)")


def create_parser() -> argparse.ArgumentParser:
    """Crée le parser CLI."""
    parser = argparse.ArgumentParser(
        prog="france-geo",
        description="france-geo — Données géographiques françaises en local",
    )
    subparsers = parser.add_subparsers(dest="command", help="Commande disponible")

    # search
    p_search = subparsers.add_parser("search", help="Rechercher des villes")
    p_search.add_argument("query", help="Terme de recherche")
    p_search.add_argument("--dep", help="Filtrer par code département")
    p_search.add_argument("--mode", choices=["contains", "prefix"], default="contains")
    p_search.add_argument("--limit", type=int, default=20)
    p_search.set_defaults(func=cmd_search)

    # cp
    p_cp = subparsers.add_parser("cp", help="Rechercher par code postal")
    p_cp.add_argument("cp", help="Code postal")
    p_cp.set_defaults(func=cmd_cp)

    # insee
    p_insee = subparsers.add_parser("insee", help="Rechercher par code Insee")
    p_insee.add_argument("code", help="Code Insee")
    p_insee.set_defaults(func=cmd_insee)

    # distance
    p_dist = subparsers.add_parser("distance", help="Distance entre deux villes")
    p_dist.add_argument("ville1", help="Première ville")
    p_dist.add_argument("ville2", help="Deuxième ville")
    p_dist.set_defaults(func=cmd_distance)

    # near
    p_near = subparsers.add_parser("near", help="Villes proches (autour de Paris par défaut)")
    p_near.add_argument("--km", type=float, default=50, help="Rayon en km (défaut: 50)")
    p_near.add_argument("--limit", type=int, default=10, help="Max résultats")
    p_near.set_defaults(func=cmd_near)

    # stats
    p_stats = subparsers.add_parser("stats", help="Statistiques de la base")
    p_stats.set_defaults(func=cmd_stats)

    # init
    p_init = subparsers.add_parser("init", help="Reconstruire la base de données")
    p_init.set_defaults(func=cmd_init)

    # update
    p_update = subparsers.add_parser("update", help="Mettre à jour depuis le CSV INSEE")
    p_update.set_defaults(func=cmd_update)

    return parser


def main():
    """Point d'entrée CLI."""
    parser = create_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    args.func(args)
