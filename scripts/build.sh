#!/usr/bin/env bash
# Assembles the 15 s highlight from the committed assets. Runs on a stock
# ubuntu-latest GitHub runner, where ffmpeg is preinstalled.
set -euo pipefail
cd "$(dirname "$0")/.."

START=${START:-35}      # where the 12 s cut starts in the full reel
CUT=${CUT:-12}          # length of the cut
CARD=${CARD:-3}         # length of the title card
OUT=${OUT:-out/atay-highlight.mp4}

mkdir -p "$(dirname "$OUT")"

ffmpeg -hide_banner -y \
  -loop 1 -t "$CARD" -i assets/title.png \
  -ss "$START" -t "$CUT" -i assets/atay.mp4 \
  -loop 1 -t "$CUT" -i assets/caption.png \
  -filter_complex "\
[0:v]scale=1080:1920,setsar=1,fps=30,format=yuv420p,\
fade=t=in:st=0:d=0.6,fade=t=out:st=$(awk "BEGIN{print $CARD-0.5}"):d=0.5[v0];\
[1:v]scale=1080:1920,setsar=1,fps=30,format=yuv420p,\
trim=duration=$CUT,setpts=PTS-STARTPTS[v1];\
[2:v]scale=1080:1920,setsar=1,fps=30,format=rgba,\
trim=duration=$CUT,setpts=PTS-STARTPTS[cap];\
[v1][cap]overlay=0:0:format=auto,fade=t=in:st=0:d=0.5[v1c];\
[v0][v1c]concat=n=2:v=1:a=0[vout];\
[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,\
atrim=duration=$CUT,asetpts=N/SR/TB,afade=t=in:st=0:d=0.4,afade=t=out:st=$(awk "BEGIN{print $CUT-0.8}"):d=0.8[a1];\
anullsrc=channel_layout=stereo:sample_rate=44100,atrim=duration=$CARD[a0];\
[a0][a1]concat=n=2:v=0:a=1[aout]" \
  -map "[vout]" -map "[aout]" \
  -c:v libx264 -preset medium -crf 22 -pix_fmt yuv420p -r 30 \
  -c:a aac -b:a 128k -movflags +faststart \
  "$OUT"

ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$OUT"
echo "wrote $OUT"
