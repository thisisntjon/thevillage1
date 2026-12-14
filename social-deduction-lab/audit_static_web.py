"""Static CSP, ROUTES.md gate, blind-ballot.v1 contract, and privacy auditor for Wave 2 Pillar 3.

Usage:
    python -B social-deduction-lab/audit_static_web.py
    python -B social-deduction-lab/audit_static_web.py --json
"""

import argparse
import gzip
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
LAST_FERRY = REPO_ROOT / "last-ferry"
STATIC_DIR = LAST_FERRY / "static-data"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from export_static_site_bundle import SCHEMA_VERSION, generate_bundle_files

SHIPPED_HTML = ["index.html", "fantasy.html", "emotions-100.html"]
SHIPPED_CSS = [
    "styles.css", "quay-stage.css", "trials.css",
    "fantasy.css", "blind-ballot-widget.css", "evidence-strip.css",
    "lanternhold-visuals.css", "emotions-100.css",
]
SHIPPED_JS = [
    "engine.js", "variants.js", "quay-stage.js", "app.js", "trials.js",
    "ferry-loader.js", "fantasy-stage.js", "blind-ballot-widget.js",
    "evidence-strip.js", "lanternhold-visuals.js", "emotions-100.js",
]
SHIPPED_SVG = ["harbor-hero.svg", "lanternhold-hero.svg"]

HTML_CSS_HARD_BUDGET = 80_000
HTML_CSS_TARGET_BUDGET = 72_000
INITIAL_JS_GZ_BUDGET = 8_600

ISO_TIME_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
CLOCK_TIME_RE = re.compile(r"\b(?:[01]\d|2[0-3]):[0-5]\d\b")
DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ABS_PATH_RE = re.compile(r"(?:[A-Za-z]:\\|file:///|/Users/|/home/)")
EXTERNAL_URL_RE = re.compile(r"https?://", re.IGNORECASE)
LOOPBACK_RE = re.compile(r"\b(?:127\.0\.0\.1|localhost)\b", re.IGNORECASE)
INLINE_STYLE_MUTATION_RE = re.compile(r"\.style(?:\.|\[)|setAttribute\(\s*['\"]style['\"]")
UNSAFE_DOM_RE = re.compile(r"\b(?:eval\s*\(|new\s+Function\s*\(|innerHTML\b|outerHTML\b|document\.write\s*\()")
ARROW_RE = re.compile(r"[→↗←↑↓]")


class _CspHtmlInspector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inline_scripts = 0
        self.inline_styles = 0
        self.inline_attrs = []
        self.anchor_arrows = []
        self.body_runtime = None
        self._in_script = False
        self._script_has_src = False
        self._script_body = []
        self._in_anchor = False
        self._anchor_text = []

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        low = tag.lower()
        if low == "body":
            self.body_runtime = attr_map.get("data-runtime")
        if low == "style":
            self.inline_styles += 1
        if low == "script":
            self._in_script = True
            self._script_has_src = "src" in attr_map
            self._script_body = []
        if low == "a":
            self._in_anchor = True
            self._anchor_text = []
        for name, _ in attrs:
            n = name.lower()
            if n == "style" or n.startswith("on"):
                self.inline_attrs.append((low, n))

    def handle_data(self, data):
        if self._in_script:
            self._script_body.append(data)
        if self._in_anchor:
            self._anchor_text.append(data)

    def handle_endtag(self, tag):
        low = tag.lower()
        if low == "script" and self._in_script:
            if not self._script_has_src or "".join(self._script_body).strip():
                self.inline_scripts += 1
            self._in_script = False
            self._script_has_src = False
            self._script_body = []
        if low == "a" and self._in_anchor:
            joined = "".join(self._anchor_text)
            if ARROW_RE.search(joined):
                self.anchor_arrows.append(joined.strip())
            self._in_anchor = False
            self._anchor_text = []


