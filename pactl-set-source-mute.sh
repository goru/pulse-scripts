#!/bin/bash

[ $# -eq 1 ] || { echo "usage: $0 1|0|toggle" >&2; exit 2; }

# Skip monitor sources: muting them silences recordings of sink output.
for i in $(pactl list short sources | grep -v '\.monitor' | cut -f1); do
  pactl set-source-mute "$i" "$1"
done
