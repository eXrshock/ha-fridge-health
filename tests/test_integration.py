"""Tests of the integration in Home Assistant. Run with: pytest"""

from datetime import timedelta
from http import HTTPStatus
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.helpers.translation import async_get_translations
from homeassistant.loader import async_get_integration
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.fridge_health.const import ALERTS, DOMAIN
from custom_components.fridge_health.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.fridge_health.logic import Assessment

BRAND = Path(__file__).parents[1] / "custom_components" / DOMAIN / "brand"

DATA = {
    "power": "sensor.power",
    "energy": "sensor.energy",
    "room": "sensor.room",
    "fridge_temp": "sensor.fridge",
    "freezer_temp": "sensor.freezer",
    "fridge_door": "binary_sensor.fridge",
}


def set_states(
    hass: HomeAssistant, power: str = "75", energy: str = "100000", door: str = "off"
) -> None:
    """Set the states of the source entities."""
    for name, value, unit, device_class in (
        ("power", power, "W", "power"),
        ("energy", energy, "Wh", "energy"),
        ("room", "21", "°C", "temperature"),
        ("fridge", "5", "°C", "temperature"),
        ("freezer", "-20", "°C", "temperature"),
    ):
        hass.states.async_set(
            f"sensor.{name}",
            value,
            {"unit_of_measurement": unit, "device_class": device_class},
        )
    hass.states.async_set("binary_sensor.fridge", door, {"device_class": "door"})


@pytest.fixture
async def entry(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> MockConfigEntry:
    """Set up an appliance."""
    # Not close to midnight or to the next minute, whenever the tests run
    freezer.move_to(dt_util.now().replace(hour=12, minute=0, second=1, microsecond=0))
    set_states(hass)
    entry = MockConfigEntry(
        domain=DOMAIN, title="Fridge", data=DATA, options={"notify": ["mobile_app_a"]}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def value(hass: HomeAssistant, key: str) -> str:
    """Return the state of the entity with a translation key."""
    for entity in er.async_get(hass).entities.values():
        if entity.platform == DOMAIN and entity.translation_key == key:
            return hass.states.get(entity.entity_id).state
    raise KeyError(key)


async def test_user_flow(hass: HomeAssistant) -> None:
    """Test the setup and that a sensor is not used twice."""
    set_states(hass)
    for expected in ("create_entry", "abort"):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        assert result["type"] == "form"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "Kitchen", **DATA}
        )
        assert result["type"] == expected
        await hass.async_block_till_done()
    assert result["reason"] == "already_configured"
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert (entry.title, entry.data) == ("Kitchen", DATA)


async def test_reconfigure(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test that optional sensors can be removed."""
    result = await entry.start_reconfigure_flow(hass)
    data = {key: DATA[key] for key in ("power", "energy", "room")}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], data)
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data == data
    assert entry.state is ConfigEntryState.LOADED


async def test_shared_door(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test one contact for both doors."""
    result = await entry.start_reconfigure_flow(hass)
    data = {key: DATA[key] for key in DATA if key != "fridge_door"}
    data["shared_door"] = "binary_sensor.fridge"
    await hass.config_entries.flow.async_configure(result["flow_id"], data)
    await hass.async_block_till_done()
    for door in ("on", "off", "on", "off"):
        set_states(hass, door=door)
        await hass.async_block_till_done()
    assert value(hass, "openings_today") == "2"


async def test_options(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test the limits."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    options = {
        "notify": ["mobile_app_a"],
        "alerts": ["door"],
        "door_minutes": 5,
        "fridge_limit": 10,
        "freezer_limit": -10,
        "warm_minutes": 60,
        "sensor_minutes": 60,
        "notice": 40,
        "warning": 30,
        "threshold": 30,
        "correction": 9,
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], options
    )
    assert result["errors"] == {"warning": "warning_too_low"}
    options["notice"] = 20
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], options
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.runtime_data.calc.notice == 20


