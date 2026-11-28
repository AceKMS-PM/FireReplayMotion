#!/bin/sh
# Regenerate inbox/test_clip.mp4 — the 24 s reference clip used by the demo
# and the smoke test. Silence gaps at 6-9 s, 13-16 s, 20-23 s (they match
# inbox/test_clip.transcript.json), burned-in timestamp for visual checks.
#
#   sh lab/make_test_clip.sh
#
set -e
cd "$(dirname "$0")/.."
FONT=${FONT:-/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf}

ffmpeg -y -v error \
  -f lavfi -i "color=c=0x1b2430:s=1280x720:r=30:d=24" \
  -f lavfi -i "aevalsrc='0.08*sin(2*PI*300*t)*(1-between(t,6,9))*(1-between(t,13,16))*(1-between(t,20,23))':d=24:s=48000" \
  -vf "drawtext=fontfile=$FONT:text='FireReplayMotion — test clip':fontsize=40:fontcolor=white@0.75:x=60:y=60,drawtext=fontfile=$FONT:text='%{pts\:hms}':fontsize=96:fontcolor=white:x=(w-tw)/2:y=(h-th)/2" \
  -c:v libx264 -preset veryfast -crf 23 -g 48 -pix_fmt yuv420p \
  -c:a aac -b:a 96k -shortest \
  inbox/test_clip.mp4

echo "inbox/test_clip.mp4 ready: $(ffprobe -v error -show_entries format=duration -of csv=p=0 inbox/test_clip.mp4)s"
