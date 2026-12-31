# Changelog

What changed for users, newest first. Versions marked *pre-release* are offered for testing.
How to install a specific version with HACS: search for the integration in HACS, click the three dots (⋮) next to its
name, choose **Install another version**, then restart Home Assistant.

---

## 2.10.1 – 2026-12-31

**Fixed**
- Two SolarVaults in parallel mode (firmware 1.6.2): the energy counters of the primary unit jumped back and forth
  between the current and an old value. The primary unit sends two counter sets; only the one without a device
  serial number is current. The old one is now ignored for such a unit. Single units and the secondary unit are not
  affected. Reported and traced by a community member.
- The slider *Max Grid Feed-In Limit* now stops at the hardware limit of the device (1200 W on a SolarVault 3 Pro),
  like *Max Feed-in Power (OnGrid)* already does.
- The switch *Off-Grid Fallback* was described wrongly. It does not switch the EPS output on when the grid is lost.
  According to the Jackery app it shuts the system down in off-grid operation when the output stays below 25 W for
  the set time (2, 8, 12 or 24 hours); afterwards it has to be switched on manually. The switch is now called
  *Off-Grid Auto Shutdown*; if you enabled it as an emergency power function, please check it. The effect on the
  device itself is not verified. Entity IDs of existing installations do not change.
- The sensor *Off-Grid Switch Time* is now called *Off-Grid Auto Shutdown Time* and shows minutes (120 = 2 hours)
  instead of seconds.

---

## 2.10.0 – 2026-12-26

