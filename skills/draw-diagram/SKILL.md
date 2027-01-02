---
name: draw-diagram
description: Draw polished diagrams — flowcharts, pipeline / process, agentic-loop, state-machine — as SVG / PNG / HTML in three themes (dark / light / mono-print). Triggers: flowchart / pipeline / process diagram / agentic-loop / state-machine / workflow visualization.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (text labels / captions / notes written into the generated `.svg` / `.html` / `.png` diagram files) uses `content_language` unless the user's source material dictates otherwise; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / status lines) uses `conversation_language`. Diagram structural keywords, CSS class / role names, file paths, and code identifiers stay English regardless.

# Diagram Skill

> **After a context compaction only the first part of this file stays loaded.** If the text of the step or rule you are about to apply is not in view, re-read this file from disk first. File order: Workflow (Step 1–6) → Design System (nodes, arrows, edge labels, routing, spacing, typography, color palette, output width, containers and callouts) → Layout Reasoning → Reference examples → Subagent Review Prompt. Copy-paste templates are in `reference/patterns.md`.

Draw polished, minimalist diagrams — flowcharts, pipeline / process, agentic-loop, state-machine — as a standalone SVG (PNG / HTML when the request asks for them). The visual language is fixed: use the constants below as given, because improvised values are what make diagrams drift between iterations.

The skill writes an HTML source (CSS in `<head>` + inline `<svg>` in `<body>` — easy to edit), then extracts a standalone `.svg` from it; the `.html` stays as the editable source. A PNG is rendered only when the output format includes one or the optional visual review needs a raster to look at.

**<skill>** = this skill's own directory: `${CLAUDE_PLUGIN_ROOT}/skills/draw-diagram`; when the variable is unset, the directory this file is in. Relative paths (`examples/…`, `palette/…`, `reference/…`, `scripts/…`) are inside it.

**<ask tool>**: Claude → `AskUserQuestion`; other runtimes → write the question with its options and end the turn.

## Workflow

All artifacts go in `./tmp_diagram/` under the current working directory (the project root, not `/tmp/`); run `mkdir -p tmp_diagram` first. Working files are named `flowchart-v1-<slug>.*`, final files `flowchart-<slug>.*`. The run has two standard asks: the theme (Step 1) and the review (Step 5).

### Step 1 — Settings + theme ask

Three settings take a default and are not asked. A value the user's request names replaces the default:

