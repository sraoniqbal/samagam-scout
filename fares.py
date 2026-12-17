"""Checks Google Flights fares through SerpApi, within the free 250 searches a month, and writes data/fares.json."""
import datetime as dt
import json
import os
import pathlib
import urllib.error
import urllib.parse
import urllib.request

DATA = pathlib.Path(__file__).parent / "data"
API = os.environ.get("SERPAPI_URL", "https://serpapi.com")
BY_CAR = {"SEA", "YVR", "YXX"}
INDIA, AUSTRALIA = {"DEL", "ATQ", "IXC"}, {"SYD", "MEL", "BNE", "PER", "ADL"}
# If an east coast and a west coast samagam overlap, only the west coast one is checked.
EAST = {"BDL", "EWR", "JFK", "LGA", "BOS", "PHL", "IAD", "DCA", "BWI", "YUL", "YYZ", "CLT", "ATL", "FLL", "MIA", "MCO"}
WEST = {"SEA", "YVR", "YXX", "PDX", "SFO", "OAK", "SJC", "SMF", "FAT", "BFL", "LAX", "SNA", "ONT", "BUR", "SAN", "LAS"}
PER_RUN = 45      # SerpApi's free plan allows 50 an hour
RESERVE = 10      # searches left untouched each month
NONSTOP_WORTH = 75  # dollars more that a nonstop may cost and still be "best"
KEEP_DAYS = 30    # older prices are dropped


def day(text):
    return dt.date.fromisoformat(text)


def plan(s):
    """(from, to, leave, return) for each search of one samagam. The flexible days are Iqbal's rules."""
    air = set(s["airports"])
    out, back = (-1, 0), (0, 1)
    if air & INDIA:
        out, back = (-3, -2, -1), (0, 1, 2, 3)
    elif air & AUSTRALIA:
        out = (-3, -2)
    origin = "YVR,YXX" if any(a.startswith("Y") for a in air) else "SEA"
    first, last = day(s["first"]), day(s["last"])
    return [(origin, ",".join(s["airports"]), str(first + dt.timedelta(o)), str(last + dt.timedelta(b))) for o in out for b in back]


def trips(samagams, today):
    """Upcoming samagams, each marked by car or not, and skipped or not under the west coast rule."""
    ahead = [dict(s) for s in samagams if day(s["last"]) >= today]
    for s in ahead:
        air = set(s["airports"])
        s["car"] = bool(air & BY_CAR)
        s["skip"] = bool(air & EAST) and any(set(o["airports"]) & WEST and o["first"] <= s["last"] and s["first"] <= o["last"] for o in ahead)
    return ahead


def due(ahead, seen, today):
    """All searches worth doing, each with the samagam's first day, the most overdue first. Near trips are checked more often."""
    todo = []
    for s in ahead:
        away = (day(s["first"]) - today).days
        if s["car"] or s["skip"] or not s["airports"] or away < 4:
            continue
        every = 4 if away <= 60 else 10 if away <= 120 else 21
        for search in plan(s):
            old = seen.get("|".join(search))
            late = (today - day(old["checked"])).days / every if old else 1000
            if late >= 1 and day(search[2]) > today:
                todo.append((-late, s["first"], search))
    return [(first, search) for _, first, search in sorted(todo)]


def get(path, **params):
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=90) as reply:
            return json.load(reply)
    except urllib.error.HTTPError as e:
        # Never print the address: it holds the key.
        raise RuntimeError(f"SerpApi answered {e.code}") from None
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise RuntimeError("SerpApi did not answer") from None


def allowance(account, today, new):
    """How many searches this run may use, so that the month's free searches last."""
    left = int(account.get("total_searches_left") or 0) - RESERVE
    try:
        days = max(1, (day(str(account.get("plan_renewal_date"))[:10]) - today).days)
    except ValueError:
        days = 30
    hour = int(account.get("account_rate_limit_per_hour") or 50) - int(account.get("this_hour_searches") or 0) - int(account.get("last_hour_searches") or 0)
    return max(0, min(PER_RUN, hour, left, max(new, -(-left // days))))


def flight(offer):
    legs = offer["flights"]
    return {
        "price": offer["price"], "stops": len(legs) - 1, "airline": " + ".join(dict.fromkeys(f["airline"] for f in legs)),
        "from": legs[0]["departure_airport"]["id"], "to": legs[-1]["arrival_airport"]["id"],
        "leaves": legs[0]["departure_airport"].get("time"), "arrives": legs[-1]["arrival_airport"].get("time"),
    }


def in_time(offer, first):
    """Lands on the samagam's first day or before."""
    return not offer["arrives"] or offer["arrives"][:10] <= first


def choose(offers):
    """The lowest fare, and the best one: a nonstop if it costs at most $75 more."""
    offers = sorted((o for o in offers if o), key=lambda o: (o["price"], o["stops"]))
    if not offers:
        return None, None
    low = offers[0]
    return low, next((o for o in offers if o["stops"] == 0 and o["price"] <= low["price"] + NONSTOP_WORTH), low)


def search(key, first, spec, today):
    origin, to, leave, back = spec
    reply = get("search.json", engine="google_flights", departure_id=origin, arrival_id=to, outbound_date=leave, return_date=back,
                type=1, sort_by=2, currency="USD", hl="en", gl="us", adults=1, api_key=key)
    offers = [flight(o) for o in reply.get("best_flights", []) + reply.get("other_flights", []) if o.get("price") and o.get("flights")]
    if not offers and "any results" not in reply.get("error", "any results"):
        raise RuntimeError("SerpApi could not finish the search")
    low, best = choose([o for o in offers if in_time(o, first)])
    return {"checked": str(today), "url": reply.get("search_metadata", {}).get("google_flights_url"), "low": low, "best": best}


def summary(s, seen):
    """One samagam for the widget: its lowest and best fare over all date pairs."""
    row = {k: s[k] for k in ("city", "first", "last", "airports", "car", "skip")}
    pairs = [] if s["car"] or s["skip"] else [(p, seen["|".join(p)]) for p in plan(s) if "|".join(p) in seen]
    offers = [{**r[kind], "leave": p[2], "back": p[3], "checked": r["checked"], "url": r["url"]} for p, r in pairs for kind in ("low", "best") if r[kind] and in_time(r[kind], s["first"])]
    row["low"], row["best"] = choose(offers)
    row["pairs"] = [len(pairs), 0 if s["car"] or s["skip"] else len(plan(s))]
    return row


def main():
    today = dt.date.today()
    schedule = json.loads((DATA / "schedule.json").read_text())
    store = DATA / "searches.json"
    seen = json.loads(store.read_text()) if store.exists() else {}
    seen = {k: v for k, v in seen.items() if (today - day(v["checked"])).days <= KEEP_DAYS and day(k.split("|")[2]) >= today}
    ahead = trips(schedule["samagams"], today)
    key, note, used = os.environ.get("SERPAPI_KEY", "").strip(), None, 0
    if not key:
        note = "No SerpApi key yet"
    else:
        try:
            todo = due(ahead, seen, today)
            new = sum("|".join(spec) not in seen for _, spec in todo)
            for first, spec in todo[:allowance(get("account.json", api_key=key), today, new)]:
                used += 1
                seen["|".join(spec)] = search(key, first, spec, today)
        except RuntimeError as e:
            note = str(e)
    store.write_text(json.dumps(seen, indent=1) + "\n")
    out = {"updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "site_checked": schedule["checked"], "note": note, "samagams": [summary(s, seen) for s in ahead]}
    (DATA / "fares.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"{used} searches. {note or 'No problem.'}")
    if key and note:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
