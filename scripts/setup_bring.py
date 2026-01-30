#!/usr/bin/env python3
"""
Setup Bring! credentials for Task Tracker integration.
Run this script to configure your Bring! account.
"""

import os
import json
import getpass
import asyncio
import aiohttp

# Try to import bring_api
try:
    from bring_api.bring import Bring
    from bring_api.exceptions import BringAuthException
except ImportError:
    try:
        from bring_api import Bring, BringAuthException
    except ImportError:
        print("Error: bring-api package not installed.")
        print("Install it with: pip install bring-api")
        exit(1)

CONFIG_FILE = os.path.expanduser("~/.tasktracker_bring_config")

async def test_credentials(email: str, password: str) -> dict:
    """Test if credentials are valid and return user info."""
    async with aiohttp.ClientSession() as session:
        bring = Bring(session, email, password)
        await bring.login()

        # Get user UUID
        user_uuid = getattr(bring, 'uuid', None) or getattr(bring, 'user_uuid', '')

        # Get lists - handle different API response structures
        try:
            lists_response = await bring.load_lists()
        except Exception as e:
            print(f"  Warning: Could not load lists: {e}")
            lists_response = {"lists": []}

        # Extract lists from response
        if isinstance(lists_response, dict) and "lists" in lists_response:
            raw_lists = lists_response["lists"]
        elif isinstance(lists_response, list):
            raw_lists = lists_response
        else:
            raw_lists = []

        # Parse list info safely
        parsed_lists = []
        for l in raw_lists:
            try:
                list_uuid = l.get("listUuid") or l.get("uuid") or l.get("id")
                list_name = l.get("name") or l.get("title") or "Unnamed List"
                if list_uuid:
                    parsed_lists.append({"uuid": list_uuid, "name": list_name})
            except Exception:
                continue

        return {
            "email": email,
            "password": password,
            "user_uuid": user_uuid,
            "lists": parsed_lists
        }

def save_config(config: dict):
    """Save config to file."""
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)
    os.chmod(CONFIG_FILE, 0o600)  # Only user can read/write
    print(f"\nConfig saved to {CONFIG_FILE}")

def load_config() -> dict:
    """Load existing config if available."""
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return None

def main():
    print("=" * 50)
    print("Bring! Setup for Task Tracker")
    print("=" * 50)
    print()

    existing = load_config()
    if existing:
        print(f"Existing config found for: {existing.get('email', 'unknown')}")
        response = input("Reconfigure? (y/N): ").strip().lower()
        if response != 'y':
            print("Keeping existing config.")
            return

    print("Enter your Bring! credentials:")
    print("(These will be stored locally in ~/.tasktracker_bring_config)")
    print()

    email = input("Email: ").strip()
    password = getpass.getpass("Password: ")

    print("\nTesting credentials...")

    try:
        config = asyncio.run(test_credentials(email, password))
        print("\n✓ Login successful!")

        if len(config['lists']) == 0:
            print("\nNo shopping lists found. Creating a default entry...")
            config["lists"] = [{"uuid": "default", "name": "Shopping List"}]

        print(f"\nFound {len(config['lists'])} shopping list(s):")

        for i, lst in enumerate(config["lists"]):
            print(f"  {i + 1}. {lst['name']}")

        # Let user select default list
        if len(config["lists"]) > 1:
            print()
            while True:
                choice = input(f"Select default list (1-{len(config['lists'])}): ").strip()
                try:
                    idx = int(choice) - 1
                    if 0 <= idx < len(config["lists"]):
                        config["default_list"] = config["lists"][idx]
                        break
                except ValueError:
                    pass
                print("Invalid choice, try again.")
        else:
            config["default_list"] = config["lists"][0]

        print(f"\nDefault list: {config['default_list']['name']}")
        save_config(config)

        print("\n" + "=" * 50)
        print("Setup complete! You can now use Bring! in Task Tracker.")
        print("=" * 50)

    except BringAuthException as e:
        print(f"\n✗ Authentication failed: {e}")
        print("Please check your email and password.")
        exit(1)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        exit(1)

if __name__ == "__main__":
    main()
