#!/usr/bin/env bash

# This file is sourced by multiple launcher scripts, so it should avoid
# changing the caller's shell options globally.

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
    local sys_python=""
    local venv_python

    venv_python="$(repo_python_path "$repo_dir")"

    if [[ ! -x "$venv_python" ]]; then
        sys_python="$(find_system_python || true)"
        if [[ -z "$sys_python" ]]; then
            printf 'Could not find a usable Python 3 interpreter to create %s/.venv\n' "$repo_dir" >&2
            return 1
        fi
    fi

    if [[ ! -x "$venv_python" ]]; then
        "$sys_python" -m venv "$repo_dir/.venv"
    fi

    "$venv_python" -m pip install --upgrade pip >&2
    "$venv_python" -m pip install -r "$repo_dir/requirements.txt" >&2

    if [[ "$install_dev" == "1" ]]; then
        "$venv_python" -m pip install -r "$repo_dir/requirements-dev.txt" >&2
        "$venv_python" -m playwright install chromium >&2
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

    if ensure_repo_venv "$repo_dir" 0; then
        return 0
    fi

    printf 'Could not prepare the Task Tracker Python runtime.\n' >&2
    printf 'Install Python 3 only if %s does not already exist or is broken.\n' "$venv_python" >&2
    return 1
}
