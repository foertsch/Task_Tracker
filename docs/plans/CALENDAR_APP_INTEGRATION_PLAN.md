# Plan: Calendar.app Integration for Time Sensitive Tasks

## Goal

Extend Task Tracker so `Time Sensitive` tasks can optionally sync to the macOS Calendar app and trigger desktop reminders.

This should stay aligned with the existing character of the project:

- local-first
- lightweight
- personal-use friendly
- minimal infrastructure

## Why This Fits

The app already treats `Time Sensitive` tasks as a special workflow with:

- due dates
- recurrence
- shortlist behavior
- calendar-oriented presentation

Adding Calendar.app integration would make this workflow more useful by:

- surfacing reminders on the desktop
- allowing date + time precision
- reducing the chance of forgetting scheduled tasks

## Recommended Technical Direction

For this project, the best first approach is:

- macOS-only integration
- local Apple Calendar integration
- AppleScript invoked from Python

### Why AppleScript First

- lowest implementation cost in the current stack
- matches the app's existing local/macOS scripting approach
- avoids introducing a backend or native bridge too early
- good enough for personal-use reminders

### Alternatives Considered

#### Option A: AppleScript from Python

Pros:

- simplest path
- no extra hosted service
- integrates with built-in Calendar.app

Cons:

- macOS only
- AppleScript can be brittle if not isolated carefully

#### Option B: `.ics` export/import

Pros:

- simple to generate
- portable format

Cons:

- weak sync story
- harder to update/delete existing events reliably
- not great for tight integration

#### Option C: Native EventKit bridge

Pros:

- strongest Apple-native integration
- better long-term capabilities

Cons:

- much more complexity
- not a natural fit for the current Flask + Python app

## Scope Recommendation

Do not try to fully automate everything in V1.

Instead:

### V1

- add `due_time` to `Time Sensitive` tasks
- allow manual creation of a Calendar.app event from a task
- support a reminder at or before the scheduled time
- store enough metadata to reconnect the task with the created event later

### V2

- update existing events when the task changes
- remove or complete events when tasks are completed/deleted
- auto-create events for selected tasks

### Later

- richer reminder options
- multiple alerts
- better recurrence mapping
- optional calendar selection UI

## Product Questions to Decide One by One

These are the decisions we should answer explicitly before implementation goes too far.

### Question 1: Should all `Time Sensitive` tasks sync automatically, or only when needed?

Options:

- manual per task
- automatic for all `Time Sensitive` tasks with date + time
- automatic only when a task is marked with an extra toggle

Recommendation:

- start manual per task

Why:

- safer
- easier to test
- avoids accidental calendar spam

Decision:

- V1 should sync only by need

Interpretation:

- `Time Sensitive` tasks are the only tasks eligible for Calendar sync
- but they should not all be pushed automatically in V1
- the user should explicitly choose when a given task is sent to Calendar.app
- Calendar entries do not flow back into Task Tracker

### Question 2: Should date-only tasks be allowed into Calendar?

Options:

- no, only tasks with both date and time can be sent
- yes, create all-day events

Recommendation:

- yes, support both

Why:

- all-day events are useful
- preserves flexibility
- matches how people already use Calendar

Decision:

- date-only tasks should still be allowed into Calendar in V1
- if no time is provided, create a one-hour event starting at 9:00 AM

Why this is a good default:

- the reminder appears near the start of the day
- the event is visible on the calendar grid
- we avoid forcing users to enter a time for every task

### Question 3: What should the reminder default be?

Options:

- at event time
- 10 minutes before
- 30 minutes before
- configurable per task

Recommendation:

- default to 10 minutes before

Why:

- more useful than reminding exactly at the deadline
- still simple for V1

Decision:

- create two reminders by default:
  - 30 minutes before
  - 5 minutes before

Why:

- 30 minutes before gives enough time to react
- 5 minutes before provides a final prompt close to the event

### Question 4: What should happen when a task is completed?

Options:

- do nothing to the calendar event
- delete the event
- mark the event completed if possible

Recommendation:

- delete the linked future event

Why:

- simplest mental model
- avoids stale reminders after task completion

Decision:

- inside Task Tracker, the task should keep its normal completed behavior
- inside Calendar, the linked event should be renamed with a completion prefix such as `[Done]`

Why:

- Task Tracker remains the source of truth for task state
- Calendar keeps a visible record instead of silently removing the event
- this preserves context for the day while making completion obvious

### Question 5: What should happen when a task is deleted?

Options:

- leave the event alone
- delete the linked event

Recommendation:

- delete the linked event

Why:

- task deletion implies the reminder is no longer wanted

Decision:

- deleting a synced task should delete the linked Calendar event

### Question 6: How should recurring tasks behave with Calendar?

Options:

- create one-off events only for each concrete spawned task
- create recurring calendar events directly

Recommendation:

- create one-off events tied to concrete spawned tasks first

Why:

- matches current app logic
- simpler than mapping app recurrence rules to calendar recurrence rules
- avoids sync edge cases early

Decision:

- V1 should use one-off linked events for concrete spawned task instances
- V2 should be added to the future to-do list:
  - support native recurring Calendar series
  - support delete/edit prompts like:
    - this instance
    - this and future instances
    - all instances

### Question 7: Should the app target a specific calendar?

Options:

- use the default calendar
- create/use a dedicated `Task Tracker` calendar
- let the user choose in settings

Recommendation:

- prefer a dedicated `Task Tracker` calendar if available, otherwise create one

Why:

- keeps task reminders separate from personal events
- easier cleanup and debugging

Decision:

- V1 should fetch all available calendars from Calendar.app and let the user choose
- the choices should include a dedicated `Task Tracker` calendar
- if `Task Tracker` is selected and does not yet exist, the app should create it
- the recommended default should still be the dedicated `Task Tracker` calendar

### Question 8: What metadata do we need to store?

Minimum useful metadata:

- `due_time`
- `calendar_id`
- `calendar_name`
- `calendar_event_id`
- `calendar_sync_state`
- `calendar_last_error`
- `last_synced_at`

Recommendation:

- store this metadata in the task CSV for `Time Sensitive` tasks only

Decision:

- keep the following per-task metadata in the task CSV:
  - `due_time`
  - `calendar_id`
  - `calendar_name`
  - `calendar_event_id`
  - `calendar_sync_state`
  - `calendar_last_error`
  - `last_synced_at`

- also keep a separate append-only calendar integration log

### Calendar Integration Log

Recommendation:

- use a separate `jsonl` log file rather than trying to store a full sync history inside the task CSV

Why:

- keeps the task CSV readable
- preserves detailed history for debugging
- handles uneven action payloads better than CSV

Proposed log contents:

- timestamp
- task id
- task title
- action
- calendar id
- calendar name
- event id
- status
- error message when relevant
- payload summary such as start time, end time, and reminder offsets

Suggested file:

- `logs/calendar_sync_log.jsonl`

## Proposed Data Model Changes

### Task schema additions

Add to `tasks`:

- `due_time` as `"HH:MM"` or `""`
- `calendar_id` as string
- `calendar_name` as string
- `calendar_event_id` as string
- `calendar_sync_state` as string such as `"none"`, `"linked"`, `"error"`
- `calendar_last_error` as string
- `last_synced_at` as datetime

These fields should remain blank for non-time-sensitive tasks.

## Proposed UX Changes

### Add Task form

For `Time Sensitive` tasks:

- keep due date
- add time input
- optionally add reminder lead-time later, not in first version

### Task card

For `Time Sensitive` tasks:

- show time when present
- add a button like `Send to Calendar`
- later replace this with `Update Calendar` / `Linked`

### Optional later settings

- default reminder timing
- calendar target
- auto-sync toggle

## Proposed Implementation Phases

## Phase 1: Data + UI Prep