| Setting | Default | Other values the request may name |
|---|---|---|
| Output format | `svg` — standalone SVG, lossless scaling, opens in any browser; the `.html` source is kept with it | `png` (raster for chat / docs that don't accept SVG) · `html` (the editable source only) · `all three` |
| Canvas (viewBox) width | `auto` — the smallest viewBox that holds the content at 50px padding, at most 1500 | `1500` (the full canvas, e.g. to match an existing 1500-wide set) · a custom viewBox width |
| Corner radius `<radius>` | `25` — background corners rounded, `rx` / `ry` in viewBox user units | a custom integer · `0` (square corners) |

The theme is asked (**<ask tool>**, one single-select question, default `dark`). Skip the question only when the request already names a theme:

> **Language (L3 · USER)**: the theme question below + its option labels + any Step 2 clarifying question are user-facing, so phrase them in `conversation_language` per `ai_context/skills_config.md §Language`. The canonical option *values* / theme + format keywords (`svg` / `png` / `html` / `dark` / `light` / `mono-print` / `auto`) and role names stay English regardless.

- `dark (default)` — slate-950 `#020617`; dark-mode UI / terminal screenshots
- `light` — cream `#F0EEE6` + sage; docs / blog / light-mode product UI
- `mono-print` — B&W; print / academic / no-color

The format decides which files survive Step 6 (HTML → SVG is always built). The width is the viewBox cap for the Step 2 layout (§Output width). The theme fixes the preset: load only that theme's preset and example, never all three. `<radius>` goes to every `extract_svg.py` call; with format `html` alone it has no effect on what is kept. A multi-diagram set uses one shared width and one shared radius.

### Step 2 — Plan

Three passes before writing any coordinate:

- **Understand** — restate the node + edge spec. Ask one clarifying question only if a material ambiguity remains (the only interrupt besides the two standard asks); otherwise proceed on the most reasonable reading and record the assumption for the Step 6 report.
- **Map domain → roles** — list every node with its role (§Color Palette), and decide each used role's legend label in the project's own vocabulary (§Spacing Rules — Legend).
- **Lay out** — work through the §Layout Reasoning checklist.

### Step 3 — Compose v1 HTML

Read first:

- the example(s) matching the diagram's features, both `.html` and `.svg` (§Reference examples); of the theme trio, only the chosen theme;
- `reference/patterns.md` — the parameterised SVG / CSS templates (nodes, arrows, fan-out, tee, fan-in, hop, callout arrow, edge label, marker defs, container, legend).

Then write `./tmp_diagram/flowchart-v1-<slug>.html` with inline SVG. Start from `examples/<preset>.html`: keep its `<head>` and its `<body>` → `<div class="diagram">` → `<svg>` skeleton, copy its `<style>` block verbatim (palette, font and every class live there), and add only the CSS a template needs that the preset lacks (e.g. `.node-detail` / `.node-port` for content cards). Match the example's geometry for any feature it shows, and size the `<svg>` tag per §Output width. `extract_svg.py` parses this skeleton — a bare `<style>` tag and one `<svg … viewBox="…">` element — so keep both.

> **Language (L3 · DISK)**: the diagram's own visible text — node labels / sublabels / legend entries / captions / content-card detail lines — is disk-bound output baked into the `.html` / `.svg`, so write it in `content_language` per `ai_context/skills_config.md §Language` (exception: label text the user supplied verbatim is kept as given). Role / CSS class names, `--var` tokens, file paths, and code identifiers stay English regardless.

### Step 4 — Build & lint v1 (always, no ask)

Extract the standalone SVG. The script moves the `<style>` block into the SVG (CDATA-wrapped), adds a `var(--bg)` background rect that tracks the viewBox (rounded to `<radius>`; `0` or no flag = square) and injects `text { font-family: var(--font); }` — without that rule SVG text falls back to the browser's serif default, so never assemble the SVG by hand:

```bash
python3 "<skill>/scripts/extract_svg.py" \
  ./tmp_diagram/flowchart-v1-<slug>.html \
  ./tmp_diagram/flowchart-v1-<slug>.svg --radius <radius>
```

Lint the extracted SVG (deterministic, computed from the source coordinates):

```bash
python3 "<skill>/scripts/lint_svg.py" \
  ./tmp_diagram/flowchart-v1-<slug>.svg
```

Exit code `1` = at least one HIGH. Fix every HIGH — `Edit` the `.html`, re-extract, re-lint until none remains — whatever the Step 5 answer will be. Lint findings are trusted as-is. HIGH checks: a marker without `refX="0"` or `markerUnits="userSpaceOnUse"`; node / container / edge geometry outside the viewBox; a `loopback` endpoint that is on no node's center-x; an `arrow` segment crossing a node that is neither its source nor its destination; a pure-black `stroke` / `fill` attribute. MEDIUM (advisory): a marker that is not 14×12.

Lint finds elements by the preset class names — the rects of the eight roles (`role-*`, `data-rect`, `state-rect`, `callout-box`) are nodes, a `<line>` / `<path>` whose class contains `arrow` is an edge, `loopback` marks a loop-back, `container` a container — and reads raw coordinates, so keep those names, give nodes and arrows absolute coordinates (no `transform` wrapper), and write paths with absolute `M` / `L` / `Q` / `A` only.

Lint blind spots — here the design rules need your own check:

- Pure black is checked on attributes, not in CSS; marker size is only MEDIUM.
- Not checked at all: arrow-tip placement, text overflow, padding symmetry, container fit, legend spacing, palette, balance, requirement match.

Nothing is rendered in this step.

### Step 5 — Ask: heavyweight review + fix?

One **<ask tool>** question — the second and last standard ask. Geometry is already lint-clean; this gates only the expensive pass (PNG render + one review subagent + visual-claim verification + patch). Two options, the lightweight one the default:

> **Language (L3 · USER)**: this ask is the first user-facing output after Step 3 wrote `content_language` text to disk. Re-echo verbatim `conversation_language=<value>` · `content_language=<value>` per `ai_context/skills_config.md §Language`, then ask in `conversation_language`.

- **No — ship the lint-clean v1 (recommended)** — skip the subagent; render a PNG (command below) only if the format needs one (`png` / `all three`); promote `flowchart-v1-<slug>.*` → `flowchart-<slug>.*`; go to Step 6.
- **Yes — run the heavyweight review** — then, in order:
  1. **Render** v1 to PNG (the Read tool needs a raster):
     ```bash
     google-chrome --headless --disable-gpu --no-sandbox --hide-scrollbars \
       --window-size=<W>,<H> --default-background-color=00000000 \
       --screenshot=./tmp_diagram/flowchart-v1-<slug>.png \
       "file://$(pwd)/tmp_diagram/flowchart-v1-<slug>.svg"
     ```
     `<W>` = viewBox width + 64; `<H>` = viewBox height + 32. `--default-background-color=00000000` keeps the area outside a rounded background rect transparent (a no-op for square corners — always include it). Render from a temporary copy of the `.svg` with the root `width` / `height` stripped, so the PNG comes out at full viewBox resolution and labels stay legible.
  2. **Dispatch one review subagent** with the prompt in §Subagent Review Prompt (merged visual + logical + requirement review). It reads the PNG only, not this file — the prompt's checklist is self-contained. The reviewer needs vision and judgment, so it runs on the same model and effort as the dispatcher — never higher.
  3. **Synthesize + verify** — sort the findings into critical / important / nitpick. The subagent's visual claims ("text overflows", "looks unbalanced") are wrong about half the time, so verify each against the PNG yourself with Read before acting on it.
  4. **Patch or promote** — no critical / important fix → promote v1 (rename to `flowchart-<slug>.*`). Otherwise patch in place: `Edit` the real fixes into the `.html` (targeted edits, not a rewrite from scratch), re-extract with the same `--radius <radius>`, re-lint (must come back clean), re-render to confirm; save as `flowchart-<slug>.*`. At most 2 patch iterations.

### Step 6 — Filter outputs + report

Delete this diagram's leftover drafts (`flowchart-v1-<slug>.*`; another diagram's may still be in work) and every final file of it the chosen format does not list as kept below (e.g. the extracted `.svg` when the format is `png` or `html`, a review `.png` when it is `svg`). The final `.html` source is kept whatever the format: it is what gets re-edited, and the extracted `.svg` is awkward to hand-edit (CDATA-wrapped CSS + injected background rect).

