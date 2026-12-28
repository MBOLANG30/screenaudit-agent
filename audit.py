#!/usr/bin/env python3
"""ScreenAudit Agent — visual UI audit powered by Nebius Token Factory.

Sends a UI screenshot directly to NVIDIA Nemotron 3.5 Super VL on Nebius
Token Factory (OpenAI-compatible API, direct runtime call — no third-party
router) and returns a structured report of layout, contrast/WCAG, overlap,
clipping, hierarchy, and touch-target issues for developers and QA.

Honesty rules baked in:
- No NEBIUS_API_KEY -> exits before any network call, $0 spent.
- `--sample` returns a clearly labelled sample report. It is NOT a live
  model result and says so in every output format.
- The API key is read from the environment only and never stored or printed.

Usage:
    python3 audit.py screenshot.png                 # live audit (needs key)
    python3 audit.py --url https://example.com/ui.png
    python3 audit.py --sample                       # labelled sample, offline
    python3 audit.py screenshot.png --format md --out report.md
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import os
import sys
import urllib.request

BASE_URL = os.environ.get("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1")
MODEL = os.environ.get("NEBIUS_MODEL", "nvidia/Nemotron-3.5-Super-VL")
MAX_IMAGE_BYTES = 10 * 1024 * 1024
SEVERITIES = ("critical", "high", "medium", "low")
CATEGORIES = (
    "layout", "contrast", "overlap", "clipping",
    "hierarchy", "touch-target", "typography", "other",
)

PROMPT = """You are ScreenAudit, a meticulous visual UI auditor for developers and QA.
Inspect the attached interface screenshot. Report only defects you can actually
see in the image; do not invent elements.

Check specifically for:
- layout breaks, misalignment, inconsistent spacing
- low text contrast (WCAG 2.2 AA: 4.5:1 normal text, 3:1 large text/UI)
- overlapping elements hiding content or controls
- clipped / truncated text
- unclear visual hierarchy (primary action not obvious)
- touch/click targets that look smaller than 44x44 px
- typography problems (tiny text, cramped line height)

Return ONLY valid JSON, no markdown fences, in exactly this shape:
{"summary": str,
 "issues": [{"severity": "critical|high|medium|low",
             "category": "layout|contrast|overlap|clipping|hierarchy|touch-target|typography|other",
             "location": str,
             "problem": str,
             "fix": str}]}
Order issues by severity, most severe first. "location" must say where in the
screenshot the issue is (e.g. "top-right header"). "fix" must be a concrete
change a developer can apply, with numbers where relevant (contrast ratio,
pixel size). If the UI looks clean, return an empty issues list and say so in
the summary."""


# ---------------------------------------------------------------- payload ---

def build_payload(image_bytes: bytes, mime: str, context: str | None = None) -> dict:
    """OpenAI-compatible chat payload for Token Factory (direct call)."""
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValueError(f"image too large: {len(image_bytes)} bytes (max {MAX_IMAGE_BYTES})")
    prompt = PROMPT
    if context:
        prompt += f"\n\nContext from the developer: {context}"
    b64 = base64.b64encode(image_bytes).decode()
    return {
        "model": MODEL,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url",
                 "image_url": {"url": f"data:{mime};base64,{b64}"}},
            ],
        }],
        "temperature": 0.2,
    }


# ---------------------------------------------------------------- parsing ---

def parse_report(text: str) -> dict:
    """Parse and validate the model's JSON report. Raises ValueError."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"model did not return valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("report must be a JSON object")
    summary = data.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("report.summary must be a non-empty string")
    issues = data.get("issues")
    if not isinstance(issues, list):
        raise ValueError("report.issues must be a list")
    normalized = []
    for i, issue in enumerate(issues):
        if not isinstance(issue, dict):
            raise ValueError(f"issues[{i}] must be an object")
        severity = str(issue.get("severity", "")).strip().lower()
        if severity not in SEVERITIES:
            raise ValueError(f"issues[{i}].severity {severity!r} not in {SEVERITIES}")
        category = str(issue.get("category", "other")).strip().lower()
        if category not in CATEGORIES:
            category = "other"
        entry = {"severity": severity, "category": category}
        for field in ("location", "problem", "fix"):
            value = issue.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"issues[{i}].{field} must be a non-empty string")
            entry[field] = value.strip()
        normalized.append(entry)
    order = {name: rank for rank, name in enumerate(SEVERITIES)}
    normalized.sort(key=lambda e: order[e["severity"]])
    return {"summary": summary.strip(), "issues": normalized}


