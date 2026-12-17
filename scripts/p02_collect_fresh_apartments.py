"""Collect a bounded file-only batch of public 999.md apartment sale candidates."""
import argparse
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.robotparser import RobotFileParser
from urllib.request import HTTPRedirectHandler, Request, build_opener

from p02_lightweight_experiment import BACKUP_SHA, digest, table_rows


CATALOG = "https://999.md/ru/list/real-estate/apartments-and-rooms"
ROBOTS = "https://999.md/robots.txt"
AGENT = "P02-apartment-research/1.0"
START = datetime.fromisoformat("2026-11-09T00:00:00+02:00")
END = datetime.fromisoformat("2026-11-16T00:00:00+02:00")
DETAIL_PATH = re.compile(r"/(?:ru|ro)/([0-9]{5,12})/?")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}
FIELDS = {"тип предложения", "тип", "количество комнат", "общая площадь", "этаж",
          "количество этажей", "год постройки"}


@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)
    block: str | None = None

    def direct(self):
        return clean(" ".join(item for item in self.children if isinstance(item, str)))

    def text(self):
        return clean(" ".join(item if isinstance(item, str) else item.text() for item in self.children))


def clean(text):
    return " ".join(text.split())


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.stack = [Node("document")]
        self.nodes = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        node = Node(tag, attributes, block=attributes.get("data-block") or self.stack[-1].block)
        self.stack[-1].children.append(node)
        self.nodes.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if self.stack[-1].tag not in {"script", "style"}:
            self.stack[-1].children.append(data)


def catalogue_ids(html):
    ids = {}
    for node in Page(html).nodes:
        if node.tag != "a":
            continue
        link = urlsplit(node.attrs.get("href") or "")
        match = DETAIL_PATH.fullmatch(link.path)
        if match and (not link.netloc or (link.scheme == "https" and link.netloc == "999.md")):
            ids.setdefault(match[1], None)
    return list(ids)


def numeric(value, low, high, integer=False):
    match = re.match(r"^[−-]?[0-9]+(?:[.,][0-9]+)?", value or "")
    if not match:
        return None
    number = Decimal(match[0].replace("−", "-").replace(",", "."))
    if not low <= number <= high or (integer and number != number.to_integral_value()):
        return None
    return int(number) if integer else float(number)


def parse_detail(html):
    page = Page(html)
    metas, fields = {}, {}
    lat_lon = None
    for node in page.nodes:
        attrs = node.attrs
        if node.tag == "meta":
            metas.setdefault(attrs.get("property") or attrs.get("name"), attrs.get("content") or "")
        elif node.tag == "a" and node.block == "map" and lat_lon is None:
            query = parse_qs(urlsplit(attrs.get("href") or "").query)
            if "map_lat" in query and "map_lon" in query:
                lat_lon = (query["map_lat"][0], query["map_lon"][0])
        children = [item for item in node.children if isinstance(item, Node)]
        if not children or node.tag not in {"li", "div", "p", "span"}:
            continue
        label = node.direct().removesuffix(":").strip().casefold()
        if label in FIELDS:
            fields.setdefault(label, children[-1].text())
        if node.block == "features" and node.tag == "li" and len(children) >= 2:
            key = next((child for child in children
                        if any(token in (child.attrs.get("class") or "") for token in ("key", "label"))), children[0])
            label = key.text().casefold()
            if label in FIELDS:
                fields.setdefault(label, children[-1].text())
    if fields.get("тип предложения", "").casefold() not in {"продам", "продаю", "продажа"}:
        return "not_explicit_sale", None
    type_hint = (fields.get("тип") or fields.get("количество комнат") or metas.get("og:title", "")).casefold()
    if re.fullmatch(r"[0-9]+", type_hint):
        type_hint = metas.get("og:title", "").casefold()
    if not re.search(r"\bквартир[аыуе]\b", type_hint):
        return "not_explicit_apartment", None
    if metas.get("product:price:currency") != "EUR":
        return "not_direct_eur", None
    try:
        price = Decimal(metas.get("product:price:amount", ""))
        if not price.is_finite() or not 5000 <= price <= 1_000_000:
            return "invalid_price", None
    except InvalidOperation:
        return "invalid_price", None
    geo_meta = re.split(r"[,;]", metas.get("geo.position", ""))
    if len(geo_meta) == 2:
        lat_lon = tuple(part.strip() for part in geo_meta)
    latitude, longitude = (None, None) if lat_lon is None else (
        numeric(lat_lon[0], 45.4, 48.6), numeric(lat_lon[1], 26.5, 30.3))
    area = numeric(fields.get("общая площадь"), 12, 350)
    rooms = numeric(fields.get("количество комнат"), 1, 12, integer=True)
    if None in (latitude, longitude, area, rooms):
        return "missing_required_features", None
    return "staged", {
        "target_eur": float(price), "total_area_m2": area, "rooms": rooms,
        "floor": numeric(fields.get("этаж"), -3, 70, integer=True),
        "floors_total": numeric(fields.get("количество этажей"), 1, 80, integer=True),
        "construction_year": numeric(fields.get("год постройки"), 1850, 2026, integer=True),
        "geo_lat_cell": math.floor(latitude * 50), "geo_lon_cell": math.floor(longitude * 50),
    }


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_text(opener, url, content_type, limit):
    request = Request(url, headers={"User-Agent": AGENT, "Accept": content_type})
    with opener.open(request, timeout=10) as response:
        if response.headers.get_content_type() != content_type:
            raise ValueError("Unexpected content type")
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError("Response exceeds size cap")
        return body.decode(response.headers.get_content_charset() or "utf-8", errors="strict")