| Format | Kept in `./tmp_diagram/` |
|---|---|
| `svg` (default) | `flowchart-<slug>.svg` + `.html` source |
| `png` | `flowchart-<slug>.png` + `.html` source |
| `html` | `flowchart-<slug>.html` |
| `all three` | `.html` + `.svg` + `.png` |

If the user wants the diagram permanently in the project (e.g. `assets/diagrams/`), `cp` it from `./tmp_diagram/` to the chosen path.

> **Language (L3 · USER)**: the report follows disk writes (on the review path also a subagent report that may be in English). Re-echo verbatim `conversation_language=<value>` · `content_language=<value>` per `ai_context/skills_config.md §Language`, then write the report in `conversation_language`. Paths, commands, setting values and role names stay English.

Report: the kept paths; the settings used — format, canvas width, radius (say which were defaults) and the theme; node / edge counts; the lint result (`clean` / HIGHs fixed); whether the Step 5 review ran and what changed from v1; any assumption recorded in Step 2; the recommended markdown embed line per diagram, e.g. `<img src="flowchart-foo.svg" width="825">`; and the re-extract command, so the deliverable can be regenerated after the HTML source is edited:

```bash
python3 "<skill>/scripts/extract_svg.py" \
  tmp_diagram/flowchart-<slug>.html tmp_diagram/flowchart-<slug>.svg --radius <radius>
```

## Design System

### Visual Elements

#### Background

Solid `var(--bg)`. No grid. No gradient.

#### Node shapes — rounded rect only

Every role has the same shape: a rounded rectangle with `rx="12"`. No circles, cylinders, ellipses, pills, diamonds or hexagons.

- **Height fits the content**: 60px single-line node (default) · 80px main label + one sublabel line · content card (a bold title + one or more 14px detail lines + an optional accent / port line) grows to fit; its height formula is in `reference/patterns.md`.
- **Width fits the text** at 18px with ≥30px padding each side: `max(120, ceil((text_px + 60) / 20) * 20)`, `text_px` from the §Typography text-width estimate.
- **Border policy** — which roles are bordered differs by theme; the border width is a uniform 2px everywhere. `dark`: every role is bordered (the semi-transparent fills need the edge), and data / state / callout are not thicker than the rest. `light` / `mono-print`: action / agent / terminal / decision / event / accent are solid fill with no border; only data / state / callout carry one.

#### Same-role alignment

Two or more nodes of the same role (3 data stores, 2 agents) align: the same width when their labels permit (labels that both fit 200px get 200 each, not 140 and 200), the same center-x when stacked in a column, the same y on a row. Example: `examples/fan-in-out.svg` (A / B / C).

#### Arrows — fixed-size markers, line ends at the triangle's tail

