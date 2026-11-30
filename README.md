<img src="custom_components/time_for_school/brand/icon.png" alt="" width="96" align="right">

# Time for School (Home Assistant integration)

A "time to leave for school" house alert: at a set time on each school day it
turns off any number of entities (TVs, speakers, ...) and blinks any number of
lights a configurable number of times, then puts the lights back as they were.

Pair it with the [Lovelace Time for School card](https://github.com/mvheimburg/lovelace-time-for-school)
for a weekly schedule editor and a Stop button.

## How it works

```
disarmed ─enable─▶ armed ─alert time─▶ alerting ─done / stop─▶ armed
```

- **armed**: waiting for the next enabled weekday time (`next_fire`).
- **alerting**: `off_entities` receive `homeassistant.turn_off`; every light in
  `blink_lights` blinks `blink_count` times with `blink_interval` seconds
  between on/off steps. Each command finishes before the next wait starts,
  allowing slower lights time to respond. A light that was on blinks off/on
  and ends on; a light that was off blinks on/off and ends off.
- **stop** cancels the blinking and restores each light to its pre-alert state.

From 0.5.0, the original on/off states are captured **before any turn-off
commands**, including when the same light is in both lists. They are explicitly
restored after completion, stop, disable, reload, or a new trigger during a run.
An individual failed blink command does not prevent the other lights from
finishing or the final restoration from being attempted. Lights with a missing,
unknown or unavailable initial state are skipped for blinking. Restoration
failures are logged; an unreachable light cannot be restored until it responds.

There is one **default time** (`time_of_day`, 07:45 to begin with), like the
Personal Wakeup alarm's. Each weekday has its own on/off switch and follows the
default time, unless you give it a time of its own; **use default** puts it back
on the default. A master `enabled` switch disarms everything, and `skip_next`
skips exactly one occurrence.

Upgrading from 0.3 or earlier, where every day had its own time: the most common
time of the school days becomes the default, and only days with a different time
keep it as their own. The alert times do not change.

## Installation (HACS)

1. Add this repository as a custom repository in HACS (category *Integration*).
2. Install **Time for School** and restart Home Assistant.
3. Add the integration from **Settings → Devices & services**, pick the
   entities to turn off, the lights to blink, and the blink settings.

## Blink settings

From 0.5.0, open **Settings → Devices & services → Time for School → Configure**
to adjust blinking for the house. The setup and Configure forms support English
and Norwegian Bokmål. No card or YAML is needed for these settings.

| Setting | Range | Default |
| --- | --- | --- |
| Number of blinks | 1–50 complete blinks per light | 5 |
| Seconds between on/off steps | 0.2–10 seconds | 1 second |

For slower lights, increase the interval. For example, 2 seconds adds a 2-second
pause between commands; service response time adds to the sequence duration.
There is no extra pause after the final step. Each complete blink has two
commands. Save applies the
settings; closing the form without saving leaves the saved configuration alone.
Existing blink settings are kept on upgrade and shown in Configure.

One sensor entity is created per config entry, on a device named after the
name entered during setup. Its entity ID is that name plus `_school` in any
Home Assistant language (`Barna` creates `sensor.barna_school`, from 0.3.0;
existing entity IDs are kept). Its state is `disarmed`, `armed` or `alerting`. All schedule settings are changed from the
card or the services below and survive restarts.

## Services

All services target the sensor entity.

| Service | Fields | What it does |
| --- | --- | --- |
| `time_for_school.set_config` | `enabled`, `time_of_day`, `schedule`, `blink_count`, `blink_interval`, `skip_next`, `off_entities`, `blink_lights` | Update settings. `time_of_day` is the default time (0.4.0). `schedule` is a partial map like `{mon: {enabled: true, time: "08:10"}, sat: {enabled: false}, fri: {use_default: true}}`. Device lists replace the previous selection; use `[]` to clear a list. |
| `time_for_school.set_day` | `day` (`mon`..`sun`), `enabled`, `time`, `use_default` | Change one weekday. `time` gives it a time of its own; `use_default: true` (0.4.0) makes it follow the default time again, as does a `time` equal to the default. |
| `time_for_school.trigger_now` | | Run the alert now. |
| `time_for_school.stop` | | Stop a running alert and restore the lights. |

Device selections and blink settings are saved in the integration options and
survive restarts. The `set_config` service updates these same blink settings.
Changing either during an alert stops it and restores the original lights
before reloading the entry with the new settings.

## Attributes

`enabled`, `time_of_day`, `schedule` (per weekday `{enabled, time, custom}`:
`time` is the time that day's alert fires, `custom` whether it is the day's own
rather than the default; from 0.4.0), `blink_count`,
`blink_interval`, `skip_next`, `next_fire`, `skipped_fire`, `run_started`,
`off_entities`, `blink_lights`, `can_stop`.

## Events

`time_for_school_event` with `entity_id` and `type`:

| `type` | Extra | When |
| --- | --- | --- |
| `triggered` | | The alert starts |
| `finished` | | Blinking completed |
| `stopped` | `reason`: `user` or `disabled` | Stopped early |
| `skipped` | `fire_time` | An occurrence was skipped via `skip_next` |

## Development

```bash
pip install -r requirements_test.txt
pytest
ruff check custom_components tests
```

Releases are automatic: bump `version` in both `pyproject.toml` and
`custom_components/time_for_school/manifest.json`, merge to `main`, and the
release workflow tags `v<version>` and publishes a GitHub release.
