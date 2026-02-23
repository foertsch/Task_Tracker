library(shiny)
library(tibble)
library(dplyr)
library(ggplot2)
library(jsonlite)

script_dir <- normalizePath(getwd())
#log_dir <- file.path(app_dir, "logs")

#script_dir <- dirname(getSourceEditorContext()$path)
log_dir <- file.path(script_dir, "logs")

ensure_log_dir <- function() {
  if (!dir.exists(log_dir)) {
    dir.create(log_dir, recursive = TRUE, showWarnings = FALSE)
  }
}

ensure_log_dir()

daily_log_path <- function(date = Sys.Date()) {
  file.path(log_dir, paste0("tasks_", date, ".csv"))
}

subtask_log_path <- function(date = Sys.Date()) {
  file.path(log_dir, paste0("subtasks_", date, ".csv"))
}

workout_log_path <- function(date = Sys.Date()) {
  file.path(log_dir, paste0("workouts_", date, ".csv"))
}

workout_set_log_path <- function(date = Sys.Date()) {
  file.path(log_dir, paste0("workout_sets_", date, ".csv"))
}

normalize_tasks <- function(df) {
  if (is.null(df)) {
    df <- tibble(
      id           = integer(),
      task         = character(),
      annotation   = character(),
      order        = integer(),
      done         = logical(),
      created_at   = as.POSIXct(character()),
      completed_at = as.POSIXct(character())
    )
  }

  n <- nrow(df)

  if (!"id" %in% names(df)) df$id <- integer(n)
  if (!"task" %in% names(df)) df$task <- character(n)
  if (!"annotation" %in% names(df)) df$annotation <- character(n)
  if (!"order" %in% names(df)) df$order <- integer(n)
  if (!"done" %in% names(df)) df$done <- rep(FALSE, n)
  if (!"created_at" %in% names(df)) df$created_at <- as.POSIXct(rep(NA, n))
  if (!"completed_at" %in% names(df)) df$completed_at <- as.POSIXct(rep(NA, n))

  df$id           <- as.integer(df$id)
  df$task         <- as.character(df$task)
  df$annotation   <- as.character(df$annotation)
  df$order        <- as.integer(df$order)
  df$done         <- as.logical(df$done)
  df$created_at   <- as.POSIXct(df$created_at)
  df$completed_at <- as.POSIXct(df$completed_at)

  # Assign order numbers within each annotation group if missing
  if (n > 0 && all(df$order == 0 | is.na(df$order))) {
    df <- df %>%
      group_by(annotation) %>%
      mutate(order = row_number()) %>%
      ungroup()
  }

  df
}

normalize_subtasks <- function(df) {
  if (is.null(df)) {
    df <- tibble(
      sub_id       = integer(),
      parent_id    = integer(),
      title        = character(),
      done         = logical(),
      created_at   = as.POSIXct(character()),
      completed_at = as.POSIXct(character())
    )
  }
  
  n <- nrow(df)

  if (!"sub_id" %in% names(df)) df$sub_id <- integer(n)
  if (!"parent_id" %in% names(df)) df$parent_id <- integer(n)
  if (!"title" %in% names(df)) df$title <- character(n)
  if (!"done" %in% names(df)) df$done <- rep(FALSE, n)
  if (!"created_at" %in% names(df)) df$created_at <- as.POSIXct(rep(NA, n))
  if (!"completed_at" %in% names(df)) df$completed_at <- as.POSIXct(rep(NA, n))
  
  df$sub_id       <- as.integer(df$sub_id)
  df$parent_id    <- as.integer(df$parent_id)
  df$title        <- as.character(df$title)
  df$done         <- as.logical(df$done)
  df$created_at   <- as.POSIXct(df$created_at)
  df$completed_at <- as.POSIXct(df$completed_at)
  df
}

normalize_workouts <- function(df) {
  if (is.null(df)) {
    df <- tibble(
      workout_id = integer(),
      workout_type = character(),
      notes = character(),
      exercise = character(),
      repetitions = integer(),
      set_count = integer(),
      duration_minutes = integer(),
      calories = numeric(),
      done = logical(),
      created_at = as.POSIXct(character()),
      completed_at = as.POSIXct(character())
    )
  }

  n <- nrow(df)

  if (!"workout_id" %in% names(df)) df$workout_id <- integer(n)
  if (!"workout_type" %in% names(df)) df$workout_type <- character(n)
  if (!"notes" %in% names(df)) df$notes <- character(n)
  if (!"exercise" %in% names(df)) df$exercise <- character(n)
  if (!"repetitions" %in% names(df)) df$repetitions <- rep(NA_integer_, n)
  if (!"set_count" %in% names(df)) df$set_count <- rep(0L, n)
  if (!"duration_minutes" %in% names(df)) df$duration_minutes <- rep(NA_integer_, n)
  if (!"calories" %in% names(df)) df$calories <- rep(NA_real_, n)
  if (!"done" %in% names(df)) df$done <- rep(FALSE, n)
  if (!"created_at" %in% names(df)) df$created_at <- as.POSIXct(rep(NA, n))
  if (!"completed_at" %in% names(df)) df$completed_at <- as.POSIXct(rep(NA, n))

  df$workout_id        <- as.integer(df$workout_id)
  df$workout_type      <- as.character(df$workout_type)
  df$notes             <- as.character(df$notes)
  df$exercise          <- as.character(df$exercise)
  df$repetitions       <- as.integer(df$repetitions)
  df$set_count         <- as.integer(df$set_count)
  df$duration_minutes  <- as.integer(df$duration_minutes)
  df$calories          <- as.numeric(df$calories)
  df$done              <- as.logical(df$done)
  df$created_at        <- as.POSIXct(df$created_at)
  df$completed_at      <- as.POSIXct(df$completed_at)

  if (n > 0) {
    assigned_ids <- df$workout_id
    max_id <- suppressWarnings(max(assigned_ids, na.rm = TRUE))
    if (!is.finite(max_id)) max_id <- 0L

    for (i in seq_len(n)) {
      needs_id <- is.na(assigned_ids[i]) || assigned_ids[i] == 0L || assigned_ids[i] %in% assigned_ids[seq_len(i - 1)]
      if (needs_id) {
        max_id <- max_id + 1L
        assigned_ids[i] <- max_id
      }
    }

    df$workout_id <- as.integer(assigned_ids)
  }
  df
}

normalize_workout_sets <- function(df) {
  if (is.null(df)) {
    df <- tibble(
      set_id = integer(),
      workout_id = integer(),
      label = character(),
      done = logical(),
      created_at = as.POSIXct(character()),
      completed_at = as.POSIXct(character())
    )
  }

  n <- nrow(df)

  if (!"set_id" %in% names(df)) df$set_id <- integer(n)
  if (!"workout_id" %in% names(df)) df$workout_id <- integer(n)
  if (!"label" %in% names(df)) df$label <- character(n)
  if (!"done" %in% names(df)) df$done <- rep(FALSE, n)
  if (!"created_at" %in% names(df)) df$created_at <- as.POSIXct(rep(NA, n))
  if (!"completed_at" %in% names(df)) df$completed_at <- as.POSIXct(rep(NA, n))

  df$set_id      <- as.integer(df$set_id)
  df$workout_id  <- as.integer(df$workout_id)
  df$label       <- as.character(df$label)
  df$done        <- as.logical(df$done)
  df$created_at  <- as.POSIXct(df$created_at)
  df$completed_at <- as.POSIXct(df$completed_at)
  df
}

