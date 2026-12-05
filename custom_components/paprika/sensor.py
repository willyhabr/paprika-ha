"""The recipe picked with the Select recipe action, for dashboards to show."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant.components.sensor import SensorEntity
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .search import normalize

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .api import Recipe
    from .data import PaprikaConfigEntry

# The recipe fields kept as attributes, as Paprika stores them.
RECIPE_ATTRIBUTES = (
    "uid",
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
)


def _sort_key(name: str) -> str:
    """Sort ignoring case, accents and leading punctuation, so "*Bolo*" sorts under B."""
    return re.sub(r"^\W+", "", normalize(name))


# A state is at most 255 characters.
MAX_STATE_LENGTH = 255


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PaprikaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    sensor = PaprikaSelectedRecipe(entry)
    entry.runtime_data.selected_recipe = sensor
    async_add_entities([sensor, PaprikaRecipeList(entry)])


class PaprikaSelectedRecipe(SensorEntity, RestoreEntity):
    """The recipe last picked with paprika.select_recipe: its name, and the rest as attributes.

    It holds no data of its own until a recipe is picked, and keeps the last one
    across restarts. A recipe's text can be long, so it is left out of the recorder.
    """

    _attr_has_entity_name = False
    _attr_icon = "mdi:chef-hat"
    _unrecorded_attributes = frozenset(RECIPE_ATTRIBUTES)

    def __init__(self, entry: PaprikaConfigEntry) -> None:
        self._attr_unique_id = f"{entry.title}_selected_recipe"
        self._attr_name = "Paprika selected recipe"
        self._attr_native_value: str | None = None
        self._attr_extra_state_attributes: dict[str, Any] = {}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None and last.state not in (
            "unknown",
            "unavailable",
        ):
            self._attr_native_value = last.state
            self._attr_extra_state_attributes = {
                key: last.attributes.get(key) for key in RECIPE_ATTRIBUTES
            }
            self._attr_entity_picture = last.attributes.get("photo_url")

    def select(self, recipe: Recipe) -> None:
        """Show this recipe."""
        self._attr_native_value = (recipe.get("name") or "")[:MAX_STATE_LENGTH]
        self._attr_extra_state_attributes = {key: recipe.get(key) for key in RECIPE_ATTRIBUTES}
        self._attr_entity_picture = recipe.get("photo_url")
        self.async_write_ha_state()


class PaprikaRecipeList(SensorEntity):
    """How many recipes the account has, with their names, for a dashboard to list.

    It mirrors the library fetched for searching, so it stays unknown until a first
    search. Updating the entity (homeassistant.update_entity) catches up on recipes
    changed in Paprika. The names are left out of the recorder.
    """

    _attr_has_entity_name = False
    _attr_icon = "mdi:book-open-page-variant"
    _attr_should_poll = False
    _attr_native_unit_of_measurement = "recipes"
    _unrecorded_attributes = frozenset({"recipes"})

    def __init__(self, entry: PaprikaConfigEntry) -> None:
        self._library = entry.runtime_data.library
        self._attr_unique_id = f"{entry.title}_recipes"
        self._attr_name = "Paprika recipes"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._library.add_listener(self._library_changed))
        self._refresh_from_library()

    @callback
    def _library_changed(self) -> None:
        self._refresh_from_library()
        self.async_write_ha_state()

    def _refresh_from_library(self) -> None:
        recipes = [r for r in self._library.recipes() if not r.get("in_trash")]
        if not recipes:
            self._attr_native_value = None
            self._attr_extra_state_attributes = {}
            return
        names = sorted((r.get("name") or "" for r in recipes), key=_sort_key)
        self._attr_native_value = len(names)
        self._attr_extra_state_attributes = {"recipes": [n for n in names if n]}

    async def async_update(self) -> None:
        """Catch up on recipes changed in Paprika; the library tells this entity when done."""
        try:
            await self._library.async_update()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="cannot_connect"
            ) from err
