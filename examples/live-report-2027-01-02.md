# ScreenAudit — first live model report (2 Jan 2027)

Real model output, not a sample. Run from the public demo
(https://mbolang30.github.io/screenaudit-agent/) on
`examples/broken-ui.png`, model `nvidia/Nemotron-3.5-Super-VL` called
directly on Nebius Token Factory
(`https://api.tokenfactory.nebius.com/v1/chat/completions`).
Tokens: 882 in / 3328 out. Account balance displayed $25.00 before and
after (sub-cent usage not yet reflected); no card on file.

## Summary (model wording)

The interface displays a product selection page with pricing tiers and a
checkout button. Notable defects include a truncated main heading, an
overlapping promotional badge on the primary CTA, and undersized quantity
adjustment buttons.

## Issues

- 0 critical, 2 high, 1 medium, 0 low.
- HIGH (overlap): red "-30% TODAY" badge overlaps the "Checkout now" button.
- HIGH (clipping): heading "Wireless Noise-Cancelli" is truncated.
- MEDIUM (touch-target): quantity "-" and "+" buttons are too small.

## Honest coverage note

The example screenshot contains five intentional defects. This first live
run caught three (overlap, clipped heading, touch targets) and missed two
(low-contrast body text, misaligned price cards). Report-quality work is
roadmap item 2 in the README; this file records the unedited first result
so judges can compare it with the labelled `sample-report.json`.
