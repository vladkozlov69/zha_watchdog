# Copyright (c) 2026 Vladimir Kozlov <vkozloff@gmail.com>
# SPDX-License-Identifier: MIT

"""Config flow for ZHA Watchdog."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
import yaml
from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import callback

from .const import (
    CONF_DEVICE_DELAY,
    CONF_MAX_DELAY,
    DEFAULT_MAX_DELAY,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_MAX_DELAY, default=DEFAULT_MAX_DELAY): vol.All(
            vol.Coerce(int), vol.Range(min=1)
        ),
        vol.Optional(CONF_DEVICE_DELAY, default=""): str,
    }
)


def _parse_device_delay(value: Any) -> dict[str, int]:
    """Parse a YAML mapping string or dict into device name/IEEE -> positive int minutes."""
    if value is None or value == "":
        return {}
    if isinstance(value, dict):
        loaded = value
    else:
        loaded = yaml.safe_load(value)
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ValueError("device_delay must be a mapping of device name or IEEE to minutes")
    result: dict[str, int] = {}
    for key, val in loaded.items():
        if not isinstance(key, str):
            raise ValueError("device_delay keys must be device name or IEEE strings")
        result[str(key)] = vol.All(vol.Coerce(int), vol.Range(min=1))(val)
    return result


class ZhaWatchdogConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ZHA Watchdog."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return ZhaWatchdogOptionsFlow()

    def _create_entry(
        self, max_delay: int, device_delay: dict[str, int]
    ) -> ConfigFlowResult:
        """Create the single ZHA Watchdog config entry."""
        return self.async_create_entry(
            title="ZHA Watchdog",
            data={CONF_MAX_DELAY: max_delay, CONF_DEVICE_DELAY: device_delay},
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow initiated by the user."""
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            try:
                device_delay = _parse_device_delay(user_input.get(CONF_DEVICE_DELAY))
            except (vol.Invalid, ValueError, yaml.YAMLError):
                errors["base"] = "invalid_device_delay"
            if not errors:
                return self._create_entry(
                    user_input[CONF_MAX_DELAY], device_delay
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                DATA_SCHEMA, user_input or {}
            ),
            errors=errors,
        )

    async def async_step_import(
        self, import_config: dict[str, Any]
    ) -> ConfigFlowResult:
        """Import the legacy YAML platform configuration."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        try:
            device_delay = _parse_device_delay(import_config.get(CONF_DEVICE_DELAY))
        except (vol.Invalid, ValueError, yaml.YAMLError):
            _LOGGER.warning(
                "ZHA Watchdog cannot import the legacy YAML device_delay configuration"
            )
            return self.async_abort(reason="invalid_device_delay")
        return self._create_entry(
            import_config.get(CONF_MAX_DELAY, DEFAULT_MAX_DELAY), device_delay
        )


class ZhaWatchdogOptionsFlow(config_entries.OptionsFlow):
    """Handle ZHA Watchdog options."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                device_delay = _parse_device_delay(user_input.get(CONF_DEVICE_DELAY))
            except (vol.Invalid, ValueError, yaml.YAMLError):
                errors["base"] = "invalid_device_delay"
            if not errors:
                return self.async_create_entry(
                    title="",
                    data={
                        CONF_MAX_DELAY: user_input[CONF_MAX_DELAY],
                        CONF_DEVICE_DELAY: device_delay,
                    },
                )
        current_config = {**self.config_entry.data, **self.config_entry.options}
        current_delay = current_config.get(CONF_DEVICE_DELAY, {})
        device_delay_str = (
            yaml.safe_dump(current_delay, default_flow_style=False, sort_keys=False).strip()
            if isinstance(current_delay, dict) and current_delay
            else ""
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                DATA_SCHEMA,
                {
                    CONF_MAX_DELAY: current_config.get(
                        CONF_MAX_DELAY, DEFAULT_MAX_DELAY
                    ),
                    CONF_DEVICE_DELAY: device_delay_str,
                },
            ),
            errors=errors,
        )