def permitted_fetch(opener, text):
    robots = RobotFileParser(ROBOTS)
    robots.parse(text.splitlines())

    def fetch(url):
        if not robots.can_fetch(AGENT, url):
            raise ValueError("Public path disallowed by robots.txt")
        return get_text(opener, url, "text/html", 4 * 1024 * 1024)

    return fetch


def check_window(now):
    if not START <= now < END:
        raise ValueError("Outside collection window 2026-11-09 through 2026-11-15 Europe/Bucharest")


def prior_ids(restore, backup):
    if digest(backup) != BACKUP_SHA:
        raise ValueError("Unexpected prior backup hash")
    keys = ("source", "property_type", "source_listing_id")
    return {
        row["source_listing_id"] for row in table_rows(restore, backup, "property_listing", keys)
        if row["source"] == "SOURCE_999_MD" and row["property_type"] == "APARTMENT"
    }


def collect(fetch, prior, seen, limit, clock, pause):
    check_window(clock())
    ids = catalogue_ids(fetch(CATALOG))
    if not ids:
        raise ValueError("No public detail links found in catalog")
    counts = Counter(catalogue_ids=len(ids))
    rows = []
    stopped = None
    for listing in [item for item in ids if item not in prior and item not in seen][:limit]:
        pause(2)
        now = clock()
        if not START <= now < END:
            stopped = "window_closed"
            break
        counts["detail_requests"] += 1
        try:
            html = fetch(f"https://999.md/ru/{listing}")
        except HTTPError as exc:
            if exc.code in {404, 410}:
                counts["unavailable_detail"] += 1
                continue
            stopped = f"http_{exc.code}"
            break
        except (OSError, ValueError):
            stopped = "detail_transport_or_content_error"
            break
        status, parsed = parse_detail(html)
        counts[status] += 1
        if parsed:
            rows.append({"source_id": listing, "observed_at_utc": now.isoformat(),
                         "identity_review": "PENDING", **parsed})
    counts["known_prior"] = sum(item in prior for item in ids)
    counts["already_staged"] = sum(item in seen for item in ids if item not in prior)
    return {"status": "STOPPED" if stopped else "COLLECTED_PENDING_RECONCILIATION",
            "stop_reason": stopped, "counts": dict(counts), "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--pg-restore", type=Path, required=True)
    parser.add_argument("--limit", type=int, choices=range(1, 31), default=15)
    args = parser.parse_args()
    clock = lambda: datetime.now(timezone.utc)
    try:
        check_window(clock())
    except ValueError as exc:
        parser.error(str(exc))
    prior = prior_ids(args.pg_restore, args.backup)
    root = Path(__file__).resolve().parents[1] / "runtime/exports/p02-fresh-pilot-intake"
    root.mkdir(parents=True, exist_ok=True)
    seen = {row["source_id"] for path in root.glob("batch-*.json")
            for row in json.loads(path.read_text(encoding="utf-8"))["rows"]}
    opener = build_opener(NoRedirect)
    check_window(clock())
    fetch = permitted_fetch(opener, get_text(opener, ROBOTS, "text/plain", 64 * 1024))
    time.sleep(2)
    report = collect(fetch, prior, seen, args.limit, clock, time.sleep)
    report["prior_backup_sha256"] = BACKUP_SHA
    report["catalogue_url"] = CATALOG
    path = root / f"batch-{clock().strftime('%Y%m%dT%H%M%S%fZ')}.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print(json.dumps({"batch": str(path), **{k: v for k, v in report.items() if k != "rows"}}))
    if report["stop_reason"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