async def test_live_values(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test values that change during the day."""
    freezer.tick(60)
    async_fire_time_changed(hass)
    set_states(hass, energy="100500", door="on")
    await hass.async_block_till_done()
    assert value(hass, "compressor") == "on"
    assert float(value(hass, "energy_today")) == 0.5
    assert value(hass, "fridge_openings_today") == "1"
    assert float(value(hass, "runtime_today")) > 0
    assert value(hass, "condition") == "learning"

    set_states(hass, power="0")
    await hass.async_block_till_done()
    assert value(hass, "compressor") == "off"
    set_states(hass, power="unavailable")
    await hass.async_block_till_done()
    assert value(hass, "compressor") == "unavailable"


async def test_assessment_and_notifications(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test the entities and messages for finished days."""
    calls = async_mock_service(hass, "notify", "mobile_app_a")
    monitor = entry.runtime_data
    start = dt_util.now().date() - timedelta(days=60)
    monitor.calc.start = (start - timedelta(days=1)).isoformat()
    number = 0

    async def add_days(count: int, kwh: float, cold: float = 0, duty: float = 33):
        nonlocal number
        for _ in range(count):
            monitor.calc.add_record(
                {
                    "date": (start + timedelta(days=number)).isoformat(),
                    "valid": True,
                    "point": None,
                    "defrosted": False,
                    "kwh": kwh,
                    "room": 21,
                    "duty": duty,
                    "watts": 75,
                    "starts": 8,
                    "openings": 20,
                    "open_minutes": 10,
                    "freezer_rate": 1.6,
                    "fridge_rate": 0.4,
                    "fridge_mean": 7 - cold,
                    "fridge_min": 6.5 - cold,
                    "freezer_mean": -19 - cold,
                    "freezer_min": -20 - cold,
                }
            )
            number += 1
        monitor._assess()
        monitor._update_entities()
        await hass.async_block_till_done()
        return value(hass, "condition"), value(hass, "cause"), value(hass, "problem")

    assert await add_days(11, 0.65) == ("learning", "none", "unknown")
    assert await add_days(1, 0.65) == ("good", "none", "off")
    assert value(hass, "preliminary") == "on"
    assert await add_days(9, 0.65) == ("good", "none", "off")
    assert value(hass, "preliminary") == "off"
    assert await add_days(7, 0.8, duty=41) == ("notice", "ice_or_condenser", "on")
    assert await add_days(7, 0.9, duty=46) == ("warning", "ice_or_condenser", "on")
    assert len(calls) == 2
    # A further day with the same condition sends nothing
    await add_days(1, 0.9, duty=46)
    assert len(calls) == 2
    assert await add_days(3, 1.0, cold=4, duty=50) == ("learning", "none", "unknown")
    assert "colder" in calls[2].data["message"]
    await add_days(3, 0.65)
    assert await add_days(3, 0.9, cold=-3, duty=50) == (
        "warning",
        "poor_cooling",
        "on",
    )


async def test_preliminary_notifications(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test that a preliminary notice is not sent, but a warning is."""
    calls = async_mock_service(hass, "notify", "mobile_app_a")
    monitor = entry.runtime_data
    for condition, count in (("notice", 0), ("warning", 1)):
        monitor.calc.assess = lambda condition=condition: Assessment(
            condition, "ice_or_condenser", 35, 12, preliminary=True
        )
        monitor._assess()
        await hass.async_block_till_done()
        assert len(calls) == count
    assert "not final" in calls[0].data["message"]


async def test_new_reference(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test the button."""
    entity_id = next(
        entity.entity_id
        for entity in er.async_get(hass).entities.values()
        if entity.translation_key == "new_reference"
    )
    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )
    assert entry.runtime_data.calc.events[-1]["type"] == "new_reference"


async def test_data_is_kept(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test that a reload keeps the data and a removal deletes it."""
    set_states(hass, energy="100500")
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert float(value(hass, "energy_today")) == 0.5
    json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()


async def test_missing_sensor(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test the repair issue for a deleted sensor."""
    issues = ir.async_get(hass)
    hass.states.async_remove("sensor.room")
    for _ in range(61):
        freezer.tick(60)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert len(issues.issues) == 1
    set_states(hass)
    freezer.tick(60)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert not issues.issues


async def test_icon(hass: HomeAssistant, hass_client: ClientSessionGenerator) -> None:
    """Test that Home Assistant serves the icon of the integration."""
    assert await async_setup_component(hass, "brands", {})
    client = await hass_client()
    for image in ("icon.png", "icon@2x.png", "logo.png", "dark_logo.png"):
        response = await client.get(
            f"/api/brands/integration/{DOMAIN}/{image}?placeholder=no"
        )
        assert response.status == HTTPStatus.OK
        assert await response.read() == (BRAND / image).read_bytes()


async def test_impossible_values(
    hass: HomeAssistant, entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    """Test that impossible values and units cause no errors."""
    calc = entry.runtime_data.calc
    units = {"sensor.power": "W", "sensor.energy": "kWh"}
    for state in ("unknown", "", "abc", "nan", "inf", "-inf", "-5", "1e400", "9999999"):
        for entity_id in DATA.values():
            for unit in ("nonsense", None, units.get(entity_id, "°C")):
                hass.states.async_set(entity_id, state, {"unit_of_measurement": unit})
                await hass.async_block_till_done()
            hass.states.async_remove(entity_id)
            await hass.async_block_till_done()
    assert calc.day.kwh == 0
    calc.advance(dt_util.now() + timedelta(days=1))
    entry.runtime_data._assess()
    json.dumps(calc.dump(), allow_nan=False)
    assert not [record for record in caplog.records if record.levelname == "ERROR"]


async def test_door_and_temperature_alerts(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test the messages for an open door and a warm freezer."""
    calls = async_mock_service(hass, "notify", "mobile_app_a")

    async def wait(minutes: int) -> None:
        for _ in range(minutes):
            freezer.tick(60)
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    # Short openings are fine
    set_states(hass, door="on")
    await wait(4)
    set_states(hass)
    await wait(4)
    assert not calls
    set_states(hass, door="on")
    await wait(6)
    assert value(hass, "door_open_too_long") == "on"
    assert len(calls) == 1
    assert "5 minutes" in calls[0].data["message"]
    assert calls[0].data["data"]["priority"] == "high"
    set_states(hass)
    await hass.async_block_till_done()
    assert value(hass, "door_open_too_long") == "off"
    assert calls[1].data["message"] == "clear_notification"
    assert float(value(hass, "open_today")) == pytest.approx(10, abs=1)

    attributes = {"unit_of_measurement": "°C"}
    hass.states.async_set("sensor.freezer", "-5", attributes)
    await wait(59)
    assert len(calls) == 2
    await wait(2)
    assert value(hass, "freezer_too_warm") == "on"
    assert value(hass, "fridge_too_warm") == "off"
    assert "-5" in calls[2].data["message"]
    # The alert goes on while the sensor is unavailable, also after a restart
    hass.states.async_set("sensor.freezer", "unavailable")
    await hass.async_block_till_done()
    assert value(hass, "freezer_too_warm") == "on"
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert value(hass, "freezer_too_warm") == "on"
    assert len(calls) == 3
    hass.states.async_set("sensor.freezer", "-18", attributes)
    await hass.async_block_till_done()
    assert value(hass, "freezer_too_warm") == "off"
    assert calls[3].data["message"] == "clear_notification"


async def test_alerts_can_be_turned_off(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test that the entity works without a message."""
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "alerts": []}
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    calls = async_mock_service(hass, "notify", "mobile_app_a")
    set_states(hass, door="on")
    for _ in range(7):
        freezer.tick(60)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert value(hass, "door_open_too_long") == "on"
    assert not calls
    set_states(hass)
    await hass.async_block_till_done()
    assert not calls


async def test_unreachable_sensor(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test the message for sensors that are not reachable."""
    calls = async_mock_service(hass, "notify", "mobile_app_a")

    async def wait(minutes: int) -> None:
        for _ in range(minutes):
            freezer.tick(60)
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    hass.states.async_set("sensor.freezer", "unavailable", {"friendly_name": "Ice"})
    await wait(59)
    assert not calls
    await wait(3)
    assert len(calls) == 1
    assert calls[0].data["message"].startswith("Ice. A compartment")
    assert value(hass, "sensor_unreachable") == "on"
    hass.states.async_set("binary_sensor.fridge", "unavailable")
    await wait(62)
    assert len(calls) == 2
    assert "door" in calls[1].data["message"]
    set_states(hass)
    await hass.async_block_till_done()
    assert calls[-1].data["message"] == "clear_notification"
    assert value(hass, "sensor_unreachable") == "off"


async def test_migration(hass: HomeAssistant) -> None:
    """Test that a new kind of message is turned on for existing entries."""
    set_states(hass)
    entry = MockConfigEntry(
        domain=DOMAIN, data=DATA, options={"alerts": ["door"]}, minor_version=1
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.options["alerts"] == ["door", "sensor"]
    assert entry.minor_version == 2


@pytest.mark.parametrize("language", ["de", "en"])
async def test_options_are_translated(hass: HomeAssistant, language: str) -> None:
    """Test that every message kind has a label."""
    texts = await async_get_translations(hass, language, "selector", [DOMAIN])
    for alert in ALERTS:
        assert texts[f"component.{DOMAIN}.selector.alerts.options.{alert}"]


async def test_option_labels(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test that the labels do not depend on the cache of the frontend."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    field = next(
        value for key, value in result["data_schema"].schema.items() if key == "alerts"
    )
    labels = {item["value"]: item["label"] for item in field.config["options"]}
    assert list(labels) == ALERTS
    assert labels["door"] == "Door is open"


async def test_card(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientSessionGenerator,
) -> None:
    """Test that the card is loaded and gets what it needs."""
    integration = await async_get_integration(hass, DOMAIN)
    url = f"/{DOMAIN}/fridge-health-card.js"
    assert f"{url}?v={integration.version}" in hass.data[DATA_EXTRA_MODULE_URL].urls
    response = await (await hass_client()).get(url)
    assert response.status == HTTPStatus.OK
    assert "javascript" in response.headers["Content-Type"]

    entity = next(
        entity
        for entity in er.async_get(hass).entities.values()
        if entity.platform == DOMAIN and entity.translation_key == "condition"
    )
    attributes = hass.states.get(entity.entity_id).attributes
    assert attributes["sources"] == {
        key: entity_id for key, entity_id in DATA.items() if key != "room"
    }
    assert (attributes["learning_day"], attributes["learning_total"]) == (0, 12)
    assert (attributes["notice_limit"], attributes["warning_limit"]) == (15, 30)


@pytest.mark.parametrize("extra", [{}, {"field_of_a_newer_version": 1}])
async def test_update_keeps_learned_data(
    hass: HomeAssistant, hass_storage: dict[str, Any], extra: dict[str, int]
) -> None:
    """Test that data stored by an old version survives an update.

    Never change the stored file. If this fails, the new version needs a migration.
    """
    old = json.loads((Path(__file__).parent / "data/storage_0.2.0.json").read_text())
    old["calculator"]["day"].update(extra)
    set_states(hass)
    entry = MockConfigEntry(domain=DOMAIN, title="Fridge", data=DATA, minor_version=1)
    entry.add_to_hass(hass)
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {
        "version": 2,
        "minor_version": 1,
        "key": key,
        "data": json.loads(json.dumps(old)),
    }
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    days = old["calculator"]["records"]
    assert len(days) == 24
    assert entry.runtime_data.calc.records[: len(days)] == days
    assert entry.runtime_data.calc.references == old["calculator"]["references"]
    assert value(hass, "condition") == "good"

    # It is also saved again
    assert await hass.config_entries.async_unload(entry.entry_id)
    saved = hass_storage[key]["data"]["calculator"]
    assert saved["records"][: len(days)] == days
    assert saved["references"] == old["calculator"]["references"]


async def test_saved_on_shutdown(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_storage: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that a restart does not lose the time since the last save."""
    freezer.tick(240)
    set_states(hass, energy="100400")
    await hass.async_block_till_done()
    hass.set_state(CoreState.final_write)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await hass.async_block_till_done()
    day = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]["calculator"]["day"]
    assert day["kwh"] == pytest.approx(0.4)
    assert day["known_s"] == pytest.approx(240, abs=2)


async def test_other_meter(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test that the readings of two meters are not compared."""
    hass.states.async_set(
        "sensor.other", "102", {"unit_of_measurement": "kWh", "device_class": "energy"}
    )
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**DATA, "energy": "sensor.other"}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert float(value(hass, "energy_today")) == 0


async def test_removed_sensor_ends_alert(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test that an alert ends if its sensor is not used any more."""
    calls = async_mock_service(hass, "notify", "mobile_app_a")
    entry.runtime_data.alerts.add("freezer_warm")
    result = await entry.start_reconfigure_flow(hass)
    data = {key: value for key, value in DATA.items() if key != "freezer_temp"}
    await hass.config_entries.flow.async_configure(result["flow_id"], data)
    await hass.async_block_till_done()
    assert not entry.runtime_data.alerts
    assert [call.data["message"] for call in calls] == ["clear_notification"]


@pytest.mark.parametrize(
    "doors",
    [
        {"shared_door": "binary_sensor.fridge"},
        {"freezer_door": "binary_sensor.fridge"},
    ],
)
async def test_door_is_not_counted_twice(
    hass: HomeAssistant, entry: MockConfigEntry, doors: dict[str, str]
) -> None:
    """Test the error for contacts that would count an opening twice."""
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**DATA, **doors}
    )
    assert result["errors"] == {"shared_door": "door_twice"}
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Other", **DATA, "power": "sensor.other", **doors}
    )
    assert result["errors"] == {"shared_door": "door_twice"}


async def test_reconfigure_to_used_sensor(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test that two appliances cannot share a plug."""
    other = MockConfigEntry(domain=DOMAIN, data={**DATA, "power": "sensor.other"})
    other.add_to_hass(hass)
    result = await other.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["reason"] == "already_configured"


async def test_no_repeated_messages(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test that a consumption close to a limit does not send a message every day."""
    calls = async_mock_service(hass, "notify", "mobile_app_a")
    monitor = entry.runtime_data

    async def assess(condition: str, extra: float) -> None:
        with patch.object(
            monitor.calc,
            "assess",
            return_value=Assessment(condition, "ice_or_condenser", extra, 21),
        ):
            monitor._assess()
        await hass.async_block_till_done()

    for condition, extra in (("notice", 16), ("good", 14), ("notice", 16)):
        await assess(condition, extra)
    assert len(calls) == 1
    for condition, extra in (("warning", 31), ("notice", 29), ("warning", 31)):
        await assess(condition, extra)
    assert len(calls) == 2
    await assess("good", 8)
    assert calls[2].data["message"] == "clear_notification"
    await assess("notice", 16)
    assert len(calls) == 4

    # Defrosting did not help
    monitor.calc.new_events.append({"type": "defrosted", "date": "2026-01-01"})
    await assess("notice", 16)
    assert len(calls) == 5


async def test_failed_message(
    hass: HomeAssistant, entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    """Test that a phone that cannot be reached only leads to a log entry."""

    async def fail(_: ServiceCall) -> None:
        raise HomeAssistantError("no connection")

    hass.services.async_register("notify", "mobile_app_a", fail)
    entry.runtime_data._notify("door", "Door", "open", "", "")
    await hass.async_block_till_done()
    assert "notify.mobile_app_a failed: no connection" in caplog.text


async def test_silent_sensor(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test a temperature sensor that keeps its value but does not report any more."""
    for _ in range(14):
        freezer.tick(3600)
        for name in ("room", "fridge"):
            state = hass.states.get(f"sensor.{name}")
            hass.states.async_set(state.entity_id, state.state, state.attributes)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert entry.runtime_data.unreachable == ["sensor.freezer"]


async def test_diagnostics_hide_phones(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test that the names of the phones are not part of the diagnostics."""
    data = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    assert "mobile_app" not in data
