"""Tests of the integration in Home Assistant with an emulated amplifier."""
import json
from pathlib import Path
import re

from conftest import DOMAIN, ROOT
import pytest

from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er

RELEASE_1_2_3 = Path(__file__).parent / "fixtures/release_1_2_3"


def entity_id(hass, entry, domain, suffix):
    entity = er.async_get(hass).async_get_entity_id(
        domain, DOMAIN, f"{entry.entry_id}_{suffix}"
    )
    assert entity, suffix
    return entity


def state(hass, entry, domain, suffix):
    return hass.states.get(entity_id(hass, entry, domain, suffix))


def player(hass, entry, zone=11):
    return state(hass, entry, "media_player", zone)


async def call(hass, entry, service, zone=11, domain="media_player", **data):
    target = entity_id(hass, entry, "media_player", zone)
    await hass.services.async_call(
        domain, service, {"entity_id": target, **data}, blocking=True
    )


async def poll(hass, entry):
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


# Upgrade


async def test_upgrade_from_1_2_3_keeps_everything(config_dir, amp, start_hass):
    """The fixture was written by release 1.2.3, with renamed devices."""
    storage = config_dir / ".storage"
    storage.mkdir()
    before = {}
    for file in RELEASE_1_2_3.iterdir():
        content = file.read_text().replace("@PORT@", str(amp.port))
        (storage / file.name).write_text(content)
        before[file.name] = json.loads(content)["data"]
    devices = before["core.device_registry"]["devices"]
    entities = before["core.entity_registry"]["entities"]
    assert (len(devices), len(entities)) == (18, 126)
    assert ["monoprice_custom", 22] in [d["identifiers"][0] for d in devices]

    hass = await start_hass()

    (entry,) = hass.config_entries.async_entries(DOMAIN)
    assert entry.state is ConfigEntryState.LOADED
    assert {
        d.id: (d.name_by_user, d.identifiers)
        for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    } == {
        d["id"]: (
            d["name_by_user"],
            {(DOMAIN, f"{entry.entry_id}_{d['identifiers'][0][1]}")},
        )
        for d in devices
    }
    keys = ("entity_id", "unique_id", "device_id", "disabled_by")
    after = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert {
        tuple(getattr(e, key) for key in keys) for e in after if e.domain != "switch"
    } == {tuple(e[key] for key in keys) for e in entities}
    # Added in 1.3.1, disabled for the zones of a unit that isn't in use
    zones = {e["unique_id"]: e["disabled_by"] for e in entities}
    switches = {e.unique_id: e.disabled_by for e in after if e.domain == "switch"}
    assert len(switches) == 18
    for unique_id, disabled_by in switches.items():
        player_id = unique_id.removesuffix("_Do Not Disturb")
        assert (disabled_by is None) == (zones[player_id] is None), unique_id
    assert player(hass, entry, 22).state == "on"


# State and controls


async def test_states(hass, amp, entry):
    amp.zones[11] |= {"VO": 19, "CH": 2, "BS": 12, "DT": 1}
    await poll(hass, entry)
    zone = player(hass, entry)
    assert zone.state == "on"
    assert zone.attributes["volume_level"] == 0.5
    assert zone.attributes["source"] == zone.attributes["media_title"] == "TV"
    assert zone.attributes["source_list"] == ["Radio", "TV"]
    assert zone.attributes["sound_mode"] == "High Bass"
    assert state(hass, entry, "number", "11_Bass").state == "12"
    assert state(hass, entry, "sensor", "11_Keypad").state == "Connected"
    assert state(hass, entry, "sensor", "11_Do Not Disturb").state == "On"
    assert state(hass, entry, "sensor", "11_Public Anouncement").state == "Off"


@pytest.mark.parametrize(
    ("service", "data", "code", "value"),
    [
        ("turn_off", {}, "PR", 0),
        ("turn_on", {}, "PR", 1),
        ("volume_set", {"volume_level": 1}, "VO", 38),
        ("volume_up", {}, "VO", 11),
        ("volume_down", {}, "VO", 9),
        ("volume_mute", {"is_volume_muted": True}, "MU", 1),
        ("select_source", {"source": "TV"}, "CH", 2),
        ("select_sound_mode", {"sound_mode": "Low Bass"}, "BS", 3),
    ],
)
async def test_media_player_controls(hass, amp, entry, service, data, code, value):
    others = {zone: dict(status) for zone, status in amp.zones.items() if zone != 21}
    await call(hass, entry, service, 21, **data)
    assert amp.zones[21][code] == value
    assert {zone: amp.zones[zone] for zone in others} == others


