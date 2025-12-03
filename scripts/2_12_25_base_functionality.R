library(shiny)
library(tibble)
library(dplyr)
#library(rstudioapi)
library(ggplot2)
library(jsonlite)

script_dir <- getwd()
#log_dir <- file.path(app_dir, "logs")

#script_dir <- dirname(getSourceEditorContext()$path)
log_dir <- paste0(script_dir,"/../logs/")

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

normalize_tasks <- function(df) {
  if (is.null(df)) {
    df <- tibble(
      id           = integer(),
      task         = character(),
      annotation   = character(),
      exercise     = character(),
      reps_per_set = numeric(),
      num_sets     = integer(),
      workout_plan = character(),
      total_kcal   = numeric(),
      done         = logical(),
      created_at   = as.POSIXct(character()),
      completed_at = as.POSIXct(character())
    )
  }

  n <- nrow(df)

  if (!"id" %in% names(df)) df$id <- rep(NA_integer_, n)
  if (!"task" %in% names(df)) df$task <- rep(NA_character_, n)
  if (!"annotation" %in% names(df)) df$annotation <- rep(NA_character_, n)
  if (!"exercise" %in% names(df)) df$exercise <- rep(NA_character_, n)
  if (!"reps_per_set" %in% names(df)) df$reps_per_set <- rep(NA_real_, n)
  if (!"num_sets" %in% names(df)) df$num_sets <- rep(NA_integer_, n)
  if (!"workout_plan" %in% names(df)) df$workout_plan <- rep(NA_character_, n)
  if (!"total_kcal" %in% names(df)) df$total_kcal <- rep(NA_real_, n)
  if (!"done" %in% names(df)) df$done <- rep(NA, n)
  if (!"created_at" %in% names(df)) df$created_at <- rep(as.POSIXct(NA), n)
  if (!"completed_at" %in% names(df)) df$completed_at <- rep(as.POSIXct(NA), n)

  df$id           <- as.integer(df$id)
  df$task         <- as.character(df$task)
  df$annotation   <- as.character(df$annotation)
  df$exercise     <- as.character(df$exercise)
  df$reps_per_set <- as.numeric(df$reps_per_set)
  df$num_sets     <- as.integer(df$num_sets)
  df$workout_plan <- as.character(df$workout_plan)
  df$total_kcal   <- as.numeric(df$total_kcal)
  df$done         <- as.logical(df$done)
  df$created_at   <- as.POSIXct(df$created_at)
  df$completed_at <- as.POSIXct(df$completed_at)

  # backfill workout plan strings from legacy single-exercise columns when needed
  if (n > 0 && "workout_plan" %in% names(df)) {
    for (i in seq_len(n)) {
      if (is.na(df$workout_plan[i]) || df$workout_plan[i] == "") {
        if (!is.na(df$exercise[i]) && df$exercise[i] != "") {
          legacy_plan <- tibble(
            exercise     = df$exercise[i],
            reps_per_set = df$reps_per_set[i],
            num_sets     = df$num_sets[i]
          )
          df$workout_plan[i] <- toJSON(legacy_plan, auto_unbox = TRUE)
        } else if (identical(df$annotation[i], "Workout")) {
          df$workout_plan[i] <- toJSON(tibble(exercise = character(), reps_per_set = numeric(), num_sets = integer()), auto_unbox = TRUE)
        }
      }
    }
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

  if (!"sub_id" %in% names(df)) df$sub_id <- integer()
  if (!"parent_id" %in% names(df)) df$parent_id <- integer()
  if (!"title" %in% names(df)) df$title <- character()
  if (!"done" %in% names(df)) df$done <- logical()
  if (!"created_at" %in% names(df)) df$created_at <- as.POSIXct(character())
  if (!"completed_at" %in% names(df)) df$completed_at <- as.POSIXct(character())

  df$sub_id       <- as.integer(df$sub_id)
  df$parent_id    <- as.integer(df$parent_id)
  df$title        <- as.character(df$title)
  df$done         <- as.logical(df$done)
  df$created_at   <- as.POSIXct(df$created_at)
  df$completed_at <- as.POSIXct(df$completed_at)
  df
}
  
ui <- fluidPage(
  tags$head(uiOutput("theme_styles")),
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
        actionButton("ann_workout", "Workout"),
        actionButton("ann_shopping", "Shopping list"),
        actionButton("ann_misc", "Misc"),

        div(style = "display:none;", textInput("annotation", NULL)),
        conditionalPanel(
          condition = "input.annotation == 'Workout'",
          selectInput(
            "workout_exercise",
            "Exercise",
            choices = c("Pushups", "Situps", "Calf Raises", "Curls"),
            selected = "Pushups"
          ),
          numericInput(
            "workout_reps",
            "Reps per set",
            value = 10,
            min = 1,
            step = 1
          ),
          numericInput(
            "workout_sets",
            "Number of sets",
            value = 3,
            min = 1,
            step = 1
          )
        ),
        br(),
        actionButton("add_task", "Add Task"),
        br(), br()
      ),
      
      br(),  # space between sidebars
      
      # SIDEBAR 2 — Today's Stats
      wellPanel(
        h3("Today's Stats"),
        textOutput("tasks_added_today"),
        textOutput("tasks_done_today"),
        br(),
        h4("Recent Activity"),
        plotOutput("task_history_plot", height = "250px")
      )
    ),   # ← FIXED: this parenthesis closes column(width=3)
    
    # MAIN PANEL
    column(
      width = 9,
      h3("Current Undone Tasks"),
      uiOutput("undone_tasks"),
      
      h3("Tasks Created Today"),
      uiOutput("today_tasks"),

      h3("Tasks Completed Today"),
      uiOutput("completed_today_tasks"),

      h3("Workout Calories"),
      plotOutput("workout_kcal_plot", height = "250px"),
      textOutput("workout_kcal_total")
    )
  )
)








