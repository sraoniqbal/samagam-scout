"""Reads the samagam dates from samagams.org into data/schedule.json. Saves no names, phone numbers or emails."""
import datetime as dt
import json
import pathlib
import re

OUT = pathlib.Path(__file__).parent / "data" / "schedule.json"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DAY = re.compile(r"^([A-Z][a-z]{2}) (\d{1,2})$")


def parse(text):
    """The page shows, line by line: a year, then for each samagam: first day, -, last day, city, airports."""
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    year, found = None, {}
    for i, line in enumerate(lines):
        heading = re.search(r"(?:^|· )(20\d\d)$", line)
        if heading:
            year = int(heading.group(1))
        if not (year and 0 < i < len(lines) - 2 and line == "-"):
            continue
        a, b = DAY.match(lines[i - 1]), DAY.match(lines[i + 1])
        if not (a and b and a[1] in MONTHS and b[1] in MONTHS):
            continue
        first = dt.date(year, MONTHS.index(a[1]) + 1, int(a[2]))
        last = dt.date(year, MONTHS.index(b[1]) + 1, int(b[2]))
        if last < first:
            last = last.replace(year=year + 1)
        airports, j = [], i + 3
        if j < len(lines) and lines[j].startswith("Nearest airport"):
            j += 1
            while j < len(lines) and re.fullmatch(r"[A-Z]{3}", lines[j]):
                airports.append(lines[j])
                j += 1
        city = lines[i + 2][:40]
        found[(first, city)] = {"city": city, "first": str(first), "last": str(last), "airports": airports}
    return [found[k] for k in sorted(found)]


def page_text():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto("https://samagams.org/", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3000)
        text = page.inner_text("body")
        browser.close()
    return text


def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {"samagams": []}
    today = str(dt.date.today())
    samagams = parse(page_text())
    upcoming = sum(s["last"] >= today for s in samagams)
    before = sum(s["last"] >= today for s in old["samagams"])
    # A page that lost over half of its dates was probably not read right: keep the old list and fail loudly.
    if not upcoming or upcoming * 2 < before:
        raise SystemExit(f"samagams.org shows {upcoming} upcoming samagams, {before} before. Old list kept.")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"checked": today, "samagams": samagams}, indent=1) + "\n")
    print(f"{upcoming} upcoming samagams on samagams.org")


if __name__ == "__main__":
    main()
