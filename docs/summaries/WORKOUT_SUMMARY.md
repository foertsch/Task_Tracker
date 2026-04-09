# Workout Summary

## Purpose

The workout portion of Task Tracker is a small local-first subsystem for:

- logging workouts
- optionally generating per-set rows for home workouts
- marking workouts or sets complete
- showing today's and completed workouts
- rendering a workout-history calories chart

It follows the same broad architectural pattern as the rest of the app:

- CSV-backed persistence in the model layer
- Flask route handlers that convert model rows into template-friendly dicts
- HTMX partial swaps for UI updates
- chart rendering through a dedicated analytics route that returns PNG images

## High-Level Architecture

The workout feature is spread across four main areas:

1. Data schema and CSV persistence
2. Workout CRUD model logic
3. Workout UI routes and templates
4. Analytics chart generation

Main files:

- models/csv_store.py
- models/workouts.py
- routes/workouts.py
- routes/analytics.py
- templates/partials/workout_section.html
- templates/partials/workout_form_panel.html
- templates/partials/workout_chart_panel.html
- templates/partials/workout_lists_panel.html
- templates/partials/workout_card.html
- templates/partials/workout_sets.html
- static/js/app.js

## Current Refactor Status

The workout refactor is now in a solid V1 state.

What is better now:

- workout form logic lives in shared JS instead of inline template code
- workout updates are more local:
  - the form updates itself
  - the workout lists refresh directly
  - the chart refreshes out-of-band
- server-side validation now rejects malformed workout submissions clearly
- home-workout sets now drive parent completion in a predictable way
- the cumulative calorie chart is covered by focused pure-function tests
- calorie estimates now use one consistent compendium-style framework across workout types
- historical workout CSVs can be backfilled safely with `.bak` backups first

## Data Model

### Workout rows

Workouts are stored in the `workouts` CSV with the schema defined in csv_store.py:

- `workout_id`
- `workout_type`
- `notes`
- `exercise`
- `repetitions`
- `set_count`
- `duration_minutes`
- `distance_km`
- `calories`
- `done`
- `created_at`
- `completed_at`

Important interpretation:

- `Home workout` uses `exercise`, `repetitions`, and `set_count`
- `Basketball` uses `duration_minutes`
- `Gym workout`
  - `Pull ups` uses `exercise`, `repetitions`, and `set_count`
  - `Rowing` uses `distance_km`
- `calories` is stored at workout level, not derived dynamically during rendering

### Workout-set rows

Workout sets are stored separately in `workout_sets`:

- `set_id`
- `workout_id`
- `label`
- `done`
- `created_at`
- `completed_at`

These are only created automatically for `Home workout` entries.

## Model Layer

The central class is `WorkoutStore` in workouts.py.

### Loading and saving

`WorkoutStore` lazily loads:

- `workouts` from `load_latest(log_dir, "workouts", WORKOUT_COLUMNS)`
- `workout_sets` from `load_latest(log_dir, "workout_sets", WORKOUT_SET_COLUMNS)`

Persistence is done through `save_daily(...)`, which writes daily CSV snapshots.

### Calorie calculation

Calories are calculated by `calculate_calories(...)`.

Current rules:

- `Home workout`
  - uses a compendium-style MET estimate plus a per-rep time assumption
- `Basketball`
  - uses a compendium-style MET estimate with duration
- `Gym workout`
  - `Pull ups` use a compendium-style MET estimate plus a per-rep time assumption
  - `Rowing` uses a compendium-style MET estimate plus a distance-to-time pace assumption

Current assumptions are intentionally simple and consistent, not exact physiological measurements.

### Calorie assumptions

The current calorie model uses the standard MET conversion:

- `kcal/min = MET × 3.5 × body_weight_kg / 200`

The implementation currently assumes:

- body weight: `100 kg`
- Basketball: `7.5 MET`
- Rowing: `7.3 MET`
- Pull ups: `7.5 MET`
- Pushups: `7.5 MET`
- Situps: `7.5 MET`
- Squats: `5.0 MET`
- Calf raises: `3.0 MET`
- Biceps curl: `3.5 MET`

Rep-based assumptions:

- pushups: `3 sec/rep`
- situps: `3 sec/rep`
- pull ups: `3 sec/rep`
- squats: `4 sec/rep`
- calf raises: `2 sec/rep`
- biceps curl: `3 sec/rep`

Rowing assumption:

- `5 min/km`

This makes the estimates internally consistent across workout types, even though they remain approximations.

### Historical backfill

Historical workout logs can be recalculated with:

- recalculate_workout_calories.py

Backfill behavior:

- reads every `workouts_YYYY-MM-DD.csv`
- creates a `.bak` backup next to each file first
- recalculates `calories` using the current model
- writes the updated CSV back in place

### Add workout flow

`WorkoutStore.add_workout(...)` does the following:

1. Reads the existing workout DataFrame.
2. Applies duplicate prevention against the last row.
3. Allocates a new `workout_id`.
4. Computes calories.
5. Appends a new workout row.
6. If this is a `Home workout`, creates one `workout_set` row per set.
7. Saves both tables.

Important current behavior:

- the duplicate guard is intentionally narrow now
- it only blocks an immediate exact duplicate within roughly 2 seconds
- it compares:
  - `workout_type`
  - `exercise`
  - `repetitions`
  - `set_count`
  - `duration_minutes`
  - `distance_km`
  - `notes`

That was tightened because the earlier logic could wrongly block normal repeated home-workout logging.

### Completion and deletion

`toggle_workout(workout_id)`:

- flips `done`
- updates `completed_at`
- saves

`delete_workout(workout_id)`:

- deletes the workout row
- deletes all linked set rows
- saves

`toggle_workout_set(set_id)` and `delete_workout_set(set_id)` operate on individual set rows.

One detail:

- deleting a workout set decrements the parent workout's `set_count`
- toggling sets now updates the parent home workout state when all sets are done or when a completed set is reopened

So workout-set completion is now partially coupled to workout completion for set-based workouts.

### Filtered views

The model exposes:

- `get_today()`
- `get_completed_today()`
- `get_sets_for(workout_id)`

These are used directly by the workout routes to populate the UI.

Important implication:

- the workout UI is day-scoped
- unlike the chart, which reads all logs across time, the visible workout cards only show today's active/completed workouts

## Route Layer

Workout routes live in workouts.py.

### Route responsibilities

`/workouts/section`

- returns the whole workout section partial
- this is how the page initially loads the workout UI

`POST /workouts`

- parses form data
- validates the input combination
- re-renders only the workout form when the input is invalid
- on success:
  - updates the workout lists panel
  - refreshes the chart out-of-band
  - resets the form out-of-band

`POST /workouts/<id>/toggle`

- toggles one workout complete/incomplete
- updates the workout lists panel
- refreshes the chart out-of-band

`DELETE /workouts/<id>`

- deletes one workout
- updates the workout lists panel
- refreshes the chart out-of-band

`POST /workout-sets/<id>/toggle`

- toggles one set
- updates the workout lists panel
- refreshes the chart out-of-band

`DELETE /workout-sets/<id>`

- deletes one set
- updates the workout lists panel
- refreshes the chart out-of-band

`GET /workouts/<id>/sets`

- expands or collapses workout sets
- writes the expanded ids into an `expanded_workouts` cookie
- only returns the set panel HTML, not the whole workout section

### UI data shaping

The helper `_workout_dicts(...)` converts DataFrame rows into dictionaries for Jinja templates.

It normalizes:

- ints
- nullable fields
- the `expanded` state
- the attached set list when expanded

This is the workout-side equivalent of `_task_dicts(...)` in the task routes.

## Template Layer

### Main section

workout_section.html renders three columns:

1. input form
2. workout history chart preview
3. today's workouts + completed workouts

workout_form_panel.html owns the input UI.

workout_chart_panel.html owns the chart UI.

workout_lists_panel.html owns the visible workout lists.

The workout form switches between:

- `Home workout` fields
- duration-based fields for `Basketball` and `Gym workout`

That behavior now lives in app.js and is reinitialized on:

- `DOMContentLoaded`
- `htmx:afterSwap`
- `htmx:afterSettle`

### Workout cards