def sample_report() -> dict:
    """A labelled sample so the UI/CLI can be tried offline.

    This is hand-written example output for examples/broken-ui.png.
    It is NOT produced by the model.
    """
    return {
        "sample": True,
        "model": MODEL,
        "summary": (
            "SAMPLE REPORT — hand-written example, not a live model result. "
            "The example screen has one critical overlap hiding the primary "
            "action, low-contrast body text, a clipped heading, and touch "
            "targets below 44px."
        ),
        "issues": [
            {"severity": "critical", "category": "overlap",
             "location": "bottom-right, over the checkout button",
             "problem": "A promotional badge overlaps the primary 'Checkout' button and hides part of its label.",
             "fix": "Move the badge above the button or add 16px clearance; keep the primary action fully visible and clickable."},
            {"severity": "high", "category": "contrast",
             "location": "product description paragraph",
             "problem": "Light grey text (#b5b5b5) on white is about 2.0:1 contrast, below WCAG AA 4.5:1.",
             "fix": "Darken body text to at least #595959 on white (7.0:1) or #767676 minimum (4.54:1)."},
            {"severity": "medium", "category": "clipping",
             "location": "page heading, top-left",
             "problem": "The heading is truncated mid-word by its fixed-width container.",
             "fix": "Let the heading wrap (remove fixed width / white-space: nowrap) or reduce font size on narrow screens."},
            {"severity": "medium", "category": "touch-target",
             "location": "quantity +/- controls",
             "problem": "The +/- buttons render at roughly 24x24px, below the 44x44px recommended target.",
             "fix": "Increase hit area to at least 44x44px with padding, keeping the visual glyph centered."},
            {"severity": "low", "category": "layout",
             "location": "price cards row",
             "problem": "Cards have uneven heights and misaligned baselines, making prices hard to compare.",
             "fix": "Use a grid with equal row heights and align price baselines; keep 16px gutters consistent."},
        ],
    }


# --------------------------------------------------------------- rendering ---

def _counts(report: dict) -> dict:
    counts = {name: 0 for name in SEVERITIES}
    for issue in report["issues"]:
        counts[issue["severity"]] += 1
    return counts


def render_markdown(report: dict) -> str:
    counts = _counts(report)
    lines = ["# ScreenAudit report", ""]
    if report.get("sample"):
        lines += ["> **SAMPLE** — hand-written example output, not a live model result.", ""]
    lines += [report["summary"], "",
              "Issues: " + ", ".join(f"{counts[s]} {s}" for s in SEVERITIES), ""]
    if not report["issues"]:
        lines.append("No issues found.")
    for issue in report["issues"]:
        lines += [
            f"## [{issue['severity'].upper()}] {issue['category']} — {issue['location']}",
            "",
            f"**Problem:** {issue['problem']}",
            "",
            f"**Fix:** {issue['fix']}",
            "",
        ]
    lines.append(f"_Model: {report.get('model', MODEL)} via Nebius Token Factory (direct call)._")
    return "\n".join(lines) + "\n"


