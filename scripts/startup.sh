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

app_script=""
if [[ -f "scripts/2_12_25_base_functionality.R" ]]; then
  app_script="scripts/2_12_25_base_functionality.R"
elif [[ -f "2_12_25_base_functionality.R" ]]; then
  app_script="2_12_25_base_functionality.R"
fi

if [[ -n "$app_script" ]]; then
  if command -v Rscript >/dev/null 2>&1; then
    printf 'Starting Shiny app: %s\n' "$app_script"
    Rscript -e "shiny::runApp('$app_script', launch.browser = TRUE)"
    printf 'Shiny app closed.\n'
  else
    printf 'Rscript not found; unable to start Shiny app.\n'
    exit 1
  fi
else
  printf 'Shiny app script not found; skipping app launch.\n'
  exit 1
fi
