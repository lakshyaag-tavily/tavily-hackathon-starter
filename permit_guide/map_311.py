"""Map of Chicago ZIPs with the most 311 complaints about work that needs a building permit.

    .venv/bin/python permit_guide/map_311.py [--refresh]   ->  permit_guide/311_map.html

Tavily Research picks which 311 request types signal permit-needing work (cached in
.types_cache.json). Counts come from the Chicago Data Portal; Tavily extract can't fetch
that API (tested), and the current 311 dataset has no community area, so ZIP is the neighborhood.
"""
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()
HERE = Path(__file__).parent
CACHE, OUT = HERE / ".types_cache.json", HERE / "311_map.html"
PORTAL = "https://data.cityofchicago.org/resource/"
SCHEMA = {
    "properties": {
        "types": {
            "type": "array",
            "description": "Only the 311 request types whose complaints concern work that requires a City of Chicago building permit.",
            "items": {
                "type": "object",
                "properties": {
                    "sr_type": {"type": "string", "description": "Exact name from the provided list."},
                    "why": {"type": "string", "description": "One sentence: which permit-requiring work this complaint points to."},
                },
                "required": ["sr_type", "why"],
            },
        }
    },
    "required": ["types"],
}


def soda(path: str, **params) -> str:
    r = requests.get(PORTAL + path, params={f"${k}": v for k, v in params.items()}, timeout=60)
    r.raise_for_status()
    return r.text


def permit_types() -> dict:
    if CACHE.exists() and "--refresh" not in sys.argv:
        return json.loads(CACHE.read_text())
    all_types = [r["sr_type"] for r in json.loads(soda("v6vf-nfxy.json", select="sr_type", group="sr_type", limit=500,
                                                         where=f"created_date>'{date.today() - timedelta(days=365)}'"))]
    client = TavilyClient()
    task = client.research(
        input=("Chicago 311 service request types:\n" + "\n".join(all_types) +
               "\n\nWhich of these are complaints about construction, building or structural work that requires a City of "
               "Chicago Department of Buildings permit (e.g. unpermitted construction, porches, structural/plumbing/electrical work)? "
               "Exclude city-maintained infrastructure, sanitation, animals, vehicles, trees. Use official chicago.gov sources."),
        model="mini", output_schema=SCHEMA)
    while (res := client.get_research(task["request_id"]))["status"] not in ("completed", "failed"):
        time.sleep(5)
    if res["status"] == "failed":
        raise RuntimeError(res.get("error", "research failed"))
    valid = set(all_types)
    out = {"types": [t for t in res["content"]["types"] if t["sr_type"] in valid],  # drop hallucinated names
           "sources": [s["url"] for s in res.get("sources", [])][:8]}
    CACHE.write_text(json.dumps(out, indent=1))
    return out


def main():
    info = permit_types()
    names = [t["sr_type"] for t in info["types"]]
    if not names:
        sys.exit("Research returned no matching 311 types; rerun with --refresh")
    since = date.today() - timedelta(days=365)
    quoted = ",".join("'" + n.replace("'", "''") + "'" for n in names)
    rows = json.loads(soda("v6vf-nfxy.json", select="zip_code,sr_type,count(*) as n", group="zip_code,sr_type", limit=50000,
                           where=f"sr_type in({quoted}) and created_date>'{since}' and zip_code is not null"))
    by_zip: dict[str, dict] = {}
    for r in rows:
        z = by_zip.setdefault(r["zip_code"], {"total": 0, "types": {}})
        z["total"] += int(r["n"]); z["types"][r["sr_type"]] = int(r["n"])
    geo = soda("unjd-c2ca.geojson", select="zip,the_geom").strip()
    html = TEMPLATE.replace("__GEO__", geo).replace("__DATA__", json.dumps(by_zip)).replace("__INFO__", json.dumps(info)).replace("__SINCE__", str(since))
    OUT.write_text(html)
    top = sorted(by_zip.items(), key=lambda kv: -kv[1]["total"])[:5]
    print(f"types: {names}\ntop ZIPs: {[(z, v['total']) for z, v in top]}\nwrote {OUT}")


TEMPLATE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chicago 311 permit-related complaints by ZIP</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>body{margin:0;font:15px/1.4 system-ui,sans-serif;color:#1c2330}#map{height:100vh}
.panel{background:#fff;padding:12px 14px;border-radius:8px;box-shadow:0 1px 6px #0004;max-width:300px}
.panel h1{font-size:16px;margin:0 0 4px}.panel p,.panel li{font-size:13px;margin:4px 0;color:#5d6675}.panel ul{padding-left:18px;margin:4px 0}
.leg i{display:inline-block;width:18px;height:12px;margin-right:6px}</style></head><body><div id="map"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script>
const geo=__GEO__, data=__DATA__, info=__INFO__, since="__SINCE__";
const max=Math.max(...Object.values(data).map(d=>d.total),1);
const ramp=["#ffffcc","#ffeda0","#feb24c","#fd8d3c","#e31a1c","#800026"];
const color=n=>n?ramp[Math.min(5,Math.ceil(Math.sqrt(n/max)*5))]:"#eee";
const map=L.map("map").setView([41.84,-87.68],10);
L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png",{attribution:"&copy; OpenStreetMap, CARTO"}).addTo(map);
L.geoJSON(geo,{style:f=>({fillColor:color((data[f.properties.zip]||{}).total),fillOpacity:.75,color:"#555",weight:1}),
 onEachFeature:(f,l)=>{const d=data[f.properties.zip]||{total:0,types:{}};
  l.bindTooltip(`<b>${f.properties.zip}</b><br>${d.total.toLocaleString()} requests<br>`+Object.entries(d.types).sort((a,b)=>b[1]-a[1]).map(([t,n])=>`${t}: ${n}`).join("<br>"));}}).addTo(map);
const p=L.control({position:"topright"});p.onAdd=()=>{const d=L.DomUtil.create("div","panel");
 d.innerHTML=`<h1>Permit-related 311 complaints</h1><p>By ZIP, since ${since}. Hover a ZIP for the breakdown.</p><p>Request types counted (chosen by Tavily Research):</p><ul>`+
 info.types.map(t=>`<li title="${t.why.replace(/"/g,"&quot;")}">${t.sr_type}</li>`).join("")+`</ul><p class="leg">`+
 ramp.map((c,i)=>`<i style="background:${c}"></i>`).join("")+` low &rarr; high (max ${max.toLocaleString()})</p>`+
 `<p>Sources: `+info.sources.slice(0,3).map(u=>`<a href="${u}" target="_blank">${new URL(u).hostname}</a>`).join(", ")+`</p>`;return d};p.addTo(map);
</script></body></html>"""

if __name__ == "__main__":
    main()