def _gzip_len(path: Path) -> int:
    return len(gzip.compress(path.read_bytes(), compresslevel=9))


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_audit():
    errors = []
    inline_scripts = 0
    inline_styles = 0
    inline_attrs = 0
    loopback_refs = 0
    external_refs = 0
    style_mutations = 0
    uppercase_css = 0
    anchor_arrows = 0
    em_dashes = 0

    for name in SHIPPED_HTML:
        path = LAST_FERRY / name
        text = path.read_text(encoding="utf-8")
        inspector = _CspHtmlInspector()
        inspector.feed(text)
        inline_scripts += inspector.inline_scripts
        inline_styles += inspector.inline_styles
        inline_attrs += len(inspector.inline_attrs)
        anchor_arrows += len(inspector.anchor_arrows)
        if inspector.inline_scripts:
            errors.append(f"{name}: found {inspector.inline_scripts} inline <script> block(s)")
        if inspector.inline_styles:
            errors.append(f"{name}: found {inspector.inline_styles} inline <style> block(s)")
        if inspector.inline_attrs:
            errors.append(f"{name}: found inline event/style attrs {inspector.inline_attrs}")
        if inspector.anchor_arrows:
            errors.append(f"{name}: decorative arrows inside <a> tags: {inspector.anchor_arrows}")
        if inspector.body_runtime != "static":
            errors.append(f"{name}: <body data-runtime> must be 'static', got {inspector.body_runtime!r}")
        if "\u2014" in text:
            em_dashes += 1
            errors.append(f"{name}: contains em dash (ROUTES.md copy rule)")
        if LOOPBACK_RE.search(text):
            loopback_refs += 1
            errors.append(f"{name}: contains loopback host reference")
        if EXTERNAL_URL_RE.search(text):
            external_refs += 1
            errors.append(f"{name}: contains external http(s) URL")

    for name in SHIPPED_CSS:
        text = (LAST_FERRY / name).read_text(encoding="utf-8")
        if EXTERNAL_URL_RE.search(text) or "@import" in text:
            external_refs += 1
            errors.append(f"{name}: contains external URL or @import")
        if ".webp" in text.lower():
            errors.append(f"{name}: references legacy LICENSE UNKNOWN .webp raster")
        if re.search(r"text-transform\s*:\s*uppercase", text, re.IGNORECASE):
            uppercase_css += 1
            errors.append(f"{name}: contains text-transform: uppercase (ROUTES.md style rule)")

    for name in SHIPPED_SVG:
        text = (LAST_FERRY / name).read_text(encoding="utf-8")
        if re.search(r"<script|<style|\bstyle=|\bon[a-z]+=", text, re.IGNORECASE):
            errors.append(f"{name}: SVG contains script, style, or inline handler")
        if EXTERNAL_URL_RE.search(text):
            cleaned = text.replace("http://www.w3.org/2000/svg", "")
            if EXTERNAL_URL_RE.search(cleaned):
                external_refs += 1
                errors.append(f"{name}: SVG contains external URL")

    for name in SHIPPED_JS:
        text = (LAST_FERRY / name).read_text(encoding="utf-8")
        if INLINE_STYLE_MUTATION_RE.search(text):
            style_mutations += 1
            errors.append(f"{name}: mutates element.style directly (violates strict style-src-attr CSP)")
        if UNSAFE_DOM_RE.search(text):
            errors.append(f"{name}: contains unsafe DOM/eval API")
        if LOOPBACK_RE.search(text):
            loopback_refs += 1
            errors.append(f"{name}: contains loopback host reference")
        if EXTERNAL_URL_RE.search(text):
            cleaned = text.replace("http://www.w3.org/2000/svg", "")
            if EXTERNAL_URL_RE.search(cleaned):
                external_refs += 1
                errors.append(f"{name}: contains external http(s) URL")
        if "/api/" in text and 'document.body?.dataset.runtime === "local"' not in text and 'runtimeMode === "local"' not in text:
            errors.append(f"{name}: references /api/ without localApiEnabled runtime guard")
        if "\u2014" in text:
            em_dashes += 1
            errors.append(f"{name}: contains em dash (ROUTES.md copy rule)")
        if name == "trials.js" and ARROW_RE.search(text):
            anchor_arrows += 1
            errors.append(f"{name}: decorative arrow inside dynamically created <a>")
        for _ in re.finditer(r"toISOString\(\)(?!\.slice\(0,\s*10\))", text):
            errors.append(f"{name}: uses full toISOString() timestamp instead of date-only slice(0, 10)")

    # Verify byte-exact static bundle reproducibility and inspect every JSON file.
    expected_bundle = generate_bundle_files()
    clock_free_files = {
        "manifest.json", "study_summary.json", "book-studio-sample.json",
        "lanternhold-curve.json", "blind-ballot-schema.json",
        "silver-map-blind-ballot.json", "fresh-vs-rehearsed-blind-ballot.json",
        "astro-pack-manifest.json", "datapackage.json", "SHA256SUMS.txt",
    }
    for target, expected_bytes in sorted(expected_bundle.items()):
        rel = target.relative_to(REPO_ROOT).as_posix()
        if not target.is_file():
            errors.append(f"{rel}: missing generated fixture")
            continue
        actual_bytes = target.read_bytes()
        if actual_bytes != expected_bytes:
            errors.append(f"{rel}: out of sync with export_static_site_bundle.py")
        text = actual_bytes.decode("utf-8")
        if ISO_TIME_RE.search(text):
            errors.append(f"{rel}: contains wall-clock ISO timestamp instead of date-only YYYY-MM-DD")
        if target.name in clock_free_files and CLOCK_TIME_RE.search(text):
            errors.append(f"{rel}: contains HH:MM clock time (ROUTES.md date-only rule)")
        if target.name in clock_free_files and "\u2014" in text:
            em_dashes += 1
            errors.append(f"{rel}: contains em dash (ROUTES.md / blind-ballot.v1 rule)")
        if ABS_PATH_RE.search(text):
            errors.append(f"{rel}: contains absolute local machine path")
        if "book-projects" in text.lower():
            errors.append(f"{rel}: mentions private book-projects path")

    # Verify manifest digests and date-only stamp.
    manifest = json.loads((STATIC_DIR / "manifest.json").read_text(encoding="utf-8"))
    if not DATE_ONLY_RE.match(manifest.get("date", "")):
        errors.append("manifest.json: date must be YYYY-MM-DD")
    for entry in manifest.get("productions", []):
        p = STATIC_DIR / entry["path"]
        if not p.is_file() or _sha256_file(p) != entry["sha256"]:
            errors.append(f"manifest.json: sha256 mismatch for {entry['path']}")
    for name, meta in manifest.get("artifacts", {}).items():
        p = STATIC_DIR / meta["path"]
        if not p.is_file() or _sha256_file(p) != meta["sha256"]:
            errors.append(f"manifest.json: sha256 mismatch for {name}")

    # Verify ssr-verify v1.1.1 bundle parity (datapackage.json + SHA256SUMS.txt).
    dp_path = STATIC_DIR / "datapackage.json"
    sums_path = STATIC_DIR / "SHA256SUMS.txt"
    if not dp_path.is_file() or not sums_path.is_file():
        errors.append("ssr-verify bundle missing datapackage.json or SHA256SUMS.txt")
    else:
        dp = json.loads(dp_path.read_text(encoding="utf-8"))
        if not DATE_ONLY_RE.match(str(dp.get("created", ""))):
            errors.append("datapackage.json: created must be YYYY-MM-DD")
        for res in dp.get("resources", []):
            rp = STATIC_DIR / res["path"]
            if not rp.is_file():
                errors.append(f"datapackage.json: missing resource {res['path']}")
                continue
            if rp.stat().st_size != int(res["bytes"]):
                errors.append(f"datapackage.json: size mismatch for {res['path']}")
            if f"sha256:{_sha256_file(rp)}" != str(res.get("hash", "")):
                errors.append(f"datapackage.json: sha256 mismatch for {res['path']}")
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            expected_hex, rel_name = line.split(None, 1)
            sp = STATIC_DIR / rel_name.strip()
            if not sp.is_file() or _sha256_file(sp) != expected_hex.lower():
                errors.append(f"SHA256SUMS.txt: mismatch for {rel_name.strip()}")

    # Validate exact blind-ballot.v1 contract for both ballots.
    for ballot_name, expected_choices in (("silver-map-blind-ballot.json", 4), ("fresh-vs-rehearsed-blind-ballot.json", 2)):
        ballot = json.loads((STATIC_DIR / ballot_name).read_text(encoding="utf-8"))
        for field in ("schema_version", "project_id", "ballot_id", "date", "prompt_question", "context_summary", "choices"):
            if field not in ballot:
                errors.append(f"{ballot_name}: missing required blind-ballot.v1 field {field}")
        if ballot.get("schema_version") != SCHEMA_VERSION:
            errors.append(f"{ballot_name}: schema_version must be {SCHEMA_VERSION!r}")
        if ballot.get("project_id") != "lanternhold":
            errors.append(f"{ballot_name}: project_id must be 'lanternhold'")
        if not DATE_ONLY_RE.match(ballot.get("date", "")):
            errors.append(f"{ballot_name}: date must be YYYY-MM-DD")
        choices = ballot.get("choices", [])
        if len(choices) != expected_choices:
            errors.append(f"{ballot_name}: expected {expected_choices} choices, got {len(choices)}")
        for idx, choice in enumerate(choices):
            expected_label = f"Option {chr(65 + idx)}"
            if choice.get("blind_label") != expected_label:
                errors.append(f"{ballot_name}: choice[{idx}].blind_label must be {expected_label!r}")
            if not choice.get("headline"):
                errors.append(f"{ballot_name}: choice[{idx}] missing headline")
            transcript = choice.get("transcript", [])
            if not transcript:
                errors.append(f"{ballot_name}: choice[{idx}] empty transcript")
            for beat in transcript:
                for bf in ("speaker", "line", "citation_id"):
                    if not isinstance(beat.get(bf), str) or not beat[bf]:
                        errors.append(f"{ballot_name}: choice[{idx}] transcript beat missing {bf}")
            reveal = choice.get("reveal", {})
            for rf in ("arm_name", "sha256", "causal_summary", "metrics"):
                if rf not in reveal:
                    errors.append(f"{ballot_name}: choice[{idx}].reveal missing {rf}")
            if not SHA256_RE.match(str(reveal.get("sha256", ""))):
                errors.append(f"{ballot_name}: choice[{idx}].reveal.sha256 must be 64 lowercase hex chars")

    # Validate study_summary.json preserves negative findings + positive ablations.
    summary = json.loads((STATIC_DIR / "study_summary.json").read_text(encoding="utf-8"))
    neg = summary.get("negative_findings", {})
    pos = summary.get("positive_ablations", {})
    if neg.get("unique_line_ceiling", {}).get("unique_spoken_lines") != 101:
        errors.append("study_summary.json: missing 101 unique_spoken_lines negative finding")
    if neg.get("leaf_v1_null_result", {}).get("total_dialogue_answer_or_ending_changes") != 0:
        errors.append("study_summary.json: leaf_v1_null_result must report 0 changes")
    if neg.get("leaf_v1_null_result", {}).get("matched_pairs") != 64:
        errors.append("study_summary.json: leaf_v1_null_result must cover 64 matched pairs")
    if neg.get("held_out_ferry_collapse", {}).get("rehearsed_endings") != {"keep": 32}:
        errors.append("study_summary.json: missing 32/32 held_out_ferry_collapse")
    if pos.get("night_ledger_memory_ablation", {}).get("actor_memory_ablation_changes") != 134:
        errors.append("study_summary.json: missing 134 actor memory ablation count")
    if pos.get("night_ledger_memory_ablation", {}).get("peer_memory_ablation_changes") != 0:
        errors.append("study_summary.json: missing 0 peer memory ablation control")

    # Validate Book Studio public sample uses ONLY the fictional tracked example.
    bs = json.loads((STATIC_DIR / "book-studio-sample.json").read_text(encoding="utf-8"))
    if bs.get("title") != "The Room on Track Two":
        errors.append("book-studio-sample.json: unexpected title (must be fictional sample only)")
    if bs.get("source_file") != "social-deduction-lab/examples/book-studio/book.json":
        errors.append("book-studio-sample.json: unexpected source_file")

    # Hard privacy hold: ensure git tracks zero files inside book-projects/.
    tracked_private = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "book-projects"],
        capture_output=True, text=True, check=False,
    )
    private_tracked_files = [line for line in tracked_private.stdout.splitlines() if line.strip()]
    if private_tracked_files:
        errors.append(f"HARD PRIVACY VIOLATION: tracked files under book-projects/: {private_tracked_files}")

    # Guard tracked docs and bundle exporter against accidental local machine paths.
    tracked_local_path_hits = []
    for rel_path in (
        "README.md",
        "PORTFOLIO.md",
        "THIRD_PARTY_NOTICES.md",
        "ASTRO-INTEGRATION-PACK.md",
        "social-deduction-lab/CROSS-ENGINE-DM-COLLAPSE.md",
        "social-deduction-lab/export_static_site_bundle.py",
    ):
        p = REPO_ROOT / rel_path
        if p.is_file() and ABS_PATH_RE.search(p.read_text(encoding="utf-8")):
            tracked_local_path_hits.append(rel_path)
            errors.append(f"{rel_path}: contains absolute local machine path")

    # Root LICENSE and legacy LICENSE UNKNOWN .webp removal audit.
    license_path = REPO_ROOT / "LICENSE"
    license_ok = False
    if not license_path.is_file():
        errors.append("LICENSE: missing root LICENSE file")
    else:
        lic_text = license_path.read_text(encoding="utf-8")
        if "MIT License" in lic_text and "Permission is hereby granted, free of charge" in lic_text:
            license_ok = True
        else:
            errors.append("LICENSE: root LICENSE must contain standard SPDX MIT text")
    leftover_webps = sorted(
        p.relative_to(REPO_ROOT).as_posix()
        for p in REPO_ROOT.rglob("*.webp")
        if "book-projects" not in p.parts and ".git" not in p.parts
    )
    if leftover_webps:
        errors.append(f"Legacy LICENSE UNKNOWN .webp files still present: {leftover_webps}")

    # Budget measurements per ROUTES.md Section 3.
    ferry_html_css_raw = sum((LAST_FERRY / f).stat().st_size for f in ("index.html", "styles.css", "quay-stage.css", "trials.css"))
    fantasy_html_css_raw = sum((LAST_FERRY / f).stat().st_size for f in ("fantasy.html", "fantasy.css", "blind-ballot-widget.css", "evidence-strip.css", "lanternhold-visuals.css"))
    emotions_html_css_raw = sum((LAST_FERRY / f).stat().st_size for f in ("emotions-100.html", "emotions-100.css"))
    loader_js_gz = _gzip_len(LAST_FERRY / "ferry-loader.js")
    ferry_lazy_js_gz = sum(_gzip_len(LAST_FERRY / f) for f in ("engine.js", "variants.js", "quay-stage.js", "app.js", "trials.js"))
    fantasy_js_gz = _gzip_len(LAST_FERRY / "fantasy-stage.js")
    ballot_widget_js_gz = _gzip_len(LAST_FERRY / "blind-ballot-widget.js")
    evidence_strip_js_gz = _gzip_len(LAST_FERRY / "evidence-strip.js")
    lanternhold_visuals_js_gz = _gzip_len(LAST_FERRY / "lanternhold-visuals.js")
    emotions_js_gz = _gzip_len(LAST_FERRY / "emotions-100.js")

    for label, raw in (
        ("ferry html+css", ferry_html_css_raw),
        ("fantasy html+css", fantasy_html_css_raw),
        ("emotions-100 html+css", emotions_html_css_raw),
    ):
        if raw > HTML_CSS_HARD_BUDGET or raw > HTML_CSS_TARGET_BUDGET:
            errors.append(f"{label} exceeds 72,000 B headroom budget ({raw} B)")
    if loader_js_gz > INITIAL_JS_GZ_BUDGET:
        errors.append(f"ferry-loader.js exceeds 8,600 B gz initial budget ({loader_js_gz} B)")

    return {
        "ok": not errors,
        "errors": errors,
        "csp": {
            "inline_scripts": inline_scripts,
            "inline_styles": inline_styles,
            "inline_attrs": inline_attrs,
            "style_mutations": style_mutations,
            "loopback_refs_in_static": loopback_refs,
            "external_urls": external_refs,
        },
        "routes_style_gates": {
            "uppercase_css_rules": uppercase_css,
            "anchor_arrows": anchor_arrows,
            "em_dashes": em_dashes,
        },
        "privacy": {
            "tracked_book_projects_files": len(private_tracked_files),
            "tracked_local_paths": len(tracked_local_path_hits),
            "book_studio_public_sample": bs.get("title"),
        },
        "license_and_art": {
            "root_mit_license": license_ok,
            "legacy_webp_count": len(leftover_webps),
        },
        "budgets": {
            "ferry_html_css_raw_bytes": ferry_html_css_raw,
            "fantasy_html_css_raw_bytes": fantasy_html_css_raw,
            "emotions_html_css_raw_bytes": emotions_html_css_raw,
            "ferry_loader_js_gzip_bytes": loader_js_gz,
            "ferry_lazy_js_gzip_bytes": ferry_lazy_js_gz,
            "fantasy_js_gzip_bytes": fantasy_js_gz,
            "ballot_widget_js_gzip_bytes": ballot_widget_js_gz,
            "evidence_strip_js_gzip_bytes": evidence_strip_js_gz,
            "lanternhold_visuals_js_gzip_bytes": lanternhold_visuals_js_gz,
            "emotions_js_gzip_bytes": emotions_js_gz,
            "harbor_hero_svg_bytes": (LAST_FERRY / "harbor-hero.svg").stat().st_size,
            "lanternhold_hero_svg_bytes": (LAST_FERRY / "lanternhold-hero.svg").stat().st_size,
        },
        "fixtures_verified": len(expected_bundle),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print structured JSON report.")
    args = parser.parse_args(argv)
    report = run_audit()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status = "PASS" if report["ok"] else "FAIL"
        print(
            f"STATIC_WEB_AUDIT {status} | fixtures={report['fixtures_verified']} "
            f"inline_scripts={report['csp']['inline_scripts']} inline_styles={report['csp']['inline_styles']} "
            f"style_mutations={report['csp']['style_mutations']} loopback={report['csp']['loopback_refs_in_static']} "
            f"uppercase={report['routes_style_gates']['uppercase_css_rules']} "
            f"anchor_arrows={report['routes_style_gates']['anchor_arrows']} "
            f"em_dashes={report['routes_style_gates']['em_dashes']} "
            f"tracked_private={report['privacy']['tracked_book_projects_files']}"
        )
        for err in report["errors"]:
            print(f"  ERROR: {err}", file=sys.stderr)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