server <- function(input, output, session) {

  #──────────────────────────────────────────
  # Annotation color palette
  #──────────────────────────────────────────
  annotation_color <- function(annotation, dark_mode = TRUE) {
    pal <- if (dark_mode) {
      c(
        Personal = "#1f3d5a",
        Official = "#5a3b1e",
        Work     = "#1f5a3d",
        Workout  = "#5a4a1f",
        `Shopping list` = "#5a1f4d",
        Misc     = "#2f2f2f"
      )
    } else {
      c(
        Personal = "#d9e4f5",
        Official = "#f6e3cf",
        Work     = "#d8f1e4",
        Workout  = "#f0e5d2",
        `Shopping list` = "#f1d8ee",
        Misc     = "#f0f0f0"
      )
    }
    col <- pal[as.character(annotation)]
    fallback <- if (dark_mode) "#ffffff" else "#f5f5f5"
    ifelse(is.na(col), fallback, col)
  }

  theme_css <- function(mode = "dark") {
    dark <- identical(mode, "dark")

    bg            <- if (dark) "#121212" else "#f4f4f4"
    text_color    <- if (dark) "#e4e4e4" else "#1f1f1f"
    heading_color <- if (dark) "#f0f0f0" else "#1a1a1a"
    well_bg       <- if (dark) "#1c1c1c" else "#ffffff"
    well_border   <- if (dark) "#2b2b2b" else "#dcdcdc"
    card_shadow   <- if (dark) "0 2px 10px rgba(0,0,0,0.35)" else "0 2px 8px rgba(0,0,0,0.08)"
    card_text     <- if (dark) "#f7f7f7" else "#1a1a1a"
    form_bg       <- if (dark) "#1f1f1f" else "#ffffff"
    form_border   <- if (dark) "#333333" else "#cccccc"
    btn_bg        <- if (dark) "#2a2a2a" else "#f0f0f0"
    btn_border    <- if (dark) "#3a3a3a" else "#d0d0d0"
    btn_hover     <- if (dark) "#3a3a3a" else "#e0e0e0"
    hover_text    <- if (dark) "#ffffff" else "#000000"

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
      "  margin: 4px 8px 8px 0;",
      "  padding: 8px 12px;",
      "  border-radius: 8px;",
      "  max-width: 520px;",
      "  min-width: 360px;",
      "  white-space: normal;",
      "  color: ", card_text, ";",
      "  box-shadow: ", card_shadow, ";",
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
      "}"
    )
  }

  parse_workout_plan <- function(plan_str) {
    if (is.null(plan_str) || is.na(plan_str) || plan_str == "") {
      return(tibble(exercise = character(), reps_per_set = numeric(), num_sets = integer()))
    }

    parsed <- tryCatch(fromJSON(plan_str, simplifyDataFrame = TRUE), error = function(e) NULL)
    if (is.null(parsed)) {
      return(tibble(exercise = character(), reps_per_set = numeric(), num_sets = integer()))
    }

    as_tibble(parsed) %>%
      mutate(
        exercise     = as.character(exercise),
        reps_per_set = as.numeric(reps_per_set),
        num_sets     = as.integer(num_sets)
      )
  }

  serialize_workout_plan <- function(plan_df) {
    toJSON(plan_df, auto_unbox = TRUE)
  }

  ensure_plan_with_blank_row <- function(plan_df) {
    if (nrow(plan_df) == 0) {
      plan_df <- tibble(exercise = "", reps_per_set = NA_real_, num_sets = NA_integer_)
    }

    last_row <- plan_df[nrow(plan_df), ]
    if (!is.na(last_row$exercise) && last_row$exercise != "") {
      plan_df <- bind_rows(plan_df, tibble(exercise = "", reps_per_set = NA_real_, num_sets = NA_integer_))
    }

    plan_df
  }

  calc_workout_kcal <- function(plan_df) {
    if (is.null(plan_df) || nrow(plan_df) == 0) return(NA_real_)

    plan_df <- plan_df %>%
      mutate(
        exercise     = tolower(trimws(exercise)),
        reps_per_set = as.numeric(reps_per_set),
        num_sets     = as.numeric(num_sets)
      ) %>%
      filter(exercise != "", !is.na(reps_per_set), !is.na(num_sets), reps_per_set > 0, num_sets > 0)

    if (nrow(plan_df) == 0) return(NA_real_)

    factors <- c(
      "pushups"      = 0.48,
      "situps"       = 0.35,
      "calf raises"  = 0.13,
      "curls"        = 0.30
    )

    plan_df$factor <- factors[plan_df$exercise]
    plan_df$factor[is.na(plan_df$factor)] <- 0

    totals <- plan_df$reps_per_set * plan_df$num_sets * plan_df$factor
    if (length(totals) == 0) return(NA_real_)

    sum(totals)
  }

  output$theme_styles <- renderUI({
    mode <- if (isTRUE(input$dark_mode)) "dark" else "light"
    tags$style(HTML(theme_css(mode)))
  })

  # helper to update workout details as user edits card inputs
  update_workout_details <- function(task_id) {
    df <- tasks()
    idx <- which(df$id == task_id)
    if (length(idx) != 1) return(NULL)

    plan_df <- parse_workout_plan(df$workout_plan[idx])
    plan_df <- ensure_plan_with_blank_row(plan_df)

    rows <- seq_len(nrow(plan_df))
    updated_plan <- lapply(rows, function(r) {
      exercise_id <- paste0("exercise_", task_id, "_", r)
      reps_id     <- paste0("reps_", task_id, "_", r)
      sets_id     <- paste0("sets_", task_id, "_", r)

      exercise_val <- input[[exercise_id]]
      reps_val     <- input[[reps_id]]
      sets_val     <- input[[sets_id]]

      tibble(
        exercise     = if (is.null(exercise_val)) plan_df$exercise[r] else exercise_val,
        reps_per_set = if (is.null(reps_val)) plan_df$reps_per_set[r] else as.numeric(reps_val),
        num_sets     = if (is.null(sets_val)) plan_df$num_sets[r] else as.integer(sets_val)
      )
    }) %>% bind_rows()

    updated_plan <- updated_plan %>% filter(!is.na(exercise), exercise != "")

    current_plan <- parse_workout_plan(df$workout_plan[idx]) %>%
      filter(!is.na(exercise), exercise != "")

    # Skip work when both stored and incoming plans are effectively empty
    if (nrow(updated_plan) == 0 && nrow(current_plan) == 0) {
      return(invisible(NULL))
    }

    serialized_plan <- serialize_workout_plan(updated_plan)

    # Skip downstream work if nothing actually changed to avoid reactive churn
    if (identical(serialized_plan, df$workout_plan[idx])) {
      return(invisible(NULL))
    }

    df$workout_plan[idx] <- serialized_plan

    if (identical(df$annotation[idx], "Workout") && df$done[idx]) {
      df$total_kcal[idx] <- calc_workout_kcal(updated_plan)
    } else if (identical(df$annotation[idx], "Workout")) {
      df$total_kcal[idx] <- NA_real_
    }

    if (nrow(updated_plan) > 0) {
      df$exercise[idx]     <- updated_plan$exercise[1]
      df$reps_per_set[idx] <- updated_plan$reps_per_set[1]
      df$num_sets[idx]     <- updated_plan$num_sets[1]
    } else {
      df$exercise[idx]     <- NA_character_
      df$reps_per_set[idx] <- NA_real_
      df$num_sets[idx]     <- NA_integer_
    }

    tasks(df)
    invisible(NULL)
  }

  registered_workout_inputs <- reactiveVal(character())

  observe({
    df <- tasks()
    workout_rows <- list()
    ids <- df$id[df$annotation == "Workout"]
    for (task_id in ids) {
      plan_df <- parse_workout_plan(df$workout_plan[df$id == task_id])
      plan_df <- ensure_plan_with_blank_row(plan_df)
      workout_rows[[as.character(task_id)]] <- seq_len(nrow(plan_df))
    }

    to_register <- character()
    if (length(workout_rows) > 0) {
      for (task_id in names(workout_rows)) {
        rows <- workout_rows[[task_id]]
        for (r in rows) {
          to_register <- c(to_register, paste(task_id, r, sep = "_"))
        }
      }
    }

    new_keys <- setdiff(to_register, registered_workout_inputs())
    if (length(new_keys) == 0) return()

    for (key in new_keys) {
      parts <- strsplit(key, "_")[[1]]
      id_local <- as.integer(parts[1])
      row_local <- as.integer(parts[2])

      local({
        id_l <- id_local
        row_l <- row_local
        observeEvent(
          list(
            input[[paste0("exercise_", id_l, "_", row_l)]],
            input[[paste0("reps_", id_l, "_", row_l)]],
            input[[paste0("sets_", id_l, "_", row_l)]]
          ),
          {
            update_workout_details(id_l)
          },
          ignoreInit = TRUE,
          ignoreNULL = TRUE
        )
      })
    }

    registered_workout_inputs(c(registered_workout_inputs(), new_keys))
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
  observeEvent(input$ann_workout, {
    updateTextInput(session, "annotation", value = "Workout")
  })
  observeEvent(input$ann_shopping, {
    updateTextInput(session, "annotation", value = "Shopping list")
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
  
  expanded <- reactiveVal(integer())
  
  
  #──────────────────────────────────────────
  # Add new task
  #──────────────────────────────────────────
  observeEvent(input$add_task, {
    task_text <- trimws(input$task)
    req(task_text)

    is_workout <- identical(input$annotation, "Workout")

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

    workout_plan <- if (is_workout) {
      serialize_workout_plan(tibble(exercise = "", reps_per_set = NA_real_, num_sets = NA_integer_))
    } else {
      NA_character_
    }

    new_row <- tibble(
      id           = new_id,
      task         = task_text,
      annotation   = input$annotation,
      exercise     = if (is_workout) NA_character_ else NA_character_,
      reps_per_set = if (is_workout) NA_real_ else NA_real_,
      num_sets     = if (is_workout) NA_integer_ else NA_integer_,
      workout_plan = workout_plan,
      total_kcal   = NA_real_,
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

    marking_done <- !df$done[idx]
    is_workout <- identical(df$annotation[idx], "Workout")

    if (marking_done && is_workout) {
      plan_df <- parse_workout_plan(df$workout_plan[idx])

      # refresh stored plan with current inputs before validation
      update_workout_details(id)
      df <- tasks()
      idx <- which(df$id == id)
      plan_df <- parse_workout_plan(df$workout_plan[idx])

      has_valid_entry <- nrow(plan_df %>% filter(!is.na(exercise), exercise != "", !is.na(reps_per_set), reps_per_set > 0, !is.na(num_sets), num_sets > 0)) > 0

      if (!has_valid_entry) {
        showNotification(
          "Please add at least one exercise with reps and sets greater than zero before completing the workout.",
          type = "error"
        )
        return(NULL)
      }
    }

    df$done[idx] <- marking_done

    if (df$done[idx]) {
      df$completed_at[idx] <- Sys.time()
      if (is_workout) {
        plan_df <- parse_workout_plan(df$workout_plan[idx])
        df$total_kcal[idx] <- calc_workout_kcal(plan_df)
      }
    } else {
      df$completed_at[idx] <- as.POSIXct(NA)
      if (is_workout) {
        df$total_kcal[idx] <- NA_real_
      }
    }

    tasks(df)
  })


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

  observeEvent(input$delete_subtask, {
    st <- normalize_subtasks(subtasks())
    sid <- as.integer(input$delete_subtask)

    if (nrow(st) == 0 || is.na(sid)) return()

    if (sid %in% st$sub_id) {
      subtasks(st %>% filter(sub_id != sid))
    }
  }, ignoreInit = TRUE)


  #──────────────────────────────────────────
  # Export shopping list items to Notes
  #──────────────────────────────────────────
  observeEvent(input$export_shopping, {
    payload <- input$export_shopping
    if (is.null(payload$parent)) return()

    target_id <- as.integer(payload$parent)
    df <- normalize_tasks(tasks())
    st <- normalize_subtasks(subtasks())

    shopping_task <- df %>% filter(id == target_id, annotation == "Shopping list")
    if (nrow(shopping_task) == 0) {
      showNotification("Shopping list not found.", type = "error")
      return()
    }

    shopping_items <- st %>%
      filter(parent_id == target_id) %>%
      mutate(title = trimws(title)) %>%
      filter(title != "") %>%
      arrange(created_at, sub_id)

    if (nrow(shopping_items) == 0) {
      showNotification("No shopping list items to export.", type = "message")
      return()
    }

    list_name    <- shopping_task$task[1]
    export_lines <- c(list_name, shopping_items$title)
    export_path  <- file.path(script_dir, "shopping.txt")
    export_py    <- file.path(script_dir, "export_to_notes.py")

    tryCatch(
      writeLines(export_lines, export_path),
      error = function(e) {
        showNotification("Failed to write shopping list file.", type = "error")
        stop(e)
      }
    )

    cmd <- sprintf("python3 %s %s", shQuote(export_py), shQuote(export_path))
    status <- tryCatch(
      system(cmd),
      warning = function(w) w,
      error   = function(e) e
    )

    if (is.numeric(status) && status == 0) {
      showNotification(sprintf("Shopping list '%s' exported to Notes.", list_name), type = "message")
    } else {
      showNotification("Export command failed; see R console for details.", type = "error")
      message("Export command output: ", status)
    }
  })
  
  
  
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

  subtasks_completed_today <- reactive({
    subtasks() %>% filter(done, !is.na(completed_at)) %>%
      filter(as.Date(completed_at) == Sys.Date())
  })

  workout_tasks <- reactive({
    tasks() %>%
      filter(annotation == "Workout", done) %>%
      mutate(total_kcal = as.numeric(total_kcal)) %>%
      filter(!is.na(total_kcal))
  })
  
  
  #──────────────────────────────────────────
  # Render: UNDONE TASKS
  #──────────────────────────────────────────
  output$undone_tasks <- renderUI({
    df <- tasks_undone()
    st <- subtasks()
    dark_mode <- isTRUE(input$dark_mode)
    expanded_ids <- expanded()
    if (nrow(df) == 0) return("No undone tasks — well done!")
    task_rows <- lapply(seq_len(nrow(df)), function(i) {
      id <- df$id[i]
      st_for_task <- st %>% filter(parent_id == id)
      is_shopping <- identical(df$annotation[i], "Shopping list")
      is_workout <- identical(df$annotation[i], "Workout")
      item_label <- if (is_shopping) "item" else "subtask"
      subtask_count <- nrow(st_for_task)
      subtask_badge <- if (subtask_count > 0) {
        tags$span(
          style = "font-size:0.9em; opacity:0.75;",
          paste0(
            "(",
            subtask_count,
            " ",
            item_label,
            ifelse(subtask_count > 1, "s", ""),
            ")"
          )
        )
      } else NULL

      workout_inputs <- NULL
      if (is_workout) {
        plan_df <- parse_workout_plan(df$workout_plan[i])
        plan_df <- ensure_plan_with_blank_row(plan_df)

        workout_inputs <- div(
          style = "display:flex; flex-direction:column; gap:6px; font-size:0.9em;",
          lapply(seq_len(nrow(plan_df)), function(row_idx) {
            row_data <- plan_df[row_idx, ]
            div(
              style = "display:flex; gap:6px; flex-wrap:wrap; align-items:flex-end;",
              selectInput(
                paste0("exercise_", id, "_", row_idx),
                if (row_idx == 1) "Exercise" else NULL,
                choices = c("", "Pushups", "Situps", "Calf Raises", "Curls"),
                selected = ifelse(is.na(row_data$exercise), "", row_data$exercise),
                width = "140px"
              ),
              numericInput(
                paste0("reps_", id, "_", row_idx),
                if (row_idx == 1) "Reps per set" else NULL,
                value = ifelse(is.na(row_data$reps_per_set), 0, row_data$reps_per_set),
                min = 0,
                step = 1,
                width = "140px"
              ),
              numericInput(
                paste0("sets_", id, "_", row_idx),
                if (row_idx == 1) "Number of sets" else NULL,
                value = ifelse(is.na(row_data$num_sets), 0, row_data$num_sets),
                min = 0,
                step = 1,
                width = "140px"
              )
            )
          }),
          tags$div(style = "font-size:0.85em; opacity:0.75;", "Select an exercise to add another row automatically. Calories are calculated after completion.")
        )
      }

      sub_panel <- if (id %in% expanded_ids) {
        div(
          style = "margin-left:20px; margin-top:5px;",
          lapply(seq_len(nrow(st_for_task)), function(j) {
            sid <- st_for_task$sub_id[j]
            div(
              style = "display:flex; align-items:center; gap:8px; flex-wrap:wrap;",
              tags$span(
                style = "cursor:pointer; color:#cc0000;",
                onclick = sprintf("Shiny.setInputValue('delete_subtask', %d, {priority:'event'});", sid),
                "❌"
              ),
              tags$span(st_for_task$title[j])
            )
          }),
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

      export_row <- if (is_shopping) {
        tags$div(
          style = "margin-top:4px; display:flex; justify-content:center;",
          actionButton(
            paste0("export_shopping_", id),
            sprintf("Export Shopping list - %s", df$task[i]),
            style = "padding:2px 6px; font-size:0.85em;",
            onclick = sprintf(
              "Shiny.setInputValue('export_shopping', {parent:%d, nonce:Math.random()}, {priority:'event'});",
              id
            )
          )
        )
      } else NULL
      div(
        class = "task-card-wrapper",
        style = paste0("background-color:", annotation_color(df$annotation[i], dark_mode), ";"),
        tags$div(
          style = "display:flex; align-items:center; gap:8px; flex-wrap:wrap;",
          tags$span(style = "font-size:0.85em; opacity:0.8;", df$annotation[i]),
          tags$span(
            style = "cursor:pointer; color:#cc0000; font-size:16px;",
            onclick = sprintf("Shiny.setInputValue('delete_task', %d, {priority:'event'});", id),
            "❌"
          ),
          tags$span(
            class = "task-toggle",
            onclick = sprintf("Shiny.setInputValue('toggle_task', %d, {priority:'event'});", id),
            if (df$done[i]) "☑️" else "⬜"
          ),
          tags$span(style = "font-weight:bold;", df$task[i]),
          workout_inputs,
          subtask_badge,
          actionButton(
            paste0("expand_", id),
            if (id %in% expanded_ids) "▼" else "▶",
            style = "padding:1px 5px;",
            onclick = sprintf("Shiny.setInputValue('toggle_expand', %d, {priority:'event'});", id)
          )
        ),
        export_row,
        sub_panel
      )
    })
    do.call(tagList, task_rows)
  })
  
  
  
  
  #──────────────────────────────────────────
  # Render: TODAY CREATED
  #──────────────────────────────────────────
  output$today_tasks <- renderUI({
    df <- tasks_created_today()
    st <- subtasks()
    dark_mode <- isTRUE(input$dark_mode)
    expanded_ids <- expanded()
    if (nrow(df) == 0) return("No tasks created today.")
    task_rows <- lapply(seq_len(nrow(df)), function(i) {
      id <- df$id[i]
      st_for_task <- st %>% filter(parent_id == id)
      is_shopping <- identical(df$annotation[i], "Shopping list")
      is_workout <- identical(df$annotation[i], "Workout")
      subtask_count <- nrow(st_for_task)
      subtask_badge <- if (subtask_count > 0) {
        tags$span(
          style = "font-size:0.9em; opacity:0.75;",
          paste0(
            "(",
            subtask_count,
            " ",
            if (is_shopping) "item" else "subtask",
            ifelse(subtask_count > 1, "s", ""),
            ")"
          )
        )
      } else NULL
      if (is_workout) {
        plan_df <- parse_workout_plan(df$workout_plan[i])
        entries <- plan_df %>% filter(!is.na(exercise), exercise != "")
        workout_kcal <- df$total_kcal[i]

        kcal_note <- if (!is.na(workout_kcal)) {
          sprintf("(%.1f kcal)", round(workout_kcal, 1))
        } else {
          "(kcal shown after completion)"
        }

        if (nrow(entries) > 0) {
          workout_details <- tags$div(
            style = "font-size:0.9em; opacity:0.8; display:flex; gap:6px; flex-wrap:wrap; align-items:center;",
            tags$span(kcal_note),
            lapply(seq_len(nrow(entries)), function(r) {
              tags$span(
                sprintf("%s — %s reps x %s sets", entries$exercise[r], entries$reps_per_set[r], entries$num_sets[r])
              )
            })
          )
        } else {
          workout_details <- tags$span(style = "font-size:0.9em; opacity:0.8;", paste("Workout setup", kcal_note))
        }
      } else {
        workout_details <- NULL
      }
      sub_panel <- if (id %in% expanded_ids) {
        div(
          style = "margin-left:20px; margin-top:5px;",
          lapply(seq_len(nrow(st_for_task)), function(j) {
            sid <- st_for_task$sub_id[j]
            div(
              style = "display:flex; align-items:center; gap:8px; flex-wrap:wrap;",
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
              tags$span(st_for_task$title[j])
            )
          }),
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

      export_row <- if (is_shopping) {
        tags$div(
          style = "margin-top:4px; display:flex; justify-content:center;",
          actionButton(
            paste0("export_shopping_", id),
            sprintf("Export Shopping list - %s", df$task[i]),
            style = "padding:2px 6px; font-size:0.85em;",
            onclick = sprintf(
              "Shiny.setInputValue('export_shopping', {parent:%d, nonce:Math.random()}, {priority:'event'});",
              id
            )
          )
        )
      } else NULL
      div(
        class = "task-card-wrapper",
        style = paste0("background-color:", annotation_color(df$annotation[i], dark_mode), ";"),
        tags$div(
          style = "display:flex; align-items:center; gap:8px; flex-wrap:wrap;",
          tags$span(style = "font-size:0.85em; opacity:0.8;", df$annotation[i]),
          tags$span(
            style = "cursor:pointer; color:#cc0000; font-size:16px;",
            onclick = sprintf("Shiny.setInputValue('delete_task', %d, {priority:'event'});", id),
            "❌"
          ),
          tags$span(
            class = "task-toggle",
            onclick = sprintf("Shiny.setInputValue('toggle_task', %d, {priority:'event'});", id),
            if (df$done[i]) "☑️" else "⬜"
          ),
          tags$span(style = "font-weight:bold;", df$task[i]),
          workout_details,
          subtask_badge,
          actionButton(
            paste0("expand_", id),
            if (id %in% expanded_ids) "▼" else "▶",
            style = "padding:1px 5px;",
            onclick = sprintf("Shiny.setInputValue('toggle_expand', %d, {priority:'event'});", id)
          )
        ),
        export_row,
        sub_panel
      )
    })
    do.call(tagList, task_rows)
  })
  
  
  output$completed_today_tasks <- renderUI({
    df <- tasks_completed_today()
    st <- subtasks()
    completed_subs <- subtasks_completed_today()
    dark_mode <- isTRUE(input$dark_mode)
    expanded_ids <- expanded()
    task_rows <- lapply(seq_len(nrow(df)), function(i) {
      id <- df$id[i]
      st_for_task <- st %>% filter(parent_id == id)
      is_shopping <- identical(df$annotation[i], "Shopping list")
      is_workout <- identical(df$annotation[i], "Workout")
      subtask_count <- nrow(st_for_task)
      subtask_badge <- if (subtask_count > 0) {
        tags$span(
          style = "font-size:0.9em; opacity:0.75;",
          paste0(
            "(",
            subtask_count,
            " ",
            if (is_shopping) "item" else "subtask",
            ifelse(subtask_count > 1, "s", ""),
            ")"
          )
        )
      } else NULL
      if (is_workout) {
        plan_df <- parse_workout_plan(df$workout_plan[i])
        entries <- plan_df %>% filter(!is.na(exercise), exercise != "")
        workout_kcal <- df$total_kcal[i]

        kcal_note <- if (!is.na(workout_kcal)) {
          sprintf("(%.1f kcal)", round(workout_kcal, 1))
        } else {
          "(kcal shown after completion)"
        }

        if (nrow(entries) > 0) {
          workout_details <- tags$div(
            style = "font-size:0.9em; opacity:0.8; display:flex; gap:6px; flex-wrap:wrap; align-items:center;",
            tags$span(kcal_note),
            lapply(seq_len(nrow(entries)), function(r) {
              tags$span(
                sprintf("%s — %s reps x %s sets", entries$exercise[r], entries$reps_per_set[r], entries$num_sets[r])
              )
            })
          )
        } else {
          workout_details <- tags$span(style = "font-size:0.9em; opacity:0.8;", paste("Workout setup", kcal_note))
        }
      } else {
        workout_details <- NULL
      }
      sub_panel <- if (id %in% expanded_ids) {
        div(
          style = "margin-left:20px; margin-top:5px;",
          lapply(seq_len(nrow(st_for_task)), function(j) {
            sid <- st_for_task$sub_id[j]
            div(
              style = "display:flex; align-items:center; gap:8px; flex-wrap:wrap;",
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
              tags$span(st_for_task$title[j])
            )
          }),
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

      export_row <- if (is_shopping) {
        tags$div(
          style = "margin-top:4px; display:flex; justify-content:center;",
          actionButton(
            paste0("export_shopping_", id),
            sprintf("Export Shopping list - %s", df$task[i]),
            style = "padding:2px 6px; font-size:0.85em;",
            onclick = sprintf(
              "Shiny.setInputValue('export_shopping', {parent:%d, nonce:Math.random()}, {priority:'event'});",
              id
            )
          )
        )
      } else NULL
      div(
        class = "task-card-wrapper",
        style = paste0("background-color:", annotation_color(df$annotation[i], dark_mode), ";"),
        tags$div(
          style = "display:flex; align-items:center; gap:8px; flex-wrap:wrap;",
          tags$span(style = "opacity:0.7;", df$annotation[i]),
          if (is_shopping) {
            actionButton(
              paste0("export_shopping_", id),
              sprintf("Export Shopping list - %s", df$task[i]),
              style = "padding:2px 6px; font-size:0.85em;",
              onclick = sprintf(
                "Shiny.setInputValue('export_shopping', {parent:%d, nonce:Math.random()}, {priority:'event'});",
                id
              )
            )
          },
          tags$span(
            style = "cursor:pointer; color:#cc0000; font-size:16px;",
            onclick = sprintf("Shiny.setInputValue('delete_task', %d, {priority:'event'});", id),
            "❌"
          ),
          tags$span(
            class = "task-toggle",
            onclick = sprintf("Shiny.setInputValue('toggle_task', %d, {priority:'event'});", id),
            if (df$done[i]) "☑️" else "⬜"
          ),
          tags$span(style = "font-weight:bold;", df$task[i]),
          workout_details,
          subtask_badge,
          tags$span(style = "font-size:0.8em; opacity:0.7;", paste("Completed:", format(df$completed_at[i], "%H:%M"))),
          actionButton(
            paste0("expand_", id),
            if (id %in% expanded_ids) "▼" else "▶",
            style = "padding:1px 5px;",
            onclick = sprintf("Shiny.setInputValue('toggle_expand', %d, {priority:'event'});", id)
          )
        ),
        export_row,
        sub_panel
      )
    })
    subtask_rows <- if (nrow(completed_subs) > 0) {
      lapply(seq_len(nrow(completed_subs)), function(j) {
        div(
          class = "task-card-wrapper",
          style = "background-color:#f5f5f5;",
          tags$div(
          style = "display:flex; align-items:center; gap:8px; flex-wrap:wrap;",
            tags$span("Subtask:"),
            tags$span(style = "font-weight:bold;", completed_subs$title[j]),
            tags$span(style = "font-size:0.8em; opacity:0.7;", paste("Completed:", format(completed_subs$completed_at[j], "%H:%M"))),
            tags$span(
              style = "cursor:pointer; color:#cc0000;",
              onclick = sprintf("Shiny.setInputValue('delete_subtask', %d, {priority:'event'});", completed_subs$sub_id[j]),
              "❌"
            )
          )
        )
      })
    } else {
      list()
    }

    if (length(task_rows) == 0 && length(subtask_rows) == 0) {
      return("No tasks completed today yet.")
    }

    do.call(tagList, c(task_rows, subtask_rows))
  })

  output$workout_kcal_total <- renderText({
    df <- workout_tasks()
    if (nrow(df) == 0) {
      return("No workout entries yet.")
    }

    total <- sum(df$total_kcal, na.rm = TRUE)
    paste("Total planned kcal from workouts:", round(total, 1))
  })

  output$workout_kcal_plot <- renderPlot({
    df <- workout_tasks()
    if (nrow(df) == 0) return(NULL)

    summary <- df %>%
      mutate(exercise = ifelse(is.na(exercise) | exercise == "", "Exercise", exercise)) %>%
      group_by(exercise) %>%
      summarise(total_kcal = sum(total_kcal, na.rm = TRUE), .groups = "drop")

    dark_mode <- isTRUE(input$dark_mode)
    plot_bg   <- if (dark_mode) "#121212" else "#ffffff"
    panel_bg  <- if (dark_mode) "#121212" else "#f7f7f7"
    grid_col  <- if (dark_mode) "#2a2a2a" else "#dcdcdc"
    text_col  <- if (dark_mode) "#e4e4e4" else "#1f1f1f"

    ggplot(summary, aes(x = exercise, y = total_kcal)) +
      geom_col(fill = "#f4a261") +
      labs(x = "Exercise", y = "Planned kcal", title = "Workout Energy Expenditure") +
      theme_minimal(base_size = 16) +
      theme(
        plot.background = element_rect(fill = plot_bg, color = NA),
        panel.background = element_rect(fill = panel_bg, color = NA),
        panel.grid.major = element_line(color = grid_col),
        panel.grid.minor = element_line(color = grid_col),
        axis.text = element_text(color = text_col),
        axis.title = element_text(color = text_col),
        plot.title = element_text(color = text_col)
      )
  })
  
  
  
  #──────────────────────────────────────────
  # Today's counters
  #──────────────────────────────────────────
  output$tasks_added_today <- renderText({
    paste("Tasks added today:", nrow(tasks_created_today()))
  })
  
  output$tasks_done_today <- renderText({
    total_done <- nrow(tasks_completed_today()) + nrow(subtasks_completed_today())
    paste("Tasks done today (including subtasks):", total_done)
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
    
    bind_rows(logs)
  })
  
  
  
  #──────────────────────────────────────────
  # Plot: last 14 days added + last 7 days done
  #──────────────────────────────────────────
  output$task_history_plot <- renderPlot({
    df <- all_logs()
    if (is.null(df)) return(NULL)

    dark_mode <- isTRUE(input$dark_mode)

    today <- Sys.Date()
    last14 <- seq(today - 13, today, by = "day")

    # Tasks added last 14 days
    added <- df %>%
      mutate(date = as.Date(created_at)) %>%
      filter(date %in% last14) %>%
      count(date) %>%
      right_join(data.frame(date = last14), by = "date") %>%
      mutate(n = ifelse(is.na(n), 0, n),
             type = "added")
    
    # Tasks done last 7 days
    done_tasks <- df %>%
      mutate(date = as.Date(completed_at)) %>%
      filter(!is.na(date), date %in% last14) %>%
      count(date)

    done_subtasks <- subtasks() %>%
      mutate(date = as.Date(completed_at)) %>%
      filter(!is.na(date), date %in% last14) %>%
      count(date)

    done <- bind_rows(done_tasks, done_subtasks) %>%
      group_by(date) %>%
      summarise(n = sum(n), .groups = "drop") %>%
      right_join(data.frame(date = last14), by = "date") %>%
      mutate(n = ifelse(is.na(n), 0, n),
             type = "done")
    
    # Combine into one df for ggplot
    history <- bind_rows(added, done)

    plot_bg     <- if (dark_mode) "#121212" else "#ffffff"
    panel_bg    <- if (dark_mode) "#121212" else "#f7f7f7"
    grid_major  <- if (dark_mode) "#2a2a2a" else "#dcdcdc"
    grid_minor  <- if (dark_mode) "#242424" else "#ededed"
    text_color  <- if (dark_mode) "#e4e4e4" else "#1f1f1f"

    # deciding of step size for y axis
    
    max_y <- max(history$n, na.rm = TRUE)
    step <- if (max_y <= 20) 2 else 5
    
    
    # Plot with ggplot
    ggplot(history, aes(x = date, y = n, color = type, fill = type)) +
      # Transparent fills under each line
      geom_area(alpha = 0.20, position = "identity") +
      # Lines and points on top
      geom_line(size = 1) +
      geom_point(size = 2) +
      # Colors
      scale_color_manual(
        values = c("added" = "#b3b3b3", "done" = "#32CD32"),
        labels = c("Tasks Added", "Tasks Done")
      ) +
      scale_fill_manual(
        values = c("added" = "#b3b3b3", "done" = "#32CD32")
      ) +
      guides(
        fill = "none"      # <-- Hide fill legend
      ) +
      # Labels
      labs(
        x = "Date",
        y = "Number of Tasks",
        title = "Task Activity (Last Two Weeks)",
        color = "",
        fill = ""
      ) +
      # Axis formatting
      scale_x_date(date_breaks = "2 days", date_labels = "%d %b") +
      scale_y_continuous(breaks = seq(0, max_y + step, by = step)) + 
      # Theme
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
        legend.background = element_rect(fill = panel_bg, color = NA)
      )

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
  })
  
}


shinyApp(ui, server)