@pytest.mark.parametrize(
    ("control", "code", "maximum"), [("Balance", "BL", 20), ("Bass", "BS", 14), ("Treble", "TR", 14)]
)
async def test_levels(hass, amp, entry, control, code, maximum):
    number = state(hass, entry, "number", f"11_{control}")
    assert (number.attributes["min"], number.attributes["max"]) == (0, maximum)
    await hass.services.async_call(
        "number", "set_value", {"entity_id": number.entity_id, "value": 4}, blocking=True
    )
    assert amp.zones[11][code] == 4

    # The service updates the slider at once
    service = f"set_{control.lower()}"
    await call(hass, entry, service, domain=DOMAIN, level=3)
    assert amp.zones[11][code] == 3
    assert state(hass, entry, "number", f"11_{control}").state == "3"

    # Without a level it is neutral
    await call(hass, entry, service, domain=DOMAIN)
    assert amp.zones[11][code] == maximum / 2


async def test_do_not_disturb(hass, amp, entry):
    others = {zone: dict(status) for zone, status in amp.zones.items() if zone != 21}
    switch = state(hass, entry, "switch", "21_Do Not Disturb")
    assert switch.state == "off"
    for service, value, sensor in (("turn_on", 1, "On"), ("turn_off", 0, "Off")):
        await hass.services.async_call(
            "switch", service, {"entity_id": switch.entity_id}, blocking=True
        )
        assert amp.zones[21]["DT"] == value
        assert hass.states.get(switch.entity_id).state == sensor.lower()
        assert state(hass, entry, "sensor", "21_Do Not Disturb").state == sensor
    assert {zone: amp.zones[zone] for zone in others} == others


async def test_unknown_bass_level_has_no_sound_mode(hass, amp, entry):
    await call(hass, entry, "set_bass", domain=DOMAIN, level=9)
    assert player(hass, entry).attributes.get("sound_mode") is None


async def test_snapshot_survives_restart(hass, amp, entry, start_hass):
    saved = dict(amp.zones[11])
    await call(hass, entry, "snapshot", domain=DOMAIN)
    hass = await start_hass()
    (entry,) = hass.config_entries.async_entries(DOMAIN)
    assert entry.state is ConfigEntryState.LOADED, entry.reason
    amp.zones[11] |= {"PR": 0, "VO": 30, "BS": 2, "CH": 5}
    await call(hass, entry, "restore", domain=DOMAIN)
    assert amp.zones[11] == saved
    # A zone without a snapshot is left alone
    await call(hass, entry, "restore", 12, domain=DOMAIN)


# Polling


async def test_one_request_per_unit(hass, amp, entry):
    amp.requests.clear()
    await poll(hass, entry)
    assert dict(amp.requests) == {"?10": 1, "?20": 1}


async def test_amplifier_without_unit_requests(hass, amp, add_entry):
    amp.bulk = False
    entry = await add_entry()
    assert player(hass, entry, 26).state == "on"
    amp.requests.clear()
    await poll(hass, entry)
    assert sum(amp.requests.values()) == 12


async def test_single_unit(hass, amp, add_entry):
    amp.units = (1,)
    entry = await add_entry()
    assert player(hass, entry, 16).state == "on"
    registry = er.async_get(hass)
    expansion = registry.async_get(entity_id(hass, entry, "media_player", 21))
    assert expansion.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    amp.requests.clear()
    await poll(hass, entry)
    assert dict(amp.requests) == {"?10": 1}


# Failures


async def test_silent_amplifier(hass, amp, entry):
    amp.silent_units = {1, 2}
    with pytest.raises(HomeAssistantError):
        await call(hass, entry, "turn_off")
    await poll(hass, entry)
    assert player(hass, entry).state == "unavailable"
    assert state(hass, entry, "number", "11_Bass").state == "unavailable"

    amp.silent_units = set()
    await poll(hass, entry)
    assert player(hass, entry).state == "on"


