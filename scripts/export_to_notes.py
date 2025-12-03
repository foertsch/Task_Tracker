import subprocess
import sys

# Read lines
with open(sys.argv[1], "r") as f:
    lines = [line.strip() for line in f if line.strip()]

n = len(lines)

script = f'''
set itemList to {{ {", ".join([f'"{line}"' for line in lines])} }}

tell application "Notes"
    activate
    delay 0.3

    -- STEP 0: Create empty note (NO HEADER YET!)
    tell account "iCloud"
        set newNote to make new note with properties {{name:" ", body:""}}
    end tell

    -- Ensure correct note is shown
    show newNote
end tell

delay 0.6

tell application "System Events"
    tell process "Notes"
        set frontmost to true
        delay 0.2

        --------------------------------------------------------------------
        -- STEP 1: Create FIRST checklist item with placeholder
        --------------------------------------------------------------------
        keystroke "L" using {{command down, shift down}} -- toggle checklist
        keystroke space
        delay 0.1

        --------------------------------------------------------------------
        -- STEP 2: Create the rest of the checklist items
        --------------------------------------------------------------------
        repeat {n - 1} times
            keystroke return
            delay 0.05
        end repeat

        --------------------------------------------------------------------
        -- STEP 3: Move back to TOP USING ONLY ARROW KEYS (safe)
        --------------------------------------------------------------------
        repeat {n - 1} times
            key code 126 -- ↑
            delay 0.05
        end repeat

        -- Now cursor is on the FIRST checklist line

        --------------------------------------------------------------------
        -- STEP 4: Fill each checklist item
        --------------------------------------------------------------------
        repeat with i from 1 to count of itemList
            set thisItem to item i of itemList

            keystroke thisItem
            delay 0.05

            key code 125 -- ↓
            delay 0.05
        end repeat

        --------------------------------------------------------------------
        -- STEP 5: Go back to the VERY top and insert header
        --------------------------------------------------------------------
        repeat {n} times
            key code 126 -- ↑
            delay 0.05
        end repeat

        -- Insert header before checklist
        keystroke "Shopping List"
        keystroke return

        key code 126 -- ↑
        
        -- Delete the checklist bubble (make this line normal text)
        key code 51 -- delete
        delay 0.1

    end tell
end tell
'''

subprocess.run(["osascript", "-e", script])
