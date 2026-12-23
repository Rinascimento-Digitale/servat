"""Config flow for Servat Fridge (manual setup + Zeroconf auto-discovery)."""

from __future__ import annotations

from typing import Any, Dict, Optional

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ServatApiClient, ServatApiError
from .const import CONF_API_TOKEN, DEFAULT_PORT, DOMAIN


class ServatConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Servat Fridge."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered_host: Optional[str] = None
        self._discovered_port: int = DEFAULT_PORT
        self._discovered_id: Optional[str] = None
        self._discovered_name: str = "Servat Fridge"

    async def async_step_user(
        self, user_input: Optional[Dict[str, Any]] = None
    ) -> FlowResult:
        errors: Dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST]
            port = user_input[CONF_PORT]
            token = user_input.get(CONF_API_TOKEN, "")
            client = ServatApiClient(
                host=host,
                port=port,
                api_token=token,
                session=async_get_clientsession(self.hass),
            )
            try:
                info = await client.get_info()
            except ServatApiError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(info["device_id"])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=info.get("device_name", "Servat Fridge"),
                    data={CONF_HOST: host, CONF_PORT: port, CONF_API_TOKEN: token},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=self._discovered_host or ""): str,
                vol.Required(CONF_PORT, default=self._discovered_port): int,
                vol.Optional(CONF_API_TOKEN, default=""): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_zeroconf(self, discovery_info: Any) -> FlowResult:
        self._discovered_host = discovery_info.host
        self._discovered_port = discovery_info.port or DEFAULT_PORT
        props = discovery_info.properties or {}
        self._discovered_id = props.get("id") or discovery_info.name
        self._discovered_name = props.get("name") or "Servat Fridge"

        await self.async_set_unique_id(self._discovered_id)
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: self._discovered_host, CONF_PORT: self._discovered_port}
        )
        return await self.async_step_user()
