#!/usr/bin/env bash
set -euo pipefail

mkdir -p terraform docker src/python notebooks data/sample docs

touch terraform/.gitkeep \
      docker/.gitkeep \
      src/python/.gitkeep \
      notebooks/.gitkeep \
      data/sample/.gitkeep \
      docs/.gitkeep

echo "Folder structure created."
find . -type d -name ".git" -prune -o -type d -print | sort