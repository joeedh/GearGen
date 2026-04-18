#!/usr/bin/env bash
# Sanity-check the devcontainer image: report Blender / FreeCAD / Python
# versions so a broken install is obvious on first container start.
set -e
echo "--- python ---"
python3 --version

echo "--- blender ---"
if command -v blender >/dev/null; then
  blender --version | head -1
else
  echo "blender NOT installed"
fi

echo "--- freecad ---"
if command -v FreeCADCmd >/dev/null; then
  FreeCADCmd --version 2>&1 | head -1 || true
elif command -v freecadcmd >/dev/null; then
  freecadcmd --version 2>&1 | head -1 || true
else
  echo "FreeCAD NOT installed"
fi

echo "--- node ---"
node --version || echo "node NOT installed"
