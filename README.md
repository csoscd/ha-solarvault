## Jackery SolarVault – Home Assistant Integration (Fork)

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![GitHub Release](https://img.shields.io/github/release/csoscd/ha-solarvault.svg)](https://github.com/csoscd/ha-solarvault/releases)
[![License](https://img.shields.io/github/license/csoscd/ha-solarvault.svg)](LICENSE)

> **⚠️ This is a fork of the original [Jackery-Official/jackery](https://github.com/Jackery-Official/jackery) integration.**
> 
> This fork adds fixes and additional sensors specifically tested with the **Jackery SolarVault 3 Pro Max**, the **Jackery SmartMeter 3P (HTO907A)**, the **Jackery SmartMeter 1P (HTO906A)** and the **Shelly Pro 3EM** (as Jackery CT sub-device). All credits for the original implementation go to the original authors.
>
> Changes in this fork are listed in the [Changelog](CHANGELOG.md). Bug reports and improvements relating to this fork can be filed [here](https://github.com/csoscd/ha-solarvault/issues); for general Jackery integration issues please use the [original repository](https://github.com/Jackery-Official/jackery/issues).

---

### Support me

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/O5O21U13R9)

---

### What's new

#### 2.9.0 (pre-release) – Schedules and storm warning

- **Plan charging and discharging** with your own power, repeated daily or weekly, in the calendar "Schedule".
  [How to use schedules](#schedules)

- **Charge from the grid when you want to:** set a time window in the calendar "Storm Warning", e.g. for cheap tariff
  hours or before severe weather. [How to set a window](#storm-warning)
- **Automations:** new actions to set and delete windows and schedules.
- ⚠️ **You need to act:** the former sensor "Storm Warning" is now a switch. Check your dashboards and automations.

All versions: [Changelog](CHANGELOG.md)

---

### Features

- **Custom Home Assistant integration** (no YAML entities required)
- **MQTT-based data flow** with a shared `JackeryDataCoordinator`
- Periodic data requests every **10 seconds**
- Real-time **power sensors** (W) and cumulative **energy sensors** (kWh)
- **Battery SoC** in percent with proper scaling
- **Schedules** of the custom mode: charge or discharge at set times with a set power
- **Storm warning** switch, calendar and actions for planned charging from the grid
- **Per expansion battery (BP2500)**: SOC, charge and discharge power, charged and discharged energy
- Ready-to-use example configuration for **Energy Flow Card Plus**

### What it looks like

| Integration overview | Device controls |
|---|---|
| ![Integration overview](img/HA-Integration_Overview.png) | ![Device controls](img/HA-Integration_Details.png) |

### Prerequisites

Before the integration can receive data, **two things must be in place**:

1. **MQTT integration set up in Home Assistant**
   See the [Home Assistant MQTT integration docs](https://www.home-assistant.io/integrations/mqtt/) for setup instructions (Mosquitto add-on or external broker).

2. **Device configured via Jackery app**
   - Use the Jackery mobile app (version **≥ 2.0.0**) to connect the device to your MQTT broker.
   - Go to: Device Details → Settings → MQTT

   ![mqtt_setup_app](https://github.com/Jackery-Official/jackery/raw/main/img/pic/2APPMQTT%E9%85%8D%E7%BD%AE.png)

---

### Installation

**Home Assistant 2026.11+ (Marketplace)**

1. Go to **Settings → Marketplace**
2. Search for **"Jackery"** and install
3. Restart Home Assistant

**Older versions (HACS)**

1. Open HACS → **Integrations** → three dots → **Custom repositories**
2. Add URL: `https://github.com/csoscd/ha-solarvault`, Category: `Integration`
3. Search for **"Jackery SolarVault"** and install
4. Restart Home Assistant

**Setup (all versions)**

5. Go to **Settings → Devices & Services → Add Integration** → search **"Jackery"**
6. Enter:
   - **Device SN**: your device serial number (visible in the Jackery app), in **uppercase** as shown there – a lowercase SN receives no data
   - **Token**: your device token (visible in the Jackery app MQTT settings)
   - **Topic Prefix**: `hb` (default)

---

### Storm warning

While a storm warning window runs, the SolarVault charges **fully from the grid** (about 2500 W on a Pro Max) and
supplies the house only during a power cut. A window can be used for any planned charging, e.g. cheap tariff hours.

| Entity / action | Purpose |
|---|---|
| Switch *Storm Warning* | The app setting. Windows charge only while it is on. With it on, Jackery's weather warnings can also start charging. |
| Calendar *Storm Warning* | Every window is one event; create, change and delete them here. Windows made in the app show up too. The device stores no title. |
| Binary sensor *Storm Warning Running* | On while a window is charging. |
| `jackery.set_storm_warning` | `start`, `end`, optional `id`. The same `id` changes the window. Turns the switch on. |
| `jackery.delete_storm_warning` | `id`. Stops a running window at once. |

#### Set a window in the user interface

The switch has no time fields: start and end are set in the calendar.

1. Open **Calendar** in the sidebar (reload the page if the entry is missing).
2. Tick the calendar **Storm Warning** in the list.
3. Click **Add event**.
4. Choose the calendar *Storm Warning*, leave *All day* off and enter start and end. A title is required by Home
   Assistant, but the device does not store it.
5. Save. The switch turns on by itself. To change or delete a window, click the event.

Events cannot be added from the entity details or a calendar dashboard card. Alternatively use
**Developer tools → Actions → Set storm warning**.

#### A "from / to" button on a dashboard

Create two helpers of type *Date and/or time* with date **and** time (here `input_datetime.storm_warning_start` and
`input_datetime.storm_warning_end`) and this script, then add all three to a dashboard:

```yaml
alias: Set storm warning
sequence:
  - action: jackery.set_storm_warning
    data:
      id: dashboard
      start: "{{ states('input_datetime.storm_warning_start') }}"
      end: "{{ states('input_datetime.storm_warning_end') }}"
```

Running it again changes the same window (`id: dashboard`).

#### Automations

Charge during a cheap tariff window:

```yaml
action: jackery.set_storm_warning
data:
  id: tariff
  start: "{{ today_at('02:00') + timedelta(days=1) }}"
  end: "{{ today_at('04:00') + timedelta(days=1) }}"
```

Charge ahead of a weather warning (replace the trigger entity with your warning sensor, e.g. DWD):

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.dwd_weather_warnings_current_warning_level
    above: 2
actions:
  - action: jackery.set_storm_warning
    data:
      id: weather
      start: "{{ now() }}"
      end: "{{ now() + timedelta(hours=3) }}"
```

Limits: no recurring or all-day events, about ten windows, IDs of at most 23 characters. Expired windows are removed by
the device. The entities appear only if your device answers the query (tested with firmware 1.6.0).

---

### Schedules

The schedules of the app's custom mode, now editable in Home Assistant. Each one charges or discharges with a fixed
power between two times of day, on the weekdays you choose.

**The power has a sign:** positive feeds into your house (discharge), negative draws from the grid (charge).

| In the calendar, the title | means |
|---|---|
| `150` or `150 W` | discharge with 150 W |
| `-400` or `-400 W` | charge with 400 W |
| `-400 W ⏸` | switched off |

**Schedules only run in the work mode *Custom*.** The sensor *Schedules Active* shows whether that is the case; the
integration does not switch the mode for you.

#### Add a schedule

1. Open **Calendar** in the sidebar and tick **Schedule**.
2. **Add event**, choose the calendar *Schedule*.
3. Title: the power, e.g. `-400`. Enter start and end.
4. **Repeat** daily or weekly, without an end date. The device knows no one-off schedules.

To change or delete one, click an event and choose **all future events**; single days cannot be changed.

Each schedule also has a number (power) and a switch (on/off) named after its times.

#### Automations

```yaml
action: jackery.set_schedule
data:
  power: -600        # charge with 600 W
  start: "12:00"
  end: "14:00"
  days: [mon, tue, wed, thu, fri]
```

`jackery.set_schedule` with an `id` changes that schedule, and values you leave out are kept;
`jackery.delete_schedule` removes it. The `id` is an attribute of the number and the switch of a schedule. To follow your solar surplus, set the power number of one schedule from an automation. Every
change is stored in the device, so do not do this more often than needed.

#### Limits

- At most 2500 W in either direction. Very small values do nothing: charging with 100 W worked, with 20 W not.
- Schedules must not overlap, not even on different weekdays. The device would drop the second one silently.
- At most 20 schedules.

### Device alerts

When the SolarVault publishes an alert (faults, threshold alarms), the integration fires the Home Assistant event
`jackery_alert` with `device_sn`, `alert_id`, `record_ts` and, if sent, `status`, `startTs`, `endTs`, `manual`:

```yaml
triggers:
  - trigger: event
    event_type: jackery_alert
```

---

### Entity Reference

With 109+ entities, finding the right sensor can be tricky.
**[→ docs/entity-reference.md](docs/entity-reference.md)** lists all sensors by category, explains which ones to use for energy dashboards, and explains why SmartMeter sensors are preferred over SolarVault-internal sensors for grid import/export.

Entity IDs follow the pattern (sub-devices additionally carry their type and serial number):
```
{domain}.jackery_{entity_display_name_slug}
```
Example: `sensor.jackery_solar_power`, `sensor.jackery_smartmeter_{smartmeter_sn}_l1_import_power`

---

### Dashboard Cards

![ha-freeflow card](img/ha-freeflow-solarvault.jpg)

| Card | Description | Docs |
|---|---|---|
| **ha-freeflow** | Fully customizable flow topology — nodes, positions, colors and flows are all configurable. Shown in the screenshot above. | [docs/custom-card-flow.md](docs/custom-card-flow.md) |
| **Energy Flow Card Plus** | Popular circular flow diagram for solar/grid/battery/home. | [docs/card-energy-flow-plus.md](docs/card-energy-flow-plus.md) |
| **Power Flow Card Plus** | Alternative to Energy Flow Card Plus; use when it shows Wh instead of W. | [docs/card-power-flow-plus.md](docs/card-power-flow-plus.md) |

---

### Troubleshooting

#### Sub-device sensors unavailable after a Home Assistant update (`via_device` error)

If the log shows `RuntimeError: ... calls device_registry.async_get_or_create with a deprecated 'via_device' parameter`
and SmartMeter or plug entities stay unavailable, update to **v2.6.1** or newer and restart Home Assistant
(see [issue #36](https://github.com/csoscd/ha-solarvault/issues/36)).

#### SmartMeter 3P: no measurement data (all sensors show 0 W / unavailable)

**Symptom:** SmartMeter power sensors (L1–L3 Import/Export, Grid Import/Export Power) suddenly stop delivering values or show 0 W permanently, even though the SmartMeter appears as available in Home Assistant.

**Root cause: commMode switch from LAN → Cloud**

The SmartMeter HTO907A can switch on its own from local MQTT mode ("LAN") to Jackery Cloud relay mode ("Cloud") — for example after repeated internet outages. In Cloud mode it still reports its device info to the SolarVault, but no measurement data.

**How to identify it:**

1. **HA sensor** `sensor.jackery_<name>_communication_mode` shows `2` instead of `1`
   - `1` = LAN (local MQTT path, measurement data flows normally)
   - `2` = Cloud (measurements are relayed via Jackery cloud, not available in HA)

2. **Jackery app:** The SmartMeter displays "Cloud" instead of "LAN" at the top.

3. **MQTT diagnosis:** The type-101 event contains `"commMode":2` and the measurement fields (`tPhasePw`, `aPhasePw`, etc.) are absent from the body entirely.

**Fix: restart the SolarVault**

Restarting the SolarVault (via the Jackery app or directly on the device) causes the SmartMeter to re-register with the SolarVault and automatically choose the LAN path. After the restart, `communication_mode` should return to `1` and measurement data should resume.

> **Note:** There is no MQTT command to set commMode directly — the mode is decided by the SmartMeter itself and cannot be overridden via MQTT.

---

### Changes vs. the original

#### Expansion batteries (BP2500)

Each battery appears as its own device with SOC, Charge Power, Discharge Power (since v2.7.0, `devType=1` poll),
Charge Energy and Discharge Energy (type-23).

#### New sensors (SolarVault 3 Pro Max)

| Sensor | MQTT field | Description |
|---|---|---|
| Inverter Stack Input Power | `stackInPw` | AC power flowing into the inverter stack |
| Inverter Stack Output Power | `stackOutPw` | AC power flowing out of the inverter stack |
| BMS SOC | `soc` | Combined BMS state of charge across all battery units |
| Battery State | `batState` | Current battery operation state (0=transitioning, 1=normal, 2=active) |
| Ethernet Connected | `ethPort` | Whether the Ethernet port is connected |
| WiFi Signal | `wsig` | WiFi signal strength in dBm |
| Max Inverter Standby Power | `maxInvStdPw` | Configured inverter standby power limit |
| Max Grid Standby Power | `maxGridStdPw` | Configured grid standby power limit |
| AC to Grid Energy | `acOtOngridEgy` | Cumulative AC-to-grid energy |
| CT Import Energy | `inCtEgy` | Cumulative system-level CT import energy (added in firmware post-2026-07) |
| CT Export Energy | `outCtEgy` | Cumulative system-level CT export energy (added in firmware post-2026-07) |
| Forced Charging (Switch) | `socForceChg` | See control entities below |
| WiFi SSID | `wname` | SSID of the connected WiFi network (empty when Ethernet is active) |
| WLAN IP | `wip` | IP address of the SolarVault on the WiFi network |
| Ethernet IP | `eip` | Ethernet IP address of the SolarVault |
| Device Capability | `ability` | Capability bitmask – changes value after firmware updates |
| Device Status | `stat` | Device operation status: normal / waiting / alarm / fault / standby / low_power / fast_charging |
| OnGrid Status | `ongridStat` | Grid-tie status: disconnected / connected |
| CT Status | `ctStat` | CT meter connection status: disconnected / connected |
| Grid Meter Link | `gridSate` | Grid meter link health: not_linked / linked |
| Max Feed Grid Power | `maxFeedGrid` | Maximum grid feed-in power reported by the device (from type-106 status) — also writable, see control entities |

#### New control entities (SolarVault 3 Pro Max)

| Entity type | Entity | MQTT field | Range / Options | Description |
|---|---|---|---|---|
| Number | SOC Charge Limit | `socChgLimit` | 50–100 % | Maximum SOC the battery charges to |
| Number | SOC Discharge Limit | `socDischgLimit` | 5–49 % | Minimum SOC the battery discharges to |
| Number | Max Feed-in Power (OnGrid) | `maxOutPw` | 0–2500 W (10 W steps) | Maximum OnGrid feed-in power (Einspeiseleistung). The Jackery app only offers 800/1200/2500 W presets, but live testing confirmed the device accepts and enforces arbitrary 10 W step values. |
| Number | Default Output Power | `defaultPw` | 0–200 W (10 W steps) | Fallback output power for Benutzerdefiniert mode (workModel=4) when no schedule entry is active. App limit: 200 W. For other values use [schedules](#schedules). |
| Number | Max Grid Feed-In Limit | `maxFeedGrid` | 0–2500 W (10 W steps) | System-level enforced grid feed-in cap. **Distinct from** "Max Feed-In Power" (`maxOutPw`). Confirmed writable via cmd=5 (Issue #11). |
| Switch | Forced Charging | `socForceChg` | on / off | Matches the "Erzwungenes Laden" toggle in the Jackery app. When **off**: grid charging only triggers as an emergency below 2% SOC. When **on**: grid charging triggers as soon as SOC falls below the configured SOC Discharge Limit. |
| Select | Auto Standby Mode | `autoStandby` | invalid / standby / on | Controls auto-standby behaviour |
| Select | Work Mode | `workModel` | Eigenverbrauch / Benutzerdefiniert / Tarifmodus / KI-Modus | Operating mode selector. Note: tariff configuration and KI strategy selection are not accessible; schedules of the custom mode are (see [Schedules](#schedules)). |
| Switch | Auto Standby Allowed | `isAutoStandby` | on / off | Whether auto-standby is permitted |
| Switch | EPS Switch | `swEps` | on / off | Enable/disable EPS (off-grid) output |
| Switch | Off-Grid Fallback | `offGridDown` | on / off | Automatically activate EPS output when grid power is lost. Only effective when EPS Switch is off; if EPS is permanently enabled, this setting has no effect. |
| Switch | Follow Meter Power (Zähler folgen) | `isFollowMeterPw` | on / off | Sub-mode within Benutzerdefiniert (workModel=4): device tracks the SmartMeter to achieve net-zero grid exchange. **Only available when Work Mode = Benutzerdefiniert.** |
| Button | Reboot | – | – | Sends a restart command to the SolarVault (type=1, cmd=5, reboot=1). Useful to restore SmartMeter LAN mode without touching the device or app. |

#### SmartMeter 3P / devType=3 CT devices (HTO907A, Shelly Pro 3EM, and others)

The original integration incorrectly classified devType=3 CT devices as smart plugs instead of CT meters (see [issue #18](https://github.com/Jackery-Official/jackery/issues/18)). This caused the energy flow calculation to receive no CT data at all.

This fork fixes the classification for **all devType=3 devices**, regardless of manufacturer or subType:

| Device | subType | Tested |
|---|---|---|
| Jackery SmartMeter 3P (HTO907A) | 5 | ✅ |
| Shelly Pro 3EM | 2 | ✅ |

Both devices send identical MQTT field names and expose the same **19 sensors**:

| Sensor | MQTT field | Description |
|---|---|---|
| Grid Import Power | `tPhasePw` | Total net grid import power |
| Grid Export Power | `tnPhasePw` | Total net grid export power |
| L1/L2/L3 Import Power | `a/b/cPhasePw` | Per-phase grid import power |
| L1/L2/L3 Export Power | `an/bn/cnPhasePw` | Per-phase grid export power |
| Grid Import Energy | `tPhaseEgy` | Cumulative total grid import energy |
| Grid Export Energy | `tnPhaseEgy` | Cumulative total grid export energy |
| L1/L2/L3 Import Energy | `a/b/cPhaseEgy` | Cumulative per-phase import energy |
| L1/L2/L3 Export Energy | `an/bn/cnPhaseEgy` | Cumulative per-phase export energy |
| Communication Mode | `commMode` | 1 = LAN (local MQTT), 2 = Cloud relay – useful for diagnosing data loss |
| Communication State | `commState` | 1 = online, 0 = offline |
| IP Address | `wip` | IP address of the SmartMeter on the local network |

---

### Links

- **Original integration**: https://github.com/Jackery-Official/jackery
- **ha-freeflow** (custom flow card): https://github.com/csoscd/ha-freeflow
- **Energy Flow Card Plus**: https://github.com/flixlix/energy-flow-card-plus
- **Power Flow Card Plus**: https://github.com/flixlix/power-flow-card-plus
- **Home Assistant MQTT integration**: https://www.home-assistant.io/integrations/mqtt/

---

### Development

#### Running the tests

```bash
uv sync --group test
uv run pytest tests/ -v
```

Tests cover energy-flow calculation logic, MQTT message routing (regression tests for the CT-cache bug), sensor value transforms, and config flow integration tests (using the real HA test framework). Coverage is reported after every run; the minimum threshold is 50 %.

#### Linting & type checking

```bash
uv sync --group lint
uv run ruff check custom_components/jackery/   # linter + import order
uv run mypy custom_components/jackery/         # type checker
python tools/check_translations.py            # translation completeness
```

#### CI pipeline

Every push and pull request runs three GitHub Actions jobs automatically:

| Job | Checks |
|-----|--------|
| **Lint** | Ruff, mypy, translation completeness (`tools/check_translations.py`) |
| **Tests** | pytest with coverage (`--cov-fail-under=50`) |
| **Validate** | HACS validation, Hassfest validation |

[Dependabot](https://docs.github.com/en/code-security/dependabot) is configured to keep GitHub Actions versions up to date (weekly, Mondays).

---

### License

MIT License – see [LICENSE](LICENSE)
