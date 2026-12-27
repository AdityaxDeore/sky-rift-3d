#!/usr/bin/env bash
# Build + export + textures + QA renders for one jet (chunk 3).
#   blender/finalize.sh <jet> [--no-render]
set -euo pipefail
cd "$(dirname "$0")/.."
J=$1
BL=${BLENDER:-$HOME/workspace/.blender-dl/blender-4.2.9-linux-x64/blender}
$BL -b --factory-startup -P blender/build_jet.py -- --jet "$J" > "/tmp/${J}_build.log" 2>&1 || { grep -E "FAIL|Error" "/tmp/${J}_build.log" | head -20; exit 3; }
cp "public/models/$J.raw.glb" "public/models/$J.glb"
$BL -b --factory-startup -P blender/lib/textures.py -- --jet "$J" --size 1024 > "/tmp/${J}_tex.log" 2>&1
mkdir -p public/tex
for k in albedo normal rough; do cp "blender/tex/${J}_$k.png" "public/tex/${J}_$k.png"; done
if [ "${2:-}" != "--no-render" ]; then
  $BL -b "blender/out/$J.blend" -P blender/render_qa.py -- --jet "$J" --views front34,rear34,side --samples 12 --res 960x540 > "/tmp/${J}_render.log" 2>&1
fi
echo "[finalize] $J ok: $(stat -c %s public/models/$J.glb) bytes"
