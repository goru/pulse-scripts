#!/bin/bash

[ $# -eq 1 ] || { echo "usage: $0 1|0|toggle" >&2; exit 2; }

for i in $(pactl list short sink-inputs | cut -f1); do
  pactl set-sink-input-mute "$i" "$1"
done
