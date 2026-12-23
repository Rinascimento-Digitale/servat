"""Async HTTP client for a local Servat Fridge Hub."""

from __future__ import annotations

from typing import Any, Dict, Optional

import aiohttp


class ServatApiError(Exception):
    """Raised when communication with a Servat hub fails."""


class ServatApiClient:
    """Talks to a Servat hub over the local LAN."""

    def __init__(
        self,
        host: str,
        port: int = 8088,
        api_token: str = "",
        session: Optional[aiohttp.ClientSession] = None,
    ) -> None:
        self._base_url = f"http://{host}:{port}"
        self._api_token = api_token
        self._session = session
        self._owns_session = session is None

    def _headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {}
        if self._api_token:
            headers["Authorization"] = f"Bearer {self._api_token}"
        return headers

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._owns_session and self._session is not None:
            await self._session.close()
            self._session = None

    async def _get_json(self, path: str) -> Dict[str, Any]:
        session = await self._ensure_session()
        try:
            async with session.get(
                f"{self._base_url}{path}",
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status >= 400:
                    raise ServatApiError(f"HTTP {resp.status} for {path}")
                return await resp.json()
        except aiohttp.ClientError as err:
            raise ServatApiError(str(err)) from err

    async def get_info(self) -> Dict[str, Any]:
        return await self._get_json("/api/v1/info")

    async def get_state(self) -> Dict[str, Any]:
        return await self._get_json("/api/v1/state")

    async def get_inventory(self) -> Dict[str, Any]:
        return await self._get_json("/api/v1/inventory")

    async def get_snapshot(self) -> bytes:
        session = await self._ensure_session()
        try:
            async with session.get(
                f"{self._base_url}/api/v1/snapshot.jpg",
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status >= 400:
                    raise ServatApiError(f"HTTP {resp.status} for snapshot")
                return await resp.read()
        except aiohttp.ClientError as err:
            raise ServatApiError(str(err)) from err

    async def trigger_capture(self) -> Dict[str, Any]:
        session = await self._ensure_session()
        try:
            async with session.post(
                f"{self._base_url}/api/v1/capture",
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status >= 400:
                    raise ServatApiError(f"HTTP {resp.status} for capture")
                return await resp.json()
        except aiohttp.ClientError as err:
            raise ServatApiError(str(err)) from err