workout_card.html renders one workout entry.

It shows:

- workout type
- exercise for home workouts
- toggle button
- set expansion button when `set_count > 0`
- delete button
- detail text:
  - `repetitions x sets` for home workouts
  - `duration` for duration-based workouts
  - `calories`
  - notes

Important HTMX behavior:

- card actions target `#workout-section`
- so most workout interactions replace the whole workout section, not just one card

### Workout sets

workout_sets.html renders the set list for one expanded home workout.

Each row has:

- delete set
- toggle set
- label

Set actions also target `#workout-section`, so they refresh the whole workout area after interaction.

## Analytics Layer

Workout chart generation lives in analytics.py under:

- `GET /analytics/workout-history`

### Data loading

The chart does not read only today's workout file. It uses `_load_all_logs(...)` to load all workout CSV snapshots that match:

- `workouts_YYYY-MM-DD.csv`

It then normalizes and concatenates them.

### Cumulative calories logic

The current chart is built from `_build_cumulative_workout_series(...)`.

That helper:

1. deduplicates workout rows by `workout_id`, keeping the latest copy
2. filters workouts to the visible date range
3. sorts workouts chronologically
4. computes for each workout:
   - `calories`
   - `cumulative_before`
   - `cumulative_after`
5. computes `cumulative_by_day`, which is the end-of-day cumulative total for each day in the range

This is important because the intended plot is not:

- daily calories
- or per-workout calories on an absolute zero baseline

It is:

- cumulative calories over time
- with each workout shown as a bar segment whose top reaches the cumulative total at that moment

### How the chart is rendered now

The route:

- groups workout bars by day
- spreads multiple same-day workouts side-by-side
- draws each bar with:
  - `bottom = cumulative_before`
  - `height = calories`
- draws a cumulative line across the whole range
- marks each workout top with a scatter point

That means:

- each bar top corresponds to the cumulative calories at the point that workout was added
- multiple workouts on one day can increment the cumulative total in steps

### Chart refresh behavior

The workout chart is rendered as an image with a URL like:

- `/analytics/workout-history?range=2weeks&t=<version>`

The `t` parameter is a cache-buster. It was added because otherwise the browser could keep showing a stale image after workouts changed.

This matters because the workout section uses HTMX partial swaps, but the chart itself is still an image URL, so browser image caching can hide real backend updates unless the URL changes.

## End-to-End Add Flow

For a home workout, the full add path is:

1. User submits the workout form in workout_section.html.
2. HTMX `POST /workouts` targets `#workout-section`.
3. workouts.py parses:
   - `workout_type`
   - `exercise`
   - `reps`
   - `set_count`
   - `notes`
4. `WorkoutStore.add_workout(...)`:
   - stores the workout
   - computes calories
   - creates set rows
5. The route re-renders the entire workout section.
6. The new section includes:
   - updated Today's Workouts list
   - updated chart image URL
   - updated chart content on next image load

If this path "does not work" in the browser, the possible failure points are:

- form fields are not being submitted as expected
- duplicate prevention rejects the add
- HTMX swap does not replace `#workout-section`
- browser reuses an old chart image
- the user expects a card-level update but the section is refreshing more broadly than expected

## Current Strengths

- simple local-first persistence
- no backend complexity
- clear split between workout rows and workout sets
- route layer is straightforward and consistent
- cumulative chart logic now matches the intended behavior
- tests cover:
  - model behavior
  - route add/toggle/delete behavior
  - analytics cumulative helper behavior

## Current Weak Spots

### 1. The whole section refreshes often

Most workout interactions rerender `#workout-section` entirely.

Pros:

- simple to reason about
- low coordination overhead

Cons:

- feels heavier than necessary
- harder to preserve UI state cleanly
- more likely to create "it didn’t update the way I expected" impressions

### 2. Inline JavaScript owns important UI behavior

The most fragile inline workout behavior has been moved out of the template and into shared JS.

That makes it:

- easier to reinitialize after HTMX swaps
- easier to test and reason about
- less hidden inside template markup

### 3. Workout sets are not deeply integrated into completion logic

Current rule:

- if all remaining sets are done, the parent home workout is marked done
- if any set becomes undone again, the parent home workout is reopened
- toggling the parent workout still does not auto-complete all child sets

This keeps progress tracking lightweight, but the remaining design choice is whether parent toggling should eventually become read-only once sets exist.

### 4. Chart logic and visible workout lists have different scopes

The UI cards are "today only", but the chart is historical.

That is not wrong, but it can make debugging harder because:

- the chart may update from a workout that is not visible in the current cards
- or the cards may look right while the chart still appears stale due to image caching

### 5. No true frontend-state debugging layer

There is no richer client-side model or event instrumentation here.

So when something "feels broken", we usually need to inspect:

- HTMX target behavior
- the returned HTML
- the image URLs
- the saved CSV rows

## What We Recently Fixed

Recent workout fixes include:

- cumulative calorie chart now reflects cumulative totals correctly
- chart image URLs now use cache-busting tokens so updates show up after changes
- workout route tests now check that add/toggle/delete update the visible section
- workout duplicate prevention is now narrow enough for repeated home-workout logging
- workout form validation now rejects malformed submissions with visible errors
- workout chart controls now live in shared JS
- workout lists refresh locally instead of redrawing the full section

## Recommended Next Improvements

If we keep improving this section, the highest-value next steps are:

1. Decide whether the whole workout section should continue to rerender on every interaction.

Why:

- this is the main architectural reason the section can feel clunkier than the task side

2. Clarify the completion model between workouts and workout sets.

Options:

- keep them independent
- auto-complete workout when all sets are done
- auto-toggle all sets when workout is completed

3. Move the workout form JS into static/js/app.js and initialize it explicitly on load and after HTMX swaps.

Why:

- easier debugging
- less template-local behavior

4. Add a dedicated browser-level regression test for:

- switching to `Home workout`
- submitting it
- confirming the workout card appears
- confirming the chart image URL changes

This would help catch the class of issues that backend route tests cannot fully see.

## Refactor Plan

This is the recommended improvement plan for the workout section, ordered by impact first and then by risk.

### Phase 1: Stabilize the Current Workflow

Impact:

- high

Risk:

- low

Goal:

- make the existing workflow trustworthy before changing the structure more deeply

Concrete work:

1. Move the workout form mode-switching JavaScript out of the template and into static/js/app.js.

Why:

- reduces hidden template behavior
- makes form initialization easier after HTMX swaps
- gives one clear place to debug workout form behavior

2. Add explicit initialization for the workout form after:

- `DOMContentLoaded`
- `htmx:afterSwap`
- `htmx:afterSettle`

Why:

- the workout section is HTMX-rendered
- any UI logic that depends on DOM state needs re-initialization after section replacement

3. Add a small set of stronger route/browser-facing tests for:

- adding a home workout
- adding a duration-based workout
- toggling a workout complete
- deleting a workout
- expanding a home workout's sets

Why:

- this is the minimum confidence layer for future refactors

Success criteria:

- adding a home workout always updates the visible section
- workout-type field switching is deterministic after any HTMX refresh
- chart URLs change after workout mutations

### Phase 2: Make UI Updates More Local

Impact:

- high

Risk:

- medium

Goal:

- reduce the clunky feel caused by re-rendering the full workout section for almost every interaction

Concrete work:

1. Split the workout area into smaller refreshable regions:

- input form
- chart panel
- today's workouts list
- completed workouts list

2. Change workout add/toggle/delete flows so they return:

- targeted list updates
- and out-of-band chart refreshes only where needed

3. Keep set expansion local to the workout card instead of re-rendering the entire section after set actions where possible

Why:

- aligns the workout UX more closely with the task side
- reduces accidental UI churn
- makes the feature feel faster even without changing the model

Suggested order inside this phase:

1. isolate chart refresh
2. isolate today's/completed list refresh
3. isolate set-level actions

Success criteria:

- add workout no longer redraws the whole workout section unless necessary
- toggle/delete feel immediate
- expanded state is preserved more reliably

### Phase 3: Clarify Workout and Set Semantics

Impact:

- medium to high

Risk:

- medium

Goal:

- make workout completion behavior easier to understand

