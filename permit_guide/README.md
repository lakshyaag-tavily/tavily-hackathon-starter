# Chicago's Personal Building Permit Expeditor

Needs [uv](https://docs.astral.sh/uv/) (Python 3.11+). From the repo root:

```bash
uv sync
uv run python permit_guide/server.py
```

Open http://127.0.0.1:8765/ (use the server, not a double-clicked `index.html`). Set `PORT=9000` first if 8765 is taken.

**No API key needed to try it.** The three example chips on the home page (rear porch, dormer, storefront) load saved answers. The map, Violations and Contractors tabs use public City data.

**To build a checklist for your own project**, add a Tavily key (https://app.tavily.com/):

```bash
cp .env.example .env     # put your TAVILY_API_KEY in .env
uv run --env-file .env python permit_guide/server.py
```

The architect and contractor searches also need the key.
