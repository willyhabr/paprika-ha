"""Tests for matching recipes by name."""

from typing import Any

from custom_components.paprika.search import normalize, search_recipes


def _recipe(name: str, **fields: Any) -> dict[str, Any]:
    return {"uid": name, "name": name, "in_trash": False, **fields}


def _names(found: list) -> list[str]:
    return [r["name"] for r in found]


def test_normalize_ignores_case_accents_and_extra_spaces() -> None:
    assert normalize("  Pão  de QUEIJO ") == "pao de queijo"


def test_search_matches_without_accents_or_case() -> None:
    recipes = [_recipe("Pão de Queijo"), _recipe("Bolo de Cenoura")]

    assert _names(search_recipes(recipes, "pao de queijo", 5)) == ["Pão de Queijo"]


def test_search_ranks_exact_then_prefix_then_word_then_anywhere() -> None:
    recipes = [
        _recipe("Torta de Frango"),
        _recipe("Frangolino"),
        _recipe("Frango"),
        _recipe("Minifrango assado"),
        _recipe("Frango Assado"),
    ]

    assert _names(search_recipes(recipes, "frango", 10)) == [
        "Frango",
        "Frango Assado",
        "Frangolino",
        "Torta de Frango",
        "Minifrango assado",
    ]


def test_search_matches_query_words_in_any_order() -> None:
    recipes = [_recipe("Frango Assado com Batatas")]

    assert _names(search_recipes(recipes, "batatas frango", 5)) == ["Frango Assado com Batatas"]


def test_search_leaves_out_trash() -> None:
    recipes = [_recipe("Lasanha", in_trash=True), _recipe("Lasanha de Berinjela")]

    assert _names(search_recipes(recipes, "lasanha", 5)) == ["Lasanha de Berinjela"]


def test_search_respects_limit() -> None:
    recipes = [_recipe(f"Bolo {n}") for n in range(10)]

    assert len(search_recipes(recipes, "bolo", 3)) == 3


def test_search_with_blank_query_finds_nothing() -> None:
    assert search_recipes([_recipe("Bolo")], "   ", 5) == []


def test_search_survives_recipe_without_name() -> None:
    recipes = [{"uid": "x", "name": None, "in_trash": False}, _recipe("Bolo")]

    assert _names(search_recipes(recipes, "bolo", 5)) == ["Bolo"]
