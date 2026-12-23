"""Binary sensor entity for Servat refrigerator door state."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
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
    async_add_entities([ServatDoorBinarySensor(coordinator)])


class ServatDoorBinarySensor(CoordinatorEntity[ServatCoordinator], BinarySensorEntity):
    """Reports whether the refrigerator door is currently open."""

    _attr_has_entity_name = True
    _attr_name = "Door"
    _attr_device_class = BinarySensorDeviceClass.DOOR

    def __init__(self, coordinator: ServatCoordinator) -> None:
        super().__init__(coordinator)
        device_id = coordinator.data["state"]["device_id"]
        self._attr_unique_id = f"{device_id}_door"

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data["state"].get("door_open", False))
