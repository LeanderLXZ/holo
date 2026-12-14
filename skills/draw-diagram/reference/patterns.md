# Diagram patterns — copy-paste templates

Read this file before writing the SVG in the compose step (Step 3) of `../SKILL.md`. It holds the parameterised SVG / CSS templates only; the rules they implement — and every `§Section` cited below that is not a `§Pattern` of this file — live in `../SKILL.md`. `examples/…` paths are relative to the skill directory. Names such as `X`, `Y`, `W`, `A`, `B`, `cx`, `yc`, `Xb`, `H`, `V` are placeholders: substitute numbers.

## Contents

| Template | Use it for |
|---|---|
| Font link | the `<head>` line that loads Inter (already in every preset) |
| Node · Node with sublabel · Multi-line content card | every box: 60px single line, 80px title + sublabel, taller card |
| Forward arrow (horizontal) · Forward arrow (orthogonal elbow) | a plain edge, straight or with rounded corners |
| Shared trunk fan-out · Branch arcing off a through-line (tee) · Fan-in | 1 → N, a side branch off a continuing line, N → 1 |
| Bridge / hop crossover | an unavoidable crossing |
| Loop-back & dashed conditional (CSS-only) | return edges and optional / skip edges |
| Callout arrow | the single-elbow arrow from a callout box to a container |
| Edge label | a label offset from a horizontal or vertical segment |
| Marker defs | the three arrowhead `<marker>`s + their CSS — include all, unchanged |
| Container / group box | a plain or tinted dashed region box + its CSS |
| In-SVG Legend | the bottom-left legend with sequential item offsets |

## Pattern — Font link

```html
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet" />
```

## Pattern — Node (any role)

