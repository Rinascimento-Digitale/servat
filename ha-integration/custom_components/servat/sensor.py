"""Inventory sensor entity for Servat Fridge."""

from __future__ import annotations

from typing import Any, Dict

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ServatCoordinator
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: ServatCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([ServatInventorySensor(coordinator)])


class ServatInventorySensor(CoordinatorEntity[ServatCoordinator], SensorEntity):
    """Exposes tracked item count and full inventory list as attributes."""

    _attr_has_entity_name = True
    _attr_name = "Inventory"
    _attr_native_unit_of_measurement = "items"

    def __init__(self, coordinator: ServatCoordinator) -> None:
        super().__init__(coordinator)
        device_id = coordinator.data["state"]["device_id"]
        self._attr_unique_id = f"{device_id}_inventory"

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.get("inventory", []))

    @property
    def extra_state_attributes(self) -> Dict[str, Any]:
        return {
            "items": self.coordinator.data.get("inventory", []),
            "last_event": self.coordinator.data["state"].get("last_event"),
            "vlm_enabled": self.coordinator.data["state"].get("vlm_enabled", False),
        }