Current implemented behavior:

- workouts can still be completed independently of sets
- but set completion now synchronizes the parent home workout
- the remaining design choice is whether parent toggling should stay independent long-term

Decision options:

1. Keep workouts and sets independent

Pros:

- simplest logic

Cons:

- can feel inconsistent

2. Auto-complete the workout when all its sets are done

Pros:

- intuitive for home workouts

Cons:

- introduces hidden state transitions

3. When a workout is completed, complete all unfinished sets too

Pros:

- creates a stronger “parent owns child state” model

Cons:

- might be surprising if sets are used as partial progress tracking

Recommendation:

- choose one explicit model and document it in the UI and tests

Implemented option:

- auto-complete the workout when all sets are done
- but do not auto-complete all sets when the parent workout is toggled

Why:

- this preserves set-level progress tracking
- while still giving a clear finishing rule

Status:

- implemented
- covered by model and route tests

### Phase 4: Separate Analytics Computation from Rendering More Cleanly

Impact:

- medium

Risk:

- low

Goal:

- make chart behavior easier to reason about and easier to test

Concrete work:

1. Keep analytics helpers as pure functions

Examples:

- cumulative workout series builder
- date-range filtering helpers
- workout color mapping

2. Add more targeted analytics tests for:

- same-day multiple workouts
- zero-calorie workouts
- empty ranges
- large time windows

3. Consider extracting chart configuration constants out of the route function

Why:

- analytics logic is already the most computationally specific part of the workout section
- keeping it pure and explicit reduces “chart feels wrong” debugging time

Success criteria:

- chart math can be tested without rendering PNGs
- rendering route becomes mostly orchestration

### Phase 5: Improve the Input Model

Impact:

- medium

Risk:

- medium

Goal:

- make workout entry more explicit and less fragile

Concrete work:

1. Consider separating the input modes more clearly:

- `Home workout`
- `Timed workout`

2. Introduce explicit validation rules per workout type instead of relying on loosely optional fields

Examples:

- home workouts require:
  - exercise
  - repetitions
  - set count
- basketball and gym workouts require:
  - duration

3. Add server-side error feedback instead of silently accepting malformed combinations

Why:

- right now the section is permissive, which is simple
- but stronger validation would reduce confusion when fields are hidden or stale

Status:

- implemented for current workout types
- invalid workout combinations are rejected clearly
- home-workout adds and duration-workout adds have predictable required fields

### Phase 6: Optional Structural Cleanup

Impact:

- lower than earlier phases

Risk:

- medium to high

Goal:

- clean up the internal organization once the behavior is stable

Possible work:

1. Split route helpers into smaller rendering helpers
2. Move workout-specific inline styles into static/css/styles.css
3. Consider a tiny view-model helper module if the dict-shaping grows

Why:

- these changes improve maintainability
- but they are not the main source of current breakage

Recommendation:

- do this only after phases 1 to 4 are stable

## Suggested Execution Order

If we want the best impact-to-risk sequence, I would do it in this order:

1. Phase 1: stabilize the form and test the current workflow better
2. Phase 2: stop re-rendering the whole section for everything
3. Phase 3: decide workout/set completion semantics
4. Phase 4: keep analytics logic isolated and deeply tested
5. Phase 5: tighten validation and input rules
6. Phase 6: optional internal cleanup

## Recommended Immediate Next Task

The best next coding task now is:

- decide whether workout-level toggling should remain independent once a home workout has sets
- optionally preserve the selected chart range across every workout-panel refresh
- optionally split today's and completed workouts into separate OOB panels if even smaller updates feel worthwhile

Why this next:

- the structural refactor is already in place
- these are now polish and semantics choices, not core stability fixes

## Bottom Line

The workout section is not a separate mini-app; it is a relatively small HTMX + Flask subsystem with:

- one model store
- one route module
- three templates
- one analytics endpoint

It does not look like something that needs to be rebuilt from scratch right now.

The architecture is simple enough to improve incrementally, but it does have a few fragile spots:

- broad section rerenders
- inline form JS
- chart image caching
- loosely coupled workout/set semantics

Those are the places to focus if the section keeps feeling unreliable.