ui <- fluidPage(
  tags$head(
    uiOutput("theme_styles"),
    # SortableJS library
    tags$script(src = "https://cdn.jsdelivr.net/npm/sortablejs@1.15.0/Sortable.min.js"),
    #30 min inactivity leads to closure of web browser window and terminal windows.
    tags$script(HTML("
      var lastActivity = Date.now();
      document.addEventListener('click', () => lastActivity = Date.now());
      document.addEventListener('keydown', () => lastActivity = Date.now());
      document.addEventListener('mousemove', () => lastActivity = Date.now());

      // Check inactivity every 10 seconds
      setInterval(function() {
        var elapsed = Date.now() - lastActivity;
        if (elapsed > 30 * 60 * 1000) {   // 30 minutes
          Shiny.setInputValue('browser_inactive', Math.random());
        }
      }, 10000);

      // Initialize Sortable on all sortable lists after Shiny renders
      $(document).on('shiny:value', function(event) {
        if (event.name === 'undone_tasks') {
          setTimeout(function() {
            document.querySelectorAll('.sortable-list').forEach(function(el) {
              if (!el.sortableInstance) {
                el.sortableInstance = new Sortable(el, {
                  handle: '.drag-handle',
                  animation: 150,
                  ghostClass: 'sortable-ghost',
                  onEnd: function(evt) {
                    var annotation = el.getAttribute('data-annotation');
                    var items = [];
                    el.querySelectorAll('.task-card-wrapper').forEach(function(card) {
                      items.push(parseInt(card.getAttribute('data-id')));
                    });
                    Shiny.setInputValue('task_reorder', {
                      annotation: annotation,
                      ids: items,
                      timestamp: Date.now()
                    }, {priority: 'event'});
                  }
                });
              }
            });
          }, 100);
        }
      });
    "))
  ),
  titlePanel("Task Tracker"),
  
  fluidRow(

    # LEFT SIDE: Two stacked sidebars
    column(
      width = 3,

      # SIDEBAR 1 — Task Entry
      wellPanel(
        h3("Add Task"),
        checkboxInput("dark_mode", "Dark mode", value = TRUE),
        textInput("task", "Task", placeholder = "Write a task"),

        strong("Annotation:"),
        br(), br(),
        actionButton("ann_personal", "Personal"),
        actionButton("ann_official", "Official"),
        actionButton("ann_work", "Work"),
        actionButton("ann_misc", "Misc"),

        div(style = "display:none;", textInput("annotation", NULL)),
        br(),
        actionButton("add_task", "Add Task")
      ),

      br(),  # space between sidebars

      # SIDEBAR 2 — Recent Activity
      wellPanel(
        h3("Task Activity"),
        radioButtons(
          "task_time_range",
          NULL,
          choices = c("2 weeks" = "2weeks", "2 months" = "2months", "6 months" = "6months"),
          selected = "2weeks",
          inline = TRUE
        ),
        plotOutput("task_history_plot", height = "350px"),
        br(),
        div(
          style = "display:flex; gap:12px; flex-wrap:wrap; align-items:center;",
          textOutput("tasks_added_today", container = span),
          textOutput("tasks_done_today", container = span)
        )
      )
    ),   # ← FIXED: this parenthesis closes column(width=3)

    # MAIN PANEL
    column(
      width = 9,
      h3("Current Undone Tasks"),
      div(class = "task-columns-window", uiOutput("undone_tasks")),

      div(
        style = "display:flex; align-items:center; cursor:pointer;",
        onclick = "Shiny.setInputValue('toggle_created_today', Math.random(), {priority:'event'});",
        h3("Tasks Created Today", style = "margin-right:10px;"),
        uiOutput("created_today_toggle")
      ),
      uiOutput("today_tasks_container"),

      h3("Tasks Completed Today"),
      div(class = "task-columns-window", uiOutput("completed_today_tasks"))
    )
  ),

  fluidRow(
    column(
      width = 2,
      wellPanel(
        h3("Workout Tracker"),
        selectInput(
          "workout_type",
          "Workout Type",
          choices = c("Home workout", "Gym workout", "Basketball"),
          selected = "Home workout"
        ),
        conditionalPanel(
          condition = "input.workout_type == 'Home workout'",
          selectInput(
            "home_exercise",
            "Exercise",
            choices = c("Pushups", "Situps", "Calf raises", "Biceps curl", "Squats"),
            selected = "Pushups"
          ),
          numericInput(
            "home_reps",
            "Repetitions per set",
            value = 10,
            min = 1,
            step = 1
          ),
          numericInput(
            "home_sets",
            "Number of sets",
            value = 3,
            min = 1,
            step = 1
          )
        ),
        conditionalPanel(
          condition = "input.workout_type == 'Basketball' || input.workout_type == 'Gym workout'",
          numericInput(
            "workout_duration",
            "Duration (minutes)",
            value = 30,
            min = 1,
            step = 5
          )
        ),
        textAreaInput(
          "workout_notes",
          "Details (optional)",
          placeholder = "e.g., 30 min HIIT, leg day routine, scrimmage notes",
          height = "80px"
        ),
        actionButton("add_workout", "Add Workout")
      )
    ),

    column(
      width = 5,
      wellPanel(
        h3("Workout History"),
        radioButtons(
          "workout_time_range",
          NULL,
          choices = c("2 weeks" = "2weeks", "3 months" = "3months", "6 months" = "6months", "All time" = "all"),
          selected = "2weeks",
          inline = TRUE
        ),
        plotOutput("workout_history_plot", height = "320px")
      )
    ),

    column(
      width = 5,
      h3("Today's Workouts"),
      div(class = "task-columns-window", uiOutput("today_workouts")),

      h3("Completed Workouts"),
      div(class = "task-columns-window", uiOutput("completed_workouts"))
    )
  ),

  # BRING! SHOPPING LIST SECTION
  fluidRow(
    column(
      width = 3,
      wellPanel(
        h3("Bring! Shopping List"),
        div(
          style = "display: flex; gap: 8px; margin-bottom: 12px;",
          actionButton("bring_refresh", "Refresh", icon = icon("sync")),
          actionButton("bring_push", "Push to Bring!", icon = icon("upload"))
        ),
        uiOutput("bring_list_selector"),
        textOutput("bring_status"),
        hr(),
        textInput("bring_new_item", NULL, placeholder = "Add item to list..."),
        actionButton("bring_add_item", "Add Item"),
        br(), br(),
        textOutput("bring_list_name")
      )
    ),

    column(
      width = 9,
      h3("To Buy"),
      div(class = "task-columns-window", uiOutput("bring_items")),

      h3("Recently Purchased"),
      div(class = "task-columns-window", uiOutput("bring_completed"))
    )
  )
)








server <- function(input, output, session) {

  #──────────────────────────────────────────
  # Auto-shutdown when browser window closes
  #──────────────────────────────────────────
  session$onSessionEnded(function() {
    message("Browser session ended - shutting down app.")
    stopApp()
  })

  #──────────────────────────────────────────
  # Calorie calculation
  #──────────────────────────────────────────
  calculate_calories <- function(workout_type, exercise = NULL, reps = NULL, sets = NULL, duration = NULL) {
    if (identical(workout_type, "Home workout") && !is.null(exercise) && !is.na(reps) && !is.na(sets)) {
      # Calories per rep based on exercise
      calories_per_rep <- switch(exercise,
        "Pushups" = 0.30,
        "Situps" = 0.25,
        "Calf raises" = 0.11,
        "Biceps curl" = 0.13,
        "Squats" = 0.20,  # Added reasonable estimate
        0.15  # Default fallback
      )
      return(round(reps * sets * calories_per_rep, 1))
    } else if (identical(workout_type, "Basketball") && !is.null(duration) && !is.na(duration)) {
      return(round(duration * 10.0, 1))
    } else if (identical(workout_type, "Gym workout") && !is.null(duration) && !is.na(duration)) {
      # Using similar rate as basketball for now
      return(round(duration * 10.0, 1))
    }
    return(NA_real_)
  }

  #──────────────────────────────────────────
  # Annotation color palette
  #──────────────────────────────────────────
  annotation_color <- function(annotation, dark_mode = TRUE) {
    pal <- if (dark_mode) {
      c(
        Personal = "#1f3d5a",
        Official = "#5a3b1e",
        Work     = "#1f5a3d",
        Misc     = "#2f2f2f"
      )
    } else {
      c(
        Personal = "#d9e4f5",
        Official = "#f6e3cf",
        Work     = "#d8f1e4",
        Misc     = "#f0f0f0"
      )
    }
    col <- pal[as.character(annotation)]
    fallback <- if (dark_mode) "#ffffff" else "#f5f5f5"
    ifelse(is.na(col), fallback, col)
  }

  annotation_order <- c("Personal", "Work", "Official", "Misc")

  build_annotation_columns <- function(df, card_builder, empty_message, sortable = FALSE) {
    if (nrow(df) == 0) return(empty_message)

    columns <- lapply(annotation_order, function(ann) {
      subset <- df %>%
        filter(annotation == ann) %>%
        arrange(order)  # Sort by order field

      cards <- if (nrow(subset) == 0) list() else lapply(seq_len(nrow(subset)), function(i) card_builder(subset, i))

      card_container <- if (sortable) {
        tags$div(
          class = "sortable-list",
          `data-annotation` = ann,
          if (length(cards) == 0) tags$span(class = "annotation-empty", "No tasks") else do.call(tagList, cards)
        )
      } else {
        if (length(cards) == 0) tags$span(class = "annotation-empty", "No tasks") else do.call(tagList, cards)
      }

      tags$div(
        class = "annotation-column",
        tags$h4(class = "annotation-title", ann),
        card_container
      )
    })

    div(class = "annotation-columns", columns)
  }
  
  theme_css <- function(mode = "dark") {
    dark <- identical(mode, "dark")
    
    bg             <- if (dark) "#121212" else "#f4f4f4"
    text_color     <- if (dark) "#e4e4e4" else "#1f1f1f"
    heading_color  <- if (dark) "#f0f0f0" else "#1a1a1a"
    well_bg        <- if (dark) "#1c1c1c" else "#ffffff"
    well_border    <- if (dark) "#2b2b2b" else "#dcdcdc"
    window_bg      <- if (dark) "#161616" else "#ffffff"
    window_border  <- if (dark) "#3a3a3a" else "#c8c8c8"
    card_shadow    <- if (dark) "0 2px 10px rgba(0,0,0,0.35)" else "0 2px 8px rgba(0,0,0,0.08)"
    card_text      <- if (dark) "#f7f7f7" else "#1a1a1a"
    form_bg        <- if (dark) "#1f1f1f" else "#ffffff"
    form_border    <- if (dark) "#333333" else "#cccccc"
    btn_bg         <- if (dark) "#2a2a2a" else "#f0f0f0"
    btn_border     <- if (dark) "#3a3a3a" else "#d0d0d0"
    btn_hover      <- if (dark) "#3a3a3a" else "#e0e0e0"
    hover_text     <- if (dark) "#ffffff" else "#000000"
    
    paste0(
      "body {",
      "  background: ", bg, ";",
      "  color: ", text_color, ";",
      "  font-family: 'Helvetica Neue', Arial, sans-serif;",
      "}",
      "h1, h2, h3, h4 {",
      "  color: ", heading_color, ";",
      "}",
      ".well {",
      "  background: ", well_bg, ";",
      "  border: 1px solid ", well_border, ";",
      "  box-shadow: ", card_shadow, ";",
      "}",
      ".task-card-wrapper {",
      "  display: inline-block;",
      "  margin: 0 10px 10px 0;",
      "  padding: 8px 12px;",
      "  border-radius: 8px;",
      "  width: auto;",
      "  max-width: 100%;",
      "  box-sizing: border-box;",
      "  white-space: normal;",
      "  color: ", card_text, ";",
      "  box-shadow: ", card_shadow, ";",
      "  vertical-align: top;",
      "}",
      ".task-card-wrapper.workout-card {",
      "  min-width: 180px;",
      "  max-width: 300px;",
      "  padding: 6px 10px;",
      "  font-size: 0.9em;",
      "}",
      ".task-card-wrapper.workout-card .task-toggle {",
      "  font-size: 14px;",
      "}",
      ".drag-handle {",
      "  cursor: grab;",
      "  font-size: 18px;",
      "  color: #888888;",
      "  user-select: none;",
      "}",
      ".drag-handle:active {",
      "  cursor: grabbing;",
      "}",
      ".sortable-ghost {",
      "  opacity: 0.4;",
      "}",
      ".sortable-list {",
      "  min-height: 50px;",
      "}",
      ".sortable-list .task-card-wrapper {",
      "  display: block;",
      "  width: 100%;",
      "  margin: 0 0 10px 0;",
      "}",
      ".task-card-row {",
      "  display: flex;",
      "  align-items: flex-start;",
      "  gap: 8px;",
      "  flex-wrap: wrap;",
      "}",
      ".task-title {",
      "  font-weight: bold;",
      "  flex: 1;",
      "  min-width: 0;",
      "  word-break: break-word;",
      "}",
      ".subtask-row {",
      "  display: flex;",
      "  align-items: flex-start;",
      "  gap: 8px;",
      "  flex-wrap: wrap;",
      "}",
      ".subtask-title {",
      "  flex: 1;",
      "  min-width: 0;",
      "  word-break: break-word;",
      "}",
      ".annotation-columns {",
      "  display: flex;",
      "  flex-wrap: wrap;",
      "  gap: 12px;",
      "}",
      ".task-columns-window {",
      "  max-height: 650px;",
      "  overflow-y: auto;",
      "  padding: 12px 10px 12px 12px;",
      "  border: 1px solid ", window_border, ";",
      "  border-radius: 12px;",
      "  background: ", window_bg, ";",
      "  box-shadow: ", card_shadow, ";",
      "  display: block;",
      "  text-align: left;",
      "}",
      ".annotation-column {",
      "  flex: 1;",
      "  min-width: 240px;",
      "  display: flex;",
      "  flex-direction: column;",
      "  gap: 8px;",
      "}",
      ".annotation-title {",
      "  margin: 0 0 4px 0;",
      "  font-size: 1.1em;",
      "}",
      ".annotation-empty {",
      "  opacity: 0.6;",
      "  font-style: italic;",
      "}",
      ".task-row {",
      "  display: flex;",
      "  align-items: center;",
      "  gap: 8px;",
      "}",
      ".task-toggle {",
      "  font-size: 20px;",
      "  cursor: pointer;",
      "}",
      ".form-control, .well input[type='text'] {",
      "  background: ", form_bg, ";",
      "  color: ", text_color, ";",
      "  border: 1px solid ", form_border, ";",
      "}",
      ".btn-default, .btn {",
      "  background: ", btn_bg, ";",
      "  border-color: ", btn_border, ";",
      "  color: ", text_color, ";",
      "}",
      ".btn-default:hover, .btn:hover {",
      "  background: ", btn_hover, ";",
      "  color: ", hover_text, ";",
      "}",

      # Scrollbar styling - WebKit (Safari, Chrome)
      "::-webkit-scrollbar {",
      "  width: 10px;",
      "  height: 10px;",
      "}",
      "::-webkit-scrollbar-track {",
      "  background: ", if (dark) "#1a1a1a" else "#f0f0f0", ";",
      "  border-radius: 5px;",
      "}",
      "::-webkit-scrollbar-thumb {",
      "  background: ", if (dark) "#4a4a4a" else "#c0c0c0", ";",
      "  border-radius: 5px;",
      "  border: 2px solid ", if (dark) "#1a1a1a" else "#f0f0f0", ";",
      "}",
      "::-webkit-scrollbar-thumb:hover {",
      "  background: ", if (dark) "#666666" else "#a0a0a0", ";",
      "}",

      # Scrollbar styling - Firefox
      "* {",
      "  scrollbar-width: thin;",
      "  scrollbar-color: ", if (dark) "#4a4a4a #1a1a1a" else "#c0c0c0 #f0f0f0", ";",
      "}"
    )
  }
  
  output$theme_styles <- renderUI({
    mode <- if (isTRUE(input$dark_mode)) "dark" else "light"
    tags$style(HTML(theme_css(mode)))
  })
  
  
  #──────────────────────────────────────────
  # Annotation buttons → hidden textInput
  #──────────────────────────────────────────
  observeEvent(input$ann_personal, {
    updateTextInput(session, "annotation", value = "Personal")
  })
  observeEvent(input$ann_official, {
    updateTextInput(session, "annotation", value = "Official")
  })
  observeEvent(input$ann_work, {
    updateTextInput(session, "annotation", value = "Work")
  })
  observeEvent(input$ann_misc, {
    updateTextInput(session, "annotation", value = "Misc")
  })
  
  
  #──────────────────────────────────────────
  # Load today's log file OR previous file
  #──────────────────────────────────────────
  tasks <- reactiveVal({
    ensure_log_dir()
    today_file <- daily_log_path()
    
    if (file.exists(today_file)) {
      df <- tryCatch(read.csv(today_file, stringsAsFactors = FALSE), error = function(e) NULL)
    } else {
      files <- list.files(log_dir, pattern = "^tasks_\\d{4}-\\d{2}-\\d{2}\\.csv$", full.names = TRUE)
      if (length(files) == 0) {
        df <- NULL
      } else {
        latest_file <- files[which.max(file.info(files)$mtime)]
        df <- tryCatch(read.csv(latest_file, stringsAsFactors = FALSE), error = function(e) NULL)
      }
    }
    
    normalize_tasks(df)
  })
  
  
  #subtasks
  
  subtasks <- reactiveVal({
    ensure_log_dir()
    today_file <- subtask_log_path()
    
    if (file.exists(today_file)) {
      df <- tryCatch(read.csv(today_file, stringsAsFactors = FALSE), error = function(e) NULL)
    } else {
      files <- list.files(log_dir, pattern = "^subtasks_\\d{4}-\\d{2}-\\d{2}\\.csv$", full.names = TRUE)
      if (length(files) == 0) {
        df <- NULL
      } else {
        latest_file <- files[which.max(file.info(files)$mtime)]
        df <- tryCatch(read.csv(latest_file, stringsAsFactors = FALSE), error = function(e) NULL)
      }
    }
    
    normalize_subtasks(df)
  })

  workouts <- reactiveVal({
    ensure_log_dir()
    today_file <- workout_log_path()

    if (file.exists(today_file)) {
      df <- tryCatch(read.csv(today_file, stringsAsFactors = FALSE), error = function(e) NULL)
    } else {
      files <- list.files(log_dir, pattern = "^workouts_\\d{4}-\\d{2}-\\d{2}\\.csv$", full.names = TRUE)
      if (length(files) == 0) {
        df <- NULL
      } else {
        latest_file <- files[which.max(file.info(files)$mtime)]
        df <- tryCatch(read.csv(latest_file, stringsAsFactors = FALSE), error = function(e) NULL)
      }
    }

    normalize_workouts(df)
  })

  workout_sets <- reactiveVal({
    ensure_log_dir()
    today_file <- workout_set_log_path()

    if (file.exists(today_file)) {
      df <- tryCatch(read.csv(today_file, stringsAsFactors = FALSE), error = function(e) NULL)
    } else {
      files <- list.files(log_dir, pattern = "^workout_sets_\\d{4}-\\d{2}-\\d{2}\\.csv$", full.names = TRUE)
      if (length(files) == 0) {
        df <- NULL
      } else {
        latest_file <- files[which.max(file.info(files)$mtime)]
        df <- tryCatch(read.csv(latest_file, stringsAsFactors = FALSE), error = function(e) NULL)
      }
    }

    normalize_workout_sets(df)
  })
  
  expanded <- reactiveVal(integer())
  expanded_workouts <- reactiveVal(integer())
  created_today_collapsed <- reactiveVal(TRUE)  # Collapsed by default
  expanded_subtasks_full <- reactiveVal(integer())  # Tasks showing all subtasks (not limited to 5)


  #──────────────────────────────────────────
  # Add new task
  #──────────────────────────────────────────
  observeEvent(input$add_task, {
    task_text <- trimws(input$task)
    req(task_text)

    df <- tasks()

    # prevent double-add within 2 seconds
    if (nrow(df) > 0) {
      if (task_text == df$task[nrow(df)] &&
          difftime(Sys.time(), df$created_at[nrow(df)], units = "secs") < 2) {
        updateTextInput(session, "task", value = "")
        return(NULL)
      }
    }

    new_id <- if (nrow(df) == 0) 1L else max(df$id) + 1L

    # Calculate order for new task within its annotation group
    ann <- input$annotation
    max_order <- df %>%
      filter(annotation == ann) %>%
      pull(order) %>%
      max(na.rm = TRUE)

    new_order <- if (is.finite(max_order)) max_order + 1L else 1L

    new_row <- tibble(
      id           = new_id,
      task         = task_text,
      annotation   = ann,
      order        = new_order,
      done         = FALSE,
      created_at   = Sys.time(),
      completed_at = as.POSIXct(NA)
    )

    tasks(bind_rows(df, new_row))
    updateTextInput(session, "task", value = "")
  })
  
  
  #──────────────────────────────────────────
  # Emoji checkbox toggle
  #──────────────────────────────────────────
  observeEvent(input$toggle_task, {
    df <- tasks()
    if (nrow(df) == 0) return()
    
    id  <- as.integer(input$toggle_task)
    idx <- which(df$id == id)
    if (length(idx) != 1) return()
    
    df$done[idx] <- !df$done[idx]
    
    if (df$done[idx]) {
      df$completed_at[idx] <- Sys.time()
    } else {
      df$completed_at[idx] <- as.POSIXct(NA)
    }
    
    tasks(df)
  })
  
  
  # Toggle "Created Today" section collapse
  observeEvent(input$toggle_created_today, {
    created_today_collapsed(!created_today_collapsed())
  }, ignoreInit = TRUE, ignoreNULL = TRUE)

  # Toggle showing all subtasks for a specific task (vs limited to 5)
  observeEvent(input$toggle_subtasks_full, {
    id <- as.integer(input$toggle_subtasks_full)
    current <- expanded_subtasks_full()
    if (id %in% current) {
      expanded_subtasks_full(setdiff(current, id))
    } else {
      expanded_subtasks_full(c(current, id))
    }
  }, ignoreInit = TRUE, ignoreNULL = TRUE)

  #observe subtask expansion
  observeEvent(input$toggle_expand, {
    id <- as.integer(input$toggle_expand)
    expanded_ids <- expanded()

    if (id %in% expanded_ids) {
      expanded(setdiff(expanded_ids, id))
    } else {
      expanded(c(expanded_ids, id))
    }
  }, ignoreInit = TRUE)
  
  observeEvent(input$delete_task, {
    df <- tasks()
    st <- normalize_subtasks(subtasks())
    id <- as.integer(input$delete_task)

    if (nrow(df) == 0 || is.na(id)) return()

    if (id %in% df$id) {
      tasks(df %>% filter(id != !!id))
      subtasks(st %>% filter(parent_id != !!id))
      expanded(setdiff(expanded(), id))
    }
  }, ignoreInit = TRUE)

  # Handle task reordering
  observeEvent(input$task_reorder, {
    reorder_data <- input$task_reorder
    if (is.null(reorder_data)) return()

    annotation <- reorder_data$annotation
    new_order_ids <- reorder_data$ids

    df <- tasks()

    # Update order for tasks in this annotation
    df <- df %>%
      mutate(
        order = ifelse(
          annotation == !!annotation & id %in% new_order_ids,
          match(id, new_order_ids),
          order
        )
      )

    tasks(df)
  }, ignoreInit = TRUE)
  
  
  #observe subtask add
  
  observeEvent(input$add_subtask, {
    st <- normalize_subtasks(subtasks())
    
    id <- as.integer(input$add_subtask$parent)
    req(id)
    
    input_id <- paste0("new_sub_", id)
    new_text <- trimws(input[[input_id]])
    if (new_text == "") return()
    
    new_sub_id <- if (nrow(st) == 0) 1L else max(st$sub_id) + 1L
    
    new_row <- tibble(
      sub_id = new_sub_id,
      parent_id = id,
      title = new_text,
      done = FALSE,
      created_at = Sys.time(),
      completed_at = as.POSIXct(NA)
    )
    
    subtasks(bind_rows(st, new_row))
    
    updateTextInput(session, input_id, value = "")
  }, ignoreInit = TRUE)
  
  observeEvent(input$toggle_subtask, {
    st <- normalize_subtasks(subtasks())
    sid <- as.integer(input$toggle_subtask)
    
    idx <- which(st$sub_id == sid)
    if (length(idx) == 1) {
      st$done[idx] <- !st$done[idx]
      st$completed_at[idx] <- if (st$done[idx]) Sys.time() else as.POSIXct(NA)
      subtasks(st)
    }
  })

  observeEvent(input$toggle_workout_set, {
    ws <- normalize_workout_sets(workout_sets())
    sid <- as.integer(input$toggle_workout_set)

    idx <- which(ws$set_id == sid)
    if (length(idx) == 1) {
      ws$done[idx] <- !ws$done[idx]
      ws$completed_at[idx] <- if (ws$done[idx]) Sys.time() else as.POSIXct(NA)
      workout_sets(ws)
    }
  }, ignoreInit = TRUE, ignoreNULL = TRUE)

  observeEvent(input$toggle_workout, {
    wk <- normalize_workouts(workouts())
    wid <- as.integer(input$toggle_workout)

    idx <- which(wk$workout_id == wid)
    if (length(idx) == 1) {
      wk$done[idx] <- !wk$done[idx]
      wk$completed_at[idx] <- if (wk$done[idx]) Sys.time() else as.POSIXct(NA)
      workouts(wk)
    }
  }, ignoreInit = TRUE, ignoreNULL = TRUE)

  observeEvent(input$toggle_expand_workout, {
    wid <- as.integer(input$toggle_expand_workout)
    expanded_wids <- expanded_workouts()

    if (wid %in% expanded_wids) {
      expanded_workouts(setdiff(expanded_wids, wid))
    } else {
      expanded_workouts(c(expanded_wids, wid))
    }
  }, ignoreInit = TRUE)

  observeEvent(input$delete_workout_set, {
    ws <- normalize_workout_sets(workout_sets())
    wk <- normalize_workouts(workouts())
    sid <- as.integer(input$delete_workout_set)

    if (sid %in% ws$set_id) {
      deleted_set <- ws %>% filter(set_id == sid)
      workout_sets(ws %>% filter(set_id != !!sid))

      # Update parent workout's set_count
      if (nrow(deleted_set) > 0) {
        wid <- deleted_set$workout_id[1]
        idx <- which(wk$workout_id == wid)
        if (length(idx) == 1 && wk$set_count[idx] > 0) {
          wk$set_count[idx] <- wk$set_count[idx] - 1L
          workouts(wk)
        }
      }
    }
  }, ignoreInit = TRUE)

  observeEvent(input$delete_workout, {
    wk <- normalize_workouts(workouts())
    ws <- normalize_workout_sets(workout_sets())
    wid <- as.integer(input$delete_workout)

    if (nrow(wk) == 0 || is.na(wid)) return()

    if (wid %in% wk$workout_id) {
      workouts(wk %>% filter(workout_id != !!wid))
      workout_sets(ws %>% filter(workout_id != !!wid))
      expanded_workouts(setdiff(expanded_workouts(), wid))
    }
  }, ignoreInit = TRUE)

  observeEvent(input$add_workout, {
    df <- workouts()
    workout_type <- input$workout_type
    notes <- trimws(input$workout_notes)

    # Type-specific fields
    exercise <- if (identical(workout_type, "Home workout")) input$home_exercise else ""
    reps <- if (identical(workout_type, "Home workout")) as.integer(input$home_reps) else NA_integer_
    set_count <- if (identical(workout_type, "Home workout")) as.integer(input$home_sets) else 0L
    duration <- if (identical(workout_type, "Basketball") || identical(workout_type, "Gym workout")) {
      as.integer(input$workout_duration)
    } else {
      NA_integer_
    }

    # Validation
    if (identical(workout_type, "Home workout")) {
      req(exercise, !is.na(reps), reps > 0, !is.na(set_count), set_count > 0)
    } else if (identical(workout_type, "Basketball") || identical(workout_type, "Gym workout")) {
      req(!is.na(duration), duration > 0)
    }

    # Prevent double-add within 2 seconds
    if (nrow(df) > 0) {
      last_workout <- df[nrow(df), ]
      same_type <- identical(last_workout$workout_type, workout_type)
      same_exercise <- identical(last_workout$exercise, exercise)
      same_reps <- identical(last_workout$repetitions, reps)
      same_sets <- identical(last_workout$set_count, set_count)
      same_duration <- identical(last_workout$duration_minutes, duration)
      time_diff <- difftime(Sys.time(), last_workout$created_at, units = "secs")

      if (same_type && same_exercise && same_reps && same_sets && same_duration && time_diff < 2) {
        return(NULL)
      }
    }

    new_id <- if (nrow(df) == 0) 1L else max(df$workout_id) + 1L

    # Calculate calories
    calories <- calculate_calories(
      workout_type = workout_type,
      exercise = exercise,
      reps = reps,
      sets = set_count,
      duration = duration
    )

    new_row <- tibble(
      workout_id = new_id,
      workout_type = workout_type,
      notes = notes,
      exercise = exercise,
      repetitions = reps,
      set_count = set_count,
      duration_minutes = duration,
      calories = calories,
      done = FALSE,
      created_at = Sys.time(),
      completed_at = as.POSIXct(NA)
    )

    workouts(bind_rows(df, new_row))
    updateTextAreaInput(session, "workout_notes", value = "")

    if (identical(workout_type, "Home workout")) {
      ws <- normalize_workout_sets(workout_sets())
      starting_id <- if (nrow(ws) == 0) 1L else max(ws$set_id) + 1L
      new_sets <- tibble(
        set_id = starting_id:(starting_id + set_count - 1L),
        workout_id = new_id,
        label = paste0("Set ", seq_len(set_count), " - ", reps, " reps"),
        done = FALSE,
        created_at = Sys.time(),
        completed_at = as.POSIXct(NA)
      )
      workout_sets(bind_rows(ws, new_sets))
    }
  }, ignoreInit = TRUE)
  
  observeEvent(input$delete_subtask, {
    st <- normalize_subtasks(subtasks())
    sid <- as.integer(input$delete_subtask)
    
    if (nrow(st) == 0 || is.na(sid)) return()
    
    if (sid %in% st$sub_id) {
      subtasks(st %>% filter(sub_id != sid))
    }
  }, ignoreInit = TRUE)
  
  
  
  #──────────────────────────────────────────
  # Reactives: today / undone / today done
  #──────────────────────────────────────────
  tasks_created_today <- reactive({
    tasks() %>% filter(as.Date(created_at) == Sys.Date())
  })
  
  tasks_undone <- reactive({
    tasks() %>% filter(!done)
  })
  
  tasks_completed_today <- reactive({
    tasks() %>% filter(done, !is.na(completed_at)) %>%
      filter(as.Date(completed_at) == Sys.Date())
  })

  workouts_today <- reactive({
    workouts() %>% filter(as.Date(created_at) == Sys.Date())
  })

  workouts_completed_today <- reactive({
    workouts() %>%
      filter(done, !is.na(completed_at)) %>%
      filter(as.Date(completed_at) == Sys.Date())
  })
  
  subtasks_completed_today <- reactive({
    subtasks() %>% filter(done, !is.na(completed_at)) %>%
      filter(as.Date(completed_at) == Sys.Date())
  })

  subtasks_created_today <- reactive({
    # Get all tasks to check which are shopping lists
    all_tasks <- tasks()
    shopping_list_ids <- all_tasks %>%
      filter(annotation == "Shopping list") %>%
      pull(id)

    # Filter subtasks created today, excluding those under shopping lists
    subtasks() %>%
      filter(as.Date(created_at) == Sys.Date()) %>%
      filter(!parent_id %in% shopping_list_ids)
  })

  
  #──────────────────────────────────────────
  # Render: UNDONE TASKS
  #──────────────────────────────────────────
  output$undone_tasks <- renderUI({
    df <- tasks_undone()
    st <- subtasks()
    dark_mode <- isTRUE(input$dark_mode)
    expanded_ids <- expanded()
    show_all_subtasks_ids <- expanded_subtasks_full()
    build_annotation_columns(df, function(df_subset, i) {
      id <- df_subset$id[i]
      # Filter subtasks: only show those from the last 7 days
      st_for_task_all <- st %>% filter(parent_id == id, !done | as.Date(created_at) >= Sys.Date() - 7) %>% arrange(desc(done))
      is_shopping <- identical(df_subset$annotation[i], "Shopping list")
      item_label <- if (is_shopping) "item" else "subtask"
      total_subtask_count <- nrow(st_for_task_all)
      show_all <- id %in% show_all_subtasks_ids
      # Limit to 5 unless showing all
      st_for_task <- if (!show_all && total_subtask_count > 5) {
        st_for_task_all %>% slice(1:5)
      } else {
        st_for_task_all
      }
      subtask_count <- nrow(st_for_task)
      subtask_badge <- if (total_subtask_count > 0) {
        tags$span(
          style = "font-size:0.9em; opacity:0.75;",
          paste0(
            "(",
            total_subtask_count,
            ")"
          )
        )
      } else NULL

      sub_panel <- if (id %in% expanded_ids) {
        div(
          style = "margin-left:20px; margin-top:5px;",
          lapply(seq_len(nrow(st_for_task)), function(j) {
            sid <- st_for_task$sub_id[j]
            div(
              class = "subtask-row",
              tags$span(
                style = "cursor:pointer; color:#cc0000;",
                onclick = sprintf("Shiny.setInputValue('delete_subtask', %d, {priority:'event'});", sid),
                "❌"
              ),
              if (!is_shopping) {
                tags$span(
                  class = "task-toggle",
                  onclick = sprintf("Shiny.setInputValue('toggle_subtask', %d, {priority: 'event'});", sid),
                  if (st_for_task$done[j]) "☑️" else "⬜"
                )
              },
              tags$span(class = "subtask-title", st_for_task$title[j])
            )
          }),
          # Show toggle button if more than 5 subtasks
          if (total_subtask_count > 5) {
            actionButton(
              paste0("toggle_subtasks_", id),
              if (show_all) paste0("Show Last 5 of ", total_subtask_count) else paste0("Show All ", total_subtask_count),
              style = "padding:3px 8px; font-size:0.85em; margin-top:5px;",
              onclick = sprintf("Shiny.setInputValue('toggle_subtasks_full', %d, {priority:'event'});", id)
            )
          },
          textInput(
            paste0("new_sub_", id),
            NULL,
            placeholder = if (is_shopping) "New item" else "New subtask"
          ),
          actionButton(
            paste0("add_sub_", id),
            if (is_shopping) "Add Item" else "Add Subtask",
            onclick = sprintf(
              "Shiny.setInputValue('add_subtask', {parent:%d, nonce:Math.random()}, {priority:'event'});",
              id
            )
          )
        )
      } else NULL

      export_btn <- if (is_shopping) {
        actionButton(
          paste0("export_shopping_", id),
          sprintf("Export Shopping list - %s", df_subset$task[i]),
          style = "padding:2px 6px; font-size:0.85em;",
          onclick = sprintf(
            "Shiny.setInputValue('export_shopping', {parent:%d, nonce:Math.random()}, {priority:'event'});",
            id
          )
        )
      } else NULL

      div(
        class = "task-card-wrapper",
        `data-id` = id,
        style = paste0("background-color:", annotation_color(df_subset$annotation[i], dark_mode), ";"),
        tags$div(
          class = "task-card-row",
          tags$span(
            class = "drag-handle",
            "☰"
          ),
          tags$span(
            style = "cursor:pointer; color:#cc0000; font-size:16px;",
            onclick = sprintf("Shiny.setInputValue('delete_task', %d, {priority:'event'});", id),
            "❌"
          ),
          tags$span(
            class = "task-toggle",
            onclick = sprintf("Shiny.setInputValue('toggle_task', %d, {priority:'event'});", id),
            if (df_subset$done[i]) "☑️" else "⬜"
          ),
          tags$span(class = "task-title", df_subset$task[i]),
          subtask_badge,
          actionButton(
            paste0("expand_", id),
            if (id %in% expanded_ids) "▼" else "▶",
            style = "padding:1px 5px;",
            onclick = sprintf("Shiny.setInputValue('toggle_expand', %d, {priority:'event'});", id)
          )
        ),
        if (!is.null(export_btn)) {
          tags$div(style = "margin-top:4px;", export_btn)
        },
        sub_panel
      )
    }, "No undone tasks — well done!", sortable = TRUE)
  })
  
  
  
  
  #──────────────────────────────────────────
  # Render: TODAY CREATED
  #──────────────────────────────────────────
  output$created_today_toggle <- renderUI({
    collapsed <- created_today_collapsed()
    task_count <- nrow(tasks_created_today())
    tags$span(
      style = "font-size:1.2em;",
      if (collapsed) paste0("▶ (", task_count, ")") else "▼"
    )
  })

  output$today_tasks_container <- renderUI({
    collapsed <- created_today_collapsed()
    if (collapsed) {
      NULL
    } else {
      total_count <- nrow(tasks_created_today())
      tagList(
        div(class = "task-columns-window", uiOutput("today_tasks")),
        if (total_count > 3) {
          tags$p(
            style = "text-align:center; opacity:0.7; font-style:italic; margin-top:5px;",
            sprintf("Showing 3 of %d tasks", total_count)
          )
        }
      )
    }
  })

  output$today_tasks <- renderUI({
    df <- tasks_created_today()
    # Limit to 3 tasks max
    if (nrow(df) > 3) {
      df <- df %>% slice(1:3)
    }
    st <- subtasks()
    dark_mode <- isTRUE(input$dark_mode)
    expanded_ids <- expanded()
    show_all_subtasks_ids <- expanded_subtasks_full()
    build_annotation_columns(df, function(df_subset, i) {
      id <- df_subset$id[i]
      # Filter subtasks: only show those from the last 7 days
      st_for_task_all <- st %>% filter(parent_id == id, !done | as.Date(created_at) >= Sys.Date() - 7) %>% arrange(desc(done))
      is_shopping <- identical(df_subset$annotation[i], "Shopping list")
      total_subtask_count <- nrow(st_for_task_all)
      show_all <- id %in% show_all_subtasks_ids
      # Limit to 5 unless showing all
      st_for_task <- if (!show_all && total_subtask_count > 5) {
        st_for_task_all %>% slice(1:5)
      } else {
        st_for_task_all
      }
      subtask_badge <- if (total_subtask_count > 0) {
        tags$span(
          style = "font-size:0.9em; opacity:0.75;",
          paste0(
            "(",
            total_subtask_count,
            if (is_shopping) "item" else "",
            if (is_shopping) ifelse(total_subtask_count > 1, "s", ""),
            ")"
          )
        )
      } else NULL
      sub_panel <- if (id %in% expanded_ids) {
        div(
          style = "margin-left:20px; margin-top:5px;",
          lapply(seq_len(nrow(st_for_task)), function(j) {
            sid <- st_for_task$sub_id[j]
            div(
              class = "subtask-row",
              tags$span(
                style = "cursor:pointer; color:#cc0000;",
                onclick = sprintf("Shiny.setInputValue('delete_subtask', %d, {priority:'event'});", sid),
                "❌"
              ),
              if (!is_shopping) {
                tags$span(
                  class = "task-toggle",
                  onclick = sprintf("Shiny.setInputValue('toggle_subtask', %d, {priority:'event'});", sid),
                  if (st_for_task$done[j]) "☑️" else "⬜"
                )
              },
              tags$span(class = "subtask-title", st_for_task$title[j])
            )
          }),
          # Show toggle button if more than 5 subtasks
          if (total_subtask_count > 5) {
            actionButton(
              paste0("toggle_subtasks_", id),
              if (show_all) paste0("Show Last 5 of ", total_subtask_count) else paste0("Show All ", total_subtask_count),
              style = "padding:3px 8px; font-size:0.85em; margin-top:5px;",
              onclick = sprintf("Shiny.setInputValue('toggle_subtasks_full', %d, {priority:'event'});", id)
            )
          },
          textInput(
            paste0("new_sub_", id),
            NULL,
            placeholder = if (is_shopping) "New item" else "New subtask"
          ),
          actionButton(
            paste0("add_sub_", id),
            if (is_shopping) "Add Item" else "Add Subtask",
            onclick = sprintf(
              "Shiny.setInputValue('add_subtask', {parent:%d, nonce:Math.random()}, {priority:'event'});",
              id
            )
          )
        )
      } else NULL

      export_btn <- if (is_shopping) {
        actionButton(
          paste0("export_shopping_", id),
          sprintf("Export Shopping list - %s", df_subset$task[i]),
          style = "padding:2px 6px; font-size:0.85em;",
          onclick = sprintf(
            "Shiny.setInputValue('export_shopping', {parent:%d, nonce:Math.random()}, {priority:'event'});",
            id
          )
        )
      } else NULL
      div(
        class = "task-card-wrapper",
        style = paste0("background-color:", annotation_color(df_subset$annotation[i], dark_mode), ";"),
        tags$div(
          class = "task-card-row",
          tags$span(
            style = "cursor:pointer; color:#cc0000; font-size:16px;",
            onclick = sprintf("Shiny.setInputValue('delete_task', %d, {priority:'event'});", id),
            "❌"
          ),
          tags$span(
            class = "task-toggle",
            onclick = sprintf("Shiny.setInputValue('toggle_task', %d, {priority:'event'});", id),
            if (df_subset$done[i]) "☑️" else "⬜"
          ),
          tags$span(class = "task-title", df_subset$task[i]),
          subtask_badge,
          actionButton(
            paste0("expand_", id),
            if (id %in% expanded_ids) "▼" else "▶",
            style = "padding:1px 5px;",
            onclick = sprintf("Shiny.setInputValue('toggle_expand', %d, {priority:'event'});", id)
          )
        ),
        if (!is.null(export_btn)) {
          tags$div(style = "margin-top:4px;", export_btn)
        },
        sub_panel
      )
    }, "No tasks created today.")
  })
  output$completed_today_tasks <- renderUI({
    df <- tasks_completed_today()
    st <- subtasks()
    dark_mode <- isTRUE(input$dark_mode)
    expanded_ids <- expanded()
    show_all_subtasks_ids <- expanded_subtasks_full()
    build_annotation_columns(df, function(df_subset, i) {
      id <- df_subset$id[i]
      # Filter subtasks: only show those from the last 7 days
      st_for_task_all <- st %>% filter(parent_id == id, !done | as.Date(created_at) >= Sys.Date() - 7) %>% arrange(desc(done))
      is_shopping <- identical(df_subset$annotation[i], "Shopping list")
      total_subtask_count <- nrow(st_for_task_all)
      show_all <- id %in% show_all_subtasks_ids
      # Limit to 5 unless showing all
      st_for_task <- if (!show_all && total_subtask_count > 5) {
        st_for_task_all %>% slice(1:5)
      } else {
        st_for_task_all
      }
      subtask_badge <- if (total_subtask_count > 0) {
        tags$span(
          style = "font-size:0.9em; opacity:0.75;",
          paste0(
            "(",
            total_subtask_count,
            if (is_shopping) "item" else "",
            if (is_shopping) ifelse(total_subtask_count > 1, "s", ""),
            ")"
          )
        )
      } else NULL
      sub_panel <- if (id %in% expanded_ids) {
        div(
          style = "margin-left:20px; margin-top:5px;",
          lapply(seq_len(nrow(st_for_task)), function(j) {
            sid <- st_for_task$sub_id[j]
            div(
              class = "subtask-row",
              tags$span(
                style = "cursor:pointer; color:#cc0000;",
                onclick = sprintf("Shiny.setInputValue('delete_subtask', %d, {priority:'event'});", sid),
                "❌"
              ),
              if (!is_shopping) {
                tags$span(
                  class = "task-toggle",
                  onclick = sprintf("Shiny.setInputValue('toggle_subtask', %d, {priority:'event'});", sid),
                  if (st_for_task$done[j]) "☑️" else "⬜"
                )
              },
              tags$span(class = "subtask-title", st_for_task$title[j])
            )
          }),
          # Show toggle button if more than 5 subtasks
          if (total_subtask_count > 5) {
            actionButton(
              paste0("toggle_subtasks_", id),
              if (show_all) paste0("Show Last 5 of ", total_subtask_count) else paste0("Show All ", total_subtask_count),
              style = "padding:3px 8px; font-size:0.85em; margin-top:5px;",
              onclick = sprintf("Shiny.setInputValue('toggle_subtasks_full', %d, {priority:'event'});", id)
            )
          },
          textInput(
            paste0("new_sub_", id),
            NULL,
            placeholder = if (is_shopping) "New item" else "New subtask"
          ),
          actionButton(
            paste0("add_sub_", id),
            if (is_shopping) "Add Item" else "Add Subtask",
            onclick = sprintf(
              "Shiny.setInputValue('add_subtask', {parent:%d, nonce:Math.random()}, {priority:'event'});",
              id
            )
          )
        )
      } else NULL

      export_btn <- if (is_shopping) {
        actionButton(
          paste0("export_shopping_", id),
          sprintf("Export Shopping list - %s", df_subset$task[i]),
          style = "padding:2px 6px; font-size:0.85em;",
          onclick = sprintf(
            "Shiny.setInputValue('export_shopping', {parent:%d, nonce:Math.random()}, {priority:'event'});",
            id
          )
        )
      } else NULL
      div(
        class = "task-card-wrapper",
        style = paste0("background-color:", annotation_color(df_subset$annotation[i], dark_mode), ";"),
        tags$div(
          class = "task-card-row",
          tags$span(
            style = "cursor:pointer; color:#cc0000; font-size:16px;",
            onclick = sprintf("Shiny.setInputValue('delete_task', %d, {priority:'event'});", id),
            "❌"
          ),
          tags$span(
            class = "task-toggle",
            onclick = sprintf("Shiny.setInputValue('toggle_task', %d, {priority:'event'});", id),
            if (df_subset$done[i]) "☑️" else "⬜"
          ),
          tags$span(class = "task-title", df_subset$task[i]),
          subtask_badge,
          actionButton(
            paste0("expand_", id),
            if (id %in% expanded_ids) "▼" else "▶",
            style = "padding:1px 5px;",
            onclick = sprintf("Shiny.setInputValue('toggle_expand', %d, {priority:'event'});", id)
          )
        ),
        if (!is.null(export_btn)) {
          tags$div(style = "margin-top:4px;", export_btn)
        },
        sub_panel
      )
    }, "No tasks completed today yet.")
  })

  output$today_workouts <- renderUI({
    df <- workouts_today() %>% filter(!done)
    ws <- workout_sets()
    expanded_wids <- expanded_workouts()

    if (nrow(df) == 0) {
      return(tags$div("No workouts added yet."))
    }

    rows <- lapply(seq_len(nrow(df)), function(i) {
      wid <- df$workout_id[i]
      workout_done <- isTRUE(df$done[i])
      sets_for_workout <- ws %>% filter(workout_id == wid)
      has_sets <- nrow(sets_for_workout) > 0
      is_expanded <- wid %in% expanded_wids
      title_style <- paste0(
        "font-weight:bold;",
        if (workout_done) " text-decoration:line-through; opacity:0.7;" else ""
      )
      tags$div(
        class = "task-card-wrapper workout-card",
        style = "background-color:#2d5aa8; color:#ffffff;",
        tags$div(
          style = "display:flex; flex-direction:column; gap:3px;",
          div(
            style = "display:flex; align-items:center; gap:5px;",
            tags$span(
              style = "cursor:pointer; color:#ff4444; font-size:16px;",
              onclick = sprintf("Shiny.setInputValue('delete_workout', %d, {priority:'event'});", wid),
              "❌"
            ),
            tags$span(
              class = "task-toggle",
              onclick = sprintf("Shiny.setInputValue('toggle_workout', %d, {priority:'event'});", wid),
              if (workout_done) "☑️" else "⬜"
            ),
            tags$span(style = title_style, df$workout_type[i]),
            if (has_sets) {
              actionButton(
                paste0("expand_workout_", wid),
                if (is_expanded) "▼" else "▶",
                style = "padding:1px 5px;",
                onclick = sprintf("Shiny.setInputValue('toggle_expand_workout', %d, {priority:'event'});", wid)
              )
            }
          ),
          if (identical(df$workout_type[i], "Home workout")) {
            tags$span(
              paste0(df$exercise[i], " - ", df$repetitions[i], " reps"),
              style = "font-size:0.95em;"
            )
          } else if (identical(df$workout_type[i], "Basketball") || identical(df$workout_type[i], "Gym workout")) {
            if (!is.na(df$duration_minutes[i])) {
              tags$span(
                paste0(df$duration_minutes[i], " min"),
                style = "font-size:0.95em;"
              )
            }
          } else NULL,
          if (!is.na(df$calories[i])) {
            tags$span(
              paste0("🔥 ", df$calories[i], " kcal"),
              style = "font-size:0.9em; color:#ffd966; font-weight:600;"
            )
          } else NULL,
          if (has_sets) {
            actual_set_count <- nrow(sets_for_workout)
            tags$span(style = "font-size:0.9em; font-weight:bold;", paste0(actual_set_count, " set", ifelse(actual_set_count == 1, "", "s")))
          } else NULL,
          if (has_sets && is_expanded) {
            div(
              style = "margin-left:6px; display:flex; flex-direction:column; gap:4px;",
              lapply(seq_len(nrow(sets_for_workout)), function(j) {
                sid <- sets_for_workout$set_id[j]
                div(
                  style = "display:flex; align-items:center; gap:8px;",
                  tags$span(
                    style = "cursor:pointer; color:#ff4444;",
                    onclick = sprintf("Shiny.setInputValue('delete_workout_set', %d, {priority:'event'});", sid),
                    "❌"
                  ),
                  tags$span(
                    class = "task-toggle",
                    style = "font-size:18px;",
                    onclick = sprintf("Shiny.setInputValue('toggle_workout_set', %d, {priority:'event'});", sid),
                    if (sets_for_workout$done[j]) "☑️" else "⬜"
                  ),
                  tags$span(sets_for_workout$label[j])
                )
              })
            )
          } else NULL,
          if (nzchar(df$notes[i])) tags$span(df$notes[i]) else NULL,
          tags$span(
            style = "font-size:0.85em; opacity:0.8;",
            format(df$created_at[i], "%Y-%m-%d %H:%M")
          )
        )
      )
    })

    do.call(tagList, rows)
  })

  output$completed_workouts <- renderUI({
    df <- workouts_completed_today()
    ws <- workout_sets()
    expanded_wids <- expanded_workouts()

    if (nrow(df) == 0) {
      return(tags$div("No workouts completed yet."))
    }

    rows <- lapply(seq_len(nrow(df)), function(i) {
      wid <- df$workout_id[i]
      sets_for_workout <- ws %>% filter(workout_id == wid)
      has_sets <- nrow(sets_for_workout) > 0
      is_expanded <- wid %in% expanded_wids
      tags$div(
        class = "task-card-wrapper workout-card",
        style = "background-color:#5a8fcc; color:#ffffff; opacity:0.85;",
        tags$div(
          style = "display:flex; flex-direction:column; gap:3px;",
          div(
            style = "display:flex; align-items:center; gap:5px;",
            tags$span("☑️"),
            tags$span(
              style = "font-weight:bold; text-decoration:line-through;",
              df$workout_type[i]
            ),
            tags$span(
              style = "font-size:0.85em; opacity:0.8;",
              paste("Completed:", format(df$completed_at[i], "%H:%M"))
            ),
            if (has_sets) {
              actionButton(
                paste0("expand_workout_", wid),
                if (is_expanded) "▼" else "▶",
                style = "padding:1px 5px;",
                onclick = sprintf("Shiny.setInputValue('toggle_expand_workout', %d, {priority:'event'});", wid)
              )
            }
          ),
          if (identical(df$workout_type[i], "Home workout")) {
            tags$span(
              paste0(df$exercise[i], " - ", df$repetitions[i], " reps"),
              style = "font-size:0.95em;"
            )
          } else if (identical(df$workout_type[i], "Basketball") || identical(df$workout_type[i], "Gym workout")) {
            if (!is.na(df$duration_minutes[i])) {
              tags$span(
                paste0(df$duration_minutes[i], " min"),
                style = "font-size:0.95em;"
              )
            }
          } else NULL,
          if (!is.na(df$calories[i])) {
            tags$span(
              paste0("🔥 ", df$calories[i], " kcal"),
              style = "font-size:0.9em; color:#ffd966; font-weight:600;"
            )
          } else NULL,
          if (has_sets) {
            actual_set_count <- nrow(sets_for_workout)
            tags$span(style = "font-size:0.9em; font-weight:bold;", paste0(actual_set_count, " set", ifelse(actual_set_count == 1, "", "s")))
          } else NULL,
          if (has_sets && is_expanded) {
            div(
              style = "margin-left:6px; display:flex; flex-direction:column; gap:4px;",
              lapply(seq_len(nrow(sets_for_workout)), function(j) {
                tags$div(
                  style = "display:flex; align-items:center; gap:8px; opacity:0.8;",
                  tags$span("☑️"),
                  tags$span(sets_for_workout$label[j], style = "text-decoration:line-through;")
                )
              })
            )
          } else NULL,
          if (!is.na(df$notes[i]) && trimws(df$notes[i]) != "") {
            tags$div(
              style = "font-size:0.9em; opacity:0.8;", df$notes[i]
            )
          } else NULL
        )
      )
    })

    do.call(tagList, rows)
  })
  
  
  
  #──────────────────────────────────────────
  # Today's counters
  #──────────────────────────────────────────
  output$tasks_added_today <- renderText({
    total_added <- nrow(tasks_created_today()) + nrow(subtasks_created_today())
    paste("Tasks added today (incl. subtasks):", total_added)
  })
  
  output$tasks_done_today <- renderText({
    total_done <- nrow(tasks_completed_today()) + nrow(subtasks_completed_today())
    paste("Tasks done today (incl. subtasks):", total_done)
  })
  
  
  #──────────────────────────────────────────
  # Load all logs for plotting
  #──────────────────────────────────────────
  all_logs <- reactive({
    tasks()   # <-- ensures this reactive depends on tasks()

    files <- list.files(log_dir, pattern = "^tasks_\\d{4}-\\d{2}-\\d{2}\\.csv$", full.names = TRUE)
    if (length(files) == 0) return(NULL)

    logs <- lapply(files, function(f) {
      df <- read.csv(f, stringsAsFactors = FALSE)
      df$created_at   <- as.POSIXct(df$created_at)
      df$completed_at <- as.POSIXct(df$completed_at)
      df
    })

    bind_rows(logs) %>%
      arrange(id, created_at) %>%
      group_by(id) %>%
      slice_head(n = 1) %>%
      ungroup()
  })

  all_subtask_logs <- reactive({
    subtasks()   # <-- ensures this reactive depends on subtasks()

    files <- list.files(log_dir, pattern = "^subtasks_\\d{4}-\\d{2}-\\d{2}\\.csv$", full.names = TRUE)
    if (length(files) == 0) return(NULL)

    logs <- lapply(files, function(f) {
      df <- tryCatch(read.csv(f, stringsAsFactors = FALSE), error = function(e) NULL)
      if (is.null(df)) return(NULL)
      df <- normalize_subtasks(df)
      df
    })

    logs <- logs[!sapply(logs, is.null)]
    if (length(logs) == 0) return(NULL)

    bind_rows(logs) %>%
      arrange(sub_id, created_at) %>%
      group_by(sub_id) %>%
      slice_head(n = 1) %>%
      ungroup()
  })

  all_workout_logs <- reactive({
    workouts()   # <-- ensures this reactive depends on workouts()

    files <- list.files(log_dir, pattern = "^workouts_\\d{4}-\\d{2}-\\d{2}\\.csv$", full.names = TRUE)
    if (length(files) == 0) return(NULL)

    logs <- lapply(files, function(f) {
      df <- tryCatch(read.csv(f, stringsAsFactors = FALSE), error = function(e) NULL)
      if (is.null(df)) return(NULL)
      df <- normalize_workouts(df)
      df
    })

    logs <- logs[!sapply(logs, is.null)]
    if (length(logs) == 0) return(NULL)

    bind_rows(logs) %>%
      arrange(workout_id, created_at) %>%
      group_by(workout_id) %>%
      slice_head(n = 1) %>%
      ungroup()
  })
  
  
  
  #──────────────────────────────────────────
  # Plot: task activity with dynamic time range
  #──────────────────────────────────────────
  output$task_history_plot <- renderPlot({
    df <- all_logs()
    if (is.null(df)) return(NULL)

    dark_mode <- isTRUE(input$dark_mode)
    time_range <- input$task_time_range

    today <- Sys.Date()

    # Determine date range based on selection
    days_back <- switch(time_range,
      "2weeks" = 13,
      "2months" = 60,
      "6months" = 180,
      13  # default
    )
    date_range <- seq(today - days_back, today, by = "day")

    # Tasks added in range
    added_tasks <- df %>%
      mutate(date = as.Date(created_at)) %>%
      filter(date %in% date_range) %>%
      count(date)

    # Get shopping list task IDs to exclude their subtasks
    shopping_list_ids <- df %>%
      filter(annotation == "Shopping list") %>%
      pull(id)

    # Subtasks added in range (excluding shopping list items)
    subtask_logs <- all_subtask_logs()
    added_subtasks <- if (!is.null(subtask_logs)) {
      subtask_logs %>%
        filter(!parent_id %in% shopping_list_ids) %>%
        mutate(date = as.Date(created_at)) %>%
        filter(date %in% date_range) %>%
        count(date)
    } else {
      tibble(date = as.Date(character()), n = integer())
    }

    # Combine tasks and non-shopping subtasks
    added <- bind_rows(added_tasks, added_subtasks) %>%
      group_by(date) %>%
      summarise(n = sum(n), .groups = "drop") %>%
      right_join(data.frame(date = date_range), by = "date") %>%
      mutate(n = ifelse(is.na(n), 0, n),
             type = "added")

    # Tasks completed in range
    done_tasks <- df %>%
      mutate(date = as.Date(completed_at)) %>%
      filter(!is.na(date), date %in% date_range) %>%
      count(date)

    done_subtasks <- subtasks() %>%
      mutate(date = as.Date(completed_at)) %>%
      filter(!is.na(date), date %in% date_range) %>%
      count(date)

    done <- bind_rows(done_tasks, done_subtasks) %>%
      group_by(date) %>%
      summarise(n = sum(n), .groups = "drop") %>%
      right_join(data.frame(date = date_range), by = "date") %>%
      mutate(n = ifelse(is.na(n), 0, n),
             type = "done")
    
    # Combine into one df for ggplot
    history <- bind_rows(added, done)
    
    plot_bg     <- if (dark_mode) "#121212" else "#ffffff"
    panel_bg    <- if (dark_mode) "#121212" else "#f7f7f7"
    grid_major  <- if (dark_mode) "#2a2a2a" else "#dcdcdc"
    grid_minor  <- if (dark_mode) "#242424" else "#ededed"
    text_color  <- if (dark_mode) "#e4e4e4" else "#1f1f1f"
    
    #step size on y axis
    
    max_y <- max(history$n, na.rm = TRUE)
    step  <- if (max_y <= 20) 2 else 5
    step  <- if (max_y <= 30) 5 else 10
    
    #curve data
    
    smooth_curve <- function(df, n = 300) {
      df <- df %>% arrange(date)
      
      x <- as.numeric(df$date)
      y <- df$n
      
      x_smooth <- seq(min(x), max(x), length.out = n)
      y_smooth <- spline(x, y, xout = x_smooth)$y
      
      # Use monotone Hyman spline to avoid overshoot + clamp >= 0
      y_smooth <- pmax(y_smooth, 0)
      
      tibble(
        date = as.Date(x_smooth, origin = "1970-01-01"),
        n = y_smooth
      )
    }
    
    
    
    added_smooth <- smooth_curve(added)
    done_smooth  <- smooth_curve(done)
    
    history_smooth <- bind_rows(
      added_smooth %>% mutate(type = "added"),
      done_smooth  %>% mutate(type = "done")
    )
    
    smooth_added <- smooth_curve(history %>% filter(type == "added"))
    smooth_done  <- smooth_curve(history %>% filter(type == "done"))

    month_ranges <- tibble(date = date_range) %>%
      mutate(month = format(date, "%Y-%m")) %>%
      group_by(month) %>%
      summarise(
        month_start = min(date),
        month_end = max(date),
        month_mid = month_start + floor((month_end - month_start) / 2),
        .groups = "drop"
      ) %>%
      mutate(
        label = format(month_start, "%b"),
        fill_group = row_number()
      )

    month_fill_colors <- if (dark_mode) {
      c("#181818", "#1f1f1f")
    } else {
      c("#f7f7f7", "#efefef")
    }


    # Build base plot
    p <- ggplot() +
      geom_rect(
        data = month_ranges,
        aes(
          xmin = month_start,
          xmax = month_end + 1,
          ymin = -Inf,
          ymax = Inf,
          fill = factor(fill_group)
        ),
        alpha = 0.4,
        inherit.aes = FALSE
      ) +
      # FILLED smooth areas
      geom_ribbon(
        data = smooth_added,
        aes(x = date, ymin = 0, ymax = n),
        fill = "#b3b3b3", alpha = 0.20
      ) +
      geom_ribbon(
        data = smooth_done,
        aes(x = date, ymin = 0, ymax = n),
        fill = "#32CD32", alpha = 0.20
      ) +

      # SMOOTHED curves
      geom_line(
        data = smooth_added,
        aes(x = date, y = n, color = "added"),
        size = 1
      ) +
      geom_line(
        data = smooth_done,
        aes(x = date, y = n, color = "done"),
        size = 1
      ) +

      # ORIGINAL DATA POINTS
      geom_point(
        data = history,
        aes(x = date, y = n, color = type),
        size = 2
      ) +

      # COLOR + LABELS + SCALES
      scale_color_manual(
        values = c("added" = "#b3b3b3", "done" = "#32CD32"),
        labels = c("Tasks Added (incl. subtasks)", "Tasks Completed (incl. subtasks)")
      ) +
      scale_fill_manual(values = month_fill_colors, guide = "none") +
      scale_y_continuous(
        breaks = seq(0, max_y + step, by = step),
        expand = expansion(mult = c(0.15, 0.05))
      )

    # Date breaks based on time range
    if (time_range == "2weeks") {
      p <- p + scale_x_date(date_breaks = "2 days", date_labels = "%d")
    } else {
      # For 2 months and 6 months: show 1st and 15th of each month
      start_date <- min(date_range)
      end_date <- max(date_range)

      start_month <- as.Date(format(start_date, "%Y-%m-01"))
      end_month <- as.Date(format(end_date, "%Y-%m-01"))

      month_seq <- seq(start_month, end_month, by = "month")
      breaks_1st <- month_seq
      breaks_15th <- as.Date(paste0(format(month_seq, "%Y-%m"), "-15"))

      all_breaks <- sort(c(breaks_1st, breaks_15th))
      all_breaks <- all_breaks[all_breaks >= start_date & all_breaks <= end_date]

      p <- p + scale_x_date(breaks = all_breaks, date_labels = "%d")
    }

    # Add labels and theme
    p <- p +
      labs(
        x = "Date",
        y = "Number of Tasks",
        color = ""
      ) +
      geom_text(
        data = month_ranges,
        aes(x = month_mid, y = -step * 0.4, label = label),
        color = text_color,
        size = 6,
        fontface = "bold",
        inherit.aes = FALSE
      ) +
      theme_minimal(base_size = 18) +
      theme(
        legend.position = "top",
        legend.direction = "vertical",
        plot.title = element_text(face = "bold", color = text_color),
        plot.background = element_rect(fill = plot_bg, color = NA),
        panel.background = element_rect(fill = panel_bg, color = NA),
        panel.grid.major = element_line(color = grid_major),
        panel.grid.minor = element_line(color = grid_minor),
        axis.text = element_text(color = text_color),
        axis.title = element_text(color = text_color),
        legend.text = element_text(color = text_color),
        legend.background = element_rect(fill = panel_bg, color = NA)
      )

    p
    


  })

  #──────────────────────────────────────────
  # Plot: workout calories with dynamic time range
  #──────────────────────────────────────────
  output$workout_history_plot <- renderPlot({
    df <- all_workout_logs()
    if (is.null(df) || nrow(df) == 0) return(NULL)

    dark_mode <- isTRUE(input$dark_mode)
    time_range <- input$workout_time_range

    today <- Sys.Date()

    # Get earliest data point
    min_date <- min(as.Date(df$created_at), na.rm = TRUE)
    if (is.na(min_date) || is.infinite(min_date)) {
      min_date <- today - 13  # Default to 2 weeks if no data
    }

    # Calculate date range based on selection with fallback to earliest data
    date_range <- switch(time_range,
      "2weeks" = {
        start_date <- max(min_date, today - 13)
        seq(start_date, today, by = "day")
      },
      "3months" = {
        start_date <- max(min_date, today - 89)
        seq(start_date, today, by = "day")
      },
      "6months" = {
        start_date <- max(min_date, today - 179)
        seq(start_date, today, by = "day")
      },
      "all" = seq(min_date, today, by = "day")
    )

    # Calculate daily calorie totals
    daily_calories <- df %>%
      filter(!is.na(calories)) %>%
      mutate(date = as.Date(created_at)) %>%
      filter(date %in% date_range) %>%
      group_by(date) %>%
      summarise(daily_kcal = sum(calories, na.rm = TRUE), .groups = "drop") %>%
      right_join(data.frame(date = date_range), by = "date") %>%
      mutate(daily_kcal = ifelse(is.na(daily_kcal), 0, daily_kcal)) %>%
      arrange(date) %>%
      mutate(cumulative_kcal = cumsum(daily_kcal))

    # Get unique workout types per date for stacked bars (one bar per date, split by type)
    workout_bars <- df %>%
      filter(!is.na(calories)) %>%
      mutate(date = as.Date(created_at)) %>%
      filter(date %in% date_range) %>%
      distinct(date, workout_type) %>%
      left_join(daily_calories %>% select(date, cumulative_kcal), by = "date") %>%
      group_by(date) %>%
      mutate(
        n_types = n(),
        type_idx = row_number(),
        # Split bar evenly between workout types
        y_start = cumulative_kcal * (type_idx - 1) / n_types,
        y_end = cumulative_kcal * type_idx / n_types
      ) %>%
      ungroup()

    # Colors
    plot_bg     <- if (dark_mode) "#121212" else "#ffffff"
    panel_bg    <- if (dark_mode) "#121212" else "#f7f7f7"
    grid_major  <- if (dark_mode) "#2a2a2a" else "#dcdcdc"
    grid_minor  <- if (dark_mode) "#242424" else "#ededed"
    text_color  <- if (dark_mode) "#e4e4e4" else "#1f1f1f"

    # Workout type colors
    workout_colors <- c(
      "Home workout" = "#ff6b9d",
      "Basketball" = "#4ecdc4",
      "Gym workout" = "#ffe66d"
    )

    # Month ranges for background coloring (like task history plot)
    month_ranges <- tibble(date = date_range) %>%
      mutate(month = format(date, "%Y-%m")) %>%
      group_by(month) %>%
      summarise(
        month_start = min(date),
        month_end = max(date),
        month_mid = month_start + floor((month_end - month_start) / 2),
        .groups = "drop"
      ) %>%
      mutate(
        label = format(month_start, "%b"),
        fill_group = row_number()
      )

    month_fill_colors <- if (dark_mode) {
      c("#181818", "#1f1f1f")
    } else {
      c("#f7f7f7", "#efefef")
    }

    # Create plot
    p <- ggplot()

    # Add month background rectangles
    p <- p + geom_rect(
      data = month_ranges,
      aes(
        xmin = month_start,
        xmax = month_end + 1,
        ymin = -Inf,
        ymax = Inf,
        fill = factor(fill_group)
      ),
      alpha = 0.4,
      inherit.aes = FALSE
    ) +
    scale_fill_manual(values = month_fill_colors, guide = "none")

    # Add cumulative area (grey filled)
    if (nrow(daily_calories) > 0) {
      p <- p + geom_area(
        data = daily_calories,
        aes(x = date, y = cumulative_kcal),
        fill = "#808080",
        alpha = 0.4
      ) +
      geom_line(
        data = daily_calories,
        aes(x = date, y = cumulative_kcal),
        color = "#808080",
        size = 1.5
      )
    }

    # Add vertical bars for workout events (stacked by workout type)
    if (nrow(workout_bars) > 0) {
      p <- p + geom_segment(
        data = workout_bars,
        aes(x = date, xend = date, y = y_start, yend = y_end,
            color = workout_type),
        size = 2,
        alpha = 0.7
      ) +
      scale_color_manual(values = workout_colors, name = "Workout Type")
    }

    # Date breaks based on time range
    if (time_range == "2weeks") {
      # For 2 weeks, show every 2 days
      p <- p + scale_x_date(date_breaks = "2 days", date_labels = "%d")
    } else {
      # For 3 months, 6 months, and all time: show 1st and 15th of each month
      start_date <- min(date_range)
      end_date <- max(date_range)

      # Generate sequence of 1st and 15th dates
      start_month <- as.Date(format(start_date, "%Y-%m-01"))
      end_month <- as.Date(format(end_date, "%Y-%m-01"))

      month_seq <- seq(start_month, end_month, by = "month")
      breaks_1st <- month_seq
      breaks_15th <- as.Date(paste0(format(month_seq, "%Y-%m"), "-15"))

      # Combine and filter to only include dates within range
      all_breaks <- sort(c(breaks_1st, breaks_15th))
      all_breaks <- all_breaks[all_breaks >= start_date & all_breaks <= end_date]

      p <- p + scale_x_date(breaks = all_breaks, date_labels = "%d")
    }

    # Formatting - match task history plot styling
    p <- p +
      labs(
        x = "Date",
        y = "Cumulative Calories (kcal)",
        color = ""
      ) +
      geom_text(
        data = month_ranges,
        aes(x = month_mid, y = -max(daily_calories$cumulative_kcal, na.rm = TRUE) * 0.05, label = label),
        color = text_color,
        size = 6,
        fontface = "bold",
        inherit.aes = FALSE
      ) +
      theme_minimal(base_size = 18) +
      theme(
        legend.position = "top",
        plot.title = element_text(face = "bold", color = text_color),
        plot.background = element_rect(fill = plot_bg, color = NA),
        panel.background = element_rect(fill = panel_bg, color = NA),
        panel.grid.major = element_line(color = grid_major),
        panel.grid.minor = element_line(color = grid_minor),
        axis.text = element_text(color = text_color),
        axis.title = element_text(color = text_color),
        legend.text = element_text(color = text_color),
        legend.title = element_text(color = text_color),
        legend.background = element_rect(fill = panel_bg, color = NA)
      )

    p
  })



  #──────────────────────────────────────────
  # Write out today's CSV
  #──────────────────────────────────────────
  observe({
    ensure_log_dir()
    df <- tasks()
    if (nrow(df) > 0) {
      df$created_at   <- format(df$created_at, "%Y-%m-%d %H:%M")
      df$completed_at <- ifelse(
        is.na(df$completed_at),
        NA,
        format(df$completed_at, "%Y-%m-%d %H:%M")
      )
    }
    tryCatch(
      write.csv(df, daily_log_path(), row.names = FALSE),
      error = function(e) {
        message("Failed to write task log: ", conditionMessage(e))
      }
    )
    
    st <- subtasks()
    if (nrow(st) > 0) {
      st$created_at   <- format(st$created_at, "%Y-%m-%d %H:%M")
      st$completed_at <- ifelse(
        is.na(st$completed_at),
        NA,
        format(st$completed_at, "%Y-%m-%d %H:%M")
      )
    }
    tryCatch(
      write.csv(st, subtask_log_path(), row.names = FALSE),
      error = function(e) {
        message("Failed to write subtask log: ", conditionMessage(e))
      }
    )

  wk <- workouts()
  if (nrow(wk) > 0) {
    wk$created_at <- format(wk$created_at, "%Y-%m-%d %H:%M")
    wk$completed_at <- ifelse(
      is.na(wk$completed_at),
      NA,
      format(wk$completed_at, "%Y-%m-%d %H:%M")
    )
  }
  tryCatch(
    write.csv(wk, workout_log_path(), row.names = FALSE),
      error = function(e) {
        message("Failed to write workout log: ", conditionMessage(e))
      }
    )

    wks <- workout_sets()
    if (nrow(wks) > 0) {
      wks$created_at <- format(wks$created_at, "%Y-%m-%d %H:%M")
      wks$completed_at <- ifelse(
        is.na(wks$completed_at),
        NA,
        format(wks$completed_at, "%Y-%m-%d %H:%M")
      )
    }
    tryCatch(
      write.csv(wks, workout_set_log_path(), row.names = FALSE),
      error = function(e) {
        message("Failed to write workout set log: ", conditionMessage(e))
      }
    )
  })


  #──────────────────────────────────────────
  # BRING! SHOPPING LIST INTEGRATION
  #──────────────────────────────────────────

  # Reactive values for Bring! state
  bring_state <- reactiveValues(
    items = list(),           # Items to buy
    completed = list(),       # Recently purchased
    list_name = "",
    list_uuid = "",
    available_lists = list(), # All available lists from Bring!
    last_sync = NULL,
    local_additions = list(), # Items added locally, not yet pushed
    status = "Not synced"
  )

  # Helper to run bring_sync.py
  run_bring_sync <- function(action, items_file = NULL, extra_args = NULL) {
    bring_script <- file.path(script_dir, "bring_sync.py")
    if (!is.null(extra_args)) {
      cmd <- sprintf("python3 %s %s %s", shQuote(bring_script), action, extra_args)
    } else if (is.null(items_file)) {
      cmd <- sprintf("python3 %s %s", shQuote(bring_script), action)
    } else {
      cmd <- sprintf("python3 %s %s %s", shQuote(bring_script), action, shQuote(items_file))
    }
    result <- system(cmd, intern = TRUE)
    tryCatch(
      jsonlite::fromJSON(paste(result, collapse = ""), simplifyVector = FALSE),
      error = function(e) list(error = paste(result, collapse = "\n"))
    )
  }

  # Refresh/Pull from Bring!
  observeEvent(input$bring_refresh, {
    bring_state$status <- "Syncing..."

    result <- run_bring_sync("pull")

    if (!is.null(result$error)) {
      if (result$type == "not_configured") {
        showNotification("Bring! not configured. Run: python3 scripts/setup_bring.py", type = "error", duration = 10)
      } else {
        showNotification(paste("Bring! error:", result$error), type = "error")
      }
      bring_state$status <- "Sync failed"
      return()
    }

    bring_state$items <- result$items
    bring_state$completed <- result$completed
    bring_state$list_name <- result$list_name
    bring_state$list_uuid <- result$list_uuid
    bring_state$last_sync <- Sys.time()
    bring_state$local_additions <- list()
    bring_state$status <- paste("Synced at", format(Sys.time(), "%H:%M"))

    # Also fetch available lists
    lists_result <- run_bring_sync("lists")
    if (!is.null(lists_result$lists)) {
      bring_state$available_lists <- lists_result$lists
    }

    showNotification(
      paste("Loaded", length(result$items), "items from Bring!"),
      type = "message"
    )
  })

  # Add item locally
  observeEvent(input$bring_add_item, {
    item_name <- trimws(input$bring_new_item)
    if (item_name == "") return()

    # Add to local items
    new_item <- list(name = item_name, spec = "", status = "to_buy", local = TRUE)
    bring_state$items <- c(bring_state$items, list(new_item))
    bring_state$local_additions <- c(bring_state$local_additions, item_name)

    updateTextInput(session, "bring_new_item", value = "")
    bring_state$status <- paste(length(bring_state$local_additions), "item(s) pending push")
  })

  # Push to Bring!
  observeEvent(input$bring_push, {
    if (length(bring_state$local_additions) == 0) {
      showNotification("No new items to push", type = "message")
      return()
    }

    bring_state$status <- "Pushing..."

    # Write items to temp file
    temp_file <- file.path(script_dir, "bring_push_temp.txt")
    writeLines(unlist(bring_state$local_additions), temp_file)

    result <- run_bring_sync("push", temp_file)
    unlink(temp_file)

    if (!is.null(result$error)) {
      showNotification(paste("Push failed:", result$error), type = "error")
      bring_state$status <- "Push failed"
      return()
    }

    bring_state$local_additions <- list()
    bring_state$status <- paste("Pushed", result$count, "items at", format(Sys.time(), "%H:%M"))

    showNotification(paste("Pushed", result$count, "items to Bring!"), type = "message")
  })

  # Complete item in Bring!
  observeEvent(input$bring_complete_item, {
    item_name <- input$bring_complete_item

    temp_file <- file.path(script_dir, "bring_complete_temp.txt")
    writeLines(item_name, temp_file)

    result <- run_bring_sync("complete", temp_file)
    unlink(temp_file)

    if (is.null(result$error)) {
      # Move item from items to completed locally
      bring_state$items <- Filter(function(x) x$name != item_name, bring_state$items)
      completed_item <- list(name = item_name, spec = "", status = "completed")
      bring_state$completed <- c(bring_state$completed, list(completed_item))
    }
  })

  # Remove item from Bring!
  observeEvent(input$bring_remove_item, {
    item_name <- input$bring_remove_item

    temp_file <- file.path(script_dir, "bring_remove_temp.txt")
    writeLines(item_name, temp_file)

    result <- run_bring_sync("remove", temp_file)
    unlink(temp_file)

    if (is.null(result$error)) {
      bring_state$items <- Filter(function(x) x$name != item_name, bring_state$items)
      bring_state$completed <- Filter(function(x) x$name != item_name, bring_state$completed)
    }
  })

  # Render Bring! list selector
  output$bring_list_selector <- renderUI({
    lists <- bring_state$available_lists
    current_uuid <- bring_state$list_uuid
    if (length(lists) == 0) {
      tags$p(style = "font-size:0.85em; opacity:0.7;", "Refresh to load lists")
    } else {
      choices <- setNames(
        sapply(lists, function(l) l$uuid),
        sapply(lists, function(l) l$name)
      )
      selectInput(
        "bring_list_select",
        "Active List:",
        choices = choices,
        selected = current_uuid
      )
    }
  })

  # Handle list selection change
  observeEvent(input$bring_list_select, {
    new_uuid <- input$bring_list_select
    lists <- bring_state$available_lists
    selected_list <- lists[sapply(lists, function(l) l$uuid == new_uuid)]

    if (length(selected_list) > 0) {
      list_name <- selected_list[[1]]$name
      # Update config via Python script
      result <- run_bring_sync("set_list", extra_args = sprintf("%s %s", shQuote(new_uuid), shQuote(list_name)))

      if (!is.null(result$success) && result$success) {
        bring_state$list_name <- list_name
        bring_state$list_uuid <- new_uuid
        showNotification(paste("Switched to list:", list_name), type = "message")
        # Auto-refresh to load items from new list
        bring_state$status <- "Switching list..."
        pull_result <- run_bring_sync("pull")
        if (!is.null(pull_result$items)) {
          bring_state$items <- pull_result$items
          bring_state$completed <- pull_result$completed
          bring_state$local_additions <- list()
          bring_state$status <- paste("Synced at", format(Sys.time(), "%H:%M"))
        }
      }
    }
  }, ignoreInit = TRUE)

  # Render Bring! status
  output$bring_status <- renderText({
    bring_state$status
  })

  output$bring_list_name <- renderText({
    if (bring_state$list_name != "") {
      paste("List:", bring_state$list_name)
    } else {
      "Click Refresh to sync"
    }
  })

  # Render Bring! items (to buy)
  output$bring_items <- renderUI({
    items <- bring_state$items
    dark_mode <- isTRUE(input$dark_mode)
    card_bg <- if (dark_mode) "#2a2a2a" else "#ffffff"

    if (length(items) == 0) {
      return(tags$p(style = "opacity: 0.6; font-style: italic;", "No items. Click Refresh to sync."))
    }

    tagList(
      lapply(items, function(item) {
        is_local <- isTRUE(item$local)
        tags$div(
          class = "task-card-wrapper",
          style = paste0(
            "background: ", card_bg, "; padding: 8px 12px; margin: 4px; border-radius: 6px; display: inline-flex; align-items: center; gap: 8px;",
            if (is_local) " border: 2px dashed #4CAF50;" else ""
          ),
          tags$span(
            class = "task-toggle",
            style = "cursor: pointer;",
            onclick = sprintf("Shiny.setInputValue('bring_complete_item', '%s', {priority: 'event'});", item$name),
            HTML("&#x2B1C;")  # Empty checkbox
          ),
          tags$span(item$name),
          if (item$spec != "") tags$span(style = "opacity: 0.6; font-size: 0.9em;", paste0("(", item$spec, ")")),
          if (is_local) tags$span(style = "color: #4CAF50; font-size: 0.8em;", "NEW"),
          tags$span(
            style = "cursor: pointer; margin-left: auto;",
            onclick = sprintf("Shiny.setInputValue('bring_remove_item', '%s', {priority: 'event'});", item$name),
            HTML("&#x274C;")  # X
          )
        )
      })
    )
  })

  # Render Bring! completed items
  output$bring_completed <- renderUI({
    items <- bring_state$completed
    dark_mode <- isTRUE(input$dark_mode)
    card_bg <- if (dark_mode) "#1e3a1e" else "#e8f5e9"

    if (length(items) == 0) {
      return(tags$p(style = "opacity: 0.6; font-style: italic;", "No recently purchased items."))
    }

    tagList(
      lapply(items, function(item) {
        tags$div(
          class = "task-card-wrapper",
          style = paste0("background: ", card_bg, "; padding: 8px 12px; margin: 4px; border-radius: 6px; display: inline-flex; align-items: center; gap: 8px;"),
          tags$span(HTML("&#x2705;")),  # Checkmark
          tags$span(style = "text-decoration: line-through; opacity: 0.7;", item$name),
          tags$span(
            style = "cursor: pointer; margin-left: auto;",
            onclick = sprintf("Shiny.setInputValue('bring_remove_item', '%s', {priority: 'event'});", item$name),
            HTML("&#x274C;")
          )
        )
      })
    )
  })


  observeEvent(input$browser_inactive, {
    message("Auto-shutdown triggered due to inactivity.")
    
    # Let the browser close first
    session$close()
    
    # Then stop the R process
    stopApp()
  })
  
}


shinyApp(ui, server)
