#!/usr/bin/env python3
"""Run the section behaviours for real, and hold each to its registry row.

Every behaviour in `lib/hub.js` is a promise in `lib/REGISTRY.md`, and until
this gate nothing ran the section behaviours at all: the phone gate renders
with no script on purpose, and the header gate runs the bundle for the header
alone. A behaviour that mangles a figure, marks the wrong link or builds no
control passes every other check, because every other check reads the page as
authored.

So this gate puts each pattern that declares one of the section behaviours in
a page with the bundle, launched with file access allowed so the module
script actually runs, proves the bundle ran by reading its version off the
page, and holds each behaviour to what its row says:

    reveal     still on a pattern's default rung and easing in on its moving
               rung; the markup and styles of the last release before the
               switch ease in as they always did
    counter    a figure ends on the authored text, byte for byte, with its
               prefix, separators, decimals and suffix; it moved on the way
               there; under reduced motion it never moves; with no bundle the
               authored figure is the page
    scrollspy  the link whose heading the reader passed last carries
               aria-current and the state class, exactly one at a time, and
               none above the first heading
    carousel   two controls are built inside the block and none ship in the
               authored render; next moves the slide and previous moves it
               back, wrapping on a radio carousel and disabling at the ends
               of a scroller; the controls are thumb-sized at a phone width,
               and they hold their place while the carousel is operated -
               a control that moves as the rail does is one the reader has
               to chase, and it passes every other check on this list
    currency   the stylesheet alone shows one currency's prices, the one
               whose option is picked, for every option up to six, and the
               first with nothing picked; where the browser cannot switch,
               no choice is drawn and every price shows each currency; six
               options are thumb-sized and wrap on a 320px screen; with the
               bundle the choice is kept and a page opened again opens on
               it, and the change is said in a status line inside the group
    signup     a phone opens on one question; Next with nothing chosen stays
               and says why; a tapped answer moves on by itself; members
               show once "looking for" is answered and never after a failed
               search; the hand-off goes to the join link with the answers
               summed, spaces as %20, never "+", interests as a %3B list and
               no password, and it carries what every join link carries -
               the page's own parameters and its pn; under reduced motion it
               still moves on; a card given places asks where straight after
               "looking for", offers a big region's towns as the visitor types
               (its biggest from the first tap) and a small region's as a list,
               narrows the members to the town picked and sends its lat and
               long, and a card whose places will not load simply goes on;
               a country asked in two levels goes straight to the town, every
               town in the country, a name in two regions shown once in each
               with its region and sent with both, a town with no coordinates
               still picked and sent with none; a page with no country lists
               the countries asked region by region first, then the rest, each
               A to Z, and loads a country whose name carries punctuation;
               the line after an answer goes when the visitor goes back;
               a page in another language keeps its answers' capitals in
               the answers so far;
               dob and dob-wide give the wheel at one width and the boxes at
               the other, keeping a date across the switch, and dob-start
               opens the year wheel at an age with day and month blank;
               dob-order puts the fields, Tab, the jump from box to box,
               Backspace and the wheels in the order named, each field full
               by what it holds, and reads one date the same in any order;
               screens (and screens-wide from 60rem) set the order and
               grouping, a question left out is neither asked nor sent,
               a grouping that breaks the rules is ignored whole, a
               visitor widened mid-way stays with their question, and the
               members wait for "looking for" wherever it is asked;
               messages names the moments that speak, and messages-keep=step
               lets a line last the step it leads into and no longer;
               members-from holds the members row until a named answer,
               or for good, and members-caption=off shows the faces alone;
               the members row fills with as many faces as it has room
               for at every width, or members-count sets how many;
               the card carries the step showing and each answered question,
               and the step event names its step;
               and a preview opens on the step its address names;
               two long "I am" answers sit one above the other on a phone,
               short ones side by side, and no answer spills its tile;
               the card is drawn at its first step before the bundle
               arrives, so nothing moves when it takes over, and shows
               every question if the bundle has not come in three seconds
               or scripting is off

    python ci/check_behaviours.py                  every pattern declaring one
    python ci/check_behaviours.py stats-band
    python ci/check_behaviours.py --broken         the positive control, below
    python ci/check_behaviours.py --out /tmp/beh   keep the rendered pages
    python ci/check_behaviours.py --require-browser
    python ci/check_behaviours.py --compat         the bundle against the last one published
    python ci/check_behaviours.py --compat --broken   its positive control

THE POSITIVE CONTROL. `--broken` writes a COPY of the bundle with one named
line of each behaviour turned wrong - the counter's last write, the
scrollspy's aria-current, the carousel's move, the still switch - and
requires every one of the checks to fire. The file in lib/ is never touched.
A substitution that no longer matches is itself a failure, so the control
cannot go quietly stale when a behaviour is reworded.

WHICH PATTERNS. Discovered from the `behaviours:` header of every pattern:
anything declaring `reveal`, `counter`, `scrollspy`, `carousel` or `currency`. A new
pattern taking one of them is measured the day it lands.

Exit codes: 0 clean, or skipped because no browser is available; 1 at least
one behaviour does not do what its row says; 2 the request itself is unusable.
"""
import argparse
import collections
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qsl, quote_plus

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = ROOT / "patterns"
PREVIEW = ROOT / "preview"
BUNDLE = ROOT / "lib" / "hub.js"

from build_preview import fill, repeat_block            # noqa: E402
from check_page import apply_variants                   # noqa: E402
from check_phone import browser_unavailable             # noqa: E402
import lint                                             # noqa: E402

BEHAVIOURS = ("counter", "scrollspy", "carousel", "currency", "signup", "reveal")
# The last release before motion became a switch. Pages built from it keep
# that markup and those styles and load the bundle from the floating URL,
# so the bundle is held to moving them exactly as it did.
LIVE_REF = "v213"
WIDTH, HEIGHT = 1280, 800
PHONE = 360
TAP_MIN = 44
# How far a control a behaviour builds may travel while its carousel is
# operated. Not zero: a scrollbar appearing or a snap settling can shift a row
# by a pixel or two, and a gate that fails on that teaches people to ignore it.
CONTROL_DRIFT_MAX = 4
# Past the counter's default duration, with room for a slow runner.
COUNTER_SETTLE_MS = 2600
# The figures a real brand writes: a grouped integer with a suffix, a
# decimal, a percentage, and a big grouped number. Each one has to come
# back exactly.
FIGURES = ("12,500+", "4.8", "98%", "1,000,000")
FILLER = "<p>Filler copy so the page scrolls, used only to render this check.</p>\n" * 12

# How long after a block comes into view a moving one has visibly moved.
MOTION_LOOK_MS = 300

MOTION_JS = """
() => ({
  revealed: document.querySelectorAll('.hub-reveal-pending, .hub-revealed').length,
  pending: document.querySelectorAll('.hub-reveal-pending').length,
  figures: Array.from(document.querySelectorAll('[data-hub-module~="counter"] dt'))
                .map(dt => dt.textContent),
  marquee: document.querySelectorAll('.hub-marquee-control, [data-hub-marquee-copy]').length,
})
"""

# The three behaviours that move a block for effect, each on the smallest
# block that shows it moving.
STILL_BLOCKS = {
    "reveal": '<ul data-hub-module="reveal" data-hub-reveal-children>'
              '<li>Sample one</li><li>Sample two</li></ul>',
    "counter": f'<dl data-hub-module="counter"><dt>{FIGURES[0]}</dt>'
               '<dd>Sample figure</dd></dl>',
    "marquee": '<div data-hub-module="marquee"><ul><li>Sample one</li>'
               '<li>Sample two</li><li>Sample three</li></ul></div>',
}
# (what the page's styles say, those styles, whether the block moves). The
# first is every page built before the switch.
STILL_STATES = (
    ("styles that never mention it", "", True),
    ("--hub-motion: none on the block", "[data-hub-module] { --hub-motion: none; }", False),
    ("--hub-motion: none on a section around it", ".still-around { --hub-motion: none; }", False),
    ("--hub-motion set to another word", "[data-hub-module] { --hub-motion: moving; }", True),
)

# One line per behaviour, turned wrong by the control. Each must still be
# present in the bundle, or the control has gone stale and says so.
CONTROL_SUBSTITUTIONS = {
    "counter": ("target.textContent = item.authored;",
                'target.textContent = "0";'),
    "scrollspy": ('current.a.setAttribute("aria-current", "true");',
                  'current.a.setAttribute("data-hub-broken", "true");'),
    "currency": ("if (again && !again.checked) again.checked = true;",
                 "if (again && !again.checked) again.checked = false;"),
    "carousel": ("group[index].checked = true;",
                 "group[index].checked = group[index].checked;"),
    "carousel-scroller": ("scroller.scrollBy({ left: step * stepSize(), behavior });",
                          "void step;"),
    "signup": (".reduce((sum, r) => sum + Number(r.value), 0)",
               ".reduce((sum, r) => Number(r.value), 0)"),
    "signup-attribution": ("new URLSearchParams(location.search).forEach((v, k) => first(k, v));",
                           "void first;"),
    "signup-pn": ('params.set("pn", `${kind}~${name}${SIGNUP_ROUTE}~${info.page_guid}~${location.pathname}`);',
                  'params.set("pn", new URLSearchParams(location.search).get("pn") || "");'),
    "signup-route": ('const SIGNUP_ROUTE = "sc";', 'const SIGNUP_ROUTE = "";'),
    "signup-platform": ('if (typeof tag !== "function") return null;', "if (tag) return null;"),
    "signup-demo": ("if (demo) {", "if (false) {"),
    "signup-demo-host": ("const demo = location.hostname === SIGNUP_DEMO_HOST;", "const demo = true;"),
    "analytics-wait": ("if (!analyticsReady()) {", "if (false) {"),
    "analytics-live": ("info.is_prod !== true || !analyticsId()", "!analyticsId()"),
    "signup-reach": ('if (dir > 0 && !reached.has(on.join(" "))) {', "if (dir > 0) {"),
    "signup-location": ('else if (where.at) { set("lat", where.at[0]); set("long", where.at[1]); }',
                        "else void where;"),
    "signup-postal": ('if (where.zip) set("zipCode", where.zip);', "if (where.zip) void where;"),
    "signup-messages": ("const fresh = pool.filter((l) => !saidLines.has(l));",
                        "const fresh = pool;"),
    "signup-messages-back": ("if (dir < 0) cheer.hidden = true;", "if (dir < 0) void cheer;"),
    "signup-summary-case": ('.map(words).filter(Boolean).join(" & ")[english ? "toLowerCase" : "toString"]() : "";',
                            '.map(words).filter(Boolean).join(" & ").toLowerCase() : "";'),
    "signup-dob-wide": ('const dobWay = () => (optAt("dob") === "wheel" ? "wheel" : "boxes");',
                        'const dobWay = () => (opt("dob") === "wheel" ? "wheel" : "boxes");'),
    "signup-screens": ('const plan = () => (ownScreens(optAt("screens")) ||', "const plan = () => (null ||"),
    "signup-dob-left": ("if (age() != null) {", "if (true) {"),
    "signup-dob-order": ('+box.value > (n === "dm" ? 1 : 3)', "+box.value > (k ? 1 : 3)"),
    "signup-dob-country": ("const order = dobOrderOf(where.country || dobFirstPlace);",
                           "const order = dobOrderOf(dobFirstPlace);"),
    "signup-dob-country-first": ("dobFirstPlace = named[0];", "void named;"),
    "signup-dob-country-focus": ("const held = nodes.find((el) => el.contains(document.activeElement));",
                                 "const held = null;"),
    "signup-dob-country-wait": ("      if (dobBusy()) {", "      if (false) {"),
    "signup-dob-country-hands": ("dobPointers.delete(e.pointerId);", "dobPointers.clear();"),
    "signup-dob-country-leave": ("if (dobFollows) dobLetGo(true);", "void dobLetGo;"),
    "signup-dob-country-drawn": ("if (dobFollows && (!wheelsPlaced || !ul.clientHeight)) {", "if (false) {"),
    "signup-dob-country-shown": ("      if (dobFollows && !wheelsDrawn()) return;", "      void wheelsDrawn;"),
    "signup-dob-country-reach": ('["pointerdown", "touchstart", "wheel", "keydown", "focusin"].forEach((type) => {',
                                 "[].forEach((type) => {"),
    "signup-dob-country-own": ("if (own !== null && Math.abs(ul.scrollTop - own) < 1) return;", "void own;"),
    "signup-seeking-wait": ("const seekingSettled = () =>", "const seekingSettled = () => true ||"),
    "signup-moments": ("if (!talk || (moments.length && !moments.includes(moment))) return;",
                       "if (!talk) return;"),
    "signup-keep": ("if (keepStep && dir > 0 && at > saidAt + 1) cheer.hidden = true;",
                    "if (keepStep && dir > 0 && at > saidAt + 1) void cheer;"),
    "signup-members-from": ('if (from === "off") return false;', "if (false) return false;"),
    "signup-caption": ('const captionOn = opt("members-caption") !== "off";', "const captionOn = true;"),
    "signup-fill": ("if (!fill || !line || k <= 4 || lines() <= 2) break;", "break;"),
    "signup-answered": ('parts[k].toggleAttribute("data-hub-signup-answered",',
                        'parts[k].toggleAttribute("data-hub-signup-unanswered",'),
    "signup-at": ('el.setAttribute("data-hub-signup-at", on.join(" "));', 'el.setAttribute("data-hub-signup-at", "");'),
    "signup-start": ("show(startAt(), 0);", "show(0, 0);"),
    "signup-progress-name": ('bar.setAttribute("aria-label", say("progress"));', "void bar;"),
    "signup-countries-two": ("if (data.levels === 2 && !fixedWhere.region) {", "if (false) {"),
    "signup-countries-label": ("const shown = r && seen[t.toLowerCase()] > 1 ? `${t}, ${regionName(r)}` : t;",
                               "const shown = t;"),
    "signup-countries-region": ('if (wholeCountry) where.region = as ? as[0] : "";', "void as;"),
    "signup-countries-count": ('wholeCountry ? "places-count-all" : "places-count"', '"places-count"'),
    "signup-countries-order": ("(first ? first(x, y) : 0) ||", "0 ||"),
    "signup-countries-file": ('.replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "")}.json`;',
                              '.replace(/ /g, "-")}.json`;'),
    "signup-countries-list": ("fill(loc.country, named, countryName, (x, y) => named.indexOf(x) - named.indexOf(y));",
                              "fill(loc.country, named, countryName);"),
    "signup-countries-none": ("where.at = name ? townsHere[name] || null : null;",
                              "where.at = name ? townsHere[name] || [0, 0] : null;"),
    "still": ('const heldStill = (el) => getComputedStyle(el).getPropertyValue("--hub-motion").trim() === "none";',
              "const heldStill = (el) => false;"),
}

# The signup check hands off to this link and never follows it; the GUID in it
# is what the member strip searches with, and the search is answered here.
SIGNUP_JOIN = "https://example.invalid/s/register/00000000-0000-4000-8000-000000000000"
# The pn a card on the stubbed page hands off: the platform's own, with the
# template marked as the card's.
SIGNUP_PN = "ai~canvas-studio-sc~abc123def456~/"
# The measurement id the analytics check names as the platform's.
SIGNUP_TAG = "G-TEST000000"
# The places the location step reads: the library's own, served from here.
SIGNUP_PLACES = "https://example.invalid/places/"
# The encouraging lines, served from here the same way.
SIGNUP_MESSAGES = "https://example.invalid/messages/"
# A pattern whose default rung does not scroll carries the carousel for another
# rung, and is measured on that one: the class to swap, and the element to
# repeat until the row is wider than a wide screen.
CAROUSEL_RUNGS = {
    "member-grid": ("member-grid--grid", "member-grid--rail", "mem-card", 12),
}
CAROUSEL_HOOK = re.compile(r'data-hub-module="[^"]*\bcarousel\b[^"]*"')
# A pattern whose moving rung glides by itself is measured on its still rung,
# the row the visitor drives with the controls; its glide is test_gates.py's.
CAROUSEL_MOTION = {"portrait-row": "default"}
SIGNUP_MEMBERS = [{"MemberName": f"Sample {i}", "MemberImage": f"sample-portrait.svg?m={i}",
                   "MemberAge": 28 + i, "Interests": ""} for i in range(12)]

SHELL = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
{tokens}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: var(--font-body); background: var(--color-bg);
       color: var(--color-text); line-height: 1.6; }}
.behaviour-check-section {{ min-height: 900px; padding: 24px 16px; }}
{css}
</style>
<script type="module" src="{bundle}"></script>
</head>
<body>
{before}
{markup}
{after}
</body>
</html>
"""


def bundle_version():
    m = re.search(r'version:\s*"([\d.]+)"', BUNDLE.read_text(encoding="utf-8"))
    return m.group(1) if m else None


def pattern_meta(name):
    path = PATTERNS / name / "pattern.html"
    return lint.parse_header(path.read_text(encoding="utf-8"), path)


def declared(name):
    return {b.strip() for b in pattern_meta(name).get("behaviours", "").split(",") if b.strip()}


def has_switch(meta):
    return "moving" in (lint.parse_variants(meta.get("variants", "")) or {}).get("motion", [])


def discover():
    out = {}
    for folder in sorted(p for p in PATTERNS.iterdir() if p.is_dir()):
        have = declared(folder.name) & set(BEHAVIOURS)
        if have:
            out[folder.name] = have
    return out


def filled_markup(name, source=None):
    """The pattern filled with its sample. `source` is (pattern.html,
    pattern.css) from another release; by default the files in the tree."""
    folder = PATTERNS / name
    html, css = source or ((folder / "pattern.html").read_text(encoding="utf-8"),
                           (folder / "pattern.css").read_text(encoding="utf-8"))
    markup = re.sub(r"\s*<!--\n.*?\n-->", "", html, count=1, flags=re.S)
    sample_path = folder / "preview-content.json"
    sample = (json.loads(sample_path.read_text(encoding="utf-8"))
              if sample_path.exists() else {})
    filled = fill(markup, sample)
    repeat = sample.get("_repeat")
    if repeat:
        filled = repeat_block(filled, repeat["class"], int(repeat["count"]))
    return filled, css


def with_figures(filled):
    """Real figures in the dt slots, one of each shape, cycling."""
    i = [0]

    def swap(m):
        text = FIGURES[i[0] % len(FIGURES)]
        i[0] += 1
        return m.group(1) + text + m.group(3)
    return re.sub(r"(<dt\b[^>]*>)(.*?)(</dt>)", swap, filled, flags=re.S)


def page_for(name, behaviour, tokens, bundle_file, width, rung="moving", source=None):
    """The pattern in a page shaped so the behaviour has something to do."""
    filled, css = filled_markup(name, source)
    meta = pattern_meta(name)
    # Every check measures a pattern that offers the switch on its moving
    # rung unless it asks for another; a release's own markup is taken as
    # it shipped.
    if source is None and rung and has_switch(meta):
        filled = apply_variants(name, meta, filled, {"motion": rung})
    before = after = ""
    if behaviour == "counter":
        filled = with_figures(filled)
        before = '<section class="behaviour-check-section"><h1>Above</h1>' + FILLER + "</section>"
    elif behaviour == "scrollspy":
        # Four entries pointing at four headings spaced down the page.
        item = re.search(r"<li class=\"article-toc-item\">.*?</li>", filled, re.S).group(0)
        entries = "".join(
            re.sub(r'href="[^"]*"', f'href="#hub-s{k}"', item).replace(
                re.search(r"<a[^>]*>(.*?)</a>", item, re.S).group(1), f"Section {k}")
            for k in range(1, 5))
        filled = filled.replace(item, entries)
        after = "".join(
            f'<section class="behaviour-check-section"><h2 id="hub-s{k}">Section {k}</h2>'
            + FILLER + "</section>" for k in range(1, 5))
    elif behaviour == "carousel":
        if name in CAROUSEL_RUNGS:
            default, rung, item, count = CAROUSEL_RUNGS[name]
            if default not in filled:
                raise SystemExit(f"carousel: {name} no longer ships {default!r} - "
                                 f"re-pick the rung CAROUSEL_RUNGS measures it on")
            filled = repeat_block(filled.replace(default, rung, 1), item, count)
        after = '<section class="behaviour-check-section">' + FILLER + "</section>"
    elif behaviour == "signup":
        # The preview fill writes "#" for the join link; the check needs a
        # real-shaped one, because the member search reads its GUID from it.
        filled = re.sub(r'(<form class="(?:signup-steps-card|signup-card-form)"[^>]*action=")[^"]*"',
                        lambda m: m.group(1) + SIGNUP_JOIN + '"', filled, count=1)
        # The checks ask for the members row as "auto", the same as no
        # setting, and a check that sets members-from replaces this.
        filled = with_settings(filled, 'data-hub-signup-members-from="auto"')
        after = '<section class="behaviour-check-section">' + FILLER + "</section>"
    return SHELL.format(title=f"{name} {behaviour}", tokens=tokens, css=css,
                        bundle=bundle_file, before=before, markup=filled, after=after)


# ---------------------------------------------------------------- measures

VERSION_JS = "() => (window.HubBehaviours && window.HubBehaviours.version) || null"

COUNTER_JS = """
() => Array.from(document.querySelectorAll('[data-hub-module~="counter"] dt'))
        .map(dt => dt.textContent)
"""

SCROLLSPY_JS = """
() => Array.from(document.querySelectorAll('[data-hub-module~="scrollspy"] a[href^="#"]'))
        .map(a => ({ href: a.getAttribute('href'),
                     current: a.getAttribute('aria-current'),
                     marked: a.classList.contains('hub-scrollspy-current') }))
"""

CAROUSEL_JS = """
() => {
  const block = document.querySelector('[data-hub-module~="carousel"]');
  const prev = block && block.querySelector('.hub-carousel-prev');
  const next = block && block.querySelector('.hub-carousel-next');
  const radios = block ? Array.from(block.querySelectorAll('input[type="radio"]')) : [];
  const scroller = block && (/^(auto|scroll)$/.test(getComputedStyle(block).overflowX)
    ? block : Array.from(block.querySelectorAll('ul, ol'))
        .find(l => /^(auto|scroll)$/.test(getComputedStyle(l).overflowX)));
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect();
                      return [Math.round(r.width), Math.round(r.height)]; };
  return {
    controls: !!(prev && next), prevBox: box(prev), nextBox: box(next),
    prevDisabled: prev ? prev.getAttribute('aria-disabled') : null,
    nextDisabled: next ? next.getAttribute('aria-disabled') : null,
    checked: radios.findIndex(r => r.checked), radios: radios.length,
    scrollLeft: scroller ? Math.round(scroller.scrollLeft) : null,
    scrollMax: scroller ? Math.round(scroller.scrollWidth - scroller.clientWidth) : null,
  };
}
"""


class Shell:
    def __init__(self, broken):
        self.broken = broken

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(
            headless=True, args=["--allow-file-access-from-files"])
        self._dir = Path(tempfile.mkdtemp(prefix="lander-behaviours-"))
        for asset in PREVIEW.glob("*.svg"):
            shutil.copy(asset, self._dir / asset.name)
        source = BUNDLE.read_text(encoding="utf-8")
        if self.broken:
            for key, (old, new) in CONTROL_SUBSTITUTIONS.items():
                if old not in source:
                    raise SystemExit(f"control: the {key} substitution no longer matches "
                                     f"lib/hub.js - re-pick the line {old!r}")
                source = source.replace(old, new, 1)
        (self._dir / "hub.js").write_text(source, encoding="utf-8", newline="\n")
        return self

    def __exit__(self, *exc):
        self._browser.close()
        self._pw.stop()
        shutil.rmtree(self._dir, ignore_errors=True)
        return False

    def open(self, html, stem, width=WIDTH, reduced=False, before=None, query="", host=None):
        """The page in a tab, from a file; or, given a `host`, served from
        https://<host>/ out of the same folder, for a behaviour that reads
        the page's host."""
        path = self._dir / f"{stem}.html"
        path.write_text(html, encoding="utf-8", newline="\n")
        tab = self._browser.new_page(
            viewport={"width": width, "height": HEIGHT}, device_scale_factor=1,
            reduced_motion="reduce" if reduced else "no-preference")
        if before:
            before(tab)
        if host:
            def serve(route):
                f = self._dir / route.request.url.split("?", 1)[0].rsplit("/", 1)[-1]
                if not f.is_file():
                    route.fulfill(status=404, body="")
                    return
                kind = {".html": "text/html", ".js": "text/javascript",
                        ".svg": "image/svg+xml"}.get(f.suffix, "application/octet-stream")
                route.fulfill(status=200, content_type=kind, body=f.read_bytes())
            tab.route(f"https://{host}/**", serve)
            tab.goto(f"https://{host}/{stem}.html{query}")
            return tab
        tab.goto(path.as_uri() + query)
        return tab


def check_counter(shell, name, tokens):
    faults = []
    where = f"{name} counter"
    html = page_for(name, "counter", tokens, "hub.js", WIDTH)
    tab = shell.open(html, f"{name}-counter")
    try:
        version = tab.evaluate(VERSION_JS)
        if version != bundle_version():
            return [f"{where}: the bundle did not run (version {version!r} on the page)"]
        # Bring the figures on screen and read them at once, before the
        # count has finished.
        tab.evaluate("() => document.querySelector('[data-hub-module~=\"counter\"]').scrollIntoView()")
        tab.wait_for_timeout(120)
        early = tab.evaluate(COUNTER_JS)
        tab.wait_for_timeout(COUNTER_SETTLE_MS)
        final = tab.evaluate(COUNTER_JS)
    finally:
        tab.close()
    expected = [FIGURES[i % len(FIGURES)] for i in range(len(final))]
    if not final:
        return [f"{where}: no figure found under the counter hook"]
    for i, (got, want) in enumerate(zip(final, expected)):
        if got != want:
            faults.append(f"{where}: figure {i + 1} ends as {got!r} where the page "
                          f"authored {want!r} - the last write is the authored text")
    if early == expected:
        faults.append(f"{where}: no figure had moved 120ms after arriving - the count "
                      f"never ran")
    # Reduced motion: never moves.
    tab = shell.open(html, f"{name}-counter-reduced", reduced=True)
    try:
        tab.evaluate("() => document.querySelector('[data-hub-module~=\"counter\"]').scrollIntoView()")
        tab.wait_for_timeout(150)
        still = tab.evaluate(COUNTER_JS)
    finally:
        tab.close()
    if still != expected:
        faults.append(f"{where}: under reduced motion the figures read {still!r} - "
                      f"the authored figure is the only one allowed")
    faults += motion_faults(shell, name, tokens, "counter")
    return faults


def movement(shell, html, stem, late_css=None):
    """What moved once the first behaviour block had been on screen a
    moment, or None when the bundle did not run. `late_css` arrives after
    the bundle has started, as a slow stylesheet would."""
    tab = shell.open(html, stem)
    try:
        if tab.evaluate(VERSION_JS) != bundle_version():
            return None
        if late_css:
            tab.add_style_tag(content=late_css)
        tab.evaluate("() => document.querySelector('[data-hub-module]').scrollIntoView()")
        tab.wait_for_timeout(MOTION_LOOK_MS)
        return tab.evaluate(MOTION_JS)
    finally:
        tab.close()


def moved(behaviour, got):
    if behaviour == "reveal":
        return got["revealed"] > 0
    if behaviour == "counter":
        return got["figures"] != [FIGURES[i % len(FIGURES)] for i in range(len(got["figures"]))]
    return got["marquee"] > 0


def motion_faults(shell, name, tokens, behaviour):
    """Still on the default rung, moving on its moving rung, and moving on
    the markup and styles LIVE_REF shipped."""
    runs = []
    if has_switch(pattern_meta(name)):
        runs += [("motion=default", page_for(name, behaviour, tokens, "hub.js", WIDTH,
                                             rung="default"), False),
                 ("motion=moving", page_for(name, behaviour, tokens, "hub.js", WIDTH,
                                            rung="moving"), True)]
    else:
        runs.append(("as shipped", page_for(name, behaviour, tokens, "hub.js", WIDTH), True))
    source = shipped(name)
    if source is not None:
        was = lint.parse_header(source[0], PATTERNS / name / "pattern.html")
        if behaviour in {b.strip() for b in was.get("behaviours", "").split(",")}:
            runs.append((f"as {LIVE_REF} shipped it",
                         page_for(name, behaviour, tokens, "hub.js", WIDTH,
                                  source=source[:2]),
                         True))
    faults = []
    for i, (label, html, want) in enumerate(runs):
        got = movement(shell, html, f"{name}-{behaviour}-motion-{i}")
        if got is None:
            return [f"{name} {behaviour}: the bundle did not run"]
        if moved(behaviour, got) != want:
            faults.append(f"{name} {behaviour}: {label} " + (
                "stayed still - it has to move" if want
                else "moved - still means nothing moves"))
    return faults


