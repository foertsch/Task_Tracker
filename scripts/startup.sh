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
  read -r -p "Enter the directory to run from: " input_dir
  if [[ -d "$input_dir" ]]; then
    selected_dir="$input_dir"
  else
    printf 'Directory not found: %s\n' "$input_dir"
  fi
done

printf 'Using directory: %s\n' "$selected_dir"
cd "$selected_dir"
exec "$SHELL" -l