Use the three `<marker>` defs from `reference/patterns.md` unchanged: `markerUnits="userSpaceOnUse"`, `refX="0"`, 14 wide × 12 tall. With `refX="0"` the triangle's base sits on the line endpoint and the triangle extends 14 units past it to the apex; any other value buries the line end inside the head, which then reads as a spike or bulge. The size is fixed — it does not scale with the stroke — at ≈2.4× the 5px stroke, large enough to read as a discrete arrow.

| Arrow type | Stroke | Color | Pattern |
|---|---|---|---|
| Default forward flow | **5px** | `--flow-line` (soft grey) | solid |
| Loop-back / return | **5px** | `--flow-loopback` (sage) | solid |
| Conditional / optional / skip | **3px** | `--flow-line` | dashed `7 5` |
| Callout (user-interrupt) | **3px** | `--callout-stroke` (orange) | dashed `7 5` |

**Tip placement.** The line stops 14 units short of the destination edge `A`; the triangle fills that gap and its apex touches the edge:

- rightward (into a left edge) / downward (into a top edge): `line_endpoint = A − 14`
- leftward (into a right edge) / upward (into a bottom edge): `line_endpoint = A + 14`

Into a left edge at x=320 the line ends at `x2="306"`; `x2="319"` would push the tip 13px past the edge, into the box.

#### Line origin, fan-out & fan-in

- **Single arrow** — leaves from the geometric center of the source box's edge, `(x_center, y_bottom)` for a downward arrow, never from a corner or an arbitrary offset.
- **Loop-back** — starts at the exact center of the source node's bottom edge and ends at the exact center of the destination node's bottom edge. Even 5–25px off-center is visible: a source at x=850, w=220 has its center at 960, so the arrow leaves at x=960, not 935. Example: `examples/dark.svg`.
- **Fan-out (one source → several targets)** — a symmetric shared "Y" trunk. The branches start at the source center and share one 30–40px stem, then diverge; they do not start as separate arrows at the box corners. Place the targets so they straddle the source center evenly (`cx−D` and `cx+D`) and the branches mirror each other. If one branch would drop straight down while the other elbows far to one side, reposition the targets.
- **The split arcs out** — segments stay strictly orthogonal, but at the fork the stem stops 12px short of the split channel and each branch peels off with a quarter-arc (the same rounded `Q` as every corner); a hard right-angle T looks unfinished beside the rounded corners. The same holds for a single branch peeling off a continuing line (a tee).
- **Fan-in (several sources → one target)** — independent arrows. Each source routes its own complete arrow to the target's edge; sources merged into a shared stem read as a single edge.

Templates: `reference/patterns.md` (fan-out, tee, fan-in). All three rendered: `examples/fan-in-out.svg`.

#### Edge labels

Every edge label is centered on the midpoint of the edge's longest segment and offset from the line, never on it:

- **Horizontal segment** `(x1,y) → (x2,y)`: `text-anchor="middle"` at `(midpoint_x, y − 14)` — above the line.
- **Vertical segment** `(x,y1) → (x,y2)`: `text-anchor="start"` at `(x + 6, midpoint_y)` — to the right, so the text extends away from the line.
- **L-shaped path**: use the longer of the two segments.
- **Length check**: a horizontal label must be shorter than its arrow. If it is not, lengthen the arrow (move the target node away).
- **No background rect.** The offset already keeps the text clear on the solid `var(--bg)` card. An opaque cutout would punch a hole in any stroke passing near the label — including the line the label annotates.

### Routing Rules

All edges are orthogonal: every segment is horizontal or vertical, and corners are rounded arcs with r=12 — `... L cx,(cy-12) Q cx,cy (cx+12),cy L ...`. No diagonals and no cubic Bézier curves, the callout arrow included. The only non-orthogonal mark allowed is the bridge / hop arc at a crossing.

An edge does not pass through a node it does not connect to — reroute it or move the node.

**Crossings — avoid first, then disambiguate.** Prefer repositioning nodes or using perimeter gutters so edges do not cross. An unavoidable crossing is acceptable once it is visually unambiguous, by one of these in order of preference:

1. **Bridge / hop arc** — the crossing line jumps the other with a small semicircular hop (radius ≈ 8px). The hopping line is drawn later (on top); typically the horizontal hops over the vertical. Template: `reference/patterns.md`; example: `examples/bridge-crossover.svg`.
2. **Distinct color** — route the crossing edge in a different palette stroke (e.g. a return edge in `--flow-loopback`).
3. **Dashed vs solid** — make one edge dashed (`7 5`).

Two identical solid lines simply overlapping, with no hop / color / dash, is a defect.

### Z-order

Back to front: 1 container → 2 loop-back / return arrows (behind nodes) → 3 forward flow arrows → 4 callout arrow → 5 edge labels → 6 node rects → 7 node labels → 8 legend.

