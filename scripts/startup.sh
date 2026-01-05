#!/usr/bin/env bash
set -euo pipefail

default_dir="$HOME/Github/Task_tracker"
selected_dir=""

if [[ -d "$default_dir" ]]; then
  printf 'Found default directory: %s\n' "$default_dir"
  read -r -p "Use this directory? [Y/n] " use_default
  use_default="${use_default:-Y}"
  if [[ "$use_default" =~ ^[Yy]$ ]]; then
    selected_dir="$default_dir"
  fi
fi

while [[ -z "$selected_dir" ]]; do
  if [[ "$(uname -s)" == "Darwin" ]]; then
    if input_dir="$(osascript -e 'POSIX path of (choose folder with prompt "Select the directory to run from:")' 2>/dev/null)"; then
      input_dir="${input_dir%/}"
    else
      printf 'No directory selected. Please try again.\n'
      continue
    fi
  else
    read -r -p "Enter the directory to run from: " input_dir
  fi

  if [[ -d "$input_dir" ]]; then
    selected_dir="$input_dir"
  else
    printf 'Directory not found: %s\n' "$input_dir"
  fi
done

printf 'Using directory: %s\n' "$selected_dir"
cd "$selected_dir"

if [[ -f "index.html" ]]; then
  if [[ "$(uname -s)" == "Darwin" ]]; then
    open "index.html"
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "index.html" >/dev/null 2>&1 &
  else
    printf 'index.html found, but no supported opener is available.\n'
  fi
else
  printf 'index.html not found; skipping app launch.\n'
fi

exec "$SHELL" -l