def check_reveal(shell, name, tokens):
    return motion_faults(shell, name, tokens, "reveal")


def check_still_means_still(shell, tokens):
    """A block that sets or inherits --hub-motion: none is left as authored;
    a page whose styles never set it moves exactly as it always has."""
    faults = []
    after = '<section class="behaviour-check-section">' + FILLER + "</section>"
    for behaviour, block in STILL_BLOCKS.items():
        for i, (label, css, want) in enumerate(STILL_STATES):
            html = SHELL.format(title=f"still {behaviour}", tokens=tokens, css=css,
                                bundle="hub.js", before="",
                                markup=f'<section class="still-around">{block}</section>',
                                after=after)
            got = movement(shell, html, f"still-{behaviour}-{i}")
            if got is None:
                return [f"still {behaviour}: the bundle did not run"]
            if moved(behaviour, got) != want:
                faults.append(f"still {behaviour}: with {label} it " + (
                    "stayed still - a page that never set the switch moves as it always did"
                    if want else "moved - a block built still stays still"))
    # Styles that arrive after the bundle has started: the block moves as it
    # would have, and nothing it hid is left hidden.
    html = SHELL.format(title="still late", tokens=tokens, css="", bundle="hub.js",
                        before="", after=after,
                        markup=f'<section class="still-around">{STILL_BLOCKS["reveal"]}</section>')
    got = movement(shell, html, "still-late",
                   late_css="[data-hub-module] { --hub-motion: none; }")
    if got is None or got["pending"]:
        faults.append("late reveal: styles that arrived after the bundle left "
                      f"{got['pending'] if got else 'the page'} hidden")
    return faults


def check_scrollspy(shell, name, tokens):
    where = f"{name} scrollspy"
    html = page_for(name, "scrollspy", tokens, "hub.js", WIDTH)
    tab = shell.open(html, f"{name}-scrollspy")
    try:
        version = tab.evaluate(VERSION_JS)
        if version != bundle_version():
            return [f"{where}: the bundle did not run (version {version!r} on the page)"]
        top = tab.evaluate(SCROLLSPY_JS)
        tab.evaluate("() => { const h = document.getElementById('hub-s3'); "
                     "window.scrollTo(0, h.offsetTop - 40); }")
        tab.wait_for_timeout(150)
        mid = tab.evaluate(SCROLLSPY_JS)
    finally:
        tab.close()
    faults = []
    if not top or len(top) < 4:
        return [f"{where}: fewer than four contents links were built ({len(top)})"]
    if any(l["current"] or l["marked"] for l in top):
        faults.append(f"{where}: a link is current at the top of the page, above "
                      f"the first heading")
    current = [l["href"] for l in mid if l["current"] == "true" and l["marked"]]
    if current != ["#hub-s3"]:
        faults.append(f"{where}: with the third heading passed, the current link(s) "
                      f"read {current} - one link, #hub-s3, should carry aria-current "
                      f"and the state class")
    return faults


# ---------------------------------------------------------------- currency

CURRENCIES = (("gbp", "Pounds"), ("usd", "US dollars"), ("aud", "Australian dollars"),
              ("eur", "Euros"), ("zar", "Rand"), ("nzd", "New Zealand dollars"))
CURRENCY_OPTION = re.compile(r'<label class="currency-switch-option">.*?</label>\s*', re.S)
# What a reader sees of each price: the currencies drawn, and what is drawn
# between them.
CURRENCY_SHOWN_JS = """
() => Array.from(document.querySelectorAll('.currency-switch-price')).map(w =>
  Array.from(w.children).filter(s => getComputedStyle(s).display !== 'none').map(s => ({
    text: s.textContent, lead: getComputedStyle(s, '::before').content })))
"""
CURRENCY_BOXES_JS = """
() => ({ scroll: document.documentElement.scrollWidth,
         drawn: getComputedStyle(document.querySelector('.currency-switch')).display,
         tops: Array.from(document.querySelectorAll('.currency-switch-option')).map(o => {
           const r = o.getBoundingClientRect(); return [Math.round(r.top), r.width, r.height]; }) })
"""
CURRENCY_STATE_JS = """
() => { const g = document.querySelector('[data-hub-module~="currency"]');
        const s = g.querySelector('[role="status"]');
        const on = g.querySelector('input:checked');
        let kept = null; try { kept = localStorage.getItem('hub-currency'); } catch (e) {}
        return { picked: on ? on.value : null, said: s ? s.textContent : null, kept,
                 heard: window.__hubCurrency || [] }; }
"""


def currency_page(name, tokens, bundle_file, count, picked=0, cannot_switch=False):
    """The switch with `count` currencies and two prices under it, each
    written once per currency in the options' order."""
    filled, css = filled_markup(name)
    option = CURRENCY_OPTION.search(filled).group(0)
    if " checked" not in option or 'value="' not in option:
        raise SystemExit(f"currency: {name}'s option no longer ships a value and "
                         f"`checked` - the check builds its options from both")
    built = "".join(
        re.sub(r"(<span class=\"currency-switch-name\">).*?(</span>)",
               lambda m, label=label: m.group(1) + label + m.group(2),
               re.sub(r'value="[^"]*"', f'value="{code}"', option, count=1)
               .replace(" checked", " checked" if k == picked else "", 1), count=1, flags=re.S)
        for k, (code, label) in enumerate(CURRENCIES[:count]))
    filled = CURRENCY_OPTION.sub("", filled, count=len(CURRENCY_OPTION.findall(filled)) - 1)
    filled = CURRENCY_OPTION.sub(lambda m: built, filled, count=1)
    if cannot_switch:
        # A browser without :has(), as the stylesheet sees one.
        if css.count("selector(:has(*))") != 2:
            raise SystemExit(f"currency: {name} no longer asks whether the browser can "
                             f"switch in two places - re-read its @supports rules")
        css = css.replace("selector(:has(*))", "selector(:hub-check-absent(*))")
    prices = "".join(
        f'<p>Plan {n}: <span class="currency-switch-price">'
        + "".join(f"<span>{n}-{code}</span>" for code, _ in CURRENCIES[:count])
        + "</span> a week</p>" for n in (1, 2))
    return SHELL.format(title=f"{name} currency", tokens=tokens, css=css, bundle=bundle_file,
                        before="", markup=filled, after=prices)


def check_currency(shell, name, tokens):
    where = f"{name} currency"
    faults = []
    codes = [c for c, _ in CURRENCIES]

    def only(shown, code):
        return all([s["text"] for s in price] == [f"{n}-{code}"] and price[0]["lead"] == "none"
                   for n, price in enumerate(shown, 1)) and len(shown) == 2

    # The stylesheet alone, six currencies on the narrowest phone.
    tab = shell.open(currency_page(name, tokens, "no-bundle.js", 6), f"{name}-currency-css", width=320)
    try:
        if tab.evaluate(VERSION_JS):
            return [f"{where}: the page with no bundle ran one"]
        boxes = tab.evaluate(CURRENCY_BOXES_JS)
        for k, code in enumerate(codes):
            if k:
                tab.click(f".currency-switch-option:nth-of-type({k + 1})")
            shown = tab.evaluate(CURRENCY_SHOWN_JS)
            if not only(shown, code):
                faults.append(f"{where}: with no bundle and option {k + 1} picked the prices read "
                              f"{[[s['text'] for s in p] for p in shown]} - {code} alone, in both")
    finally:
        tab.close()
    if boxes["scroll"] > 321:
        faults.append(f"{where}: six options scroll a 320px screen sideways ({boxes['scroll']}px)")
    small = [b for b in boxes["tops"] if min(b[1], b[2]) < TAP_MIN - 0.5]
    if small or len(boxes["tops"]) != 6:
        faults.append(f"{where}: {len(small)} of {len(boxes['tops'])} options are under {TAP_MIN}px")
    if len({b[0] for b in boxes["tops"]}) < 2:
        faults.append(f"{where}: six options did not wrap at 320px")

    # Nothing picked: the page's first currency.
    tab = shell.open(currency_page(name, tokens, "no-bundle.js", 3, picked=None),
                     f"{name}-currency-none", width=PHONE)
    try:
        shown = tab.evaluate(CURRENCY_SHOWN_JS)
    finally:
        tab.close()
    if not only(shown, codes[0]):
        faults.append(f"{where}: with nothing picked the prices read "
                      f"{[[s['text'] for s in p] for p in shown]} - the first currency alone")

    # A browser that cannot switch: no choices, every currency.
    tab = shell.open(currency_page(name, tokens, "no-bundle.js", 3, cannot_switch=True),
                     f"{name}-currency-fallback", width=PHONE)
    try:
        shown = tab.evaluate(CURRENCY_SHOWN_JS)
        boxes = tab.evaluate(CURRENCY_BOXES_JS)
    finally:
        tab.close()
    every = all([s["text"] for s in price] == [f"{n}-{c}" for c in codes[:3]]
                and [s["lead"] != "none" for s in price] == [False, True, True]
                for n, price in enumerate(shown, 1))
    if not every or boxes["drawn"] != "none" or boxes["scroll"] > PHONE + 1:
        faults.append(f"{where}: where the browser cannot switch, the choices are drawn "
                      f"{boxes['drawn']!r} and the prices read {[[s['text'] for s in p] for p in shown]} - "
                      f"no choices, and every currency side by side with a mark between")

    # With the bundle: kept, said, and opened on again.
    def listen(page):
        page.add_init_script("addEventListener('hub:currency:change', e => "
                             "(window.__hubCurrency = window.__hubCurrency || []).push(e.detail.currency))")
    tab = shell.open(currency_page(name, tokens, "hub.js", 3), f"{name}-currency", width=PHONE, before=listen)
    try:
        version = tab.evaluate(VERSION_JS)
        if version != bundle_version():
            return faults + [f"{where}: the bundle did not run (version {version!r} on the page)"]
        tab.evaluate("() => { try { localStorage.removeItem('hub-currency'); } catch (e) {} }")
        tab.reload()
        tab.wait_for_function(VERSION_JS)
        first = tab.evaluate(CURRENCY_STATE_JS)
        opened = tab.evaluate(CURRENCY_SHOWN_JS)
        tab.click(".currency-switch-option:nth-of-type(2)")
        after = tab.evaluate(CURRENCY_STATE_JS)
        switched = tab.evaluate(CURRENCY_SHOWN_JS)
        tab.reload()
        tab.wait_for_function(VERSION_JS)
        tab.wait_for_timeout(100)
        again = tab.evaluate(CURRENCY_STATE_JS)
        reopened = tab.evaluate(CURRENCY_SHOWN_JS)
        tab.evaluate("() => { try { localStorage.removeItem('hub-currency'); } catch (e) {} }")
    finally:
        tab.close()
    if first["picked"] != codes[0] or not only(opened, codes[0]) or first["said"] != "":
        faults.append(f"{where}: a first visit opened on {first['picked']!r} saying {first['said']!r} - "
                      f"the first currency, with a status line that has said nothing yet")
    if after["picked"] != codes[1] or not only(switched, codes[1]):
        faults.append(f"{where}: the second option picked, the prices did not follow")
    if after["said"] != f"Prices shown in {CURRENCIES[1][1]}":
        faults.append(f"{where}: the change was said as {after['said']!r} - "
                      f"'Prices shown in {CURRENCIES[1][1]}', in the group's status line")
    if after["kept"] != codes[1] or after["heard"] != [codes[1]]:
        faults.append(f"{where}: the choice was kept as {after['kept']!r} and announced to the page "
                      f"as {after['heard']} - {codes[1]!r}, once")
    if again["picked"] != codes[1] or not only(reopened, codes[1]):
        faults.append(f"{where}: opened again, the page shows {again['picked']!r} - the currency "
                      f"picked before, {codes[1]!r}")
    if again["heard"]:
        faults.append(f"{where}: opening on the kept currency announced a change nobody made")
    return faults


def press(tab, which):
    """A DOM click, not a pointer click: the driver refuses to click a control
    carrying aria-disabled, and a disabled control ignoring a press is one of
    the things this gate has to be able to see."""
    tab.evaluate("w => document.querySelector('[data-hub-module~=\"carousel\"] .hub-carousel-' + w).click()", which)


def check_carousel(shell, name, tokens):
    where = f"{name} carousel"
    faults = []
    html = page_for(name, "carousel", tokens, "hub.js", WIDTH, rung=CAROUSEL_MOTION.get(name, "moving"))
    tab = shell.open(html, f"{name}-carousel")
    try:
        version = tab.evaluate(VERSION_JS)
        if version != bundle_version():
            return [f"{where}: the bundle did not run (version {version!r} on the page)"]
        tab.wait_for_timeout(100)
        first = tab.evaluate(CAROUSEL_JS)
        if not first["controls"]:
            return [f"{where}: no previous and next controls were built inside the block"]
        press(tab, "next")
        tab.wait_for_timeout(600)
        after_next = tab.evaluate(CAROUSEL_JS)
        press(tab, "prev")
        tab.wait_for_timeout(600)
        after_prev = tab.evaluate(CAROUSEL_JS)
        if first["radios"]:
            press(tab, "prev")
            tab.wait_for_timeout(100)
            wrapped = tab.evaluate(CAROUSEL_JS)
        else:
            wrapped = None
            # Walk to the end and expect the next control to disable.
            for _ in range(12):
                press(tab, "next")
                tab.wait_for_timeout(350)
            end = tab.evaluate(CAROUSEL_JS)
    finally:
        tab.close()
    if first["radios"]:
        if after_next["checked"] != 1:
            faults.append(f"{where}: next left slide {after_next['checked'] + 1} checked "
                          f"where slide 2 should be")
        if after_prev["checked"] != 0:
            faults.append(f"{where}: previous left slide {after_prev['checked'] + 1} "
                          f"checked where slide 1 should be")
        if wrapped["checked"] != first["radios"] - 1:
            faults.append(f"{where}: previous from the first slide left slide "
                          f"{wrapped['checked'] + 1} checked; it should wrap to the last")
    else:
        if not (after_next["scrollLeft"] or 0) > 0:
            faults.append(f"{where}: next did not move the scroller "
                          f"(scrollLeft {after_next['scrollLeft']})")
        if (after_prev["scrollLeft"] or 0) > 1:
            faults.append(f"{where}: previous did not bring the scroller back "
                          f"(scrollLeft {after_prev['scrollLeft']})")
        if first["prevDisabled"] != "true":
            faults.append(f"{where}: the previous control is not disabled at the start")
        if end["nextDisabled"] != "true":
            faults.append(f"{where}: the next control is not disabled at the end "
                          f"(scrollLeft {end['scrollLeft']} of {end['scrollMax']})")
    # No bundle: nothing built.
    plain = html.replace('<script type="module" src="hub.js"></script>', "")
    tab = shell.open(plain, f"{name}-carousel-plain")
    try:
        tab.wait_for_timeout(100)
        bare = tab.evaluate(CAROUSEL_JS)
    finally:
        tab.close()
    if bare["controls"]:
        faults.append(f"{where}: controls are present with no bundle on the page - "
                      f"the authored render carries none")
    # Phone: thumb-sized controls.
    tab = shell.open(html, f"{name}-carousel-phone", width=PHONE)
    try:
        tab.wait_for_timeout(100)
        phone = tab.evaluate(CAROUSEL_JS)
    finally:
        tab.close()
    for label, box in (("previous", phone["prevBox"]), ("next", phone["nextBox"])):
        if not box or min(box) < TAP_MIN:
            faults.append(f"{where}: the {label} control is {box} at {PHONE}px, under "
                          f"the {TAP_MIN}px thumb target")
    # Phone: the controls hold their place while the carousel is operated. A
    # control that moves as the rail does is one the reader has to chase, and a
    # thumb already travelling towards it lands on a photograph instead. This is
    # the half a working control can still fail: the two above prove it is built,
    # big enough and moves the slide, all of which stay true of a button that
    # will not stay still. Phone width because that is where a control is aimed
    # at rather than clicked, and where the scrollport is narrowest.
    tab = shell.open(html, f"{name}-carousel-stability", width=PHONE)
    try:
        tab.wait_for_timeout(100)
        travel = tab.evaluate(CAROUSEL_STABILITY_JS)
    finally:
        tab.close()
    if travel.get("controls"):
        for label in ("previous", "next"):
            moved = travel["moved"][label]
            if moved > CONTROL_DRIFT_MAX:
                faults.append(
                    f"{where}: the {label} control moves {moved}px across the "
                    f"carousel's range at {PHONE}px, over the {CONTROL_DRIFT_MAX}px "
                    f"a control may travel - it sits at {travel['seen'][label]}")
            if not travel["visible"][label]:
                faults.append(f"{where}: the {label} control leaves the viewport "
                              f"while the carousel is operated")
    # Every placement the registry offers, on this pattern's own markup. A
    # placement is an option a page can set, so each one is a way this pattern
    # can ship: "none" has to build nothing at all, and anything else has to
    # record what it resolved to and still hold its controls still.
    for asked in ("none", "edges"):
        marked = CAROUSEL_HOOK.sub(
            lambda m: f'{m.group(0)} data-hub-carousel-controls="{asked}"', html, count=1)
        tab = shell.open(marked, f"{name}-carousel-controls-{asked}", width=PHONE)
        try:
            tab.wait_for_timeout(100)
            placed = tab.evaluate(CAROUSEL_PLACEMENT_JS)
        finally:
            tab.close()
        used = placed.get("used")
        if asked == "none":
            if placed["controls"]:
                faults.append(f"{where}: controls are built with "
                              f'data-hub-carousel-controls="none"')
            if used != "none":
                faults.append(f'{where}: asked for "none" and recorded "{used}"')
            continue
        if used not in ("edges", "under"):
            faults.append(f'{where}: asked for "edges" and recorded "{used}" - '
                          f"the placement in force is not one the registry offers")
        if not placed["controls"]:
            faults.append(f'{where}: no controls built for "{asked}", which '
                          f"resolved to \"{used}\"")
        elif placed["nameKept"] is not True:
            faults.append(f"{where}: a control in the {used} placement lost its "
                          f"label as its accessible name")
    return faults


CAROUSEL_STABILITY_JS = """
async () => {
  const block = document.querySelector('[data-hub-module~="carousel"]');
  const prev = block && block.querySelector('.hub-carousel-prev');
  const next = block && block.querySelector('.hub-carousel-next');
  if (!prev || !next) return { controls: false };
  const scroller = /^(auto|scroll)$/.test(getComputedStyle(block).overflowX)
    ? block : Array.from(block.querySelectorAll('ul, ol'))
        .find(l => /^(auto|scroll)$/.test(getComputedStyle(l).overflowX));
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const seen = { previous: [], next: [] };
  const vis = { previous: true, next: true };
  const sample = () => {
    for (const [label, el] of [['previous', prev], ['next', next]]) {
      const r = el.getBoundingClientRect();
      seen[label].push(Math.round(r.left));
      if (r.right < 1 || r.left > window.innerWidth - 1) vis[label] = false;
    }
  };
  sample();
  if (scroller) {
    // A scroller moves continuously, so walk its whole range rather than
    // trusting the ends: a control can sit still at both and travel between.
    const max = scroller.scrollWidth - scroller.clientWidth;
    for (const frac of [0.25, 0.5, 0.75, 1]) {
      scroller.scrollLeft = Math.round(max * frac);
      await wait(160);
      sample();
    }
  } else {
    // A radio carousel moves in steps; one full lap covers every state.
    const radios = Array.from(block.querySelectorAll('input[type="radio"]'));
    for (let i = 0; i < Math.max(radios.length, 1); i++) {
      next.click();
      await wait(160);
      sample();
    }
  }
  const spread = xs => Math.max(...xs) - Math.min(...xs);
  return {
    controls: true,
    moved: { previous: spread(seen.previous), next: spread(seen.next) },
    visible: vis,
    seen,
  };
}
"""


CAROUSEL_PLACEMENT_JS = """
() => {
  const block = document.querySelector('[data-hub-module~="carousel"]');
  const prev = block && block.querySelector('.hub-carousel-prev');
  const next = block && block.querySelector('.hub-carousel-next');
  const asked = block ? block.getAttribute('data-hub-carousel-prev-label') : null;
  return {
    used: block ? block.getAttribute('data-hub-carousel-controls-used') : null,
    controls: !!(prev && next),
    // The words stay the control's accessible name in every placement, even
    // where the look replaces them with an arrow.
    nameKept: prev && next
      ? (prev.textContent.trim() === (asked || 'Previous') || prev.textContent.trim().length > 0)
        && next.textContent.trim().length > 0
      : null,
  };
}
"""


SIGNUP_PARTS_JS = """
() => Array.from(document.querySelectorAll('[data-hub-signup-part]'))
        .filter(p => p.offsetParent !== null).map(p => p.getAttribute('data-hub-signup-part'))
"""


# The members row as it stands: the faces showing and built, whether the row
# spills, how many lines its caption takes, and the same with one more face
# showed - the face a row that fills would have taken if it had room.
FILL_JS = """
(name) => {
  const strip = document.querySelector(`.${name}-members`);
  if (!strip || strip.offsetParent === null) return null;
  const faces = Array.from(strip.querySelectorAll(`.${name}-face`));
  const line = strip.querySelector('p');
  const lines = () => {
    if (!line) return 0;
    const r = document.createRange();
    r.selectNodeContents(line);
    return new Set(Array.from(r.getClientRects()).map((b) => Math.round(b.bottom))).size;
  };
  const over = () => strip.scrollWidth > strip.clientWidth + 1;
  const now = { faces: faces.filter((f) => !f.hidden).length, built: faces.length, over: over(),
                lines: lines(), caption: !!line, more: null };
  const next = faces.find((f) => f.hidden);
  if (next) {
    next.hidden = false;
    now.more = { over: over(), lines: lines() };
    next.hidden = true;
  }
  return now;
}
"""


def fill_fault(got, found=None):
    """What is wrong with a members row that should fill, or None. `found`,
    the members the search answered with: a row that builds fewer than that
    cannot show more as it widens."""
    found = len(SIGNUP_MEMBERS) if found is None else found
    if not got:
        return "no members row showed"
    if got["built"] < found:
        return f"{got['built']} of the {found} members found were built, {got['faces']} showing"
    if got["over"]:
        return f"{got['faces']} faces spill out of the row"
    if got["caption"] and got["faces"] > 4 and got["lines"] > 2:
        return f"{got['faces']} faces left the line {got['lines']} lines - two at most past four faces"
    more = got["more"]
    if more and not more["over"] and not (got["caption"] and got["faces"] + 1 > 4 and more["lines"] > 2):
        return f"{got['faces']} of {got['built']} faces left room for another"
    return None


def signup_stub(members, searches=None):
    """Answer the member search, serve the places, and keep the hand-off instead
    of following it. `searches`, a list, collects every member search made."""
    def before(tab):
        def answer(route):
            if searches is not None:
                searches.append(route.request.url)
            if members is None:
                route.fulfill(status=502, body="")
            else:
                route.fulfill(status=200, content_type="application/json",
                              headers={"Access-Control-Allow-Origin": "*"},
                              body=json.dumps(members))
        tab.route("**/api/hs/quicksearch**", answer)
        tab.route("https://example.invalid/**", lambda r: r.abort())

        def places(route):
            f = ROOT / "lib" / "places" / route.request.url.rsplit("/", 1)[-1]
            if f.is_file():
                route.fulfill(status=200, content_type="application/json",
                              headers={"Access-Control-Allow-Origin": "*"}, body=f.read_text(encoding="utf-8"))
            else:
                route.fulfill(status=404, body="")
        # Registered after the abort above, so it is asked first.
        tab.route(SIGNUP_PLACES + "**", places)
        tab.add_init_script("addEventListener('hub:signup:handoff', "
                            "e => { window.__signupHandoff = e.detail.url })")
        # The platform's record of the page, as its footer script sets it.
        tab.add_init_script("window.templateInfo = {template_name: 'Canvas Studio', "
                            "page_guid: 'abc123def456', template_lang: 'en', "
                            "template_brand_lang: 'en', is_prod: true}")
    return before


def tap(tab, selector):
    """A real press at the middle of the thing, as a finger makes one - once it
    has stopped moving. A step change scrolls the card up smoothly and the
    member strip can arrive above it, and a press measured mid-move lands on
    whatever slid under it."""
    target = tab.locator(selector).first
    box = target.bounding_box()
    # Off the screen, a finger scrolls to it first; a press at coordinates
    # past the viewport lands on nothing.
    if box and (box["y"] < 0 or box["y"] + box["height"] > (tab.viewport_size or {}).get("height", HEIGHT)):
        target.evaluate("e => e.scrollIntoView({ block: 'center' })")
        box = target.bounding_box()
    for _ in range(40):
        tab.wait_for_timeout(50)
        again = target.bounding_box()
        if again == box:
            break
        box = again
    # Nothing showing to press: the press is not made, and whatever the check
    # reads next says what the card did instead.
    if box is None:
        return
    tab.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)


def with_settings(html, attrs):
    """The card with `attrs` on it, each replacing any value the sample gave
    the same setting: a browser keeps the first of two equal attributes."""
    for setting in re.findall(r"(data-hub-signup-[\w-]+)=", attrs):
        html = re.sub(rf'\s{setting}="[^"]*"', "", html, count=1)
    return html.replace('data-hub-module="signup"', f'data-hub-module="signup" {attrs}', 1) if attrs else html


def answer_part(tab, name, part):
    """One question answered as a visitor answers it, the same way on any
    bundle: a woman, looking for men, a town typed in full, a date typed into
    the boxes (a wheel, where one shows, writes into the same boxes), the
    first interest, and a name and email with the box ticked."""
    face = 'input[name="{0}"][value="{1}"] + .' + name + '-opt-face'
    if part == "iam":
        tap(tab, face.format("mt", 2))
    elif part == "seeking":
        tap(tab, face.format("lf", 1))
    elif part == "location":
        town = tab.locator('[data-hub-signup-part="location"] input[role="combobox"]')
        if town.count() and town.is_visible():
            town.focus()
            town.press_sequentially("Islington", delay=20)
            tab.wait_for_timeout(300)
    elif part == "dob":
        tab.evaluate("""() => [['dd', '14'], ['dm', '8'], ['dy', '1992']].forEach(([n, v]) => {
          const box = document.querySelector(`input[name="${n}"]`);
          box.value = v;
          box.dispatchEvent(new Event('input', { bubbles: true }));
        })""")
    elif part in ("intent", "enjoy"):
        tap(tab, f'[data-hub-signup-part="{part}"] .{name}-chip')
    elif part == "email":
        tab.locator('[data-hub-signup-part="email"] input').first.fill("Sam Lee")
        tab.fill('input[name="em"]', "sam@example.com")
        tab.check('[data-hub-signup-part="email"] input[type="checkbox"]')


def open_card(shell, html, stem, width=PHONE, query="", searches=None, stub=None, host=None):
    """A card page opened under reduced motion - a tapped answer moves on at
    once, so a walk never races the card - with the member search, places and
    hand-off stubbed and every step event kept in window.__signupSteps."""
    def before(tab):
        (stub or signup_stub(SIGNUP_MEMBERS, searches))(tab)
        tab.add_init_script("window.__signupSteps = []; addEventListener('hub:signup:step', "
                            "e => window.__signupSteps.push(e.detail))")
    tab = shell.open(html, stem, width=width, reduced=True, before=before, query=query, host=host)
    tab.wait_for_timeout(300)
    return tab


def walk_to(tab, name, stop):
    """Answer each screen as it comes and go on, until a screen holds `stop`;
    every screen's questions on the way, in order, the last one included."""
    seen = []
    for _ in range(10):
        parts = tab.evaluate(SIGNUP_PARTS_JS)
        seen.append(parts)
        if stop in parts or not parts:
            break
        for part in parts:
            answer_part(tab, name, part)
        tab.wait_for_timeout(300)
        if tab.evaluate(SIGNUP_PARTS_JS) == parts:
            # The last screen has no Next: a walk that reaches it stops.
            if not tab.locator(f".{name}-next").is_visible():
                break
            tap(tab, f".{name}-next")
            tab.wait_for_timeout(400)
    return seen


def hand_off(tab, name):
    """Answer the email step, send the card, and the hand-off's fields."""
    answer_part(tab, name, "email")
    tap(tab, f".{name}-submit")
    # Read at once: under reduced motion the card leaves for the join link
    # 200ms after the hand-off, and the page with it.
    tab.wait_for_timeout(100)
    url = tab.evaluate("() => window.__signupHandoff || ''")
    return dict(p.split("=", 1) for p in url.split("?", 1)[-1].split("&") if "=" in p) if url else {}