### Spacing Rules

| Constant | Value |
|---|---|
| Min horizontal gap on the same row | 60px |
| Vertical gap between rows | 80px default; ≈120px+ when arrows / edge labels route between the two rows (e.g. a fan-out with labelled branches) — a bare stacked column needs only 80px |
| Container inner padding | 50px sides, 60px top / bottom |
| SVG viewBox padding (around all content) | 50px on every side |
| Legend gap from diagram content | 30px |
| Legend gap between items | ≥24px |
| Legend swatch | 22px wide × 12px tall |

**ViewBox padding symmetry.** All four paddings are 50px, measured against the actual viewBox bounds (`min-x` / `min-y` need not be 0): `min_content − viewBox_min` on the left / top equals `viewBox_max − max_content` on the right / bottom. `extract_svg.py` derives the background rect from the same bounds, so content, padding and background stay aligned when the viewBox origin is not zero. Content spanning y=50…360 needs a viewBox ending at 410; ending at 440 gives 50 above and 80 below, which reads as framed wrong once embedded in a document.

**Legend.** Bottom-left, below the content. Include only the roles that appear, and label each swatch in the project's domain vocabulary rather than the role token — `agent` → "user" (humans) / "service"; `data` → "log" / "queue" / "database"; `action` → "command" / "step". Lay the items out sequentially by text width: an item takes `22 (swatch) + 8 (gap) + text_px`, and the next one starts ≥24px after its right edge. A fixed per-item pitch overlaps as soon as a label is long. Size the viewBox for the legend before finalising its height: the legend row is ≈16px tall and starts 30px below the content bottom, and the viewBox extends to `legend_bottom_y + 50`.

### Typography

Font stack (`--font` in every preset): `"Inter", "Söhne", -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif`. The preset `<head>` loads Inter with a Google Fonts `<link>`; `extract_svg.py` adds the matching `@import` to the standalone SVG.

| Text | Size | Weight | Fill |
|---|---|---|---|
| **Node label** (main) | **18px** | **700** | `--text` |
| **Node sublabel** (optional, when context disambiguation adds value) | **12px** | **500** | `--label-text` |
| **Node detail line** (content card; one per line) | **14px** | 500 | `--label-text` |
| **Node port / accent line** (content card; optional) | **14px** | 600 | accent (e.g. `--agent-stroke`) |
| Container label (e.g., "agentic loop") | 16px | 500 | `--container-lbl` |
| Edge label | **18px** | 500 | `--label-text` |
| Callout label (user-interrupt) | **18px** | 500 | `--callout-text` |
| Legend item label | **18px** | 500 | `--label-text` |

**One in-diagram text size: 18px.** Node, edge, callout and legend labels are all 18px; only the 12 / 14 / 16px tiers in the table differ. When text does not fit, widen the box or the gap (§Horizontal space pressure) — never shrink the font.

**No in-SVG title.** The SVG holds only nodes, edges, labels and the legend. The diagram / section heading belongs in the surrounding document (markdown / slide / doc), not in the image.

**Text-width estimate.** Estimate a label's rendered width at 18px as a character-class sum, `text_px ≈ Σ class_width(char)`. Inter is proportional, so a flat `chars × 10` over-reserves narrow / space-heavy labels such as "entry / exit":

| Class | Characters | Width @18px |
|---|---|---|
| narrow | `i l I j t f r . , ' ! \| / : ;` + space | **5px** |
| wide | `m w M W @` | **15px** |
| default | everything else | **10px** |

The same estimate feeds the node width formula (§Node shapes) and the legend layout (§Spacing Rules — Legend). Node boxes have ≥30px padding that absorbs estimate error; the legend's inter-item gap is exact, so there a flat estimate shows up as visibly uneven gaps.

### Color Palette

8 node roles + 2 spare color slots. The roles are the same in every theme; only the color values change. Keep it sparse: most steps are `action`, and another role is used only when it adds real meaning, so the diagram does not fragment into a rainbow. Nodes of one role share one color — when several project concepts map to the same role, do not sub-categorize them (workflow / review / inventory commands are all `action`).

