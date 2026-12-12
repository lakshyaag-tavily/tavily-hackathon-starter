"""Chicago building permit guide: plain-language goal in, cited step-by-step checklist out.

    uv run permit_guide/guide.py "build a rear porch on my two-flat"
    uv run permit_guide/guide.py --pro "add a dormer to my bungalow"
"""
import argparse
import json
import re
import sys
import threading
import time
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from tavily import TavilyClient

load_dotenv()

STR = {"type": "string"}
SCHEMA = {
    "properties": {
        "summary": {"type": "string", "description": "2-3 plain-language sentences: what the person needs to do overall."},
        "pathway": {"type": "string", "description": "If the city has several application tracks (e.g. Express, Standard Plan Review, Self-Cert for building permits), which one fits and why. Empty if not applicable."},
        "steps": {
            "type": "array",
            "description": "Every permit, license, registration or inspection required, in the order to do them.",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Official permit or license name."},
                    "agency": {"type": "string", "description": "Chicago department or agency that issues it (e.g. Buildings, Zoning, CDOT, BACP)."},
                    "why": {"type": "string", "description": "One sentence on why this applies to the goal."},
                    "documents": {"type": "array", "items": STR, "description": "Specific forms, documents, licenses or info the applicant must have ready for this step (e.g. 'Form 400', 'certificate of insurance')."},
                    "fee": {"type": "string", "description": "Fee as stated by the city, or 'not found'."},
                    "timeline": {"type": "string", "description": "Typical processing time, or 'not found'."},
                    "apply_url": {"type": "string", "description": "Official chicago.gov or illinois.gov page to apply or learn more."},
                },
                "required": ["name", "agency", "why", "apply_url"],
            },
        },
        "watch_out_for": {"type": "array", "items": STR, "description": "Common mistakes, zoning limits, or things that can delay approval."},
        "architect_needed": {"type": "string", "enum": ["yes", "maybe", "no"], "description": "Does this project need a licensed Illinois architect (or structural engineer) to prepare and seal drawings for the permit? 'maybe' if it depends on size, use or occupancy."},
        "architect_note": {"type": "string", "description": "1-2 plain sentences on when an architect is required for THIS kind of work in Chicago (e.g. drawings must be sealed, exemptions for small single-family work), citing the rule as the City states it. Say so if the City pages do not state it."},
        "who_to_call": {"type": "string", "description": "Best city office or phone number for questions, e.g. 311 or BACP."},
    },
    "required": ["summary", "steps", "who_to_call", "architect_needed", "architect_note"],
}

DOB = "https://www.chicago.gov/city/en/depts/bldgs/provdrs/permits/svcs/"
GUIDE = "https://www.chicago.gov/city/en/sites/guide-to-building-permits/home/"
# Known official pages per topic, fetched directly so answers don't depend on what search happens to surface.
TOPICS = [
    (r"porch|deck|balcony|fire escape", [GUIDE + "instructions/EPP/PORCH.html"]),
    (r"porch|deck|build|construct|addition|renovat|remodel|roof|garage|solar|demoli|permit|window|plumb|electric|hvac",
     [DOB + "express-permits.html", DOB + "SPR-permits.html", DOB + "self-cert-permits.html", DOB + "permit_fee_calculator.html",
      GUIDE + "forms.html", GUIDE + "instructions.html", GUIDE + "terms-and-conditions/pbp.html"]),
]
CACHE = Path(__file__).parent / ".page_cache.json"
PAGE_CHARS, TOTAL_CHARS, TTL = 6000, 24000, 24 * 3600  # fewer fed characters = faster research
ANSWERS = Path(__file__).parent / ".answer_cache.json"
ANSWER_TTL = 7 * 24 * 3600
CHIPS = ["build a rear porch on my two-flat", "add a dormer to my brick bungalow", "renovate the interior of my storefront"]
_lock = threading.Lock()
SEED = json.loads((Path(__file__).parent / "seed_answers.json").read_text()) if (Path(__file__).parent / "seed_answers.json").exists() else {}
LABELS = {"PORCH.html": "Porch, deck and balcony permit instructions", "express-permits.html": "Express Permit Program",
          "SPR-permits.html": "Standard Plan Review", "self-cert-permits.html": "Self-Certification",
          "permit_fee_calculator.html": "Permit fee calculator", "forms.html": "Permit forms",
          "instructions.html": "Application instructions", "pbp.html": "Permit terms and conditions"}


