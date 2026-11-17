"""Integration setup and blink options through Home Assistant's flow manager."""

from unittest.mock import patch

import pytest
import voluptuous as vol
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import mock_restore_cache

from custom_components.time_for_school.const import DOMAIN

from .conftest import ENTITY_ID, LIGHT_ON, attr, call, jump_to, setup_entry, state


def form_values(result):
    """Evaluate the form with just the required household selections."""
    return result["data_schema"]({"name": "School", "blink_lights": [LIGHT_ON]})


async def test_setup_offers_and_saves_blink_settings(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    values = form_values(result)
    assert values["blink_count"] == 5
    assert values["blink_interval"] == 1.0
    with patch("custom_components.time_for_school.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input={**values, "blink_count": 8, "blink_interval": 2.5}
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].options["blink_count"] == 8
    assert result["result"].options["blink_interval"] == 2.5


async def test_options_save_changes_runtime_and_survives_reload(hass, entry):
    await setup_entry(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    values = form_values(result)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={**values, "blink_count": 9, "blink_interval": 1.8}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert attr(hass, "blink_count") == 9
    assert attr(hass, "blink_interval") == 1.8
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert attr(hass, "blink_count") == 9
    assert attr(hass, "blink_interval") == 1.8


async def test_options_abort_leaves_saved_settings_untouched(hass, entry):
    await setup_entry(hass, entry)
    before = dict(entry.options)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    values = form_values(result)
    assert values["blink_count"] == 5
    hass.config_entries.options.async_abort(result["flow_id"])
    assert entry.options == before
    assert attr(hass, "blink_count") == 5


@pytest.mark.parametrize(
    ("key", "value"),
    [("blink_count", 0), ("blink_count", 51), ("blink_interval", 0.1), ("blink_interval", 11)],
)
async def test_options_reject_invalid_blink_values(hass, entry, key, value):
    await setup_entry(hass, entry)
    before = dict(entry.options)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    with pytest.raises(vol.Invalid):
        result["data_schema"]({"name": "School", "blink_lights": [LIGHT_ON], key: value})
    assert entry.options == before


async def test_legacy_runtime_blink_settings_are_shown_in_options(hass, entry):
    mock_restore_cache(hass, [State(ENTITY_ID, "armed", {"blink_count": 7, "blink_interval": 0.5})])
    await setup_entry(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    values = form_values(result)
    assert values["blink_count"] == 7
    assert values["blink_interval"] == 0.5


async def test_entry_blink_settings_override_old_restored_state(hass, entry):
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "blink_count": 12, "blink_interval": 3.0}
    )
    mock_restore_cache(hass, [State(ENTITY_ID, "armed", {"blink_count": 7, "blink_interval": 0.5})])
    await setup_entry(hass, entry)
    assert attr(hass, "blink_count") == 12
    assert attr(hass, "blink_interval") == 3.0


async def test_service_blink_changes_persist_to_integration_options(hass, entry):
    await setup_entry(hass, entry)
    await call(hass, "set_config", blink_count=6, blink_interval=2.0)
    assert entry.options["blink_count"] == 6
    assert entry.options["blink_interval"] == 2.0
    result = await hass.config_entries.options.async_init(entry.entry_id)
    values = form_values(result)
    assert values["blink_count"] == 6
    assert values["blink_interval"] == 2.0


@pytest.mark.parametrize("repeat", [{"blink_count": 6}, {"blink_interval": 2.0}])
async def test_repeated_saved_blink_setting_keeps_schedule(hass, entry, freezer, repeat):
    await setup_entry(hass, entry)
    await call(hass, "set_config", blink_count=6, blink_interval=2.0)
    await call(hass, "set_config", **repeat)
    await jump_to(hass, freezer, dt_util.parse_datetime(attr(hass, "next_fire")))
    assert state(hass).state == "alerting"
    await call(hass, "stop")


async def test_unchanged_blink_setting_can_be_combined_with_disabling(hass, entry):
    await setup_entry(hass, entry)
    await call(hass, "set_config", blink_count=6)
    await call(hass, "set_config", blink_count=6, enabled=False)
    assert state(hass).state == "disarmed"
    assert attr(hass, "next_fire") is None


async def test_invalid_options_keep_draft_and_do_not_rename_or_save(hass, entry):
    await setup_entry(hass, entry)
    before = dict(entry.options)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "name": "New name",
            "off_entities": [],
            "blink_lights": [],
            "blink_count": 11,
            "blink_interval": 4.0,
        },
    )
    assert result["errors"] == {"base": "nothing_to_do"}
    assert entry.options == before
    assert entry.title == "Barna"
    values = form_values(result)
    assert values["blink_count"] == 11
    assert values["blink_interval"] == 4.0
    hass.config_entries.options.async_abort(result["flow_id"])


@pytest.mark.parametrize("language", ["en", "nb"])
async def test_setup_and_options_have_localized_blink_fields(hass, language):
    for category, step in [("config", "user"), ("options", "init")]:
        strings = await async_get_translations(hass, language, category, {DOMAIN})
        prefix = f"component.{DOMAIN}.{category}.step.{step}"
        for field in ("blink_count", "blink_interval"):
            assert strings[f"{prefix}.data.{field}"]
            assert strings[f"{prefix}.data_description.{field}"]