def check_signup_choices(shell, name, tokens):
    """The card's batch-one settings, each set and each checked against what
    it promises: screens, the line after an answer, the members row, the
    markers, the preview step and the long-answer layout."""
    where = f"{name} signup settings"
    faults = []
    html = page_for(name, "signup", tokens, "hub.js", PHONE)

    def walk(attrs, width=PHONE, stem="screens"):
        tab = open_card(shell, with_settings(html, attrs), f"{name}-signup-{stem}-{width}", width=width)
        try:
            seen = walk_to(tab, name, "email")
            fields = hand_off(tab, name) if seen and "email" in seen[-1] else {}
        finally:
            tab.close()
        return seen, fields

    # The sample's places do not load, so its location step drops.
    today = [["iam"], ["seeking"], ["dob"], ["intent"], ["enjoy"], ["email"]]
    seen, fields = walk('data-hub-signup-screens="iam seeking | dob | email"')
    if seen != [["iam", "seeking"], ["dob"], ["email"]]:
        faults.append(f"{where}: screens='iam seeking | dob | email' showed {seen!r}")
    elif fields.get("mt") != "2" or "interests" in fields:
        faults.append(f"{where}: with the interest steps left out of screens the hand-off sent 'I am' "
                      f"{fields.get('mt')!r} and interests {fields.get('interests')!r} - the answers given, "
                      f"and no interests")
    seen, fields = walk('data-hub-signup-screens="iam | seeking | email"', stem="no-dob")
    if seen != [["iam"], ["seeking"], ["email"]] or {"dd", "dm", "dy"} & set(fields) or fields.get("mt") != "2":
        faults.append(f"{where}: a date of birth left to the join flow showed {seen!r} and sent "
                      f"{ {k: fields.get(k) for k in ('mt', 'dd', 'dm', 'dy')} } - not asked and not sent, "
                      f"the other answers sent")
    # "Looking for" may come anywhere; the members wait for it (below).
    seen, fields = walk('data-hub-signup-screens="iam dob | seeking | email"', stem="seeking-late")
    if seen != [["iam", "dob"], ["seeking"], ["email"]] or fields.get("lf") != "1":
        faults.append(f"{where}: screens='iam dob | seeking | email' showed {seen!r} and sent lf="
                      f"{fields.get('lf')!r} - 'looking for' after the date of birth, as written")
    for bad, why in (("email | iam seeking", "email not in the last screen"),
                     ("Iam seeking | dob | email", "a step it does not know"),
                     ("iam | iam seeking | email", "a step named twice")):
        seen, _ = walk(f'data-hub-signup-screens="{bad}"', stem="bad")
        if seen != today:
            faults.append(f"{where}: screens='{bad}' ({why}) showed {seen!r} - ignored whole, for today's grouping")
    seen, _ = walk('data-hub-signup-screens="  iam   seeking |dob| email | "', stem="loose")
    if seen != [["iam", "seeking"], ["dob"], ["email"]]:
        faults.append(f"{where}: screens with stray spaces and a trailing '|' showed {seen!r}")
    seen, _ = walk('data-hub-signup-screens="iam | seeking location | dob | email"', stem="no-places")
    if seen != [["iam"], ["seeking"], ["dob"], ["email"]]:
        faults.append(f"{where}: places that would not load beside 'looking for' showed {seen!r} - the "
                      f"location goes and 'looking for' keeps its screen")
    seen, _ = walk('data-hub-signup-screens="iam | seeking | dob | email" '
                   'data-hub-signup-screens-wide="iam seeking dob email"', width=WIDTH, stem="wide")
    if seen != [["iam", "seeking", "dob", "email"]]:
        faults.append(f"{where}: screens-wide with every question on one screen showed {seen!r} at {WIDTH}px")
    # A screen of the page's own asks its questions in the order written.
    tab = open_card(shell, with_settings(html, 'data-hub-signup-screens="iam | seeking | intent dob | enjoy | email"'),
                    f"{name}-signup-screens-order")
    try:
        walk_to(tab, name, "dob")
        intent_first = tab.evaluate(
            "() => !!(document.querySelector('[data-hub-signup-part=\"intent\"]').compareDocumentPosition("
            "document.querySelector('[data-hub-signup-part=\"dob\"]')) & Node.DOCUMENT_POSITION_FOLLOWING)")
    finally:
        tab.close()
    if not intent_first:
        faults.append(f"{where}: screens 'intent dob' put the date of birth first - the order written is the order asked")
    # Across 60rem the visitor stays with the question they were on.
    tab = open_card(shell, with_settings(html, 'data-hub-signup-screens="iam | seeking | dob | intent | email" '
                                                'data-hub-signup-screens-wide="iam seeking | dob intent | email"'),
                    f"{name}-signup-screens-resize")
    try:
        walk_to(tab, name, "dob")
        tab.set_viewport_size({"width": WIDTH, "height": HEIGHT})
        tab.wait_for_timeout(500)
        wide_parts = tab.evaluate(SIGNUP_PARTS_JS)
        kept = tab.evaluate("() => (document.querySelector('input[name=\"mt\"]:checked') || {}).value || ''")
    finally:
        tab.close()
    if wide_parts != ["dob", "intent"] or kept != "2":
        faults.append(f"{where}: widened on the date of birth, the card showed {wide_parts!r} with 'I am' "
                      f"{kept!r} - the date of birth beside the first interest step, every answer kept")
    # With its own order, "looking for" may come last: the members wait for
    # it, no search made before, then show the members it asks for. A fixed
    # answer, or one ticked from "I am", does not wait.
    late = 'data-hub-signup-screens="iam | dob | seeking email"'
    searches = []
    tab = open_card(shell, with_settings(html, late), f"{name}-signup-members-late", searches=searches)
    try:
        held = []
        for part in ("iam", "dob"):
            held.append(tab.locator(f".{name}-members").is_visible())
            walk_to(tab, name, "seeking" if part == "dob" else "dob")
        held.append(tab.locator(f".{name}-members").is_visible())
        asked_before = len(searches)
        answer_part(tab, name, "seeking")
        tab.wait_for_timeout(800)
        shown = tab.locator(f".{name}-members").is_visible()
        faces = tab.locator(f".{name}-members img:visible").count()
    finally:
        tab.close()
    if any(held) or asked_before or not shown or not faces or not searches or \
            "membertypes=male" not in searches[-1]:
        faults.append(f"{where}: with 'looking for' last the members showed {held!r} before it was answered "
                      f"({asked_before} search(es)), then {faces} face(s) from "
                      f"{searches[-1] if searches else None!r} - none and no search until it is answered, "
                      f"then the men it asked for")
    fixed_lf = re.sub(rf'<fieldset class="{name}-step" data-hub-signup-part="seeking">.*?</fieldset>',
                      '<input type="hidden" name="lf" value="1">', html, count=1, flags=re.S)
    for label, attrs, page in (("seeking=opposite", late + ' data-hub-signup-seeking="opposite"', html),
                               ("a fixed 'looking for'", late, fixed_lf)):
        tab = open_card(shell, with_settings(page, attrs), f"{name}-signup-members-settled")
        try:
            tab.wait_for_timeout(600)
            shown = tab.locator(f".{name}-members").is_visible()
        finally:
            tab.close()
        if not shown:
            faults.append(f"{where}: with 'looking for' last and {label}, the members waited - they show "
                          f"from the start")
    # The line after an answer: only the moments messages names, and with
    # messages-keep="step" one step only. Without either, as live cards show it.
    quiet = re.sub(r'\sdata-hub-signup-(platform|say-[a-z]+|messages[a-z-]*)="[^"]*"', "", html)

    def lines_page(attrs):
        return with_settings(quiet, f'data-hub-signup-messages-from="{SIGNUP_MESSAGES}" {attrs}'.strip())

    def cheer(tab):
        tab.wait_for_timeout(400)
        box = tab.locator(f".{name}-cheer")
        return box.inner_text().strip() if box.count() and box.is_visible() else None

    for attrs, want_iam, label in (('data-hub-signup-messages="seeking"', False, "messages='seeking'"),
                                   ('data-hub-signup-messages="Seeking  bogus"', True,
                                    "messages naming no moment it knows")):
        tab = open_card(shell, lines_page(attrs), f"{name}-signup-moments", stub=messages_stub(SIGNUP_MEMBERS, None))
        try:
            answer_part(tab, name, "iam")
            after_iam = cheer(tab)
            answer_part(tab, name, "seeking")
            after_seeking = cheer(tab)
        finally:
            tab.close()
        if (after_iam is not None) != want_iam or after_seeking is None:
            faults.append(f"{where}: {label} said {after_iam!r} after 'I am' and {after_seeking!r} after "
                          f"'looking for' - " + ("every moment speaks, as with on" if want_iam
                                                  else "nothing after 'I am', a line after 'looking for'"))
    for keep, gone in (("", False), ('data-hub-signup-messages-keep="step"', True)):
        tab = open_card(shell, lines_page(keep), f"{name}-signup-keep-{int(gone)}",
                        stub=messages_stub(SIGNUP_MEMBERS, None))
        try:
            walk_to(tab, name, "seeking")
            answer_part(tab, name, "seeking")
            said = cheer(tab)
            tap(tab, f".{name}-next")
            one_on = cheer(tab)
            answer_part(tab, name, "dob")
            tap(tab, f".{name}-next")
            two_on = cheer(tab)
        finally:
            tab.close()
        label = "messages-keep=step" if keep else "with no messages-keep"
        if said is None or one_on != said:
            faults.append(f"{where}: {label} the line after 'looking for' ({said!r}) read {one_on!r} one "
                          f"step on - it stays for the step it leads into")
        elif (two_on is None) != gone:
            faults.append(f"{where}: {label} two steps on the line read {two_on!r} - "
                          + ("gone: one step only" if gone else "still there until the next answer, as before"))
    # A tapped "I am" moves the card on before the lines have loaded: with
    # messages-keep="step" its line still shows on the step it leads into,
    # and goes after it.
    tab = open_card(shell, lines_page('data-hub-signup-messages="iam" data-hub-signup-messages-keep="step"'),
                    f"{name}-signup-keep-first", stub=messages_stub(SIGNUP_MEMBERS, None))
    try:
        answer_part(tab, name, "iam")
        first = cheer(tab)
        on_seeking = tab.evaluate(SIGNUP_PARTS_JS)
        answer_part(tab, name, "seeking")
        tap(tab, f".{name}-next")
        after = cheer(tab)
    finally:
        tab.close()
    if first is None or on_seeking != ["seeking"]:
        faults.append(f"{where}: messages-keep=step said {first!r} on {on_seeking!r} after a tapped 'I am' - "
                      f"its line on the step it leads into")
    elif after is not None:
        faults.append(f"{where}: messages-keep=step still showed {after!r} a step after the one the "
                      f"line led into")
    # The members row: when it shows (members-from) and whether its line
    # shows (members-caption).
    searches = []
    tab = open_card(shell, with_settings(html, 'data-hub-signup-members-from="seeking"'),
                    f"{name}-signup-members-from", searches=searches)
    try:
        tab.wait_for_timeout(400)
        at_first, asked_first = tab.locator(f".{name}-members").is_visible(), len(searches)
        answer_part(tab, name, "iam")
        tab.wait_for_timeout(500)
        after_iam = tab.locator(f".{name}-members").is_visible()
        answer_part(tab, name, "seeking")
        tab.wait_for_timeout(700)
        faces = tab.locator(f".{name}-members img:visible").count()
    finally:
        tab.close()
    if at_first or asked_first or after_iam or not faces:
        faults.append(f"{where}: members-from=seeking showed the row on arrival {at_first} (searches "
                      f"{asked_first}), after 'I am' {after_iam}, and {faces} faces after 'looking for' - "
                      f"none until 'looking for' is answered, then the members")
    tab = open_card(shell, with_settings(html, 'data-hub-signup-members-from="seeking" '
                                                'data-hub-signup-seeking="opposite"'),
                    f"{name}-signup-members-from-ticked")
    try:
        tab.wait_for_timeout(600)
        ticked = tab.locator(f".{name}-members").is_visible()
    finally:
        tab.close()
    if not ticked:
        faults.append(f"{where}: members-from=seeking with seeking=opposite waited - an answer ticked "
                      f"from 'I am' shows the row from the start")
    searches = []
    tab = open_card(shell, with_settings(html, 'data-hub-signup-members-from="off"'),
                    f"{name}-signup-members-off", searches=searches)
    try:
        walk_to(tab, name, "email")
        shown = tab.locator(f".{name}-members").is_visible()
    finally:
        tab.close()
    if shown or searches:
        faults.append(f"{where}: members-from=off showed the row ({shown}) or searched ({len(searches)}) - never")
    searches = []
    unset = re.sub(r'\sdata-hub-signup-members-from="[^"]*"', "", html, count=1)
    tab = open_card(shell, unset, f"{name}-signup-members-unset", searches=searches)
    try:
        walk_to(tab, name, "email")
        shown = tab.locator(f".{name}-members").is_visible()
    finally:
        tab.close()
    if not shown or not searches:
        faults.append(f"{where}: with no members-from the card showed the row ({shown}) after "
                      f"{len(searches)} search(es) - the row shows unless a page turns it off")
    tab = open_card(shell, with_settings(html, 'data-hub-signup-members-caption="off"'), f"{name}-signup-caption")
    try:
        tab.wait_for_timeout(600)
        faces = tab.locator(f".{name}-members img:visible").count()
        lines = tab.locator(f".{name}-members p").count()
    finally:
        tab.close()
    if not faces or lines:
        faults.append(f"{where}: members-caption=off showed {faces} faces and {lines} line(s) - the faces, no line")
    tab = open_card(shell, with_settings(html, 'data-hub-signup-members-from="dob" '
                                                'data-hub-signup-screens="iam | seeking | email"'),
                    f"{name}-signup-members-unasked")
    try:
        tab.wait_for_timeout(600)
        shown = tab.locator(f".{name}-members").is_visible()
    finally:
        tab.close()
    if not shown:
        faults.append(f"{where}: members-from=dob on a card that leaves the date of birth to the join flow "
                      f"showed no row - a step no screen asks counts as answered")
    # How many faces: fill, the default, takes as many as the row has room
    # for, beside a line of two lines at most, at every width and when the
    # width changes; a number takes that many, with a -wide twin from 60rem.
    german = with_settings(html, 'lang="de" data-hub-signup-members="{who} im Alter von {ages}, gerade online" '
                                 'data-hub-signup-who="Männer;Frauen;Paare;Nichtbinäre Mitglieder;Mitglieder"')

    def row_at(page, width, stem, resize=None):
        tab = open_card(shell, page, f"{name}-signup-count-{stem}-{width}", width=width)
        try:
            tab.wait_for_timeout(700)
            if resize:
                tab.set_viewport_size({"width": resize, "height": HEIGHT})
                tab.wait_for_timeout(700)
            return tab.evaluate(FILL_JS, name)
        finally:
            tab.close()
    wider = html.replace("</style>", f".{name} {{ max-width: none; }}\n</style>", 1)
    for width in (320, 390, 768, 1280):
        for label, page in (("English", html), ("German", german),
                            ("no line", with_settings(html, 'data-hub-signup-members-caption="off"')),
                            ("a card as wide as its column", wider)):
            got = row_at(page, width, re.sub(r"\W+", "-", label))
            fault = fill_fault(got)
            if fault or (got and got["faces"] > got["built"]):
                faults.append(f"{where}: members at {width}px, {label}: {fault or 'more faces than found'}")
            elif label == "a card as wide as its column" and width >= 768 and got["faces"] <= 6:
                faults.append(f"{where}: a card {width}px wide showed {got['faces']} faces - the row fills")
    narrow = row_at(wider, PHONE, "resized", resize=768)
    if fill_fault(narrow) or not narrow or narrow["faces"] <= 6:
        faults.append(f"{where}: a row widened from {PHONE}px to 768px showed {narrow and narrow['faces']} "
                      f"faces ({fill_fault(narrow)}) - measured again at its new width")
    twin = with_settings(html, 'data-hub-signup-members-count="2" data-hub-signup-members-count-wide="fill"')
    for width, want in ((390, 2), (WIDTH, None)):
        got = row_at(twin, width, "twin")
        if not got or (want and got["faces"] != want) or (not want and (fill_fault(got) or got["faces"] <= 2)):
            faults.append(f"{where}: members-count=2 members-count-wide=fill at {width}px showed "
                          f"{got and got['faces']} faces - " + ("two" if want else "as many as fit"))
    # Markers: the step showing on the card, each answered question, and the
    # step's name in the step event, so a report survives a page's own order.
    tab = open_card(shell, html, f"{name}-signup-marks")
    try:
        at_first = tab.evaluate(f"() => document.querySelector('.{name}').getAttribute('data-hub-signup-at')")
        answer_part(tab, name, "iam")
        tab.wait_for_timeout(400)
        marked = tab.evaluate("() => Array.from(document.querySelectorAll('[data-hub-signup-answered]'))"
                              ".map((p) => p.getAttribute('data-hub-signup-part'))")
        at_now = tab.evaluate(f"() => document.querySelector('.{name}').getAttribute('data-hub-signup-at')")
        last = tab.evaluate("() => window.__signupSteps.slice(-1)[0] || null")
    finally:
        tab.close()
    if (at_first, at_now) != ("iam", "seeking") or marked != ["iam"]:
        faults.append(f"{where}: the card was marked at {at_first!r} then {at_now!r}, answered {marked!r} - "
                      f"'iam' then 'seeking', 'iam' answered")
    if not last or last.get("name") != "seeking" or last.get("step") != 2:
        faults.append(f"{where}: the step event said {last!r} on the second step - step 2, named 'seeking'")
    # A preview opens on a step named in its address; anything it cannot
    # find opens on the first step, as with no address.
    for query, want in (("?hub-signup-step=dob", ["dob"]), ("?hub-signup-step=3", ["dob"]),
                        ("?hub-signup-step=zzz", ["iam"]), ("?hub-signup-step=0", ["iam"]),
                        ("?hub-signup-step=99", ["iam"])):
        tab = open_card(shell, html, f"{name}-signup-preview", query=query)
        try:
            tab.wait_for_timeout(300)
            opened = tab.evaluate(SIGNUP_PARTS_JS)
            back = tab.evaluate(f"() => getComputedStyle(document.querySelector('.{name}-back')).visibility")
        finally:
            tab.close()
        if opened != want or (want != ["iam"]) != (back == "visible"):
            faults.append(f"{where}: {query} opened on {opened!r} with Back {back} - {want!r}"
                          + (", Back showing" if want != ["iam"] else ""))
    # Long answers: two "I am" answers side by side while both fit, one above
    # the other when a long word does not, and never a word out of its tile -
    # in German and Spanish as in English. The same page drawn on the
    # two-column grid the tiles had before must fail the check, or the check
    # cannot see what it is for.
    tiles_js = ("() => { const opts = Array.from(document.querySelectorAll("
                f"'[data-hub-signup-part=\"iam\"] .{name}-opt'));"
                " const faces = Array.from(document.querySelectorAll("
                f"'[data-hub-signup-part=\"iam\"] .{name}-opt-face'));"
                " return { tops: opts.map((o) => Math.round(o.getBoundingClientRect().top)),"
                " spill: faces.some((f) => f.scrollWidth > f.clientWidth + 1"
                " || Array.from(f.children).some((c) => c.getBoundingClientRect().right"
                " > f.getBoundingClientRect().right + 1)) }; }")

    def answers(lang, man, woman):
        return (html.replace('data-hub-module="signup"', f'data-hub-module="signup" lang="{lang}"', 1)
                .replace("<span>Sample: a man</span>", f"<span>{man}</span>", 1)
                .replace("<span>Sample: a woman</span>", f"<span>{woman}</span>", 1))
    german = answers("de", "Ein alleinstehender Mann", "Eine Lebensabschnittsgefährtin")
    spanish = answers("es", "Un hombre soltero", "Una mujer soltera")
    # Real short answers: the sample's "Sample: a woman" is wider than half
    # the card in some faces, which a real answer is not.
    english = answers("en", "A man", "A woman")
    gridded = german.replace("</style>", f".{name}-opts--two {{ display: grid; grid-template-columns: 1fr 1fr; }}\n"
                                         f".{name}-opts--two > .{name}-opt {{ min-width: 0; }}\n</style>", 1)

    def tiles(page, width):
        tab = open_card(shell, page, f"{name}-signup-tiles-{width}", width=width)
        try:
            return tab.evaluate(tiles_js)
        finally:
            tab.close()
    for width in (320, PHONE, 390):
        got = tiles(german, width)
        if len(set(got["tops"])) != 2 or got["spill"]:
            faults.append(f"{where}: long German 'I am' answers at {width}px sat at {got['tops']!r}, "
                          f"spilling {got['spill']} - one above the other, nothing spilling")
        # Spanish answers sit near half the card at 320 and 360, where the
        # face decides; at 390 they fit beside each other in any face here.
        for label, page, beside in (("short", english, True), ("Spanish", spanish, width >= 390)):
            got = tiles(page, width)
            if (beside and len(set(got["tops"])) != 1) or got["spill"]:
                faults.append(f"{where}: {label} 'I am' answers at {width}px sat at {got['tops']!r}, spilling "
                              f"{got['spill']} - " + ("side by side, " if beside else "") + "nothing spilling")
    for page, label in ((german, "German"), (spanish, "Spanish")):
        if tiles(page, WIDTH)["spill"]:
            faults.append(f"{where}: long {label} 'I am' answers spill out of their tiles at {WIDTH}px")
    control = tiles(gridded, PHONE)
    if len(set(control["tops"])) == 2 and not control["spill"]:
        faults.append(f"{where}: the control - long answers on the old two-column grid - passed the check "
                      f"above, so it cannot see a card that keeps two columns")
    return faults


# The card as it is drawn: the questions showing, the card's height and where
# its first question and its button sit.
FIRST_PAINT_JS = """
(name) => {
  const top = (sel) => { const n = Array.from(document.querySelectorAll(sel)).find((e) => e.offsetParent);
                         return n ? Math.round(n.getBoundingClientRect().top) : null; };
  return {
    parts: Array.from(document.querySelectorAll('[data-hub-signup-part]'))
      .filter((p) => p.offsetParent !== null).map((p) => p.getAttribute('data-hub-signup-part')),
    height: Math.round(document.querySelector(`.${name}`).getBoundingClientRect().height),
    question: top(`.${name}-q`),
    button: top(`.${name}-next, .${name}-submit`),
  };
}
"""
# How long a card waits for the bundle before it shows every question, and a
# little past it.
FIRST_PAINT_FALLBACK_MS = 3300


def check_signup_first_paint(shell, name, tokens):
    """The card is drawn at its first step before the bundle arrives, where
    scripts run, so nothing moves when the bundle takes it over: the same
    questions, the same height, the question and the button in the same
    place. A bundle that never arrives leaves every question showing after
    a few seconds, and with scripting off they show at once. The same page
    with the first-step look taken away must fail, or the check cannot see
    what it is for."""
    where = f"{name} first paint"
    faults = []
    html = page_for(name, "signup", tokens, "hub.js", PHONE)
    german = (html.replace('data-hub-module="signup"', 'data-hub-module="signup" lang="de"', 1)
              .replace("<span>Sample: a man</span>", "<span>Ein alleinstehender Mann</span>", 1)
              .replace("<span>Sample: a woman</span>", "<span>Eine Lebensabschnittsgefährtin</span>", 1))
    fixed_mt = re.sub(rf'<fieldset class="{name}-step" data-hub-signup-part="iam">.*?</fieldset>',
                      '<input type="hidden" name="mt" value="2">', html, count=1, flags=re.S)
    unstyled = html.replace("</style>", f".{name} :is(*, *::before) {{ animation: none !important; }}\n</style>", 1)

    tag = '<script type="module" src="hub.js"></script>'

    def takeover(page, width, stem):
        """The card before the bundle arrives and once it has taken over: the
        page is opened without the bundle, which is added a moment later, as
        a slow connection delivers it."""
        tab = shell.open(page.replace(tag, ""), f"{name}-first-{stem}-{width}", width=width,
                         before=signup_stub([]))
        try:
            tab.wait_for_timeout(400)
            early = tab.evaluate(FIRST_PAINT_JS, name)
            tab.add_script_tag(url=(shell._dir / "hub.js").as_uri(), type="module")
            tab.wait_for_function("() => !!document.querySelector('.hub-signup-live')", timeout=5000)
            tab.wait_for_timeout(500)
            late = tab.evaluate(FIRST_PAINT_JS, name)
        finally:
            tab.close()
        return early, late

    def moved(early, late):
        return (early["parts"] != late["parts"] or abs(early["height"] - late["height"]) > 2
                or abs((early["question"] or 0) - (late["question"] or 0)) > 2
                or abs((early["button"] or 0) - (late["button"] or 0)) > 2)
    for label, page, width in (("English", html, 320), ("English", html, PHONE), ("English", html, 390),
                               ("German", german, 320), ("German", german, 390),
                               ("English", html, WIDTH), ("a fixed 'I am'", fixed_mt, PHONE)):
        early, late = takeover(page, width, label.replace(" ", "-").replace("'", ""))
        if moved(early, late):
            faults.append(f"{where}: {label} at {width}px drew {early} before the bundle and {late} once it "
                          f"took over - the first step, the same height, nothing moved")
    early, late = takeover(unstyled, PHONE, "control")
    if not moved(early, late):
        faults.append(f"{where}: the control - the card without its first-step look - did not move when "
                      f"the bundle took over, so this check cannot see a card that jumps")
    # No bundle at all: the first step, then every question.
    tab = shell.open(html.replace(tag, ""), f"{name}-first-none", width=PHONE, before=signup_stub([]))
    try:
        tab.wait_for_timeout(400)
        waiting = tab.evaluate(FIRST_PAINT_JS, name)["parts"]
        tab.wait_for_timeout(FIRST_PAINT_FALLBACK_MS)
        given_up = tab.evaluate(FIRST_PAINT_JS, name)["parts"]
    finally:
        tab.close()
    if waiting != ["iam"] or given_up != ["iam", "seeking", "dob", "email"]:
        faults.append(f"{where}: with no bundle the card showed {waiting!r}, then {given_up!r} - the first "
                      f"step while it may still come, then every question")
    # Scripting off: every question from the start.
    path = shell._dir / f"{name}-first-off.html"
    path.write_text(html, encoding="utf-8", newline="\n")
    context = shell._browser.new_context(viewport={"width": PHONE, "height": HEIGHT}, java_script_enabled=False)
    try:
        tab = context.new_page()
        tab.goto(path.as_uri())
        off = tab.evaluate(FIRST_PAINT_JS, name)["parts"]
    finally:
        context.close()
    if off != ["iam", "seeking", "dob", "email"]:
        faults.append(f"{where}: with scripting off the card showed {off!r} - every question, at once")
    return faults


# The visible selects in the location step: the country's, the region's, a
# small region's town list.
SHOWN_SELECTS_JS = """
() => Array.from(document.querySelectorAll('[data-hub-signup-part="location"] select'))
        .filter(s => s.offsetParent !== null).length
"""
# The country list on a page with no country: [value, label] for each, and
# whether each run of labels after the first `n` is A to Z as the card sorts.
COUNTRY_LIST_JS = """
() => {
  const s = document.querySelector('[data-hub-signup-part="location"] select');
  return s ? Array.from(s.options).slice(1).map(o => [o.value, o.textContent]) : [];
}
"""
SORTED_JS = "(labels) => labels.every((l, i) => i === 0 || labels[i - 1].localeCompare(l) <= 0)"
# Countries whose names carry punctuation, each loaded by a page with no
# country: the card and the generator must name their files alike.
PUNCTUATED = ("Korea, Republic of", "Cote d`Ivoire", "Holy See (Vatican City State)")


def check_signup_countries(shell, name, tokens):
    """Every country the platform takes beyond those asked region by region:
    straight to the town, the whole country's towns, a name repeated across
    regions shown with its region, a town with no coordinates still picked,
    and the country list on a page with no country."""
    where = f"{name} signup countries"
    faults = []
    html = page_for(name, "signup", tokens, "hub.js", PHONE)
    face = 'input[name="{0}"][value="{1}"] + .' + name + '-opt-face'
    town = '[data-hub-signup-part="location"] input[role="combobox"]'
    options = f".{name}-places [role=option]"
    places = ROOT / "lib" / "places"
    index = json.loads((places / "index.json").read_text(encoding="utf-8"))["countries"]

    def regions_of(country):
        return json.loads((places / index[country]["file"]).read_text(encoding="utf-8"))["regions"]

    def with_places(scope):
        page = re.sub(r'\sdata-hub-signup-places="[^"]*"', "", html, count=1)
        return page.replace('data-hub-module="signup"',
                            f'data-hub-module="signup" data-hub-signup-places="{scope}" '
                            f'data-hub-signup-places-from="{SIGNUP_PLACES}"', 1)

    def to_location(tab):
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        tap(tab, face.format("lf", 1))
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(900)

    def pick(tab, typed, shown):
        """Type into the town field and choose `shown` from the list with the
        keyboard; what the list offered."""
        tab.locator(town).focus()
        tab.locator(town).press_sequentially(typed, delay=30)
        tab.wait_for_timeout(400)
        offered = tab.locator(options).all_inner_texts()
        if shown in offered:
            for _ in range(offered.index(shown) + 1):
                tab.locator(town).press("ArrowDown")
            tab.locator(town).press("Enter")
            tab.wait_for_timeout(600)
        return offered

    def finish(tab):
        """On from the location step to the hand-off; its fields, and the
        steps the card moved on to."""
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        moved = tab.evaluate(SIGNUP_PARTS_JS)
        # Still asking where: nothing was picked, and nothing is handed off.
        if moved != ["dob"]:
            return {}, moved
        for field, value in (("dd", "14"), ("dm", "8"), ("dy", "1992")):
            tab.fill(f'input[name="{field}"]', value)
        tab.wait_for_timeout(500)
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        for chips in ("intent", "enjoy"):
            if tab.evaluate(SIGNUP_PARTS_JS) == [chips]:
                tap(tab, f".{name}-skip" if chips == "enjoy" else f'[data-hub-signup-part="{chips}"] .{name}-chip')
                if chips != "enjoy":
                    tap(tab, f".{name}-next")
                tab.wait_for_timeout(500)
        tab.locator('[data-hub-signup-part="email"] input').first.fill("Sam")
        tab.fill('input[name="em"]', "sam@example.com")
        tab.check('[data-hub-signup-part="email"] input[type="checkbox"]')
        tap(tab, f".{name}-submit")
        tab.wait_for_timeout(400)
        url = tab.evaluate("() => window.__signupHandoff || ''")
        return dict(x.split("=", 1) for x in url.split("?", 1)[-1].split("&") if "=" in x), moved

    # Denmark: the town at once, with no region step; "lyng" offers each
    # Lyngby with its region; the one picked sends its coordinates, and the
    # member search narrows to it, its region and the country.
    dk = regions_of("Denmark")
    want = "Lyngby, Hovedstaden"
    lyngbys = [f"Lyngby, {r}" for r in dk if r and "Lyngby" in dk[r]]
    searches = []
    tab = shell.open(with_places("Denmark"), f"{name}-signup-denmark", width=PHONE,
                     before=signup_stub(SIGNUP_MEMBERS, searches))
    try:
        to_location(tab)
        asked = tab.evaluate(SIGNUP_PARTS_JS)
        lists = tab.evaluate(SHOWN_SELECTS_JS)
        field = tab.locator(town).is_visible()
        offered, counted, sent = [], "", {}
        if asked == ["location"] and field:
            tab.locator(town).focus()
            tab.wait_for_timeout(300)
            counted = tab.locator(f".{name}-places-count").first.inner_text()
            offered = pick(tab, "lyng", want)
            sent, _ = finish(tab)
    finally:
        tab.close()
    total = sum(len(t) for t in dk.values())
    if asked != ["location"] or lists or not field:
        faults.append(f"{where}: a Denmark page should ask the town with no region step "
                      f"(step {asked!r}, {lists} list(s) showing, town field {field})")
    elif counted.strip() != f"{total} towns":
        faults.append(f"{where}: the first tap on Denmark's town field said {counted!r} - "
                      f"'{total} towns', every town in the country and not 'biggest first'")
    elif len(lyngbys) < 2 or not set(lyngbys) <= set(offered):
        faults.append(f"{where}: typing 'lyng' offered {offered!r} - each of {lyngbys!r}, "
                      f"named with its region")
    else:
        at = dk["Hovedstaden"]["Lyngby"]
        if (sent.get("lat"), sent.get("long")) != (str(at[0]), str(at[1])):
            faults.append(f"{where}: {want} sent as lat={sent.get('lat')!r} long={sent.get('long')!r}, "
                          f"not its coordinates {at!r}")
        if not any("country=Denmark" in u and "region=Hovedstaden" in u and "city=Lyngby&" in u + "&"
                   for u in searches):
            faults.append(f"{where}: no member search narrowed to Lyngby, Hovedstaden, Denmark")
    # Germany: every Neustadt once, each with its region, and none bare.
    de = regions_of("Germany")
    neustadts = {f"Neustadt, {r}" for r in de if r and "Neustadt" in de[r]}
    tab = shell.open(with_places("Germany"), f"{name}-signup-germany", width=PHONE,
                     before=signup_stub(SIGNUP_MEMBERS))
    try:
        to_location(tab)
        offered = pick(tab, "neustadt", "") if tab.locator(town).is_visible() else []
    finally:
        tab.close()
    labelled = [o for o in offered if o.startswith("Neustadt, ")]
    bare = offered.count("Neustadt") - (1 if "Neustadt" in de.get("", {}) else 0)
    if len(neustadts) < 2 or sorted(labelled) != sorted(neustadts) or bare:
        faults.append(f"{where}: typing 'neustadt' on a Germany page offered {len(labelled)} labelled and "
                      f"{offered.count('Neustadt')} bare - each of the {len(neustadts)} once, with its region")
    # A page with no country: the countries asked region by region first,
    # then the rest, each run A to Z; Denmark then goes straight to the town,
    # and a name with punctuation finds its file.
    tab = shell.open(with_places("world"), f"{name}-signup-world", width=PHONE,
                     before=signup_stub(SIGNUP_MEMBERS))
    loaded = {}
    try:
        to_location(tab)
        listed = tab.evaluate(COUNTRY_LIST_JS)
        regional = sorted(c for c, row in index.items() if row.get("levels") != 2)
        values, labels = [v for v, _ in listed], [lab for _, lab in listed]
        n = len(regional)
        ordered = (sorted(values[:n]) == regional and set(values) == set(index)
                   and tab.evaluate(SORTED_JS, labels[:n]) and tab.evaluate(SORTED_JS, labels[n:]))
        country = '[data-hub-signup-part="location"] select'
        for c in ("Denmark",) + PUNCTUATED:
            if c not in index:
                loaded[c] = "not in the index"
                continue
            # A file that will not load takes the step with it.
            if not tab.locator(country).first.is_visible():
                loaded[c] = "the step had gone"
                continue
            tab.locator(country).first.select_option(c)
            tab.wait_for_timeout(700)
            shown = tab.evaluate(SHOWN_SELECTS_JS)
            loaded[c] = (tab.evaluate(SIGNUP_PARTS_JS) == ["location"]
                         and (tab.locator(town).is_visible() and shown == 1
                              or index[c]["towns"] <= 12 and shown == 2))
    finally:
        tab.close()
    if not ordered:
        faults.append(f"{where}: a page with no country listed {labels[:n + 2]!r}... - the {n} asked region "
                      f"by region first, then the rest, each A to Z")
    for c, ok in loaded.items():
        if ok is not True:
            faults.append(f"{where}: picking {c} on a page with no country should go straight to its towns "
                          f"({ok or 'it did not'})")
    # A page's own countries: only those, in the order written, a name the
    # platform does not hold left out; a pick still goes to its towns. A list
    # left with one country asks that country at once.
    for scope, want in (("Denmark;Atlantis;UK;France", ["Denmark", "UK", "France"]),
                        ("Atlantis;Denmark", ["Denmark"])):
        tab = shell.open(with_places(scope), f"{name}-signup-list", width=PHONE,
                         before=signup_stub(SIGNUP_MEMBERS))
        try:
            to_location(tab)
            country = '[data-hub-signup-part="location"] select'
            shown = tab.locator(country).first.is_visible()
            listed = [v for v, _ in tab.evaluate(COUNTRY_LIST_JS)]
            if len(want) > 1 and shown:
                tab.locator(country).first.select_option(want[0])
                tab.wait_for_timeout(700)
            towns = tab.locator(town).is_visible()
        finally:
            tab.close()
        if (len(want) > 1 and listed != want) or shown != (len(want) > 1) or not towns:
            faults.append(f"{where}: places={scope!r} offered {listed!r} with the country list "
                          f"{'shown' if shown else 'hidden'}, then towns {'asked' if towns else 'not asked'} - "
                          f"{want!r} in that order, the list {'shown' if len(want) > 1 else 'hidden'}, then "
                          f"{want[0]}'s towns")
    # A town written with no coordinates is still picked, and the hand-off
    # leaves the location to the join flow. Typed, so a country with more
    # towns than the pick list holds.
    bare_town = None
    for c, row in sorted(index.items()):
        if row.get("levels") != 2 or row["placed"] == row["towns"] or row["towns"] <= 12:
            continue
        regions = regions_of(c)
        names = collections.Counter(t.lower() for ts in regions.values() for t in ts)
        bare_town = next(((c, t) for ts in regions.values() for t, at in ts.items()
                          if at is None and names[t.lower()] == 1 and len(t) > 3), None)
        if bare_town:
            break
    if not bare_town:
        faults.append(f"{where}: no country asked in two levels has a town with no coordinates to try")
        return faults
    c, t = bare_town
    searches = []
    tab = shell.open(with_places(c), f"{name}-signup-no-coordinates", width=PHONE,
                     before=signup_stub(SIGNUP_MEMBERS, searches))
    try:
        to_location(tab)
        offered = pick(tab, t[:-1], t) if tab.locator(town).is_visible() else []
        sent, moved = finish(tab) if t in offered else ({}, [])
    finally:
        tab.close()
    if t not in offered or moved != ["dob"]:
        faults.append(f"{where}: {t}, {c}, which has no coordinates, should be offered and picked "
                      f"(offered {t in offered}, then the card showed {moved!r})")
    elif "lat" in sent or "long" in sent:
        faults.append(f"{where}: {t}, {c} has no coordinates and was sent with lat={sent.get('lat')!r} "
                      f"long={sent.get('long')!r} - none, so the join flow asks")
    elif not any(f"city={quote_plus(t)}" in u for u in searches):
        faults.append(f"{where}: no member search narrowed to {t}, {c}")
    return faults


def check_signup(shell, name, tokens):
    where = f"{name} signup"
    faults = []
    html = page_for(name, "signup", tokens, "hub.js", PHONE)
    face = 'input[name="{0}"][value="{1}"] + .' + name + '-opt-face'
    tab = shell.open(html, f"{name}-signup", width=PHONE, before=signup_stub(SIGNUP_MEMBERS),
                     query="?utm_source=s&utm_medium=m&cmp=abc&gclid=g&cmp=second&pn=incoming")
    try:
        tab.wait_for_timeout(300)
        version = tab.evaluate(VERSION_JS)
        if version != bundle_version():
            return [f"{where}: the bundle did not run (version {version!r} on the page)"]
        parts = tab.evaluate(SIGNUP_PARTS_JS)
        if parts != ["iam"]:
            faults.append(f"{where}: a phone opens on {parts!r} - one question, 'iam', is the step")
        bar_name = tab.evaluate(f"() => document.querySelector('.{name}-bar')?.getAttribute('aria-label')")
        if not (bar_name or "").strip():
            faults.append(f"{where}: the progress bar has no spoken name")
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(150)
        if tab.evaluate(SIGNUP_PARTS_JS) != ["iam"] or not tab.locator(
                f'[data-hub-signup-part="iam"] .{name}-error').is_visible():
            faults.append(f"{where}: Next with nothing chosen must stay put and say why")
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        if tab.evaluate(SIGNUP_PARTS_JS) != ["seeking"]:
            faults.append(f"{where}: a tapped single answer did not move on by itself")
        showing = f".{name}-members .{name}-face:not([hidden]) img"
        before = tab.locator(showing).evaluate_all("els => els.map(e => e.src)")
        tap(tab, face.format("lf", 1))
        tab.wait_for_timeout(600)
        # Read after one answer: a row that shows half the members found has
        # shown them all after two, and goes back to the first it showed.
        after = tab.locator(showing).evaluate_all("els => els.map(e => e.src)")
        tap(tab, face.format("lf", 2))
        tab.wait_for_timeout(600)
        row = fill_fault(tab.evaluate(FILL_JS, name))
        if row:
            faults.append(f"{where}: once 'looking for' is answered the members row should fill - {row}")
        elif before and not set(after) - set(before):
            faults.append(f"{where}: answering 'looking for' showed the same faces again, with "
                          f"unseen members in the results")
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        # The preview's places are a sample that will not load: the step goes.
        if tab.evaluate(SIGNUP_PARTS_JS) != ["dob"]:
            faults.append(f"{where}: places that will not load left the card on "
                          f"{tab.evaluate(SIGNUP_PARTS_JS)!r}, not the date of birth")
        for field, value in (("dd", "14"), ("dm", "8"), ("dy", "1992")):
            tab.fill(f'input[name="{field}"]', value)
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        for chips in ("intent", "enjoy"):
            if tab.evaluate(SIGNUP_PARTS_JS) == [chips]:
                tap(tab, f'[data-hub-signup-part="{chips}"] .{name}-chip')
                tap(tab, f".{name}-next")
                tab.wait_for_timeout(500)
        if tab.evaluate(SIGNUP_PARTS_JS) != ["email"]:
            return faults + [f"{where}: the steps never reached the last one "
                             f"(stopped on {tab.evaluate(SIGNUP_PARTS_JS)!r})"]
        tab.locator('[data-hub-signup-part="email"] input').first.fill("Sam Lee")
        tab.fill('input[name="em"]', "sam@example.com")
        tab.check('[data-hub-signup-part="email"] input[type="checkbox"]')
        tap(tab, f".{name}-submit")
        tab.wait_for_timeout(400)
        url = tab.evaluate("() => window.__signupHandoff || null")
    finally:
        tab.close()
    if not url:
        return faults + [f"{where}: the last step handed nothing off"]
    query = url.split("?", 1)[-1]
    fields = dict(pair.split("=", 1) for pair in query.split("&") if "=" in pair)
    if not url.startswith(SIGNUP_JOIN + "?"):
        faults.append(f"{where}: handed off to {url.split('?')[0]!r}, not the join link")
    if fields.get("lf") != "3":
        faults.append(f"{where}: 'looking for' men and women sent as lf={fields.get('lf')!r} - "
                      f"the answers are summed, 3")
    if "+" in query:
        faults.append(f"{where}: the hand-off carries '+', which the join flow does not read as a space")
    if fields.get("firstname") != "Sam%20Lee":
        faults.append(f"{where}: a first name with a space sent as {fields.get('firstname')!r}")
    if "%3B" not in fields.get("interests", ""):
        faults.append(f"{where}: two interests sent as {fields.get('interests')!r} - "
                      f"a list separated by %3B")
    if "p" in fields:
        faults.append(f"{where}: a password was sent")
    # What every join link on the platform carries: the page's own parameters,
    # the first of each, and its pn attribution, ~ and / written plain - the
    # template marked as the card's, so its sign-ups are told apart.
    carried = {k: fields.get(k) for k in ("utm_source", "utm_medium", "cmp", "gclid")}
    if carried != {"utm_source": "s", "utm_medium": "m", "cmp": "abc", "gclid": "g"}:
        faults.append(f"{where}: the page's own parameters arrived as {carried!r} - each is passed "
                      f"on as it came, the first of each")
    if not fields.get("pn", "").startswith(SIGNUP_PN) or "%2F" in fields.get("pn", ""):
        faults.append(f"{where}: pn sent as {fields.get('pn')!r} - ai~<template>-sc~<page>~<path>, "
                      f"as the platform writes it on every join link with the template marked as "
                      f"the card's, in place of any pn the visitor arrived with")
    # A brand with one possible answer to each: the questions are hidden
    # values, nobody is asked them, and each value is sent once.
    single = re.sub(rf'<fieldset class="{name}-step" data-hub-signup-part="(iam|seeking)">.*?</fieldset>',
                    lambda m: f'<input type="hidden" name="{"mt" if m.group(1) == "iam" else "lf"}" value="1">',
                    html, flags=re.S)
    tab = shell.open(single, f"{name}-signup-single", width=PHONE, before=signup_stub(SIGNUP_MEMBERS))
    try:
        tab.wait_for_timeout(300)
        opening = tab.evaluate(SIGNUP_PARTS_JS)
        for field, value in (("dd", "14"), ("dm", "8"), ("dy", "1992")):
            tab.fill(f'input[name="{field}"]', value)
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        for chips in ("intent", "enjoy"):
            if tab.evaluate(SIGNUP_PARTS_JS) == [chips]:
                tap(tab, f'[data-hub-signup-part="{chips}"] .{name}-chip')
                tap(tab, f".{name}-next")
                tab.wait_for_timeout(500)
        tab.locator('[data-hub-signup-part="email"] input').first.fill("Sam")
        tab.fill('input[name="em"]', "sam@example.com")
        tab.check('[data-hub-signup-part="email"] input[type="checkbox"]')
        tap(tab, f".{name}-submit")
        tab.wait_for_timeout(400)
        single_url = tab.evaluate("() => window.__signupHandoff || ''")
    finally:
        tab.close()
    if opening != ["dob"]:
        faults.append(f"{where}: with both questions fixed the card opens on {opening!r}, not the date of birth")
    sent = single_url.split("?", 1)[-1].split("&")
    if sent.count("mt=1") != 1 or sent.count("lf=1") != 1:
        faults.append(f"{where}: fixed answers must be sent once each - got "
                      f"{[x for x in sent if x.startswith(('mt=', 'lf='))]!r}")
    # Where the visitor lives: a county page asks only the town, offers its
    # biggest towns from the first tap and the rest as they are typed, narrows
    # the members to the one picked, and sends its coordinates. The keyboard
    # picks it, which a finger cannot miss.
    def with_places(scope):
        page = re.sub(r'\sdata-hub-signup-places="[^"]*"', "", html, count=1)
        return page.replace('data-hub-module="signup"',
                            f'data-hub-module="signup" data-hub-signup-places="{scope}" '
                            f'data-hub-signup-places-from="{SIGNUP_PLACES}"', 1)
    placed = with_places("UK/England: Greater London")
    searches = []
    tab = shell.open(placed, f"{name}-signup-places", width=PHONE,
                     before=signup_stub(SIGNUP_MEMBERS, searches))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        tap(tab, face.format("lf", 1))
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(700)
        asked_where = tab.evaluate(SIGNUP_PARTS_JS)
        town = f'[data-hub-signup-part="location"] input[role="combobox"]'
        offered, first_tap = [], []
        if asked_where == ["location"]:
            tab.locator(town).focus()
            tab.wait_for_timeout(300)
            first_tap = tab.locator(f".{name}-places [role=option]").all_inner_texts()
            tab.locator(town).press_sequentially("lond", delay=40)
            tab.wait_for_timeout(300)
            offered = tab.locator(f".{name}-places [role=option]").all_inner_texts()
            tab.locator(town).press("ArrowDown")
            tab.locator(town).press("Enter")
            tab.wait_for_timeout(600)
            tap(tab, f".{name}-next")
            tab.wait_for_timeout(500)
        for field, value in (("dd", "14"), ("dm", "8"), ("dy", "1992")):
            tab.fill(f'input[name="{field}"]', value)
        tab.wait_for_timeout(700)
        dob_searched = any("ageMin=" in u for u in searches)
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        for chips in ("intent", "enjoy"):
            if tab.evaluate(SIGNUP_PARTS_JS) == [chips]:
                tap(tab, f".{name}-skip" if chips == "enjoy" else f'[data-hub-signup-part="{chips}"] .{name}-chip')
                if chips != "enjoy":
                    tap(tab, f".{name}-next")
                tab.wait_for_timeout(500)
        tab.locator('[data-hub-signup-part="email"] input').first.fill("Sam")
        tab.fill('input[name="em"]', "sam@example.com")
        tab.check('[data-hub-signup-part="email"] input[type="checkbox"]')
        tap(tab, f".{name}-submit")
        tab.wait_for_timeout(400)
        placed_url = tab.evaluate("() => window.__signupHandoff || ''")
    finally:
        tab.close()
    uk = json.loads((ROOT / "lib" / "places" / "uk.json").read_text(encoding="utf-8"))["regions"]
    london = uk["England: Greater London"]["London"]
    sent = dict(x.split("=", 1) for x in placed_url.split("?", 1)[-1].split("&") if "=" in x)
    if asked_where != ["location"]:
        faults.append(f"{where}: with places the step after 'looking for' was {asked_where!r}, not where they live")
    elif not first_tap or first_tap[0] != "London":
        faults.append(f"{where}: the first tap on the town field offered {first_tap!r} - the region's "
                      f"biggest towns, London first")
    elif not offered or offered[0] != "London":
        faults.append(f"{where}: typing 'lond' offered {offered!r} - the region's towns, London first")
    elif (sent.get("lat"), sent.get("long")) != (str(london[0]), str(london[1])):
        faults.append(f"{where}: London sent as lat={sent.get('lat')!r} long={sent.get('long')!r}, "
                      f"not its coordinates {london!r}")
    if not dob_searched:
        faults.append(f"{where}: a full date of birth brought no members of that age before the next step")
    if not any("city=London" in u and "region=England%3A+Greater+London" in u and "country=UK" in u
               for u in searches):
        faults.append(f"{where}: no member search narrowed to London, England: Greater London, UK")
    # A small county offers its few towns as a list to pick from, not a field.
    tab = shell.open(with_places("UK/England: Avon"), f"{name}-signup-places-few", width=PHONE,
                     before=signup_stub(SIGNUP_MEMBERS))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        tap(tab, face.format("lf", 1))
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(700)
        pick = tab.locator(f'[data-hub-signup-part="location"] select')
        few = pick.count() == 1 and pick.is_visible() and \
            not tab.locator('[data-hub-signup-part="location"] input[role="combobox"]').is_visible()
        towns = pick.locator("option").all_inner_texts() if pick.count() else []
    finally:
        tab.close()
    if not few or "Bristol" not in towns:
        faults.append(f"{where}: a county of {len(uk['England: Avon'])} towns should offer them as a list "
                      f"to pick from (got {towns!r})")
    # Two copies of the bundle on one page - a page's own tag and the
    # platform's - build the card once.
    twice = html.replace('<script type="module" src="hub.js"></script>',
                         '<script type="module" src="hub.js"></script>\n'
                         '<script type="module" src="hub.js?again"></script>', 1)
    tab = shell.open(twice, f"{name}-signup-twice", width=PHONE, before=signup_stub(SIGNUP_MEMBERS))
    try:
        tab.wait_for_timeout(600)
        tops = tab.locator(f".{name}-top").count()
        if tops != 1:
            faults.append(f"{where}: with the bundle on the page twice the card was built {tops} times")
        elif tab.locator(f".{name}-submit").is_visible():
            faults.append(f"{where}: with the bundle on the page twice the first step shows the join button")
    finally:
        tab.close()
    # A US card asks the ZIP code first: a known code hands the join flow the
    # code itself and narrows the members to its town; an unknown one says so
    # and does not move on. Asked for the lists first, the code is a tap away.
    zipped = with_places("USA")
    zip_searches = []
    tab = shell.open(zipped, f"{name}-signup-zip", width=PHONE, before=signup_stub(SIGNUP_MEMBERS, zip_searches))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        tap(tab, face.format("lf", 1))
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(900)
        code = tab.locator('[data-hub-signup-part="location"] input[autocomplete="postal-code"]')
        zip_first = code.count() == 1 and code.is_visible()
        unknown_said = stayed = False
        if zip_first:
            code.fill("00000")
            tab.wait_for_timeout(600)
            unknown_said = tab.locator(f".{name}-postal .{name}-place-note[data-hub-signup-warn]").is_visible()
            tap(tab, f".{name}-next")
            tab.wait_for_timeout(400)
            stayed = tab.evaluate(SIGNUP_PARTS_JS) == ["location"]
            code.fill("10001")
            tab.wait_for_timeout(900)
            tap(tab, f".{name}-next")
            tab.wait_for_timeout(500)
        for field, value in (("dd", "14"), ("dm", "8"), ("dy", "1992")):
            tab.fill(f'input[name="{field}"]', value)
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        for chips in ("intent", "enjoy"):
            if tab.evaluate(SIGNUP_PARTS_JS) == [chips]:
                tap(tab, f".{name}-skip" if chips == "enjoy" else f'[data-hub-signup-part="{chips}"] .{name}-chip')
                if chips != "enjoy":
                    tap(tab, f".{name}-next")
                tab.wait_for_timeout(500)
        tab.locator('[data-hub-signup-part="email"] input').first.fill("Sam")
        tab.fill('input[name="em"]', "sam@example.com")
        tab.check('[data-hub-signup-part="email"] input[type="checkbox"]')
        tap(tab, f".{name}-submit")
        tab.wait_for_timeout(400)
        zip_url = tab.evaluate("() => window.__signupHandoff || ''")
    finally:
        tab.close()
    zip_sent = dict(x.split("=", 1) for x in zip_url.split("?", 1)[-1].split("&") if "=" in x)
    if not zip_first:
        faults.append(f"{where}: a US card should ask the ZIP code first")
    else:
        if not unknown_said or not stayed:
            faults.append(f"{where}: an unknown ZIP code should say so and stay on the step "
                          f"(said {unknown_said}, stayed {stayed})")
        if zip_sent.get("zipCode") != "10001" or "lat" in zip_sent:
            faults.append(f"{where}: ZIP 10001 handed off as zipCode={zip_sent.get('zipCode')!r}"
                          f"{' with lat/long' if 'lat' in zip_sent else ''} - the code itself, and no coordinates")
        if not any("region=New+York" in u and "city=New+York" in u for u in zip_searches):
            faults.append(f"{where}: ZIP 10001 did not narrow the members to New York, New York")
    tab = shell.open(zipped.replace('data-hub-signup-places="USA"', 'data-hub-signup-places="USA" data-hub-signup-postal="lists"', 1),
                     f"{name}-signup-zip-lists", width=PHONE, before=signup_stub(SIGNUP_MEMBERS))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        tap(tab, face.format("lf", 1))
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(900)
        lists_first = tab.locator('[data-hub-signup-part="location"] select').first.is_visible()
        switch = tab.locator(f".{name}-switch", has_text="ZIP")
        offered = switch.count() > 0 and switch.first.is_visible()
    finally:
        tab.close()
    if not lists_first or not offered:
        faults.append(f"{where}: postal=lists should show the state list with the ZIP code a tap away "
                      f"(list {lists_first}, link {offered})")
    # A failed search leaves nothing behind.
    tab = shell.open(html, f"{name}-signup-failed", width=PHONE, before=signup_stub(None))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        tap(tab, face.format("lf", 1))
        tab.wait_for_timeout(600)
        if tab.locator(f".{name}-members").is_visible():
            faults.append(f"{where}: a failed member search left the strip showing")
    finally:
        tab.close()
    # A page in another language keeps its answers' capitals in the line of
    # answers so far: German nouns are written with a capital.
    german = html.replace('data-hub-module="signup"', 'data-hub-module="signup" lang="de"', 1)
    german = german.replace("<span>Sample: men</span>", "<span>Männer</span>", 1)
    tab = shell.open(german, f"{name}-signup-summary-de", width=PHONE, before=signup_stub(SIGNUP_MEMBERS))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        tap(tab, face.format("lf", 1))
        tab.wait_for_timeout(400)
        recap = tab.locator(f".{name}-summary").inner_text().strip()
    finally:
        tab.close()
    if "Männer" not in recap:
        faults.append(f"{where}: a German page's answers so far read {recap!r} - the answer "
                      f"'Männer' keeps its capital outside English")
    # Reduced motion still moves on, without waiting on a tick nobody sees drawn.
    tab = shell.open(html, f"{name}-signup-reduced", width=PHONE, reduced=True,
                     before=signup_stub([]))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(250)
        if tab.evaluate(SIGNUP_PARTS_JS) != ["seeking"]:
            faults.append(f"{where}: under reduced motion a tapped answer did not move on")
    finally:
        tab.close()
    # The date of birth by width: wheel on a phone and boxes from 60rem, a
    # date typed wide turning the wheels when the screen narrows; and a year
    # wheel asked to open at 30 opens there with day and month still blank.
    dob_js = (f"() => ({{ wheels: !!(document.querySelector('.{name}-wheels') || {{}}).offsetParent, "
              f"boxes: !!document.querySelector('.{name}-dob').offsetParent, "
              "values: ['dd', 'dm', 'dy'].map(n => document.forms[0].elements[n].value) })")

    def to_dob(attrs, width):
        tab = shell.open(html.replace('data-hub-module="signup"', f'data-hub-module="signup" {attrs}', 1),
                         f"{name}-signup-dob-{width}", width=width, before=signup_stub(SIGNUP_MEMBERS))
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        tap(tab, face.format("lf", 1))
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(700)
        return tab
    by_width = 'data-hub-signup-dob="wheel" data-hub-signup-dob-wide="boxes"'
    for width, want in ((PHONE, (True, False)), (WIDTH, (False, True))):
        tab = to_dob(by_width, width)
        try:
            got = tab.evaluate(dob_js)
            if (got["wheels"], got["boxes"]) != want:
                faults.append(f"{where}: dob=wheel dob-wide=boxes at {width}px showed wheels {got['wheels']}, "
                              f"boxes {got['boxes']} - wheels on a phone, boxes from 60rem")
            if width == WIDTH and got["boxes"]:
                for field, value in (("dd", "14"), ("dm", "8"), ("dy", "1992")):
                    tab.fill(f'input[name="{field}"]', value)
                tab.set_viewport_size({"width": PHONE, "height": HEIGHT})
                tab.wait_for_timeout(700)
                turned = tab.evaluate(f"() => Array.from(document.querySelectorAll('.{name}-wheel "
                                      "[aria-selected=true]')).map(li => li.dataset.hubSignupValue)")
                if turned != ["14", "8", "1992"] or tab.evaluate(dob_js)["values"] != ["14", "8", "1992"]:
                    faults.append(f"{where}: a date typed wide read {turned!r} on the wheels once the screen "
                                  f"narrowed - the wheels turn to what was typed, and keep it")
        finally:
            tab.close()
    tab = to_dob('data-hub-signup-dob="wheel" data-hub-signup-dob-start="30"', PHONE)
    try:
        opened = tab.evaluate(dob_js)["values"]
    finally:
        tab.close()
    year = str(__import__("datetime").date.today().year - 30)
    if opened != ["", "", year]:
        faults.append(f"{where}: dob-start=30 opened the wheels on {opened!r} - the year {year}, "
                      f"day and month blank")
    # The lines after an answer and the batch-one settings are the card's;
    # the older block has neither.
    return faults + check_signup_dob_order(shell, name, tokens) + (
        check_signup_countries(shell, name, tokens) + check_signup_analytics(shell, name, tokens)) + (
        check_signup_platform(shell, name, tokens) + check_signup_demo(shell, name, tokens)) + (
        check_signup_messages(shell, name, tokens) + check_signup_choices(shell, name, tokens)
        + check_signup_first_paint(shell, name, tokens)
        if name == "signup-card" else [])


def check_signup_dob_order(shell, name, tokens):
    """dob-order: the fields shown, tabbed through and jumped between in the
    order the page names, each full by what it holds wherever it sits, the
    wheels in the same order writing into the same named boxes, and the same
    date read the same way whichever order it was typed in. Absent, dmy or a
    value it does not know is day, month, year exactly as the markup has it."""
    where = f"{name} signup dob-order"
    faults = []
    html = page_for(name, "signup", tokens, "hub.js", PHONE)
    orders = {"": ["dd", "dm", "dy"], "dmy": ["dd", "dm", "dy"], "mdy": ["dm", "dd", "dy"],
              "ymd": ["dy", "dm", "dd"], "MDY": ["dd", "dm", "dy"], "toString": ["dd", "dm", "dy"]}
    # What a single digit does in each field: moves on, or waits for a second.
    single = {"dd": (("4", True), ("2", False)), "dm": (("2", True), ("1", False)), "dy": (("199", False),)}
    full = {"dd": "14", "dm": "08", "dy": "1992"}
    names_js = f"() => Array.from(document.querySelectorAll('.{name}-dob input')).map(i => i.name)"
    active_js = "() => document.activeElement && document.activeElement.name"
    clear_js = "() => ['dd', 'dm', 'dy'].forEach(n => { document.forms[0].elements[n].value = ''; })"
    seen = {}
    for order, want in orders.items():
        attrs = f'data-hub-signup-dob-order="{order}"' if order else ""
        stem = f"{name}-signup-dob-order-{order.lower() or 'none'}"
        tab = open_card(shell, with_settings(html, attrs), stem)
        try:
            walk_to(tab, name, "dob")
            label = order or "absent"
            shown = tab.evaluate(names_js)
            if shown != want:
                faults.append(f"{where}={label}: the fields stand {shown!r} - {want!r}")
            marked = tab.evaluate("() => { const p = document.querySelector('[data-hub-signup-order]');"
                                  " return p && p.getAttribute('data-hub-signup-order'); }")
            if marked != (order if order in ("mdy", "ymd") else None):
                faults.append(f"{where}={label}: the dob step is marked {marked!r} for its widths - "
                              f"{order if order in ('mdy', 'ymd') else 'unmarked'}")
            tab.focus(f'input[name="{want[0]}"]')
            tabbed = [tab.evaluate(active_js)]
            for _ in range(2):
                tab.keyboard.press("Tab")
                tabbed.append(tab.evaluate(active_js))
            if tabbed != want:
                faults.append(f"{where}={label}: Tab went {tabbed!r} - {want!r}")
            for k, n in enumerate(want[:2]):
                for digit, moves in single[n]:
                    tab.evaluate(clear_js)
                    tab.focus(f'input[name="{n}"]')
                    tab.keyboard.type(digit)
                    now = tab.evaluate(active_js)
                    if now != (want[k + 1] if moves else n):
                        faults.append(f"{where}={label}: {digit!r} in {n} left the focus on {now!r} - "
                                      f"{'it is full and moves on' if moves else 'it waits for a second digit'}")
            tab.evaluate(clear_js)
            tab.focus(f'input[name="{want[0]}"]')
            typed = []
            for n in want:
                tab.keyboard.type(full[n])
                typed.append(tab.evaluate(active_js))
            if typed != [want[1], want[2], want[2]]:
                faults.append(f"{where}={label}: a full date typed through went {typed!r} - "
                              f"{[want[1], want[2], want[2]]!r}, the last box staying")
            tab.evaluate(clear_js)
            tab.focus(f'input[name="{want[2]}"]')
            back = []
            for _ in range(2):
                tab.keyboard.press("Backspace")
                back.append(tab.evaluate(active_js))
            if back != [want[1], want[0]]:
                faults.append(f"{where}={label}: Backspace in the empty boxes went {back!r} - "
                              f"{[want[1], want[0]]!r}")
            answer_part(tab, name, "dob")
            tab.wait_for_timeout(200)
            reward = tab.locator(f".{name}-reward").inner_text().strip()
            tap(tab, f".{name}-next")
            tab.wait_for_timeout(400)
            seen[label] = (reward, tab.evaluate(SIGNUP_PARTS_JS) != ["dob"],
                           tab.evaluate("() => ['dd', 'dm', 'dy'].map(n => document.forms[0].elements[n].value)"))
        finally:
            tab.close()
    if len(set(map(repr, seen.values()))) != 1 or not all(v[0] and v[1] for v in seen.values()):
        faults.append(f"{where}: the same date read differently by order - {seen!r}; the age shown, "
                      f"the step passed and the date sent are one whatever the order")
    # Too young is too young in any order.
    for order in ("", "ymd"):
        attrs = f'data-hub-signup-dob-order="{order}"' if order else ""
        tab = open_card(shell, with_settings(html, attrs), f"{name}-signup-dob-order-young-{order or 'none'}")
        try:
            walk_to(tab, name, "dob")
            tab.evaluate("""() => [['dd', '1'], ['dm', '1'], ['dy', String(new Date().getFullYear() - 10)]]
              .forEach(([n, v]) => { const b = document.forms[0].elements[n]; b.value = v;
                b.dispatchEvent(new Event('input', { bubbles: true })); })""")
            tap(tab, f".{name}-next")
            tab.wait_for_timeout(300)
            error = tab.locator(f'[data-hub-signup-part="dob"] .{name}-error').inner_text().strip()
            if tab.evaluate(SIGNUP_PARTS_JS) != ["dob"] or not error:
                faults.append(f"{where}={order or 'absent'}: a ten-year-old went on - the step stays and says why")
            seen.setdefault("young", set()).add(error)
        finally:
            tab.close()
    if len(seen.get("young", ())) != 1:
        faults.append(f"{where}: too young said {seen.get('young')!r} by order - one reason in any order")
    # A field that is not beside the others in the row cannot be moved, so the
    # page keeps day, month, year throughout rather than a jump order its
    # fields do not show.
    day = re.compile(rf'<label class="{name}-field"><span>[^<]*</span><input name="dd"[^>]*></label>')
    if len(day.findall(html)) == 1:
        wrapped = day.sub(lambda m: f"<div>{m.group(0)}</div>", html, count=1)
        tab = open_card(shell, with_settings(wrapped, 'data-hub-signup-dob-order="mdy"'),
                        f"{name}-signup-dob-order-wrapped")
        try:
            walk_to(tab, name, "dob")
            shown = tab.evaluate(names_js)
            if shown != ["dd", "dm", "dy"]:
                faults.append(f"{where}=mdy, a field wrapped: the fields stand {shown!r} - day, month, year")
            if tab.evaluate(f"() => !!document.querySelector('[data-hub-signup-order]')"):
                faults.append(f"{where}=mdy, a field wrapped: marked as reordered - its widths stay day, month, year")
            tab.evaluate(clear_js)
            tab.focus('input[name="dd"]')
            tab.keyboard.type("4")
            now = tab.evaluate(active_js)
            if now != "dm":
                faults.append(f"{where}=mdy, a field wrapped: 4 in dd left the focus on {now!r} - "
                              f"markup it cannot reorder keeps day, month, year")
        finally:
            tab.close()
    else:
        faults.append(f"{where}: the day field is not where this check expects it")
    # The wheels: columns and labels in the order named, each writing into its
    # own named box, and the year opening at dob-start wherever it stands.
    wheels_js = (f"() => Array.from(document.querySelectorAll('.{name}-wheel-col')).map(c => ({{ "
                 f"label: c.querySelector('.{name}-wheel-label').textContent.trim(), "
                 f"aria: c.querySelector('.{name}-wheel').getAttribute('aria-label'), "
                 "rows: c.querySelectorAll('[role=option]').length }))")
    labels_js = (f"() => Object.fromEntries(Array.from(document.querySelectorAll('.{name}-dob .{name}-field'))"
                 ".map(f => [f.querySelector('input').name, f.querySelector(':scope > span').textContent.trim()]))")
    rows = {"dd": 32, "dm": 13, "dy": 74}
    turn_js = (f"""(want) => Array.from(document.querySelectorAll('.{name}-wheel')).forEach((ul, k) => {{
      const rows = Array.from(ul.querySelectorAll('[role=option]'));
      const i = rows.findIndex(li => li.dataset.hubSignupValue === want[k]);
      ul.scrollTop = i * rows[0].getBoundingClientRect().height;
    }})""")
    date = {"dd": "14", "dm": "8", "dy": "1992"}
    for order in ("", "mdy", "ymd"):
        want = orders[order]
        attrs = 'data-hub-signup-dob="wheel" data-hub-signup-dob-start="30"' + (
            f' data-hub-signup-dob-order="{order}"' if order else "")
        tab = open_card(shell, with_settings(html, attrs), f"{name}-signup-dob-order-wheel-{order or 'none'}")
        try:
            walk_to(tab, name, "dob")
            tab.wait_for_timeout(300)
            label = order or "absent"
            cols = tab.evaluate(wheels_js)
            named = tab.evaluate(labels_js)
            expect = [{"label": named.get(n, ""), "aria": named.get(n, ""), "rows": rows[n]} for n in want]
            if cols != expect:
                faults.append(f"{where}={label}: the wheels stand {cols!r} - {expect!r}")
            opened = tab.evaluate("() => ['dd', 'dm', 'dy'].map(n => document.forms[0].elements[n].value)")
            year = str(__import__("datetime").date.today().year - 30)
            if opened != ["", "", year]:
                faults.append(f"{where}={label}: dob-start=30 opened the wheels on {opened!r} - the year "
                              f"{year}, day and month blank")
            tab.evaluate(turn_js, [date[n] for n in want])
            tab.wait_for_timeout(400)
            got = tab.evaluate("() => ['dd', 'dm', 'dy'].map(n => document.forms[0].elements[n].value)")
            if got != ["14", "8", "1992"]:
                faults.append(f"{where}={label}: the wheels turned to 14 August 1992 wrote {got!r} into "
                              f"dd, dm, dy - each wheel writes its own box")
        finally:
            tab.close()
    return faults + check_signup_dob_country(shell, name, tokens, html, orders, wheels_js, labels_js, rows)


def check_signup_dob_country(shell, name, tokens, html, orders, wheels_js, labels_js, rows):
    """dob-order=country: the order of the country the visitor gives, by
    dob-order-countries (USA=mdy; *=dmy unless set), and of the page's first
    place until one is given; changed as soon as the answer is, the fields,
    the jump, Backspace, the step's mark and the wheels all at once, and what
    each box holds kept in it. Any other dob-order ignores both."""
    where = f"{name} signup dob-order=country"
    faults = []
    pick = '[data-hub-signup-part="location"] select'
    state_js = (f"() => [Array.from(document.querySelectorAll('.{name}-dob input')).map(i => i.name), "
                "(document.querySelector('[data-hub-signup-order]') || {getAttribute: () => null})"
                ".getAttribute('data-hub-signup-order')]")
    values_js = "() => ['dd', 'dm', 'dy'].map(n => document.forms[0].elements[n].value)"
    active_js = "() => document.activeElement && document.activeElement.name"
    marks = {"dmy": None, "mdy": "mdy", "ymd": "ymd"}

    def page(places, attrs):
        return with_settings(html, f'data-hub-signup-places="{places}" '
                                   f'data-hub-signup-places-from="{SIGNUP_PLACES}" {attrs}'.strip())

    def state(tab, order, what):
        got = tab.evaluate(state_js)
        want = [orders[order], marks[order]]
        if got != want:
            faults.append(f"{where}, {what}: the fields stand {got[0]!r} marked {got[1]!r} - "
                          f"{want[0]!r} marked {want[1]!r}")
        return got == want

    def to_location(tab):
        walk_to(tab, name, "location")
        tab.wait_for_selector(f'{pick} option[value="USA"]', state="attached", timeout=5000)

    def choose(tab, country):
        tab.select_option(pick, country)
        tab.wait_for_timeout(300)

    # Before any answer, the first place listed; then each answer, at once.
    # (places, setting, the order before an answer, then [answer, order]...)
    cases = (
        ("USA;UK", "", "mdy", (("UK", "dmy"), ("USA", "mdy"))),
        ("UK;USA", "", "dmy", (("USA", "mdy"), ("UK", "dmy"), ("", "dmy"))),
        ("USA", "", "mdy", ()),
        ("world", "", "dmy", ()),
        ("UK;USA", 'data-hub-signup-dob-order-countries="UK=ymd; *=mdy"', "ymd",
         (("USA", "mdy"), ("UK", "ymd"))),
        ("USA;UK", 'data-hub-signup-dob-order-countries="usa = ymd ; *=dmy"', "ymd", (("UK", "dmy"),)),
        ("UK;USA", 'data-hub-signup-dob-order-countries="UK=ymd; bogus; =mdy; USA=xyz; *=mdy; UK=dmy"', "ymd",
         (("USA", "mdy"),)),
        ("UK;USA", 'data-hub-signup-dob-order-countries="nonsense; USA=abc"', "dmy", (("USA", "mdy"),)),
        ("UK;USA", 'data-hub-signup-dob-order-countries="USA=ymd"', "dmy", (("USA", "ymd"),)),
    )
    for k, (places, setting, first, answers) in enumerate(cases):
        what = f"places={places!r} {setting or 'no list'}"
        tab = open_card(shell, page(places, f'data-hub-signup-dob-order="country" {setting}'),
                        f"{name}-signup-dob-country-{k}")
        try:
            if state(tab, first, f"{what}, nothing answered") and answers:
                to_location(tab)
                for country, order in answers:
                    choose(tab, country)
                    if not state(tab, order, f"{what}, {country or 'no country'} chosen"):
                        break
        finally:
            tab.close()
    # The list and the country mean nothing to any other order.
    for order in ("", "dmy", "mdy", "ymd", "Country"):
        attrs = 'data-hub-signup-dob-order-countries="USA=ymd; *=ymd"' + (
            f' data-hub-signup-dob-order="{order}"' if order else "")
        tab = open_card(shell, page("USA;UK", attrs), f"{name}-signup-dob-country-other-{order or 'none'}")
        fixed = order if order in ("dmy", "mdy", "ymd") else "dmy"
        try:
            if state(tab, fixed, f"dob-order={order or 'absent'} with a list"):
                to_location(tab)
                choose(tab, "UK")
                state(tab, fixed, f"dob-order={order or 'absent'} with a list, UK chosen")
        finally:
            tab.close()
    # Back and forth by hand: Tab, the jump and Backspace follow each answer,
    # what was typed stays in its own box, and the same date is sent.
    full = {"dd": "14", "dm": "08", "dy": "1992"}

    def keys(tab, order, what):
        want = orders[order]
        held = tab.evaluate(values_js)
        if held != [full["dd"], full["dm"], full["dy"]]:
            faults.append(f"{where}, {what}: the boxes hold {held!r} by dd, dm, dy - 14, 08, 1992")
        tab.focus(f'input[name="{want[0]}"]')
        tabbed = [tab.evaluate(active_js)]
        for _ in range(2):
            tab.keyboard.press("Tab")
            tabbed.append(tab.evaluate(active_js))
        if tabbed != want:
            faults.append(f"{where}, {what}: Tab went {tabbed!r} - {want!r}")
        for i, n in enumerate(want[:2]):
            tab.focus(f'input[name="{n}"]')
            tab.keyboard.press("Control+A")
            tab.keyboard.type(full[n])
            now = tab.evaluate(active_js)
            if now != want[i + 1]:
                faults.append(f"{where}, {what}: a full {n} left the focus on {now!r} - {want[i + 1]!r}")
        for i, n in enumerate(want[1:], 1):
            tab.evaluate("(n) => { document.forms[0].elements[n].value = ''; }", n)
            tab.focus(f'input[name="{n}"]')
            tab.keyboard.press("Backspace")
            now = tab.evaluate(active_js)
            if now != want[i - 1]:
                faults.append(f"{where}, {what}: Backspace in an empty {n} went to {now!r} - {want[i - 1]!r}")
        # Backspace takes a digit from the box it lands in: the date is put back.
        tab.evaluate("(v) => Object.entries(v).forEach(([n, x]) => { const b = document.forms[0].elements[n]; "
                     "b.value = x; b.dispatchEvent(new Event('input', { bubbles: true })); })", full)

    sent = {}
    for flips in (("USA", "UK", "USA"), ()):
        tab = open_card(shell, page("UK;USA", 'data-hub-signup-dob-order="country"'),
                        f"{name}-signup-dob-country-keys-{len(flips)}")
        try:
            to_location(tab)
            for i, country in enumerate(flips):
                choose(tab, country)
                tap(tab, f".{name}-skip")
                tab.wait_for_timeout(400)
                order = "mdy" if country == "USA" else "dmy"
                if tab.evaluate(SIGNUP_PARTS_JS) != ["dob"]:
                    faults.append(f"{where}: skipping the location did not reach the date of birth")
                    break
                state(tab, order, f"{country} chosen, then on to the date")
                if i == 0:
                    for n in orders[order]:
                        tab.fill(f'input[name="{n}"]', full[n])
                keys(tab, order, f"{country} chosen{' again' if i else ''}")
                if i < len(flips) - 1:
                    tap(tab, f".{name}-back")
                    tab.wait_for_timeout(400)
            if not flips:
                tap(tab, f".{name}-skip")
                tab.wait_for_timeout(400)
                answer_part(tab, name, "dob")
            tap(tab, f".{name}-next")
            tab.wait_for_timeout(400)
            walk_to(tab, name, "email")
            got = hand_off(tab, name)
            sent[flips] = {n: got.get(n) for n in ("dd", "dm", "dy")}
        finally:
            tab.close()
    if len({repr(v) for v in sent.values()}) != 1 or sent.get(()) != {"dd": "14", "dm": "8", "dy": "1992"}:
        faults.append(f"{where}: the date sent after the order changed was {sent!r} - one date, 14 8 1992, "
                      f"whatever the order")
    # The date asked before the location: the first place, then the answer.
    tab = open_card(shell, page("USA;UK", 'data-hub-signup-dob-order="country" '
                                'data-hub-signup-screens="iam seeking | dob | location | email"'),
                    f"{name}-signup-dob-country-dob-first")
    try:
        walk_to(tab, name, "dob")
        if state(tab, "mdy", "the date before the location, nothing answered"):
            answer_part(tab, name, "dob")
            tap(tab, f".{name}-next")
            tab.wait_for_timeout(400)
            tab.wait_for_selector(f'{pick} option[value="UK"]', state="attached", timeout=5000)
            choose(tab, "UK")
            tap(tab, f".{name}-back")
            tab.wait_for_timeout(400)
            if state(tab, "dmy", "the date before the location, UK then chosen"):
                if tab.evaluate(values_js) != ["14", "8", "1992"]:
                    faults.append(f"{where}: the date given before the location read "
                                  f"{tab.evaluate(values_js)!r} once UK was chosen - 14, 8, 1992")
                tab.evaluate("(v) => Object.entries(v).forEach(([n, x]) => { "
                             "document.forms[0].elements[n].value = x; })", full)
                keys(tab, "dmy", "the date before the location, UK then chosen")
    finally:
        tab.close()
    # The wheels: columns and labels follow each answer, each turned to its
    # own box's value when it shows again, and each still writing its own box.
    tab = open_card(shell, page("UK;USA", 'data-hub-signup-dob-order="country" data-hub-signup-dob="wheel"'),
                    f"{name}-signup-dob-country-wheels")
    turn_js = (f"""(want) => Array.from(document.querySelectorAll('.{name}-wheel')).forEach((ul, k) => {{
      const rows = Array.from(ul.querySelectorAll('[role=option]'));
      const i = rows.findIndex(li => li.dataset.hubSignupValue === want[k]);
      ul.scrollTop = i * rows[0].getBoundingClientRect().height;
    }})""")
    turned_js = (f"() => Array.from(document.querySelectorAll('.{name}-wheel')).map(ul => "
                 "(ul.querySelector('[aria-selected=true]') || {dataset: {}}).dataset.hubSignupValue)")
    date = {"dd": "14", "dm": "8", "dy": "1992"}
    try:
        to_location(tab)
        for i, country in enumerate(("USA", "UK", "USA")):
            order = "mdy" if country == "USA" else "dmy"
            choose(tab, country)
            tap(tab, f".{name}-skip")
            tab.wait_for_timeout(500)
            state(tab, order, f"wheels, {country} chosen")
            cols = tab.evaluate(wheels_js)
            named = tab.evaluate(labels_js)
            expect = [{"label": named.get(n, ""), "aria": named.get(n, ""), "rows": rows[n]} for n in orders[order]]
            if cols != expect:
                faults.append(f"{where}, wheels, {country} chosen: the wheels stand {cols!r} - {expect!r}")
            if i == 0:
                tab.evaluate(turn_js, [date[n] for n in orders[order]])
                tab.wait_for_timeout(400)
            else:
                turned = tab.evaluate(turned_js)
                if turned != [date[n] for n in orders[order]]:
                    faults.append(f"{where}, wheels, {country} chosen again: the wheels show {turned!r} - "
                                  f"{[date[n] for n in orders[order]]!r}, each turned to its own box")
            got = tab.evaluate("() => ['dd', 'dm', 'dy'].map(n => document.forms[0].elements[n].value)")
            if got != ["14", "8", "1992"]:
                faults.append(f"{where}, wheels, {country} chosen: dd, dm, dy hold {got!r} - 14, 8, 1992")
            tap(tab, f".{name}-back")
            tab.wait_for_timeout(400)
    finally:
        tab.close()
    # The date and the location on one screen: the fields and the wheels
    # move in front of the visitor as the country changes, the date in them
    # kept.
    together = 'data-hub-signup-dob-order="country" data-hub-signup-screens="iam seeking | location dob | email"'
    tab = open_card(shell, page("UK;USA", together), f"{name}-signup-dob-country-together")
    try:
        to_location(tab)
        if tab.evaluate(SIGNUP_PARTS_JS) != ["location", "dob"]:
            faults.append(f"{where}: the location and the date did not share a screen")
        elif state(tab, "dmy", "the date beside the location, nothing answered"):
            for n in orders["dmy"]:
                tab.fill(f'input[name="{n}"]', full[n])
            for country, order in (("USA", "mdy"), ("UK", "dmy"), ("USA", "mdy")):
                choose(tab, country)
                if not state(tab, order, f"the date beside the location, {country} chosen"):
                    break
                keys(tab, order, f"the date beside the location, {country} chosen")
    finally:
        tab.close()
    tab = open_card(shell, page("UK;USA", together + ' data-hub-signup-dob="wheel"'),
                    f"{name}-signup-dob-country-together-wheels")
    try:
        to_location(tab)
        tab.wait_for_timeout(300)
        tab.evaluate(turn_js, [date[n] for n in orders["dmy"]])
        tab.wait_for_timeout(400)
        for country, order in (("USA", "mdy"), ("UK", "dmy")):
            choose(tab, country)
            tab.wait_for_timeout(300)
            what = f"wheels beside the location, {country} chosen"
            state(tab, order, what)
            cols = tab.evaluate(wheels_js)
            named = tab.evaluate(labels_js)
            expect = [{"label": named.get(n, ""), "aria": named.get(n, ""), "rows": rows[n]} for n in orders[order]]
            if cols != expect:
                faults.append(f"{where}, {what}: the wheels stand {cols!r} - {expect!r}")
            # The row each wheel is turned to, as well as the one it marks.
            at = tab.evaluate(f"""() => Array.from(document.querySelectorAll('.{name}-wheel')).map(ul => {{
              const rows = Array.from(ul.querySelectorAll('[role=option]'));
              const row = rows[Math.round(ul.scrollTop / rows[0].getBoundingClientRect().height)];
              return row && row.dataset.hubSignupValue; }})""")
            turned = tab.evaluate(turned_js)
            if turned != [date[n] for n in orders[order]] or at != turned:
                faults.append(f"{where}, {what}: the wheels show {at!r} marked {turned!r} - "
                              f"{[date[n] for n in orders[order]]!r}, each turned to its own box")
            if tab.evaluate(values_js) != ["14", "8", "1992"]:
                faults.append(f"{where}, {what}: dd, dm, dy hold {tab.evaluate(values_js)!r} - 14, 8, 1992")
    finally:
        tab.close()
    # Fields not each set directly in the date row cannot be moved: country
    # keeps day, month, year and its jump whatever the answer, unmarked.
    day = re.compile(rf'<label class="{name}-field"><span>[^<]*</span><input name="dd"[^>]*></label>')
    if len(day.findall(html)) == 1:
        wrapped = day.sub(lambda m: f"<div>{m.group(0)}</div>", html, count=1)
        tab = open_card(shell, with_settings(wrapped, f'data-hub-signup-places="USA;UK" '
                                                      f'data-hub-signup-places-from="{SIGNUP_PLACES}" '
                                                      'data-hub-signup-dob-order="country"'),
                        f"{name}-signup-dob-country-wrapped")
        try:
            if state(tab, "dmy", "a field wrapped, nothing answered"):
                to_location(tab)
                choose(tab, "USA")
                tap(tab, f".{name}-skip")
                tab.wait_for_timeout(400)
                if state(tab, "dmy", "a field wrapped, USA chosen"):
                    tab.focus('input[name="dd"]')
                    tab.keyboard.type("4")
                    now = tab.evaluate(active_js)
                    if now != "dm":
                        faults.append(f"{where}, a field wrapped, USA chosen: 4 in dd left the focus on "
                                      f"{now!r} - markup it cannot reorder keeps day, month, year")
        finally:
            tab.close()
    else:
        faults.append(f"{where}: the day field is not where this check expects it")
    # dob-start opens the year wheel at its year wherever the country puts it.
    year = str(__import__("datetime").date.today().year - 30)
    tab = open_card(shell, page("UK;USA", 'data-hub-signup-dob-order="country" data-hub-signup-dob="wheel" '
                                'data-hub-signup-dob-start="30" '
                                'data-hub-signup-dob-order-countries="USA=ymd; *=dmy"'),
                    f"{name}-signup-dob-country-start")
    try:
        to_location(tab)
        for country, order in (("USA", "ymd"), ("UK", "dmy")):
            choose(tab, country)
            tap(tab, f".{name}-skip")
            tab.wait_for_timeout(500)
            what = f"dob-start=30, {country} chosen"
            state(tab, order, what)
            want = [year if n == "dy" else "" for n in orders[order]]
            turned = tab.evaluate(turned_js)
            if turned != want or tab.evaluate(values_js) != ["", "", year]:
                faults.append(f"{where}, {what}: the wheels show {turned!r} and the boxes hold "
                              f"{tab.evaluate(values_js)!r} - {want!r}, the year {year} wherever it stands")
            tap(tab, f".{name}-back")
            tab.wait_for_timeout(400)
    finally:
        tab.close()
    # Boxes from 60rem and wheels on a phone: each width shows the country's
    # order, and a date given at one is turned to at the other.
    tab = open_card(shell, page("UK;USA", 'data-hub-signup-dob-order="country" data-hub-signup-dob="wheel" '
                                'data-hub-signup-dob-wide="boxes"'),
                    f"{name}-signup-dob-country-wide", width=WIDTH)
    try:
        to_location(tab)
        for i, (country, order) in enumerate((("USA", "mdy"), ("UK", "dmy"))):
            if i:
                tab.set_viewport_size({"width": WIDTH, "height": HEIGHT})
                tab.wait_for_timeout(500)
                tap(tab, f".{name}-back")
                tab.wait_for_timeout(400)
            choose(tab, country)
            tap(tab, f".{name}-skip")
            tab.wait_for_timeout(500)
            what = f"boxes wide, {country} chosen"
            state(tab, order, what)
            if not i:
                if not all(tab.locator(f'input[name="{n}"]').is_visible() for n in orders[order]):
                    faults.append(f"{where}, {what}: the boxes do not show from 60rem - boxes wide, "
                                  f"wheels on a phone")
                    break
                for n in orders[order]:
                    tab.fill(f'input[name="{n}"]', date[n])
            tab.set_viewport_size({"width": PHONE, "height": HEIGHT})
            tab.wait_for_timeout(700)
            what = f"the wheels once narrowed, {country} chosen"
            cols = tab.evaluate(wheels_js)
            named = tab.evaluate(labels_js)
            expect = [{"label": named.get(n, ""), "aria": named.get(n, ""), "rows": rows[n]} for n in orders[order]]
            if cols != expect:
                faults.append(f"{where}, {what}: the wheels stand {cols!r} - {expect!r}")
            turned = tab.evaluate(turned_js)
            if turned != [date[n] for n in orders[order]] or tab.evaluate(values_js) != ["14", "8", "1992"]:
                faults.append(f"{where}, {what}: the wheels show {turned!r} and the boxes hold "
                              f"{tab.evaluate(values_js)!r} - {[date[n] for n in orders[order]]!r}, "
                              f"each turned to its own box")
    finally:
        tab.close()
    # The places arriving while the date is being given: the order becomes
    # that of the first country the platform holds, the one the step offers
    # first, and the box or wheel being used keeps the focus. United Kingdom
    # is not a name the platform holds, so the first it holds is USA; two are
    # left, so the step asks which rather than answering it.
    hold_js = ("(() => { const f = window.fetch.bind(window); let go; "
               "const gate = new Promise((r) => { go = r; }); window.__placesGo = go; "
               "window.fetch = (u, o) => (/\\/index\\.json$/.test(String(u)) ? gate.then(() => f(u, o)) : f(u, o)); })()")

    def held(tab):
        signup_stub(SIGNUP_MEMBERS)(tab)
        tab.add_init_script(hold_js)
    first = 'data-hub-signup-dob-order="country" data-hub-signup-screens="iam seeking | dob | location | email"'
    tab = open_card(shell, page("United Kingdom; USA; UK", first), f"{name}-signup-dob-country-late", stub=held)
    try:
        walk_to(tab, name, "dob")
        what = "places arriving while dd is typed, United Kingdom, USA and UK listed"
        if state(tab, "dmy", f"{what}, before they arrive"):
            tab.focus('input[name="dd"]')
            tab.keyboard.type("1")
            tab.evaluate("() => window.__placesGo()")
            tab.wait_for_timeout(600)
            state(tab, "mdy", f"{what}, once they arrive")
            kept = tab.evaluate("() => [document.activeElement && document.activeElement.name, "
                                "document.activeElement && document.activeElement.selectionStart]")
            if kept != ["dd", 1]:
                faults.append(f"{where}, {what}: the focus and caret went to {kept!r} - ['dd', 1], "
                              f"the box being typed in keeps both")
            tab.keyboard.type("4")
            now = tab.evaluate(active_js)
            if tab.evaluate(values_js)[0] != "14" or now != "dy":
                faults.append(f"{where}, {what}: 4 then typed left dd {tab.evaluate(values_js)[0]!r} and the "
                              f"focus on {now!r} - 14, and on to dy, next in month, day, year")
    finally:
        tab.close()
    tab = open_card(shell, page("Atlantis; USA; UK", first + ' data-hub-signup-dob="wheel"'),
                    f"{name}-signup-dob-country-late-wheels", stub=held)
    try:
        walk_to(tab, name, "dob")
        tab.wait_for_timeout(300)
        what = "places arriving while a wheel is turned, Atlantis, USA and UK listed"
        if state(tab, "dmy", f"{what}, before they arrive"):
            tab.evaluate(f"() => {{ document.querySelector('.{name}-wheel').focus(); "
                         "window.__held = document.activeElement; }")
            tab.evaluate("() => window.__placesGo()")
            tab.wait_for_timeout(600)
            state(tab, "mdy", f"{what}, once they arrive")
            if not tab.evaluate("() => !!window.__held && document.activeElement === window.__held"):
                faults.append(f"{where}, {what}: the wheel being turned lost the focus - it keeps it")
            cols = tab.evaluate(wheels_js)
            named = tab.evaluate(labels_js)
            expect = [{"label": named.get(n, ""), "aria": named.get(n, ""), "rows": rows[n]} for n in orders["mdy"]]
            if cols != expect:
                faults.append(f"{where}, {what}: the wheels stand {cols!r} - {expect!r}")
    finally:
        tab.close()
    return faults + check_signup_dob_country_hands(shell, name, html, orders)


def check_signup_dob_country_hands(shell, name, html, orders):
    """dob-order=country under a visitor's hands: no places asked at all, a
    finger on a wheel, a key just pressed, and a year turned back to blank.
    The order waits for a hand to finish and never changes what a wheel or a
    box holds."""
    where = f"{name} signup dob-order=country"
    faults = []
    pick = '[data-hub-signup-part="location"] select'
    state_js = (f"() => [Array.from(document.querySelectorAll('.{name}-dob input')).map(i => i.name), "
                f"Array.from(document.querySelectorAll('.{name}-wheel')).map(ul => ul.getAttribute('aria-label')), "
                f"Object.fromEntries(Array.from(document.querySelectorAll('.{name}-dob .{name}-field'))"
                ".map(f => [f.querySelector('input').name, f.querySelector(':scope > span').textContent.trim()]))]")
    values_js = "() => ['dd', 'dm', 'dy'].map(n => document.forms[0].elements[n].value)"
    # Each wheel's field, in the order they stand, and the row it is turned to.
    turned_js = (f"""() => Array.from(document.querySelectorAll('.{name}-wheel')).map(ul => {{
      const rows = Array.from(ul.querySelectorAll('[role=option]'));
      const row = rows[Math.round(ul.scrollTop / rows[0].getBoundingClientRect().height)];
      return [row && row.dataset.hubSignupValue,
              (ul.querySelector('[aria-selected=true]') || {{dataset: {{}}}}).dataset.hubSignupValue]; }})""")
    # Turn the wheel for field `n` to the row holding `v`, as a scroll does.
    turn_js = (f"""([k, v]) => {{ const ul = document.querySelectorAll('.{name}-wheel')[k];
      const rows = Array.from(ul.querySelectorAll('[role=option]'));
      ul.scrollTop = rows.findIndex(li => li.dataset.hubSignupValue === v) * rows[0].getBoundingClientRect().height; }}""")

    def page(places, attrs):
        return with_settings(html, f'data-hub-signup-places="{places}" '
                                   f'data-hub-signup-places-from="{SIGNUP_PLACES}" {attrs}'.strip())

    def state(tab, order, what, wheels=False):
        fields, labels, named = tab.evaluate(state_js)
        want = orders[order]
        ok = fields == want and (not wheels or labels == [named.get(n) for n in want])
        if not ok:
            faults.append(f"{where}, {what}: the fields stand {fields!r}"
                          + (f", the wheels {labels!r}" if wheels else "") + f" - {want!r}, {order}")
        return ok

    def index(tab, order, n):
        return orders[order].index(n)

    def to_location(tab):
        walk_to(tab, name, "location")
        tab.wait_for_selector(f'{pick} option[value="USA"]', state="attached", timeout=5000)
        tab.wait_for_timeout(300)

    # No places asked: no location step, the order of "*", and nothing thrown.
    bare = re.sub(r'\sdata-hub-signup-places(?:-from)?="[^"]*"', "", html)
    if "data-hub-signup-places" in bare:
        faults.append(f"{where}: the sample's places could not be taken off for the check without them")
    for k, (setting, order) in enumerate((("", "dmy"), ('data-hub-signup-dob-order-countries="USA=mdy; *=ymd"', "ymd"))):
        errors = []

        def listen(tab):
            signup_stub(SIGNUP_MEMBERS)(tab)
            tab.on("pageerror", lambda e: errors.append(str(e)))
        what = f"no places asked, {setting or 'no list'}"
        tab = open_card(shell, with_settings(bare, f'data-hub-signup-dob-order="country" {setting}'.strip()),
                        f"{name}-signup-dob-country-bare-{k}", stub=listen)
        try:
            if not tab.evaluate("() => !!document.querySelector('.hub-signup-live')"):
                faults.append(f"{where}, {what}: the card stayed the authored form - it comes alive")
            seen = walk_to(tab, name, "dob")
            if any("location" in s for s in seen):
                faults.append(f"{where}, {what}: a location step was asked - none is, without places")
            state(tab, order, what)
            answer_part(tab, name, "dob")
            if tab.evaluate(values_js) != ["14", "8", "1992"]:
                faults.append(f"{where}, {what}: dd, dm, dy hold {tab.evaluate(values_js)!r} - 14, 8, 1992")
        finally:
            tab.close()
        if errors:
            faults.append(f"{where}, {what}: the page threw {errors!r}")

    # A finger on the day wheel when the places arrive: the swipe goes on
    # where the finger takes it, and the order follows once it is let go.
    hold_js = ("(() => { const f = window.fetch.bind(window); let go; "
               "const gate = new Promise((r) => { go = r; }); window.__placesGo = go; "
               "window.fetch = (u, o) => (/\\/index\\.json$/.test(String(u)) ? gate.then(() => f(u, o)) : f(u, o)); })()")

    def held(tab):
        signup_stub(SIGNUP_MEMBERS)(tab)
        tab.add_init_script(hold_js)
    finger_js = (f"""(type) => {{ const ul = document.querySelectorAll('.{name}-wheel')[0];
      if (type === 'down') {{
        ul.dispatchEvent(new PointerEvent('pointerdown', {{ bubbles: true, pointerType: 'touch' }}));
        ul.dispatchEvent(new Event('touchstart', {{ bubbles: true }}));
        ul.dispatchEvent(new PointerEvent('pointercancel', {{ bubbles: true, pointerType: 'touch' }}));
      }} else ul.dispatchEvent(new Event('touchend', {{ bubbles: true }})); }}""")
    first = ('data-hub-signup-dob-order="country" data-hub-signup-screens="iam seeking | dob | location | email" '
             'data-hub-signup-dob="wheel"')
    tab = open_card(shell, page("United Kingdom; USA", first), f"{name}-signup-dob-country-swipe", stub=held)
    try:
        walk_to(tab, name, "dob")
        tab.wait_for_timeout(300)
        what = "places arriving mid-swipe on the day wheel"
        if state(tab, "dmy", f"{what}, before they arrive", wheels=True):
            tab.evaluate(finger_js, "down")
            tab.evaluate(turn_js, [0, "14"])
            tab.wait_for_timeout(200)
            tab.evaluate("() => window.__placesGo()")
            tab.wait_for_timeout(600)
            if state(tab, "dmy", f"{what}, the finger still down", wheels=True):
                tab.evaluate(turn_js, [0, "15"])
                tab.wait_for_timeout(300)
                at = tab.evaluate(turned_js)[0]
                if at != ["15", "15"]:
                    faults.append(f"{where}, {what}: the day wheel stands at {at!r} with the finger down - "
                                  f"['15', '15'], where the swipe took it")
            tab.evaluate(finger_js, "up")
            tab.wait_for_timeout(600)
            if state(tab, "mdy", f"{what}, once the finger lifts", wheels=True):
                at = tab.evaluate(turned_js)[index(tab, "mdy", "dd")]
                if at != ["15", "15"] or tab.evaluate(values_js) != ["15", "", ""]:
                    faults.append(f"{where}, {what}: once moved the day wheel stands at {at!r} and the boxes "
                                  f"hold {tab.evaluate(values_js)!r} - ['15', '15'], and 15 in dd alone")
    finally:
        tab.close()

    # A wheel turned by a key, and the country changed before the wheel is
    # read: the turn stands. With motion the wheel glides to its row, so the
    # country arrives while it is still on its way there; under reduced
    # motion it is there at once. The wheel holding the focus keeps its place
    # as the others move, so the turn is also made with the focus taken on to
    # the country before the glide ends: that wheel moves, and the order waits
    # for the turn.
    together = ('data-hub-signup-dob-order="country" data-hub-signup-screens="iam seeking | location dob | email" '
                'data-hub-signup-dob="wheel"')
    for motion, leave in ((False, False), (True, False), (True, True)):
        tab = open_card(shell, page("UK;USA", together),
                        f"{name}-signup-dob-country-key-{int(motion)}{int(leave)}")
        try:
            to_location(tab)
            if motion:
                tab.emulate_media(reduced_motion="no-preference")
                tab.wait_for_timeout(300)
            what = ("a key turning the day wheel just before USA is chosen" + (", with motion" if motion else "")
                    + (", the focus taken to the country" if leave else ""))
            if state(tab, "dmy", f"{what}, before", wheels=True):
                tab.evaluate(f"""([pick, leave]) => {{ const ul = document.querySelectorAll('.{name}-wheel')[0];
                  ul.focus();
                  ul.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'ArrowDown', bubbles: true, cancelable: true }}));
                  const s = document.querySelector(pick);
                  if (leave) s.focus();
                  s.value = 'USA';
                  s.dispatchEvent(new Event('change', {{ bubbles: true }})); }}""", [pick, leave])
                tab.wait_for_timeout(900 if motion else 600)
                if state(tab, "mdy", f"{what}, after", wheels=True):
                    at = tab.evaluate(turned_js)[index(tab, "mdy", "dd")]
                    if at != ["1", "1"] or tab.evaluate(values_js) != ["1", "", ""]:
                        faults.append(f"{where}, {what}: the day wheel stands at {at!r} and the boxes hold "
                                      f"{tab.evaluate(values_js)!r} - ['1', '1'], and 1 in dd, the row the key "
                                      f"turned it to")
        finally:
            tab.close()

    # dob-start opens the year once: turned back to blank, the year stays
    # blank whatever the country does next, on show or out of sight.
    year = str(__import__("datetime").date.today().year - 30)
    for shown in (True, False):
        screens = "iam seeking | location dob | email" if shown else "iam seeking | location | dob | email"
        tab = open_card(shell, page("UK;USA", 'data-hub-signup-dob-order="country" data-hub-signup-dob="wheel" '
                                    f'data-hub-signup-dob-start="30" data-hub-signup-screens="{screens}"'),
                        f"{name}-signup-dob-country-blank-{'shown' if shown else 'hidden'}")
        where_dob = "beside the location" if shown else "on its own screen"
        try:
            to_location(tab)
            if not shown:
                tap(tab, f".{name}-skip")
                tab.wait_for_timeout(500)
            what = f"a year turned to blank, the date {where_dob}"
            if tab.evaluate(values_js) != ["", "", year]:
                faults.append(f"{where}, {what}: dob-start=30 opened the boxes on {tab.evaluate(values_js)!r} - "
                              f"the year {year}")
                continue
            tab.evaluate(turn_js, [index(tab, "dmy", "dy"), ""])
            tab.wait_for_timeout(400)
            for country, order in (("USA", "mdy"), ("UK", "dmy")):
                if not shown:
                    tap(tab, f".{name}-back")
                    tab.wait_for_timeout(400)
                tab.select_option(pick, country)
                tab.wait_for_timeout(300)
                if not shown:
                    tap(tab, f".{name}-skip")
                    tab.wait_for_timeout(500)
                if not state(tab, order, f"{what}, {country} chosen", wheels=True):
                    break
                at = tab.evaluate(turned_js)[index(tab, order, "dy")]
                if at != ["", ""] or tab.evaluate(values_js) != ["", "", ""]:
                    faults.append(f"{where}, {what}, {country} chosen: the year wheel stands at {at!r} and the "
                                  f"boxes hold {tab.evaluate(values_js)!r} - blank, as the visitor left it")
                    break
        finally:
            tab.close()
    return faults + check_signup_dob_country_away(shell, name, html, orders)


def check_signup_dob_country_away(shell, name, html, orders):
    """dob-order=country with more than one hand, a hand the browser never
    lets go of, and a card a section around it hides. The order waits for the
    last pointer and the last finger, never waits for good, follows before
    the next step is drawn when the visitor moves on, and a wheel that is not
    drawn writes nothing into the boxes."""
    where = f"{name} signup dob-order=country"
    faults = []
    state_js = (f"() => [Array.from(document.querySelectorAll('.{name}-dob input')).map(i => i.name), "
                f"Array.from(document.querySelectorAll('.{name}-wheel')).map(ul => ul.getAttribute('aria-label')), "
                f"Object.fromEntries(Array.from(document.querySelectorAll('.{name}-dob .{name}-field'))"
                ".map(f => [f.querySelector('input').name, f.querySelector(':scope > span').textContent.trim()]))]")
    values_js = "() => ['dd', 'dm', 'dy'].map(n => document.forms[0].elements[n].value)"
    turned_js = (f"""() => Array.from(document.querySelectorAll('.{name}-wheel')).map(ul => {{
      const rows = Array.from(ul.querySelectorAll('[role=option]'));
      const row = rows[Math.round(ul.scrollTop / rows[0].getBoundingClientRect().height)];
      return [row && row.dataset.hubSignupValue,
              (ul.querySelector('[aria-selected=true]') || {{dataset: {{}}}}).dataset.hubSignupValue]; }})""")
    turn_js = (f"""([k, v]) => {{ const ul = document.querySelectorAll('.{name}-wheel')[k];
      const rows = Array.from(ul.querySelectorAll('[role=option]'));
      ul.scrollTop = rows.findIndex(li => li.dataset.hubSignupValue === v) * rows[0].getBoundingClientRect().height; }}""")
    # A pointer or a touch event on the day wheel: [type, pointer id or the
    # fingers still on the screen, pointer type].
    hand_js = (f"""([type, id, kind]) => {{ const ul = document.querySelectorAll('.{name}-wheel')[0];
      if (type.startsWith('pointer')) {{
        ul.dispatchEvent(new PointerEvent(type, {{ bubbles: true, pointerId: id, pointerType: kind || 'touch' }}));
        return;
      }}
      const touches = id.map(i => new Touch({{ identifier: i, target: ul }}));
      ul.dispatchEvent(new TouchEvent(type, {{ bubbles: true, touches, changedTouches: touches }})); }}""")
    hide_js = ("(off) => { document.querySelector('[data-hub-module~=\"signup\"]').parentElement"
               ".style.display = off ? 'none' : ''; }")
    date = {"dd": "14", "dm": "8", "dy": "1992"}
    hold_js = ("(() => { const f = window.fetch.bind(window); let go; "
               "const gate = new Promise((r) => { go = r; }); window.__placesGo = go; "
               "window.fetch = (u, o) => (/\\/index\\.json$/.test(String(u)) ? gate.then(() => f(u, o)) : f(u, o)); })()")

    def held(tab):
        signup_stub(SIGNUP_MEMBERS)(tab)
        tab.add_init_script(hold_js)

    def page(attrs):
        return with_settings(html, 'data-hub-signup-places="United Kingdom; USA" '
                                   f'data-hub-signup-places-from="{SIGNUP_PLACES}" {attrs}')

    def state(tab, order, what):
        fields, labels, named = tab.evaluate(state_js)
        want = orders[order]
        if fields == want and labels == [named.get(n) for n in want]:
            return True
        faults.append(f"{where}, {what}: the fields stand {fields!r}, the wheels {labels!r} - {want!r}, {order}")
        return False

    def wheels_at(tab, order, what):
        at = tab.evaluate(turned_js)
        want = [[date[n], date[n]] for n in orders[order]]
        if at != want or tab.evaluate(values_js) != ["14", "8", "1992"]:
            faults.append(f"{where}, {what}: the wheels stand at {at!r} and the boxes hold "
                          f"{tab.evaluate(values_js)!r} - {want!r}, and 14, 8, 1992")

    first = ('data-hub-signup-dob-order="country" data-hub-signup-screens="iam seeking | dob | location | email" '
             'data-hub-signup-dob="wheel"')

    def open_dob(stem, turn=False):
        tab = open_card(shell, page(first), f"{name}-signup-dob-country-{stem}", stub=held)
        walk_to(tab, name, "dob")
        tab.wait_for_timeout(300)
        if turn:
            for k, n in enumerate(orders["dmy"]):
                tab.evaluate(turn_js, [k, date[n]])
            tab.wait_for_timeout(400)
        return tab

    # Hands on the date while the places arrive: [(events, the order after them)].
    hands = (
        ("two pointers, one lifted then the other",
         [(["pointerdown", 1], None), (["pointerdown", 2], None), ("go", "dmy"),
          (["pointerup", 1], "dmy"), (["pointerup", 2], "mdy")]),
        ("two fingers the browser takes for a swipe, one lifted then the other",
         [(["pointerdown", 1], None), (["touchstart", [1]], None), (["pointerdown", 2], None),
          (["touchstart", [1, 2]], None), (["pointercancel", 1], None), (["pointercancel", 2], None),
          ("go", "dmy"), (["touchend", [2]], "dmy"), (["touchend", []], "mdy")]),
        ("a finger cancelled as a pointer with no touch events after it",
         [(["pointerdown", 3], None), ("go", "dmy"), (["pointercancel", 3], "mdy")]),
        ("a pointer held as the window loses the visitor",
         [(["pointerdown", 4, "mouse"], None), ("go", "dmy"), ("blur", "mdy")]),
    )
    for k, (what, steps) in enumerate(hands):
        what = f"places arriving with {what}"
        tab = open_dob(f"hands-{k}")
        try:
            if not state(tab, "dmy", f"{what}, before they arrive"):
                continue
            for step, order in steps:
                if step == "go":
                    tab.evaluate("() => window.__placesGo()")
                elif step == "blur":
                    tab.evaluate("() => window.dispatchEvent(new Event('blur'))")
                else:
                    tab.evaluate(hand_js, step + [None] * (3 - len(step)))
                if order:
                    tab.wait_for_timeout(600)
                    if not state(tab, order, f"{what}, after {step if isinstance(step, str) else step[0]}"
                                              f"{'' if isinstance(step, str) else ' ' + str(step[1])}"):
                        break
        finally:
            tab.close()

    # A pointer the browser never lets go of, and the visitor moving on: the
    # order follows as the step changes, before the next one is drawn, and
    # what the date holds is kept.
    what = "a pointer never let go, places arriving, then Next"
    tab = open_dob("leave", turn=True)
    try:
        tab.evaluate(hand_js, ["pointerdown", 5, "mouse"])
        tab.evaluate("() => window.__placesGo()")
        tab.wait_for_timeout(600)
        if state(tab, "dmy", f"{what}, before Next"):
            got = tab.evaluate(f"""() => {{ document.querySelector('.{name}-next').click();
              return [Array.from(document.querySelectorAll('.{name}-dob input')).map(i => i.name),
                      document.querySelector('[data-hub-module~="signup"]').getAttribute('data-hub-signup-at')]; }}""")
            if got != [orders["mdy"], "location"]:
                faults.append(f"{where}, {what}: as the step changed the fields stood {got[0]!r} on {got[1]!r} - "
                              f"{orders['mdy']!r} on location, the order followed before the next step is drawn")
            tab.wait_for_timeout(600)
            if tab.evaluate(values_js) != ["14", "8", "1992"]:
                faults.append(f"{where}, {what}: the boxes hold {tab.evaluate(values_js)!r} - 14, 8, 1992")
            tap(tab, f".{name}-back")
            tab.wait_for_timeout(600)
            if state(tab, "mdy", f"{what}, then Back"):
                wheels_at(tab, "mdy", f"{what}, then Back")
    finally:
        tab.close()

    # The card hidden by a section around it: a wheel turned just before it
    # hides, and the places arriving while it is hidden, write nothing into
    # the boxes; shown again, each wheel stands at its box.
    what = "the card hidden by a section around it"
    tab = open_dob("hidden", turn=True)
    try:
        # The turn and the hiding in one go, before the wheel is read.
        tab.evaluate(f"() => {{ ({turn_js})([0, '15']); ({hide_js})(true); }}")
        tab.wait_for_timeout(400)
        if tab.evaluate(values_js) != ["14", "8", "1992"]:
            faults.append(f"{where}, {what} as the day wheel turns: the boxes hold "
                          f"{tab.evaluate(values_js)!r} - 14, 8, 1992, a wheel not drawn writes nothing")
        tab.evaluate(hide_js, False)
        tab.wait_for_timeout(500)
        if state(tab, "dmy", f"{what} as the day wheel turns, shown again"):
            wheels_at(tab, "dmy", f"{what} as the day wheel turns, shown again")
        tab.evaluate(hide_js, True)
        tab.evaluate("() => window.__placesGo()")
        tab.wait_for_timeout(600)
        what = f"{what} as the places arrive"
        if tab.evaluate(values_js) != ["14", "8", "1992"]:
            faults.append(f"{where}, {what}: the boxes hold {tab.evaluate(values_js)!r} - 14, 8, 1992, "
                          f"a wheel not drawn writes nothing")
        tab.evaluate(hide_js, False)
        tab.wait_for_timeout(500)
        if state(tab, "mdy", f"{what}, shown again"):
            wheels_at(tab, "mdy", f"{what}, shown again")
    finally:
        tab.close()

    # Hidden from the start, the date on the first step: shown, the year opens
    # where dob-start asks, as it does on a card in sight.
    what = "the card hidden by a section around it from the start, dob-start=30"
    year = str(__import__("datetime").date.today().year - 30)
    hidden = page('data-hub-signup-dob-order="country" data-hub-signup-dob="wheel" data-hub-signup-dob-start="30" '
                  'data-hub-signup-screens="dob | iam seeking | location | email"').replace(
        "</head>", '<style id="behaviour-check-hide">*:has(> [data-hub-module~="signup"]) '
                   "{ display: none !important; }</style></head>", 1)
    tab = open_card(shell, hidden, f"{name}-signup-dob-country-hidden-first", stub=held)
    try:
        tab.evaluate("() => document.getElementById('behaviour-check-hide').remove()")
        tab.wait_for_timeout(500)
        at = tab.evaluate(turned_js)[orders["dmy"].index("dy")]
        if at != [year, year] or tab.evaluate(values_js) != ["", "", year]:
            faults.append(f"{where}, {what}, shown: the year wheel stands at {at!r} and the boxes hold "
                          f"{tab.evaluate(values_js)!r} - [{year!r}, {year!r}], and the year {year} alone")
    finally:
        tab.close()
    return faults + check_signup_dob_country_unseen(shell, name, html, orders)


def check_signup_dob_country_unseen(shell, name, html, orders):
    """dob-order=country where the browser cannot say when the wheels are
    drawn, and where the wheels turn themselves. A wheel not drawn as its step
    showed is placed when the visitor reaches for it, and the turn writes its
    box; a wheel moved or put back by the card itself writes nothing, so a year
    typed at the other width that no wheel holds stays as typed."""
    where = f"{name} signup dob-order=country"
    faults = []
    pick = '[data-hub-signup-part="location"] select'
    values_js = "() => ['dd', 'dm', 'dy'].map(n => document.forms[0].elements[n].value)"
    turn_js = (f"""([k, v]) => {{ const ul = document.querySelectorAll('.{name}-wheel')[k];
      const rows = Array.from(ul.querySelectorAll('[role=option]'));
      ul.scrollTop = rows.findIndex(li => li.dataset.hubSignupValue === v) * rows[0].getBoundingClientRect().height; }}""")
    # A hand on wheel k: pressed, the wheel turned to the row holding v, let go.
    hand_js = (f"""([k, v]) => {{ const ul = document.querySelectorAll('.{name}-wheel')[k];
      ul.dispatchEvent(new PointerEvent('pointerdown', {{ bubbles: true, pointerId: 9, pointerType: 'mouse' }}));
      const rows = Array.from(ul.querySelectorAll('[role=option]'));
      ul.scrollTop = rows.findIndex(li => li.dataset.hubSignupValue === v) * rows[0].getBoundingClientRect().height;
      ul.dispatchEvent(new PointerEvent('pointerup', {{ bubbles: true, pointerId: 9, pointerType: 'mouse' }})); }}""")
    year = str(__import__("datetime").date.today().year - 30)

    def page(places, attrs):
        return with_settings(html, f'data-hub-signup-places="{places}" '
                                   f'data-hub-signup-places-from="{SIGNUP_PLACES}" {attrs}')

    # No ResizeObserver, and the card hidden by a section around it as the
    # date's step shows: shown, the visitor's first turn of a wheel, by a
    # pointer or by a key, places the wheels and is written into its box.
    hidden = page("UK;USA", 'data-hub-signup-dob-order="country" data-hub-signup-dob="wheel" '
                  'data-hub-signup-dob-start="30" data-hub-signup-screens="dob | iam seeking | location | email"'
                  ).replace("</head>", '<style id="behaviour-check-hide">*:has(> [data-hub-module~="signup"]) '
                                       "{ display: none !important; }</style></head>", 1)
    for how in ("pointer", "key"):
        errors = []

        def unobserved(tab):
            signup_stub(SIGNUP_MEMBERS)(tab)
            tab.add_init_script("delete window.ResizeObserver;")
            tab.on("pageerror", lambda e: errors.append(str(e)))
        what = f"no ResizeObserver, the card hidden as the date showed, then a wheel turned by a {how}"
        tab = open_card(shell, hidden, f"{name}-signup-dob-country-unobserved-{how}", stub=unobserved)
        try:
            if tab.evaluate("() => 'ResizeObserver' in window"):
                faults.append(f"{where}, {what}: the page still has a ResizeObserver")
                continue
            tab.evaluate("() => document.getElementById('behaviour-check-hide').remove()")
            tab.wait_for_timeout(500)
            if how == "pointer":
                tab.evaluate(hand_js, [0, "14"])
                want = ["14", "", year]
            else:
                tab.focus(f".{name}-wheel >> nth=1")
                tab.keyboard.press("ArrowDown")
                want = ["", "1", year]
            tab.wait_for_timeout(500)
            if tab.evaluate(values_js) != want:
                faults.append(f"{where}, {what}: the boxes hold {tab.evaluate(values_js)!r} - {want!r}, the "
                              f"turn written and the year opened at dob-start")
        finally:
            tab.close()
        if errors:
            faults.append(f"{where}, {what}: the page threw {errors!r}")

    # A year typed at the boxes' width that no wheel holds, the wheels at the
    # other width, and the country changed beside them: the wheels move and
    # are put back where they stood, and the year stays as typed. A turn after
    # that is still written, back to the row the card put it at as well.
    together = ('data-hub-signup-dob-order="country" data-hub-signup-screens="iam seeking | location dob | email" '
                'data-hub-signup-dob="wheel" data-hub-signup-dob-wide="boxes"')
    what = "a year no wheel holds typed at the boxes' width, then the wheels, then USA chosen"
    tab = open_card(shell, page("UK;USA", together), f"{name}-signup-dob-country-stale")
    try:
        walk_to(tab, name, "location")
        tab.wait_for_selector(f'{pick} option[value="USA"]', state="attached", timeout=5000)
        tab.wait_for_timeout(300)
        tab.evaluate(turn_js, [orders["dmy"].index("dy"), "1992"])
        tab.wait_for_timeout(400)
        steps = []
        steps.append(("the year wheel turned to 1992", ["", "", "1992"]))
        if tab.evaluate(values_js) == steps[-1][1]:
            tab.set_viewport_size({"width": WIDTH, "height": HEIGHT})
            tab.wait_for_timeout(500)
            tab.fill('input[name="dy"]', "1900")
            tab.set_viewport_size({"width": PHONE, "height": HEIGHT})
            tab.wait_for_timeout(700)
            steps.append(("1900 typed at the boxes' width, then narrowed to the wheels", ["", "", "1900"]))
        if tab.evaluate(values_js) == steps[-1][1] and len(steps) == 2:
            tab.select_option(pick, "USA")
            tab.wait_for_timeout(600)
            steps.append(("USA chosen", ["", "", "1900"]))
            moved = tab.evaluate(f"() => Array.from(document.querySelectorAll('.{name}-dob input')).map(i => i.name)")
            if moved != orders["mdy"]:
                faults.append(f"{where}, {what}: the fields stand {moved!r} - {orders['mdy']!r}, mdy")
        if tab.evaluate(values_js) == steps[-1][1] and len(steps) == 3:
            tab.evaluate(turn_js, [orders["mdy"].index("dy"), "1990"])
            tab.wait_for_timeout(400)
            steps.append(("then the year wheel turned to 1990", ["", "", "1990"]))
        # And back to the row the card put it at: a turn like any other.
        if tab.evaluate(values_js) == steps[-1][1] and len(steps) == 4:
            tab.evaluate(turn_js, [orders["mdy"].index("dy"), "1992"])
            tab.wait_for_timeout(400)
            steps.append(("then back to 1992", ["", "", "1992"]))
        said, want = steps[-1]
        if tab.evaluate(values_js) != want:
            faults.append(f"{where}, {what}, {said}: dd, dm, dy hold {tab.evaluate(values_js)!r} - {want!r}")
    finally:
        tab.close()
    return faults


# The platform's tagging, as a page whose tracking script runs carries it: each
# call kept, and the link answered tagged - a source, a pn for the route asked
# for, and an mt the visitor's own answer must beat.
PLATFORM_TAG_JS = """
window.hubTracking = { referrerSource: 'ref.example', tag(href, options) {
  window.__keep('tag', JSON.stringify({ href, route: options && options.route }));
  const u = new URL(href);
  u.searchParams.set('utm_source', 'platform');
  u.searchParams.set('pn', 'ai~platform-' + (options && options.route) + '~page~/');
  u.searchParams.set('mt', '9');
  return u.href;
} };
"""
# Pages where the tagging is not there to use, each handing off as the card
# always has: tracking with no tagging in it, tagging that fails, and tagging
# that answers with something other than the link.
PLATFORM_ABSENT = (
    ("no tracking", ""),
    ("tracking without tagging", "window.hubTracking = { referrerSource: 'ref.example' };"),
    ("tagging that fails", "window.hubTracking = { tag() { throw new Error('unavailable'); } };"),
    ("tagging that answers nothing", "window.hubTracking = { tag() { return undefined; } };"),
    ("tagging that answers another link", "window.hubTracking = { tag() { return 'https://example.invalid/elsewhere'; } };"),
)


def check_signup_platform(shell, name, tokens):
    """Where the platform's tagging is on the page, the card hands it the link
    with no tracking of its own - the join link's own parameters and the
    page's hidden fields only - and sends what comes back with the answers on
    top. Anywhere else it hands off exactly as it always has."""
    where = f"{name} platform tracking"
    faults = []
    html = page_for(name, "signup", tokens, "hub.js", PHONE)
    html = html.replace(f'action="{SIGNUP_JOIN}"', f'action="{SIGNUP_JOIN}?own=1"', 1)
    html = re.sub(r'(<form class="(?:signup-steps-card|signup-card-form)"[^>]*>)',
                  r'\1<input type="hidden" name="utm_campaign" value="authored">', html, count=1)
    query = "?utm_source=s&utm_medium=m"

    def run(script, stem):
        # Kept outside the page: the card leaves for the join link straight
        # after the hand-off, and the page's own record goes with it.
        kept = []

        def stub(tab):
            signup_stub(SIGNUP_MEMBERS)(tab)
            tab.expose_function("__keep", lambda kind, value: kept.append((kind, value)))
            tab.add_init_script("addEventListener('hub:signup:handoff', e => window.__keep('handoff', e.detail.url))")
            if script:
                tab.add_init_script(script)
        tab = open_card(shell, html, f"{name}-platform-{stem}", query=query, stub=stub)
        try:
            walk_to(tab, name, "email")
            answer_part(tab, name, "email")
            tap(tab, f".{name}-submit")
            tab.wait_for_timeout(400)
        finally:
            tab.close()
        url = next((v for k, v in kept if k == "handoff"), "")
        return url, [json.loads(v) for k, v in kept if k == "tag"]

    def fields_of(url):
        return dict(p.split("=", 1) for p in url.split("?", 1)[-1].split("&") if "=" in p)

    url, tagged = run(PLATFORM_TAG_JS, "tag")
    fields = fields_of(url)
    if len(tagged) != 1 or tagged[0].get("route") != "sc":
        faults.append(f"{where}: the platform's tagging was asked {len(tagged)} time(s), "
                      f"route {tagged[0].get('route') if tagged else None!r} - once, for the card's route 'sc'")
    else:
        given = fields_of(tagged[0]["href"])
        own = {k: given.get(k) for k in ("own", "utm_campaign")}
        if own != {"own": "1", "utm_campaign": "authored"}:
            faults.append(f"{where}: the link handed to the platform carried {own!r} - the join "
                          f"link's own parameters and the page's hidden fields")
        # culture is not among them: the card carries it as a hidden field.
        added = sorted(k for k in ("utm_source", "utm_medium", "pn") if k in given)
        if added:
            faults.append(f"{where}: the link handed to the platform already carried {added!r} - "
                          f"tracking is the platform's to add")
    if not url.startswith(SIGNUP_JOIN + "?"):
        faults.append(f"{where}: handed off to {url.split('?')[0]!r}, not the join link")
    if fields.get("utm_source") != "platform" or "utm_medium" in fields:
        faults.append(f"{where}: sent utm_source={fields.get('utm_source')!r}, utm_medium="
                      f"{fields.get('utm_medium')!r} - the platform's tagging alone, none of the card's own")
    if fields.get("pn") != "ai~platform-sc~page~/":
        faults.append(f"{where}: pn sent as {fields.get('pn')!r} - the platform's, ~ and / written plain")
    if fields.get("mt") != "2" or fields.get("firstname") != "Sam%20Lee" or "+" in url:
        faults.append(f"{where}: the answers were not on top of the platform's link (mt "
                      f"{fields.get('mt')!r}, firstname {fields.get('firstname')!r})")

    for label, script in PLATFORM_ABSENT:
        url, tagged = run(script, re.sub(r"\W+", "-", label))
        if not url:
            faults.append(f"{where}: {label}: the card handed nothing off")
            continue
        fields = fields_of(url)
        got = {k: fields.get(k) for k in ("utm_source", "utm_medium", "own", "utm_campaign", "mt")}
        want = {"utm_source": "s", "utm_medium": "m", "own": "1", "utm_campaign": "authored", "mt": "2"}
        if not url.startswith(SIGNUP_JOIN + "?") or got != want or not fields.get("pn", "").startswith(SIGNUP_PN):
            faults.append(f"{where}: {label}: handed off {url!r} - as the card always has, the "
                          f"visitor's parameters, the page's own and pn {SIGNUP_PN!r}")
    return faults


ANALYTICS_EVENTS_JS = """
() => (window.dataLayer || []).filter(e => e && e[0] === 'event')
        .map(e => Object.assign({ event: e[1] }, e[2]))
"""


def analytics_stub(tag=True, layer=True, live=True):
    """The member search, places and hand-off stubbed as for any card, and the
    platform's analytics as its footer leaves them: a measurement id named,
    an empty queue, and the id configured only when window.__configure() is
    called, as the platform's tag does a moment after the page loads."""
    def before(tab):
        signup_stub(SIGNUP_MEMBERS)(tab)
        script = []
        if layer:
            script.append("window.dataLayer = [];")
        if tag:
            script.append(f"window.gTagList = {{hubaiTrackingCode: '{SIGNUP_TAG}'}};")
        script.append("window.__configure = () => { (function () { window.dataLayer.push(arguments); })"
                      f"('config', '{SIGNUP_TAG}', {{}}); }};")
        if not live:
            script.append("window.templateInfo.is_prod = false;")
        tab.add_init_script("\n".join(script))
    return before


def check_signup_analytics(shell, name, tokens):
    """What the card tells the platform's analytics: nothing until the
    platform has configured its measurement id, then the card shown, each
    screen the first time it is reached and the hand-off, all to that id; on
    a preview nothing at all; and with no analytics on the page the card
    hands off exactly as it does with them."""
    where = f"{name} analytics"
    faults = []
    html = page_for(name, "signup", tokens, "hub.js", PHONE)
    tab = open_card(shell, html, f"{name}-analytics", stub=analytics_stub())
    try:
        early = tab.evaluate(ANALYTICS_EVENTS_JS)
        tab.evaluate("() => window.__configure()")
        tab.wait_for_timeout(1500)
        shown = tab.evaluate(ANALYTICS_EVENTS_JS)
        walk_to(tab, name, "email")
        # Back from the last screen and on again: a screen reached twice is
        # reported once.
        tap(tab, f".{name}-back")
        tab.wait_for_timeout(300)
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(300)
        fields = hand_off(tab, name)
        events = tab.evaluate(ANALYTICS_EVENTS_JS)
    finally:
        tab.close()
    if early:
        faults.append(f"{where}: {[e['event'] for e in early]} sent before the platform configured "
                      f"its measurement id - an event waits until it has")
    if [e["event"] for e in shown] != ["signup_card_view"]:
        faults.append(f"{where}: once the id was configured the page held {[e['event'] for e in shown]!r} "
                      f"- one signup_card_view, sent when it could be")
    names = [e["event"] for e in events]
    steps = [e.get("card_step") for e in events if e["event"] == "signup_card_step"]
    total = events[-1].get("card_steps") if events else None
    if (not events or names[0] != "signup_card_view" or names[-1] != "signup_card_handoff"
            or steps != list(range(2, (total or 0) + 1))):
        faults.append(f"{where}: sent {[(e['event'], e.get('card_step')) for e in events]!r} - the card shown, "
                      f"each of its {total} screens once from the second, then the hand-off")
    for e in events:
        if e.get("send_to") != SIGNUP_TAG:
            faults.append(f"{where}: {e['event']} sent to {e.get('send_to')!r}, not the platform's id")
            break
        if (e.get("card_kind") != name or e.get("hub_version") != bundle_version()
                or e.get("card_dob") not in ("boxes", "wheel") or not e.get("card_screens")):
            faults.append(f"{where}: {e['event']} carried {e!r} - the card's kind, version, date of "
                          f"birth and screens with every event")
            break
    if not fields.get("pn", "").startswith(SIGNUP_PN):
        faults.append(f"{where}: with analytics on the page, pn handed off as {fields.get('pn')!r}")
    if name != "signup-card":
        return faults
    # A preview: the platform's record says it is not live, and nothing is
    # sent, however the analytics stand.
    tab = open_card(shell, html, f"{name}-analytics-preview", stub=analytics_stub(live=False))
    try:
        tab.evaluate("() => window.__configure()")
        tab.wait_for_timeout(1500)
        walk_to(tab, name, "email")
        hand_off(tab, name)
        preview = tab.evaluate(ANALYTICS_EVENTS_JS)
    finally:
        tab.close()
    if preview:
        faults.append(f"{where}: a page that is not live sent {[e['event'] for e in preview]!r}")
    # A page whose tag never arrives (blocked, or never configured): the card
    # steps through and hands off as it always has, and nothing is thrown.
    for label, stub in (("no measurement id", analytics_stub(tag=False)),
                        ("an id but no queue", analytics_stub(layer=False))):
        errors = []

        def before(tab, stub=stub, errors=errors):
            stub(tab)
            tab.on("pageerror", lambda e: errors.append(str(e)))
        tab = open_card(shell, html, f"{name}-analytics-none", stub=before)
        try:
            walk_to(tab, name, "email")
            got = hand_off(tab, name)
            sent = tab.evaluate(ANALYTICS_EVENTS_JS)
        finally:
            tab.close()
        if errors:
            faults.append(f"{where}: with {label} the page threw {errors[0]}")
        if not got.get("pn", "").startswith(SIGNUP_PN):
            faults.append(f"{where}: with {label} the card handed off {got!r} - it hands off as it "
                          f"does with analytics")
        if sent:
            faults.append(f"{where}: with {label} the page still held {[e['event'] for e in sent]!r}")
    return faults


# The help site, where the card is a demonstration, and a partner's own domain,
# where it hands off as it always has.
SIGNUP_DEMO_HOST = "help.hubpeople.ai"
SIGNUP_OTHER_HOST = "www.partner.example"

SIGNUP_SENT_JS = """
(name) => {
  const box = document.querySelector(`.${name}-sent`);
  return box && Array.from(box.querySelectorAll('dt'))
    .map(dt => [dt.textContent, dt.nextElementSibling ? dt.nextElementSibling.textContent : null]);
}
"""


def check_signup_demo(shell, name, tokens):
    """On the help site the card reaches its finish, lists every value the
    join link would have carried, and stays there: no navigation, and nothing
    sent to the analytics from the card shown to the hand-off. Served from any
    other host the same card goes to the join link and reports the hand-off."""
    where = f"{name} demo"
    faults = []
    html = page_for(name, "signup", tokens, "hub.js", PHONE)
    for host in (SIGNUP_DEMO_HOST, SIGNUP_OTHER_HOST):
        left = []

        def before(tab, left=left):
            analytics_stub()(tab)
            tab.on("request", lambda r: left.append(r.url)
                   if r.is_navigation_request() and "/s/register/" in r.url else None)
        tab = open_card(shell, html, f"{name}-demo", stub=before, host=host)
        try:
            tab.evaluate("() => window.__configure()")
            tab.wait_for_timeout(1500)
            walk_to(tab, name, "email")
            fields = hand_off(tab, name)
            events = [e["event"] for e in tab.evaluate(ANALYTICS_EVENTS_JS)]
            url = tab.evaluate("() => window.__signupHandoff || ''")
            # Past the moment the card would leave, and past the 3s after
            # which a card that left gives the form back.
            tab.wait_for_timeout(3500)
            if host == SIGNUP_DEMO_HOST:
                sent = tab.evaluate(SIGNUP_SENT_JS, name)
                finish = tab.locator(f".{name}-finish").is_visible()
        finally:
            tab.close()
        if host != SIGNUP_DEMO_HOST:
            if not left:
                faults.append(f"{where}: on {host} the card never went to the join link")
            if not events or events[-1] != "signup_card_handoff":
                faults.append(f"{where}: on {host} the analytics held {events!r} - the hand-off "
                              f"reported last, as on any live page")
            continue
        if left:
            faults.append(f"{where}: on {host} the card went to {left[0]} - a demonstration goes nowhere")
        if events:
            faults.append(f"{where}: on {host} the analytics held {events!r} - a demonstration reports nothing")
        if not url or fields.get("mt") != "2" or fields.get("lf") != "1" or not fields.get("em"):
            faults.append(f"{where}: on {host} the hand-off event carried {url!r} - the join link "
                          f"with the answers, for the page to read")
        if not finish:
            faults.append(f"{where}: on {host} the finish was gone 3.5s after sending - it stays")
        want = parse_qsl(url.split("?", 1)[-1], keep_blank_values=True) if url else []
        if sent != [list(p) for p in want]:
            faults.append(f"{where}: on {host} the finish listed {sent!r} - every value the join "
                          f"link carries, as sent: {want!r}")
    return faults


def messages_stub(members, platform_file):
    """signup_stub, and the message files: the library's own step lines, and
    `platform_file` served as affinity.json, standing in for a platform's."""
    base = signup_stub(members)

    def before(tab):
        base(tab)

        def lines(route):
            file = route.request.url.rsplit("/", 1)[-1]
            if file == "steps.json":
                body = (ROOT / "lib" / "messages" / "steps.json").read_text(encoding="utf-8")
            elif file == "affinity.json" and platform_file is not None:
                body = json.dumps(platform_file)
            else:
                route.fulfill(status=404, body="")
                return
            route.fulfill(status=200, content_type="application/json",
                          headers={"Access-Control-Allow-Origin": "*"}, body=body)
        tab.route(SIGNUP_MESSAGES + "**", lines)
    return before


def check_signup_messages(shell, name, tokens):
    """The encouraging line: one after each answer, from the library's lines,
    the page's own and its platform's, never the same twice in a visit. Off is
    off, and a platform file that says it is another platform's is never read,
    because one platform's lines are written for adults."""
    where = f"{name} signup messages"
    faults = []
    steps = json.loads((ROOT / "lib" / "messages" / "steps.json").read_text(encoding="utf-8"))["steps"]
    html = re.sub(r'\sdata-hub-signup-(platform|say-[a-z]+|messages[a-z-]*)="[^"]*"', "",
                  page_for(name, "signup", tokens, "hub.js", PHONE))
    face = 'input[name="{0}"][value="{1}"] + .' + name + '-opt-face'
    chip = '[data-hub-signup-part="intent"] .' + name + '-chip:nth-child({0}) label'
    platform = {"platform": "affinity", "interests": {
        "Sample one": ["Affinity line for sample one."], "Sample two": ["Affinity line for sample two."]}}

    def filled(lines, key, value):
        out = set()
        for line in lines:
            line = line.replace("{" + key + "}", value)
            out.add(line.replace("{" + key.capitalize() + "}", value[:1].upper() + value[1:]))
        return out

    def page(attrs):
        return html.replace('data-hub-module="signup"', f'data-hub-module="signup" '
                            f'data-hub-signup-messages-from="{SIGNUP_MESSAGES}" {attrs}', 1)

    def said(tab):
        tab.wait_for_timeout(300)
        box = tab.locator(f".{name}-cheer")
        return box.inner_text().strip() if box.count() and box.is_visible() else None

    def to_intent(tab):
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        tap(tab, face.format("lf", 1))
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        for field, value in (("dd", "14"), ("dm", "8"), ("dy", "1992")):
            tab.fill(f'input[name="{field}"]', value)
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        return tab.evaluate(SIGNUP_PARTS_JS) == ["intent"]

    # The library's lines, the page's own for one label, and the platform's.
    tab = shell.open(page('data-hub-signup-platform="affinity" '
                          'data-hub-signup-say-labels="Sample two: Page line for sample two."'),
                     f"{name}-signup-messages", width=PHONE, before=messages_stub(SIGNUP_MEMBERS, platform))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        first = said(tab)
        tab.wait_for_timeout(600)
        tap(tab, face.format("lf", 1))
        seeking = said(tab)
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        for field, value in (("dd", "14"), ("dm", "8"), ("dy", "1992")):
            tab.fill(f'input[name="{field}"]', value)
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        ticked = []
        for n in (1, 2, 3):
            tap(tab, chip.format(n))
            ticked.append(said(tab))
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        if tab.evaluate(SIGNUP_PARTS_JS) == ["enjoy"]:
            tap(tab, f".{name}-skip")
            tab.wait_for_timeout(500)
        last = said(tab)
    finally:
        tab.close()
    if first not in steps["iam"]:
        faults.append(f"{where}: after 'I am' the card said {first!r}, not one of the library's lines")
    if seeking not in filled(steps["seeking"], "who", "sample: men"):
        faults.append(f"{where}: after 'looking for' the card said {seeking!r}, not a line playing "
                      f"the answer back")
    if ticked[0] != "Affinity line for sample one.":
        faults.append(f"{where}: an interest the platform has a line for said {ticked[0]!r}")
    if ticked[1] not in ("Page line for sample two.", "Affinity line for sample two."):
        faults.append(f"{where}: an interest with the page's own line and the platform's said {ticked[1]!r}")
    if ticked[2] not in filled(steps["interest"], "interest", "Sample three"):
        faults.append(f"{where}: an interest with no line of its own said {ticked[2]!r}, not a general one")
    if last not in steps["last"]:
        faults.append(f"{where}: the last step said {last!r}, not one of the library's lines")

    # A file that says it is the other platform's is not read.
    wrong = dict(platform, platform="excite")
    tab = shell.open(page('data-hub-signup-platform="affinity"'), f"{name}-signup-messages-wrong",
                     width=PHONE, before=messages_stub(SIGNUP_MEMBERS, wrong))
    try:
        tab.wait_for_timeout(300)
        reached = to_intent(tab)
        tap(tab, chip.format(1))
        line = said(tab)
    finally:
        tab.close()
    if not reached or line not in filled(steps["interest"], "interest", "Sample one"):
        faults.append(f"{where}: an interest file saying it is another platform's was read ({line!r})")

    # The page's own lines only, and never the same one twice.
    mine = ["One of the page's lines.", "Another of the page's lines.", "A third of the page's lines."]
    tab = shell.open(page('data-hub-signup-say-mode="replace" data-hub-signup-say-iam="Hello from the page." '
                          f'data-hub-signup-say-interest="{";".join(mine)}"'),
                     f"{name}-signup-messages-own", width=PHONE, before=messages_stub(SIGNUP_MEMBERS, None))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        hello = said(tab)
        tab.wait_for_timeout(600)
        tap(tab, face.format("lf", 1))
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        for field, value in (("dd", "14"), ("dm", "8"), ("dy", "1992")):
            tab.fill(f'input[name="{field}"]', value)
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(500)
        again = []
        for _ in range(3):
            tap(tab, chip.format(1))
            again.append(said(tab))
            tap(tab, chip.format(1))
    finally:
        tab.close()
    if hello != "Hello from the page.":
        faults.append(f"{where}: say-mode=replace said {hello!r} after 'I am', not the page's own line")
    if sorted(again) != sorted(mine):
        faults.append(f"{where}: three ticks of one interest said {again!r} - each of the page's three "
                      f"lines once, none repeated")

    # A page in another language speaks only its own lines.
    tab = shell.open(page('lang="de" data-hub-signup-say-iam="Guter Anfang."'), f"{name}-signup-messages-de",
                     width=PHONE, before=messages_stub(SIGNUP_MEMBERS, platform))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        german = said(tab)
        tab.wait_for_timeout(600)
        tap(tab, face.format("lf", 1))
        unsaid = said(tab)
    finally:
        tab.close()
    if german != "Guter Anfang." or unsaid != german:
        faults.append(f"{where}: a German page said {german!r} then {unsaid!r} - only its own line, "
                      f"and nothing where it has none")

    # A town typed in full is settled without the list, and said all the same.
    placed = re.sub(r'\sdata-hub-signup-places(-from)?="[^"]*"', "", page(
        'data-hub-signup-say-mode="replace" data-hub-signup-say-location="{Place} it is."'))
    placed = placed.replace('data-hub-module="signup"', 'data-hub-module="signup" data-hub-signup-places='
                            f'"UK/England: Greater London" data-hub-signup-places-from="{SIGNUP_PLACES}"', 1)
    tab = shell.open(placed, f"{name}-signup-messages-place", width=PHONE,
                     before=messages_stub(SIGNUP_MEMBERS, platform))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        tab.wait_for_timeout(900)
        tap(tab, face.format("lf", 1))
        tap(tab, f".{name}-next")
        tab.wait_for_timeout(700)
        town = tab.locator('[data-hub-signup-part="location"] input[role="combobox"]')
        typed = None
        if town.count():
            town.focus()
            town.press_sequentially("Islington", delay=30)
            typed = said(tab)
    finally:
        tab.close()
    if typed != "Islington it is.":
        faults.append(f"{where}: a town typed in full said {typed!r}, not the page's line for it")

    # Back takes the line away: it answers the step just left, not the one
    # returned to. On a phone and on a wide screen, where two questions share
    # a step.
    for width, label in ((PHONE, "a phone"), (WIDTH, "a wide screen")):
        tab = shell.open(page(""), f"{name}-signup-messages-back-{width}", width=width,
                         before=messages_stub(SIGNUP_MEMBERS, platform))
        try:
            tab.wait_for_timeout(300)
            tap(tab, face.format("mt", 2))
            tab.wait_for_timeout(900)
            tap(tab, face.format("lf", 1))
            before_back = said(tab)
            if width == WIDTH:
                tap(tab, f".{name}-next")
                tab.wait_for_timeout(500)
            tap(tab, f".{name}-back")
            tab.wait_for_timeout(500)
            after_back = said(tab)
            returned = tab.evaluate(SIGNUP_PARTS_JS)
        finally:
            tab.close()
        if before_back is None:
            faults.append(f"{where}: on {label} 'looking for' said nothing, so Back could not be checked")
        elif after_back is not None:
            faults.append(f"{where}: on {label} Back to {returned!r} still showed {after_back!r} - "
                          f"the line answers the step left, not the one returned to")

    # Off is off, and the card still works.
    tab = shell.open(page('data-hub-signup-messages="off"'), f"{name}-signup-messages-off",
                     width=PHONE, before=messages_stub(SIGNUP_MEMBERS, platform))
    try:
        tab.wait_for_timeout(300)
        tap(tab, face.format("mt", 2))
        quiet = said(tab)
        tab.wait_for_timeout(600)
        moved = tab.evaluate(SIGNUP_PARTS_JS) == ["seeking"]
    finally:
        tab.close()
    if quiet is not None or not moved:
        faults.append(f"{where}: messages=off said {quiet!r}{'' if moved else ' and did not move on'}")
    return faults


# ------------------------------------------------------------ compatibility

"""THE PREVIOUS BUNDLE. lib/hub.js is served to every live page from the
floating URL, so a page built long ago meets whatever is newest. Every new
setting is opt-in, and --compat holds the bundle to that: a carousel or
marquee block that sets none of the settings added since the last published
bundle has to come out of this bundle exactly as it came out of that one -
the same controls, in the same place, with the same words, moving the rail
the same way. The blocks are each carousel pattern as released (the tag in
LATEST, read from git) and as it stands, both with every --hub-carousel-*,
--hub-marquee-* and matching data-hub-* setting taken out. The other way
round, today's markup, settings and all, has to fall back on the previous
bundle to the controls that bundle knows, with nothing thrown.

--compat --broken swaps one line of the bundle so a block with no settings
draws the new look anyway, and requires the comparison to fire."""

COMPAT_CONTROL = ('if (round) controls.classList.add("hub-carousel-controls--round");',
                  'controls.classList.add("hub-carousel-controls--round");')
SETTING_CSS = re.compile(r"--hub-(?:carousel|marquee)-[\w-]+\s*:[^;{}]*;?")
SETTING_ATTR = re.compile(r'\s+data-hub-(?:carousel-(?:controls|look|phone)|marquee-(?:look|fit))="[^"]*"')
# (label, pattern, rung class to swap in, or None; module list to swap in, or None)
COMPAT_BLOCKS = [
    ("gallery-scroll", "gallery-scroll", None, None),
    ("testimonial-carousel", "testimonial-carousel", None, None),
    ("member-grid rail", "member-grid", ("member-grid--grid", "member-grid--rail"), None),
    ("member-grid marquee", "member-grid", ("member-grid--grid", "member-grid--marquee"), "marquee"),
]

COMPAT_JS = """
() => Array.from(document.querySelectorAll('[data-hub-module]')).map(block => {
  const built = Array.from(block.querySelectorAll('.hub-carousel-controls, .hub-marquee-control'));
  const box = el => { const r = el.getBoundingClientRect();
    return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]; };
  return {
    module: block.getAttribute('data-hub-module'),
    used: block.getAttribute('data-hub-carousel-controls-used'),
    built: built.map(el => ({ html: el.outerHTML,
      at: Array.prototype.indexOf.call(el.parentNode.children, el),
      parent: el.parentNode === block ? 'block' : el.parentNode.className,
      box: box(el), shown: el.offsetParent !== null })),
  };
})
"""


def previous_bundle():
    """The newest published bundle older than the one in lib/, as (version, path)."""
    root = ROOT / "publish" / "hub-behaviours"
    now = tuple(int(n) for n in bundle_version().split("."))
    found = []
    for d in root.iterdir() if root.is_dir() else []:
        if re.fullmatch(r"\d+\.\d+\.\d+", d.name) and (d / "hub.js").is_file():
            v = tuple(int(n) for n in d.name.split("."))
            if v < now:
                found.append((v, d))
    if not found:
        return None, None
    v, d = max(found)
    return ".".join(map(str, v)), d / "hub.js"


def released(name):
    """(markup, css) of a pattern at the release LATEST names, or None."""
    import subprocess
    tag = (ROOT / "LATEST").read_text(encoding="utf-8").strip()
    got = []
    for f in ("pattern.html", "pattern.css", "preview-content.json"):
        r = subprocess.run(["git", "show", f"{tag}:patterns/{name}/{f}"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            return None
        got.append(r.stdout)
    return tag, got


def compat_page(html_text, css, sample, rung, module, tokens, bundle, strip):
    markup = re.sub(r"\s*<!--\n.*?\n-->", "", html_text, count=1, flags=re.S)
    markup = fill(markup, sample)
    repeat = sample.get("_repeat")
    if repeat:
        markup = repeat_block(markup, repeat["class"], int(repeat["count"]))
    if rung:
        markup = markup.replace(rung[0], rung[1], 1)
        if 'class="mem-card"' in markup:
            markup = repeat_block(markup, "mem-card", 12)
    if module:
        markup = re.sub(r'data-hub-module="[^"]*"',
                        lambda m: m.group(0).replace("reveal", module), markup, count=1)
    if strip:
        css = SETTING_CSS.sub("", css)
        markup = SETTING_ATTR.sub("", markup)
    return SHELL.format(title="compat", tokens=tokens, css=css, bundle=bundle,
                        before="", markup=markup,
                        after='<section class="behaviour-check-section">' + FILLER + "</section>")


def compat_snapshot(shell, html, stem, width, motion):
    errors = []

    def before(tab):
        tab.on("pageerror", lambda e: errors.append(str(e)))
    tab = shell.open(html, stem, width=width, reduced=not motion, before=before)
    try:
        tab.wait_for_timeout(250)
        snap = tab.evaluate(COMPAT_JS)
        moved = None
        if not motion and tab.locator(".hub-carousel-next").count():
            tab.evaluate("() => document.querySelector('.hub-carousel-next').click()")
            tab.wait_for_timeout(250)
            moved = tab.evaluate("""() => {
              const r = Array.from(document.querySelectorAll('input[type=radio]')).findIndex(i => i.checked);
              const s = Array.from(document.querySelectorAll('ul, ol')).find(l => /^(auto|scroll)$/.test(getComputedStyle(l).overflowX))
                || document.querySelector('[data-hub-module]');
              return [r, Math.round(s.scrollLeft)]; }""")
    finally:
        tab.close()
    if motion:
        # A moving rail is at a different place at every read, and the ends
        # it has reached with it: which control is disabled is the rail's
        # position, not the bundle's, so it is left out of the comparison.
        for block in snap:
            for b in block["built"]:
                b["html"] = re.sub(r' aria-disabled="(true|false)"', "", b["html"])
    return {"blocks": snap, "moved": moved, "errors": errors}


def placements_known(source):
    """The control placements a bundle builds, read from its own source:
    "under" is every bundle's fallback, and the rest are the ones it tests
    for by name."""
    named = {p for p in ("edges", "top")
             if re.search(rf'placement\s*[!=]==\s*"{p}"|\[[^\]]*"{p}"[^\]]*\]\.includes\(placement\)',
                          source)}
    return {"under"} | named


def check_compat(shell, tokens, broken):
    version, old = previous_bundle()
    if not old:
        return ["compat: no earlier bundle is published under publish/hub-behaviours - "
                "nothing to hold this one to"], 0
    shutil.copy(old, shell._dir / "hub-previous.js")
    known = placements_known(old.read_text(encoding="utf-8"))
    moving = "hub.js"
    if broken:
        source = (shell._dir / "hub.js").read_text(encoding="utf-8")
        for control in (COMPAT_CONTROL, MOTION_COMPAT_CONTROL, SIGNUP_COMPAT_CONTROL):
            if control[0] not in source:
                raise SystemExit(f"control: the compat substitution {control[0]!r} no "
                                 f"longer matches lib/hub.js")
        moving = "hub-still.js"
        (shell._dir / moving).write_text(source.replace(*MOTION_COMPAT_CONTROL, 1),
                                         encoding="utf-8", newline="\n")
        (shell._dir / "hub.js").write_text(source.replace(*COMPAT_CONTROL, 1)
                                           .replace(*SIGNUP_COMPAT_CONTROL, 1),
                                           encoding="utf-8", newline="\n")
    faults, count = [], 0
    for label, name, rung, module in COMPAT_BLOCKS:
        folder = PATTERNS / name
        forms = [("as it stands", (folder / "pattern.html").read_text(encoding="utf-8"),
                  (folder / "pattern.css").read_text(encoding="utf-8"),
                  json.loads((folder / "preview-content.json").read_text(encoding="utf-8")))]
        rel = released(name)
        if rel:
            tag, (h, c, j) = rel
            forms.insert(0, (f"as released in {tag}", h, c, json.loads(j)))
        else:
            faults.append(f"compat: {name} could not be read at the release LATEST names")
        for form, h, c, sample in forms:
            for width in (WIDTH, PHONE):
                for motion in ((False, True) if module else (False,)):
                    new = compat_page(h, c, sample, rung, module, tokens, "hub.js", True)
                    prev = compat_page(h, c, sample, rung, module, tokens, "hub-previous.js", True)
                    a = compat_snapshot(shell, new, "compat-new", width, motion)
                    b = compat_snapshot(shell, prev, "compat-prev", width, motion)
                    count += 1
                    where = f"compat: {label} {form}, no settings, {width}px"
                    if a["errors"]:
                        faults.append(f"{where}: the bundle threw {a['errors'][0]}")
                    if a["blocks"] != b["blocks"]:
                        faults.append(f"{where}: the controls differ from {version}'s - "
                                      f"{json.dumps(a['blocks'])[:300]} against "
                                      f"{json.dumps(b['blocks'])[:300]}")
                    if a["moved"] != b["moved"]:
                        faults.append(f"{where}: next moves the block to {a['moved']} where "
                                      f"{version} moved it to {b['moved']}")
        # Today's markup, settings and all, on the previous bundle.
        h = (folder / "pattern.html").read_text(encoding="utf-8")
        c = (folder / "pattern.css").read_text(encoding="utf-8")
        sample = json.loads((folder / "preview-content.json").read_text(encoding="utf-8"))
        for width in (WIDTH, PHONE):
            prev = compat_page(h, c, sample, rung, module, tokens, "hub-previous.js", False)
            got = compat_snapshot(shell, prev, "compat-fallback", width, bool(module))
            count += 1
            where = f"compat: {label} as it stands on {version}, {width}px"
            if got["errors"]:
                faults.append(f"{where}: the previous bundle threw {got['errors'][0]}")
            carousel = [b for b in got["blocks"] if "carousel" in (b["module"] or "").split()]
            for b in carousel:
                if b["used"] not in known:
                    faults.append(f"{where}: fell back to {b['used']!r}, not a placement "
                                  f"{version} knows")
                built = [x for x in b["built"] if 'class="hub-carousel-controls' in x["html"]]
                if not built:
                    faults.append(f"{where}: no controls were built")
    more, renders = check_motion_compat(shell, tokens, version, moving)
    card, walks = check_signup_compat(shell, tokens, version, old.read_text(encoding="utf-8"))
    return faults + more + card, count + renders + walks


# ------------------------------------------------ compatibility: motion

"""THE PAGES BUILT BEFORE THE SWITCH. Every page built from LIVE_REF or
earlier eases in, counts up or glides with no --hub-motion anywhere in its
styles, and keeps loading the newest bundle. So each block LIVE_REF shipped
that hooks reveal, counter or marquee, as it shipped it, has to move on this
bundle exactly as it moves on the last one published: the same items eased
in, the same figures counting and ending on the same text, the same glide,
and nothing at all under reduced motion.

--compat --broken also hands these pages a bundle that holds every block
still, and requires the comparison to fire."""

MOTION_HOOKS = {"reveal", "counter", "marquee"}
# A rung that moves by swapping its behaviour in rather than shipping it:
# (label, pattern, the class to swap, the module word to swap in).
MOTION_COMPAT_RUNGS = [
    ("member-grid marquee", "member-grid", ("member-grid--grid", "member-grid--marquee"), "marquee"),
]
MOTION_COMPAT_CONTROL = (CONTROL_SUBSTITUTIONS["still"][0], "const heldStill = (el) => true;")


def git_out(*args):
    got = subprocess.run(["git", *args], capture_output=True, cwd=ROOT)
    return got.stdout.decode("utf-8") if got.returncode == 0 else None


def shipped(name, ref=None):
    """pattern.html, pattern.css and the preview sample as `ref` (LIVE_REF
    by default) shipped them, or None for a pattern it did not have.
    Without the tag in the checkout the run stops: the pages built from it
    cannot be checked without it."""
    ref = ref or LIVE_REF
    if git_out("rev-parse", "--verify", "-q", f"{ref}^{{commit}}") is None:
        raise SystemExit(f"behaviours: {ref} is not in this checkout - run "
                         f"git fetch --tags so the pages built from it can be checked")
    out = []
    for part in ("pattern.html", "pattern.css", "preview-content.json"):
        got = git_out("show", f"{ref}:patterns/{name}/{part}")
        if got is None:
            return None
        out.append(got)
    return tuple(out)


def moving_at_live_ref():
    """(label, pattern, rung, module) for every block LIVE_REF shipped that
    eases in, counts up or glides."""
    listing = git_out("ls-tree", "--name-only", f"{LIVE_REF}:patterns") or ""
    blocks = []
    for name in sorted(n for n in listing.split() if n):
        files = shipped(name)
        if files is None:
            continue
        meta = lint.parse_header(files[0], PATTERNS / name / "pattern.html")
        hooks = {b.strip() for b in meta.get("behaviours", "").split(",")}
        if hooks & MOTION_HOOKS:
            blocks.append((name, name, None, None))
    have = {b[1] for b in blocks}
    blocks += [r for r in MOTION_COMPAT_RUNGS if r[1] in have]
    return blocks


def motion_snapshot(shell, html, stem, width, reduced, want_version):
    errors = []

    def before(tab):
        tab.on("pageerror", lambda e: errors.append(str(e)))
    tab = shell.open(html, stem, width=width, reduced=reduced, before=before)
    try:
        version = tab.evaluate(VERSION_JS)
        if version != want_version:
            return None, [f"the bundle did not run (version {version!r} on the page)"]
        tab.evaluate("() => document.querySelector('[data-hub-module]').scrollIntoView()")
        tab.wait_for_timeout(MOTION_LOOK_MS)
        look = tab.evaluate(MOTION_JS)
        settled = None
        if look["figures"]:
            tab.wait_for_timeout(COUNTER_SETTLE_MS)
            settled = tab.evaluate(MOTION_JS)["figures"]
    finally:
        tab.close()
    # A figure part-way through its count is wherever the clock put it, so
    # what is compared is that it was counting and where it ended.
    return {"revealed": look["revealed"], "pending": look["pending"],
            "marquee": look["marquee"],
            "counting": moved("counter", look) if look["figures"] else None,
            "ended": settled}, errors


def check_motion_compat(shell, tokens, version, bundle):
    """Each block LIVE_REF shipped that moves, on `bundle` and on the last
    published one: the two have to move it the same way."""
    faults, count = [], 0
    for label, name, rung, module in moving_at_live_ref():
        h, c, j = shipped(name)
        sample = json.loads(j)
        for width, reduced in ((WIDTH, False), (PHONE, False), (WIDTH, True)):
            new = with_figures(compat_page(h, c, sample, rung, module, tokens, bundle, False))
            prev = with_figures(compat_page(h, c, sample, rung, module, tokens,
                                            "hub-previous.js", False))
            a, a_err = motion_snapshot(shell, new, "motion-new", width, reduced, bundle_version())
            b, b_err = motion_snapshot(shell, prev, "motion-prev", width, reduced, version)
            count += 1
            where = (f"compat motion: {label} as {LIVE_REF} shipped it, {width}px"
                     + (", reduced motion" if reduced else ""))
            if a_err or b_err:
                faults.append(f"{where}: {(a_err or b_err)[0]}")
                continue
            if a != b:
                faults.append(f"{where}: moved as {a} where {version} moved it as {b}")
            elif not reduced and not any((a["revealed"], a["counting"], a["marquee"])):
                faults.append(f"{where}: nothing moved on either bundle - the check "
                              f"is measuring nothing")
    return faults, count


# ------------------------------------------ compatibility: the sign-up card

"""THE LIVE CARDS. Every live sign-up card loads the newest bundle from the
floating URL, so a card that sets none of the settings added since the last
published bundle has to step through on this bundle exactly as it stepped
through on that one: the same questions on each screen, the same words, the
same answers kept, the same line after an answer, the same members, and the
same hand-off. Each card - as LATEST released it, and as it stands with each
setting live cards carry - is answered screen by screen on a phone and a wide
screen, Back once and on again, and sent, with a snapshot after every move;
the two bundles' snapshots must match. Under reduced motion, so nothing is
caught mid-animation, and with one seeded Math.random on both pages, so the
line drawn after an answer is the same draw.

SIGNUP_ADDED names the attributes this bundle adds to every card by design,
which no stylesheet draws: they are left out of the comparison, and the check
proves no released signup-card stylesheet names them.

--compat --broken also moves the card's first-step mark by one step, and
requires the walk to fire."""

SIGNUP_ADDED = ("data-hub-signup-at", "data-hub-signup-answered")
SIGNUP_COMPAT_CONTROL = ('el.classList.toggle("hub-signup-first", at === 0);',
                         'el.classList.toggle("hub-signup-first", at <= 1);')
# The settings live cards carry, each walked apart; "" is a card with none.
# A setting the previous bundle does not know yet is skipped until it does.
SIGNUP_COMPAT_SETTINGS = [
    "",
    'data-hub-signup-dob="wheel"',
    'data-hub-signup-dob="wheel" data-hub-signup-dob-wide="boxes" data-hub-signup-dob-start="30"',
    'data-hub-signup-messages="off" data-hub-signup-reward="age"',
    'data-hub-signup-seeking="opposite" data-hub-signup-settle="off"',
    f'data-hub-signup-places="UK/England: Greater London" data-hub-signup-places-from="{SIGNUP_PLACES}"',
]
SIGNUP_COMPAT_QUERY = "?utm_source=s&cmp=abc&pn=incoming"
SEEDED_RANDOM = ("(() => { let s = 42; Math.random = () => "
                 "((s = (s * 16807) % 2147483647) - 1) / 2147483646; })();")
SIGNUP_SNAPSHOT_JS = """
(added) => {
  const card = document.querySelector('[data-hub-module~="signup"]');
  const copy = card.cloneNode(true);
  [copy, ...copy.querySelectorAll('*')].forEach((n) => added.forEach((a) => n.removeAttribute(a)));
  // The members row fills to its width on this bundle and held four on the
  // last: whether it shows is compared, and what it holds is checked apart.
  const strip = card.querySelector('.signup-card-members');
  copy.querySelectorAll('.signup-card-members').forEach((n) => n.replaceChildren());
  return {
    html: copy.outerHTML.replace(/hub-signup-places-[a-z0-9]{1,6}/g, 'hub-signup-places-x'),
    shown: Array.from(card.querySelectorAll('[data-hub-signup-part]'))
      .filter((p) => p.offsetParent !== null).map((p) => p.getAttribute('data-hub-signup-part')),
    text: card.innerText.replace(strip ? strip.innerText : '', ''),
    values: Array.from(card.querySelectorAll('input, select'))
      .map((i) => (i.type === 'checkbox' || i.type === 'radio') ? i.checked : i.value),
  };
}
"""


def where_apart(a, b):
    """The first place two snapshots part, with a little either side."""
    if isinstance(a, dict) and isinstance(b, dict):
        key = next((k for k in a if a.get(k) != b.get(k)), None)
        if key is None:
            return f"{sorted(set(b) - set(a))} only on the earlier bundle"
        a, b, label = a[key], b.get(key), f"{key}: "
    else:
        label = ""
    x = json.dumps(a, ensure_ascii=False)
    y = json.dumps(b, ensure_ascii=False)
    i = next((n for n, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
    return f"{label}...{x[max(0, i - 80):i + 120]}... against ...{y[max(0, i - 80):i + 120]}..."


def signup_compat_page(h, c, sample, tokens, bundle, attrs):
    """A card's markup and styles, filled with its sample, on `bundle`."""
    markup = fill(re.sub(r"\s*<!--\n.*?\n-->", "", h, count=1, flags=re.S), sample)
    markup = re.sub(r'(<form class="(?:signup-steps-card|signup-card-form)"[^>]*action=")[^"]*"',
                    lambda m: m.group(1) + SIGNUP_JOIN + '"', markup, count=1)
    return SHELL.format(title="compat signup", tokens=tokens, css=c, bundle=bundle, before="",
                        markup=with_settings(with_settings(markup, 'data-hub-signup-members-from="auto"'), attrs),
                        after='<section class="behaviour-check-section">' + FILLER + "</section>")


def signup_walk(shell, html, stem, width):
    """Step a card through as a visitor does: each screen's questions
    answered, Back once and on again on the second screen, then the
    hand-off; a snapshot after every move. (snapshots, errors thrown)."""
    errors, snaps, rows = [], [], []

    def before(tab):
        signup_stub(SIGNUP_MEMBERS)(tab)
        tab.add_init_script(SEEDED_RANDOM)
        tab.on("pageerror", lambda e: errors.append(str(e)))
    tab = shell.open(html, stem, width=width, reduced=True, before=before, query=SIGNUP_COMPAT_QUERY)

    def snap(label):
        tab.wait_for_timeout(600)
        got = tab.evaluate(SIGNUP_SNAPSHOT_JS, list(SIGNUP_ADDED))
        rows.append((label, tab.evaluate(FILL_JS, "signup-card")))
        snaps.append((label, got))
    try:
        snap("arrival")
        for n in range(1, 11):
            parts = tab.evaluate(SIGNUP_PARTS_JS)
            if not parts:
                break
            for part in parts:
                answer_part(tab, "signup-card", part)
                snap(f"screen {n}, {part} answered")
            if n == 2:
                tap(tab, ".signup-card-back")
                snap(f"screen {n}, back")
                tap(tab, ".signup-card-next")
                snap(f"screen {n}, on again")
            if "email" in parts:
                tap(tab, ".signup-card-submit")
                # Read at once: under reduced motion the card leaves for the
                # join link 200ms after the hand-off, and the page with it.
                tab.wait_for_timeout(100)
                snaps.append(("hand-off", tab.evaluate("() => window.__signupHandoff || ''")))
                break
            if tab.evaluate(SIGNUP_PARTS_JS) == parts:
                tap(tab, ".signup-card-next")
            snap(f"screen {n}, next")
    except Exception as e:
        # The page left mid-walk (a bundle that hands off early goes to the
        # join link); where it stopped is compared like any other snapshot.
        snaps.append(("stopped", type(e).__name__))
    finally:
        tab.close()
    return snaps, errors, rows


def check_signup_compat(shell, tokens, version, old_source):
    """The sign-up card with no setting newer than `version`, walked on this
    bundle and on that one; (faults, walks)."""
    faults, count = [], 0
    folder = PATTERNS / "signup-card"
    now_css = (folder / "pattern.css").read_text(encoding="utf-8")
    forms = [("as it stands", (folder / "pattern.html").read_text(encoding="utf-8"), now_css,
              json.loads((folder / "preview-content.json").read_text(encoding="utf-8")))]
    rel = released("signup-card")
    if rel:
        tag, (h, c, j) = rel
        forms.insert(0, (f"as released in {tag}", h, c, json.loads(j)))
    else:
        faults.append("compat signup: signup-card could not be read at the release LATEST names")
    for label, h, c, _ in forms:
        for added in SIGNUP_ADDED:
            if added in c:
                faults.append(f"compat signup: the signup-card stylesheet {label} names {added}, which "
                              f"every live card gains unasked")
    for label, h, c, sample in forms:
        for attrs in (SIGNUP_COMPAT_SETTINGS if label == "as it stands" else [""]):
            if any(f'"{n}"' not in old_source for n in re.findall(r"data-hub-signup-([\w-]+)=", attrs)):
                continue
            for width in (PHONE, WIDTH):
                # One file name for both pages: the pn handed off carries the
                # page's path, and it must be the same path on both bundles.
                a, a_err, a_rows = signup_walk(shell, signup_compat_page(h, c, sample, tokens, "hub.js", attrs),
                                               "compat-signup", width)
                b, _, _ = signup_walk(shell, signup_compat_page(h, c, sample, tokens, "hub-previous.js", attrs),
                                      "compat-signup", width)
                count += 1
                where = f"compat signup: {label}, {attrs or 'no settings'}, {width}px"
                if a_err:
                    faults.append(f"{where}: the bundle threw {a_err[0]}")
                if len(a) != len(b):
                    faults.append(f"{where}: {len(a)} moves on this bundle and {len(b)} on {version}")
                for (at_a, snap_a), (_, snap_b) in zip(a, b):
                    # The one hand-off difference meant: a bundle from before
                    # the card's mark sends the platform's pn unmarked.
                    if at_a == "hand-off" and "SIGNUP_ROUTE" not in old_source:
                        snap_a = snap_a.replace("pn=ai~canvas-studio-sc~", "pn=ai~canvas-studio~")
                    # And the progress bar's spoken name, which a bundle from
                    # before the word existed draws without.
                    if '"progress":' not in old_source and isinstance(snap_a, dict):
                        snap_a = {**snap_a, "html": snap_a["html"].replace(
                            ' aria-label="Sign-up progress"', "")}
                    if snap_a != snap_b:
                        faults.append(f"{where}: at '{at_a}' the card differs from {version}'s - "
                                      + where_apart(snap_a, snap_b))
                        break
                # Every card's members fill their row on this bundle.
                for at_a, row in a_rows:
                    if row and fill_fault(row):
                        faults.append(f"{where}: at '{at_a}' {fill_fault(row)} - every card's members "
                                      f"fill their row")
                        break
    return faults, count


CHECKS = {"counter": check_counter, "scrollspy": check_scrollspy, "carousel": check_carousel,
          "currency": check_currency,
          "signup": check_signup, "reveal": check_reveal}


def main():
    ap = argparse.ArgumentParser(description="Run the section behaviours for real "
                                             "and hold each to its registry row.")
    ap.add_argument("names", nargs="*", help="patterns to check (default: every "
                                             "pattern declaring one of the behaviours)")
    ap.add_argument("--tokens", default="brand")
    ap.add_argument("--broken", action="store_true",
                    help="the positive control: a copy of the bundle with one line "
                         "of each behaviour turned wrong; every check must fire")
    ap.add_argument("--compat", action="store_true",
                    help="hold the bundle to the last one published: a block with no "
                         "new setting builds the same controls, and today's markup "
                         "falls back on the old bundle")
    ap.add_argument("--out", help="write the rendered pages here")
    ap.add_argument("--require-browser", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    found = discover()
    names = args.names or sorted(found)
    for name in names:
        if name not in found:
            print(f"{name!r} declares none of {', '.join(BEHAVIOURS)}")
            return 2
    why = browser_unavailable()
    if why:
        if args.require_browser:
            print(f"FAIL behaviours: no browser, and --require-browser was asked for - {why}")
            return 1
        print(f"SKIPPED behaviours: {why}. A skip is not a pass.")
        return 0
    tokens = (PREVIEW / f"tokens-{args.tokens}.css").read_text(encoding="utf-8")
    if args.compat:
        with Shell(False) as shell:
            faults, count = check_compat(shell, tokens, args.broken)
        for line in faults:
            print(f"  FAIL  {line}")
        version = previous_bundle()[0]
        if args.broken:
            look = [f for f in faults if not f.startswith(("compat motion:", "compat signup:"))]
            still = [f for f in faults if f.startswith("compat motion:")]
            card = [f for f in faults if f.startswith("compat signup:")]
            if look and still and card:
                print(f"  control: {len(look)} fault(s) caught with the new look forced on "
                      f"a block that asked for none, {len(still)} with every block "
                      f"{LIVE_REF} shipped held still, and {len(card)} with the sign-up card's "
                      f"first-step mark moved. The gate fires.")
                return 0
            print("  CONTROL FAILED: " + ("the new look was forced on" if not look
                                         else f"every block {LIVE_REF} shipped was held still" if not still
                                         else "the sign-up card's first-step mark was moved")
                  + " and nothing fired.")
            return 1
        if faults:
            return 1
        print(f"  clean: {count} render(s) - with no new setting the bundle builds what "
              f"{version} built, today's markup falls back on {version}, every "
              f"block {LIVE_REF} shipped moves as {version} moved it, and the sign-up card "
              f"steps through as it did on {version}")
        return 0
    print(f"behaviours: {len(names)} pattern(s) on the {args.tokens} tokens, bundle "
          f"{bundle_version()}" + ("  [control: one line of each turned wrong]" if args.broken else ""))
    print()
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        for name in names:
            for behaviour in sorted(found[name]):
                (out / f"{name}--{behaviour}.html").write_text(
                    page_for(name, behaviour, tokens, "hub.js", WIDTH),
                    encoding="utf-8", newline="\n")

    fired = {b: 0 for b in BEHAVIOURS}
    faults = []
    still = []
    with Shell(args.broken) as shell:
        for name in names:
            for behaviour in sorted(found[name]):
                got = CHECKS[behaviour](shell, name, tokens)
                fired[behaviour] += len(got)
                faults.extend(got)
                print(f"  {name} {behaviour}: {'FAIL ' + str(len(got)) if got else 'ok'}")
        if not args.names:
            still = check_still_means_still(shell, tokens)
            faults.extend(still)
            print(f"  still means still: {'FAIL ' + str(len(still)) if still else 'ok'}")
    print()
    for line in faults:
        print(f"  FAIL  {line}")

    exercised = {b for n in names for b in found[n]}
    if args.broken:
        silent = [b for b in BEHAVIOURS if b in exercised and not fired[b]]
        if silent:
            print(f"  CONTROL FAILED: {', '.join(silent)} passed with a line turned "
                  f"wrong. This gate cannot see the thing it exists for.")
            return 1
        held = [b for b in STILL_BLOCKS
                if not args.names and not any(f.startswith(f"still {b}:") for f in still)]
        if held:
            print(f"  CONTROL FAILED: with the still switch turned off, "
                  f"{', '.join(held)} still held still. This gate cannot see "
                  f"the thing it exists for.")
            return 1
        print(f"  control: {len(faults)} fault(s) caught across "
              f"{', '.join(sorted(exercised))}. The gate fires.")
        return 0
    if not faults:
        print(f"  clean: {', '.join(sorted(exercised))} do what the registry says, "
              f"on {len(names)} pattern(s)")
    if args.out:
        print(f"\n  pages written to {args.out}")
    return 1 if faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
