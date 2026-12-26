#!/usr/bin/env python3
"""
Fetch real primary public datasets for the Av. Pereira Barreto corridor (Santo André, SP):
  1. OpenStreetMap XML via Overpass API (Rua Caminho do Pilar to Av. Lauro Gomes + 2-block buffer)
  2. ARTESP metropolitan GTFS ZIP (filtered to routes/trips/stops traversing the corridor)

All raw downloads are fingerprinted with SHA-256 and recorded in data/processed/fetch_manifest.json.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"

# Exact 2.3 km corridor: Av. Pereira Barreto from Rua Caminho do Pilar / Av. Portugal to Av. Lauro Gomes
# plus ~2-block cross-street buffer on both sides for spillover measurement.
BBOX = {
    "south": -23.6872,
    "west": -46.5505,
    "north": -23.6660,
    "east": -46.5295,
}

# Tight inner polygon around Av. Pereira Barreto for identifying GTFS stops on/immediately adjacent to the corridor
CORRIDOR_STOP_BBOX = {
    "south": -23.6860,
    "west": -46.5485,
    "north": -23.6675,
    "east": -46.5315,
}

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

ARTESP_GTFS_URL = (
    "https://dadosabertos.artesp.sp.gov.br/dataset/92e8bb31-df66-4700-ad9a-42a48f04fb7f"
    "/resource/061f18c6-e294-42ca-92ce-52d3030ee12d/download/artesp_gtfs.zip"
)

UA = {"User-Agent": "SantoAndreTrafficT4H/0.1 (+https://github.com/orgs/Tokens4Humanity/discussions/2)"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_osm(force: bool = False) -> dict:
    out_osm = RAW_DIR / "pereira_barreto.osm"
    if out_osm.exists() and out_osm.stat().st_size > 50_000 and not force:
        return {
            "source_url": OVERPASS_ENDPOINTS[0],
            "file": str(out_osm.relative_to(ROOT)),
            "bytes": out_osm.stat().st_size,
            "sha256": sha256_file(out_osm),
            "cached": True,
        }

    s, w, n, e = BBOX["south"], BBOX["west"], BBOX["north"], BBOX["east"]
    # Fetch all highway ways + their nodes + turn restriction relations in bbox
    query = f"""[out:xml][timeout:60];