Every node carries its role's fill — plus a border where the theme gives that role one — via the role's class (defined in each preset's `<style>`). Default height 60px; widen for text, or grow taller for a content card.

```svg
<rect class="role-action" x="X" y="Y" width="W" height="60" rx="12" ry="12" />
<text class="node-label" x="X+W/2" y="Y+37" text-anchor="middle">label</text>
```

## Pattern — Node with sublabel (title + description)

```svg
<rect class="role-action" x="X" y="Y" width="W" height="80" rx="12" ry="12" />
<text class="node-label"    x="X+W/2" y="Y+33" text-anchor="middle">main label</text>
<text class="node-sublabel" x="X+W/2" y="Y+56" text-anchor="middle">brief description</text>
```

## Pattern — Multi-line content card (title + details + optional port)

A node whose HEIGHT grows to hold a bold title, one or more 14px detail lines, and an optional accent / port line (e.g. a service name + tech stack + port). Width stays text-driven (widest line); only height changes. Centre every line on the box's `cx`; stack detail lines ~30px apart; give the port line a little extra gap above it.

```svg
<!-- card: title + 3 details + 1 port; height 180 (box spans y = Y .. Y+180) -->
<rect class="role-action" x="X" y="Y" width="W" height="180" rx="12" ry="12" />
<text class="node-label"  x="X+W/2" y="Y+42"  text-anchor="middle">Frontend</text>
<text class="node-detail" x="X+W/2" y="Y+72"  text-anchor="middle">React</text>
<text class="node-detail" x="X+W/2" y="Y+102" text-anchor="middle">TypeScript</text>
<text class="node-detail" x="X+W/2" y="Y+132" text-anchor="middle">Tailwind CSS</text>
<text class="node-port"   x="X+W/2" y="Y+166" text-anchor="middle">:3000</text>
```

CSS: `.node-detail { font-weight:500; font-size:14px; fill:var(--label-text); }` · `.node-port { font-weight:600; font-size:14px; fill:var(--agent-stroke); }` (port in an accent color).

Height ≈ `24 (top) + 28 (title) + 30 × n_detail + (34 if a port line) + 20 (bottom)`. Cards can take any role color (give each its own role class). When several cards share a row, centre them ALL on the shared arrow line — equal heights line up, differing heights are fine too. See `examples/content-card.svg` (a 60px node feeding a cyan Frontend and an emerald Backend card, same size).

## Pattern — Forward arrow (horizontal)

`A` = source-edge x; `B` = destination-edge x. Line endpoint at `B − 14`; triangle fills the 14px gap so apex lands exactly on `B`.

```svg
<line class="flow-arrow" x1="A" y1="Y" x2="(B-14)" y2="Y" marker-end="url(#arrow-flow)" />
```

## Pattern — Forward arrow (orthogonal elbow, down→right→down)

`y2` = destination top-edge y. Final line segment ends at `y2 − 14`; triangle apex lands on `y2`.

```svg
<path class="flow-arrow"
      d="M x1,y1
         L x1,(yc-12) Q x1,yc (x1+12),yc
         L (x2-12),yc Q x2,yc x2,(yc+12)
         L x2,(y2-14)"
      marker-end="url(#arrow-flow)" />
```

## Pattern — Shared trunk fan-out (1 source → 2 targets, SYMMETRIC Y — ARCED split)

Stem drops from the source center, then splits into mirror-image branches to two targets straddling `cx` (`cxL = cx−D`, `cxR = cx+D`). `yc = y_bottom+30` is the split channel; `target_top` is the targets' shared top-edge y. The stem stops **12px short** of `yc`; each branch **arcs out** of it with a quarter-arc (the same `Q` as a corner), so the fork is rounded — not a hard T. Segments stay orthogonal throughout.

```svg
<!-- shared stem stops 12px ABOVE the split channel -->
<line class="flow-arrow" x1="cx" y1="y_bottom" x2="cx" y2="(yc-12)" />
<!-- left branch: arc OUT of the stem (down→left), run, then arc down into the target -->
<path class="flow-arrow"
      d="M cx,(yc-12) Q cx,yc (cx-12),yc L (cxL+12),yc Q cxL,yc cxL,(yc+12) L cxL,(target_top-14)"
      marker-end="url(#arrow-flow)" />
<!-- right branch (mirror of left) -->
<path class="flow-arrow"
      d="M cx,(yc-12) Q cx,yc (cx+12),yc L (cxR-12),yc Q cxR,yc cxR,(yc+12) L cxR,(target_top-14)"
      marker-end="url(#arrow-flow)" />
```

The two `Q cx,yc …` arcs at the split mirror each other (left curves to `(cx−12,yc)`, right to `(cx+12,yc)`), so the stem fans open symmetrically. See `examples/fan-in-out.svg` (the M → X / Y fan-out).

## Pattern — Branch arcing off a through-line (tee)

A line that CONTINUES to its own target while also spawning a side branch (e.g. a main line A → C that also branches down to B). The through-line is drawn straight; the branch **arcs out of it** at `x=Xb` with a quarter-arc, then turns to its target — same rounded-fork principle as the Y, applied to one branch off a continuing line.

```svg
<!-- through-line continues STRAIGHT to its own target -->
<path class="flow-arrow" d="M x_start,H L … (its target)" marker-end="url(#arrow-flow)" />
<!-- branch peels off at x=Xb, arcing from the line down to a target below -->
<path class="flow-arrow"
      d="M (Xb-12),H Q Xb,H Xb,(H+12) L Xb,(target_top-14)"
      marker-end="url(#arrow-flow)" />
```

The branch starts 12px before `Xb` on the through-line and arcs down at `Xb`; the through-line keeps going straight past it. See `examples/fan-in-out.svg` (the P → Q line branching down to R / S).

## Pattern — Fan-in (N sources → 1 target, INDEPENDENT arrows — NOT a Y)

Each source draws its OWN arrow into the target; never merge sources into a shared stem before the target. Two stacked sources to the left of a node typically route horizontally then elbow into the node's top and bottom (or its upper / lower left edge) as two separate lines — see `examples/fan-in-out.svg` (A / B / C → M).

`examples/fan-in-out.svg` renders all three: a fan-IN (A / B / C → M, three independent arrows), a fan-OUT (M → X / Y, one symmetric Y trunk with an ARCED split), and a fan-out off a through-line (TWO independent branches arc off P → Q, one to R and one to S — not one stem that splits).

## Pattern — Bridge / hop crossover (the ONLY allowed arc besides corners)

When a horizontal edge at `y=H` must cross a vertical edge at `x=V` and you can't reroute, the horizontal line hops over with a small semicircular bump (radius `r=8`, arcing UP toward smaller y). Draw the hopping line LAST so it sits on top of the line it crosses.

```svg
<!-- left→right horizontal hopping the vertical at x=V; bump arcs upward (−y) -->
<path class="flow-arrow"
      d="M x_start,H
         L (V-8),H A 8 8 0 0 1 (V+8),H
         L x_end,H"
      marker-end="url(#arrow-flow)" />
```

`A 8 8 0 0 1` = radius-8 arc, `sweep-flag=1` lifts the midpoint ≈8px above the line and lands back on `y=H` at `x=V+8`. For a RIGHT→LEFT line, flip the sweep flag to `A 8 8 0 0 0` so the bump still arcs up. The vertical line it crosses is drawn normally (straight) — only the hopping line carries the arc.

See `examples/bridge-crossover.svg` for a rendered example: a central vertical `E → F` with two horizontals hopping over it — `A → B` solid and `C → D` dashed (the hop arc works for both stroke styles).

## Pattern — Loop-back & dashed conditional (CSS-only)

Path geometry follows §Routing Rules; only the class + marker change.

- Loop-back: `class="loopback-arrow"` + `marker-end="url(#arrow-loopback)"`. CSS: `stroke: var(--flow-loopback); stroke-width: 5; fill: none; stroke-linecap: round; stroke-linejoin: round;`
- Dashed conditional: `class="flow-arrow dashed"`. CSS: `.flow-arrow.dashed { stroke-width: 3; stroke-dasharray: 7 5; }`

## Pattern — Callout arrow (single-elbow RIGHT→UP)

Start at callout right-center, bend once at `(container_cx, callout_cy)`, end at `container_bottom − 14` (so triangle tip lands on container bottom edge).

```svg
<path class="callout-arrow"
      d="M callout_right,callout_cy
         L (container_cx - 12),callout_cy Q container_cx,callout_cy container_cx,(callout_cy - 12)
         L container_cx,(container_bottom - 14)"
      marker-end="url(#arrow-callout)" />
```

CSS: `.callout-arrow { stroke: var(--callout-stroke); stroke-width: 3; fill: none; stroke-dasharray: 7 5; stroke-linecap: round; stroke-linejoin: round; }`

See `examples/dark.svg` — callout box → single-elbow dashed arrow up to the container's bottom-center.

## Pattern — Edge label (offset from line, centered, NO background)

```svg
<!-- For horizontal segment: position 14px ABOVE the arrow -->
<g transform="translate(MIDPOINT_X, ARROW_Y - 14)">
  <text class="edge-label" text-anchor="middle" y="4">label text</text>
</g>

<!-- For vertical segment: text-anchor=start, position 6px RIGHT of arrow -->
<g transform="translate(ARROW_X + 6, MIDPOINT_Y)">
  <text class="edge-label" text-anchor="start" y="4">label text</text>
</g>
```

No `<rect>` background — the offset keeps the label clear of the line, and the text reads off the solid `var(--bg)` card; an opaque cutout would punch a hole in any nearby stroke (§Edge labels). See `examples/bridge-crossover.svg` — the `hops over` label sits offset above the long left segment of the hopping edge.

## Pattern — Marker defs (3 markers; include all)

```svg
<defs>
  <marker id="arrow-flow" viewBox="0 0 14 12" refX="0" refY="6"
          markerWidth="14" markerHeight="12"
          markerUnits="userSpaceOnUse" orient="auto">
    <path d="M 0 0 L 14 6 L 0 12 z" />
  </marker>
  <marker id="arrow-loopback" viewBox="0 0 14 12" refX="0" refY="6"
          markerWidth="14" markerHeight="12"
          markerUnits="userSpaceOnUse" orient="auto">
    <path d="M 0 0 L 14 6 L 0 12 z" />
  </marker>
  <marker id="arrow-callout" viewBox="0 0 14 12" refX="0" refY="6"
          markerWidth="14" markerHeight="12"
          markerUnits="userSpaceOnUse" orient="auto">
    <path d="M 0 0 L 14 6 L 0 12 z" />
  </marker>
</defs>
```

CSS:
```css
#arrow-flow     path { fill: var(--flow-line); }
#arrow-loopback path { fill: var(--flow-loopback); }
#arrow-callout  path { fill: var(--callout-stroke); }
```

## Pattern — Container / group box (plain or tinted)

When and how to use a group box, its fit, label and loop-back rules: `../SKILL.md` §Container / group box. Tint values: §Group / region box tints.

```svg
<!-- plain (grey, no fill) -->
<g class="container">
  <rect class="container-box" x="..." y="..." rx="20" />
  <rect class="container-gap" x="..." y="..." />          <!-- breaks the dashed border behind the label -->
  <text class="container-label" ...>agentic loop</text>
</g>

<!-- tinted region (pick a §Group / region box tint; here dark "blue") -->
<g class="container">
  <rect x="X" y="Y" width="W" height="H" rx="20"
        fill="rgba(59,130,246,0.07)" stroke="#3B82F6" stroke-width="2" stroke-dasharray="6 6" />
  <rect class="container-gap" x="..." y="..." />
  <text class="container-label" x="cx" y="..." text-anchor="middle" fill="#3B82F6">cross-model review</text>
</g>
```

CSS (plain variant):
```css
.container-box   { fill: none; stroke: var(--container); stroke-width: 2; stroke-dasharray: 6 6; }
.container-gap   { fill: var(--bg); }
.container-label { font-weight: 500; font-size: 16px; fill: var(--container-lbl); }
```

## Pattern — In-SVG Legend (bottom-left, project-aware labels)

Place at the bottom-left. Label each swatch in the project's domain vocabulary, NOT the generic role token — e.g. `agent` → "user" (humans) / "service" (microservices); `data` → "log" / "queue" / "database"; `action` → "command" / "step" / "process". Include ONLY the roles that actually appear.

**Lay items out SEQUENTIALLY by text width — NEVER a fixed per-item pitch.** Each item occupies `swatch(22) + gap(8) + text_width`; the next item's `x` = previous item's right edge **+ ≥24px**. A hardcoded pitch (every item at +100, +120 …) silently overlaps once a label is long or at 18px — the next swatch lands under the previous label. Compute each `x` from the running total; `text_width` is the §Typography — Text-width estimate (**character-class sum**, not a flat `chars × 10`). The inter-item gap here is exact, so a crude flat estimate over-reserves narrow / space-heavy labels and renders **visibly uneven gaps** — use the class sum.

```svg
<g class="legend" transform="translate(50, LEGEND_Y)">
  <!-- Repeat for each role actually used; pick a domain-appropriate label.
       item x = prev_x + 22 + 8 + ceil(prev_text_width) + 24 -->
  <g transform="translate(0, 0)">
    <rect width="22" height="12" rx="3" fill="var(--action-fill)" />
    <text x="30" y="10" class="legend-label">skills</text>
  </g>
  <g transform="translate(99, 0)">   <!-- 0 + 30 + ("skills" ≈ 45 via class sum: s·k·s=10×3, i·l·l=5×3) + 24 = 99 -->
    <rect width="22" height="12" rx="3" fill="var(--data-fill)" stroke="var(--data-stroke)" stroke-width="1.2" />
    <text x="30" y="10" class="legend-label">log</text>
  </g>
</g>
```

See `examples/dark.svg` — `terminal / action / callout` at `0 / 135 / 250`, each gap ≥24px regardless of label length.
