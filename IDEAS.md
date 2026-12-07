# Build Day: challenge, tracks and ideas

**The challenge:** Combine Claude's latest model and reasoning with Tavily's real-time web search, extraction, and research capabilities to turn a local problem into a working solution.

Pick a track, or take the open lane: any local problem, as long as it uses Claude and Tavily. The starter prompts are there to get you moving, not to tell you what to build. The best projects solve something you have actually seen in your city, and stack two or three Tavily skills from [`.agents/skills/`](.agents/skills/). Paste a prompt into Claude Code inside this repo, then swap in your city and your problem.

## Track 1 · City Hall Decoded

Help residents deal with local government.

> **Agenda watcher** (Monitor + Search): `"Read .agents/skills/tavily-monitor/SKILL.md. Using quickstart/claude.py, build a tool that checks my city council's agendas and news each day and tells me in plain English what changed that affects my neighborhood, with source links."`

> **Who do I call?** (Entity + Search): `"Read .agents/skills/tavily-entity/SKILL.md. Build a web app where a resident describes a problem (pothole, permit, noise) and gets the right department, contact and next step for my city, all cited."`

## Track 2 · Main Street

Help locals build a business and compete locally.

> **Local competitor map** (List + Search): `"Read .agents/skills/tavily-list/SKILL.md. Build a tool that lists every coffee shop (or any business type) in my zip code with hours, price range and what reviewers praise, then suggests a gap I could fill."`

> **Opening checklist** (Research): `"Read .agents/skills/tavily-sdk/references/research.md. Build an app that researches the permits, licenses and fees to open a specific kind of business in my city and returns a cited, step-by-step checklist."`

## Track 3 · Ready for Anything

Up-to-date, city-wide information on weather, disasters and similar.

> **Shelter and route finder** (List + Search): `"Read .agents/skills/tavily-list/SKILL.md. Build a tool that, for my address, lists current evacuation routes, shelters and road closures from official sources, newest first, with timestamps."`

> **Neighborhood alert digest** (Monitor + Research): `"Read .agents/skills/tavily-monitor/SKILL.md. Build a daily digest that pulls weather, air quality, outages and emergency notices for my city and shows only what's new."`

---

# More ideas

Six more starting points. Each one exercises a different part of the [Tavily API](https://docs.tavily.com).

## 1. Fresh-facts assistant

**Tavily endpoints:** `search` (`search_depth="advanced"`, `time_range`)

Answer questions about this week's product launches, funding rounds, or live events with inline source citations that point back to primary reporting.

> **Starter prompt:** `"Using quickstart/claude.py as a base, build a FastAPI endpoint that answers questions about tech news from the past 7 days with verified source URLs."`

## 2. Docs-grounded coding helper

**Tavily endpoints:** `map` + `crawl` (`instructions`, `select_paths`)

Map a library's documentation site, crawl the relevant pages, and answer code questions grounded in the latest release instead of stale training data.

> **Starter prompt:** `"Read .agents/skills/tavily-sdk/references/crawl.md and build a CLI tool that maps and crawls a documentation URL, then answers code questions grounded in those pages."`

## 3. Account & lead enrichment

**Tavily endpoints:** `search` + `extract` · **Skill:** `tavily-entity`

Take a CSV or list of company names, disambiguate each one, and return structured records (what they sell, pricing model, recent news, HQ) pulled from official pages.

> **Starter prompt:** `"Read .agents/skills/tavily-entity/SKILL.md and .agents/skills/tavily-sdk/SKILL.md, then build a script that enriches a list of company names into structured Pydantic records."`

## 4. Competitor & changelog monitor

**Tavily endpoints:** `search` (`time_range="day"`, `include_domains`) + `extract` · **Skill:** `tavily-monitor`

Watch pricing pages, changelogs, and release blogs across a list of competitors and report only what changed since the last run.

> **Starter prompt:** `"Read .agents/skills/tavily-monitor/SKILL.md and build a competitor monitor on langchain-deepagents/agent.py that diffs new pricing and changelog updates against a local JSON baseline."`

## 5. Deep research report generator

**Tavily endpoints:** `research` (`model="pro"`, `output_schema`) or parallel sub-agents · **Skill:** `tavily-research`

Generate a cited market or technical report—either directly via `TavilyClient().research()` with a structured schema, or by fanning out specialist sub-agents in Deep Agents.

> **Starter prompt:** `"Read .agents/skills/tavily-sdk/references/research.md and build an app that runs Tavily research with a structured output_schema and renders a cited markdown report."`

## 6. Draft fact-checker

**Tavily endpoints:** `search` + `extract`

Break a blog post, memo, or pitch deck into discrete claims, verify each claim against primary sources, and flag it as `supported`, `contradicted`, or `unverified` with supporting quotes.

> **Starter prompt:** `"Using quickstart/claude.py, build a CLI fact-checker that extracts claims from a markdown file, checks each one with Tavily search + extract, and outputs a cited verification table."`

---

## Ready-made workflow skills

If you'd rather start from a complete workflow inside your coding agent, [skills.tavily.com](https://skills.tavily.com) also publishes six ready-to-install workflows (`tavily-lead-gen`, `tavily-competitor-analysis`, `tavily-due-diligence`, `tavily-market-research`, `tavily-meeting-prep`, `tavily-literature-review`):

```bash
npx skills add tavily-ai/official-workflows --skill tavily-lead-gen -y
```
