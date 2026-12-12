# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Existing: one dependency-free `permit_guide/index.html` (inline CSS and JS) served by a Python stdlib server (`permit_guide/server.py`) on http://127.0.0.1:8765. Research runs server-side through Tavily; the API key never reaches the page.

## Users

Two audiences, equally: (1) Chicago residents and homeowners facing a one-off permit (porch, repair, small build), and (2) small business owners opening or running a business (food truck, restaurant, sidewalk cafe). Both are non-experts dealing with city bureaucracy, often stressed or short on time, and many will open it on a phone.

## Product Purpose

Turn a plain-language goal ("build a rear porch on my two-flat", "open a food truck") into an ordered, checkable plan of the permits, licenses, forms, fees and inspections the City of Chicago requires, so people know what to do next without decoding chicago.gov. Success: the user leaves knowing which application track fits, what to have ready, whom to call, and ticks steps off as they go.

## Positioning

A digital expeditor. It behaves like a paid permit expediter: picks the right application track, lists what to have ready for each step, flags common delays, and says who to call. Every claim is grounded in official government pages, with gaps shown as "not found" rather than guessed.

## Operating Context

Built for a Tavily Build Day hackathon (track: City Hall Decoded, city: Chicago). Answers come from Tavily `extract` of known official pages (Department of Buildings, BACP, CFD, CDPH) fed into Tavily `research` with a structured output schema. A run takes roughly 30-60 seconds. The checklist and checkmarks persist in the browser's localStorage.

## Capabilities and Constraints

- Input: goal (required), plus optional address, role (owner/tenant/contractor/architect) and size or details; optional deeper research.
- Output: summary, application track, ordered steps (agency, fee, timeline, "have ready" documents, official link), watch-outs, who to call, sources.
- Supported topics with fetched official pages: building and porch permits, mobile food vehicles, sidewalk cafes. Other goals fall back to open research.
- Fees and timelines are often not published; the UI must show "not found" honestly.
- No user accounts, no backend storage, no LLM key of its own.
- Undecided: whether to add a hand-written checklist for common permit types to make results fully repeatable.

## Evidence on Hand

Real tested outputs for a rear porch (Express Permit track) and a mobile food truck. No testimonials, usage data or customer proof exist; do not fabricate any.

## Product Principles

- Official sources only: cite chicago.gov pages, show gaps as "not found", never guess a fee or deadline.
- Tell people what to do next: an ordered plan beats a wall of information.
- Plain language over bureaucratic jargon; explain which track and why.
- Mobile-first: usable one-handed on a phone while standing in a hallway or on a job site.
- Trust the person's time: the 30-60 second wait must feel purposeful, and progress must survive a refresh.

## Accessibility & Inclusion

Mobile-first is binding. General-public audience, so keyboard operability, readable contrast and plain language should be the baseline even though no formal standard was set.