async def test_silent_expansion_unit(hass, amp, entry):
    amp.silent_units = {2}
    await poll(hass, entry)
    assert player(hass, entry, 11).state == "on"
    assert player(hass, entry, 21).state == "unavailable"
    amp.silent_units = set()
    await poll(hass, entry)
    assert player(hass, entry, 21).state == "on"


async def test_reconnects_after_unplugging(hass, amp, entry):
    amp.unplug()
    await poll(hass, entry)
    assert player(hass, entry).state == "unavailable"
    await poll(hass, entry)
    amp.plug_in()
    await poll(hass, entry)
    assert player(hass, entry).state == "on"
    await call(hass, entry, "turn_off")
    assert amp.zones[11]["PR"] == 0


async def test_retries_setup_without_port(hass, amp, entry):
    amp.unplug()
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    amp.plug_in()
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED


# Flows


async def test_user_flow_without_amplifier(hass, config_dir):
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": "user"})
    result = await flow.async_configure(
        result["flow_id"], {"port": str(config_dir / "missing")}
    )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_options(hass, amp, entry):
    options = hass.config_entries.options
    for name in ("Vinyl", "Tuner"):
        result = await options.async_init(entry.entry_id)
        await options.async_configure(result["flow_id"], {"source_1": name})
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert player(hass, entry).attributes["source_list"] == [name]


async def test_reconfigure_port(hass, amp, entry, config_dir):
    entities = set(er.async_get(hass).entities)
    alias = config_dir / "by-id"
    alias.symlink_to(amp.port)
    flow = hass.config_entries.flow
    context = {"source": "reconfigure", "entry_id": entry.entry_id}

    result = await flow.async_init(DOMAIN, context=context)
    result = await flow.async_configure(
        result["flow_id"], {"port": str(config_dir / "missing")}
    )
    assert result["errors"] == {"base": "cannot_connect"}
    assert entry.state is ConfigEntryState.LOADED

    result = await flow.async_configure(result["flow_id"], {"port": str(alias)})
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data["port"] == entry.title == str(alias)
    assert entry.data["sources"] == {"1": "Radio", "2": "TV"}
    assert player(hass, entry).state == "on"
    assert set(er.async_get(hass).entities) == entities


# Everything else


async def test_diagnostics(hass, amp, entry):
    from custom_components.monoprice_custom.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    result = json.loads(
        json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    )
    assert result["connected"] is True
    assert result["units"] == [1, 2]
    assert len(result["zones"]) == 12
    assert result["zones"]["11"]["volume"] == 10


@pytest.mark.parametrize("disable", [True, False])
async def test_diagnostics_without_connection(hass, amp, entry, disable):
    from custom_components.monoprice_custom.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    if disable:
        await hass.config_entries.async_set_disabled_by(
            entry.entry_id, ConfigEntryDisabler.USER
        )
        assert entry.state is ConfigEntryState.NOT_LOADED
    else:
        amp.unplug()
        await hass.config_entries.async_reload(entry.entry_id)
        assert entry.state is ConfigEntryState.SETUP_RETRY

    result = json.loads(
        json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    )
    assert result["data"]["port"] == str(amp.port)
    assert result["connected"] is False
    assert (result["last_error"] is None) == disable


async def test_no_warnings(hass, amp, entry, caplog):
    """Home Assistant logs a warning when deprecated features are used."""
    await hass.config_entries.async_reload(entry.entry_id)
    records = [
        record.getMessage()
        for record in [*caplog.get_records("setup"), *caplog.get_records("call")]
        if record.levelname in ("WARNING", "ERROR") and DOMAIN in record.getMessage()
    ]
    # Logged for every custom integration
    assert [r for r in records if "has not been tested by Home Assistant" not in r] == []


def test_english_translation_matches_strings():
    base = ROOT / "custom_components" / DOMAIN

    def keys(node, path=""):
        if not isinstance(node, dict):
            return {path}
        return set().union(*(keys(v, f"{path}.{k}") for k, v in node.items()))

    strings = json.loads((base / "strings.json").read_text())
    english = (base / "translations/en.json").read_text()
    assert keys(strings) == keys(json.loads(english))
    # Custom integrations can't use references to other strings
    assert not re.search(r"\[%key", english)
