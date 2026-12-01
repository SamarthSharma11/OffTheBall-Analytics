# Design Document: OffTheBall Analytics

| | |
|---|---|
| **Author** | Samarth Sharma |
| **Status** | Reflects current build (Bolt.new export) |
| **Version** | 1.1 |
| **Last Updated** | September 2026 |
| **Source** | `OffTheBall_Landing_dashboard-main` (React + TypeScript + Vite) |

---

## 1. Purpose

This document captures the design system and screen inventory **as actually implemented** in the current codebase — not a proposal, a record of what's built, so it stays the single reference as the project grows past the landing page and dashboard overview.

## 2. Tech Stack (as built)

| Layer | Technology |
|---|---|
| Framework | React 18 + TypeScript, single `App.tsx` |
| Build tool | Vite |
| Styling | Hand-written CSS (`index.css`), Tailwind installed but not yet used for utility classes |
| Icons | `lucide-react` |
| Data client | `@supabase/supabase-js` installed as a dependency, not yet wired to any live data — all content is currently static arrays in `App.tsx` |
| Imagery | Stock photography from Pexels (stadium, player, tactical board) |
| Routing | None yet — landing vs. dashboard is a local `useState<'landing' | 'dashboard'>` toggle in `App`, not URL-based |

This is worth flagging against the earlier App Flow doc: that doc specifies React Router with real routes (`/players/:id`, `/matches/:id`, etc.) and a separate FastAPI backend. The current build has neither yet — it's a static, single-view-state prototype of the landing page and dashboard shell.

## 3. Design Tokens (as implemented)

### 3.1 Color

| Token | Hex | Usage |
|---|---|---|
| Background (base) | `#101412` | Page/app background — deep near-black with a green cast |
| Text primary | `#f2f3ed` | Headings, primary copy |
| Text secondary | `#9ea79d` | Body copy, lede text |
| Text muted | `#758075` / `#899389` | Captions, small labels |
| Accent (primary) | `#a0f48f` | Brand dot, CTAs, links, active states, chart highlight — the single signature color |
| Accent tint (bg) | `#203725` | Icon backgrounds, badges |
| Border | `#273029` | Card borders, dividers, nav underline |
| Panel | `#161c17` | Card/panel background |
| Panel hover | `#1a221b` | Feature card hover state |
| Testimonial avatar colors | `#c3a485`, `#7a98a1`, `#827b66` | Per-author accent, non-semantic |

**Decision:** this acid-green/near-black "data terminal" system is now the official palette for the project. The earlier amber/pitch-green HTML mockups are retired and kept for reference only — no further screens should be built against that direction.

### 3.2 Typography

| Token | Font | Usage |
|---|---|---|
| Display | Space Grotesk (500/600/700) | H1/H2 headings, nav brand name, metric values |
| Body | DM Sans (400/500/600/700) | Root font, paragraph copy, buttons |
| Mono/Label | DM Mono (400/500) | Eyebrows, step numbers, timestamps, ticker-style labels |

Headings use tight negative letter-spacing (`-0.04em` to `-0.075em`) for a condensed, editorial feel, consistent across both the landing page and dashboard.

### 3.3 Shape & Spacing
- Border radius: mostly small (`4px`–`8px`) — sharper, more "terminal" than rounded-card SaaS defaults
- Max content width: `1224px`–`1320px`, centered
- Card padding: `24px`–`28px`

## 4. Page Inventory

### 4.1 Landing Page (`Landing` component)

| Section | Contents |
|---|---|
| Nav | Sticky, brand mark, 4 anchor links (Platform/Features/How it works/Voices), "Open dashboard" CTA. Background and padding change on scroll (`nav-scrolled` state) |
| Hero | Eyebrow label, headline ("See the game before it happens"), lede, primary CTA + text link, social-proof avatar row, hero photo (stadium at night) with two floating stat callouts and a caption strip |
| Signal strip | 3-column band: Value signals / Match forecasts / Player discovery — numbered, minimal |
| Features | 6-card grid (Value signals, Match forecasts, Player discovery, Model explainers, Data library, Live model runs), each with icon, title, description |
| Split section ("How it works") | Tactical-board photo on one side; numbered 3-step list (Connect the data → Run the models → Act on the edge) on the other, with a CTA |
| Stats bar | 4 stat callouts: players tracked, prediction accuracy, value signals/season, fixtures modelled |
| Voices (testimonials) | 3 testimonial cards with quote, author, role, colored initials avatar |
| CTA band | Closing headline + "Open dashboard" button |
| Footer | Brand mark, section links, tagline |

All sections use a shared `Reveal` wrapper (IntersectionObserver-based scroll-in animation) with staggered delays for grid items.

### 4.2 Dashboard (`Dashboard` component)

**Sidebar** (persistent, `Sidebar` component)
- Brand mark
- Workspace switcher ("OffTheBall HQ")
- Primary nav: Overview / Players / Matches / Scouting (Players shows a "24k" count badge)
- Tools: Data library, Model runs (with a "Live" pill)
- Footer: "Go deeper with Pro" upsell card, Settings, Help center, profile row (Samarth Sharma, Analyst)