def render_html(report: dict) -> str:
    counts = _counts(report)
    esc = html.escape
    banner = ('<p class="sample"><strong>SAMPLE</strong> — hand-written example '
              'output, not a live model result.</p>') if report.get("sample") else ""
    rows = "".join(
        f'<tr><td class="sev sev-{esc(i["severity"])}">{esc(i["severity"])}</td>'
        f'<td>{esc(i["category"])}</td><td>{esc(i["location"])}</td>'
        f'<td>{esc(i["problem"])}</td><td>{esc(i["fix"])}</td></tr>'
        for i in report["issues"]
    ) or '<tr><td colspan="5">No issues found.</td></tr>'
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>ScreenAudit report</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;color:#111}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ccc;padding:.5rem;text-align:left;vertical-align:top}}
.sev{{font-weight:700;text-transform:uppercase}}.sev-critical{{color:#b00020}}.sev-high{{color:#d35400}}
.sev-medium{{color:#9a6b00}}.sev-low{{color:#555}}.sample{{background:#fff3cd;padding:.75rem;border:1px solid #e0c36a}}</style>
</head><body><h1>ScreenAudit report</h1>{banner}
<p>{esc(report['summary'])}</p>
<p>Issues: {', '.join(f'{counts[s]} {s}' for s in SEVERITIES)}</p>
<table><thead><tr><th>Severity</th><th>Category</th><th>Location</th><th>Problem</th><th>Fix</th></tr></thead>
<tbody>{rows}</tbody></table>
<p><em>Model: {esc(str(report.get('model', MODEL)))} via Nebius Token Factory (direct call).</em></p>
</body></html>
"""


# ------------------------------------------------------------------- live ---

def audit_image(image_bytes: bytes, mime: str, context: str | None = None,
                api_key: str | None = None) -> dict:
    """One direct Token Factory call. No key -> raise before any network use."""
    key = api_key or os.environ.get("NEBIUS_API_KEY")
    if not key:
        raise SystemExit(
            "NEBIUS_API_KEY not set — Builder Program credits are still "
            "pending, so no live call was made and $0 was spent. "
            "Try `python3 audit.py --sample` for the labelled sample report.")
    payload = build_payload(image_bytes, mime, context)
    req = urllib.request.Request(
        f"{BASE_URL.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read())
    report = parse_report(data["choices"][0]["message"]["content"])
    report["sample"] = False
    report["model"] = data.get("model") or MODEL
    report["usage"] = data.get("usage")
    return report


def load_image(path: str | None, url: str | None) -> tuple[bytes, str]:
    if url:
        req = urllib.request.Request(url, headers={"User-Agent": "ScreenAudit/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            mime = (resp.headers.get_content_type() or "image/png")
            data = resp.read(MAX_IMAGE_BYTES + 1)
        if not mime.startswith("image/"):
            raise SystemExit(f"URL did not return an image (content-type {mime})")
        return data, mime
    mime = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as fh:
        return fh.read(), mime


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ScreenAudit Agent — visual UI audit via Nebius Token Factory")
    parser.add_argument("image", nargs="?", help="screenshot file (png/jpg/webp)")
    parser.add_argument("--url", help="screenshot image URL instead of a file")
    parser.add_argument("--sample", action="store_true",
                        help="print the labelled sample report (offline, $0)")
    parser.add_argument("--context", help="extra context for the auditor, e.g. 'mobile checkout screen'")
    parser.add_argument("--format", choices=("json", "md", "html"), default="json")
    parser.add_argument("--out", help="write output to this file instead of stdout")
    args = parser.parse_args(argv)

    if args.sample:
        report = sample_report()
    else:
        if not args.image and not args.url:
            parser.error("give a screenshot file, --url, or --sample")
        image_bytes, mime = load_image(args.image, args.url)
        report = audit_image(image_bytes, mime, context=args.context)

    rendered = {"json": lambda: json.dumps(report, indent=2),
                "md": lambda: render_markdown(report),
                "html": lambda: render_html(report)}[args.format]()
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(rendered if rendered.endswith("\n") else rendered + "\n")
        print(f"wrote {args.out}")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
