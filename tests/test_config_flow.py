# Copyright (c) 2026 Vladimir Kozlov <vkozloff@gmail.com>
# SPDX-License-Identifier: MIT

"""Tests for the ZHA Watchdog config flow and options flow."""

from __future__ import annotations

from unittest.mock import patch

import pytest
import voluptuous as vol
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant import config_entries, data_entry_flow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import translation

from zha_watchdog.const import CONF_DEVICE_DELAY, CONF_MAX_DELAY, DEFAULT_MAX_DELAY, DOMAIN


async def test_user_step_creates_entry(hass: HomeAssistant) -> None:
    """Test the user step creates a config entry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_MAX_DELAY: 190, CONF_DEVICE_DELAY: {"Kitchen Sensor": 360}},
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["title"] == "ZHA Watchdog"
    assert result["data"] == {
        CONF_MAX_DELAY: 190,
        CONF_DEVICE_DELAY: {"Kitchen Sensor": 360},
    }


async def test_user_step_accepts_yaml_mapping_string(hass: HomeAssistant) -> None:
    """Test the device_delay field still accepts a YAML mapping string."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_MAX_DELAY: 190, CONF_DEVICE_DELAY: "Kitchen Sensor: 360"},
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_DEVICE_DELAY] == {"Kitchen Sensor": 360}


async def test_user_step_defaults(hass: HomeAssistant) -> None:
    """Test the user step applies defaults when device_delay is empty."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_MAX_DELAY: 120, CONF_DEVICE_DELAY: {}},
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_MAX_DELAY: 120, CONF_DEVICE_DELAY: {}}


async def test_user_step_invalid_device_delay(hass: HomeAssistant) -> None:
    """Test the user step shows an error for invalid device_delay."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_MAX_DELAY: 120, CONF_DEVICE_DELAY: "not-a-mapping"},
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "invalid_device_delay"}


async def test_user_step_non_positive_delay(hass: HomeAssistant) -> None:
    """Test the user step rejects non-positive delays."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with pytest.raises(data_entry_flow.InvalidData):
        await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_MAX_DELAY: 0, CONF_DEVICE_DELAY: {}},
        )


async def test_unique_id_prevents_duplicate_entries(hass: HomeAssistant) -> None:
    """Test that only a single ZHA Watchdog instance can be configured."""
    await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    await hass.config_entries.flow.async_configure(
        hass.config_entries.flow.async_progress()[0]["flow_id"],
        {CONF_MAX_DELAY: 120, CONF_DEVICE_DELAY: {}},
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_MAX_DELAY: 120, CONF_DEVICE_DELAY: {}},
    )
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow_updates_entry(hass: HomeAssistant) -> None:
    """Test the options flow updates max_delay and device_delay."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="ZHA Watchdog",
        data={CONF_MAX_DELAY: 120},
        options={CONF_DEVICE_DELAY: {}},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_MAX_DELAY: 300, CONF_DEVICE_DELAY: {"Hall Sensor": 720}},
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options == {
        CONF_MAX_DELAY: 300,
        CONF_DEVICE_DELAY: {"Hall Sensor": 720},
    }
    assert entry.data == {CONF_MAX_DELAY: 120}


async def test_options_flow_form_keeps_device_delay_mapping(
    hass: HomeAssistant,
) -> None:
    """Test the options form suggests the mapping as an object, not a joined string."""
    device_delay = {"Bathroom Water Sink": 360, "Kitchen Water Sink": 360}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="ZHA Watchdog",
        data={CONF_MAX_DELAY: 190, CONF_DEVICE_DELAY: device_delay},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    markers = {
        marker.schema: marker
        for marker in result["data_schema"].schema
        if isinstance(marker, vol.Marker)
    }

    assert markers[CONF_DEVICE_DELAY].description == {"suggested_value": device_delay}


async def test_options_flow_invalid_device_delay(hass: HomeAssistant) -> None:
    """Test the options flow shows an error for invalid device_delay."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="ZHA Watchdog",
        data={CONF_MAX_DELAY: 120},
        options={CONF_DEVICE_DELAY: {}},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_MAX_DELAY: 120, CONF_DEVICE_DELAY: "invalid"},
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "init"
    assert result["errors"] == {"base": "invalid_device_delay"}


async def test_options_flow_keeps_defaults(hass: HomeAssistant) -> None:
    """Test the options flow keeps defaults when fields are empty."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="ZHA Watchdog",
        data={CONF_MAX_DELAY: 120},
        options={CONF_DEVICE_DELAY: {}},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_MAX_DELAY: DEFAULT_MAX_DELAY, CONF_DEVICE_DELAY: {}},
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_MAX_DELAY: DEFAULT_MAX_DELAY, CONF_DEVICE_DELAY: {}}


async def test_import_step_creates_entry(hass: HomeAssistant) -> None:
    """Test the import step creates a config entry from YAML config."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_IMPORT},
        data={CONF_MAX_DELAY: 190, CONF_DEVICE_DELAY: {"A": 300}},
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_MAX_DELAY: 190, CONF_DEVICE_DELAY: {"A": 300}}


async def test_import_step_invalid_device_delay_aborts(hass: HomeAssistant) -> None:
    """Test an invalid YAML import aborts instead of leaving a form in progress."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_IMPORT},
        data={CONF_MAX_DELAY: 190, CONF_DEVICE_DELAY: {"A": 0}},
    )
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "invalid_device_delay"
    assert hass.config_entries.flow.async_progress() == []


async def test_translations_are_shipped(hass: HomeAssistant) -> None:
    """Test the user-visible flow strings resolve to real translations."""
    await translation.async_load_integrations(hass, {DOMAIN})
    config_strings = translation.async_get_cached_translations(hass, "en", "config", DOMAIN)
    options_strings = translation.async_get_cached_translations(
        hass, "en", "options", DOMAIN
    )

    assert config_strings[f"component.{DOMAIN}.config.step.user.title"]
    assert config_strings[f"component.{DOMAIN}.config.error.invalid_device_delay"]
    assert config_strings[f"component.{DOMAIN}.config.abort.already_configured"]
    assert config_strings[f"component.{DOMAIN}.config.abort.invalid_device_delay"]
    assert options_strings[f"component.{DOMAIN}.options.step.init.title"]
    assert options_strings[f"component.{DOMAIN}.options.error.invalid_device_delay"]
