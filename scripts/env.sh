#!/usr/bin/env bash

set -euo pipefail

find_system_python() {
    for path in \
        "/usr/local/bin/python3" \
        "/opt/homebrew/bin/python3" \
        "/usr/bin/python3" \
        "$(which python3 2>/dev/null)"
    do
        if [[ -n "$path" && -x "$path" ]]; then
            echo "$path"
            return 0
        fi
    done
    return 1
}

repo_python_path() {
    local repo_dir="$1"
    echo "$repo_dir/.venv/bin/python"
}

ensure_repo_venv() {
    local repo_dir="$1"
    local install_dev="${2:-0}"
    local sys_python
    local venv_python

    sys_python="$(find_system_python)"
    venv_python="$(repo_python_path "$repo_dir")"

    if [[ ! -x "$venv_python" ]]; then
        "$sys_python" -m venv "$repo_dir/.venv"
    fi

    "$venv_python" -m pip install --upgrade pip
    "$venv_python" -m pip install -r "$repo_dir/requirements.txt"

    if [[ "$install_dev" == "1" ]]; then
        "$venv_python" -m pip install -r "$repo_dir/requirements-dev.txt"
        "$venv_python" -m playwright install chromium
    fi

    echo "$venv_python"
}

ensure_runtime_env() {
    local repo_dir="$1"
    local venv_python

    venv_python="$(repo_python_path "$repo_dir")"
    if [[ -x "$venv_python" ]] && "$venv_python" - <<'PY' >/dev/null 2>&1
import flask, pandas, matplotlib, scipy, aiohttp, bring_api  # noqa: F401
PY
    then
        echo "$venv_python"
        return 0
    fi

    ensure_repo_venv "$repo_dir" 0
}