(
  way["highway"]({s},{w},{n},{e});
  relation["type"="restriction"]({s},{w},{n},{e});
);
(._;>;);
out meta;
"""
    last_err = None
    for ep in OVERPASS_ENDPOINTS:
        for attempt in range(3):
            try:
                req = urllib.request.Request(
                    ep,
                    data=urllib.parse.urlencode({"data": query}).encode("utf-8"),
                    headers=UA,
                )
                with urllib.request.urlopen(req, timeout=75) as resp:
                    data = resp.read()
                if b"<osm" not in data[:400] or len(data) < 50_000:
                    raise RuntimeError(f"Unexpected Overpass payload ({len(data)} bytes)")
                out_osm.write_bytes(data)
                return {
                    "source_url": ep,
                    "bbox": BBOX,
                    "file": str(out_osm.relative_to(ROOT)),
                    "bytes": len(data),
                    "sha256": sha256_file(out_osm),
                    "cached": False,
                }
            except Exception as exc:
                last_err = exc
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Failed to download OSM from Overpass: {last_err}")


def fetch_and_parse_artesp_gtfs(force: bool = False) -> dict:
    out_zip = RAW_DIR / "artesp_gtfs.zip"
    if not (out_zip.exists() and out_zip.stat().st_size > 100_000 and not force):
        last_err = None
        for attempt in range(3):
            try:
                req = urllib.request.Request(ARTESP_GTFS_URL, headers=UA)
                with urllib.request.urlopen(req, timeout=90) as resp:
                    data = resp.read()
                if len(data) < 100_000:
                    raise RuntimeError(f"Unexpected ARTESP GTFS zip size: {len(data)}")
                out_zip.write_bytes(data)
                break
            except Exception as exc:
                last_err = exc
                time.sleep(2 * (attempt + 1))
        else:
            raise RuntimeError(f"Failed to download ARTESP GTFS: {last_err}")

    # Parse real stops, routes, and rush-hour (07:00-09:00) trips inside Av. Pereira Barreto corridor
    with zipfile.ZipFile(out_zip, "r") as zf:
        names = set(zf.namelist())
        print(f"ARTESP GTFS entries: {sorted(names)}")

        def read_csv(name: str):
            with zf.open(name) as f:
                text = io.TextIOWrapper(f, encoding="utf-8-sig", errors="replace")
                return list(csv.DictReader(text))

        stops = read_csv("stops.txt")
        corridor_stops = {}
        for row in stops:
            try:
                lat = float(row["stop_lat"])
                lon = float(row["stop_lon"])
            except (KeyError, ValueError):
                continue
            stop_name = row.get("stop_name", "").strip()
            lname = stop_name.lower()
            # Strict corridor match (fixes S4): ONLY stops directly on Av. Pereira Barreto or Corredor ABD stations
            if (
                CORRIDOR_STOP_BBOX["south"] <= lat <= CORRIDOR_STOP_BBOX["north"]
                and CORRIDOR_STOP_BBOX["west"] <= lon <= CORRIDOR_STOP_BBOX["east"]
                and ("pereira barreto" in lname or "parada metropolitana" in lname)
            ):
                corridor_stops[row["stop_id"]] = {
                    "stop_id": row["stop_id"],
                    "stop_name": stop_name,
                    "is_abd_station": "parada metropolitana" in lname,
                    "lat": lat,
                    "lon": lon,
                }

        routes_by_id = {r["route_id"]: r for r in read_csv("routes.txt")}
        trips_by_id = {t["trip_id"]: t for t in read_csv("trips.txt")}

        # Stream stop_times.txt to find trips visiting >=2 stops inside the corridor
        trip_hits: dict[str, list[tuple[int, str, str]]] = {}
        with zf.open("stop_times.txt") as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", errors="replace"))
            for row in reader:
                sid = row.get("stop_id", "")
                if sid in corridor_stops:
                    tid = row["trip_id"]
                    seq = int(row.get("stop_sequence", 0) or 0)
                    dep = row.get("departure_time", "") or row.get("arrival_time", "")
                    trip_hits.setdefault(tid, []).append((seq, sid, dep))

    # Summarize routes with >=2 corridor stops (actual corridor-traversing buses)
    route_summary: dict[str, dict] = {}
    morning_peak_departures: list[dict] = []  # 07:00-09:00 departures

    for tid, hits in trip_hits.items():
        if len(hits) < 2:
            continue
        hits.sort(key=lambda x: x[0])
        tinfo = trips_by_id.get(tid, {})
        rid = tinfo.get("route_id", "unknown")
        rinfo = routes_by_id.get(rid, {})
        short_name = (rinfo.get("route_short_name") or rid).strip()
        long_name = (rinfo.get("route_long_name") or "").strip()

        first_stop = corridor_stops[hits[0][1]]
        last_stop = corridor_stops[hits[-1][1]]
        # Direction: north->south (lat decreasing) = outbound/SBC; south->north (lat increasing) = inbound/Centro
        direction = "SB" if last_stop["lat"] < first_stop["lat"] else "NB"

        first_dep = hits[0][2]
        parts = first_dep.split(":")
        dep_sec = None
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            dep_sec = int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])

        rs = route_summary.setdefault(
            rid,
            {
                "route_id": rid,
                "route_short_name": short_name,
                "route_long_name": long_name,
                "total_corridor_trips_in_feed": 0,
                "morning_peak_trips_07_09": 0,
                "directions": set(),
                "sample_stops": [corridor_stops[s]["stop_name"] for _, s, _ in hits[:4]],
            },
        )
        rs["total_corridor_trips_in_feed"] += 1
        rs["directions"].add(direction)

        if dep_sec is not None and 7 * 3600 <= dep_sec < 9 * 3600:
            rs["morning_peak_trips_07_09"] += 1
            morning_peak_departures.append(
                {
                    "trip_id": tid,
                    "route_id": rid,
                    "route_short_name": short_name,
                    "direction": direction,
                    "service_id": tinfo.get("service_id", ""),
                    "dep_time": first_dep,
                    "dep_offset_sec_from_0700": dep_sec - 7 * 3600,
                    "corridor_stops_visited": len(hits),
                }
            )

    # Deduplicate across service_ids: pick the single busiest weekday service_id
    svc_counts: dict[str, int] = {}
    for d in morning_peak_departures:
        svc_counts[d["service_id"]] = svc_counts.get(d["service_id"], 0) + 1
    primary_service_id = max(svc_counts, key=svc_counts.get) if svc_counts else ""
    weekday_peak = [d for d in morning_peak_departures if d["service_id"] == primary_service_id]
    weekday_peak.sort(key=lambda x: (x["dep_offset_sec_from_0700"], x["trip_id"]))

    routes_out = []
    for rs in sorted(route_summary.values(), key=lambda x: -x["morning_peak_trips_07_09"]):
        rs["directions"] = sorted(rs["directions"])
        routes_out.append(rs)

    corridor_gtfs = {
        "epistemic_label": "Observed",
        "vehicle_type_note": "ASSUMPTION: ARTESP GTFS schedules are Observed, but GTFS omits vehicle propulsion; Corredor ABD trunk routes (285/286/287/287PIR/287UBUS) operate a mixed Next Mobilidade articulated trolleybus/BRT fleet.",
        "source_url": ARTESP_GTFS_URL,
        "bbox_used": CORRIDOR_STOP_BBOX,
        "stop_filter": "Stops inside corridor bbox whose stop_name explicitly matches 'Pereira Barreto' or 'Parada Metropolitana' (excludes off-avenue routes)",
        "corridor_stop_count": len(corridor_stops),
        "corridor_route_count": len(routes_out),
        "primary_weekday_service_id": primary_service_id,
        "weekday_0700_0900_trips": len(weekday_peak),
        "weekday_0700_0900_nb_trips": sum(1 for x in weekday_peak if x["direction"] == "NB"),
        "weekday_0700_0900_sb_trips": sum(1 for x in weekday_peak if x["direction"] == "SB"),
        "routes": routes_out,
        "stops": list(corridor_stops.values()),
        "weekday_peak_departures": weekday_peak,
    }
    out_json = PROC_DIR / "artesp_corridor_buses.json"
    out_json.write_text(json.dumps(corridor_gtfs, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "source_url": ARTESP_GTFS_URL,
        "file": str(out_zip.relative_to(ROOT)),
        "bytes": out_zip.stat().st_size,
        "sha256": sha256_file(out_zip),
        "processed_file": str(out_json.relative_to(ROOT)),
        "corridor_stops": len(corridor_stops),
        "corridor_routes": len(routes_out),
        "primary_service_id": primary_service_id,
        "weekday_0700_0900_trips": len(weekday_peak),
    }


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    force = "--force" in sys.argv

    print("1/2 Fetching OpenStreetMap road network for Av. Pereira Barreto...")
    osm_meta = fetch_osm(force=force)
    print(f"    OSM OK: {osm_meta['bytes']:,} bytes (sha256={osm_meta['sha256'][:12]})")

    print("2/2 Fetching & parsing ARTESP GTFS metropolitan bus feed...")
    gtfs_meta = fetch_and_parse_artesp_gtfs(force=force)
    print(
        f"    GTFS OK: {gtfs_meta['corridor_stops']} stops, "
        f"{gtfs_meta['corridor_routes']} routes, "
        f"{gtfs_meta['weekday_0700_0900_trips']} weekday 07:00-09:00 bus trips "
        f"(service_id={gtfs_meta['primary_service_id']})"
    )

    manifest = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "corridor": "Av. Pereira Barreto (Rua Caminho do Pilar to Av. Lauro Gomes), Santo André, SP",
        "osm": osm_meta,
        "artesp_gtfs": gtfs_meta,
    }
    (PROC_DIR / "fetch_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
