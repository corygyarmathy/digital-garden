# Handoff: digital garden — home & note page redesign

Status: received 2026-09-06 from a Claude Design session, exported as `Digital garden design planning.zip`. The zip is gone; this document and [`garden-redesign/`](garden-redesign/) beside it are the record. It was carried over from an unpublished dotfiles branch, so the paths it gives under `modules/services/digital-garden/` are at the root of this repository now.

**Read [#11](https://github.com/corygyarmathy/digital-garden/issues/11) first.** It is the spec, and it overrides this document where the two disagree: some of what follows already ships, and some of it would revert a recorded decision.

The design references named below live in [`garden-redesign/`](garden-redesign/) and open directly in a browser. They load a _frozen_ copy of `assets/main.css`, vendored at the mirrored path `garden-redesign/modules/services/digital-garden/lib/hugo/assets/main.css` because all eight files reference the stylesheet by that relative path. It was byte-identical to the repo's on 2026-09-06 and is deliberately not kept in step with it: pointing the design files at the live stylesheet would make the "before" pages stop showing the before as soon as implementation starts. For implementation, the repo's copy is the authoritative one. The text below is the bundle's own `README.md`, unwrapped to this repo's markdown style and otherwise unchanged.

`garden.gyarmathy.co`, built by the Hugo module at `modules/services/digital-garden/` in `corygyarmathy/dotfiles` (branch `master`).

## Overview

A redesign of the garden's two content page types — the **home page** and the **note page** — settled over a design session. The 404 page is unchanged and out of scope.

Three things change:

1. **A shared three-column armature.** Both pages get the same grid: prose on the page's centre line, an optional 15rem margin column on the left, and the existing sidenote column on the right. The home page did not have a margin before; the note page had one but the prose was not centred on the page.
2. **The margin carries meaning.** On the home page it holds the garden's counts _and a new shelf tally_ — the shelf swatch is the same hue its notes take on the bonsai, which makes the tree's colour a legend rather than decoration. On the note page it becomes the note's identity card: shelf, maturity, thesis, dates, section map, backlinks.
3. **A settled type scale and two component changes.** Five type sizes, down from nine. Facts speak in mono. Maturity words become chips. Callout titles become labels.

## About the design files

The files in this bundle are **design references created as HTML**. They are not production code and should not be copied into the repo as-is.

They are, however, unusually close to the target: they load your real `assets/main.css` unmodified and reuse your real class names, custom properties and icon sprites. Every visual decision is therefore expressible as **(a) a diff to `assets/main.css` and (b) a diff to the Hugo templates** — no new CSS architecture, no new build step, no JavaScript framework.

Each design file carries its overrides in a single `<style>` block in the document head. **That block is the CSS diff.** It is written against `main.css`'s own custom properties (`--measure`, `--gutter`, `--topic`, `--muted`, `--border`, `--strong`, `--reading`, `--mono-font`) and is meant to be folded into `main.css` in the appropriate sections, not shipped as a second stylesheet.

Two notes on what is _not_ real in the bundle:

- The bonsai in `Garden - Home v2.dc.html` is a **hand-written stand-in**. `bonsai.py` generates the real one from the live vault. The stand-in reproduces the markup contract exactly (`.bonsai-plate` > `pre.bonsai[style="--cols"]` + `.bonsai-caption` + `.bonsai-notes[hidden]`, cells classed `leaf hue-N` / `pot` / `soil` / `sh-lit` / `sh-shade`, keyed by `data-note`), so the styling is judgeable, but the geometry is not the real tree's. **Do not port the ASCII art.** `bonsai.py` needs no changes.
- The design files are React-backed single-file prototypes; the class names, markup structure and CSS are the deliverable, the surrounding machinery is not.

## Fidelity

**High-fidelity.** Colours, type sizes, spacing and interaction behaviour are final and taken from your existing stylesheet's vocabulary. Recreate faithfully.

Two things are deliberately _not_ specified, because they are the repo's own decisions: how the shelf tally is computed in Hugo, and where the new JS lives in `baseof.html`. Both are flagged below.

---

## Screens

### 1. Home page

**File:** `Garden - Home v2.dc.html` **Implements:** `layouts/home.html`, plus a new margin partial **Purpose:** the garden's front door — states what the place is, shows the bonsai, and hands the reader an authored route into the notes.

#### Layout

```
┌─────────────────────── .masthead (max-width: --measure) ──────────────────┐
├──────────────── grid: 1fr | --measure | 1fr, gap --gutter ────────────────┤
│  aside.garden-margin  │  .garden-main                    │  (empty)       │
│  15rem, justify-self: │  bonsai plate                    │                │
│  end, padding-top     │  ↓ 2.5rem                        │                │
│  1.5rem               │  article: lede + 3 paragraphs    │                │
└─────────────────────── footer (max-width: --measure) ────────────────────┘
```

- Grid container: `max-width: calc(var(--measure) + 2 * (15rem + var(--gutter)))`, `margin-inline: auto`, `align-items: start`.
- **Both outer tracks are `minmax(0, 1fr)`.** This is the load-bearing detail: equal outer tracks keep the prose and the masthead on the same centre line, and the margin occupies the left track only when the viewport affords it. An auto-width or fixed left track pushes the prose off-centre.
- Below `80rem` the grid becomes `display: block` and the margin flows above the bonsai at full width (`width: auto`, `padding-top: 0`).

#### Changes from today's home page

| Today                                                             | New                                                                |
| ----------------------------------------------------------------- | ------------------------------------------------------------------ |
| `.colophon` line beneath the bonsai ("4 notes · 1 evergreen · …") | **Removed.** Its content moves into the margin as `In the garden`. |
| `<ul>` of three note links                                        | **Removed.** Replaced by authored prose with the links inline.     |
| —                                                                 | New margin block: `Shelves` — stacked bar + per-shelf tally.       |
| —                                                                 | New 1.2rem lede paragraph above the body copy.                     |

`_partials/colophon.html` is superseded. Its counts (total, evergreen, growing, seedlings) are exactly what the `In the garden` block needs, so the partial's counting logic should move into the new margin partial rather than be deleted.

#### Margin block 1 — "In the garden"

`<h2 class="label">In the garden</h2>` then a `<dl>` of four `.margin-row`s:

| Row | Left                                 | Right                         |
| --- | ------------------------------------ | ----------------------------- |
| 1   | `Notes` (colour `--text`)            | total, `--strong`, weight 600 |
| 2   | `mark-evergreen` glyph + `Evergreen` | count                         |
| 3   | `mark-sapling` glyph + `Growing`     | count                         |
| 4   | `mark-seedling` glyph + `Seedlings`  | count                         |

`.margin-row`: `display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; padding: 0.4rem 0; font-size: 0.9rem`. `.margin-row + .margin-row` gets `border-top: 1px solid var(--border)` — a separator _between_ rows, so there is no rule under the last one. `dt` is `--muted` and `display: flex; align-items: center; gap: 0.45rem`; `dd` is `--text` with `margin: 0`. All counts carry `.fact` (see Design tokens).

Glyphs are `<svg class="mark"><use href="#mark-…" /></svg>` — the existing `mark-icon.html` partial and `mark-icons.html` sprite, unchanged.

#### Margin block 2 — "Shelves" (new)

`<h2 class="label">Shelves</h2>`, then:

**A stacked bar.** `display: flex; height: 6px; border-radius: 3px; overflow: hidden; margin: 0 0 0.9rem`. One `<span>` per shelf, `width` = that shelf's share of all notes as a percentage, `background: var(--topic)` with the shelf's `hue-N` class on the span. Unshelved notes get a final span at `background: var(--muted)` and no hue class.

**A tally.** One `.margin-row` per shelf: `dt` is a 9px `.swatch` (`border-radius: 2px; background: var(--topic, var(--muted))`) plus the shelf's display name in `--text`; `dd` is the count in `--muted` with `.fact`. Unshelved last, `--muted` throughout, no hue class.

Then a closing note, separated by `border-top: 1px solid var(--border)` and `padding-top: 1rem`, at `font-size: 0.8rem; line-height: 1.5; color: var(--muted)`:

> Last tended `<time class="fact">2 Sep 2026</time>`. A shelf's colour is the
> colour its notes take on the tree.

That second sentence is doing real work — it is what tells a first-time reader the hues mean something. Keep it, or replace it with something that does the same job.

**⚠ Hugo work required.** A "shelf" is a note's topic, i.e. the vault folder it is filed in — the same value `_partials/topic-class.html` already turns into a `topic-*` and `hue-N` class pair. The design needs, per shelf: display name, note count, and that hue class; plus a count of unshelved (root) notes. The existing partial maps _one page_ to its classes; this needs an aggregate over the published set. Order shelves by count descending (largest hue mass first, matching the tree), unshelved always last. Display names in the design are "Slip box" and "Lighting" — i.e. `_Slip_Box` → `Slip box`, `_Reference/Lighting` → `Lighting`: leading underscore dropped, underscores to spaces, sentence case, and for a nested folder the leaf only. Confirm that rule against the real vault before committing to it.

#### Prose

A lede at `font-size: 1.2rem; line-height: 1.45; color: var(--strong); text-wrap: pretty; margin: 0 0 1.5rem`, then body paragraphs.

The **index is authored prose** — this is a deliberate reversal of the current generated `<ul>`, and the point of the whole home page change. Note links sit inside sentences, each carrying its existing `data-maturity`, `topic-*` and `hue-N` classes and its trailing `.mark` glyph, exactly as `_markup/render-link.html` already emits them. Nothing about the index's structure is generated; only each link's decoration is.

The copy in the design file is written against the render fixture and is a placeholder for Cory's own words. Its _shape_ is the spec: one paragraph per shelf naming what lives there and why, then a paragraph on the unshelved.

---

### 2. Note page

**File:** `Garden - Note v2.dc.html` **Implements:** `layouts/page.html`, `_partials/rail.html`, `_partials/dateline.html`, plus a progress element in `layouts/baseof.html` **Purpose:** read one note; know what it is, how mature it is, where you are in it, and what else cites it.

#### Layout

```
┌───────── .masthead (max-width: --measure), padding-bottom 0.75rem ────────┐
├───────── .progress — 2px hairline, max-width --measure ───────────────────┤
├──────────────── grid: 1fr | --measure | 1fr, gap --gutter ────────────────┤
│  aside.note-margin    │  article.note-main               │ aside.note-side│
│  grid-column 1        │  grid-column 2                   │  grid-column 3 │
│  grid-row 1, sticky   │  grid-row 1                      │  grid-row 1    │
│  top 1.5rem, 15rem    │                                  │  15rem         │
└───────────────────────────── footer ──────────────────────────────────────┘
```

**DOM order is `article`, then `aside.note-margin`, then `aside.note-side`** — and all three are placed explicitly with `grid-column` _and_ `grid-row: 1`.

This matters. `main.css` already argues (in the comment above the 80rem media query) that when the margin collapses it should fall _beneath_ the article, because facts a reader meets after the essay are facts about an essay they have read. Explicit grid placement is what lets the margin sit visually first on wide screens while staying second in the DOM — so the narrow layout gets the right order and the reading order is right for screen readers too. Do not reorder the DOM to suit the grid.

#### Below 80rem

- Grid → `display: block`.
- `.note-margin`: `width: auto; position: static; margin-top: 2rem`.
- Hidden: `.map-nav` (the **whole nav**, heading included — hiding only the `<ol>` leaves an orphaned "Sections" label) and `.note-margin .fact-block`.
- Still shown in the margin: the backlinks. This matches today's behaviour.
- Shown _only_ here: `.dateline.narrow-only`, beneath the `<h1>`.
- Still shown: the progress hairline. **This is the point of it** — it is the one thing a narrow screen loses today (a sense of how far through you are), recovered for two pixels of height.

#### The margin card

Order, top to bottom:

1. **`.fact-block`** — carries the note's `hue-N` class. `padding: 0 0 1.25rem; margin-bottom: 1.25rem; border-bottom: 1px solid var(--border)`. Contains:
    - Shelf name as `<p class="label">` in `color: var(--topic)`. Format: `Reference · Lighting` — the note's folder path, leading underscore dropped, separated by `·`.
    - **Maturity chip** — `<p class="chip topic-… hue-N">` containing the `.mark` glyph and the maturity word. See Design tokens for `.chip`.
    - **Thesis** — the frontmatter `thesis`, at **body size** (`1rem`), `line-height: 1.6; color: var(--text); text-wrap: pretty`. It already exists in frontmatter and today only surfaces in _other_ pages' backlink lists. It is a plain paragraph, not a standfirst — deliberately not enlarged.
    - **Dates and reading time** — three `.fact-row`s: Published, Updated, Reading. `dt`: `0.8rem`, `letter-spacing: 0.06em`, uppercase, `--muted`. `dd`: `0.85rem`, `.fact` (mono, tabular). Absent frontmatter dates should drop their row, as today.
2. **`nav.map-nav`** — `<h2 class="label">Sections</h2>` + `ol.map`. This is your existing `.section-map`, restyled and renamed. Behaviour is unchanged: `##` only, hidden below three headings.
3. **`nav.backlinks`** — `<h2 class="label">Linked from</h2>`, then a list. `padding-top: 1.25rem; border-top: 1px solid var(--border)`. Each item: link at `0.9rem`, then the target's thesis at `0.8rem; line-height: 1.45; color: var(--muted)`. Unchanged from today except for the heading's label styling.

The whole aside is `position: sticky; top: 1.5rem`.

#### The section map

Structurally as today. Restyle:

```css
.map {
    list-style: none;
    margin: 0 0 1.5rem;
    padding: 0;
}
.map a {
    display: block;
    padding: 0 0 0.55rem;
    text-decoration: none;
    color: var(--muted);
}
.map a.current {
    color: var(--reading);
    font-weight: 600;
}
.map-name {
    display: block;
    font-size: 0.8rem;
    line-height: 1.35;
}
.map-bar {
    display: block;
    width: calc(var(--w) / var(--widest) * 100%);
    min-width: 20px;
    height: 3px;
    margin-top: 0.3rem;
    background: var(--border);
}
.map-fill {
    display: block;
    width: calc(var(--fill, 0) * 100%);
    height: 100%;
    background: currentColor;
}
```

`--w` (this heading's length in characters) and `--widest` (the longest in the note) are already emitted by `rail.html`. `--fill` is written per-link by the existing reading-line script. `background: currentColor` on the fill is what makes the current section's bar take `--reading` while the rest stay `--muted`, with no second colour rule.

#### The progress hairline (new)

```html
<div class="progress hue-2">
    <span id="read-progress" style="width:0%"></span>
</div>
```

Sits between the masthead and `<main>`, carrying the note's `hue-N` class.

```css
.progress {
    max-width: var(--measure);
    margin: 0 auto 2rem;
    height: 2px;
    background: var(--border);
}
.progress span {
    display: block;
    height: 100%;
    background: var(--topic, var(--accent));
}
```

The masthead loses its bottom margin and takes `padding-bottom: 0.75rem` so the hairline sits close under it. On the home page and 404 the masthead keeps its current spacing — the hairline is a note-page element only.

**JS.** The width is `(readingLine − articleTop) / (articleEnd − articleTop)`, clamped to 0–1, where `readingLine` is **the same value the section map already computes** — including the end-of-page acceleration. Do not add a second scroll listener or a second notion of reading position: extend the existing function in `baseof.html` to write the bar's width alongside the `--fill` properties it already writes. `Garden - Note v2.dc.html`'s `wireSectionMap()` shows the combined function; port the two added lines, not the whole thing.

The bar must remain correct when the map is hidden (narrow screens) and when the note has too few headings for a map at all — so the width update belongs _before_ the `if (!sections.length) return` guard.

#### Dateline

Today it sits under every `<h1>`. Now it is the **narrow-screen fallback only**: `display: none` at `min-width: 80rem`, since the margin states all of it better.

Keep its existing shape (flex-wrap, `·` separators via `:not(:last-child)::after`, mark riding the text baseline). Two changes: `font-size: 0.875rem → 0.9rem`, and the date and reading-time spans take `.fact`.

---

## Interactions & behaviour

Nothing new. Every behaviour below already exists and is unchanged.

| Behaviour                                                                                               | Where | Note                                        |
| ------------------------------------------------------------------------------------------------------- | ----- | ------------------------------------------- |
| Bonsai hover → lights every cell of a note's pad, names it in the caption                               | home  | unchanged                                   |
| Bonsai growth animation on load (2600ms, 170ms freshness trail, skipped under `prefers-reduced-motion`) | home  | unchanged                                   |
| Reading line → current section + per-bar `--fill`                                                       | note  | **extended** to also write the progress bar |
| Sticky margin                                                                                           | note  | now `position: sticky` on the aside itself  |
| Theme toggle, search                                                                                    | all   | unchanged                                   |
| Conway's Game of Life                                                                                   | 404   | untouched                                   |

Hover states: links keep `main.css`'s existing treatment throughout. Neither `.chip` nor `.margin-row` is interactive — no hover state.

## State management

None. Static pages; the only client state is scroll position (transient) and the theme (already in `localStorage`).

---

## Design tokens

### Type scale — five sizes, down from nine

| Size      | Line height                  | Used for                                                                | Was              |
| --------- | ---------------------------- | ----------------------------------------------------------------------- | ---------------- |
| `1.75rem` | 1.25                         | `h1`                                                                    | 1.75 — unchanged |
| `1.2rem`  | 1.3 (headings) / 1.45 (lede) | `h2`, home lede                                                         | `h2` was 1.35    |
| `1rem`    | 1.6                          | body, **thesis**                                                        | unchanged        |
| `0.9rem`  | 1.5                          | margin rows, dateline, masthead links, backlink titles                  | was 0.875 / 0.95 |
| `0.8rem`  | 1.5                          | `.label`, section map, sidenotes, chips, backlink theses, closing notes | unchanged        |

`h3` moves `1.15rem → 1.05rem` to sit inside the scale.

The dropped sizes: `0.875` and `0.95` fold into `0.9`; the `0.9rem` callout title becomes a `0.8rem` label; `h2`'s `1.35` and the standfirst's `1.2` become one size. **Nothing gets bigger.** Hierarchy comes from weight, colour and the space above an element — `h2` at 1.2rem still reads as a heading because it is bolder, darker (`--strong`), and has ~3× the space above it that it has below (`margin-top: 2rem`, `margin-bottom: ~0.6rem`).

### Colours

**No new colours.** Every value is an existing custom property or an existing `light-dark()` pair from `main.css`: `--bg`, `--surface`, `--text`, `--strong`, `--muted`, `--border`, `--accent`, `--brand`, `--reading`, `--topic` (via `hue-N`), and the `--callout-accent` set. Kanagawa Lotus / Wave both verified.

### New utility classes

```css
/* Facts speak in mono: dates, counts, reading time, word counts. */
.fact {
    font-family: var(--mono-font);
    font-variant-numeric: tabular-nums;
}

/* The label that opens a margin block or a callout. */
.label {
    margin: 0 0 0.9rem; /* 0.75rem on the home page's blocks */
    font-size: 0.8rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--muted);
}

/* A maturity word, chipped. Hue-less = unshelved. */
.chip {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.2rem 0.55rem 0.2rem 0.45rem;
    border: 1px solid var(--border);
    border-radius: 3px;
    font-family: var(--mono-font);
    font-size: 0.8rem;
    color: var(--muted);
}
.chip[class*="hue-"] {
    border-color: color-mix(in srgb, var(--topic) 35%, transparent);
    background: color-mix(in srgb, var(--topic) 10%, transparent);
    color: var(--topic);
}
```

`.chip`'s 10% tint sits deliberately just above the callouts' 8%, because a chip is small and needs slightly more to register. The `[class*="hue-"]` selector is the same trick the stylesheet uses elsewhere to mean "has a topic".

`.fact` should be applied at the template level, in the partials that emit dates, counts and reading times — not bolted on with a descendant selector.

### Callout titles

One change to an existing component:

```css
.callout-title {
    font-size: 0.8rem; /* was 0.9rem */
    letter-spacing: 0.08em; /* new */
    text-transform: uppercase; /* new */
}
```

Weight (600), colour (`--callout-accent`), the flex row, the gap, the icon, the tints, the hues and the `<details>` folding behaviour are all unchanged. The title becomes a label _on_ the box instead of a small heading competing with the prose inside it.

### Spacing

Existing scale throughout (`0.3 / 0.4 / 0.55 / 0.75 / 0.9 / 1 / 1.25 / 1.5 / 2 / 2.5rem`). Notable values: margin column `15rem`; grid gap `var(--gutter)`; bonsai → prose `2.5rem`; sticky offset `1.5rem`; `.note-side` top offset aligns the sidenote to its citing line.

### Border radius

`2px` swatches, `3px` chips and bars, `0 5px 5px 0` callouts (existing).

---

## Assets

Nothing new. Both existing sprites are reused verbatim:

- `_partials/mark-icons.html` — `mark-seedling`, `mark-sapling`, `mark-evergreen`
- `_partials/callout-icons.html` — 13 symbols, referenced by `_markup/render-blockquote.html`

`assets/icon.svg` unchanged. No new images, no webfonts — the system stack (`--body-font`, `--mono-font`) is unchanged.

---

## Files in this bundle

| File                                   | What it is                                                                                    |
| -------------------------------------- | --------------------------------------------------------------------------------------------- |
| `Garden - Home v2.dc.html`             | **The home page spec.** Live: bonsai hover + growth.                                          |
| `Garden - Note v2.dc.html`             | **The note page spec.** Live: section map, reading line, progress bar.                        |
| `Garden - Home.dc.html`                | Faithful recreation of today's home page — the before, for diffing.                           |
| `Garden - Note.dc.html`                | Faithful recreation of today's note page.                                                     |
| `Garden - 404.dc.html`                 | Faithful recreation of the 404. Out of scope; included for completeness.                      |
| `Garden - Home explorations.dc.html`   | Rejected home directions (`1a`, `1b`) and the settled one (`2a`), with rationale.             |
| `Garden - Note explorations.dc.html`   | Note directions `3a` (rejected) and `3b` (settled).                                           |
| `Garden - Type and components.dc.html` | Type-scale and component options `4a` (settled) and `4b` (partly adopted: mono facts, chips). |
| `main.css`                             | The current stylesheet, as the designs load it. Reference copy — the repo's is authoritative. |

The exploration files record what was considered and rejected, which is worth reading before changing a decision. Each option carries a note explaining its bet and its cost.

Open any file directly in a browser.

## Repo files to change

| File                                           | Change                                                                                                                                                                               |
| ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `assets/main.css`                              | Type scale; `.fact` / `.label` / `.chip`; the two grid armatures; `.margin-row`; `.progress`; `.map` restyle; `.callout-title`; dateline size + wide-screen hiding; the 80rem block. |
| `layouts/home.html`                            | New grid wrapper; margin partial; colophon line removed; generated `<ul>` replaced by authored prose; lede added.                                                                    |
| `layouts/page.html`                            | New grid wrapper with explicit placement; progress element; DOM order article-then-margin.                                                                                           |
| `layouts/_partials/rail.html`                  | Restructured into the card: `.fact-block` (shelf, chip, thesis, dates) + `.map-nav` + backlinks.                                                                                     |
| `layouts/_partials/dateline.html`              | `.narrow-only`; `.fact` on date + reading-time spans; 0.9rem.                                                                                                                        |
| `layouts/_partials/colophon.html`              | Superseded — counting logic moves into the new margin partial.                                                                                                                       |
| `layouts/_partials/garden-margin.html` _(new)_ | The home page's margin: counts + shelf tally. Needs the shelf aggregate.                                                                                                             |
| `layouts/baseof.html`                          | Two lines in the reading-line function to drive the progress bar.                                                                                                                    |
| `checks/digital-garden.nix`                    | The publish-boundary fixture will need its assertions updated for the changed markup.                                                                                                |

Untouched: `bonsai.py`, `layouts/404.html`, both icon sprites, `_markup/*`, `_partials/topic-class.html`, `mark-icon.html`, `masthead-tools.html`, `site-link.html`, the search machinery.
