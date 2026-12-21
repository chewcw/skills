#!/bin/bash
set -e

# This script helps initialize the ideas directory for the idea-refine skill.

# ai-path owns the directory. A failed uvx run stops this script.
IDEAS_DIR="$(uvx --from chewcw-ai-path@latest ai-path ideas)"

if [ ! -d "$IDEAS_DIR" ]; then
  mkdir -p "$IDEAS_DIR"
  echo "Created directory: $IDEAS_DIR" >&2
else
  echo "Directory already exists: $IDEAS_DIR" >&2
fi

echo "{\"status\": \"ready\", \"directory\": \"$IDEAS_DIR\"}"
