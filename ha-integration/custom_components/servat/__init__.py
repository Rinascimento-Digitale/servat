"""Home Assistant integration entry point for Servat Fridge."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any, Dict

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ServatApiClient, ServatApiError
from .const import CONF_API_TOKEN, DEFAULT_PORT, DOMAIN, PLATFORMS

LOGGER = logging.getLogger(__name__)


class ServatCoordinator(DataUpdateCoordinator[Dict[str, Any]]):
    """Polls state and inventory from a local Servat hub."""

    def __init__(self, hass: HomeAssistant, client: ServatApiClient) -> None:
        super().__init__(
            hass,
            LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=15),
        )
        self.client = client

    async def _async_update_data(self) -> Dict[str, Any]:
        try:
            state = await self.client.get_state()
            inventory = await self.client.get_inventory()
            return {"state": state, "inventory": inventory.get("items", [])}
        except ServatApiError as err:
            raise UpdateFailed(f"Error communicating with Servat hub: {err}") from err


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    session = async_get_clientsession(hass)
    client = ServatApiClient(
        host=entry.data[CONF_HOST],
        port=entry.data.get(CONF_PORT, DEFAULT_PORT),
        api_token=entry.data.get(CONF_API_TOKEN, ""),
        session=session,
    )
    coordinator = ServatCoordinator(hass, client)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok
