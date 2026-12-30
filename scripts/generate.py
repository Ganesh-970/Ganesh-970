#!/usr/bin/env python3
"""
Minimalist Animated GitHub Profile README SVG Generator (Zero Dependencies)

Design philosophy: calm, editorial, Swiss/Linear restraint.
  - Matte surfaces + 1px hairline borders + generous whitespace (860px grid)
  - Single restrained accent family per theme (zero rainbow neon)
  - Pure declarative SMIL motion: one-shot entrance reveals (fill="freeze")
    and slow, quiet ambient drifts (12s-22s). Frames and text stay completely still.

Sections generated:
  - hero.svg          Editorial header with quiet dot matrix & one-shot tagline reveal
  - stats.svg         4-column hairline KPI strip + calm 4px language bar
  - projects.svg      2x2 minimalist bento project grid (inspired by demo-gitskins)
  - project-1..N.svg  Minimal horizontal editorial cards with fine hairline glyphs
  - activity.svg      52x7 contribution heatmap with slow subtle ambient wave
  - skills.svg        Swiss typographic stack index (hairline rows, zero blinking pills)
  - terminal.svg      Quiet matte terminal with staggered one-shot reveal
  - footer.svg        Single-hairline closing band with calm drifting sine wave

Usage:
  py scripts/generate.py
  py scripts/generate.py --theme aurora
  py scripts/generate.py --username octocat --fetch --all-themes
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Muted, authentic language tones
# ---------------------------------------------------------------------------

LANG_COLORS: dict[str, str] = {
    "Python": "#6d8fb0",
    "TypeScript": "#5b89c4",
    "JavaScript": "#c7b25e",
    "Rust": "#b88a72",
    "Go": "#5aa6b8",
    "C++": "#b5697e",
    "C": "#7a828c",
    "Java": "#a87e52",
    "Kotlin": "#8e7bb8",
    "Swift": "#c47360",
    "Ruby": "#9e5358",
    "PHP": "#7078a1",
    "Shell": "#7da86f",
    "HTML": "#b86b56",
    "CSS": "#786996",
    "Dockerfile": "#5f747d",
    "SQL": "#b59150",
    "Vue": "#62a384",
    "Svelte": "#c46850",
}

THEMES: dict[str, dict[str, Any]] = {
    "zinc": {
        "label": "Zinc Mono",
        "bg": "#09090b",
        "surface": "#0e0e11",
        "inset": "#131317",
        "border": "#222228",
        "border_subtle": "#1b1b20",
        "text": "#f4f4f5",
        "muted": "#a1a1aa",
        "subtle": "#71717a",
        "accent": "#e4e4e7",
        "accent_soft": "#3f3f46",
        "status": "#10b981",
        "dot": "#52525b",
        "heat": ["#16161a", "#26262e", "#3f3f4a", "#71717a", "#d4d4d8"],
        "is_adaptive": False,
    },
    "aurora": {
        "label": "Aurora Teal",
        "bg": "#071413",
        "surface": "#0a1c1a",
        "inset": "#0e2623",
        "border": "#1b3d39",
        "border_subtle": "#14302c",
        "text": "#e6f5f2",
        "muted": "#8bb5ae",
        "subtle": "#547c76",
        "accent": "#2dd4bf",
        "accent_soft": "#164e47",
        "status": "#2dd4bf",
        "dot": "#27665e",
        "heat": ["#0f2421", "#14403b", "#1a635a", "#219688", "#2dd4bf"],
        "is_adaptive": False,
    },
    "slate": {
        "label": "Slate Dark",
        "bg": "#0d1117",
        "surface": "#11161d",
        "inset": "#161b22",
        "border": "#262c36",
        "border_subtle": "#1d232c",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "subtle": "#616a75",
        "accent": "#7aa2f7",
        "accent_soft": "#243554",
        "status": "#3fb950",
        "dot": "#3a4452",
        "heat": ["#161b22", "#1e2e4a", "#2a4575", "#476eb0", "#7aa2f7"],
        "is_adaptive": False,
    },
    "paper": {
        "label": "Paper (Adaptive)",
        "bg": "#0a0a0b",
        "surface": "#101012",
        "inset": "#16161a",
        "border": "#26262b",
        "border_subtle": "#1d1d22",
        "text": "#f4f4f5",
        "muted": "#a1a1aa",
        "subtle": "#71717a",
        "accent": "#d4d4d8",
        "accent_soft": "#3f3f46",
        "status": "#16a34a",
        "dot": "#52525b",
        "heat": ["#16161a", "#27272e", "#464652", "#787885", "#e4e4e7"],
        "is_adaptive": True,
    },
}

DEFAULT_MOTIFS = ["rings", "line", "orbit", "cursor", "nodes", "grid"]

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def fmt_num(n: int | float) -> str:
    try:
        n = int(n)
    except (TypeError, ValueError):
        return str(n)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 10_000:
        return f"{n / 1_000:.1f}k"
    return f"{n:,}"


def wrap_text(text: str, max_chars: int = 72, max_lines: int = 2) -> list[str]:
    words = (text or "").strip().split()
    if not words:
        return ["Open-source project on GitHub."]
    lines: list[str] = []
    cur = ""
    for w in words:
        candidate = f"{cur} {w}".strip() if cur else w
        if len(candidate) <= max_chars:
            cur = candidate
        else:
            lines.append(cur)
            cur = w
            if len(lines) == max_lines - 1:
                break
    consumed = sum(len(l.split()) for l in lines)
    rest = " ".join(words[consumed:]).strip()
    if rest:
        if len(rest) > max_chars:
            cut = rest[: max_chars - 1]
            if " " in cut and len(cut.rsplit(" ", 1)[0]) >= max_chars * 0.55:
                cut = cut.rsplit(" ", 1)[0]
            rest = cut.rstrip(" ,.;:-") + "…"
        lines.append(rest)
    return lines[:max_lines]


def human_date(iso_str: str) -> str:
    if not iso_str:
        return "Recently"
    try:
        if iso_str.endswith("Z"):
            iso_str = iso_str[:-1] + "+00:00"
        return dt.datetime.fromisoformat(iso_str).strftime("%b %d, %Y")
    except ValueError:
        return iso_str[:10]


def short_url(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", (url or "").strip()).rstrip("/")


def lang_color(name: str) -> str:
    return LANG_COLORS.get(name, "#71717a")


def adaptive_css(theme: dict[str, Any]) -> str:
    if not theme.get("is_adaptive"):
        return ""
    return """
      @media (prefers-color-scheme: light) {
        .m-bg { fill: #ffffff !important; }
        .m-surface { fill: #fafafa !important; }
        .m-inset { fill: #f4f4f5 !important; }
        .m-border { stroke: #e4e4e7 !important; }
        .m-border-sub { stroke: #ececef !important; }
        .m-text { fill: #18181b !important; }
        .m-muted { fill: #52525b !important; }
        .m-subtle { fill: #71717a !important; }
        .m-accent { fill: #18181b !important; }
        .m-accent-stroke { stroke: #18181b !important; }
        .m-dot { fill: #d4d4d8 !important; }
        .m-h0 { fill: #f0f0f2 !important; }
        .m-h1 { fill: #d4d4d8 !important; }
        .m-h2 { fill: #a1a1aa !important; }
        .m-h3 { fill: #52525b !important; }
        .m-h4 { fill: #18181b !important; }
      }
    """


def svg_defs_style(theme: dict[str, Any]) -> str:
    return f"""
    <style>
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
      {adaptive_css(theme)}
    </style>
    """


# ---------------------------------------------------------------------------
# Optional GitHub API Fetching (stdlib only)
# ---------------------------------------------------------------------------

def gh_request(url: str, token: str | None = None) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "minimal-readme-generator/2.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def gh_fetch_heatmap(username: str) -> list[int]:
    """Fetch public GitHub 52x7 contribution levels (0..4)."""
    url = f"https://github.com/users/{urllib.parse.quote(username)}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "minimal-readme-generator/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            page = resp.read().decode("utf-8", errors="ignore")
        levels = [int(m) for m in re.findall(r'data-level="([0-4])"', page)]
        if len(levels) >= 35:
            return levels[-(52 * 7):]
    except Exception:
        pass
    return []


def build_sample_heatmap(seed_bars: list[int] | None = None) -> list[int]:
    """Deterministic calm 52x7 matrix (364 cells) with realistic quiet clusters."""
    cells: list[int] = []
    for w in range(52):
        base = (seed_bars[w % len(seed_bars)] if seed_bars else 10)
        for d in range(7):
            wave = math.sin(w * 0.34 + d * 0.52) + math.cos(w * 0.19 - d * 0.8)
            weekend = -0.55 if d in (0, 6) else 0.15
            score = (wave + 1.4) * 0.9 + (base % 5) * 0.22 + weekend
            if score < 0.75:
                lvl = 0
            elif score < 1.55:
                lvl = 1
            elif score < 2.25:
                lvl = 2
            elif score < 2.95:
                lvl = 3
            else:
                lvl = 4
            cells.append(lvl)
    return cells


def fetch_github_profile(config: dict[str, Any], username: str) -> dict[str, Any]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    print(f"[fetch] Loading public GitHub data for @{username} ...")
    user = gh_request(f"https://api.github.com/users/{username}", token)
    repos_raw = gh_request(f"https://api.github.com/users/{username}/repos?per_page=100&sort=pushed", token)

    repos = [r for r in repos_raw if not r.get("fork") and not r.get("archived")] or repos_raw
    total_stars = sum(r.get("stargazers_count", 0) for r in repos)
    total_forks = sum(r.get("forks_count", 0) for r in repos)

    lang_counts: dict[str, int] = {}
    for r in repos:
        lang = r.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + max(1, r.get("size", 10))
    total_lang = sum(lang_counts.values()) or 1
    top_languages = [
        {"name": k, "percent": round(v * 100 / total_lang, 1), "color": lang_color(k)}
        for k, v in sorted(lang_counts.items(), key=lambda kv: kv[1], reverse=True)[:5]
    ]

    pinned_names = [n.lower() for n in config.get("featured_repos", []) if n]
    selected: list[dict[str, Any]] = []
    if pinned_names:
        by_name = {r["name"].lower(): r for r in repos}
        for name in pinned_names:
            if name in by_name:
                selected.append(by_name[name])
    max_p = config.get("max_projects", 4)
    if len(selected) < max_p:
        remaining = [r for r in repos if r not in selected]
        remaining.sort(key=lambda r: (r.get("stargazers_count", 0), r.get("pushed_at", "")), reverse=True)
        selected.extend(remaining[: max_p - len(selected)])

    projects: list[dict[str, Any]] = []
    for idx, r in enumerate(selected[:max_p]):
        langs: list[str] = []
        try:
            lang_map = gh_request(r["languages_url"], token)
            langs = [k for k, _ in sorted(lang_map.items(), key=lambda kv: kv[1], reverse=True)[:3]]
        except Exception:
            if r.get("language"):
                langs = [r["language"]]
        projects.append(
            {
                "name": r["name"],
                "description": r.get("description") or "Open-source project on GitHub.",
                "languages": langs or ["Code"],
                "stars": r.get("stargazers_count", 0),
                "forks": r.get("forks_count", 0),
                "pushed_at": human_date(r.get("pushed_at", "")),
                "url": r.get("html_url", f"https://github.com/{username}/{r['name']}"),
                "motif": DEFAULT_MOTIFS[idx % len(DEFAULT_MOTIFS)],
            }
        )

    heatmap = gh_fetch_heatmap(username) or build_sample_heatmap(config.get("contributions"))

    data = json.loads(json.dumps(config))
    data["profile"]["username"] = username
    data["profile"]["name"] = config["profile"].get("name_override") or user.get("name") or username
    data["profile"]["bio"] = user.get("bio") or config["profile"].get("bio", "")
    data["profile"]["website"] = config["profile"].get("website") or user.get("blog") or f"https://github.com/{username}"
    data["profile"]["location"] = config["profile"].get("location") or user.get("location") or ""
    data["stats"] = {
        "stars": total_stars,
        "forks": total_forks,
        "repos": user.get("public_repos", len(repos)),
        "followers": user.get("followers", 0),
    }
    data["languages"] = top_languages or config.get("languages", [])
    if projects:
        data["projects"] = projects
    data["heatmap"] = heatmap
    data["generated_at"] = dt.datetime.now(dt.timezone.utc).strftime("%b %d, %Y")
    return data


# ---------------------------------------------------------------------------
# Minimalist SVG Renderers (860px editorial grid)
# ---------------------------------------------------------------------------

def render_hero(data: dict[str, Any], theme: dict[str, Any]) -> str:
    W, H = 860, 240
    p = data["profile"]
    name = esc(p["name"])
    username = esc(p["username"])
    tagline = esc(p.get("roles", ["Software Engineer & Open-Source Builder"])[0])
    website = short_url(p.get("website", ""))
    location = esc(p.get("location", ""))
    status_text = esc(p.get("status", "Available for select work"))

    # Subtle matte dot grid on the right third (slow, barely-there breathing)
    dots: list[str] = []
    cols, rows = 15, 7
    for r in range(rows):
        for c in range(cols):
            x = 526 + c * 21
            y = 46 + r * 24
            fade = (c / (cols - 1)) ** 1.15
            rad = 1.15 + fade * 0.65
            op_lo = round(0.05 + fade * 0.14, 2)
            op_hi = round(min(0.48, op_lo + 0.18), 2)
            # Slow wave phase across columns (14s total cycle)
            begin = -((c * 0.55 + r * 0.4) % 14.0)
            dots.append(
                f'<circle cx="{x}" cy="{y}" r="{rad:.2f}" class="m-dot" fill="{theme["dot"]}" opacity="{op_lo}">'
                f'<animate attributeName="opacity" values="{op_lo};{op_hi};{op_lo}" dur="14s" begin="{begin:.2f}s" repeatCount="indefinite"/>'
                f'</circle>'
            )

    meta_parts = [f"@{username}"]
    if location:
        meta_parts.append(location)
    if website:
        meta_parts.append(website)
    meta_line = esc("   ·   ".join(meta_parts))

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{name} Profile Header">
  <defs>
    <radialGradient id="hAmbient" cx="84%" cy="32%" r="55%">
      <stop offset="0%" stop-color="{theme['accent']}" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="{theme['accent']}" stop-opacity="0"/>
      <animate attributeName="cx" values="80%;88%;80%" dur="20s" repeatCount="indefinite"/>
      <animate attributeName="cy" values="26%;44%;26%" dur="18s" repeatCount="indefinite"/>
    </radialGradient>
    <clipPath id="hFrame"><rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14"/></clipPath>
    <clipPath id="hReveal">
      <rect x="40" y="128" width="0" height="32">
        <animate attributeName="width" from="0" to="540" dur="0.95s" begin="0.15s" fill="freeze"/>
      </rect>
    </clipPath>
    {svg_defs_style(theme)}
  </defs>

  <g clip-path="url(#hFrame)">
    <rect width="{W}" height="{H}" class="m-bg" fill="{theme['bg']}"/>
    <rect width="{W}" height="{H}" fill="url(#hAmbient)"/>

    <!-- Quiet halftone dot field -->
    <g>{''.join(dots)}</g>

    <!-- Status eyebrow -->
    <g transform="translate(40, 42)">
      <circle cx="4" cy="4" r="3" fill="{theme['status']}">
        <animate attributeName="opacity" values="0.45;1;0.45" dur="3.4s" repeatCount="indefinite"/>
      </circle>
      <text x="16" y="8" class="mono m-subtle" font-size="11" letter-spacing="0.4" fill="{theme['subtle']}">{status_text}</text>
    </g>

    <!-- Editorial Name (completely still, crisp contrast) -->
    <text x="40" y="114" class="sans m-text" font-size="44" font-weight="600" letter-spacing="-1.3" fill="{theme['text']}">{name}</text>

    <!-- One-shot calm tagline wipe -->
    <g clip-path="url(#hReveal)">
      <text x="40" y="150" class="sans m-muted" font-size="16" font-weight="400" fill="{theme['muted']}">{tagline}</text>
    </g>

    <!-- Hairline rule -->
    <line x1="40" y1="180" x2="820" y2="180" class="m-border-sub" stroke="{theme['border_subtle']}" stroke-width="1"/>

    <!-- Minimal metadata row -->
    <text x="40" y="206" class="mono m-subtle" font-size="11.5" fill="{theme['subtle']}">{meta_line}</text>
    <text x="820" y="206" text-anchor="end" class="mono m-subtle" font-size="10.5" fill="{theme['subtle']}">README / PORTFOLIO</text>
  </g>

  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14" fill="none" class="m-border" stroke="{theme['border']}" stroke-width="1"/>
</svg>'''


def render_stats(data: dict[str, Any], theme: dict[str, Any]) -> str:
    W, H = 860, 166
    s = data["stats"]
    langs = data.get("languages", [])[:5]
    items = [
        ("STARS", fmt_num(s["stars"]), 1.0),
        ("FORKS", fmt_num(s["forks"]), 1.0),
        ("REPOSITORIES", fmt_num(s["repos"]), 1.0),
        ("FOLLOWERS", fmt_num(s["followers"]), 1.0),
    ]

    col_w = W / 4
    tiles: list[str] = []
    for i, (label, val, ratio) in enumerate(items):
        x0 = i * col_w
        if i > 0:
            tiles.append(
                f'<line x1="{x0:.0f}" y1="24" x2="{x0:.0f}" y2="104" class="m-border-sub" stroke="{theme["border_subtle"]}" stroke-width="1"/>'
            )
        bar_max = col_w - 64
        target_w = round(bar_max * ratio, 1)
        tiles.append(
            f'<g transform="translate({x0 + 32:.0f}, 34)">'
            f'<text x="0" y="0" class="mono m-subtle" font-size="10" letter-spacing="0.9" fill="{theme["subtle"]}">{label}</text>'
            f'<text x="0" y="38" class="sans m-text" font-size="28" font-weight="600" letter-spacing="-0.6" fill="{theme["text"]}">{esc(val)}</text>'
            f'<rect x="0" y="56" width="{bar_max:.0f}" height="2" rx="1" class="m-inset" fill="{theme["inset"]}"/>'
            f'<rect x="0" y="56" width="0" height="2" rx="1" class="m-accent" fill="{theme["accent"]}" opacity="0.82">'
            f'<animate attributeName="width" from="0" to="{target_w}" dur="0.9s" begin="{0.1 + i*0.08:.2f}s" fill="freeze"/>'
            f'</rect>'
            f'</g>'
        )

    # Ultra-slim 4px language distribution bar
    bar_x, bar_y, bar_w, bar_h = 32, 120, W - 64, 4
    total_pct = sum(l["percent"] for l in langs) or 100
    cur_x = bar_x
    segs: list[str] = []
    legend: list[str] = []
    lx = 32
    for i, lang in enumerate(langs):
        sw = (lang["percent"] / total_pct) * bar_w
        if i == len(langs) - 1:
            sw = (bar_x + bar_w) - cur_x
        col = lang_color(lang["name"])
        segs.append(
            f'<rect x="{cur_x:.1f}" y="{bar_y}" width="0" height="{bar_h}" fill="{col}" stroke="{theme["surface"]}" stroke-width="1.2">'
            f'<animate attributeName="width" from="0" to="{max(3, sw):.1f}" dur="0.85s" begin="{0.15 + i*0.07:.2f}s" fill="freeze"/>'
            f'</rect>'
        )
        cur_x += sw
        txt = f"{lang['name']}  {lang['percent']:.1f}%"
        tw = len(txt) * 6.5 + 22
        if lx + tw <= W - 28:
            legend.append(
                f'<g transform="translate({lx:.0f}, 145)">'
                f'<circle cx="3" cy="-3.5" r="2.8" fill="{col}"/>'
                f'<text x="11" y="0" class="mono m-muted" font-size="10.5" fill="{theme["muted"]}">{esc(txt)}</text>'
                f'</g>'
            )
            lx += tw + 16

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub Metrics">
  <defs>
    <clipPath id="sFrame"><rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14"/></clipPath>
    <clipPath id="sBar"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="2"/></clipPath>
    {svg_defs_style(theme)}
  </defs>
  <g clip-path="url(#sFrame)">
    <rect width="{W}" height="{H}" class="m-surface" fill="{theme['surface']}"/>
    {''.join(tiles)}
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="2" class="m-inset" fill="{theme['inset']}"/>
    <g clip-path="url(#sBar)">{''.join(segs)}</g>
    {''.join(legend)}
  </g>
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14" fill="none" class="m-border" stroke="{theme['border']}" stroke-width="1"/>
</svg>'''


def render_minimal_motif(motif: str, theme: dict[str, Any], idx: int) -> str:
    """Whisper-quiet hairline SVG glyph (164x96). Only subtle slow motion."""
    cx, cy = 82, 48
    stroke = theme["accent"]

    if motif == "rings":
        return f'''<g fill="none" class="m-accent-stroke" stroke="{stroke}">
          <circle cx="{cx}" cy="{cy}" r="14" stroke-opacity="0.6" stroke-width="1"/>
          <circle cx="{cx}" cy="{cy}" r="26" stroke-opacity="0.3" stroke-width="1"/>
          <circle cx="{cx}" cy="{cy}" r="38" stroke-opacity="0.16" stroke-width="1"/>
          <circle cx="{cx}" cy="{cy}" r="14" stroke-opacity="0.45" stroke-width="1">
            <animate attributeName="r" values="14;40" dur="6.5s" repeatCount="indefinite"/>
            <animate attributeName="opacity" values="0.45;0" dur="6.5s" repeatCount="indefinite"/>
          </circle>
          <circle cx="{cx}" cy="{cy}" r="2" class="m-accent" fill="{stroke}" stroke="none"/>
        </g>'''

    if motif == "line":
        p1 = "M 14 48 C 36 22, 60 74, 82 48 C 104 22, 128 74, 150 48"
        p2 = "M 14 48 C 36 68, 60 28, 82 48 C 104 68, 128 28, 150 48"
        return f'''<g fill="none" class="m-accent-stroke" stroke="{stroke}">
          <line x1="14" y1="48" x2="150" y2="48" stroke-opacity="0.14" stroke-width="1"/>
          <path d="{p1}" stroke-opacity="0.58" stroke-width="1.25">
            <animate attributeName="d" values="{p1};{p2};{p1}" dur="9s" repeatCount="indefinite"/>
          </path>
          <path d="{p2}" stroke-opacity="0.22" stroke-width="1">
            <animate attributeName="d" values="{p2};{p1};{p2}" dur="9s" repeatCount="indefinite"/>
          </path>
        </g>'''

    if motif == "orbit":
        return f'''<g fill="none" class="m-accent-stroke" stroke="{stroke}">
          <ellipse cx="{cx}" cy="{cy}" rx="54" ry="18" stroke-opacity="0.28" stroke-width="1" transform="rotate(-14 {cx} {cy})"/>
          <circle cx="{cx}" cy="{cy}" r="28" stroke-opacity="0.18" stroke-width="1" stroke-dasharray="2 4"/>
          <circle cx="{cx}" cy="{cy}" r="2.6" class="m-accent" fill="{stroke}" stroke="none" opacity="0.8"/>
          <g>
            <circle cx="{cx + 54}" cy="{cy}" r="2.4" class="m-accent" fill="{stroke}" stroke="none" opacity="0.85"/>
            <animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="18s" repeatCount="indefinite"/>
          </g>
        </g>'''

    if motif == "cursor":
        return f'''<g>
          <rect x="28" y="20" width="108" height="56" rx="6" fill="none" class="m-border" stroke="{theme['border']}" stroke-width="1"/>
          <line x1="40" y1="36" x2="92" y2="36" class="m-accent-stroke" stroke="{stroke}" stroke-opacity="0.5" stroke-width="1.5"/>
          <line x1="40" y1="48" x2="112" y2="48" class="m-accent-stroke" stroke="{stroke}" stroke-opacity="0.25" stroke-width="1.5"/>
          <line x1="40" y1="60" x2="70" y2="60" class="m-accent-stroke" stroke="{stroke}" stroke-opacity="0.4" stroke-width="1.5"/>
          <rect x="75" y="56" width="5" height="8" rx="0.5" class="m-accent" fill="{stroke}">
            <animate attributeName="opacity" values="0.85;0.1;0.85" dur="1.8s" repeatCount="indefinite"/>
          </rect>
        </g>'''

    if motif == "nodes":
        pts = [(30, 32), (30, 64), (82, 26), (82, 70), (134, 48)]
        edges = [(0, 2), (0, 3), (1, 3), (2, 4), (3, 4), (1, 2)]
        es = "".join(
            f'<line x1="{pts[a][0]}" y1="{pts[a][1]}" x2="{pts[b][0]}" y2="{pts[b][1]}" class="m-accent-stroke" stroke="{stroke}" stroke-opacity="0.22" stroke-width="1"/>'
            for a, b in edges
        )
        ns = "".join(
            f'<circle cx="{x}" cy="{y}" r="2.6" class="m-accent" fill="{stroke}" opacity="0.55">'
            f'<animate attributeName="opacity" values="0.3;0.88;0.3" dur="7s" begin="-{i*1.2:.1f}s" repeatCount="indefinite"/>'
            f'</circle>'
            for i, (x, y) in enumerate(pts)
        )
        return f"<g>{es}{ns}</g>"

    # grid
    rects = []
    for r in range(3):
        for c in range(5):
            rx = 34 + c * 20
            ry = 20 + r * 20
            hi = (r + c) % 3 == 0
            rects.append(
                f'<rect x="{rx}" y="{ry}" width="12" height="12" rx="2.5" class="m-accent-stroke" stroke="{stroke}" stroke-opacity="{0.42 if hi else 0.16}" fill="{stroke}" fill-opacity="{0.14 if hi else 0}" stroke-width="1">'
                f'<animate attributeName="fill-opacity" values="{0.14 if hi else 0.0};{0.32 if hi else 0.10};{0.14 if hi else 0.0}" dur="10s" begin="-{(r*2+c)*0.8:.1f}s" repeatCount="indefinite"/>'
                f'</rect>'
            )
    return f"<g>{''.join(rects)}</g>"


def render_project_card(proj: dict[str, Any], idx: int, theme: dict[str, Any]) -> str:
    W, H = 860, 146
    motif = proj.get("motif") or DEFAULT_MOTIFS[idx % len(DEFAULT_MOTIFS)]
    name = esc(proj["name"])
    desc_lines = wrap_text(proj.get("description", ""), max_chars=74, max_lines=2)
    langs = proj.get("languages", ["Code"])[:3]
    primary_lang = langs[0]
    pcol = lang_color(primary_lang)
    stars = fmt_num(proj.get("stars", 0))
    forks = fmt_num(proj.get("forks", 0))
    pushed = esc(proj.get("pushed_at", "Recently"))

    desc_svg = "".join(
        f'<text x="32" y="{66 + li * 19}" class="sans m-muted" font-size="13.5" fill="{theme["muted"]}">{esc(line)}</text>'
        for li, line in enumerate(desc_lines)
    )

    lang_meta = " · ".join(langs)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{name}">
  <defs>
    <clipPath id="pc{idx}"><rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14"/></clipPath>
    {svg_defs_style(theme)}
  </defs>
  <g clip-path="url(#pc{idx})">
    <rect width="{W}" height="{H}" class="m-surface" fill="{theme['surface']}"/>

    <!-- Quiet index + title -->
    <text x="32" y="40" class="mono m-subtle" font-size="11" fill="{theme['subtle']}">{idx+1:02d}</text>
    <text x="58" y="40" class="sans m-text" font-size="19" font-weight="600" letter-spacing="-0.3" fill="{theme['text']}">{name}</text>

    <!-- Description -->
    {desc_svg}

    <!-- Quiet metadata strip -->
    <g transform="translate(32, 118)">
      <circle cx="3.5" cy="-3.5" r="3" fill="{pcol}"/>
      <text x="12" y="0" class="mono m-muted" font-size="11" fill="{theme['muted']}">{esc(lang_meta)}</text>
      <text x="236" y="0" class="mono m-subtle" font-size="11" fill="{theme['subtle']}">★ {stars}   ⑂ {forks}   ·   {pushed}</text>
    </g>

    <!-- Subtle vertical divider before glyph -->
    <line x1="652" y1="24" x2="652" y2="122" class="m-border-sub" stroke="{theme['border_subtle']}" stroke-width="1"/>

    <!-- Minimalist wireframe glyph -->
    <g transform="translate(674, 25)">
      {render_minimal_motif(motif, theme, idx)}
    </g>
  </g>
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14" fill="none" class="m-border" stroke="{theme['border']}" stroke-width="1"/>
</svg>'''


def render_projects_grid(data: dict[str, Any], theme: dict[str, Any]) -> str:
    """Compact 2x2 minimalist bento grid (matches demo-gitskins editorial rhythm)."""
    W, H = 860, 344
    projects = data.get("projects", [])[:4]
    cw, ch, gap = 390, 128, 16
    start_x, start_y = 32, 60

    cards: list[str] = []
    for i, proj in enumerate(projects):
        col = i % 2
        row = i // 2
        x = start_x + col * (cw + gap)
        y = start_y + row * (ch + gap)
        desc = wrap_text(proj.get("description", ""), max_chars=48, max_lines=2)
        langs = proj.get("languages", ["Code"])
        pcol = lang_color(langs[0])
        desc_svg = "".join(
            f'<text x="20" y="{60 + li * 17}" class="sans m-muted" font-size="12.5" fill="{theme["muted"]}">{esc(line)}</text>'
            for li, line in enumerate(desc)
        )
        cards.append(
            f'<g transform="translate({x}, {y})">'
            f'<rect width="{cw}" height="{ch}" rx="10" class="m-inset" fill="{theme["inset"]}" stroke="{theme["border_subtle"]}" stroke-width="1"/>'
            f'<text x="20" y="34" class="sans m-text" font-size="15.5" font-weight="600" letter-spacing="-0.2" fill="{theme["text"]}">{esc(proj["name"])}</text>'
            f'<text x="{cw - 20}" y="34" text-anchor="end" class="mono m-subtle" font-size="10.5" fill="{theme["subtle"]}">↗</text>'
            f'{desc_svg}'
            f'<circle cx="23.5" cy="104.5" r="2.8" fill="{pcol}"/>'
            f'<text x="32" y="108" class="mono m-muted" font-size="10.5" fill="{theme["muted"]}">{esc(langs[0])}</text>'
            f'<text x="{cw - 20}" y="108" text-anchor="end" class="mono m-subtle" font-size="10.5" fill="{theme["subtle"]}">★ {fmt_num(proj.get("stars", 0))}  ·  ⑂ {fmt_num(proj.get("forks", 0))}</text>'
            f'</g>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Selected Projects Grid">
  <defs>
    <clipPath id="pgFrame"><rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14"/></clipPath>
    {svg_defs_style(theme)}
  </defs>
  <g clip-path="url(#pgFrame)">
    <rect width="{W}" height="{H}" class="m-surface" fill="{theme['surface']}"/>
    <text x="32" y="36" class="mono m-subtle" font-size="11" letter-spacing="0.8" fill="{theme['subtle']}">SELECTED WORK</text>
    <text x="828" y="36" text-anchor="end" class="mono m-subtle" font-size="10.5" fill="{theme['subtle']}">{len(projects):02d} PINNED</text>
    {''.join(cards)}
  </g>
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14" fill="none" class="m-border" stroke="{theme['border']}" stroke-width="1"/>
</svg>'''


def render_activity(data: dict[str, Any], theme: dict[str, Any]) -> str:
    """Calm 52x7 contribution heatmap with ultra-subtle slow shimmer wave."""
    W, H = 860, 198
    heatmap = data.get("heatmap") or build_sample_heatmap(data.get("contributions"))
    if len(heatmap) < 52 * 7:
        heatmap = ([0] * (52 * 7 - len(heatmap))) + heatmap
    heatmap = heatmap[-(52 * 7):]

    colors = theme["heat"]
    cell = 11.5
    gap = 3.8
    grid_w = 52 * cell + 51 * gap
    ox = (W - grid_w) / 2
    oy = 62

    cells: list[str] = []
    for w in range(52):
        for d in range(7):
            lvl = max(0, min(4, int(heatmap[w * 7 + d])))
            x = ox + w * (cell + gap)
            y = oy + d * (cell + gap)
            fill = colors[lvl]
            anim = ""
            if lvl >= 2:
                begin = -((w * 0.34 + d * 0.25) % 16.0)
                anim = f'<animate attributeName="opacity" values="0.72;1;0.72" dur="16s" begin="{begin:.2f}s" repeatCount="indefinite"/>'
            cells.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="2.5" class="m-h{lvl}" fill="{fill}">{anim}</rect>'
            )

    legend_cells = "".join(
        f'<rect x="{744 + i * 14}" y="170" width="9" height="9" rx="2" class="m-h{i}" fill="{colors[i]}"/>'
        for i in range(5)
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Contribution Activity">
  <defs>
    <clipPath id="aFrame"><rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14"/></clipPath>
    {svg_defs_style(theme)}
  </defs>
  <g clip-path="url(#aFrame)">
    <rect width="{W}" height="{H}" class="m-surface" fill="{theme['surface']}"/>
    <text x="32" y="36" class="mono m-subtle" font-size="11" letter-spacing="0.8" fill="{theme['subtle']}">CONTRIBUTION CADENCE</text>
    <text x="828" y="36" text-anchor="end" class="mono m-subtle" font-size="10.5" fill="{theme['subtle']}">LAST 52 WEEKS</text>
    {''.join(cells)}
    <text x="32" y="178" class="mono m-subtle" font-size="10" fill="{theme['subtle']}">UPDATED {esc(data.get('generated_at', 'TODAY')).upper()}</text>
    <text x="736" y="178" text-anchor="end" class="mono m-subtle" font-size="10" fill="{theme['subtle']}">Less</text>
    {legend_cells}
    <text x="820" y="178" class="mono m-subtle" font-size="10" fill="{theme['subtle']}">More</text>
  </g>
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14" fill="none" class="m-border" stroke="{theme['border']}" stroke-width="1"/>
</svg>'''


def render_skills(data: dict[str, Any], theme: dict[str, Any]) -> str:
    """Swiss typographic index: completely calm, crisp hairlines, zero neon pills."""
    W, H = 860, 200
    groups = data.get("skills") or [
        {"title": "LANGUAGES", "items": ["TypeScript", "Python", "JavaScript", "Go", "Rust", "SQL"]},
        {"title": "INTERFACE", "items": ["React", "Next.js", "Tailwind", "SVG", "Vite"]},
        {"title": "SYSTEMS & AI", "items": ["Node.js", "FastAPI", "AI Agents", "PostgreSQL", "Redis"]},
        {"title": "INFRASTRUCTURE", "items": ["Docker", "GitHub Actions", "Cloudflare", "Linux", "Git"]},
    ]
    rows: list[str] = []
    for i, grp in enumerate(groups[:4]):
        y = 74 + i * 33
        if i > 0:
            rows.append(
                f'<line x1="32" y1="{y - 19}" x2="828" y2="{y - 19}" class="m-border-sub" stroke="{theme["border_subtle"]}" stroke-width="1"/>'
            )
        items_str = "  ·  ".join(grp.get("items", []))
        rows.append(
            f'<text x="32" y="{y}" class="mono m-subtle" font-size="10.5" letter-spacing="0.8" fill="{theme["subtle"]}">{esc(grp["title"])}</text>'
            f'<text x="200" y="{y}" class="sans m-text" font-size="13.5" font-weight="400" fill="{theme["text"]}">{esc(items_str)}</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Technical Index">
  <defs>
    <clipPath id="skFrame"><rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14"/></clipPath>
    {svg_defs_style(theme)}
  </defs>
  <g clip-path="url(#skFrame)">
    <rect width="{W}" height="{H}" class="m-surface" fill="{theme['surface']}"/>
    <text x="32" y="36" class="mono m-subtle" font-size="11" letter-spacing="0.8" fill="{theme['subtle']}">TECHNICAL INDEX</text>
    <line x1="32" y1="48" x2="828" y2="48" class="m-border" stroke="{theme['border']}" stroke-width="1"/>
    {''.join(rows)}
  </g>
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14" fill="none" class="m-border" stroke="{theme['border']}" stroke-width="1"/>
</svg>'''


def render_terminal(data: dict[str, Any], theme: dict[str, Any]) -> str:
    """Quiet matte terminal with one-shot staggered fade-in & subtle cursor."""
    W, H = 860, 178
    p = data["profile"]
    s = data["stats"]
    lines = [
        ("USER", f"{p['username']} — {p['name']}"),
        ("STACK", ", ".join(l["name"] for l in data.get("languages", [])[:4]) or "Full-Stack"),
        ("SUMMARY", f"{fmt_num(s['stars'])} stars  ·  {fmt_num(s['forks'])} forks  ·  {fmt_num(s['repos'])} repos"),
        ("FOCUS", p.get("focus", "Building reliable developer tools & clean interfaces")),
    ]
    rows = []
    for i, (k, v) in enumerate(lines):
        ly = 82 + i * 22
        rows.append(
            f'<g opacity="0">'
            f'<text x="32" y="{ly}" class="mono m-subtle" font-size="11.5" fill="{theme["subtle"]}">{k:<9}</text>'
            f'<text x="122" y="{ly}" class="mono m-text" font-size="11.5" fill="{theme["text"]}">{esc(v)}</text>'
            f'<animate attributeName="opacity" from="0" to="1" dur="0.4s" begin="{0.18 + i*0.18:.2f}s" fill="freeze"/>'
            f'</g>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Profile Terminal">
  <defs>
    <clipPath id="tFrame"><rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14"/></clipPath>
    {svg_defs_style(theme)}
  </defs>
  <g clip-path="url(#tFrame)">
    <rect width="{W}" height="{H}" class="m-bg" fill="{theme['bg']}"/>
    <rect width="{W}" height="32" class="m-inset" fill="{theme['inset']}"/>
    <line x1="0" y1="32" x2="{W}" y2="32" class="m-border-sub" stroke="{theme['border_subtle']}" stroke-width="1"/>
    <circle cx="20" cy="16" r="3.5" class="m-dot" fill="{theme['dot']}" opacity="0.65"/>
    <circle cx="33" cy="16" r="3.5" class="m-dot" fill="{theme['dot']}" opacity="0.45"/>
    <circle cx="46" cy="16" r="3.5" class="m-dot" fill="{theme['dot']}" opacity="0.30"/>
    <text x="430" y="20" text-anchor="middle" class="mono m-subtle" font-size="10.5" fill="{theme['subtle']}">{esc(p['username'])} — profile</text>

    <text x="32" y="56" class="mono m-subtle" font-size="12" fill="{theme['subtle']}">$ <tspan class="m-text" fill="{theme['text']}">whoami</tspan><tspan class="m-accent" fill="{theme['accent']}">_<animate attributeName="opacity" values="0.9;0;0.9" dur="1.4s" repeatCount="indefinite"/></tspan></text>
    {''.join(rows)}
  </g>
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14" fill="none" class="m-border" stroke="{theme['border']}" stroke-width="1"/>
</svg>'''


def render_footer(data: dict[str, Any], theme: dict[str, Any]) -> str:
    """Ultra-minimal closing card with a single calm drifting hairline wave."""
    W, H = 860, 86
    cta = esc(data["profile"].get("footer_cta", "Thoughtful software, built simply."))
    w1 = "M0,62 C215,48 430,74 645,56 C750,48 815,60 860,58"
    w2 = "M0,58 C215,72 430,46 645,66 C750,72 815,52 860,62"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Footer">
  <defs>
    <clipPath id="fFrame"><rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14"/></clipPath>
    {svg_defs_style(theme)}
  </defs>
  <g clip-path="url(#fFrame)">
    <rect width="{W}" height="{H}" class="m-surface" fill="{theme['surface']}"/>
    <path d="{w1}" fill="none" class="m-accent-stroke" stroke="{theme['accent']}" stroke-opacity="0.18" stroke-width="1">
      <animate attributeName="d" values="{w1};{w2};{w1}" dur="14s" repeatCount="indefinite"/>
    </path>
    <text x="32" y="42" class="sans m-muted" font-size="13" fill="{theme['muted']}">{cta}</text>
    <text x="828" y="42" text-anchor="end" class="mono m-subtle" font-size="10.5" fill="{theme['subtle']}">@{esc(data['profile']['username'])}</text>
  </g>
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14" fill="none" class="m-border" stroke="{theme['border']}" stroke-width="1"/>
</svg>'''


# ---------------------------------------------------------------------------
# README & Preview Builders
# ---------------------------------------------------------------------------

def render_readme(data: dict[str, Any]) -> str:
    p = data["profile"]
    u = p["username"]
    proj_lines = [
        f'<p align="center">\n'
        f'  <a href="{proj.get("url") or f"https://github.com/{u}/{proj["name"]}"}"><img src="./assets/project-{i+1}.svg" alt="{proj["name"]}" width="100%" /></a>\n'
        f'</p>'
        for i, proj in enumerate(data.get("projects", [])[:4])
    ]
    links = []
    if p.get("linkedin"):
        links.append(f'<a href="{p["linkedin"]}">LinkedIn</a>')
    if p.get("email"):
        links.append(f'<a href="mailto:{p["email"]}">Email</a>')
    if p.get("instagram"):
        links.append(f'<a href="{p["instagram"]}">Instagram</a>')
    if p.get("website") and "github.com/" not in p.get("website", ""):
        links.append(f'<a href="{p["website"]}">Website</a>')
    if p.get("twitter"):
        links.append(f'<a href="{p["twitter"]}">X</a>')
    links.append(f'<a href="https://github.com/{u}?tab=repositories">Repositories</a>')
    links_str = " &nbsp;·&nbsp; ".join(links)

    highlights = data.get("highlights", [])
    highlights_md = ""
    if highlights:
        rows = "\n".join(f"- {h}" for h in highlights)
        highlights_md = f"\n<br />\n\n### Highlights\n\n{rows}\n"

    more_projects = data.get("more_projects", [])
    more_md = ""
    if more_projects:
        rows = "\n".join(
            f'| [**{mp["name"]}**]({mp["url"]}) | {mp["summary"]} | `{mp["stack"]}` |'
            for mp in more_projects
        )
        more_md = f"\n<br />\n\n### More Projects\n\n| Project | Summary | Stack |\n| :--- | :--- | :--- |\n{rows}\n"

    return f'''<p align="center">
  <img src="./assets/hero.svg" alt="{p['name']}" width="100%" />
</p>

<p align="center">
  <sub>{links_str}</sub>
</p>

<p align="center">
  <img src="./assets/stats.svg" alt="GitHub Metrics" width="100%" />
</p>

<br />

<p align="center">
  <img src="./assets/projects.svg" alt="Selected Projects Grid" width="100%" />
</p>

{chr(10).join(proj_lines)}
{more_md}{highlights_md}
<br />

<p align="center">
  <img src="./assets/activity.svg" alt="Contribution Cadence" width="100%" />
</p>

<p align="center">
  <img src="./assets/skills.svg" alt="Technical Index" width="100%" />
</p>

<p align="center">
  <img src="./assets/terminal.svg" alt="Profile Terminal" width="100%" />
</p>

<p align="center">
  <img src="./assets/footer.svg" alt="Footer" width="100%" />
</p>
'''


def render_preview_html(data: dict[str, Any], theme_names: list[str], default_theme: str) -> str:
    n_proj = min(4, len(data.get("projects", [])))
    sections = ["hero.svg", "stats.svg", "projects.svg"] + [f"project-{i+1}.svg" for i in range(n_proj)] + ["activity.svg", "skills.svg", "terminal.svg", "footer.svg"]
    imgs_html = "\n      ".join(f'<img data-file="{fn}" src="./assets/{fn}" alt="{fn}" />' for fn in sections)
    buttons_html = "\n        ".join(
        f'<button data-theme="{tn}" class="{"active" if tn == default_theme else ""}">{THEMES[tn]["label"]}</button>'
        for tn in theme_names
    )
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Minimalist GitHub Profile README</title>
  <style>
    :root {{ color-scheme: dark; }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: {FONT_SANS};
      background: #09090b;
      color: #f4f4f5;
      padding: 32px 16px 72px;
      transition: background 0.2s ease, color 0.2s ease;
    }}
    body.light {{
      background: #ffffff;
      color: #18181b;
    }}
    .wrap {{ max-width: 860px; margin: 0 auto; }}
    .bar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 24px;
      padding-bottom: 14px;
      border-bottom: 1px solid rgba(128,128,128,0.2);
    }}
    h1 {{ font-size: 13.5px; font-weight: 500; margin: 0; letter-spacing: -0.01em; opacity: 0.85; }}
    .btns {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    button {{
      appearance: none;
      border: 1px solid rgba(128,128,128,0.28);
      background: transparent;
      color: inherit;
      padding: 5px 11px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      opacity: 0.72;
      transition: opacity 0.15s ease, background 0.15s ease;
    }}
    button:hover {{ opacity: 1; }}
    body.light button {{
      border-color: rgba(24,24,27,0.28);
      opacity: 0.88;
    }}
    button.active {{
      opacity: 1;
      background: #f4f4f5;
      color: #09090b;
      border-color: #f4f4f5;
    }}
    body.light button.active {{
      background: #18181b;
      color: #ffffff;
      border-color: #18181b;
    }}
    .stack {{
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}
    .stack img {{ width: 100%; height: auto; display: block; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="bar">
      <h1>Profile README — Minimalist Preview</h1>
      <div class="btns">
        {buttons_html}
        <button id="bgToggle">Canvas</button>
      </div>
    </div>
    <div class="stack">
      {imgs_html}
    </div>
  </div>
  <script>
    const buttons = document.querySelectorAll('button[data-theme]');
    const imgs = document.querySelectorAll('img[data-file]');
    const def = '{default_theme}';
    buttons.forEach(btn => {{
      btn.addEventListener('click', () => {{
        const theme = btn.dataset.theme;
        buttons.forEach(b => b.classList.toggle('active', b === btn));
        imgs.forEach(img => {{
          const file = img.dataset.file;
          img.src = theme === def ? `./assets/${{file}}` : `./assets/themes/${{theme}}/${{file}}`;
        }});
      }});
    }});
    document.getElementById('bgToggle').addEventListener('click', () => {{
      document.body.classList.toggle('light');
    }});
  </script>
</body>
</html>
'''


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def write_suite(data: dict[str, Any], theme_name: str, out_dir: Path) -> None:
    theme = THEMES[theme_name]
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove stale project-5/6 SVGs from earlier layout if present
    for stale in out_dir.glob("project-*.svg"):
        stale.unlink()

    (out_dir / "hero.svg").write_text(render_hero(data, theme), encoding="utf-8")
    (out_dir / "stats.svg").write_text(render_stats(data, theme), encoding="utf-8")
    (out_dir / "projects.svg").write_text(render_projects_grid(data, theme), encoding="utf-8")
    projects = data.get("projects", [])[:4]
    for i, proj in enumerate(projects):
        (out_dir / f"project-{i+1}.svg").write_text(render_project_card(proj, i, theme), encoding="utf-8")
    (out_dir / "activity.svg").write_text(render_activity(data, theme), encoding="utf-8")
    (out_dir / "skills.svg").write_text(render_skills(data, theme), encoding="utf-8")
    (out_dir / "terminal.svg").write_text(render_terminal(data, theme), encoding="utf-8")
    (out_dir / "footer.svg").write_text(render_footer(data, theme), encoding="utf-8")
    print(f"[ok] Generated {7 + len(projects)} minimalist SVGs for theme '{theme_name}' -> {out_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate minimalist animated GitHub profile README SVGs.")
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--theme", choices=list(THEMES.keys()))
    parser.add_argument("--username")
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--all-themes", action="store_true")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    cfg_path = Path(args.config) if Path(args.config).is_absolute() else (root / args.config)
    config = json.loads(cfg_path.read_text(encoding="utf-8"))

    if args.username:
        config["profile"]["username"] = args.username

    username = config["profile"].get("username", "").strip()
    should_fetch = args.fetch or (
        not config.get("use_sample_data", False)
        and username
        and username.lower() not in {"your-username", "your_github_username"}
    )

    if should_fetch and username:
        try:
            data = fetch_github_profile(config, username)
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
            print(f"[warn] GitHub fetch failed ({exc}); falling back to config data.")
            data = config
    else:
        data = config

    data.setdefault("generated_at", dt.datetime.now(dt.timezone.utc).strftime("%b %d, %Y"))
    data.setdefault("heatmap", build_sample_heatmap(data.get("contributions")))

    active_theme = args.theme or config.get("theme", "zinc")
    if active_theme not in THEMES:
        active_theme = "zinc"

    write_suite(data, active_theme, root / "assets")

    if args.all_themes:
        themes_dir = root / "assets" / "themes"
        if themes_dir.exists():
            import shutil
            shutil.rmtree(themes_dir)
        for tn in THEMES:
            if tn != active_theme:
                write_suite(data, tn, themes_dir / tn)
        (root / "preview.html").write_text(render_preview_html(data, list(THEMES.keys()), active_theme), encoding="utf-8")
        print(f"[ok] Wrote interactive preview -> {root / 'preview.html'}")

    (root / "README.md").write_text(render_readme(data), encoding="utf-8")
    print(f"[ok] Wrote README.md -> {root / 'README.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
