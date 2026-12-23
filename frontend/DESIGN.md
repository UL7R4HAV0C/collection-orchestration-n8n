---
name: Collections Dashboard
description: An Indian railway line and station board for tracking bounced-EMI cases and the points where a person must decide.
colors:
  green-900: "#073b32"
  green-800: "#0a4a3f"
  green-700: "#0b6150"
  green-600: "#4a8f7e"
  mint: "#9ddcc9"
  green-100: "#dcece6"
  yellow: "#ffc91f"
  yellow-deep: "#f0b400"
  ink: "#10231e"
  ink-soft: "#465a53"
  ground: "#e6edea"
  panel: "#fcfefd"
  rule: "#c2d0ca"
  red: "#a9201a"
  red-tint: "#fbe5e2"
typography:
  display:
    fontFamily: "Anek Latin Variable, Anek Devanagari Variable, system-ui, sans-serif"
    fontSize: "2.25rem"
    fontWeight: 640
    lineHeight: 1.12
    letterSpacing: "-0.012em"
  headline:
    fontFamily: "Anek Latin Variable, Anek Devanagari Variable, system-ui, sans-serif"
    fontSize: "1.625rem"
    fontWeight: 640
    lineHeight: 1.12
  title:
    fontFamily: "Anek Latin Variable, Anek Devanagari Variable, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 640
    lineHeight: 1.12
  body:
    fontFamily: "Anek Latin Variable, Anek Devanagari Variable, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Anek Latin Variable, Anek Devanagari Variable, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 600
    lineHeight: 1.45
rounded:
  none: "0"
  round: "50%"
spacing:
  xs: "0.35rem"
  sm: "0.75rem"
  md: "1rem"
  lg: "1.5rem"
  xl: "2rem"
  gutter: "clamp(1rem, 3vw, 2.5rem)"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "#ffffff"
    rounded: "{rounded.none}"
    padding: "0.4rem 1.1rem"
    height: "2.75rem"
  button-primary-hover:
    backgroundColor: "{colors.green-800}"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    height: "2.75rem"
  button-disabled:
    backgroundColor: "#d3dcd8"
    textColor: "#53655f"
  masthead:
    backgroundColor: "{colors.green-900}"
    textColor: "#ffffff"
  station-board:
    backgroundColor: "{colors.yellow}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "1.35rem 1.75rem"
  panel:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "1.35rem 1.75rem"
  input:
    backgroundColor: "#ffffff"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0.4rem 0.8rem"
    height: "2.75rem"
  count-badge:
    backgroundColor: "{colors.yellow}"
    textColor: "{colors.ink}"
    padding: "0.05rem 0.4rem"
  note:
    backgroundColor: "{colors.green-100}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0.75rem 1rem"
  note-bad:
    backgroundColor: "{colors.red-tint}"
    textColor: "#7d1510"
---

# Design System: Collections Dashboard

## Overview

**Creative North Star: "The Station Board"**

Every case travels one railway line, and the screen shouts only where a person must act. The world is an Indian railway: a bottle-green band carries the line, round stops sit on a mint track, cases appear as coach marks, and square-cornered enamel panels hold the detail. Where a human decision is owed, a station-board yellow field with black lettering and a black keyline takes over. Yellow means "a person is needed" and nothing else.

The mood is plain, legible and civic: daylight office screens, large tap targets, no decoration that does not carry state. The system refuses the grey sidebar and the metric-card dashboard. Every radius is zero except the round stops and tag dots, which are the railway's own circles.

Anek Latin is paired with Anek Devanagari so the customer's Hindi words render in the same voice as the staff interface.

**Key Characteristics:**
- Bottle green is the structure; yellow is reserved for attention.
- Square corners, flat surfaces, black keylines, almost no shadow.
- Round dots and 3px rings as the only curved forms.
- One variable family, weight 640 for every heading and signal.
- Tabular numerals throughout; amounts and counts align.

## Colors

A deep green railway palette on a pale green-grey ground, with a single yellow signal and one red for failure.