| Role | What it is | Examples |
|---|---|---|
| **action** | Process step / command / function — the verb | "Validate input", "Send email", "Transform" |
| **agent** | External actor / user / runtime / service — in the flow, not of it | "User", "Payment API", "CI runner", "LLM" |
| **data** | Persisted store — file / DB / log / queue / cache | "users table", "S3 bucket", "event queue" |
| **decision** | Branch / gate / conditional route | "if valid?", "route by type", "quota left?" |
| **event** | Trigger / signal / webhook / timer — something that fires | "order placed", "cron tick", "file uploaded" |
| **state** | Outcome / status marker — success / fail / paused | "Approved", "Failed", "Timed out" |
| **terminal** | Entry / exit point | "Start", "Done", "Request in" |
| **callout** | Out-of-band note / user-interrupt | "User can cancel", "Manual override" |
| **accent1** / **accent2** | Spare color slots with no fixed meaning — use when the 8 aren't enough | — |

**Classes.** Each role `R` defines `--R-fill`, plus `--R-stroke` where the theme borders it (`callout` adds `--callout-text`), applied through the role's class in the preset `<style>`: `role-action` / `role-agent` / `role-terminal` / `role-decision` / `role-event` / `role-accent1` / `role-accent2`, and `data-rect` / `state-rect` / `callout-box` for data / state / callout.

**Color values** are the `:root` block of `examples/<preset>.html` (`dark` / `light` / `mono-print`) — the one source for every role color, the theme chrome (`--bg`, `--text`, `--label-text`, `--flow-line`, `--flow-loopback`, `--container`, `--container-lbl`) and `--font`. Step 3 copies that block, so no color is retyped or invented. `palette/*.svg` shows every role, edge style and tint rendered in all three themes.

- `dark` — slate-950 background; a bright accent border over a dark translucent fill. Hues: action teal · agent cyan · data violet · decision blue · event rose · state amber · terminal slate · callout orange · accent1 emerald · accent2 fuchsia.
- `light` — warm cream background; solid pale fills (which roles carry a border: §Node shapes).
- `mono-print` — white background; the boxes differ only by grey shade, which cannot carry 10 hues — rely on the node label, not color, and use only a few roles per diagram.

No pure black (`#000` / `black` / `rgb(0,0,0)`) anywhere — text, strokes, fills, in attributes or in CSS. Use the palette's softened greys (`--text`, `--flow-line`); pure black clashes with the cream / slate backgrounds.

### Output width

A standalone SVG renders at its raw viewBox size, so diagrams dropped into one document come out at mismatched sizes. Every deliverable therefore carries an explicit pixel `width` and an aspect-correct `height` on the `<svg>` root.

- **viewBox (canvas) width** — at most 1500, and that is a cap, not a canvas to fill. With the default `auto`, pick the smallest width that holds the content at proper spacing plus 50px padding each side: a flow that needs ~900 units gets a ~900 viewBox, not a sparse 1500 with empty gaps. Content that wants more than 1500 is compressed down to the cap (§Horizontal space pressure). The full 1500 is used only when the request names it.
- **Display width** — `min(viewBox_width, 825)`. 825px is safe for GitHub's README column and is never exceeded; a small diagram is not upscaled.
- **Height** — `round(display_width × viewBox_height / viewBox_width)`. The aspect ratio is never distorted.
- **A set shown together** shares one viewBox width — size each to its content, then give them all the largest of those widths (≤1500) — so the text scale matches across them. Only the width is shared; heights differ. A lone diagram is sized to its own content.

At display 825 / viewBox 1500 the scale is 0.55 (18px text → ≈10px); a smaller content-fit viewBox renders the same text larger, which is fine for a standalone diagram. Put `width` / `height` on the `<svg>` tag in the HTML: `extract_svg.py` copies the open tag verbatim, and the HTML preview stays responsive because its `svg { width: 100% }` CSS wins there.

### Containers and callouts

Both are optional elements; the preset example of each theme shows them together.

#### Container / group box (optional)

A dashed rounded rect (`rx=20`) enclosing a subset of nodes that form a loop / phase / region (e.g. "agentic loop", "cross-model review"). Two looks: the plain grey `--container` with `fill:none`, or a tinted group box (§Group / region box tints). Snippets + CSS: `reference/patterns.md`. The `dark` / `light` presets' `.container-box` class already carries the gray tint; `mono-print`'s is the plain one.

- **Sparingly** — 1–3 groups per diagram, nested at most 2 deep; a box around every other node is noise.
- **Color means grouping, not a role.** One region → any tint (often `blue` / `gray`); several regions → distinct tints. On a tinted box the label fill matches the border.
- **Fill stays faint** (the preset alphas) so the region reads as a wash behind the nodes; the box is drawn first (§Z-order).
- **Container fit** — the rect encloses every contained node with ≥30px padding on each side (default: §Spacing Rules). Check the far edges against the last node: a container at `x=240 width=800` ends at 1040 and cuts through a node ending at 1070; `width=880` clears it. The box's outer edge counts as content for the viewBox padding. An edge leaving for another region simply crosses the dashed border.
- **Loop-backs stay inside** — a loop-back whose source and destination are both inside the container routes inside the box, in a gutter between the container edge and the nodes, not out in the page margin. Size the container to include that gutter (the loop-back path counts as a contained member for the fit check). A return arc outside its own region's box reads as escaping the region. Example: `examples/dark.svg`.
- **Label** — on the top border, 16px, over an opaque `container-gap` rect (`var(--bg)`) sized to fully cover the dashes behind the text. This is the one label that keeps a background.

