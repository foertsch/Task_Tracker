# Task Tracker

A personal productivity and fitness tracking application built with R Shiny. Track tasks, manage subtasks, log workouts, and visualize your productivity trends over time.

## Features

### Task Management
- **Create and organize tasks** with category annotations (Personal, Official, Work, Shopping list, Misc)
- **Track task status** with visual indicators (⬜ undone, ☑️ completed)
- **Expandable subtasks** for breaking down complex tasks
- **Shopping list management** with individual item tracking
- **Quick delete** functionality with visual feedback
- **Drag-and-drop interface** for task organization (static prototype version)

### Workout Tracking
- **Multiple workout types**: Home workout, Gym workout, Basketball
- **Detailed exercise tracking**: exercises, reps, sets
- **Set-level completion** tracking for home workouts
- **Workout notes** for additional context

### Analytics & Visualization
- **14-day task history chart** showing productivity trends
- **Smoothed curve visualization** using spline interpolation
- **Dual metrics**: tasks added vs. tasks completed
- **Real-time counters** for daily progress
- **Color-coded month indicators** on charts

### Integrations
- **macOS Notes export** for shopping lists via AppleScript
- **Automatic checklist formatting** in Notes app

### UI/UX Features
- **Dark mode support** with persistent theme preference
- **Responsive layout** with organized column structure
- **Auto-shutdown** after 30 minutes of inactivity
- **Keyboard accessible** interface

## Technologies

### Backend
- **R (Shiny)** - Web application framework
- **R Libraries**: `shiny`, `tibble`, `dplyr`, `ggplot2`
- **Python 3** - macOS Notes integration
- **Bash** - Startup scripts

### Frontend
- **HTML5/CSS3** - Interface structure and styling
- **Vanilla JavaScript** - Drag-and-drop functionality (prototype)
- **CSS Variables** - Dynamic theming

### Data Storage
- **CSV files** - Daily timestamped logs in `scripts/logs/`
- **File-based persistence** - No database required

## Prerequisites

- **R** (>= 4.0.0) with Rscript command-line tool
- **Python 3** (for Notes export feature)
- **macOS** (required for Notes export; other features work on any OS)
- **Web browser** (Chrome, Firefox, Safari, etc.)

### R Package Dependencies
```r
install.packages(c("shiny", "tibble", "dplyr", "ggplot2"))
```

## Installation

