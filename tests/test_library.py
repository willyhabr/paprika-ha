"""Tests for saving the searched recipe library across restarts, run through Home Assistant."""

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.paprika.const import DOMAIN
from custom_components.paprika.library import SAVE_DELAY

from .fake_paprika import EMAIL, TOKEN, FakePaprika

ENTRY_ID = "paprika-entry"
STORAGE_KEY = f"{DOMAIN}.{ENTRY_ID}.library"


async def _set_up(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title=EMAIL, data={"token": TOKEN}, entry_id=ENTRY_ID)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _recipe_fetches(paprika: FakePaprika) -> set[str]:
    return {p for p in paprika.paths() if p.startswith("sync/recipe/")}


async def test_setup_without_saved_library_fetches_no_recipes(
    hass: HomeAssistant, paprika: FakePaprika
) -> None:
    await _set_up(hass)

    assert _recipe_fetches(paprika) == set()


async def test_search_saves_library(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    await _set_up(hass)

    await hass.services.async_call(
        DOMAIN, "search_recipes", {"query": "banana"}, blocking=True, return_response=True
    )
    freezer.tick(timedelta(seconds=SAVE_DELAY + 1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    saved = hass_storage[STORAGE_KEY]["data"]["recipes"]
    assert any(r["name"] == "Banana Bread" for r in saved.values())


async def test_saved_library_is_refreshed_at_setup_fetching_only_changes(
    hass: HomeAssistant, hass_storage: dict[str, Any], paprika: FakePaprika
) -> None:
    saved = dict(paprika.recipes)
    edited = next(iter(paprika.recipes))
    hass_storage[STORAGE_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": STORAGE_KEY,
        "data": {"recipes": saved},
    }
    paprika.edit_recipe(edited, name="Renamed")

    await _set_up(hass)

    listed = {f"sync/recipe/{r['uid']}" for r in paprika.data["recipes"]}
    missing = listed - {f"sync/recipe/{uid}" for uid in paprika.recipes}
    assert _recipe_fetches(paprika) == {f"sync/recipe/{edited}"} | missing


LIST = "sensor.paprika_recipes"


async def _search(hass: HomeAssistant) -> None:
    await hass.services.async_call(
        DOMAIN, "search_recipes", {"query": "banana"}, blocking=True, return_response=True
    )


async def test_recipe_list_is_unknown_until_a_search(hass: HomeAssistant) -> None:
    await _set_up(hass)

    assert hass.states.get(LIST).state == "unknown"


async def test_recipe_list_counts_and_names_recipes_after_a_search(
    hass: HomeAssistant, paprika: FakePaprika
) -> None:
    await _set_up(hass)

    await _search(hass)

    state = hass.states.get(LIST)
    names = sorted(r["name"] for r in paprika.recipes.values() if not r["in_trash"])
    assert state.state == str(len(names))
    assert state.attributes["recipes"] == names


async def test_recipe_list_sorts_ignoring_case_accents_and_leading_punctuation(
    hass: HomeAssistant, paprika: FakePaprika
) -> None:
    first, second, third = list(paprika.recipes)
    paprika.edit_recipe(first, name="pão")
    paprika.edit_recipe(second, name="*Ovo*")
    paprika.edit_recipe(third, name="Abóbora")
    await _set_up(hass)

    await _search(hass)

    assert hass.states.get(LIST).attributes["recipes"] == ["Abóbora", "*Ovo*", "pão"]


async def test_recipe_list_leaves_out_trash(hass: HomeAssistant, paprika: FakePaprika) -> None:
    uid = next(iter(paprika.recipes))
    paprika.edit_recipe(uid, in_trash=True)
    await _set_up(hass)

    await _search(hass)

    assert paprika.recipes[uid]["name"] not in hass.states.get(LIST).attributes["recipes"]


async def test_recipe_list_comes_from_saved_library_at_setup(
    hass: HomeAssistant, hass_storage: dict[str, Any], paprika: FakePaprika
) -> None:
    hass_storage[STORAGE_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": STORAGE_KEY,
        "data": {"recipes": dict(paprika.recipes)},
    }

    await _set_up(hass)

    assert hass.states.get(LIST).state == str(len(paprika.recipes))


async def test_updating_recipe_list_catches_up_on_changes(
    hass: HomeAssistant, paprika: FakePaprika
) -> None:
    assert await async_setup_component(hass, "homeassistant", {})
    await _set_up(hass)
    await _search(hass)
    uid = next(iter(paprika.recipes))
    paprika.edit_recipe(uid, name="Zucchini Bread")

    await hass.services.async_call(
        "homeassistant", "update_entity", {"entity_id": LIST}, blocking=True
    )

    assert "Zucchini Bread" in hass.states.get(LIST).attributes["recipes"]
