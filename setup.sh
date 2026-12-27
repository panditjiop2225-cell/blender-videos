#!/usr/bin/env bash
# Installs Blender (as the Python module "bpy"). Safe to run again.
set -euo pipefail
python3 -c 'import importlib.util,sys; sys.exit(importlib.util.find_spec("bpy") is None)' && { echo "Blender already installed"; exit 0; }
python3 -m pip install --break-system-packages -q "bpy==5.3.1" pillow
echo "Blender installed"