#### Group / region box tints

A tint is a colored dashed border plus a very transparent fill of the same hue (alpha 0.07 — a faint wash that never competes with the node fills). Reach for one when a region should stand out or to tell several regions apart; a single plain group can stay on the grey `--container`. `mono-print` has no tints — use the grey `--container` there.

| Tint | `dark` border | `dark` fill | `light` border | `light` fill |
|---|---|---|---|---|
| sky | `#38BDF8` | `rgba(56,189,248,0.07)` | `#84B6D9` | `rgba(132,182,217,0.07)` |
| blue | `#3B82F6` | `rgba(59,130,246,0.07)` | `#6E8CAF` | `rgba(110,140,175,0.07)` |
| green (light: sage) | `#34D399` | `rgba(52,211,153,0.07)` | `#8AB07F` | `rgba(138,176,127,0.07)` |
| yellow (light: ochre) | `#FBBF24` | `rgba(251,191,36,0.07)` | `#C6A24F` | `rgba(198,162,79,0.07)` |
| gray (light: warm) | `#94A3B8` | `rgba(148,163,184,0.07)` | `#B0ADA2` | `rgba(176,173,162,0.07)` |
| purple (light: mauve) | `#A78BFA` | `rgba(167,139,250,0.07)` | `#9E8AB8` | `rgba(158,138,184,0.07)` |
| red (light: terracotta) | `#FB7185` | `rgba(251,113,133,0.07)` | `#C97E62` | `rgba(201,126,98,0.07)` |

#### Callout (user-interrupt)

The callout box sits outside any container, is 60px tall like every single-line node, and holds one 18px line (widen the box rather than wrapping the text). Its arrow is a single orthogonal elbow — right, then up, with one rounded corner (r=12); no curve, no Z-shape, no second bend:

- **Start**: the callout box's right-center edge `(callout_right, callout_y_center)`
- **End**: the container's bottom-center edge `(container_x_center, container_bottom)`
- **Bend**: at `(end_x, start_y)`

Template: `reference/patterns.md`. Example: `examples/dark.svg`.

## Layout Reasoning

Run this checklist before writing coordinates:

1. **Dominant flow direction** — pick one (LTR or TTB), don't mix.
2. **Entry on the natural side** — left for LTR, top for TTB.
3. **Exit on the opposite side.**
4. **Same-role clustering** — group same-role nodes when meaningful.
5. **Critical path on the main spine.**
6. **Side branches subordinate to the spine.**
7. **Parallel tracks aligned** to reveal the parallelism.
8. **Loop-back arrows short** — reposition source / destination if a loop-back would snake.
9. **Side-branch destinations cluster** — a node that fans out to two stores has those two adjacent below it.
10. **Room for edge labels** on the segment each one annotates (§Edge labels).
11. **Reserve gutters** — the top / bottom / left / right edges of the viewBox, for long routes.
12. **One axis at a time** — boring orthogonal beats clever cramped.
13. **Alignment audit** — same-row y, same-column x, same-role uniform width, line origins at box centers, edge labels on the longest segment's midpoint.

### Horizontal space pressure

The canvas is narrow (viewBox at most 1500, displayed ~825px). A long left-to-right chain — many nodes in one row, or several sources feeding one node from a separate left column — quickly overflows the width or shrinks the 18px text below readability. Do not accept a cramped layout; relieve the pressure, roughly in this order:

1. **Move a mid-flow node off the main spine.** A node B that is both a target and a source (mid-spine between A and C) drops to a parallel row: keep A → C on the spine and route A → B down, B → C back up. The spine loses one node-width + gap.
2. **Stack fan-in sources vertically, aligned with their target** — not in a separate left column. Two sources feeding one node sit directly above and below it (same center-x), arrows going straight down / up; the convergence then costs one node-width instead of a column + elbow arrows.
3. **Redistribute gaps** — widen the gaps that carry an edge label so the 18px label fits; tighten the unlabelled ones. Total width unchanged.
4. **Cluster side-branches** under their source rather than stretching the row.

