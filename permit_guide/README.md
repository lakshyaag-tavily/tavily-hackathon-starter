# Chicago's Personal Building Permit Expeditor

Run from the repo root:

```bash
uv sync
cp .env.example .env        # then put your own TAVILY_API_KEY in .env
uv run --env-file .env python permit_guide/server.py
```

Open http://127.0.0.1:8765/ . Open it through the server, not by double-clicking `index.html`, or the checklist cannot reach the API.

Optional: `uv run --env-file .env python permit_guide/guide.py --warm` prebuilds the three example checklists so they load instantly.
