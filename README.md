# ZHA Watchdog

Home Assistant custom integration that provides a `zha_watchdog` sensor platform for monitoring ZHA device `last_seen` timestamps.

## Installation

Place this component in `custom_components/zha_watchdog` (for example, as a git submodule in a Home Assistant configuration repository).

## Configuration

ZHA Watchdog is configured through the Home Assistant UI:

1. Go to **Settings → Devices & Services**.
2. Select the **Integrations** tab.
3. Add **ZHA Watchdog** (or click **Configure** on an existing entry).
4. Set **Max delay** (minutes, default `120`) and optionally **Device delay** — a YAML mapping of device identifier/name to a device-specific delay in minutes, e.g.:

   ```yaml
   Bathroom Water Sink: 360
   "00:11:22:33:44:55:66:77": 720
   ```

   Matching is attempted against IEEE, user-given name, device name, and generated display name; prefer stable identifiers (IEEE) where possible.

5. Click **Submit**. The `sensor.zha_watchdog` entity is created automatically.

To change settings later, select the integration in **Settings → Devices & Services → Integrations** and click **Configure** (options flow). Changes apply to the running sensor without restarting Home Assistant.

### Migration from YAML

If you previously configured ZHA Watchdog in YAML (the `- platform: zha_watchdog` block in `sensors.yaml` / `configuration.yaml`), you can import those values through the UI:

1. Start or reload Home Assistant while the YAML platform is still configured. ZHA Watchdog imports those values into a config entry automatically.
2. Go to **Settings → Devices & Services → Integrations** and confirm the **ZHA Watchdog** entry and its **Max delay** and **Device delay** values.

The YAML block in `sensors.yaml` is intentionally left in place so you can compare values during migration. While a config entry exists, the YAML block is ignored — the config entry is the only source of configuration, and changing it through the options flow also changes what the sensor uses. Once you have confirmed the UI configuration works, you may remove the YAML block from `sensors.yaml`.

## Behavior

- **State:** `running` when no monitored devices are overdue; otherwise the name of one overdue device (sorted deterministically when multiple devices are overdue). This preserves compatibility with automations that trigger when the state leaves `running`.
- **Attributes:** refreshed on every update and include:
  - `overdue_devices`: list of all overdue device names
  - `overdue_count`: number of overdue devices
  - `last_checked`: UTC timestamp of the last evaluation
  - `device_last_seen`: mapping of device identifiers/keys to last-seen values
  - `max_delay`, `device_delay`, `checked_devices`, and `zha_available`
  - per-device last-seen entries for backward-compatible attribute access
- **Unavailable/missing data:** devices with missing or unparseable `last_seen` timestamps are skipped for overdue evaluation. If ZHA/gateway data is unavailable, the sensor reports `zha_available: false` in attributes without forcing a false overdue state.

## Reload without restart

Call the `zha_watchdog.reload` service (Developer Tools → Services) to reapply `max_delay`/`device_delay` to the running entity without restarting Home Assistant. When the integration is configured through the UI, it reapplies the config entry options; otherwise it re-reads the legacy YAML platform configuration. With UI configuration, use the options flow (Configure on the integration) to change settings.

## Notes

- This integration depends on ZHA runtime data and accesses ZHA structures defensively, but behavior may still vary across Home Assistant/ZHA versions. Validate on your target environment.
- Renaming devices can affect name-based `device_delay` overrides; IEEE-based overrides are more stable.
