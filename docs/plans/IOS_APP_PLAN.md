# iOS App Plan

This document captures a practical plan for extending Task Tracker into an iOS app later.
It is intentionally product- and architecture-focused so we can revisit it when we are ready
without rethinking the whole migration from scratch.

## Goal

Build an iPhone-first version of Task Tracker that preserves the strengths of the current app:

- fast task capture
- subtasks and shortlist workflow
- workout logging
- lightweight analytics
- simple personal-use feel

At the same time, the mobile version should avoid inheriting desktop assumptions that do not fit iOS:

- local Flask server
- browser-based HTMX UI
- CSV-first persistence as the main runtime storage model
- shell-script-based integrations

## Current State

Today the app is:

- a local Flask + HTMX application
- launched through Python scripts / app bundle wrappers
- backed by CSV files for persistence
- structured around server-rendered partial updates
- designed primarily for a desktop browser window

This means the core product ideas are already validated, but the implementation is not directly portable to iOS.

## Main Hurdles

### 1. UI Architecture

The current UI is server-rendered HTML with HTMX interactions. An iOS app would need:

- a native SwiftUI interface, or
- a mobile web wrapper, which would be much less compelling

The main work is not just visual redesign. We would need to rethink:

- navigation
- task detail flows
- shortlist interactions
- add/edit patterns
- analytics presentation on a small screen

### 2. Data Storage

CSV files are fine for a lightweight desktop app, but they are not a strong foundation for a native iOS app.

For iOS, we would likely want:

- SwiftData
- Core Data
- or SQLite via a small repository layer

Even if desktop keeps CSV for a while, iOS should not.

### 3. Sync Strategy

This is the biggest architectural decision.

We need to decide whether the iOS app should be:

- local-only on the phone
- synced with the desktop app via iCloud
- synced through a custom backend/API

Each option changes the architecture significantly.

### 4. Shared Business Logic

The current task/workout rules are in Python and coupled to pandas + CSV handling.

For iOS we would either:

- rewrite the business logic in Swift, or
- move logic behind a shared backend/API

Trying to reuse the current Python models directly inside an iOS app would create a lot of friction.

### 5. Desktop-to-Mobile Data Migration

If we want existing users or existing data to carry over, we need a migration path from current CSV logs to the new storage layer.

That includes:

- tasks
- subtasks
- shortlist state
- workouts
- historical analytics data

### 6. Integrations

Current integrations like Bring are script-oriented and desktop-local.

For iOS, each integration must be reevaluated:

- keep and rebuild natively
- replace with something simpler
- or drop from V1

## Recommended Product Scope for V1

To keep the first iOS version realistic, V1 should focus on the most valuable daily flows:

- task list
- subtasks
- shortlist
- basic workout logging
- lightweight analytics

Defer for later:

- Bring integration
- advanced analytics polish
- desktop feature parity in every detail
- any niche admin/debug tooling

## Recommended Migration Strategy

Do not rewrite everything at once.

Instead, use a phased approach.

## Phase 1: Architecture Prep in the Existing Project

Goal: prepare the current codebase so iOS work does not require untangling everything later.

### Deliverables

- Identify and isolate business rules from Flask route logic.
- Define a cleaner app-core model for:
  - tasks
  - subtasks
  - shortlist behavior
  - workouts
- Introduce a repository abstraction between app logic and persistence.
- Reduce direct dependence on CSV operations inside feature logic.

### Why This Matters

This phase gives us a clearer contract for what the app actually does, separate from how the current desktop UI renders it.

### Success Criteria

- Most task/workout logic can be described independently of Flask/HTMX.
- Storage can be swapped without rewriting every route.
- We can describe app behavior as domain rules rather than template responses.

## Phase 2: Choose the Long-Term Data + Sync Model

Goal: make the key architecture choice before building the mobile app.

### Option A: Local-Only iOS App

Pros:

- cheapest
- simplest
- fastest to build

Cons:

- no sync with desktop
- duplicated data across devices

Best if:

- this is mainly a personal companion app
- sync is not important yet

### Option B: iCloud-Based Sync

Pros:

- Apple-native
- no custom backend to host
- good fit for personal use

Cons:

