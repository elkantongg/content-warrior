#!/bin/sh
# SYNTHETIC phone/camera-like fixtures for experiment 004. NOT founder or client footage.
# They reproduce technical properties only (rate, codec, orientation, rotation metadata, VFR,
# missing audio). Each has a flat centre colour (for per-segment checks) and a moving corner
# pattern so it is not static. Output: ${CW_BRIDGE_ROOT:-~/Movies/CW-EXP004}/media
set -e
OUT="${CW_BRIDGE_ROOT:-$HOME/Movies/CW-EXP004}/media"
mkdir -p "$OUT"
cd "$OUT"
FF="ffmpeg -hide_banner -loglevel error -y"
AAC="-c:a aac -b:a 128k"
X264="-c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p"
X265="-c:v libx265 -preset fast -crf 24 -pix_fmt yuv420p -tag:v hvc1 -x265-params log-level=error"

# F1: 1920x1080, 25 fps, H.264, AAC
$FF -f lavfi -i "color=c=0xC81E1E:s=1920x1080:r=25:d=4" -f lavfi -i "testsrc2=s=320x180:r=25:d=4" \
  -f lavfi -i "sine=frequency=440:sample_rate=48000:duration=4" \
  -filter_complex "[0][1]overlay=40:40:shortest=1[v]" -map "[v]" -map 2 $X264 $AAC -movflags +faststart F1_land25_h264.mp4
# F2: 1920x1080, 29.97 fps, HEVC (hvc1), AAC
$FF -f lavfi -i "color=c=0x1EA03C:s=1920x1080:r=30000/1001:d=4" -f lavfi -i "testsrc2=s=320x180:r=30000/1001:d=4" \
  -f lavfi -i "sine=frequency=550:sample_rate=48000:duration=4" \
  -filter_complex "[0][1]overlay=40:40:shortest=1[v]" -map "[v]" -map 2 $X265 $AAC -movflags +faststart F2_land2997_hevc.mp4
# F3: 1080x1920 portrait (coded), 30 fps, H.264, NO audio
$FF -f lavfi -i "color=c=0x1E46C8:s=1080x1920:r=30:d=4" -f lavfi -i "testsrc2=s=180x320:r=30:d=4" \
  -filter_complex "[0][1]overlay=40:40:shortest=1[v]" -map "[v]" $X264 -an -movflags +faststart F3_port30_h264_noaudio.mp4
# F4: 1920x1080, variable frame rate (30 fps base, frames 3-4 of every 10 dropped), H.264, AAC
$FF -f lavfi -i "color=c=0xE6821E:s=1920x1080:r=30:d=4" -f lavfi -i "testsrc2=s=320x180:r=30:d=4" \
  -f lavfi -i "sine=frequency=660:sample_rate=48000:duration=4" \
  -filter_complex "[0][1]overlay=40:40:shortest=1,select='not(between(mod(n\,10)\,3\,4))'[v]" \
  -map "[v]" -map 2 -fps_mode vfr $X264 $AAC -movflags +faststart F4_land_vfr_h264.mp4
# F5: coded 1920x1080, 50 fps, HEVC, AAC, with a 90 degree display rotation (phone-style portrait).
# Three vertical bands in coded pixels; after rotation they are horizontal bands, so orientation
# can be checked: the upright top band is whatever ffmpeg's own autorotate shows at the top.
$FF -f lavfi -i "color=c=0xC828C8:s=640x1080:r=50:d=4" -f lavfi -i "color=c=0x1EBEBE:s=640x1080:r=50:d=4" \
  -f lavfi -i "color=c=0xDCDCDC:s=640x1080:r=50:d=4" -f lavfi -i "testsrc2=s=240x135:r=50:d=4" \
  -f lavfi -i "sine=frequency=770:sample_rate=48000:duration=4" \
  -filter_complex "[0][1][2]hstack=inputs=3[b];[b][3]overlay=40:40:shortest=1[v]" -map "[v]" -map 4 \
  $X265 $AAC -movflags +faststart F5_coded.tmp.mp4
$FF -display_rotation:v:0 90 -i F5_coded.tmp.mp4 -map 0 -c copy -movflags +faststart F5_rot90_50_hevc.mp4
rm F5_coded.tmp.mp4
# F6: end card, 1920x1080, 25 fps, H.264, AAC, 2 s (used for the targeted programmatic append)
$FF -f lavfi -i "color=c=0xE6C81E:s=1920x1080:r=25:d=2" -f lavfi -i "testsrc2=s=320x180:r=25:d=2" \
  -f lavfi -i "sine=frequency=880:sample_rate=48000:duration=2" \
  -filter_complex "[0][1]overlay=40:40:shortest=1[v]" -map "[v]" -map 2 $X264 $AAC -movflags +faststart F6_endcard25_h264.mp4
chmod a-w ./*.mp4
ls -l