### Primary
- **Bottle Green** (#073b32, `green-900`): masthead and the full-width band that carries the line.
- **Signal Green** (#0b6150, `green-700`): links, focus ring, selection, checked states, completed tags, active run row.
- **Cutting Green** (#0a4a3f, `green-800`): hover on the masthead nav and primary button.
- **Ballast Green** (#4a8f7e, `green-600`): track and ring of stops ahead and current.
- **Mint Track** (#9ddcc9, `mint`): the line itself, passed stops, secondary text on green.

### Secondary
- **Station Board Yellow** (#ffc91f, `yellow`): the board, waiting coaches, the count badge, "calls a person" markers.
- **Board Amber** (#f0b400, `yellow-deep`): focus outline on dark surfaces only.

### Neutral
- **Signal Ink** (#10231e, `ink`): body text, primary button, table header rule, board keyline.
- **Soft Ink** (#465a53, `ink-soft`): secondary text, labels, table headers.
- **Platform Ground** (#e6edea, `ground`): page background and the quoted bank-message well.
- **Enamel Panel** (#fcfefd, `panel`): panels and dialogs.
- **Fine Rule** (#c2d0ca, `rule`) and **Row Tint** (#dcece6, `green-100`): hairlines, row hover, informational notes.

### Error
- **Failure Red** (#a9201a, `red`) with **Red Tint** (#fbe5e2): failed steps, invalid fields, high-priority marks, error notes.

### Named Rules
**The Yellow Means A Person Rule.** Yellow appears only where a human must act or is waiting. Never use it for decoration, success or branding.
**The Green Carries Structure Rule.** Green defines chrome, links and progress; it never signals urgency.

## Typography

**Display / Body / Label Fonts:** Anek Latin Variable with Anek Devanagari Variable, then system-ui. One condensed-leaning variable family; headings use `font-stretch: 92%` at weight 640, brand and stop names reset to 100%.

### Hierarchy
- **Display** (640, 2.25rem, 1.12, -0.012em; 1.875rem on phones): page titles and case amounts.
- **Headline** (640, 1.625rem, 1.12): section headings in panels.
- **Title** (640, 1.25rem, 1.12): stop names, brand, dialog subheads.
- **Body** (400, 1.0625rem, 1.45, max 70ch): default; tabular numerals on.
- **Label** (600, 0.9375rem): table headers, field help, sub-lines, figure captions.
- The customer's quoted words run 1.3 to 1.65rem at weight 500, 34ch measure, line-height 1.6 for Hindi.

## Layout

Page content sits in a 100rem column with a fluid gutter of `clamp(1rem, 3vw, 2.5rem)` and 2rem top, 5rem bottom padding. The green band bleeds to window edges through a 100vw border-image and pulls up under the masthead. Home stacks band, then board, then panels with 1.5rem gaps. The case page is a two-column body (fluid plus 19 to 25rem sticky side) at 1.5rem gap; the run view splits into two equal columns. Rhythm is 0.35, 0.75, 1, 1.5, 2rem.

Breakpoints: 72rem collapses the board rows; 64rem single-columns case, focus and run layouts and moves the decision side first; 56rem turns the horizontal line vertical; 40rem hides freshness, turns tables into tap cards and makes board buttons full width. Minimum width 320px.

## Elevation & Depth

Flat. Depth comes from tonal layering (ground, panel, band) and black or green keylines, not shadows. Only floating layers lift.

**Shadow Vocabulary**
- Select list: `0 10px 24px rgb(7 59 50 / 0.2)` with a 1.5px ink border.
- Dialog: `0 24px 60px rgb(7 38 32 / 0.35)` over a `rgb(7 38 32 / 0.62)` scrim.
- Selected stop: a double ring, 4px green then 8px white, not a blur.

**The Flat Until Floating Rule.** Static surfaces carry no shadow; only menus and dialogs may.

## Shapes

Radius is `0` everywhere through one token. The only curves are stops (34px dots, 24px on phones, 6px mint border) and the tag dots (0.7rem, 3px ring). Coach marks are 22 by 14px rectangles. Borders: 2px ink on buttons and table-header rules, 1.5px on inputs, 1px rules between rows, a 2px ink keyline inset 8px inside the board.

## Components

### Buttons
Heavy enamel plaques. Primary is ink fill, white text, 2px ink border, 2.75rem minimum height, weight 600; hover turns green-800, active drops 1px. Quiet is transparent with an ink outline and inverts on hover. Disabled is flat grey-green (#d3dcd8) with not-allowed cursor. Inside the board the button stays black on yellow.

### The Line (signature)
A grid of four stops plus a terminal. Mint 10px track; round stops with a 6px mint ring; passed stops fill mint; waiting stops fill yellow; the selected stop gets a double ring and a 4px underline on its name. Coaches under each stop are 22 by 14px marks, yellow when waiting. Below 56rem it runs vertically.

### Station Board (signature)
Yellow field, ink text, inset 2px black keyline. Rows are a six-column grid (task in 640 weight at 1.125rem, case, reason, figures, lateness, one black button) separated by 32% ink hairlines.

### Masthead and Navigation
Green-900 bar, white brand, nav links in pale green with a 5px bottom border that turns white when active. A yellow count badge marks items needing people. Freshness text sits right.

### Panels and Tables
Enamel panel, no border. Tables use a 2px ink header rule, 1px rule rows, green-100 hover, right-aligned numerals, sortable header buttons.

### Tags
Inline text with a round marker: open ring, filled green when done, yellow with ink ring when it calls a person.

### Inputs and Select
White, 1.5px #71857d border (ink on hover or on the board), 2.75rem tall, red 2px border when invalid with a red problem line beneath. The Radix select list is a white ink-bordered panel with green-700 highlighted item.

### Notes and Dialog
Notes are green-100 (or red-tint when bad) blocks with an icon. The dialog is a 33rem enamel panel, actions right-aligned, and names who will be contacted before confirming.

### Loading and Focus
Skeletons shimmer in pale green; focus is a 3px green-700 outline, offset 2px (amber on dark).

## Do's and Don'ts

### Do:
- **Do** use yellow (#ffc91f) only where a person must act or a case waits for one.
- **Do** keep every radius at `0` except stops and tag dots at 50%.
- **Do** use weight 640 for headings and signals and tabular numerals for all figures.
- **Do** keep tap targets at least 2.75rem tall.
- **Do** show Hindi text in Anek Devanagari with line-height 1.6.
- **Do** keep a 3px green-700 focus outline, switching to #f0b400 on green surfaces.
- **Do** keep reduced-motion support: animations collapse to 0.01ms.
- **Do** name who an action will contact inside its dialog.

### Don't:
- **Don't** add a grey sidebar or metric-card grid.
- **Don't** put shadows on static panels or the board.
- **Don't** convey state by colour alone; pair it with the ring, icon or label.
- **Don't** use yellow for success, decoration or branding.
- **Don't** claim a message was delivered when the data does not prove it.
