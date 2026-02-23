#!/usr/bin/env python3
"""
Bring! sync operations for Task Tracker.
Supports: pull (get items), push (add items), complete (mark done), remove
"""

import os
import sys
import json
import asyncio
import aiohttp
import subprocess

try:
    from bring_api.bring import Bring
    from bring_api.exceptions import BringAuthException, BringRequestException
except ImportError:
    try:
        # Fallback for newer versions
        from bring_api import Bring, BringAuthException, BringRequestException
    except ImportError:
        print(json.dumps({"error": "bring-api not installed", "type": "import_error"}))
        sys.exit(1)

CONFIG_FILE = os.path.expanduser("~/.tasktracker_bring_config")

def load_config() -> dict:
    """Load Bring! config."""
    if not os.path.exists(CONFIG_FILE):
        return None
    with open(CONFIG_FILE, "r") as f:
        return json.load(f)

def show_setup_notification():
    """Show notification to run setup."""
    script = '''
    display notification "Run: python3 scripts/setup_bring.py" with title "Bring! Setup Required" sound name "Basso"
    '''
    subprocess.run(["osascript", "-e", script], capture_output=True)

async def pull_items(config: dict) -> dict:
    """Pull items from Bring! list."""
    async with aiohttp.ClientSession() as session:
        bring = Bring(session, config["email"], config["password"])
        await bring.login()

        list_uuid = config["default_list"]["uuid"]
        list_name = config["default_list"]["name"]

        items = await bring.get_list(list_uuid)

        # items has "purchase" (to buy) and "recently" (completed)
        # Note: items use "itemId" not "name"
        return {
            "success": True,
            "list_name": list_name,
            "list_uuid": list_uuid,
            "items": [
                {"name": item.get("itemId") or item.get("name", "Unknown"), "spec": item.get("specification", ""), "status": "to_buy"}
                for item in items.get("purchase", [])
            ],
            "completed": [
                {"name": item.get("itemId") or item.get("name", "Unknown"), "spec": item.get("specification", ""), "status": "completed"}
                for item in items.get("recently", [])
            ]
        }

async def push_items(config: dict, items: list) -> dict:
    """Push items to Bring! list."""
    async with aiohttp.ClientSession() as session:
        bring = Bring(session, config["email"], config["password"])
        await bring.login()

        list_uuid = config["default_list"]["uuid"]
        added = []

        for item in items:
            name = item.get("name", item) if isinstance(item, dict) else item
            spec = item.get("spec", "") if isinstance(item, dict) else ""

            await bring.save_item(list_uuid, name, spec)
            added.append(name)

        return {
            "success": True,
            "added": added,
            "count": len(added)
        }

async def complete_items(config: dict, items: list) -> dict:
    """Mark items as completed in Bring!."""
    async with aiohttp.ClientSession() as session:
        bring = Bring(session, config["email"], config["password"])
        await bring.login()

        list_uuid = config["default_list"]["uuid"]
        completed = []

        for item in items:
            name = item.get("name", item) if isinstance(item, dict) else item
            await bring.complete_item(list_uuid, name)
            completed.append(name)

        return {
            "success": True,
            "completed": completed,
            "count": len(completed)
        }

async def remove_items(config: dict, items: list) -> dict:
    """Remove items from Bring! list."""
    async with aiohttp.ClientSession() as session:
        bring = Bring(session, config["email"], config["password"])
        await bring.login()

        list_uuid = config["default_list"]["uuid"]
        removed = []

        for item in items:
            name = item.get("name", item) if isinstance(item, dict) else item
            await bring.remove_item(list_uuid, name)
            removed.append(name)

        return {
            "success": True,
            "removed": removed,
            "count": len(removed)
        }

async def get_lists(config: dict) -> dict:
    """Get all available lists."""
    async with aiohttp.ClientSession() as session:
        bring = Bring(session, config["email"], config["password"])
        await bring.login()

        lists = await bring.load_lists()

        return {
            "success": True,
            "lists": [
                {"uuid": l["listUuid"], "name": l["name"]}
                for l in lists["lists"]
            ]
        }

def set_list(list_uuid: str, list_name: str) -> dict:
    """Set the active list in config."""
    config = load_config()
    if not config:
        return {"error": "Config not found", "type": "not_configured"}

    config["default_list"] = {"uuid": list_uuid, "name": list_name}

    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)
    os.chmod(CONFIG_FILE, 0o600)

    return {"success": True, "list_uuid": list_uuid, "list_name": list_name}

def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "No action specified", "usage": "bring_sync.py <pull|push|complete|remove|lists> [items_file]"}))
        sys.exit(1)

    action = sys.argv[1]

    # Load config
    config = load_config()
    if not config:
        show_setup_notification()
        print(json.dumps({"error": "Bring! not configured", "type": "not_configured"}))
        sys.exit(1)

    try:
        if action == "pull":
            result = asyncio.run(pull_items(config))

        elif action == "push":
            if len(sys.argv) < 3:
                print(json.dumps({"error": "No items file specified"}))
                sys.exit(1)

            with open(sys.argv[2], "r") as f:
                items = [line.strip() for line in f if line.strip()]

            result = asyncio.run(push_items(config, items))

        elif action == "complete":
            if len(sys.argv) < 3:
                print(json.dumps({"error": "No items file specified"}))
                sys.exit(1)

            with open(sys.argv[2], "r") as f:
                items = [line.strip() for line in f if line.strip()]

            result = asyncio.run(complete_items(config, items))

        elif action == "remove":
            if len(sys.argv) < 3:
                print(json.dumps({"error": "No items file specified"}))
                sys.exit(1)

            with open(sys.argv[2], "r") as f:
                items = [line.strip() for line in f if line.strip()]

            result = asyncio.run(remove_items(config, items))

        elif action == "lists":
            result = asyncio.run(get_lists(config))

        elif action == "set_list":
            if len(sys.argv) < 4:
                print(json.dumps({"error": "Usage: set_list <uuid> <name>"}))
                sys.exit(1)
            result = set_list(sys.argv[2], sys.argv[3])

        else:
            result = {"error": f"Unknown action: {action}"}

        print(json.dumps(result))

    except BringAuthException as e:
        print(json.dumps({"error": f"Auth failed: {e}", "type": "auth_error"}))
        sys.exit(1)
    except BringRequestException as e:
        print(json.dumps({"error": f"Request failed: {e}", "type": "request_error"}))
        sys.exit(1)
    except Exception as e:
        print(json.dumps({"error": str(e), "type": "unknown_error"}))
        sys.exit(1)

if __name__ == "__main__":
    main()