If the content still does not fit at readable text size, switch the whole diagram to a vertical (top-to-bottom) flow. A tall, narrow diagram reads fine in a document; a wide one that overflows the column or shrinks its text does not. TTB is a legitimate — often better — choice for a long pipeline, and it is decided before placing nodes (checklist item 1).

This is a design obligation here and a review check in the subagent prompt: a cramped diagram that one of these moves would fix is flagged, with the move named.

## Reference examples

`examples/` holds the canonical, render-verified diagrams that Step 3 reads (both `.html` and `.svg`). The theme trio shares identical geometry, so read only the chosen theme.

| Example | Read it for |
|---|---|
| `dark` / `light` / `mono-print` (read only your theme) | A full diagram at the default canvas: container, loop-back, callout, legend spacing. |
| `fan-in-out` | Fan-in (N→1), fan-out (1→N arced Y), branches off a through-line. |
| `bridge-crossover` | Hop arc over a crossing (solid + dashed). |
| `content-card` | Content card: bold title + detail lines, height grows to fit; cards in different role colors. |

## Subagent Review Prompt

The prompt for the single Step 5 review subagent. It owns only the visual / requirement judgements a coordinate check cannot make.

```
Inputs: PNG <path>, original user description (mermaid source / prose), the node/edge spec. If a reference image was provided its path is in this prompt.

Use the Read tool to view the PNG (and the reference image, if any). Do NOT read any spec file — this checklist is complete. Do NOT re-check marker geometry, loop-back centering, edge-through-node collisions, viewBox clipping, or pure-black colors: a deterministic linter already owns those. Focus on what only an eye can judge:

VISUAL
1. **Crossings** — flag ONLY undifferentiated ones (two identical solid lines overlapping with no bridge/hop arc, distinct color, or dash).
2. **Container fit** — container rect fully encloses every contained node with ≥30px padding; flag a container edge cutting through a node. A loop-back whose source AND destination are both INSIDE a container must route inside the box (internal gutter), NOT in the page margin outside it.
3. **Arrow tips** — every arrow shows a visible triangle whose apex touches the destination edge (visible gap or overshoot = fail).
4. **Text** — no cut-off / overflow; node labels uniformly 18px.
5. **Palette** — only locked-palette colors.
6. **Legend** — present (for the roles used), not cut off, labels 18px, items spaced sequentially by text width (no swatch under a prior label) AND inter-item gaps look UNIFORM (a noticeably wider gap = over-reserved width; flag it).
7. **ViewBox padding symmetry** — the four paddings look ≈50px; top≈bottom and left≈right (no framed-wrong feel).
8. **ALIGNMENT AUDIT** — same-row Y / same-column X / same-role uniform width / line origin from box center / edge labels offset (above horizontal, right of vertical) / fan-OUT = SYMMETRIC arced-split Y / fan-IN = independent arrows (no merged stem).
9. **No in-SVG title** — the SVG holds only nodes, edges, labels, legend (no baked-in heading).
10. **Label backgrounds** — edge/line labels have NO background fill (flag an opaque box covering a stroke); container/group labels DO keep an opaque `var(--bg)` gap fully breaking the dashed border (flag dashes poking through).
11. **Background card** — the rounded `var(--bg)` background covers the WHOLE viewBox: all four corners rounded identically, no transparent strip / square-cut side.
12. **Reference image match** — if one was provided, does composition / arrow style / layout match? Note any divergence.

LOGICAL
13. **Same-role color** — same-role nodes share ONE color (don't split one role into sub-colors).
14. **Legend labels** project-domain-appropriate (e.g. "agent" for AI runtimes, not "actor").
15. **Data-store siblings** share width when labels permit; arrows leave from box CENTER.
16. **HORIZONTAL SPACE PRESSURE** — overflowing / cramped / tiny text from too much in one row? Name the relieving fix (move a mid-flow node to a parallel row / stack fan-in sources vertically over their target / redistribute gaps), or say it should be re-done VERTICAL. Do not pass a cramped wide layout silently.
17. **Fan-IN vs fan-OUT** — convergence (N→1) = INDEPENDENT arrows; divergence (1→N) = SYMMETRIC shared-trunk Y with an ARCED split. Flag a merged-Y fan-in, a lopsided fan-out, or a hard-T split.

REQUIREMENT (against the user's source)
18. All nodes present; all edges present (count); no wiring errors; no extras.
19. Edge + node labels match the source exactly (including path-like labels such as "logs/reports").
20. Role assignments fit the project semantics.

Report HIGH/MEDIUM/LOW findings. Under 450 words. Do NOT propose fixes.
```