**Overview screen** (`Overview` component) — the only fully built dashboard view
- Topbar: breadcrumb, greeting ("Good morning, Samarth"), notification bell, season selector
- Metric grid: 4 `MetricCard`s — Players tracked, Value signals, Prediction accuracy, Model confidence — each with a value and a "vs last season" delta
- Content grid:
  - Wide panel: "Player value movement" bar chart (predicted vs. market value by month) with axis labels, legend, and a hover-style tooltip callout
  - Insight panel: single spotlighted player card (photo, role, confidence score, current/projected value, upside %) — currently hardcoded to Jamal Musiala
- Bottom grid:
  - Fixtures panel: 3 upcoming fixtures with home/draw/away probability bars
  - Activity panel: 3 recent-activity rows (player search, model comparison, scouting cluster)

**Players / Matches / Scouting screens** — currently render `ModulePlaceholder`: an icon, title, one-line description, and an "Explore data" button. No actual functionality yet — these are the modules the PRD/TRD define but that aren't built out in this codebase yet.

## 5. Component Inventory

| Component | Role |
|---|---|
| `BrandMark` | Logo lockup (dot + wordmark), used in nav, sidebar, footer |
| `Reveal` / `useScrollReveal` | Scroll-triggered fade/slide-in wrapper used throughout the landing page |
| `Sidebar` | Dashboard left nav, workspace switcher, upsell card, profile row |
| `MetricCard` | Reusable KPI card (label, value, delta, icon, tone color) |
| `Overview` | Full dashboard home screen, composed of the panels above |
| `ModulePlaceholder` | Generic "not yet built" state for Players/Matches/Scouting |
| `Dashboard` | Shell combining `Sidebar` + active screen |
| `Landing` | Full marketing page |
| `App` | Top-level view switch between `Landing` and `Dashboard` |

## 6. Interaction Patterns

- **Scroll reveal:** every landing-page section/card fades and slides in once, on first intersection, via `IntersectionObserver` — not repeated on re-scroll
- **Nav scroll state:** background opacity and padding tighten once scrolled past 40px
- **Hover states:** buttons lift (`translateY(-2px)`) and gain a soft accent-colored glow; feature cards lift and lighten background on hover; images in the split section scale slightly on hover
- **View switching:** "Open dashboard" anywhere on the landing page flips local state to render `Dashboard` — this is a full remount, not a route change

## 7. Content Status

Everything currently on screen is **static placeholder data** written directly into `App.tsx` — fixture list, feature copy, testimonials, the 4 overview metrics, the chart's monthly values, the single spotlighted player, and the activity feed are all hardcoded arrays, not fetched from Supabase or any API. The `@supabase/supabase-js` dependency is present but unused. This lines up with where the TRD and Backend Schema docs left off — the frontend visual layer is ahead of the data/API layer.

## 8. Responsive Behavior (as implemented)

Responsive rules are present in the stylesheet for the mobile breakpoint (mobile menu toggle in both `Landing` nav and `Dashboard` topbar, `sidebar-open` state for a slide-in mobile sidebar), though the bulk of layout work has clearly been done for desktop widths first — grid columns for the hero, features, and dashboard panels don't yet have documented tablet-width fallbacks beyond the mobile breakpoint.

## 9. Gaps Against the Earlier Docs

For traceability against the PRD/TRD/App Flow/Backend Schema already written:

| Planned (PRD/TRD/App Flow) | Current build status |
|---|---|
| React Router with real routes | Not present — single in-memory view toggle |
| FastAPI backend serving `/predict/value`, `/predict/match`, `/scout/similar` | Not present in this repo — no backend code, no API calls |
| Supabase Postgres schema (players, matches, transfers, etc.) | Not present — dependency installed, no schema, no queries |
| Player search & Player Detail screen (value + cluster + similar players) | Not built — `Players` is a placeholder |
| Match list & Match Detail / predictor | Not built — `Matches` is a placeholder |
| Scouting explorer & cluster detail | Not built — `Scouting` is a placeholder |
| Real ML models (XGBoost, K-Means) | Not present — all figures are static/hardcoded |

## 10. Build Order

Gaps above aren't independent — this is the agreed sequence, ordered so each step unblocks the next without waiting on the one after it:

1. **Add React Router** — replace the `useState` toggle with real routes matching the App Flow doc (`/players`, `/players/:id`, `/matches`, `/matches/:id`, `/scouting`, etc.). Everything downstream assumes real URLs exist.
2. **Stand up the FastAPI service** — scaffold the repo structure and the three model modules from the TRD, with `/predict/value`, `/predict/match`, `/scout/similar` returning mock data initially. Unblocks frontend work without waiting on trained models.
3. **Provision Supabase and connect it** — create the schema from the Backend Schema doc, seed it with a Kaggle dataset subset, point the FastAPI service at it, then swap the Overview screen's hardcoded arrays for real queries.
4. **Build out the three placeholder modules** — turn Players, Matches, and Scouting from `ModulePlaceholder` into the actual screens defined in the App Flow doc, including cross-linking between them.
5. **Train and serve the real models** — replace the FastAPI stubs with actual XGBoost regressor/classifier and K-Means outputs per the TRD's ML Pipeline Design, with metrics logged to `model_runs`.
