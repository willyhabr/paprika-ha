"""Keep the recipe library fetched for searching, across restarts."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant.helpers.storage import Store

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .api import PaprikaApi, Recipe, RecipeID
    from .data import PaprikaConfigEntry

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
# Saves are batched: a burst of fetches writes the file once.
SAVE_DELAY = 30  # seconds


class LibraryStore:
    """Saves every recipe fetched for searching, so a restart doesn't fetch them all again.

    Fetching the whole library can take minutes, since Paprika serves recipes one
    request at a time and limits how fast they are asked for. Only recipes whose
    hash changed since are fetched after a restart.
    """

    def __init__(self, hass: HomeAssistant, entry: PaprikaConfigEntry, client: PaprikaApi):
        self._client = client
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}.library"
        )

    async def async_load(self) -> bool:
        """Give the client the saved recipes. True if there were any."""
        data = await self._store.async_load()
        recipes: dict[RecipeID, Recipe] = (data or {}).get("recipes") or {}
        if recipes:
            self._client.restore_library(recipes)
        return bool(recipes)

    async def async_get_all(self) -> dict[RecipeID, Recipe]:
        """Every recipe, fetching those that changed, then saving them."""
        try:
            return await self._client.get_all_recipes()
        finally:
            self._store.async_delay_save(self._data, SAVE_DELAY)

    async def async_refresh(self) -> None:
        """Catch up on recipes changed since they were saved; for a background task."""
        try:
            await self._client.refresh_status()
            await self.async_get_all()
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.warning("Could not refresh the recipe library: %s", err)

    def _data(self) -> dict[str, Any]:
        return {"recipes": self._client.library_snapshot()}