Deliverables:

- add `due_time` to schema
- update forms and cards to display date + time
- add tests for task creation and rendering

Success criteria:

- users can create time-sensitive tasks with date and optional time

## Phase 2: Calendar Service Layer

Deliverables:

- add a small Python service wrapper for Calendar.app integration
- isolate AppleScript in one place
- support create-event operation

Success criteria:

- app can create a calendar event from a task without route logic owning the AppleScript details

## Phase 3: Manual Sync Flow

Deliverables:

- add `Send to Calendar` route/button
- create event
- store linked event metadata
- show success/error state in UI

Success criteria:

- user can manually send a task to Calendar and receive a desktop reminder

## Phase 4: Sync Lifecycle

Deliverables:

- update linked event when task date/time changes
- remove linked event when task is completed or deleted

Success criteria:

- task and calendar stay meaningfully aligned

## Phase 5: Recurrence Strategy

Deliverables:

- decide whether to continue one-event-per-task-instance
- add tests around recurring task + event lifecycle

Success criteria:

- recurring task reminders are predictable and do not duplicate unexpectedly

## Future To-Do List

These ideas are intentionally not part of the first implementation slice, but are worth keeping on the roadmap.

- native recurring Calendar series support
- instance/future/all prompts for recurring events
- per-task reminder customization
- optional event deep links or event URL storage
- richer sync history UI inside Task Tracker
- calendar settings page with default calendar and reminder preferences
- additional sync metadata if needed later, such as:
  - `calendar_created_at`
  - `calendar_updated_at`
  - `calendar_event_url`
  - `calendar_series_id`
  - `calendar_reminder_offsets`

## Suggested First Implementation Slice

The best first coding slice is:

1. add `due_time`
2. update the `Time Sensitive` form and task cards
3. write a small `calendar_service.py`
4. support a manual `Send to Calendar` action for one task

This gets value quickly without committing us to the hardest sync decisions too early.

## Testing Plan

We should verify this feature in layers so the app stays stable while Calendar integration is added.

### Unit Tests

Focus:

- schema normalization for new calendar-related fields
- date-only tasks defaulting to a `9:00 AM` to `10:00 AM` event window
- reminder payload generation for:
  - 30 minutes before
  - 5 minutes before
- metadata updates on create/update/complete/delete
- append-only calendar log writing on success and error

### Service Tests

Focus:

- mock Calendar service behavior instead of talking to the real Calendar app
- `list_calendars`
- `create_calendar`
- `create_event`
- `update_event`
- rename event with `[Done]`
- `delete_event`
- failure handling when AppleScript or calendar access fails

### Route Tests

Focus:

- add/edit `due_time`
- manual `Send to Calendar` action
- calendar selection being passed through correctly
- linked metadata being stored correctly:
  - `calendar_id`
  - `calendar_name`
  - `calendar_event_id`
  - `calendar_sync_state`
- task completion renaming the linked event
- task deletion removing the linked event
- useful UI feedback on sync failure

### Model / Integration Tests

Focus:

- recurring task spawn still works when calendar metadata exists
- date-only `Time Sensitive` task sync behavior
- date + time sync behavior
- log file append behavior across multiple calendar actions

### Manual macOS Tests

Focus:

- fetch available calendars from Calendar.app
- select an existing calendar
- select or create the `Task Tracker` calendar
- create a synced date-only task
- create a synced date + time task
- verify reminders appear:
  - 30 minutes before
  - 5 minutes before
- complete a synced task and verify Calendar event is renamed with `[Done]`
- delete a synced task and verify the Calendar event is deleted

### Regression Tests

Run after each major implementation slice:

- full `pytest` suite
- existing shortlist behavior
- existing `Time Sensitive` calendar behavior
- regular task/subtask flows
- workout flows

## First Decision to Answer

Start with:

**Question 1: Should all `Time Sensitive` tasks sync automatically, or only when needed?**

My recommendation is:

**Only by need for V1.**
