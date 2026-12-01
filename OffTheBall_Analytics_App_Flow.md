# App Flow Document: OffTheBall Analytics

| | |
|---|---|
| **Author** | Samarth Sharma |
| **Status** | Draft |
| **Version** | 1.0 |
| **Last Updated** | September 2026 |
| **Related Docs** | OffTheBall Analytics — PRD v1.0, TRD v1.0, Backend Schema v1.0 |

---

## 1. Purpose

This document defines the navigation structure, screen inventory, and user flow logic for the React frontend — how a user moves through the app, what each screen shows, what triggers a state change, and how the three modules (value prediction, match prediction, scouting) connect through the unified dashboard described in the PRD (FR-D1–FR-D3).

## 2. Navigation Structure

```
┌──────────────────────────────────────────────────────────┐
│                      App Shell (Nav Bar)                  │
│   Home   |   Players   |   Matches   |   Scouting          │
└──────────────────────────────────────────────────────────┘
         │              │              │              │
         ▼              ▼              ▼              ▼
   ┌─────────┐   ┌─────────────┐  ┌──────────┐  ┌──────────────┐
   │  Home   │   │  Players    │  │ Matches  │  │  Scouting    │
   │ (/) │   │  List/Search │  │ List/    │  │  Explorer    │
   │         │   │  (/players) │  │ Predict  │  │ (/scouting)  │
   └─────────┘   └──────┬──────┘  │ (/matches)│ └──────┬───────┘
                        │         └────┬─────┘        │
                        ▼              ▼               ▼
                 ┌──────────────┐ ┌───────────────┐ ┌────────────────┐
                 │ Player Detail │ │ Match Detail /│ │ Cluster View   │
                 │ /players/:id  │ │ Prediction    │ │ /scouting/     │
                 │               │ │ /matches/:id  │ │ clusters/:id   │
                 └───────────────┘ └───────────────┘ └────────────────┘
```

