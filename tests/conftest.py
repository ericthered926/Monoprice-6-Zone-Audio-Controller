"""Fixtures running the integration in a real Home Assistant core.

This doesn't use pytest-homeassistant-custom-component, which follows Home
Assistant releases with a delay, so new versions and betas can be tested.
"""
from pathlib import Path
import socket
import sys

from fake_amp import FakeAmp
import pytest

from homeassistant import bootstrap, config_entries, loader
from homeassistant.auth import auth_manager_from_config
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

sys.dont_write_bytecode = True
DOMAIN = "monoprice_custom"
ROOT = Path(__file__).parent.parent


@pytest.fixture(autouse=True)
def short_timeout(monkeypatch):
    """Don't wait the usual two seconds for an amplifier that is silent."""
    monkeypatch.setattr("pymonoprice.TIMEOUT", 0.3)


@pytest.fixture
def config_dir(tmp_path):
    (tmp_path / "custom_components").symlink_to(ROOT / "custom_components")
    return tmp_path


@pytest.fixture
def amp(config_dir):
    amp = FakeAmp(config_dir / "amp")
    amp.plug_in()
    yield amp
    amp.unplug()


@pytest.fixture
async def start_hass(config_dir):
    """Return a function starting Home Assistant, again to restart it."""
    running: list[HomeAssistant] = []

    async def stop() -> None:
        if running:
            hass = running.pop()
            # The port stays locked by this process otherwise
            for entry in hass.config_entries.async_loaded_entries(DOMAIN):
                await hass.config_entries.async_unload(entry.entry_id)
            await hass.async_stop(force=True)

    async def start() -> HomeAssistant:
        await stop()
        hass = HomeAssistant(str(config_dir))
        running.append(hass)
        hass.config.skip_pip = True
        loader.async_setup(hass)
        hass.config_entries = config_entries.ConfigEntries(hass, {})
        await bootstrap.async_load_base_functionality(hass)
        hass.auth = await auth_manager_from_config(hass, [{"type": "homeassistant"}], [])
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        http = {"server_host": ["127.0.0.1"], "server_port": port}
        assert await async_setup_component(hass, "homeassistant", {})
        assert await async_setup_component(hass, "http", {"http": http})
        if hass.config_entries.async_entries(DOMAIN):
            await async_setup_component(hass, DOMAIN, {})
        await hass.async_start()
        await hass.async_block_till_done()
        return hass

    yield start
    await stop()


@pytest.fixture
async def hass(start_hass):
    return await start_hass()


@pytest.fixture
def add_entry(hass, amp):
    """Return a function adding the integration through the user flow."""

    async def add():
        flow = hass.config_entries.flow
        result = await flow.async_init(DOMAIN, context={"source": "user"})
        result = await flow.async_configure(
            result["flow_id"],
            {"port": str(amp.port), "source_1": "Radio", "source_2": "TV"},
        )
        assert result["type"] == "create_entry", result
        await hass.async_block_till_done()
        return result["result"]

    return add


@pytest.fixture
async def entry(add_entry):
    return await add_entry()
