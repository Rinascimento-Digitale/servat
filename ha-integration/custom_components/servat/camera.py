"""Camera entity exposing the latest Servat refrigerator snapshot."""

from __future__ import annotations

from typing import Optional

from homeassistant.components.camera import Camera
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
    async_add_entities([ServatFridgeCamera(coordinator, entry)])


class ServatFridgeCamera(Camera):
    """Displays the most recent fridge shelf snapshot."""

    _attr_has_entity_name = True
    _attr_name = "Fridge View"

    def __init__(self, coordinator: ServatCoordinator, entry: ConfigEntry) -> None:
        super().__init__()
        self._coordinator = coordinator
        device_id = coordinator.data["state"]["device_id"]
        self._attr_unique_id = f"{device_id}_camera"

    async def async_camera_image(
        self, width: Optional[int] = None, height: Optional[int] = None
    ) -> Optional[bytes]:
        return await self._coordinator.client.get_snapshot()