- Apple ecosystem lock-in
- more complexity than local-only
- desktop Flask app still needs a strategy to interoperate

Best if:

- you want personal multi-device sync without running a backend

### Option C: Custom Backend / API

Pros:

- best long-term flexibility
- easier cross-platform future
- cleanest shared source of truth

Cons:

- highest complexity
- recurring hosting cost
- authentication and sync become real product features

Best if:

- you want real cross-device sync and possible future non-Apple clients

### Recommendation

For a first serious mobile version, the best tradeoff is:

- build the iOS app natively
- keep V1 local-first
- evaluate iCloud sync after the local experience feels right

This minimizes cost and avoids premature backend work.

## Phase 3: Design the iOS UX

Goal: define a mobile-native experience rather than shrinking the desktop UI.

### Core Screens

- Today / Home
- Tasks
- Task Detail
- Shortlist
- Workouts
- Analytics
- Settings

### UX Priorities

- very fast add flow
- one-tap completion
- shortlist should be more prominent on mobile than on desktop
- smooth navigation between parent tasks and subtasks
- compact but readable analytics

### Important Design Decisions

- tab-based navigation vs. single home dashboard
- whether shortlist lives as its own tab or a top section on the home screen
- how much history to expose on mobile
- whether completed shortlist items disappear immediately, as they do now

## Phase 4: Build an iOS MVP

Goal: ship a first native iPhone app with the highest-value features only.

### Suggested V1 Feature Set

- create/edit/delete tasks
- create/edit/delete subtasks
- shortlist add/remove/toggle flows
- workout logging
- basic charts or summary stats
- local persistence

### Explicitly Out of Scope for V1

- Bring integration
- desktop sync
- push notifications beyond the simplest reminders
- iPad-specific layouts
- polished widget ecosystem

### Success Criteria

- daily use is practical on the phone
- task + shortlist flows feel faster, not slower, than desktop
- no dependence on the desktop app being open

## Phase 5: Migration and Interoperability

Goal: avoid trapping existing data in the current desktop format.

### Migration Work

- define CSV import into the iOS/local mobile store
- preserve parent/subtask relationships
- preserve shortlist state
- preserve workout history
- decide how much old history to bring over

### Recommendation

Do not try to migrate every historical CSV file on day one.

Prefer:

- import the latest active state first
- optionally add historical import later

## Phase 6: Sync and Ecosystem Features

Goal: expand after the mobile core is stable.

Possible later features:

- iCloud sync
- notifications/reminders
- widgets
- Siri Shortcuts
- Apple Watch ideas
- desktop/mobile shared backend

This phase should happen only after the local iPhone product feels solid.

## Technical Recommendation Summary

If we start this project, the most sensible path is:

1. Prepare the current codebase by separating business logic from Flask/UI.
2. Keep the desktop app working while reducing CSV coupling.
3. Build a native SwiftUI iPhone app.
4. Use local-first persistence for V1.
5. Add sync only after the local mobile app proves valuable.

## Cost Considerations

## Likely Direct Costs

### Apple Developer Program

- Around USD 99/year if we want TestFlight or App Store distribution.

### Backend Hosting

- USD 0 if local-only
- low monthly cost if using a simple hosted backend later
- higher if sync/auth becomes a real production system

### iCloud

- Usually no separate backend bill in the same way as a custom server
- but it increases Apple-specific implementation complexity

### Third-Party APIs

- possibly none for V1
- integrations may introduce future cost or maintenance burden

## Biggest Real Cost

The largest cost is development time, not infrastructure.

The moment we decide to build a polished native iOS app, the major investment becomes:

- redesign
- native implementation
- migration work
- testing
- ongoing maintenance of two platforms

## Open Questions to Revisit Before Starting

- Is this app for personal use only, or eventually public?
- Do we want desktop and iPhone to sync in V1?
- Is iPad support important?
- Should Bring exist on mobile at all?
- Do we want analytics parity, or just a simplified mobile summary?
- Is offline-first required? Recommended: yes.

## Recommended Next Step When We Revisit This

When we are ready to act on this plan, the first concrete task should be:

**Write a short architecture prep spec for extracting domain logic from Flask routes and CSV persistence.**

That is the best first move because it helps both:

- future iOS work
- the current desktop app

