"""Actions the Paprika integration offers."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
import voluptuous as vol

from .const import DOMAIN
from .search import search_recipes

if TYPE_CHECKING:
    from .api import Recipe
    from .data import PaprikaConfigEntry

_LOGGER = logging.getLogger(__name__)

SERVICE_SEARCH_RECIPES = "search_recipes"
SERVICE_SELECT_RECIPE = "select_recipe"
ATTR_QUERY = "query"
ATTR_LIMIT = "limit"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"
DEFAULT_LIMIT = 5
MAX_LIMIT = 20

# The recipe fields returned, as Paprika stores them.
RECIPE_FIELDS = (
    "uid",
    "name",
    "description",
    "ingredients",
    "directions",
    "notes",
    "servings",
    "prep_time",
    "cook_time",
    "total_time",
    "source",
    "source_url",
    "photo_url",
    "image_url",
)

SEARCH_RECIPES_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_QUERY): vol.All(cv.string, vol.Length(min=1)),
        vol.Optional(ATTR_LIMIT, default=DEFAULT_LIMIT): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=MAX_LIMIT)
        ),
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)

SELECT_RECIPE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_QUERY): vol.All(cv.string, vol.Length(min=1)),
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)


def _loaded_entries(hass: HomeAssistant, entry_id: str | None) -> list[PaprikaConfigEntry]:
    entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED and entry_id in (None, entry.entry_id)
    ]
    if not entries:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")
    return entries


def _response(recipe: Recipe) -> dict[str, Any]:
    return {field: recipe.get(field) for field in RECIPE_FIELDS}


async def _async_find(
    call: ServiceCall, query: str, limit: int
) -> list[tuple[PaprikaConfigEntry, Recipe]]:
    """Search every loaded account's recipes by name, best match first."""
    recipes: list[Recipe] = []
    owner: dict[int, PaprikaConfigEntry] = {}
    for entry in _loaded_entries(call.hass, call.data.get(ATTR_CONFIG_ENTRY_ID)):
        client = entry.runtime_data.client
        try:
            # A fresh status means a recipe added since the last poll is found.
            await client.refresh_status()
            library = (await entry.runtime_data.library.async_get_all()).values()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="cannot_connect"
            ) from err
        for recipe in library:
            owner[id(recipe)] = entry
            recipes.append(recipe)
    found = search_recipes(recipes, query, limit)
    _LOGGER.debug("Found %s recipes for %r", len(found), query)
    return [(owner[id(recipe)], recipe) for recipe in found]


async def _async_search_recipes(call: ServiceCall) -> ServiceResponse:
    found = await _async_find(call, call.data[ATTR_QUERY], call.data[ATTR_LIMIT])
    return {"recipes": [_response(recipe) for _, recipe in found]}


async def _async_select_recipe(call: ServiceCall) -> ServiceResponse:
    """Put the best match on the account's Selected recipe sensor."""
    query: str = call.data[ATTR_QUERY]
    found = await _async_find(call, query, 1)
    if not found:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="recipe_not_found",
            translation_placeholders={"query": query},
        )
    entry, recipe = found[0]
    try:
        # photo_url is a signed link that expires minutes after it is fetched (seen on a
        # live account), so a cached recipe's link is likely dead: fetch this one afresh.
        recipe = await entry.runtime_data.client.get_recipe(recipe["uid"])
    except (aiohttp.ClientError, TimeoutError) as err:
        _LOGGER.warning(
            "Could not refresh recipe %s, showing the saved copy: %s", recipe["uid"], err
        )
    if (sensor := entry.runtime_data.selected_recipe) is not None:
        sensor.select(recipe)
    if call.return_response:
        return {"recipe": _response(recipe)}
    return None


def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's actions."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEARCH_RECIPES,
        _async_search_recipes,
        schema=SEARCH_RECIPES_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SELECT_RECIPE,
        _async_select_recipe,
        schema=SELECT_RECIPE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