**New**
- Two sensors with the battery power as measured by the SolarVault itself, for all battery units together (main unit
  plus expansion batteries): *Battery Charge Power (Measured)* and *Battery Discharge Power (Measured)*. They are
  disabled by default and update about every 30 seconds. The existing *Total Battery Charge/Discharge Power* are
  calculated and update faster. A comparison over 24 hours showed that both agree (median difference 12 W).
  [How to enable one](README.md#disabled-entities)

**Changed**
- **Max Feed-in Power (OnGrid)** can no longer be set higher than the device can deliver (1200 W on a SolarVault 3 Pro,
  2500 W on a Pro Max). Without this information from the device the limit stays 2500 W. (issue #40)

**Fixed**
- A SmartMeter or plug which the SolarVault still lists but reports as not connected (`commState` 0) was shown
  as available with 0 W. Its entities now become unavailable after one minute.

## 2.9.1 – 2026-12-21

**Changed**
- A schedule which is saved without any difference is no longer sent to the SolarVault, to avoid needless writes to
  its flash memory. Changing values are still written every time, see
  [Do not write too often](README.md#do-not-write-too-often-flash-wear).

## 2.9.0 – 2026-12-21

Includes everything of the 2.8.0 pre-release (cell temperature and voltage).

**New**
- **Schedules:** add, change and delete the charge and discharge times of the custom mode in Home Assistant, with
  your own power. Comes as a calendar, a power number and a switch per schedule, a "schedules active" sensor and two
  actions. [How to use it](README.md#schedules)
  Schedules run in the work mode *Custom* only.
- Two new sensors: *Scheduled Charge Power* and *Ethernet MAC*.
- **Storm warning:** set, change and delete charging windows from Home Assistant, e.g. for cheap tariff hours or
  before severe weather. Comes as a switch, a calendar, a "running" sensor and two actions.
  [How to use it](README.md#storm-warning)
- New installations get rarely needed entities disabled. Entities you already have are not changed.
  [How to enable one](README.md#disabled-entities)

**Please note**
- Schedules and the *Default Output Power* are written to the flash memory of the device. Automations which change
  them very often can wear it out (found by firmware analysis, added to the documentation after the release).
  [Details](README.md#do-not-write-too-often-flash-wear)

**You need to act**
- The former sensor "Storm Warning" is now a switch. Check your dashboards and automations.

## 2.8.0 – 2026-12-21 (pre-release)

**New**
- Highest and lowest cell temperature and cell voltage of the batteries (seen with device firmware 1.6.0).

## 2.7.1 – 2026-12-21

**New** (since 2.6.1)
- Expansion batteries (BP2500) show state of charge, charge power and discharge power per battery.

**Fixed**
- Battery power was shown as unavailable while a battery was idle (2.7.0 pre-release).
- No more deprecation warnings about the device registry.
- The SmartMeter model name no longer changes back and forth.

## 2.6.1 – 2026-12-21

**Fixed**
- SmartMeter, plug and CT entities stayed unavailable on newer Home Assistant versions
  ([#36](https://github.com/csoscd/ha-solarvault/issues/36)).

## 2.6.0 – 2026-11-29

**New**
- Optional local polling of the SmartMeter 1P (HTO906A), which delivers no readings via MQTT in cloud mode.
  Nine sensors; enable it in the integration options
  ([#34](https://github.com/csoscd/ha-solarvault/issues/34)).

## 2.5.7 – 2026-11-18

**Fixed**
- With SmartMeter HTTP polling enabled, entities were duplicated with a `_2` suffix. Damaged entities are repaired
  ([#32](https://github.com/csoscd/ha-solarvault/issues/32)).

## 2.5.6 – 2026-11-17

**Fixed**
- Endless "enter your token again" dialog when the serial number was entered in lowercase
  ([#23](https://github.com/csoscd/ha-solarvault/issues/23)). The setup now suggests the uppercase spelling, and a
  silent device is reported as a repair notice instead.

**You need to act**
- If your entry uses a lowercase serial number, delete it and add it again in uppercase.
- Home Assistant 2025.8 or newer is required.

## 2.5.5 – 2026-11-16

**Fixed**
- The integration did not start when another integration (e.g. HomeKit) was installed
  ([#27](https://github.com/csoscd/ha-solarvault/issues/27),
  [#28](https://github.com/csoscd/ha-solarvault/issues/28)).

## 2.5.4 – 2026-11-09

**New**
- The device status shows "Fast charging".

## 2.5.3 – 2026-10-23

**Fixed**
- SmartMeter entities were duplicated on every restart
  ([#25](https://github.com/csoscd/ha-solarvault/issues/25), contributed by @cofade).

## 2.5.2 – 2026-10-20

**Fixed**
- Unexpected values from a plug or meter no longer interrupt updates.
- No sign-in dialog while the integration is shutting down.

## 2.5.1 – 2026-10-14 (pre-release)

**Fixed**
- A failed request for one kind of accessory no longer skips the others.
- Changed options take effect without a manual reload.

## 2.5.0 – 2026-09-23

**New**
- Device alerts are forwarded as the Home Assistant event `jackery_alert`, usable in automations.

## 2.4.3 – 2026-09-18 (pre-release)

**New**
- "Storm Warning" status sensor.

**Changed**
- "Forced Charging" and "Max Feed-in Power" are only available if your device supports them.

## 2.4.2 – 2026-09-17 (pre-release)

**Fixed**
- Home consumption dropped to about 0 W in standby
  ([#21](https://github.com/csoscd/ha-solarvault/issues/21)).

## 2.4.1 – 2026-09-16 (pre-release)

**Fixed**
- Eight robustness fixes, among them errors on every message with SmartMeter HTTP polling enabled.

## 2.4.0 – 2026-08-14

**New**
- Settings dialog: change token and topic prefix without removing the integration.
- Optional local polling of the SmartMeter 3P: voltage, current, reactive and apparent power, power factor and
  grid frequency.

## 2.3.5 – 2026-08-14

**You need to act**
- "Forced Charging" is now a switch (it was a slider). Check your dashboards and automations.

## 2.3.4 – 2026-08-12

**New**
- Shelly Pro 3EM paired with the SolarVault is supported.

## 2.3.3 – 2026-08-06

**Fixed**
- Removes the leftover "Max Feed-in Power" dropdown from 2.3.1 and earlier.

## 2.3.2 – 2026-08-06

**Changed**
- "Max Feed-in Power" accepts any value from 0 to 2500 W (slider instead of a dropdown).

## 2.3.0 and 2.3.1 – 2026-08-05

**New**
- Total charge and discharge power of all batteries together.

**Changed**
- Clearer names: "Main Unit Charge/Discharge Power" and "OnGrid AC Output Power".
- The charge and discharge limit sliders only offer values the device accepts.

## 2.2.0 – 2026-07-27

**New**
- Support for the Jackery Smart Meter D0 Reader
  ([#19](https://github.com/csoscd/ha-solarvault/issues/19)).

## 2.1.0 – 2026-07-27

**New**
- The grid feed-in limit can be set (0–800 W).

## 2.0.3 – 2026-07-26

**New**
- WiFi IP address sensor and an [entity reference](docs/entity-reference.md).

## 2.0.2 – 2026-07-25

**Fixed**
- SmartMeter, battery and plug entities were missing after a restart; duplicate entities are cleaned up.

**New**
- 1200 W option for the SolarVault 3 Pro.

## 2.0.1 – 2026-07-24

**Fixed**
- Home consumption could be negative.

## 2.0.0 – 2026-07-23

**New**
- More than one Jackery device per Home Assistant.
- Re-enter the token when the device rejects it.
- Model and firmware version on the device page; status values as readable text.

## 1.x – 2026-07-10 to 2026-07-17

- **1.3.6 – 1.3.9:** expansion battery sensors stay available; max feed-in as a dropdown; French translation.
- **1.3.0 – 1.3.5:** operating mode, default output power, off-grid fallback and "follow meter" can be set;
  German and English translations.
- **1.2.0 – 1.2.1:** reboot button, auto standby, offline detection and more system values.
- **1.1.66 – 1.1.70:** more diagnostic sensors; home consumption calculation fixed.
- **1.1.63 – 1.1.65:** first release of this fork: SmartMeter 3P recognised correctly and no longer disappearing,
  BP2500 energy sensors.
