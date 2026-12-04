#!/bin/sh
# SYNTHETIC test media for experiment 002. Not client or founder footage.
# Each clip: 1920x1080, 25 fps, 6 s (150 frames), H.264 + AAC tone.
# Centre of frame is a flat colour so a render can be checked per segment by sampling pixels.
# A small moving test pattern sits in the corner so the clips are not static.
set -e
cd "$(dirname "$0")/media"
mk() { # name colour tone_hz seconds
  ffmpeg -hide_banner -loglevel error -y \
    -f lavfi -i "color=c=$2:s=1920x1080:r=25:d=$4" \
    -f lavfi -i "testsrc2=s=320x180:r=25:d=$4" \
    -f lavfi -i "sine=frequency=$3:sample_rate=48000:duration=$4" \
    -filter_complex "[0][1]overlay=40:40:shortest=1,format=yuv420p[v]" \
    -map "[v]" -map 2 -c:v libx264 -preset veryfast -crf 18 -g 25 -c:a aac -b:a 128k \
    -movflags +faststart "$1.mp4"
}
mk A_red     0xC81E1E 440 6
mk B_green   0x1EA03C 550 6
mk C_blue    0x1E46C8 660 6
mk D_endcard 0xE6C81E 880 2
ls -l
