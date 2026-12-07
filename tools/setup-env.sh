#!/usr/bin/env bash
# Bootstrap Python tools for Vivatheca 3D model building, patient-text checks,
# and document/template generation on Ubuntu 24.04 (Python 3.12).
#
# Usage:
#   bash tools/setup-env.sh            # 3D/solver packages + pitk + docs/templates
#   bash tools/setup-env.sh --node     # also install Node dependencies via pnpm
#   bash tools/setup-env.sh --video    # also install Kokoro TTS deps for model videos

set -euo pipefail

INSTALL_NODE=0
INSTALL_VIDEO=0

for arg in "$@"; do
  case "$arg" in
    --node) INSTALL_NODE=1 ;;
    --video) INSTALL_VIDEO=1 ;;
    -h|--help)
      sed -n '2,8p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 1
      ;;
  esac
done

echo "==> Installing Python 3D, solver, validation and document packages"
python3 -m pip install --quiet \
  numpy \
  scipy \
  trimesh \
  manifold3d \
  cma \
  opencv-python-headless \
  pyyaml \
  scikit-image \
  jsonschema \
  pillow \
  python-pptx \
  python-docx

echo "==> Installing patient-education-toolkit (pitk)"
python3 -m pip install --quiet \
  "setuptools<81" \
  "patient-education-toolkit[ja] @ git+https://github.com/CBCT-2026/patient-education-toolkit"

if [ "$INSTALL_VIDEO" -eq 1 ]; then
  echo "==> Installing model video TTS packages (Kokoro-82M)"
  python3 -m pip install --quiet \
    kokoro-onnx \
    "misaki[en,ja]" \
    soundfile \
    unidic-lite
  if ! command -v ffmpeg >/dev/null 2>&1; then
    echo "Note: ffmpeg is not installed. On Ubuntu, install with: sudo apt-get install -y ffmpeg fonts-noto-cjk"
  fi
fi

if [ "$INSTALL_NODE" -eq 1 ]; then
  echo "==> Installing Node packages with pnpm"
  pnpm install --frozen-lockfile
fi

echo "==> Verifying key imports"
python3 -c "import numpy, scipy, trimesh, manifold3d, cma, cv2, yaml, skimage, jsonschema, pptx, docx; print('Python 3D/docs stack: OK')"
command -v pitk >/dev/null && echo "pitk: OK"
