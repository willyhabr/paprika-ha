"""Find recipes by name."""

from __future__ import annotations

from typing import TYPE_CHECKING
import unicodedata

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .api import Recipe


def normalize(text: str) -> str:
    """Lowercase, drop accents and collapse whitespace, so "Pão de Queijo" matches "pao de queijo"."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(stripped.casefold().split())


def _rank(name: str, query: str) -> int | None:
    """How well a normalized name matches a normalized query, lower is better; None if not at all.

    0: the whole name. 1: the start of the name. 2: the start of a word in the name.
    3: anywhere in the name. 4: every word of the query, in any order.
    """
    if name == query:
        return 0
    if name.startswith(query):
        return 1
    if f" {query}" in f" {name}":
        return 2
    if query in name:
        return 3
    if all(word in name for word in query.split()):
        return 4
    return None


def search_recipes(recipes: Iterable[Recipe], query: str, limit: int) -> list[Recipe]:
    """The recipes whose name matches `query`, best match first, leaving out the trash."""
    wanted = normalize(query)
    if not wanted:
        return []
    ranked: list[tuple[int, str, Recipe]] = []
    for recipe in recipes:
        if recipe.get("in_trash"):
            continue
        name = normalize(recipe.get("name") or "")
        rank = _rank(name, wanted)
        if rank is not None:
            ranked.append((rank, name, recipe))
    ranked.sort(key=lambda item: (item[0], item[1]))
    return [recipe for _, _, recipe in ranked[:limit]]
