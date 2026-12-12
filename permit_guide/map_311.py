"""Map of Chicago's 77 community areas with the most 311 complaints about work that needs a building permit.

    .venv/bin/python permit_guide/map_311.py [--refresh]   ->  permit_guide/311_map.html

Tavily Research picks which 311 request types signal permit-needing work (cached in
.types_cache.json). Counts come from the Chicago Data Portal; Tavily extract can't fetch
that API (tested).
"""
import json
import statistics
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()
HERE = Path(__file__).parent
CAP = 10_000_000  # megaprojects ($100M+) would swamp the waiting-cost map, so each project counts for at most this
RATE = 0.08  # assumed annual carrying cost of project money; the map labels it as an assumption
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


def permit_stats(since) -> dict:
    """Per community area: permits issued, median days to issue, fees, reported cost, and estimated waiting cost."""
    rows = json.loads(soda("ydr8-5enu.json", select="community_area,processing_time,total_fee,reported_cost", limit=50000,
                           where=f"issue_date>'{since}' and community_area is not null and processing_time is not null "
                                 "and permit_type in('PERMIT - RENOVATION/ALTERATION','PERMIT - NEW CONSTRUCTION')"))
    assert len(rows) < 50000, "hit the row cap; add paging"
    out: dict[str, dict] = {}
    for r in rows:
        days, cost = float(r["processing_time"]), float(r.get("reported_cost") or 0)
        a = out.setdefault(r["community_area"], {"n": 0, "days": [], "fees": 0.0, "cost": 0.0, "wait": 0.0})
        a["n"] += 1; a["days"].append(days); a["fees"] += float(r.get("total_fee") or 0)
        a["cost"] += cost; a["wait"] += min(cost, CAP) * days * RATE / 365
    return {k: {"n": v["n"], "median_days": statistics.median(v["days"]), "fees": round(v["fees"]), "cost": round(v["cost"]), "wait": round(v["wait"])}
            for k, v in out.items()}


def main():
    info = permit_types()
    names = [t["sr_type"] for t in info["types"]]
    if not names:
        sys.exit("Research returned no matching 311 types; rerun with --refresh")
    since = date.today() - timedelta(days=365)
    quoted = ",".join("'" + n.replace("'", "''") + "'" for n in names)
    rows = json.loads(soda("v6vf-nfxy.json", select="community_area,sr_type,count(*) as n", group="community_area,sr_type", limit=50000,
                           where=f"sr_type in({quoted}) and created_date>'{since}' and community_area is not null"))
    by_area: dict[str, dict] = {}
    for r in rows:
        z = by_area.setdefault(r["community_area"], {"total": 0, "types": {}})
        z["total"] += int(r["n"]); z["types"][r["sr_type"]] = int(r["n"])
    permits = permit_stats(since)
    geo = soda("igwz-8jzy.geojson", select="community,area_numbe,the_geom").strip()
    html = TEMPLATE.replace("__GEO__", geo).replace("__DATA__", json.dumps(by_area)).replace("__PERMITS__", json.dumps(permits)).replace("__RATE__", str(RATE)).replace("__INFO__", json.dumps(info)).replace("__SINCE__", str(since))
    OUT.write_text(html)
    top = sorted(by_area.items(), key=lambda kv: -kv[1]["total"])[:5]
    print(f"types: {names}\ntop community areas (numbers): {[(z, v['total']) for z, v in top]}\nwrote {OUT}")


