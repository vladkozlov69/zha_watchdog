# Copyright (c) 2026 Vladimir Kozlov <vkozloff@gmail.com>
# SPDX-License-Identifier: MIT

"""Tests for the ZHA Watchdog config entry setup and legacy YAML handling."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from zha_watchdog import async_setup as async_setup_domain
from zha_watchdog.const import (
    CONF_DEVICE_DELAY,
    CONF_MAX_DELAY,
    DATA_ZHA,
    DOMAIN,
    SERVICE_RELOAD,
    ZHA_WD_SENSOR,
)
from zha_watchdog.sensor import async_setup_platform


def _set_empty_gateway(hass: HomeAssistant) -> None:
    hass.data[DATA_ZHA] = SimpleNamespace(gateway=SimpleNamespace(devices={}))


def _add_entry(hass: HomeAssistant, **data) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="ZHA Watchdog",
        data={CONF_MAX_DELAY: 120, CONF_DEVICE_DELAY: {}} | data,
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    return entry


async def test_entry_setup_applies_options_to_running_sensor(hass: HomeAssistant) -> None:
    """Test options updates are applied to the running sensor."""
    entry = _add_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    sensor = hass.data[DOMAIN][ZHA_WD_SENSOR]
    _set_empty_gateway(hass)
    sensor.update()
    assert sensor.extra_state_attributes["max_delay"] == 120

    hass.config_entries.async_update_entry(
        entry,
        options={CONF_MAX_DELAY: 300, CONF_DEVICE_DELAY: {"Hall Sensor": 720}},
    )
    await hass.async_block_till_done()
    sensor.update()
    assert sensor.extra_state_attributes["max_delay"] == 300
    assert sensor.extra_state_attributes["device_delay"] == {"Hall Sensor": 720}


async def test_entry_unload_clears_sensor_reference(hass: HomeAssistant) -> None:
    """Test unloading the entry drops the sensor from domain data."""
    entry = _add_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert ZHA_WD_SENSOR not in hass.data.get(DOMAIN, {})


async def test_yaml_platform_ignored_when_entry_exists(hass: HomeAssistant) -> None:
    """Test a leftover YAML platform does not override the config entry."""
    entry = _add_entry(hass, **{CONF_MAX_DELAY: 300})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await async_setup_platform(
        hass,
        {CONF_MAX_DELAY: 10, CONF_DEVICE_DELAY: {}},
        lambda entities, update_before_add=False: None,
    )
    await hass.async_block_till_done()

    sensor = hass.data[DOMAIN][ZHA_WD_SENSOR]
    _set_empty_gateway(hass)
    sensor.update()
    assert sensor.extra_state_attributes["max_delay"] == 300
    assert hass.data[DOMAIN]["platform_config"][CONF_MAX_DELAY] == 300


async def test_reload_service_uses_entry_config_when_configured(hass: HomeAssistant) -> None:
    """Test zha_watchdog.reload prefers the config entry over legacy YAML files."""
    entry = _add_entry(hass, **{CONF_MAX_DELAY: 300})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    sensor = hass.data[DOMAIN][ZHA_WD_SENSOR]
    sensor.async_schedule_update_ha_state = lambda force_refresh=False: None  # type: ignore[assignment]

    with patch(
        "zha_watchdog.async_get_updated_platform_config",
        AsyncMock(return_value={CONF_MAX_DELAY: 10, CONF_DEVICE_DELAY: {}}),
    ) as mock_yaml_config:
        await hass.services.async_call(DOMAIN, SERVICE_RELOAD, blocking=True)

    mock_yaml_config.assert_not_awaited()
    assert hass.data[DOMAIN]["platform_config"] == {
        CONF_MAX_DELAY: 300,
        CONF_DEVICE_DELAY: {},
    }


async def test_legacy_yaml_config_is_imported_from_async_setup(hass: HomeAssistant) -> None:
    """Test legacy YAML platform config is imported into a config entry."""
    config = {
        "sensor": [
            {
                "platform": DOMAIN,
                CONF_MAX_DELAY: 190,
                CONF_DEVICE_DELAY: {"Kitchen Sensor": 360},
            }
        ]
    }

    assert await async_setup_domain(hass, config)
    await hass.async_block_till_done()

    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1
    assert entries[0].source == config_entries.SOURCE_IMPORT
    assert entries[0].data == {
        CONF_MAX_DELAY: 190,
        CONF_DEVICE_DELAY: {"Kitchen Sensor": 360},
    }
    assert entries[0].state is ConfigEntryState.LOADED
    assert ZHA_WD_SENSOR in hass.data[DOMAIN]


async def test_legacy_yaml_import_completes_during_domain_setup(
    hass: HomeAssistant,
) -> None:
    """Test YAML import does not deadlock the integration setup."""
    config = {
        "sensor": [
            {
                "platform": DOMAIN,
                CONF_MAX_DELAY: 190,
                CONF_DEVICE_DELAY: {"Kitchen Sensor": 360},
            }
        ]
    }

    assert await asyncio.wait_for(
        async_setup_component(hass, DOMAIN, config), timeout=10
    )
    await hass.async_block_till_done()

    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1
    assert entries[0].state is ConfigEntryState.LOADED
    assert ZHA_WD_SENSOR in hass.data[DOMAIN]
