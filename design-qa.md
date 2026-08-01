# Design QA — Web Serial Workbench

## Comparison target

- Source visual truth: `/Users/yuting/.codex/generated_images/019f25fa-8396-7051-ad67-21d5c1d5c07d/exec-f749771a-0e81-4f3e-b870-06563a6a82cb.png`
- Browser-rendered implementation: `.codex-audit/05-workbench-demo.png`
- Full-view comparison: `.codex-audit/07-final-design-comparison.png`
- Desktop viewport: `1440 × 1024` CSS px, device scale factor `1`.
- Source dimensions: `1487 × 1058` px. Implementation dimensions: `1440 × 1024` px.
- Normalization: both images were proportionally reduced to fit equal `720 × 512`
  comparison regions; no browser chrome or device frame was included.
- State: source shows a connected, running-style example; implementation shows
  Demo mode after a local simulated reading. Demo mode sends no serial commands.

## Findings

- [P3] The source leaves more unused space below the compact right-side controls.
  The implementation instead keeps the safety notice directly below Start and
  Stop. This is intentional: the notice must remain available before an
  operator starts a temperature program.
- [P3] The selected visual uses a saturated red Stop button even in its example
  state. The implementation mutes Start and Stop until the browser is connected
  or in Demo mode. This is intentional safety behavior, not visual drift.

## Required fidelity surfaces

- Fonts and typography: retained the existing Inter/system sans stack and the
  ETC Lab hierarchy; the layout now uses one clear label, value, and action
  scale rather than multiple competing card headings.
- Spacing and layout rhythm: matched the selected two-column workbench and
  compact bottom utility row. The first comparison showed the desktop content
  was artificially capped at 1240 px; the shell was expanded to 1400 px at the
  1440 px viewport.
- Colors and visual tokens: retained the existing teal, pale blue-gray, green,
  and red semantic tokens. Connection and Stop retain distinct state colors.
- Image quality and asset fidelity: the supplied ETC Lab raster logo is used
  unchanged. No generated or handcrafted visible assets were added.
- Copy and content: removed redundant mode and browser-requirement blocks.
  Required safety copy, control labels, live status, and local-data disclosure
  remain visible.

## Comparison history

1. Initial implementation screenshot: `.codex-audit/02-workbench-layout.png`.
   Finding: [P1] the 1240 px desktop-width cap made the workbench materially
   smaller than the selected desktop layout. Fix: increased the shell maximum
   width to 1440 px.
2. Post-fix screenshot: `.codex-audit/05-workbench-demo.png`. The workbench
   fills the desktop width, keeps the compact two-column hierarchy, preserves
   the visible Stop action, and has no actionable P0/P1/P2 visual issues.

## Interaction and responsive checks

- Demo mode was started from the redesigned bottom utility row. It displayed a
  simulated temperature, updated the chart, and enabled Start and Stop.
- No console errors were present in this fresh Demo-mode check.
- At `390 × 844`, the workbench became a single column without horizontal
  overflow. The bottom logging row wrapped rather than clipping controls.

## Final result

passed
