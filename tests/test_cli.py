"""Tests pour la CLI france-geo."""

import argparse
import subprocess
import sys
from io import StringIO
from pathlib import Path

# Import direct des fonctions CLI
from france_geo.cli import (
    create_parser,
    cmd_search,
    cmd_cp,
    cmd_insee,
    cmd_distance,
    cmd_near,
    cmd_stats,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


# =====================
# Smoke tests (subprocess)
# =====================

def test_cli_help():
    """Vérifie que le CLI est exécutable et affiche l'aide."""
    result = subprocess.run(
        [sys.executable, "-m", "france_geo", "--help"],
        capture_output=True,
        text=True,
        cwd=PROJECT_ROOT,
        timeout=15,
    )
    assert result.returncode == 0
    assert "search" in result.stdout
    assert "distance" in result.stdout


def test_cli_search_subprocess():
    """Vérifie que la commande search fonctionne en subprocess."""
    result = subprocess.run(
        [sys.executable, "-m", "france_geo", "search", "par"],
        capture_output=True,
        text=True,
        cwd=PROJECT_ROOT,
        timeout=15,
    )
    assert result.returncode == 0
    assert "Paris" in result.stdout


# =====================
# Tests parser (argparse)
# =====================

def test_parser_help():
    """Le parser affiche l'aide."""
    parser = create_parser()
    help_text = parser.format_help()
    assert "search" in help_text
    assert "distance" in help_text
    assert "cp" in help_text
    assert "near" in help_text
    assert "stats" in help_text
    assert "update" in help_text


def test_parser_search():
    """Le parser capture correctement les args search."""
    parser = create_parser()
    args = parser.parse_args(["search", "paris"])
    assert args.command == "search"
    assert args.query == "paris"
    assert args.dep is None
    assert args.mode == "contains"
    assert args.limit == 20


def test_parser_search_with_dep():
    """Le parser capture les args search avec filtre département."""
    parser = create_parser()
    args = parser.parse_args(["search", "lyon", "--dep", "69"])
    assert args.command == "search"
    assert args.query == "lyon"
    assert args.dep == "69"


def test_parser_search_prefix():
    """Le parser capture le mode prefix."""
    parser = create_parser()
    args = parser.parse_args(["search", "par", "--mode", "prefix", "--limit", "5"])
    assert args.mode == "prefix"
    assert args.limit == 5


def test_parser_cp():
    """Le parser capture correctement les args cp."""
    parser = create_parser()
    args = parser.parse_args(["cp", "75000"])
    assert args.command == "cp"
    assert args.cp == "75000"


def test_parser_insee():
    """Le parser capture correctement les args insee."""
    parser = create_parser()
    args = parser.parse_args(["insee", "75056"])
    assert args.command == "insee"
    assert args.code == "75056"


def test_parser_distance():
    """Le parser capture correctement les args distance."""
    parser = create_parser()
    args = parser.parse_args(["distance", "Paris", "Lyon"])
    assert args.command == "distance"
    assert args.ville1 == "Paris"
    assert args.ville2 == "Lyon"


def test_parser_near():
    """Le parser capture correctement les args near."""
    parser = create_parser()
    args = parser.parse_args(["near", "--km", "100", "--limit", "5"])
    assert args.command == "near"
    assert args.km == 100
    assert args.limit == 5


def test_parser_init():
    """Le parser capture correctement la commande init."""
    parser = create_parser()
    args = parser.parse_args(["init"])
    assert args.command == "init"


def test_parser_update():
    """Le parser capture correctement la commande update."""
    parser = create_parser()
    args = parser.parse_args(["update"])
    assert args.command == "update"


# =====================
# Tests commandes CLI (direct)
# =====================

def test_cmd_search(capsys):
    """cmd_search affiche les résultats."""
    args = argparse.Namespace(query="par", dep=None, mode="contains", limit=10)
    cmd_search(args)
    captured = capsys.readouterr()
    assert "résultat" in captured.out
    assert "Paris" in captured.out


def test_cmd_search_dep(capsys):
    """cmd_search avec filtre département."""
    args = argparse.Namespace(query="lyon", dep="69", mode="contains", limit=10)
    cmd_search(args)
    captured = capsys.readouterr()
    assert "Lyon" in captured.out


def test_cmd_search_no_results(capsys):
    """cmd_search avec terme inexistant."""
    args = argparse.Namespace(query="xyznonexistent", dep=None, mode="contains", limit=10)
    cmd_search(args)
    captured = capsys.readouterr()
    assert "0 résultat" in captured.out or "0 résultat" in captured.out


def test_cmd_cp(capsys):
    """cmd_search par code postal."""
    args = argparse.Namespace(cp="75000")
    cmd_cp(args)
    captured = capsys.readouterr()
    assert "Paris" in captured.out


def test_cmd_insee(capsys):
    """cmd_insee affiche les infos."""
    args = argparse.Namespace(code="75056")
    cmd_insee(args)
    captured = capsys.readouterr()
    assert "Paris" in captured.out


def test_cmd_insee_not_found(capsys):
    """cmd_insee avec code inexistant."""
    args = argparse.Namespace(code="00000")
    cmd_insee(args)
    captured = capsys.readouterr()
    assert "introuvé" in captured.out


def test_cmd_distance(capsys):
    """cmd_distance affiche la distance."""
    args = argparse.Namespace(ville1="Paris", ville2="Lyon")
    cmd_distance(args)
    captured = capsys.readouterr()
    assert "km" in captured.out
    assert "Distance" in captured.out


def test_cmd_distance_not_found(capsys):
    """cmd_distance avec ville inexistant."""
    args = argparse.Namespace(ville1="xyznonexistent", ville2="Lyon")
    cmd_distance(args)
    captured = capsys.readouterr()
    assert "introuvable" in captured.out or "❌" in captured.out


def test_cmd_near(capsys):
    """cmd_near affiche les villes proches."""
    args = argparse.Namespace(km=50, limit=5)
    cmd_near(args)
    captured = capsys.readouterr()
    assert "Paris" in captured.out
    assert "km" in captured.out


def test_cmd_stats(capsys):
    """cmd_stats affiche les statistiques."""
    args = argparse.Namespace()
    cmd_stats(args)
    captured = capsys.readouterr()
    assert "villes" in captured.out
    assert "régions" in captured.out
    assert "Top 10" in captured.out


def test_cmd_search_no_dep(capsys):
    """cmd_search sans filtre retourne plus de résultats."""
    args = argparse.Namespace(query="par", dep=None, mode="contains", limit=10)
    cmd_search(args)
    captured = capsys.readouterr()
    # "par" devrait retourner Paris + Parempuyre + autres
    assert "Paris" in captured.out
