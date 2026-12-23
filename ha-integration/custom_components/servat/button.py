"""Button entity to trigger a manual Servat refrigerator snapshot."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ServatCoordinator
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: ServatCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([ServatCaptureButton(coordinator)])


class ServatCaptureButton(ButtonEntity):
    """Triggers an immediate manual snapshot on the Servat hub."""

    _attr_has_entity_name = True
    _attr_name = "Capture Snapshot"

    def __init__(self, coordinator: ServatCoordinator) -> None:
        self._coordinator = coordinator
        device_id = coordinator.data["state"]["device_id"]
        self._attr_unique_id = f"{device_id}_capture"

    async def async_press(self) -> None:
        await self._coordinator.client.trigger_capture()
        await self._coordinator.async_request_refresh()
