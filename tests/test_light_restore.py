"""Exercise alert light states through stateful Home Assistant services."""

import asyncio
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .conftest import (
    LIGHT_OFF,
    LIGHT_ON,
    attr,
    call,
    setup_entry,
    state,
)


async def drain():
    """Run ready callbacks without waiting for deliberately held device I/O."""
    for _ in range(30):
        await asyncio.sleep(0)


async def tick(hass, freezer, seconds=1):
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass, dt_util.utcnow())
    await drain()


@pytest.fixture
def light_devices(hass):
    """Replace external devices, keeping HA service dispatch and states real."""
    commands = []
    failures = set()
    gates = {}

    async def light_service(service_call):
        entity_id = service_call.data["entity_id"]
        command = (entity_id, service_call.service)
        commands.append(command)
        gate = gates.get(command)
        if isinstance(gate, list):
            gate = gate.pop(0)
        else:
            gates.pop(command, None)
        if gate:
            await gate.wait()
        if command in failures:
            failures.remove(command)
            raise HomeAssistantError("Device rejected command")
        hass.states.async_set(entity_id, "on" if service_call.service == "turn_on" else "off")

    async def turn_off(service_call):
        for entity_id in service_call.data["entity_id"]:
            hass.states.async_set(entity_id, "off")

    hass.services.async_register("light", "turn_on", light_service)
    hass.services.async_register("light", "turn_off", light_service)
    hass.services.async_register("homeassistant", "turn_off", turn_off)
    return commands, failures, gates


def assert_original_lights(hass):
    assert hass.states.get(LIGHT_ON).state == "on"
    assert hass.states.get(LIGHT_OFF).state == "off"


async def test_overlapping_turn_off_and_blink_target_restores_pre_alert_state(
    hass, entry, freezer, light_devices
):
    await setup_entry(hass, entry)
    await call(hass, "set_config", off_entities=[LIGHT_ON], blink_count=1)
    await call(hass, "trigger_now")
    await tick(hass, freezer)
    await hass.async_block_till_done()
    assert state(hass).state == "armed"
    assert_original_lights(hass)


async def test_slow_light_command_finishes_before_next_step(hass, entry, freezer, light_devices):
    await setup_entry(hass, entry)
    await call(hass, "set_config", blink_count=1)
    commands, _, gates = light_devices
    gate = gates[(LIGHT_ON, "turn_off")] = asyncio.Event()
    try:
        await hass.services.async_call(
            "time_for_school", "trigger_now", {"entity_id": state(hass).entity_id}, blocking=True
        )
        await drain()
        await tick(hass, freezer, 2)
        assert (LIGHT_ON, "turn_on") not in commands
        assert state(hass).state == "alerting"
    finally:
        gate.set()
        await drain()
    await tick(hass, freezer)
    await hass.async_block_till_done()
    assert state(hass).state == "armed"
    assert_original_lights(hass)


@pytest.mark.parametrize("ending", ["stop", "reload", "retrigger", "disable"])
async def test_interrupted_sequence_restores_original_states(hass, entry, light_devices, ending):
    await setup_entry(hass, entry)
    await call(hass, "trigger_now")
    assert hass.states.get(LIGHT_ON).state == "off"
    assert hass.states.get(LIGHT_OFF).state == "on"
    if ending == "reload":
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    elif ending == "retrigger":
        await call(hass, "trigger_now")
        await call(hass, "stop")
    elif ending == "disable":
        await call(hass, "set_config", enabled=False)
    else:
        await call(hass, "stop")
    assert attr(hass, "can_stop") is False
    assert_original_lights(hass)


async def test_failed_final_step_still_restores_lights(hass, entry, freezer, light_devices):
    await setup_entry(hass, entry)
    await call(hass, "set_config", blink_count=1)
    light_devices[1].add((LIGHT_ON, "turn_on"))
    await call(hass, "trigger_now")
    await tick(hass, freezer)
    await hass.async_block_till_done()
    assert state(hass).state == "armed"
    assert_original_lights(hass)


async def test_stop_during_slow_command_has_no_late_toggle(hass, entry, light_devices):
    await setup_entry(hass, entry)
    gate = light_devices[2][(LIGHT_ON, "turn_off")] = asyncio.Event()
    try:
        await hass.services.async_call(
            "time_for_school", "trigger_now", {"entity_id": state(hass).entity_id}, blocking=True
        )
        await drain()
        await hass.services.async_call(
            "time_for_school", "stop", {"entity_id": state(hass).entity_id}, blocking=True
        )
    finally:
        gate.set()
        await drain()
    await hass.async_block_till_done()
    assert_original_lights(hass)


@pytest.mark.parametrize("stop_requests", [1, 2])
async def test_stop_waits_for_final_restoration(hass, entry, freezer, light_devices, stop_requests):
    await setup_entry(hass, entry)
    await call(hass, "set_config", blink_count=1)
    gate = asyncio.Event()
    light_devices[1].add((LIGHT_ON, "turn_on"))
    # Reject the last blink step, then hold the retry in final restoration.
    light_devices[2][(LIGHT_ON, "turn_on")] = [None, gate]
    try:
        await call(hass, "trigger_now")
        await tick(hass, freezer)
        assert hass.states.get(LIGHT_ON).state == "off"
        stops = [
            asyncio.create_task(
                hass.services.async_call(
                    "time_for_school", "stop", {"entity_id": state(hass).entity_id}, blocking=True
                )
            )
            for _ in range(stop_requests)
        ]
        await drain()
        assert all(not stop.done() for stop in stops)
    finally:
        gate.set()
        await drain()
    await asyncio.gather(*stops)
    await hass.async_block_till_done()
    assert_original_lights(hass)


@pytest.mark.parametrize("missing_state", ["unavailable", "unknown", None])
async def test_unavailable_light_is_not_assumed_off(hass, entry, light_devices, missing_state):
    await setup_entry(hass, entry)
    if missing_state is None:
        hass.states.async_remove(LIGHT_OFF)
    else:
        hass.states.async_set(LIGHT_OFF, missing_state)
    await call(hass, "trigger_now")
    await call(hass, "stop")
    assert all(entity_id != LIGHT_OFF for entity_id, _ in light_devices[0])
    if missing_state is None:
        assert hass.states.get(LIGHT_OFF) is None
    else:
        assert hass.states.get(LIGHT_OFF).state == missing_state
