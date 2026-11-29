#!/usr/bin/python3
"""Wait until no audible audio has played for a while, then exit 0.

Meant to sit between an idle timeout and the action it triggers, e.g. with
swayidle:

    timeout 600 'pkill -x pa-until-silent; pa-until-silent.py && niri msg action power-off-monitors'
        resume 'pkill -x pa-until-silent'

It reads the default sink's monitor and measures the real signal level, so a
browser tab that keeps a silent, uncorked stream open does not keep the screen
on. If killed (e.g. by the resume command) it exits non-zero, so the action
after `&&` does not run. If audio cannot be monitored at all it exits 0, so
the screen still turns off.

The process name (comm) is set to "pa-until-silent" so that `pkill -x
pa-until-silent` matches only this process, never the `sh -c` running it.

A muted monitor source records only zeros. `--check` reports its mute state,
and a normal run logs a warning when it is muted.

Requirements: parec and pactl (PulseAudio or pipewire-pulse).
"""

import argparse
import array
import ctypes
import os
import signal
import subprocess
import sys
import time

NAME = b"pa-until-silent"
RATE = 8000          # Hz; plenty for level detection, cheap to process
MAX_PAREC_FAILURES = 3


def set_comm(name):
    # PR_SET_NAME = 15; keeps `pkill -x` independent of how we were started.
    try:
        ctypes.CDLL(None, use_errno=True).prctl(15, name, 0, 0, 0)
    except (OSError, AttributeError):
        pass


def log(msg):
    print(time.strftime("%F %T"), "pa-until-silent:", msg, file=sys.stderr,
          flush=True)


def start_parec(interval):
    # Ask for fragments of one interval so each read() returns promptly.
    return subprocess.Popen(
        ["parec", "--device=@DEFAULT_MONITOR@", "--format=s16le",
         "--channels=1", f"--rate={RATE}",
         f"--latency-msec={max(1, round(interval * 1000))}",
         "--client-name=pa-until-silent", "--stream-name=level monitor"],
        stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)


def monitor_muted():
    """Return True/False for the default monitor's mute state, None if unknown.

    A muted monitor source records pure zeros even while the sink plays, which
    would make every check look silent.
    """
    try:
        out = subprocess.run(
            ["pactl", "get-source-mute", "@DEFAULT_MONITOR@"],
            capture_output=True, text=True, timeout=5, check=True,
            env={**os.environ, "LC_ALL": "C"}).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    if "yes" in out:
        return True
    if "no" in out:
        return False
    return None


def stop(proc):
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()


def main():
    set_comm(NAME)

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-s", "--silence", type=float, default=10.0,
                    help="seconds without audible audio before exiting "
                         "[default: 10]")
    ap.add_argument("-t", "--threshold-db", type=float, default=-60.0,
                    help="peak level (dBFS) counted as audible [default: -60]")
    ap.add_argument("-i", "--interval", type=float, default=1.0,
                    help="seconds of audio per level check [default: 1]")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="log level changes to stderr")
    ap.add_argument("--check", action="store_true",
                    help="only report whether the monitor source is muted; "
                         "exit 0 if not muted, 1 if muted, 2 if unknown")
    args = ap.parse_args()
    if args.interval <= 0 or args.silence < 0:
        ap.error("--interval must be > 0 and --silence must be >= 0")

    muted = monitor_muted()
    if args.check:
        print({False: "monitor: not muted (OK)",
               True: "monitor: MUTED (every check will look silent)",
               None: "monitor: mute state unknown (pactl failed)"}[muted])
        return {False: 0, True: 1, None: 2}[muted]
    if muted:
        log("warning: default monitor source is muted; audio will look "
            "silent (unmute: pactl set-source-mute @DEFAULT_MONITOR@ 0)")

    threshold = int(32767 * 10 ** (args.threshold_db / 20))
    chunk_bytes = max(1, round(RATE * args.interval)) * 2

    proc = None

    def on_term(signum, _frame):
        stop(proc)
        sys.exit(128 + signum)

    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)
    signal.signal(signal.SIGHUP, on_term)

    failures = 0
    last_audible = time.monotonic()
    audible = False
    while True:
        try:
            proc = start_parec(args.interval)
        except OSError as e:
            log(f"cannot run parec ({e}); treating as silent")
            return 0

        while True:
            data = proc.stdout.read(chunk_bytes)
            if len(data) < chunk_bytes:
                break  # parec exited (server restart, sink change, ...)
            failures = 0
            samples = array.array("h", data)
            peak = max(max(samples), -min(samples))
            now = time.monotonic()
            if peak >= threshold:
                last_audible = now
                if args.verbose and not audible:
                    log("audible")
                audible = True
            elif args.verbose and audible:
                log("silent")
                audible = False
            if now - last_audible >= args.silence:
                stop(proc)
                if args.verbose:
                    log(f"no audible audio for {args.silence:g}s, exiting")
                return 0

        stop(proc)
        failures += 1
        if failures >= MAX_PAREC_FAILURES:
            log("parec keeps failing; treating as silent")
            return 0
        time.sleep(1)


if __name__ == "__main__":
    sys.exit(main())
