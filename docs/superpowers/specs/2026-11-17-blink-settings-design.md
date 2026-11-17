# Configurable and reliable school alert blinking

The household needs to tune blinking to its lights and get the original light
states back when the alert ends.

Use the integration's existing setup/options forms for `blink_count` (1–50,
default 5) and `blink_interval` (0.2–10 seconds per on/off step, default 1).
Provide English and Bokmål labels and help. Save explicitly to config entry
options; retain existing restored settings when upgrading. Keep `set_config`
compatible and persist its blink changes to the same options.

Snapshot all available blink lights before any turn-off action, wait for each
light command to finish, and restore in cleanup on completion, cancellation,
reload, retrigger and errors. Never treat unknown/unavailable lights as off.
The scope is the existing on/off blink behavior; do not change card UI,
schedules, entity IDs or introduce new dependencies.

## Approaches

Extending the existing forms and run cleanup fits the integration's ownership
and existing API. Card-only controls would leave setup dependent on the card.
Device-native flash effects vary by device and do not provide uniform counts
or timing. The implementation uses the existing forms and explicit commands.

## Verification

Exercise actual Home Assistant flows (save, invalid input, abort, reload),
restored legacy settings, service persistence and delayed light commands.
Cover overlapping turn-off/blink targets, normal completion, stop, reload,
retrigger, unavailable lights and a command failure without stranding peers.
Run the complete package tests, Ruff and hassfest. Commit locally only.