TEMPLATE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Permits and 311 complaints by community area | Chicago's Personal Building Permit Expeditor</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>body{margin:0;font:15px/1.4 system-ui,sans-serif;color:#1c2330}#map{height:100vh}
.panel{background:#fff;padding:12px 14px;border-radius:8px;box-shadow:0 1px 6px #0004;max-width:300px}
.panel h1{font-size:16px;margin:0 0 4px}.panel p,.panel li{font-size:13px;margin:4px 0;color:#5d6675}.panel ul{padding-left:18px;margin:4px 0}
.leaflet-control-layers{font-size:13px}@media (max-width:420px){.panel{display:none}}@media (max-height:560px),(max-width:600px){.panel{max-width:200px;max-height:130px;overflow:auto;padding:8px 10px}}.leg i{display:inline-block;width:18px;height:12px;margin-right:6px}</style></head><body><div id="map"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script>
const geo=__GEO__, data=__DATA__, permits=__PERMITS__, rate=__RATE__, info=__INFO__, since="__SINCE__";
const ramp=["#ffffcc","#ffeda0","#feb24c","#fd8d3c","#e31a1c","#800026"];
const money=n=>"$"+Math.round(n).toLocaleString();
const metrics={complaints:{label:"311 permit-related complaints",val:a=>(data[a]||{}).total||0,fmt:n=>n.toLocaleString()+" requests"},
 wait:{label:"Estimated cost of waiting for permits",val:a=>(permits[a]||{}).wait||0,fmt:money}};
const map=L.map("map").setView([41.84,-87.68],10);
L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",{maxZoom:16,attribution:"Esri, HERE, Garmin, OpenStreetMap contributors"}).addTo(map);map.createPane("labels");map.getPane("labels").style.zIndex=450;map.getPane("labels").style.pointerEvents="none";L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}",{pane:"labels",maxZoom:16}).addTo(map);
const tip=f=>{const a=f.properties.area_numbe,d=data[a]||{total:0,types:{}},p=permits[a];
 return `<b>${f.properties.community}</b><br>${d.total.toLocaleString()} permit-related 311 requests<br>`+Object.entries(d.types).sort((x,y)=>y[1]-x[1]).map(([t,n])=>`&nbsp;&nbsp;${t}: ${n}`).join("<br>")+
 (p?`<hr>${p.n.toLocaleString()} renovation/new-construction permits issued<br>Median ${p.median_days} days to issue<br>Fees paid ${money(p.fees)}<br>Reported project cost ${money(p.cost)}<br><b>Est. cost of waiting ${money(p.wait)}</b>`:"<hr>No renovation/new-construction permits issued");};
const layers={};
for(const [k,m] of Object.entries(metrics)){
 const max=Math.max(...Object.keys(data).concat(Object.keys(permits)).map(m.val),1);
 const color=n=>n?ramp[Math.min(5,Math.ceil(Math.sqrt(n/max)*5))]:"#eee";
 layers[m.label]=L.geoJSON(geo,{style:f=>({fillColor:color(m.val(f.properties.area_numbe)),fillOpacity:.75,color:"#555",weight:1}),onEachFeature:(f,l)=>l.bindTooltip(()=>tip(f))});
 m.max=max;
}
let cur=metrics.complaints;layers[cur.label].addTo(map);
L.control.layers(layers,null,{collapsed:false,position:"topleft"}).addTo(map);
const legend=()=>ramp.map(c=>`<i style="background:${c}"></i>`).join("")+` low &rarr; high (max ${cur.fmt(cur.max)})`;
map.on("baselayerchange",e=>{cur=Object.values(metrics).find(m=>m.label===e.name);document.getElementById("leg").innerHTML=legend();});
const p=L.control({position:"topright"});p.onAdd=()=>{const d=L.DomUtil.create("div","panel");
 d.innerHTML=`<h1>Permits &amp; 311 complaints</h1><p>By community area, since ${since}. Hover an area for the breakdown.</p><p>Request types counted (chosen by Tavily Research):</p><ul>`+
 info.types.map(t=>`<li title="${t.why.replace(/"/g,"&quot;")}">${t.sr_type}</li>`).join("")+`</ul><p class="leg" id="leg">`+legend()+`</p>`+
 `<p>Waiting cost = reported project cost &times; days to issue &times; ${rate*100}%/yr carrying cost. The rate is an assumption, not city data. Reported cost is applicant-stated, and each project counts for at most $10M so a few megaprojects do not dominate.</p>`+
 `<p>Sources: `+info.sources.slice(0,3).map(u=>`<a href="${u}" target="_blank">${new URL(u).hostname}</a>`).join(", ")+`</p>`;return d};p.addTo(map);
</script></body></html>"""

if __name__ == "__main__":
    main()
