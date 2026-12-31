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

### Disclaimer

⚠️ **Use this integration at your own risk.** It is not made, checked or supported by Jackery. It is provided as is,
without any warranty. It changes settings of your device over an undocumented interface, and everything said about the
device here comes from own tests and firmware analysis and may be wrong or change with a firmware update. No liability
is accepted for damage to the device, loss of warranty, costs or any other consequences.

---

### What's new

#### 2.10.1 – Parallel mode counters, Off-Grid Auto Shutdown corrected

- **Important:** the switch formerly called *Off-Grid Fallback* does **not** switch the EPS output on when the grid is
  lost. According to the Jackery app it shuts the system down in off-grid operation when the output stays below 25 W
  for the set time (2–24 h); you then have to switch it on manually. It is now called *Off-Grid Auto Shutdown*. If you
  enabled it as a kind of emergency power function, please check it. (Thanks to the community member who found this.)
- The related sensor *Off-Grid Auto Shutdown Time* shows **minutes** (120 = 2 hours), not seconds.
- Two SolarVaults in parallel mode (firmware 1.6.2): the energy counters of the primary unit no longer jump between
  the current and an old value.
- *Max Grid Feed-In Limit* now stops at the hardware limit of the device (1200 W on a SolarVault 3 Pro).

- ⚠️ **Still important:** every change of a schedule or of the default output power is written to the flash memory of
  your SolarVault. Do not change them every few seconds or minutes. [Why](#do-not-write-too-often-flash-wear)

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

With schedules you decide **when** the SolarVault charges or discharges, and **with how much power**. These are the
same schedules as in the app's custom mode: what you set here shows up in the app and the other way round.

**The power has a sign:**

| You enter | What happens |
|---|---|
| `150` | **discharge**: 150 W go from the battery into your house |
| `-400` | **charge**: 400 W are drawn from the grid into the battery |

> **Schedules only run in the work mode *Custom*.** In all other modes they are stored but do nothing.
> The sensor *Schedules Active* tells you whether they are running at the moment.

#### Your first schedule

1. Open **Calendar** in the sidebar and tick **Schedule**.
2. Click **Add event** and choose the calendar *Schedule*.
3. As the **title** enter only the power, e.g. `-400` (a `W` behind it is fine).
4. Enter start and end. Leave *All day* off.
5. Under **Repeat** choose *daily* or *weekly* (with the weekdays you want), without an end date.
6. Save. Then set the **Work Mode** to *Custom* when you want the schedules to run.

#### Change, pause, delete

Click the event in the calendar. When asked, choose **all future events**: single days cannot be changed.

| You want to | Do this |
|---|---|
| change power or time | edit title, start or end |
| pause a schedule | add `⏸` to the title (`-400 W ⏸`), or turn off its switch |
| resume it | remove `⏸`, or turn the switch on |
| delete it | delete the event |

Every schedule also has a **number** (its power) and a **switch** (on/off), named after its times, e.g.
*Schedule 12:00-14:00 power*. Like *Follow Meter Power* they are greyed out unless the work mode is *Custom*.
The calendar works in every mode, so you can prepare schedules in advance.

#### The calendar bothers you while you do not use it?

- **Just hide it in the calendar view:** remove the tick at *Schedule*.
- **Hide the entity:** **Settings → Devices & services → Entities**, open the calendar *Schedule*, click the cog and
  turn off **Visible**. It keeps working and can be shown again at any time.
- **Switch it off completely:** **Settings → Devices & services → Entities**, search for *Schedule*, open the calendar,
  click the cog and turn off **Enabled**. It disappears everywhere, including dashboard cards. Your schedules stay on
  the device and the actions keep working. To edit them in the calendar again, enable it again.

#### Good to know

- At most 2500 W in either direction. Very small values do nothing: charging with 100 W worked, with 20 W not.
- Schedules must not overlap, not even on different weekdays.
- At most 20 schedules.
- A schedule always repeats. For a one-off charge use the [storm warning](#storm-warning).
- Charging costs grid power every time the schedule runs. Delete or pause test schedules.
- ⚠️ Do not change schedules all the time, see [Do not write too often](#do-not-write-too-often-flash-wear).

### Do not write too often (flash wear)

⚠️ **Automations which change schedules or the default output power very often can wear out the memory of your
SolarVault.** A worn out flash memory cannot be repaired by restarting or updating.

The device stores schedules and the *Default Output Power* in the same small block of its flash memory. Every save
erases and rewrites that block; the device does not spread the load over other blocks. Flash memory survives only a
limited number of such cycles.

What writes to it:

- every added, changed, paused or deleted schedule (calendar, number, switch, `jackery.set_schedule`,
  `jackery.delete_schedule`). Since 2.9.1 the integration does not send a schedule which is unchanged compared with
  the list it reads from the device every 30 seconds; the device itself would write unchanged values too
- every *changed* value of the *Default Output Power*
- storm warning windows are stored the same way, in a block of their own

Reading does not write, so simply using the integration causes no wear.

| Saves | Estimated life at 100,000 cycles |
|---|---|
| 10 per day | about 27 years |
| 100 per day | about 2.7 years |
| 1 per minute | about 69 days |
| every 10 seconds | about 12 days |

These figures are an estimate: the behaviour was read from firmware 1.6.0 and not measured, the memory chip is
unknown (100,000 cycles is a common datasheet value) and it may last longer or **shorter**. How other settings are
stored has not been examined. **No guarantee of any kind; you use this at your own risk**, see
[Disclaimer](#disclaimer).

**What to do**

- Write only as often as you really need to. Nobody can tell you a number of changes which is guaranteed to be safe.
- Do **not** regulate the output power continuously, e.g. a zero feed-in automation which adjusts
  *Default Output Power* or a schedule following your meter. For that use the device's own
  *Self-Consumption* mode or *Follow Meter Power*.
- Trigger on a change and not on a time pattern. Unchanged schedules are not sent, but every different value is.
- If your automation has to react to a fluctuating value, change in large steps and limit it, e.g. to a few times
  per hour at most.

### Automations with schedules

⚠️ Read [Do not write too often](#do-not-write-too-often-flash-wear) first.

| What you can do | How |
|---|---|
| add or change a schedule | action `jackery.set_schedule` |
| delete a schedule | action `jackery.delete_schedule` |
| change only the power, or pause | the number and switch of a schedule (*Custom* mode only) |
| switch the work mode | action `select.select_option` on *Work Mode*, option `custom` or `self_consumption` |
| react to the mode | sensor *Schedules Active* |

The entity IDs below are examples. They depend on your Home Assistant language, so pick your own entities in the
editor.

**Give your schedule a name.** With `id` you choose it yourself (at most 12 characters, e.g. `night` or `pv`). The
first call creates the schedule, every later call changes it, and values you leave out are kept:

```yaml
action: jackery.set_schedule
data:
  id: night
  power: -600        # charge with 600 W
  start: "02:00"
  end: "04:00"
  days: [mon, tue, wed, thu, fri]   # leave out for every day
```

```yaml
action: jackery.set_schedule
data:
  id: night
  power: -1200       # same times, more power
```

For schedules you created in the calendar, the `id` is an attribute of their number and switch.

**Use schedules only during the night:**

```yaml
alias: Custom mode at night
triggers:
  - trigger: time
    at: "00:00:00"
    id: custom
  - trigger: time
    at: "06:00:00"
    id: self_consumption
actions:
  - action: select.select_option
    target:
      entity_id: select.jackery_work_mode
    data:
      option: "{{ trigger.id }}"
```

**Charge with your solar surplus.** `sensor.my_solar_surplus` stands for your own sensor: the power in watts which is
available for charging, including what is being charged already.

```yaml
alias: Charge with solar surplus
triggers:
  - trigger: time_pattern
    minutes: "/15"
conditions:
  - condition: state
    entity_id: binary_sensor.jackery_schedules_active
    state: "on"
  - condition: time
    after: "10:00:00"
    before: "16:00:00"
actions:
  - variables:
      surplus: "{{ states('sensor.my_solar_surplus') | int(0) }}"
  - action: jackery.set_schedule
    data:
      id: pv
      start: "10:00"
      end: "16:00"
      power: "{{ -([[surplus, 100] | max, 2500] | min) }}"
      enabled: "{{ surplus >= 100 }}"
```

Every change is stored in the device. We do not know how many changes its memory takes, so do not adjust more often
than you need to (the example does it every 15 minutes).

### Device alerts

When the SolarVault publishes an alert (faults, threshold alarms), the integration fires the Home Assistant event
`jackery_alert` with `device_sn`, `alert_id`, `record_ts` and, if sent, `status`, `startTs`, `endTs`, `manual`:

```yaml
triggers:
  - trigger: event
    event_type: jackery_alert
```

---

### Disabled entities

To keep the device page tidy, **new installations** get the entities which few people need switched off: network
details (IP, MAC, WiFi), technical values, raw status codes, sensors which repeat a switch or number, cell voltages,
the energy per phase of the SmartMeter, reactive/apparent power and the measured battery power. Entities you already have
stay as they are.

To enable one: **Settings → Devices & services → Jackery → device**, open the disabled entities, click the one you
want, then the cog and turn on **Enabled**. Values appear after a short moment. Its history starts at that point.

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

1. **HA sensor** `sensor.jackery_smartmeter_{smartmeter_sn}_communication_mode` shows *Cloud (Relay)* instead of *LAN*
   - *LAN* (`commMode` 1): local MQTT path, measurement data flows normally
   - *Cloud (Relay)* (`commMode` 2): measurements are relayed via Jackery cloud, not available in HA

2. **Jackery app:** The SmartMeter displays "Cloud" instead of "LAN" at the top.

3. **MQTT diagnosis:** The type-101 event contains `"commMode":2` and the measurement fields (`tPhasePw`, `aPhasePw`, etc.) are absent from the body entirely.

**Fix: restart the SolarVault**

Restarting the SolarVault (via the Jackery app or directly on the device) causes the SmartMeter to re-register with the SolarVault and automatically choose the LAN path. After the restart, `communication_mode` should return to *LAN* and measurement data should resume.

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
| Ethernet MAC | `emac` | MAC address of the Ethernet port |
| Scheduled Charge Power | `chargePlanPw` | Charge power of the schedule which applies now, else 0 |
| Max/Min Cell Temperature | `maxCellTemp`, `minCellTemp` | Highest and lowest cell temperature of the battery stack |
| Max/Min Cell Voltage | `maxCellVolt`, `minCellVolt` | Highest and lowest cell voltage of the battery stack |
| Storm Warning Running | type 43, `wps` | On while a storm warning window charges |
| Schedules Active | `workModel` | On in the Custom mode, where schedules run |
| Max Feed Grid Power | `maxFeedGrid` | Maximum grid feed-in power reported by the device (from type-106 status) — also writable, see control entities |

#### New control entities (SolarVault 3 Pro Max)

| Entity type | Entity | MQTT field | Range / Options | Description |
|---|---|---|---|---|
| Number | SOC Charge Limit | `socChgLimit` | 50–100 % | Maximum SOC the battery charges to |
| Number | SOC Discharge Limit | `socDischgLimit` | 5–49 % | Minimum SOC the battery discharges to |
| Number | Max Feed-in Power (OnGrid) | `maxOutPw` | 0–2500 W (10 W steps), upper limit from `maxInvStdPw` (1200 W on a SolarVault 3 Pro, 2500 W on a Pro Max) | Maximum OnGrid feed-in power (Einspeiseleistung). The Jackery app only offers 800/1200/2500 W presets, but live testing confirmed the device accepts and enforces arbitrary 10 W step values. |
| Number | Default Output Power | `defaultPw` | 0–200 W (10 W steps) | Fallback output power for Benutzerdefiniert mode (workModel=4) when no schedule entry is active. App limit: 200 W. For other values use [schedules](#schedules). Do not [write it too often](#do-not-write-too-often-flash-wear). |
| Number | Max Grid Feed-In Limit | `maxFeedGrid` | 0–2500 W (10 W steps) | System-level enforced grid feed-in cap. **Distinct from** "Max Feed-In Power" (`maxOutPw`). Confirmed writable via cmd=5 (Issue #11). |
| Switch | Forced Charging | `socForceChg` | on / off | Matches the "Erzwungenes Laden" toggle in the Jackery app. When **off**: grid charging only triggers as an emergency below 2% SOC. When **on**: grid charging triggers as soon as SOC falls below the configured SOC Discharge Limit. |
| Select | Auto Standby Mode | `autoStandby` | invalid / standby / on | Controls auto-standby behaviour |
| Select | Work Mode | `workModel` | Eigenverbrauch / Benutzerdefiniert / Tarifmodus / KI-Modus | Operating mode selector. Note: tariff configuration and KI strategy selection are not accessible; schedules of the custom mode are (see [Schedules](#schedules)). |
| Switch | Auto Standby Allowed | `isAutoStandby` | on / off | Whether auto-standby is permitted |
| Switch | EPS Switch | `swEps` | on / off | Enable/disable EPS (off-grid) output |
| Switch | Off-Grid Auto Shutdown | `offGridDown` | on / off | Automatic shutdown in off-grid operation: according to the app the system switches itself off when the output stays below 25 W for the set time (2–24 h) and must be switched on manually afterwards. It does **not** switch the EPS output on. Only enable it if you want this. Effect not verified on the device. |
| Switch | Follow Meter Power (Zähler folgen) | `isFollowMeterPw` | on / off | Sub-mode within Benutzerdefiniert (workModel=4): device tracks the SmartMeter to achieve net-zero grid exchange. **Only available when Work Mode = Benutzerdefiniert.** |
| Switch | Storm Warning | `wps` | on / off | Storm warning windows charge only while on. See [Storm warning](#storm-warning). |
| Calendar | Storm Warning | types 40–43 | – | One event per charging window |
| Calendar | Schedule | type 104 | – | Charge and discharge times of the Custom mode. See [Schedules](#schedules). |
| Number + Switch | Schedule {times} | type 104 | −2500…2500 W / on/off | One pair per schedule |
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
