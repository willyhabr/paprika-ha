"""The recipe picked with the Select recipe action, for dashboards to show."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.restore_state import RestoreEntity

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

# A state is at most 255 characters.
MAX_STATE_LENGTH = 255


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PaprikaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    sensor = PaprikaSelectedRecipe(entry)
    entry.runtime_data.selected_recipe = sensor
    async_add_entities([sensor])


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
