"""Tests for the paprika.search_recipes action, run through Home Assistant."""

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.paprika.const import DOMAIN

from .fake_paprika import EMAIL, TOKEN, FakePaprika

BANANA_BREAD = "ECA15BBD-8820-0529-6D99-66FF89DBFD03"


async def _set_up(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title=EMAIL, data={"token": TOKEN})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _search(hass: HomeAssistant, **data) -> dict:
    return await hass.services.async_call(
        DOMAIN, "search_recipes", data, blocking=True, return_response=True
    )


async def test_search_returns_matching_recipe(hass: HomeAssistant, paprika: FakePaprika) -> None:
    await _set_up(hass)

    response = await _search(hass, query="banana")

    assert [r["uid"] for r in response["recipes"]] == [BANANA_BREAD]
    recipe = response["recipes"][0]
    fixture = paprika.recipes[BANANA_BREAD]
    assert recipe["name"] == fixture["name"]
    assert recipe["ingredients"] == fixture["ingredients"]
    assert recipe["directions"] == fixture["directions"]
    assert recipe["photo_url"] == fixture["photo_url"]


async def test_search_with_no_match_returns_empty_list(hass: HomeAssistant) -> None:
    await _set_up(hass)

    response = await _search(hass, query="feijoada")

    assert response == {"recipes": []}


async def test_search_finds_recipe_added_since_last_poll(
    hass: HomeAssistant, paprika: FakePaprika
) -> None:
    await _set_up(hass)
    await _search(hass, query="banana")
    paprika.edit_recipe(BANANA_BREAD, name="Pão de Banana")

    response = await _search(hass, query="pao de banana")

    assert [r["name"] for r in response["recipes"]] == ["Pão de Banana"]


async def test_second_search_fetches_only_changed_recipes(
    hass: HomeAssistant, paprika: FakePaprika
) -> None:
    await _set_up(hass)
    await _search(hass, query="banana")
    paprika.requests.clear()

    await _search(hass, query="flapjacks")

    fetched = {p for p in paprika.paths() if p.startswith("sync/recipe/")}
    listed = {r["uid"] for r in paprika.data["recipes"]}
    # Only the listed recipes the fake can't serve are tried again.
    assert fetched == {f"sync/recipe/{uid}" for uid in listed - set(paprika.recipes)}


async def test_search_without_loaded_account_raises(hass: HomeAssistant) -> None:
    entry = await _set_up(hass)
    await hass.config_entries.async_unload(entry.entry_id)

    with pytest.raises(ServiceValidationError):
        await _search(hass, query="banana")


async def test_search_when_paprika_unreachable_raises(
    hass: HomeAssistant, paprika: FakePaprika
) -> None:
    await _set_up(hass)
    paprika.fail("sync/recipes", 500)

    with pytest.raises(HomeAssistantError):
        await _search(hass, query="banana")