### Quick Setup (Recommended)

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd Task_Tracker
   ```

2. **Run the setup script**
   ```bash
   ./setup.sh
   ```
   This will:
   - Check for R installation
   - Install required R packages
   - Set correct file permissions
   - Register the app with macOS

### Manual Setup

If you prefer manual installation:

1. **Install R** from https://www.r-project.org/ (or `brew install r`)

2. **Install R packages**
   ```bash
   Rscript scripts/install_packages.R
   ```
   Or manually:
   ```r
   install.packages(c("shiny", "tibble", "dplyr", "ggplot2"))
   ```

3. **Set permissions**
   ```bash
   chmod +x scripts/startup.sh
   chmod +x "Task Tracker.app/Contents/MacOS/Task Tracker"
   ```

## Running the Application

### Option 1: macOS App (Recommended)
- Double-click **Task Tracker.app**
- Or drag it to your Dock for easy access
- First launch may take a moment while R loads
- Subsequent launches are faster (app stays running in background)

### Option 2: Command Line
```bash
./scripts/startup.sh
```

### Option 3: Direct R Execution
```bash
Rscript --vanilla -e "shiny::runApp('scripts/2_12_25_base_functionality.R', port = 7463, launch.browser = TRUE)"
```

### Option 4: Static Prototype
Open `index.html` in your browser for a simple drag-and-drop Kanban board (no persistence).

## Project Structure

```
Task_Tracker/
├── README.md                              # This file
├── setup.sh                               # One-click setup script
├── Task Tracker.app/                      # macOS application bundle
│   └── Contents/
│       ├── Info.plist                    # App metadata
│       ├── MacOS/Task Tracker            # Launcher script
│       └── Resources/AppIcon.icns        # App icon
├── index.html                             # Static prototype HTML
├── app.js                                 # Static prototype drag-and-drop logic
├── styles.css                             # Static prototype styles
├── scripts/
│   ├── 2_12_25_base_functionality.R      # Main Shiny application
│   ├── startup.sh                         # Launch script (auto-detects location)
│   ├── install_packages.R                 # R package installer
│   ├── debugging.R                        # Debug version for testing
│   ├── test_export.R                      # Export functionality tests
│   ├── export_to_notes.py                # macOS Notes integration
│   └── logs/                              # Data storage directory
│       ├── tasks_YYYY-MM-DD.csv          # Daily task logs
│       ├── subtasks_YYYY-MM-DD.csv       # Daily subtask logs
│       └── workouts_YYYY-MM-DD.csv       # Daily workout logs
└── logs/                                  # Historical logs (legacy)
```

## Usage

### Adding a Task
1. Enter task text in the "Add Task" input field
2. Select an annotation category (Personal, Work, etc.)
3. Click "Add Task" button
4. Task appears in the "Undone" column

### Managing Subtasks
1. Click "➕ Add Subtask" under any task
2. Enter subtask/shopping item text
3. Click "Add" to save
4. Check/uncheck boxes to mark subtask completion
5. Use "❌" button to delete subtasks

### Completing Tasks
- Click the "⬜" checkbox next to a task to mark as complete
- Completed tasks move to "Completed Today" column
- Click "☑️" to mark as undone again

### Tracking Workouts
1. Select workout type (Home workout, Gym, Basketball)
2. For home workouts: Add exercise name, reps, and sets
3. Click "Add Workout" to log
4. Track individual set completion with checkboxes
5. Add notes in the workout details field

### Exporting Shopping Lists
1. Create tasks with "Shopping list" annotation
2. Add items as subtasks
3. Click "Export to Notes" button
4. Shopping list appears as a new note in macOS Notes app

### Viewing Analytics
- The 14-day history chart updates automatically
- Blue line: tasks added per day
- Orange line: tasks completed per day
- Counters show today's activity

### Dark Mode
- Click the "Toggle Dark Mode" button to switch themes
- Preference persists between sessions

## Data Storage

All data is stored in CSV files within `scripts/logs/`:
- **tasks_YYYY-MM-DD.csv**: Task records with ID, text, annotation, timestamps
- **subtasks_YYYY-MM-DD.csv**: Subtask/shopping items linked to parent tasks
- **workouts_YYYY-MM-DD.csv**: Workout records with exercise details

Files are created automatically for each day. Data persists across sessions.

## Known Limitations

- **macOS-only**: Notes export requires macOS and AppleScript
- **Single user**: No multi-user support or concurrent access handling
- **No sync**: Data stored locally only; no cloud backup
- **CSV scaling**: Performance may degrade with thousands of tasks
- **No undo**: Deleted tasks/subtasks cannot be recovered
- **Hardcoded timeout**: 30-minute inactivity limit is not configurable

## Future Improvements

Potential enhancements:
- [ ] Add backup/export functionality for all data
- [ ] Implement data migration tools for schema changes
- [ ] Add automated tests for core functionality
- [ ] Make inactivity timeout configurable
- [ ] Add task search and filtering
- [ ] Implement recurring tasks
- [ ] Add task priority levels
- [ ] Export analytics as reports
- [ ] Mobile-responsive design improvements
- [ ] Cross-platform Notes alternatives

## Development

### Testing the Export Feature
```bash
Rscript scripts/test_export.R
```

### Debugging Mode
```bash
Rscript scripts/debugging.R
```
Opens in RStudio for interactive debugging.

## Contributing

This is a personal project, but suggestions and improvements are welcome. Feel free to open issues or submit pull requests.

## License

[Add your license here]

## Author

[Add your name/contact here]

---

**Last Updated**: January 2026