def quick_pages(goal: str) -> list[dict]:
    """The official pages we will read for this goal. Instant (no API call), so the wait can show real content."""
    urls = dict.fromkeys(u for pat, us in TOPICS if re.search(pat, goal, re.I) for u in us)
    return [{"url": u, "title": LABELS.get(u.rsplit("/", 1)[-1], u)} for u in urls]

PROMPT = (
    "A Chicago resident or business owner wants to do this building work: {goal}.\n"
    "List every City of Chicago (and where relevant Cook County or State of Illinois) building permit, "
    "license, registration and inspection they need, in the order to obtain them, with fees and timelines. "
    "Use only official government sources (chicago.gov, cityofchicago.org, cookcountyil.gov, illinois.gov). "
    "Also say whether a licensed architect or structural engineer is required to prepare the permit drawings. "
    "If something is unclear or not found, say so rather than guessing."
    "{pages}"
)


def fetch_pages(goal: str) -> dict[str, str]:
    """Extract the official pages matching the goal; cached on disk for 24h so repeat answers stay consistent."""
    urls = list(dict.fromkeys(u for pat, us in TOPICS if re.search(pat, goal, re.I) for u in us))
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    stale = [u for u in urls if time.time() - cache.get(u, {}).get("t", 0) > TTL]
    if stale:
        try:
            for r in TavilyClient().extract(urls=stale, format="markdown")["results"]:
                text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", r["raw_content"])  # drop images
                cache[r["url"]] = {"t": time.time(), "text": text.strip()}
            CACHE.write_text(json.dumps(cache))
        except Exception as e:  # shortcut: fall back to research-only if extract is down
            print(f"extract failed, continuing without pages: {e}", file=sys.stderr)
    return {u: cache[u]["text"] for u in urls if u in cache}


def pages_prompt(pages: dict[str, str]) -> str:
    if not pages:
        return ""
    blocks, used = [], 0
    for url, text in pages.items():
        chunk = text[: min(PAGE_CHARS, TOTAL_CHARS - used)]
        if not chunk:
            break
        blocks.append(f"### {url}\n{chunk}")
        used += len(chunk)
    return (
        "\n\nThe text below was fetched directly from official chicago.gov pages. Treat it as authoritative: build "
        "the steps from it first, use its own URLs for apply_url, and only search elsewhere to fill gaps. "
        "Do not say something is 'not found' if it appears here.\n\n" + "\n\n".join(blocks)
    )


def _answer_key(goal: str, model: str) -> str:
    return model + "|" + re.sub(r"\s+", " ", goal.strip().lower())


def research(goal: str, model: str) -> dict:
    key = _answer_key(goal, model)
    cache = json.loads(ANSWERS.read_text()) if ANSWERS.exists() else {}
    hit = cache.get(key)
    if hit and time.time() - hit["t"] < ANSWER_TTL:
        return hit["res"]
    if key in SEED:  # shipped with the repo so the example chips work without an API key
        return SEED[key]
    res = _research(goal, model)
    with _lock:  # re-read so concurrent requests don't drop each other's entries
        cache = json.loads(ANSWERS.read_text()) if ANSWERS.exists() else {}
        cache[key] = {"t": time.time(), "res": res}
        ANSWERS.write_text(json.dumps(cache))
    return res


