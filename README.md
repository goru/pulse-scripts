# pulse-scripts

Small PulseAudio scripts for desktops without a full desktop environment
(e.g. a tiling Wayland compositor), meant to be bound to keys or run from
an idle daemon. They work with PulseAudio and with PipeWire via
`pipewire-pulse`.

## Requirements

- `pactl` and `parec` (e.g. `pulseaudio-utils`, or `libpulse` tools
  alongside `pipewire-pulse`)
- `bash`
- Python 3 (for `pa-until-silent.py`; standard library only)

## Scripts

### `pactl-set-sink-volume.sh VOLUME`

Changes the default sink's volume, meant to be bound to `+5%` / `-5%`
keys. If the result is not a multiple of 5% (e.g. 14% + 5% = 19%), it is
rounded up to the next one (20%), so the volume stays on 5% steps. The
same volume is then applied to every sink, so switching outputs keeps the
volume.

### `pactl-toggle-sink-mute.sh`

Toggles mute on the default sink. Other sinks are always kept muted, so
only the default sink can ever play sound.

### `pactl-switch-sink.sh`

Switches the default sink to the next one in `pactl list short sinks`
(wrapping around), unmutes it, mutes the previous one, and moves all
playing streams to it.

### `pactl-set-sink-input-mute.sh 1|0|toggle`

Sets mute on every playing stream (sink input).

### `pactl-set-source-mute.sh 1|0|toggle`

Sets mute on every source except monitor sources, i.e. on the
microphones. Monitor sources are skipped because muting one silences
anything that records sink output, such as `pa-until-silent.py`.

### `pa-until-silent.py [-s SECONDS] [-t DB] [-i SECONDS] [-v] [--check]`

Waits until no audible audio has played for a while, then exits 0. It
records the default sink's monitor and measures the real signal level, so
a browser tab that keeps a silent stream open does not count as playing.

Use it between an idle timeout and the action it triggers, so the screen
does not turn off while music plays. With swayidle:

```
timeout 600 'pkill -x pa-until-silent; pa-until-silent.py && niri msg action power-off-monitors' resume 'pkill -x pa-until-silent'
```

- When killed (e.g. by the `resume` command) it exits non-zero, so the
  action after `&&` does not run.
- If audio cannot be monitored at all, it exits 0 so the action still runs.
- It sets its process name to `pa-until-silent`, so `pkill -x
  pa-until-silent` matches it and never the `sh -c` that runs it.
- Do not run swayidle with `-w`: it would block swayidle, including
  `resume`, until the script exits.

| Option | Default | Meaning |
|---|---|---|
| `-s`, `--silence` | `10` | seconds without audible audio before exiting |
| `-t`, `--threshold-db` | `-60` | peak level (dBFS) counted as audible |
| `-i`, `--interval` | `1` | seconds of audio per level check |
| `-v`, `--verbose` | | log level changes to stderr |
| `--check` | | report whether the monitor source is muted and exit |

A muted monitor source records only zeros, so everything looks silent.
`--check` reports the state (exit 0: not muted, 1: muted, 2: unknown);
unmute with `pactl set-source-mute @DEFAULT_MONITOR@ 0`.

## License

MIT
