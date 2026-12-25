"""Shared polling and serial access for the Monoprice 6-Zone Amplifier."""
from __future__ import annotations

from collections.abc import Iterable
from contextlib import suppress
from dataclasses import asdict
from datetime import timedelta
import logging
from threading import RLock
from typing import Any

from pymonoprice import Monoprice, ZoneStatus, get_monoprice
from serialx import SerialException

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, SERIAL_ERRORS

_LOGGER = logging.getLogger(__name__)

ALL_UNITS = (1, 2, 3)
ZONES_PER_UNIT = 6
SCAN_INTERVAL = timedelta(seconds=10)

type MonopriceConfigEntry = ConfigEntry[MonopriceCoordinator]


def snapshot_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Return the storage of the zone snapshots of a config entry."""
    return Store(hass, 1, f"{DOMAIN}.{entry_id}.snapshots")


class MonopriceCoordinator(DataUpdateCoordinator[dict[int, ZoneStatus]]):
    """Read every zone in one place, and own the serial connection.

    The methods without an async_ prefix block and run in the executor.
    """

    config_entry: MonopriceConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: MonopriceConfigEntry, units: Iterable[int]
    ) -> None:
        """Initialize, without known units they are detected by the first poll."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=SCAN_INTERVAL,
        )
        self.units = tuple(sorted(units))
        self._port: str = entry.data[CONF_PORT]
        self._client: Monoprice | None = None
        self._closed = False
        self._lock = RLock()
        # Written under the lock, so a poll never brings back a state from
        # before a command that ran while it was reading.
        self._zones: dict[int, ZoneStatus] = {}
        self.bulk_units: set[int] = set()
        self.single_zone_units: set[int] = set()
        self._store = snapshot_store(hass, entry.entry_id)
        self._snapshots: dict[str, Any] = {}

    async def _async_setup(self) -> None:
        self._snapshots = await self._store.async_load() or {}

    async def _async_update_data(self) -> dict[int, ZoneStatus]:
        try:
            return await self.hass.async_add_executor_job(self._poll)
        except SERIAL_ERRORS as err:
            raise UpdateFailed(
                f"Error communicating with the amplifier at {self._port}: {err}"
            ) from err

    async def async_command(self, zone: int, method: str, *args: Any) -> None:
        """Run a method of the amplifier, then read back the zone it changed."""
        try:
            zones = await self.hass.async_add_executor_job(
                self._command, zone, method, args
            )
        except SERIAL_ERRORS as err:
            raise HomeAssistantError(
                f"Error controlling zone {zone} of the amplifier: {err}"
            ) from err
        self.async_set_updated_data(zones)

    async def async_set_do_not_disturb(self, zone: int, enable: bool) -> None:
        """Turn do not disturb of a zone on or off."""
        # pymonoprice only reads this setting
        request = f"<{zone}DT{int(enable):02}\r".encode()
        await self.async_command(zone, "_process_request", request)

    async def async_snapshot(self, zone: int) -> None:
        """Save the current state of a zone, also across restarts."""
        await self.async_command(zone, "zone_status", zone)
        if (status := self.data.get(zone)) is not None:
            self._snapshots[str(zone)] = asdict(status)
            await self._store.async_save(self._snapshots)

    async def async_restore(self, zone: int) -> None:
        """Restore the saved state of a zone."""
        if (snapshot := self._snapshots.get(str(zone))) is None:
            _LOGGER.warning("Zone %d has no snapshot to restore", zone)
            return
        await self.async_command(zone, "restore_zone", ZoneStatus(**snapshot))

    def close(self) -> None:
        """Close the connection for good."""
        self._closed = True
        self._disconnect()

    def _connect(self) -> Monoprice:
        if self._closed:
            raise SerialException("The connection is closed")
        if self._client is None:
            self._client = get_monoprice(self._port)
        return self._client

    def _disconnect(self) -> None:
        with self._lock:
            client, self._client = self._client, None
            if client is not None:
                # pymonoprice has no close(). The port is locked while open, so
                # reopening it can't wait for the client to be garbage collected.
                with suppress(*SERIAL_ERRORS):
                    client._port.close()  # noqa: SLF001

    def _command(self, zone: int, method: str, args: tuple) -> dict[int, ZoneStatus]:
        with self._lock:
            client = self._connect()
            getattr(client, method)(*args)
            if (status := client.zone_status(zone)) is not None:
                self._zones[zone] = status
            return dict(self._zones)

    def _poll(self) -> dict[int, ZoneStatus]:
        error: Exception | None = None
        detected = []
        for unit in self.units or ALL_UNITS:
            # Commands get their turn between the units
            with self._lock:
                try:
                    zones = self._read_unit(self._connect(), unit)
                except SERIAL_ERRORS as err:
                    error, zones = err, {}
                if zones:
                    detected.append(unit)
                    self._zones.update(zones)
                else:
                    self._zones = {
                        zone: status
                        for zone, status in self._zones.items()
                        if zone // 10 != unit
                    }
            if error is not None and not isinstance(error, TimeoutError):
                # The port is gone, the other units can't answer either
                detected = []
                break

        if not detected:
            with self._lock:
                self._zones = {}
                self._disconnect()
            raise error or SerialException("No zone answered")
        self.units = self.units or tuple(detected)
        return dict(self._zones)

    def _read_unit(self, client: Monoprice, unit: int) -> dict[int, ZoneStatus]:
        """Read all zones of a unit, with one request if the amplifier can."""
        if unit not in self.single_zone_units:
            try:
                statuses = client.all_zone_status(unit)
            except TimeoutError:
                if unit in self.bulk_units:
                    raise
                statuses = []
            if statuses:
                self.bulk_units.add(unit)
                return {status.zone: status for status in statuses}

        zones: dict[int, ZoneStatus] = {}
        for number in range(1, ZONES_PER_UNIT + 1):
            zone = unit * 10 + number
            if (status := client.zone_status(zone)) is None:
                break
            zones[zone] = status
        if zones and unit not in self.bulk_units:
            self.single_zone_units.add(unit)
        return zones