def _research(goal: str, model: str) -> dict:
    client = TavilyClient()
    pages = fetch_pages(goal)
    task = client.research(input=PROMPT.format(goal=goal, pages=pages_prompt(pages)), model=model, output_schema=SCHEMA)
    while (res := client.get_research(task["request_id"]))["status"] not in ("completed", "failed"):
        time.sleep(1.5)
    if res["status"] == "failed":
        raise RuntimeError(f"Research failed: {res.get('error', 'unknown error')}")
    # list the pages we fed in first, then whatever else research cited
    seen = {s["url"] for s in res.get("sources", [])}
    res["sources"] = [{"url": u, "title": u} for u in pages if u not in seen] + res.get("sources", [])
    return res


def find_architects(place: str = "", goal: str = "") -> list[dict]:
    """Tavily search for Chicago architecture firms that do this kind of permit work near `place`. Leads, not endorsements."""
    q = f"Chicago architecture firm that designs and files permit drawings for {goal or 'residential building projects'}" + (f" near {place}" if place else "")
    skip = ["reddit.com", "quora.com", "yelp.com", "facebook.com", "instagram.com", "youtube.com", "bark.com",
            "homeguide.com", "thumbtack.com", "angi.com", "houzz.com", "porch.com", "linkedin.com"]
    res = TavilyClient().search(q, max_results=8, search_depth="advanced", exclude_domains=skip)
    clean = lambda t: re.sub(r"[#*_>`|\[\]]+|\s+", " ", t).strip()[:200]
    return [{"title": clean(r["title"]), "url": r["url"], "snippet": clean(r["content"])} for r in res["results"]]


def find_contractors(place: str = "", goal: str = "") -> list[dict]:
    """Tavily search for licensed Chicago contractors suited to this job. Leads, not endorsements."""
    q = f"licensed insured Chicago general contractor for {goal or 'residential construction'}" + (f" near {place}" if place else "") + " permitted work reviews"
    skip = ["reddit.com", "quora.com", "yelp.com", "facebook.com", "instagram.com", "youtube.com", "bark.com",
            "homeguide.com", "thumbtack.com", "angi.com", "porch.com", "linkedin.com", "homeadvisor.com"]
    res = TavilyClient().search(q, max_results=8, search_depth="advanced", exclude_domains=skip)
    clean = lambda t: re.sub(r"[#*_>`|\[\]]+|\s+", " ", t).strip()[:200]
    return [{"title": clean(r["title"]), "url": r["url"], "snippet": clean(r["content"])} for r in res["results"]]


def render(res: dict) -> str:
    d = res["content"]
    if isinstance(d, str):  # shortcut: assumes the API returns parsed JSON; fall back to raw text if not
        return d
    out = [f"# Your Chicago permit checklist\n\n{d['summary']}\n"]
    for i, s in enumerate(d["steps"], 1):
        out.append(
            f"## {i}. {s['name']}\n**{s['agency']}** · Fee: {s.get('fee', 'not found')} · "
            f"Time: {s.get('timeline', 'not found')}\n\n{s['why']}\n\n[Official page]({s['apply_url']})\n"
        )
    if d.get("watch_out_for"):
        out.append("## Watch out for\n" + "\n".join(f"- {w}" for w in d["watch_out_for"]) + "\n")
    if d.get("architect_note"):
        out.append(f"## Do you need an architect? ({d.get('architect_needed', 'maybe')})\n{d['architect_note']}\n")
    out.append(f"## Questions?\n{d['who_to_call']}\n")
    out.append("## Sources\n" + "\n".join(f"- [{s.get('title', s['url'])}]({s['url']})" for s in res.get("sources", [])))
    out.append("\n*Verify with the city before applying: fees and rules change.*")
    return "\n".join(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("goal", nargs="?")
    p.add_argument("--warm", action="store_true", help="pre-build answers for the homepage example chips")
    p.add_argument("--pro", action="store_true", help="deeper (slower) research")
    a = p.parse_args()
    if a.warm:  # same goal text as the homepage chips, so a click is instant
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(lambda g: research(g, "mini"), CHIPS))
        sys.exit(print("warmed", len(CHIPS), "answers"))
    if not a.goal:
        p.error("goal required")
    console = Console()
    with console.status("Researching Chicago requirements..."):
        res = research(a.goal, "pro" if a.pro else "mini")
    console.print(Markdown(render(res)))
