# Jackery SolarVault – Entity Reference

This document answers the most common question when setting up dashboards:
**which sensor should I use for what?**

> New installations get rarely needed entities disabled, see
> [Disabled entities](../README.md#disabled-entities).

## Entity ID naming convention

Home Assistant builds entity IDs from the **device name** and the **entity display name**:

```
Main device:       {domain}.jackery_{entity_name_slug}
SmartMeter:        {domain}.jackery_smartmeter_{smartmeter_sn}_{entity_name_slug}
Smart plug:        {domain}.jackery_plug_{plug_sn}_{entity_name_slug}
Expansion battery: {domain}.jackery_battery_{battery_sn}_{entity_name_slug}
D0 Reader / CT:    {domain}.jackery_collector_{sn}_{entity_name_slug}
```

Example: `sensor.jackery_solar_power`, `sensor.jackery_smartmeter_ac1518779cb4_l1_import_power`.

The tables below show the IDs of an English installation. The slug is derived from the entity **display name**
(not the internal `sensor_id`) in the language Home Assistant used when the entity was created, so IDs differ on
non-English systems. Renaming a device or a second integration entry (suffix `_2`) also changes them.

Find your entity IDs under **Developer Tools → States** (search for `jackery`),
or under **Settings → Devices & Services → Jackery → your device → entity list**.

---

## Quick start: sensors for a simple energy dashboard

### Real-time power (W)

| What you need | Entity name | entity_id | Notes |
|---|---|---|---|
| Solar production | Solar Power | `sensor.jackery_solar_power` | Combined PV input |
| Grid draw | Grid Import Power | `sensor.jackery_smartmeter_{smartmeter_sn}_grid_import_power` | **SmartMeter** — preferred ¹ |
| Grid feed-in | Grid Export Power | `sensor.jackery_smartmeter_{smartmeter_sn}_grid_export_power` | **SmartMeter** — preferred ¹ |
| Battery charging | Total Battery Charge Power | `sensor.jackery_total_battery_charge_power` | Covers all battery units |
| Battery discharging | Total Battery Discharge Power | `sensor.jackery_total_battery_discharge_power` | Covers all battery units |
| Battery state of charge | BMS SOC | `sensor.jackery_bms_soc` | Combined SOC across all units ² |
| Home consumption | Home Power | `sensor.jackery_home_power` | Calculated |
| EPS output | EPS Output Power | `sensor.jackery_eps_output_power` | Off-grid socket |

### Cumulative energy (kWh) — HA Energy Dashboard slots

| Dashboard slot | Entity name | entity_id | Notes |
|---|---|---|---|
| Solar production | Solar Energy | `sensor.jackery_solar_energy` | — |
| Grid consumption | Grid Import Energy | `sensor.jackery_smartmeter_{smartmeter_sn}_grid_import_energy` | **SmartMeter** — preferred ¹ |
| Grid return | Grid Export Energy | `sensor.jackery_smartmeter_{smartmeter_sn}_grid_export_energy` | **SmartMeter** — preferred ¹ |
| Battery charge | Battery Charge Energy | `sensor.jackery_battery_charge_energy` | — |
| Battery discharge | Battery Discharge Energy | `sensor.jackery_battery_discharge_energy` | — |

> ¹ **Why prefer SmartMeter sensors for grid?**
> The SolarVault also exposes `Grid Import Power` / `OnGrid AC Output Power` (from `inOngridPw` / `outOngridPw`).
> These measure power flow at the SolarVault's own grid connection — **not** total house consumption.
> The SmartMeter 3P sits at the main meter point and measures everything, making it the correct
> source for grid billing-equivalent figures and the HA Energy Dashboard.
> If you don't have a SmartMeter, use the SolarVault sensors as a fallback
> (`sensor.jackery_grid_import_power` / `sensor.jackery_ongrid_ac_output_power`).
>
> ² **Why BMS SOC, not Battery SOC?**
> `Battery SOC` (`batSoc`) reports the SOC of the main SolarVault unit only.
> `BMS SOC` (`soc`) reports the **weighted average** across all connected battery units
> (e.g. SolarVault 3 Pro Max + BP2500). Use BMS SOC in multi-unit setups.

---

## Sensor categories

| Category | Count | When useful |
|---|---|---|
| Core dashboard sensors (above) | ~12 | Always |
| Per-PV-string: PV1–PV4 power + energy | 8 | Monitoring individual strings |
| SmartMeter: per-phase L1/L2/L3 import + export (power + energy) | 12 | Phase-balance analysis |
| SmartMeter: diagnostics (commMode, commState, IP) | 3 | Diagnosing SmartMeter connection issues |
| Energy-flow breakdowns (PV→Battery, Battery→Grid, …) | ~15 | Sankey diagrams, detailed analytics |
| EPS (off-grid socket) power + energy | 4 | Off-grid monitoring |
| Expansion battery (BP2500): SOC, power, energy (per battery) | 5 | Multi-battery setups |
| Inverter stack, grid AC side | 4 | Detailed inverter diagnostics |
| Diagnostics + configuration (WiFi, IP, limits, status) | ~60 | Troubleshooting, automations |

---

## Full main-device sensor list

### Battery

| Entity name | entity_id | MQTT field | Notes |
|---|---|---|---|
| Battery SOC | `sensor.jackery_battery_soc` | `batSoc` | Main unit only |
| BMS SOC | `sensor.jackery_bms_soc` | `soc` | All units combined |
| Main Unit Charge Power | `sensor.jackery_main_unit_charge_power` | `batInPw` | Main unit |
| Main Unit Discharge Power | `sensor.jackery_main_unit_discharge_power` | `batOutPw` | Main unit |
| Total Battery Charge Power | `sensor.jackery_total_battery_charge_power` | calculated | All units |
| Total Battery Discharge Power | `sensor.jackery_total_battery_discharge_power` | calculated | All units |
| Battery Charge Power (Measured) | `sensor.jackery_battery_charge_power_measured` | `batInPw` of type 106 | All units, measured by the device, updated about every 30 s, disabled by default |
| Battery Discharge Power (Measured) | `sensor.jackery_battery_discharge_power_measured` | `batOutPw` of type 106 | All units, measured by the device, updated about every 30 s, disabled by default |
| Battery Net Power | `sensor.jackery_battery_net_power` | calculated | Positive = charging |
| Battery Temperature | `sensor.jackery_battery_temperature` | `cellTemp` | ×0.1 °C |
| Max Cell Temperature | `sensor.jackery_max_cell_temperature` | `maxCellTemp` | ×0.1 °C, whole stack, firmware 1.6.0 |
| Min Cell Temperature | `sensor.jackery_min_cell_temperature` | `minCellTemp` | ×0.1 °C |
| Max Cell Voltage | `sensor.jackery_max_cell_voltage` | `maxCellVolt` | ×0.0001 V |
| Min Cell Voltage | `sensor.jackery_min_cell_voltage` | `minCellVolt` | ×0.0001 V |
| Battery Count | `sensor.jackery_battery_count` | `batNum` | Number of packs |
| Battery State | `sensor.jackery_battery_state` | `batState` | 0/1/2 |
| Battery Charge Energy | `sensor.jackery_battery_charge_energy` | `batChgEgy` | ×0.01 kWh |
| Battery Discharge Energy | `sensor.jackery_battery_discharge_energy` | `batDisChgEgy` | ×0.01 kWh |

### Solar (PV)

| Entity name | entity_id | MQTT field |
|---|---|---|
| Solar Power | `sensor.jackery_solar_power` | `pvPw` |
| Solar Power PV1–PV4 | `sensor.jackery_solar_power_pv1` … | `pv1`…`pv4` |
| Solar Energy | `sensor.jackery_solar_energy` | `pvEgy` |
| Solar Energy PV1–PV4 | `sensor.jackery_solar_energy_pv1` … | `pv1Egy`…`pv4Egy` |

### Grid (SolarVault-side)

| Entity name | entity_id | MQTT field | Notes |
|---|---|---|---|
| Grid Import Power | `sensor.jackery_grid_import_power` | `inOngridPw` | SolarVault port only |
| OnGrid AC Output Power | `sensor.jackery_ongrid_ac_output_power` | `outOngridPw` | SolarVault port only |
| Grid Net Power | `sensor.jackery_grid_net_power` | calculated | Import − Export |
| Grid Import Energy | `sensor.jackery_grid_import_energy` | `inOngridEgy` | |
| Grid Export Energy | `sensor.jackery_grid_export_energy` | `outOngridEgy` | |
| Grid AC Input Power | `sensor.jackery_grid_ac_input_power` | `gridInPw` | Type-106 |
| Grid AC Output Power | `sensor.jackery_grid_ac_output_power` | `gridOutPw` | Type-106 |
| Max Output Power (OnGrid) | `sensor.jackery_max_output_power_ongrid` | `maxOutPw` | → also a number entity |
| Max Feed Grid Power | `sensor.jackery_max_feed_grid_power` | `maxFeedGrid` | Type-106; also a writable number entity (see Control Entities) |

### EPS (off-grid socket)

| Entity name | entity_id | MQTT field |
|---|---|---|
| EPS Output Power | `sensor.jackery_eps_output_power` | `swEpsOutPw` |
| EPS Input Power | `sensor.jackery_eps_input_power` | `swEpsInPw` |
| EPS Output Energy | `sensor.jackery_eps_output_energy` | `outEpsEgy` |
| EPS Input Energy | `sensor.jackery_eps_input_energy` | `inEpsEgy` |
| EPS State | `sensor.jackery_eps_state` | `swEpsState` |
| EPS Switch Status | `sensor.jackery_eps_switch_status` | `swEps` |

### Energy flow breakdowns (type-23, cumulative)

| Entity name | entity_id | MQTT field |
|---|---|---|
| PV to Battery Energy | `sensor.jackery_pv_to_battery_energy` | `pvOtBatEgy` |
| PV to AC Energy | `sensor.jackery_pv_to_ac_energy` | `pvOtAcEgy` |
| PV to Grid Energy | `sensor.jackery_pv_to_grid_energy` | `pvOtOngridEgy` |
| Battery to AC Energy | `sensor.jackery_battery_to_ac_energy` | `batOtAcEgy` |
| Battery to Grid Energy | `sensor.jackery_battery_to_grid_energy` | `batOtGridEgy` |
| Grid to Battery Energy | `sensor.jackery_grid_to_battery_energy` | `ongridOtBatEgy` |
| Grid to AC Load Energy | `sensor.jackery_grid_to_ac_load_energy` | `ongridOtAcLoadEgy` |
| AC to Battery Energy | `sensor.jackery_ac_to_battery_energy` | `acOtBatEgy` |
| AC to Grid Energy | `sensor.jackery_ac_to_grid_energy` | `acOtOngridEgy` |

### Status and diagnostics

| Entity name | entity_id | MQTT field | Notes |
|---|---|---|---|
| Device Status | `sensor.jackery_device_status` | `stat` | ENUM |
| OnGrid Status | `sensor.jackery_ongrid_status` | `ongridStat` | ENUM |
| CT Status | `sensor.jackery_ct_status` | `ctStat` | ENUM |
| Grid Meter Link | `sensor.jackery_grid_meter_link` | `gridSate` | ENUM |
| Home Power | `sensor.jackery_home_power` | calculated | Estimated home load |
| Home Load Power (Estimated) | `sensor.jackery_home_load_power_estimated` | `otherLoadPw` | Type-106 |
| CT Import Energy | `sensor.jackery_ct_import_energy` | `inCtEgy` | Firmware post-2026-07 |
| CT Export Energy | `sensor.jackery_ct_export_energy` | `outCtEgy` | Firmware post-2026-07 |
| WiFi Signal | `sensor.jackery_wifi_signal` | `wsig` | dBm |
| WiFi SSID | `sensor.jackery_wifi_ssid` | `wname` | |
| WLAN IP | `sensor.jackery_wlan_ip` | `wip` | |
| Ethernet Connected | `sensor.jackery_ethernet_connected` | `ethPort` | |
| Ethernet IP | `sensor.jackery_ethernet_ip` | `eip` | |
| Ethernet MAC | `sensor.jackery_ethernet_mac` | `emac` | |
| Device Capability | `sensor.jackery_device_capability` | `ability` | Bitmask |
| Function Enable Flags | `sensor.jackery_function_enable_flags` | `funcEnable` | Bitmask |
| SOC Charge Limit | `sensor.jackery_soc_charge_limit` | `socChgLimit` | Also writable |
| SOC Discharge Limit | `sensor.jackery_soc_discharge_limit` | `socDischgLimit` | Also writable |
| Energy Plan Power | `sensor.jackery_energy_plan_power` | `energyPlanPw` | |
| Scheduled Charge Power | `sensor.jackery_scheduled_charge_power` | `chargePlanPw` | Power of the charge schedule which applies now, else 0. Outside Custom mode nothing is drawn. |
| Standby Power Threshold | `sensor.jackery_standby_power_threshold` | `standbyPw` | |
| PV Max Charge Power | `sensor.jackery_pv_max_charge_power` | `pvMaxChgPower` | |
| Max System Output Power | `sensor.jackery_max_system_output_power` | `maxSysOutPw` | |
| Max System Input Power | `sensor.jackery_max_system_input_power` | `maxSysInPw` | |
| Off-Grid Auto Shutdown Time | `sensor.jackery_off_grid_switch_time` | `offGridTime` | Minutes |
| Max Inverter Standby Power | `sensor.jackery_max_inverter_standby_power` | `maxInvStdPw` | |
| Max Grid Standby Power | `sensor.jackery_max_grid_standby_power` | `maxGridStdPw` | |
| Inverter Stack Input Power | `sensor.jackery_inverter_stack_input_power` | `stackInPw` | |
| Inverter Stack Output Power | `sensor.jackery_inverter_stack_output_power` | `stackOutPw` | |
| Grid Side Input Power | `sensor.jackery_grid_side_input_power` | `inGridSidePw` | |
| Grid Side Output Power | `sensor.jackery_grid_side_output_power` | `outGridSidePw` | |

---

## Control entities

| Type | Entity name | entity_id | MQTT field | Notes |
|---|---|---|---|---|
| Select | Work Mode | `select.jackery_work_mode` | `workModel` | Eigenverbrauch / Benutzerdefiniert / Tarifmodus / KI-Modus |
| Select | Auto Standby Mode | `select.jackery_auto_standby_mode` | `autoStandby` | invalid / standby / on |
| Number | Max Feed-in Power (OnGrid) | `number.jackery_max_feed_in_power_ongrid` | `maxOutPw` | 0–2500 W in 10 W steps (house AC bus) |
| Number | SOC Charge Limit | `number.jackery_soc_charge_limit` | `socChgLimit` | 50–100 % (device-enforced) |
| Number | SOC Discharge Limit | `number.jackery_soc_discharge_limit` | `socDischgLimit` | 5–49 % (device-enforced) |
| Switch | Forced Charging | `switch.jackery_forced_charging` | `socForceChg` | on / off |
| Number | Default Output Power | `number.jackery_default_output_power` | `defaultPw` | 0–200 W, Benutzerdefiniert mode. ⚠️ Stored in flash, do not [change it all the time](../README.md#do-not-write-too-often-flash-wear) |
| Number | Max Grid Feed-in Limit | `number.jackery_max_grid_feed_in_limit` | `maxFeedGrid` | 0–2500 W (upper limit from `maxInvStdPw`, e.g. 1200 W on a SolarVault 3 Pro) — limits export to the **public electricity grid** (not house supply); app label "Einspeiseleistungsgrenze". Distinct from Max Feed-in Power (OnGrid) which limits the house AC bus. Only visible when the device is actually exporting to the grid; in Eigenverbrauch mode with near-zero net export the limit appears inactive. |
| Switch | Auto Standby Allowed | `switch.jackery_auto_standby_allowed` | `isAutoStandby` | |
| Switch | EPS Switch | `switch.jackery_eps_switch` | `swEps` | |
| Switch | Off-Grid Auto Shutdown | `switch.jackery_off_grid_fallback` | `offGridDown` | Automatic shutdown in off-grid operation (output below 25 W for the set time, manual power-on afterwards). Does **not** switch EPS on. Entity ID of existing installations keeps the old name. |
| Switch | Storm Warning | `switch.jackery_storm_warning` | `wps` | Replaces the former sensor. Windows charge only while on. |
| Calendar | Storm Warning | `calendar.jackery_storm_warning` | types 40–43 | One event per charging window |
| Binary sensor | Storm Warning Running | `binary_sensor.jackery_storm_warning_running` | `status`, `wps` | Attributes `id`, `start`, `end` |
| Calendar | Schedule | `calendar.jackery_schedule` | type 104 | One series per schedule, title = signed power |
| Number | Schedule {times} power | one per schedule | `pw`, `mode` | −2500…2500 W; negative charges. Unavailable outside Custom mode |
| Switch | Schedule {times} | one per schedule | `sysSwitch` | Unavailable outside Custom mode |
| Binary sensor | Schedules Active | `binary_sensor.jackery_schedules_active` | `workModel` | On in the Custom mode |
| Switch | Follow Meter Power | `switch.jackery_follow_meter_power` | `isFollowMeterPw` | Only available in Benutzerdefiniert mode |
| Button | Reboot | `button.jackery_reboot` | `reboot=1` | Useful to restore SmartMeter LAN mode |

---

## Device hierarchy

Sub-devices (SmartMeter, smart plug, CT) appear as their own devices in Home Assistant and are linked to the
SolarVault device ("Connected via"). Expansion batteries are linked the same way.

---

## SmartMeter 3P sensors (HTO907A, devType=3, subType=5)

These sensors belong to the SmartMeter sub-device. Their entity IDs include the SmartMeter's serial number.

### Power (real-time, type-101)

| Entity name | entity_id | MQTT field |
|---|---|---|
| Grid Import Power | `sensor.jackery_smartmeter_{smartmeter_sn}_grid_import_power` | `tPhasePw` |
| Grid Export Power | `sensor.jackery_smartmeter_{smartmeter_sn}_grid_export_power` | `tnPhasePw` |
| L1 Import Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l1_import_power` | `aPhasePw` |
| L2 Import Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l2_import_power` | `bPhasePw` |
| L3 Import Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l3_import_power` | `cPhasePw` |
| L1 Export Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l1_export_power` | `anPhasePw` |
| L2 Export Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l2_export_power` | `bnPhasePw` |
| L3 Export Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l3_export_power` | `cnPhasePw` |

### Energy (cumulative, type-23)

> ⚠️ **Note: these energy sensors are NOT phase-saldated.**
> `Grid Import Energy` and `Grid Export Energy` accumulate per-phase gross values independently.
> If L1 imports 200 W while L3 exports 180 W simultaneously, both counters increase — the net
> grid exchange of 20 W is not what is counted. This differs from a traditional Ferraris meter,
> which nets all phases.
>
> For phase-saldated energy values (matching a Ferraris meter), use HA's **Riemann Sum Integration**
> helper on `Grid Import Power` (`tPhasePw`) and `Grid Export Power` (`tnPhasePw`) — these power
> sensors are already phase-saldated (net across all phases).

| Entity name | entity_id | MQTT field |
|---|---|---|
| Grid Import Energy | `sensor.jackery_smartmeter_{smartmeter_sn}_grid_import_energy` | `tPhaseEgy` |
| Grid Export Energy | `sensor.jackery_smartmeter_{smartmeter_sn}_grid_export_energy` | `tnPhaseEgy` |
| L1 Import Energy | `sensor.jackery_smartmeter_{smartmeter_sn}_l1_import_energy` | `aPhaseEgy` |
| L2 Import Energy | `sensor.jackery_smartmeter_{smartmeter_sn}_l2_import_energy` | `bPhaseEgy` |
| L3 Import Energy | `sensor.jackery_smartmeter_{smartmeter_sn}_l3_import_energy` | `cPhaseEgy` |
| L1 Export Energy | `sensor.jackery_smartmeter_{smartmeter_sn}_l1_export_energy` | `anPhaseEgy` |
| L2 Export Energy | `sensor.jackery_smartmeter_{smartmeter_sn}_l2_export_energy` | `bnPhaseEgy` |
| L3 Export Energy | `sensor.jackery_smartmeter_{smartmeter_sn}_l3_export_energy` | `cnPhaseEgy` |

### Diagnostics

| Entity name | entity_id | MQTT field | Notes |
|---|---|---|---|
| Communication Mode | `sensor.jackery_smartmeter_{smartmeter_sn}_communication_mode` | `commMode` | `lan` / `cloud` — see below |
| Communication State | `sensor.jackery_smartmeter_{smartmeter_sn}_communication_state` | `commState` | `online` / `offline` |
| IP Address | `sensor.jackery_smartmeter_{smartmeter_sn}_ip_address` | `wip` | |

### Additional sensors via HTTP (optional, v2.4.0+)

Enable via Options Flow (Settings → Devices & Services → Jackery → ⚙ Configure → "Poll SmartMeter 3P (HTO907A) via HTTP").

These sensors use the SmartMeter's local HTTP API (`GET /api/measurement`, no authentication). The SmartMeter's IP is learned from the `wip` MQTT field automatically. Unique IDs use the pattern `jackery_{device_sn}_http_sm_{smartmeter_sn}_{key}`.

| Entity name | entity_id | HTTP field | Source |
|---|---|---|---|
| L1 Voltage | `sensor.jackery_smartmeter_{smartmeter_sn}_l1_voltage` | `volt1` | HTTP |
| L2 Voltage | `sensor.jackery_smartmeter_{smartmeter_sn}_l2_voltage` | `volt2` | HTTP |
| L3 Voltage | `sensor.jackery_smartmeter_{smartmeter_sn}_l3_voltage` | `volt3` | HTTP |
| L1 Current | `sensor.jackery_smartmeter_{smartmeter_sn}_l1_current` | `curr1` | HTTP |
| L2 Current | `sensor.jackery_smartmeter_{smartmeter_sn}_l2_current` | `curr2` | HTTP |
| L3 Current | `sensor.jackery_smartmeter_{smartmeter_sn}_l3_current` | `curr3` | HTTP |
| L1 Reactive Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l1_reactive_power` | `rep1` | HTTP |
| L2 Reactive Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l2_reactive_power` | `rep2` | HTTP |
| L3 Reactive Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l3_reactive_power` | `rep3` | HTTP |
| L1 Apparent Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l1_apparent_power` | `ap1` | HTTP |
| L2 Apparent Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l2_apparent_power` | `ap2` | HTTP |
| L3 Apparent Power | `sensor.jackery_smartmeter_{smartmeter_sn}_l3_apparent_power` | `ap3` | HTTP |
| L1 Power Factor | `sensor.jackery_smartmeter_{smartmeter_sn}_l1_power_factor` | `fact1` × 0.001 | HTTP |
| L2 Power Factor | `sensor.jackery_smartmeter_{smartmeter_sn}_l2_power_factor` | `fact2` × 0.001 | HTTP |
| L3 Power Factor | `sensor.jackery_smartmeter_{smartmeter_sn}_l3_power_factor` | `fact3` × 0.001 | HTTP |
| Grid Frequency | `sensor.jackery_smartmeter_{smartmeter_sn}_grid_frequency` | `freq` | HTTP |

> **commMode: `cloud` means no measurement data**
> The SmartMeter can switch autonomously from LAN (local MQTT) to Cloud relay mode after
> internet outages. In Cloud mode `commState` stays `online`, but all measurement fields
> (`tPhasePw`, `aPhasePw`, etc.) are absent — all power sensors show the last known value.
> **Fix:** Restart the SolarVault (via the Jackery app or the `Reboot` button entity) to
> force the SmartMeter back to LAN mode.

---

## SmartMeter 1P sensors (HTO906A, devType=3, subType=4)

The HTO906A is a single-phase SmartMeter (`JA-IOT1PA`, `type:4002`). It appears in MQTT type-101
messages with metadata only — **no measurement fields are present via MQTT** (the SolarVault polls
the HTO906A over HTTP instead). Enable HTTP polling under Options to get sensor data.

### Diagnostics (via MQTT type-101)

| Entity name | entity_id | MQTT field | Notes |
|---|---|---|---|
| Communication Mode | `sensor.jackery_smartmeter_{smartmeter_sn}_communication_mode` | `commMode` | `lan` / `cloud` |
| Communication State | `sensor.jackery_smartmeter_{smartmeter_sn}_communication_state` | `commState` | `online` / `offline` |
| IP Address | `sensor.jackery_smartmeter_{smartmeter_sn}_ip_address` | `wip` | HTO906A IP on the local network |

### Sensors via HTTP (v2.6.0+, optional)

Enable via Options Flow (Settings → Devices & Services → Jackery → ⚙ Configure →
"Poll SmartMeter 1P (HTO906A) via HTTP").

The SmartMeter's IP is learned from the `wip` MQTT field automatically.
Unique IDs use the pattern `jackery_{device_sn}_http_sm1p_{smartmeter_sn}_{key}`.

| Entity name | entity_id | HTTP field | Notes |
|---|---|---|---|
| Voltage | `sensor.jackery_smartmeter_{smartmeter_sn}_voltage` | `volt` | V |
| Current | `sensor.jackery_smartmeter_{smartmeter_sn}_current` | `curr` | A |
| Power | `sensor.jackery_smartmeter_{smartmeter_sn}_power` | `power` | W (negative = export) |
| Reactive Power | `sensor.jackery_smartmeter_{smartmeter_sn}_reactive_power` | `rep` | VAr |
| Apparent Power | `sensor.jackery_smartmeter_{smartmeter_sn}_apparent_power` | `ap` | VA |
| Power Factor | `sensor.jackery_smartmeter_{smartmeter_sn}_power_factor` | `fact` × 0.001 | – |
| Grid Frequency | `sensor.jackery_smartmeter_{smartmeter_sn}_grid_frequency` | `freq` | Hz |
| Energy Import | `sensor.jackery_smartmeter_{smartmeter_sn}_energy_import` | `engy` | kWh |
| Energy Export | `sensor.jackery_smartmeter_{smartmeter_sn}_energy_export` | `engyo` | kWh |

> **Note:** The `Power` field can be negative (export). Unlike the HTO907A, there are no per-phase
> fields — the HTO906A is single-phase.

> **commMode: `cloud` means no MQTT measurement data**
> The HTO906A does not send power values via MQTT regardless of `commMode` — the SolarVault always
> polls it over HTTP. If HTTP polling is disabled, no measurement data is available at all.

---

## Expansion battery sensors (BP2500, devType=1, subType=0)

Entity IDs include the BP2500's serial number. SOC and power (since v2.7.0) appear only if the SolarVault answers the battery poll, and become unavailable after
60 s without an answer. An idle battery reports no power fields; the power sensors then show 0 W. The energy counters update about every 10 minutes.

| Entity name | entity_id | MQTT field |
|---|---|---|
| SOC | `sensor.jackery_battery_{bp2500_sn}_soc` | `batSoc` (%) |
| Charge Power | `sensor.jackery_battery_{bp2500_sn}_charge_power` | `inPw` (W) |
| Discharge Power | `sensor.jackery_battery_{bp2500_sn}_discharge_power` | `outPw` (W) |
| Charge Energy | `sensor.jackery_battery_{bp2500_sn}_charge_energy` | `inEgy` (×0.01 kWh) |
| Discharge Energy | `sensor.jackery_battery_{bp2500_sn}_discharge_energy` | `outEgy` (×0.01 kWh) |

---

## Smart Meter D0 Reader sensors (HTO910A, devType=4, subType=7)

The **Jackery Smart Meter D0 Reader** reads the optical D0 infrared interface (IEC 62056-21 / SML) of German electricity meters. It reports the totals that the meter itself measures — no per-phase breakdown. The underlying household connection can still be 3-phase.

Entity IDs include the HTO910A's serial number.

| Entity name | entity_id | MQTT field | Notes |
|---|---|---|---|
| Grid Import Power | `sensor.jackery_collector_{hto910a_sn}_grid_import_power` | `inPw` | Total grid import (W) |
| Grid Export Power | `sensor.jackery_collector_{hto910a_sn}_grid_export_power` | `outPw` | Total grid export (W) |
| Communication State | `sensor.jackery_collector_{hto910a_sn}_communication_state` | `commState` | Online / Offline |
| Communication Mode | `sensor.jackery_collector_{hto910a_sn}_communication_mode` | `commMode` | LAN / Cloud (Relay) |
| IP Address | `sensor.jackery_collector_{hto910a_sn}_ip_address` | `wip` | HTO910A IP |

> **For Energy Dashboard:** Use `Grid Import Power` and `Grid Export Power` from the D0 Reader — they reflect exactly what the electricity meter measures. The same `jackery_home_power` formula applies as with the HTO907A.

---

## Energy Flow Card Plus configuration

```yaml
type: custom:energy-flow-card-plus
entities:
  solar:
    entity: sensor.jackery_solar_power
  grid:
    entity:
      consumption: sensor.jackery_smartmeter_{smartmeter_sn}_grid_import_power   # SmartMeter preferred
      production: sensor.jackery_smartmeter_{smartmeter_sn}_grid_export_power    # SmartMeter preferred
  battery:
    entity:
      consumption: sensor.jackery_total_battery_charge_power
      production: sensor.jackery_total_battery_discharge_power
    state_of_charge: sensor.jackery_bms_soc
  home:
    entity: sensor.jackery_home_power
```

If you don't have a SmartMeter, replace the grid sensors with:
```yaml
  grid:
    entity:
      consumption: sensor.jackery_grid_import_power
      production: sensor.jackery_ongrid_ac_output_power
```

---

## Migration von der Original-Integration (Jackery-Official/jackery)

Wenn du von der Original-Integration auf diesen Fork wechselst, ändern sich folgende Entity-IDs:

| Original (Upstream) | Dieser Fork | Grund |
|---|---|---|
| `sensor.jackery_average_soc` | `sensor.jackery_bms_soc` | Klarerer Name |
| `sensor.jackery_work_mode` | `select.jackery_work_mode` | Ersetzt durch actionable Select |
| `number.jackery_max_output_power_ongrid` | `number.jackery_max_feed_in_power_ongrid` | Slider 0–2500 W in 10-W-Schritten |
| `switch.jackery_...` (unique_id Format) | … | Abweichendes unique_id Schema |

Die Integration führt bei der ersten Einrichtung eine automatische Migration durch.
Automationen und Dashboards die auf die alten Entity-IDs referenzieren müssen manuell
aktualisiert werden.