The nav bar is persistent across all routes (single-page app shell). Every module is reachable independently from the top nav, and every screen can also cross-link into the others (e.g., a similar player on a Player Detail screen links to that player's own Player Detail screen).

## 3. Route Table

| Route | Screen | Primary API Calls |
|---|---|---|
| `/` | Home | none (static landing) |
| `/players` | Player List / Search | `GET /players?search=` |
| `/players/:id` | Player Detail | `GET /players/{id}`, `GET /predict/value?player_id=`, `GET /scout/similar?player_id=` |
| `/matches` | Match List / Fixture Picker | `GET /matches?season=` |
| `/matches/:id` | Match Detail / Prediction | `GET /matches/{id}`, `GET /predict/match?home=&away=` |
| `/matches/predict` | Ad-hoc Match Predictor (any two teams, not tied to a scheduled fixture) | `GET /predict/match?home=&away=` |
| `/scouting` | Scouting Explorer (cluster overview) | `GET /players?cluster_id=` (or equivalent) |
| `/scouting/clusters/:clusterId` | Cluster Detail (players in a style group) | `GET /players?cluster_id=` |
| `*` (unmatched) | 404 / Not Found | none |

## 4. Screen-by-Screen Flow

### 4.1 Home (`/`)
**Purpose:** Orient the user and route them into one of the three modules.

**Contains:**
- Short platform description
- Three entry cards: "Explore Players," "Predict a Match," "Find Similar Players"
- A small "Recently viewed" section (client-side state only, not persisted server-side)

**Navigation out:** Each card links to `/players`, `/matches/predict`, or `/scouting` respectively.

### 4.2 Player List / Search (`/players`)
**Purpose:** Entry point for FR-A1 and FR-C1 — searching a player.

**Contains:**
- Search input (debounced, queries `GET /players?search=`)
- Filter chips: position, team
- Result list as player cards (name, team, position, thumbnail stat)

**Interactions:**
- Typing in search → debounced API call → list updates
- Clicking a player card → navigates to `/players/:id`

### 4.3 Player Detail (`/players/:id`)
**Purpose:** The unified player view described in PRD FR-D2 — scouting profile, similar players, and predicted transfer value together.

**Load sequence:**
1. Fetch player profile + latest season stats (`GET /players/{id}`)
2. In parallel, fetch value prediction (`GET /predict/value`) and similar players (`GET /scout/similar`)
3. Render three sections progressively as each call resolves (skeleton loaders per section, not one global spinner)

**Contains:**
- Header: name, team, position, age
- Section A — Value: predicted value vs. actual value, delta, small bar chart
- Section B — Style/Cluster: cluster label, radar chart of key stats
- Section C — Similar Players: ranked list of similar players, each a clickable mini-card

**Interactions:**
- Clicking a similar player card → navigates to that player's own `/players/:id` (re-triggers the same load sequence)
- Clicking the cluster label → navigates to `/scouting/clusters/:clusterId`

### 4.4 Match List / Fixture Picker (`/matches`)
**Purpose:** Browse historical or scheduled fixtures.

**Contains:**
- Season selector
- List of fixtures (date, home team, away team, result if played)
- "Predict a custom match" button → `/matches/predict`

**Interactions:**
- Clicking a fixture → `/matches/:id`

### 4.5 Match Detail / Prediction (`/matches/:id`)
**Purpose:** The unified fixture view described in PRD FR-D3 — outcome prediction alongside both teams' key player stats.

**Load sequence:**
1. Fetch match record (`GET /matches/{id}`)
2. Fetch outcome prediction (`GET /predict/match`)
3. Fetch top players for both teams (reuses `/players?team_id=`)

**Contains:**
- Match header: teams, date, venue
- Prediction panel: win/draw/loss probability bars
- Actual result (if match has been played) shown alongside the prediction for comparison
- Two columns of key players (home/away), each linking to `/players/:id`

### 4.6 Ad-hoc Match Predictor (`/matches/predict`)
**Purpose:** Let a user pick any two teams (not tied to a real scheduled fixture) and get a prediction — the direct entry point for FR-B1.

**Contains:**
- Two team-select dropdowns (home/away)
- Home/away toggle
- "Predict" button → calls `GET /predict/match`, renders result inline (no navigation, result appears below the form)

### 4.7 Scouting Explorer (`/scouting`)
**Purpose:** Entry point for FR-C2 — browsing playing-style clusters.

**Contains:**
- Grid of cluster cards (label, short description, player count) — e.g., "Advanced Playmaker," "Ball-Winning Midfielder"
- Scatter plot visualization of all players positioned by their feature-reduced coordinates, colored by cluster

**Interactions:**
- Clicking a cluster card or a scatter plot point → navigates to `/scouting/clusters/:clusterId` (card) or `/players/:id` (individual point)

### 4.8 Cluster Detail (`/scouting/clusters/:clusterId`)
**Purpose:** List all players within a given style cluster.

**Contains:**
- Cluster label and description
- List of players in the cluster, each a clickable card

**Interactions:**
- Clicking a player → `/players/:id`

### 4.9 404 / Not Found
Shown for any unmatched route or a player/match ID that returns no result from the API. Includes a link back to Home.

## 5. Cross-Module Navigation Logic

This is the part that makes it one platform rather than three separate tools:

| From | Trigger | To |
|---|---|---|
| Player Detail | Click a similar player | Player Detail (different player) |
| Player Detail | Click cluster label | Cluster Detail |
| Match Detail | Click a player in either team's roster | Player Detail |
| Cluster Detail | Click a player | Player Detail |
| Scouting Explorer scatter plot | Click a data point | Player Detail |
| Home | Click any entry card | Corresponding module root |

No dead ends: every screen that surfaces a player or a cluster makes it clickable into the corresponding detail view.

## 6. State Management

- **Routing:** React Router — all routes above map directly to route definitions
- **Server state:** React Query (or SWR) for all API calls — handles caching, loading, and error states per screen without manual state plumbing
- **Client-only state:** search input value, filter selections, "recently viewed" list (kept in `localStorage`, not sent to the backend)
- **No global auth state** — consistent with the PRD's no-auth, public-data scope for v1

## 7. Loading & Error States

| State | Behavior |
|---|---|
| Initial load | Skeleton placeholders per section (not full-page spinners), so progressive rendering matches the parallel fetch pattern on Player Detail and Match Detail |
| API error | Inline error message within the affected section only — one failed call (e.g., similarity service down) should not block the rest of the page from rendering |
| Empty search results | "No players found" state with a suggestion to adjust filters |
| Invalid ID in URL | Redirect to 404 screen |

## 8. Responsive Behavior

- Nav bar collapses to a hamburger menu below tablet width
- Player Detail's three sections (Value / Cluster / Similar) stack vertically on mobile instead of the desktop's side-by-side layout
- Scatter plot on Scouting Explorer becomes a scrollable/zoomable canvas on smaller viewports rather than being redesigned as a list (visual exploration is the point of that screen)

## 9. Out of Scope for v1

- User accounts, saved players, or personalized watchlists (no auth in v1, per TRD)
- Deep-linking to a specific model run/version in the UI (model version is an internal detail, not user-facing)
- Real-time score updates on the Match Detail screen (data is batch-refreshed, not live, per PRD non-goals)
