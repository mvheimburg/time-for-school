"""Config flow for the Time for School integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import selector

from .const import (
    ATTR_BLINK_COUNT,
    ATTR_BLINK_INTERVAL,
    CONF_BLINK_LIGHTS,
    CONF_OFF_ENTITIES,
    DEFAULT_BLINK_COUNT,
    DEFAULT_BLINK_INTERVAL,
    DOMAIN,
    MAX_BLINK_COUNT,
    MAX_BLINK_INTERVAL,
    MIN_BLINK_COUNT,
    MIN_BLINK_INTERVAL,
)

DEFAULT_NAME = "Time for school"

OFF_DOMAINS = ["media_player", "switch", "light", "fan", "remote", "input_boolean"]


def _schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): str,
            vol.Optional(CONF_OFF_ENTITIES, default=defaults.get(CONF_OFF_ENTITIES, [])): selector(
                {"entity": {"multiple": True, "domain": OFF_DOMAINS}}
            ),
            vol.Optional(CONF_BLINK_LIGHTS, default=defaults.get(CONF_BLINK_LIGHTS, [])): selector(
                {"entity": {"multiple": True, "domain": "light"}}
            ),
            vol.Required(
                ATTR_BLINK_COUNT, default=defaults.get(ATTR_BLINK_COUNT, DEFAULT_BLINK_COUNT)
            ): vol.All(
                selector(
                    {
                        "number": {
                            "min": MIN_BLINK_COUNT,
                            "max": MAX_BLINK_COUNT,
                            "step": 1,
                            "mode": "box",
                        }
                    }
                ),
                vol.Coerce(int),
            ),
            vol.Required(
                ATTR_BLINK_INTERVAL,
                default=defaults.get(ATTR_BLINK_INTERVAL, DEFAULT_BLINK_INTERVAL),
            ): selector(
                {
                    "number": {
                        "min": MIN_BLINK_INTERVAL,
                        "max": MAX_BLINK_INTERVAL,
                        "step": 0.1,
                        "mode": "box",
                        "unit_of_measurement": "s",
                    }
                }
            ),
        }
    )


def _validate(user_input: dict[str, Any]) -> tuple[dict[str, str], dict[str, Any]]:
    errors: dict[str, str] = {}
    off_entities = list(user_input.get(CONF_OFF_ENTITIES) or [])
    blink_lights = list(user_input.get(CONF_BLINK_LIGHTS) or [])
    if not off_entities and not blink_lights:
        errors["base"] = "nothing_to_do"
    return errors, {
        CONF_OFF_ENTITIES: off_entities,
        CONF_BLINK_LIGHTS: blink_lights,
        ATTR_BLINK_COUNT: user_input[ATTR_BLINK_COUNT],
        ATTR_BLINK_INTERVAL: user_input[ATTR_BLINK_INTERVAL],
    }


class TimeForSchoolConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, options = _validate(user_input)
            if not errors:
                return self.async_create_entry(
                    title=user_input[CONF_NAME], data={}, options=options
                )
        return self.async_show_form(step_id="user", data_schema=_schema(user_input), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> TimeForSchoolOptionsFlow:
        return TimeForSchoolOptionsFlow(config_entry)


class TimeForSchoolOptionsFlow(OptionsFlow):
    """Handle options."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, options = _validate(user_input)
            if not errors:
                self.hass.config_entries.async_update_entry(
                    self._entry, title=user_input[CONF_NAME]
                )
                return self.async_create_entry(title="", data={**self._entry.options, **options})
        current = {**self._entry.options, CONF_NAME: self._entry.title}
        # Before these fields lived in options, they were persisted on the sensor.
        entity_id = er.async_get(self.hass).async_get_entity_id(
            "sensor", DOMAIN, self._entry.entry_id
        )
        state = self.hass.states.get(entity_id) if entity_id else None
        if state is not None:
            for key in (ATTR_BLINK_COUNT, ATTR_BLINK_INTERVAL):
                if key in state.attributes:
                    current.setdefault(key, state.attributes[key])
        current.update(user_input or {})
        return self.async_show_form(step_id="init", data_schema=_schema(current), errors=errors)
