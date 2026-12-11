"""Cache the law.go.kr decision inventory and the bodies in its outcome index.

Run from the repository root with `python3 scripts/ccourt_fetch.py`. The DRF
list omits outcomes. Join its serials to the public 종국결과 search on law.go.kr,
which indexes mixed decisions under each of their outcomes. Use --decision to
fetch a known supplemental serial and --body-query to audit the outcome index
with a DRF full-text query. All source responses stay under data/ccourt/.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from law_api import BASE, ROOT, as_list, oc

CACHE = ROOT / "data" / "ccourt"
REF_DATE = "20261210"
SITE = "https://www.law.go.kr"
COURT_SEARCH = "https://isearch.ccourt.go.kr/api/index/searcher/categorySearch"
COURT_VIEW = "https://isearch.ccourt.go.kr/api/index/searcher/view"
COURT_LEDGER = "https://opendata.ccourt.go.kr/opendataView/CourtStatistics/getVioconstitDecsnLawSttusAjax"
DECISION_ID = "헌재결정례일련번호"
OUTCOME_CODES = "430301,430302,430303,430304"
OUTCOME_LABELS = {"위헌", "헌법불합치", "헌법불일치", "한정위헌", "한정합헌"}
DRF_PAGE_SIZE = 100
OUTCOME_PAGE_SIZE = 150
REQUEST_INTERVAL = 0.27
# These published DRF records lack an order. A case-number and date check
# confirmed the Constitutional Court has the full decisions, both 합헌.
ORDER_SUPPLEMENTS = {"135294": "94헌가7", "145760": "2017헌바59"}
CASE_ROW = re.compile(
    r'<td class="tit">\s*<a[^>]*detcView\(\'(\d+)\',\'[YN]\'\)[^>]*>'
    r'(.*?)</a>', re.S,
)
OUTCOME_CELL = re.compile(r'<span>\s*\[([^<]+)\]</span>')
SITE_TOTAL = re.compile(r'<p class="total">\s*총\s*<span>([\d,]+)</span>\s*건')
CASE_NUMBER = re.compile(r"(\d{2,4})\s*헌\s*([가나다라마바사아])\s*(\d+)")
ORDER_HEADING = re.compile(r"[【\[〔〈<]\s*(?:주\s*문|主\s*文)\s*[】\]\[〕〉>]|(?:주|主)[ \t\u3000]{2,}(?:문|文)|(?m:^\s*주문\s*$)")
REASON_HEADING = re.compile(r"[【\[〔〈<]\s*(?:이\s*유|理\s*由)\s*[】\]〕〉>]|(?:이|理)[ \t\u3000]{2,}(?:유|由)|(?m:^\s*이유\s*$)")


def write_json(path: Path, payload) -> None:
    write_cache(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def write_cache(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(payload)
            f.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class Client:
    def __init__(self, *, offline: bool = False) -> None:
        self.key = "" if offline else oc()
        self.offline = offline
        self._lock = threading.Lock()
        self._next_request = 0.0

    def _request_slot(self) -> None:
        with self._lock:
            time.sleep(max(0.0, self._next_request - time.monotonic()))
            self._next_request = time.monotonic() + REQUEST_INTERVAL

    def cached(self, path: Path, url: str, parse, *, form: dict | None = None):
        if path.is_file():
            return parse(path.read_text(encoding="utf-8"))
        if self.offline:
            raise FileNotFoundError(path)

        data = urlencode(form).encode() if form is not None else None
        request = Request(url, data=data, headers={"User-Agent": "krlaw-research/0.1"})
        for attempt in range(4):
            self._request_slot()
            try:
                with urlopen(request, timeout=45) as response:
                    body = response.read().decode("utf-8-sig")
                # A source may echo its query in links. Keep the credential out
                # of the cache and keep the original source text everywhere else.
                body = re.sub(
                    rf"(?i)(\bOC=)(?:{re.escape(self.key)}|{re.escape(quote(self.key, safe=''))})(?=[&\s\"'<>]|$)",
                    r"\1***", body,
                )
                result = parse(body)
            except (OSError, URLError, ValueError, KeyError) as exc:
                error = f"HTTP {exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__
                if isinstance(exc, HTTPError) and exc.code in (401, 403, 404):
                    break
                time.sleep(2 ** attempt)
            else:
                write_cache(path, body)
                return result
        # Exception messages from urllib can print the key-bearing request URL.
        raise RuntimeError(f"Could not cache {path.relative_to(CACHE)} ({error})") from None

    def drf(self, path: Path, endpoint: str, root: str, **params):
        def parse(body: str):
            result = json.loads(body)[root]
            if str(result.get("resultCode", "00")) != "00":
                raise ValueError("DRF did not return success")
            return result

        query = urlencode({"OC": self.key, "type": "JSON", **params})
        return self.cached(path, f"{BASE}{endpoint}?{query}", parse)

    def public(self, path: Path, endpoint: str, parse, **params):
        query = urlencode(params)
        return self.cached(path, f"{SITE}{endpoint}?{query}", parse)

    def decision(self, serial: str) -> dict:
        body = self.drf(
            CACHE / "decisions" / f"{serial}.json", "lawService.do", "DetcService",
            target="detc", ID=serial,
        )
        if str(body[DECISION_ID]) != serial:
            raise ValueError(f"Mismatched decision body for {serial}")
        return body

    def court_decision(self, doc_id: str) -> dict:
        def parse(body: str):
            data = json.loads(body)["returnObject"]["00"]
            if not data.get("content"):
                raise ValueError("Missing decision text")
            return data

        field = "docId" if "_" in doc_id else "eventNo"
        query = urlencode({"idx": "00", field: doc_id, "keyword": "",
                           "reSearch": '{"flag":"false","reKeyword":""}', "keywordRelationList": "[]"})
        return self.cached(CACHE / "court_decisions" / f"{doc_id}.json", f"{COURT_VIEW}?{query}", parse)

    def history_page(self, act: str, page: int, *, promulgated: str = "", number: str = "") -> list[dict]:
        def parse(body: str):
            rows = []
            for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S):
                cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
                if len(cells) < 8:
                    continue
                link = re.search(r"MST=(\d+)", cells[1])
                if link is None:
                    continue
                fields = [unescape(re.sub(r"<[^>]+>", "", cell)).strip() for cell in cells]
                no = re.search(r"\d+", fields[5])
                rows.append({"mst": link[1], "name": fields[1], "kind": fields[4], "amendment_kind": fields[3],
                             "number": no[0].lstrip("0") if no else "",
                             "promulgated": decision_date(fields[6]), "effective": decision_date(fields[7])})
            if not rows and '<input type="hidden" id="query"' not in body:
                raise ValueError("Missing law history response")
            return rows

        if promulgated and number:
            key = f"promulgation-{promulgated}-{number}"
            search = {"date": promulgated, "nb": number, "knd": "A0002"}
        else:
            key = hashlib.sha256(act.encode()).hexdigest()[:16]
            search = {"query": f'"{act}"'}
        query = urlencode({"OC": self.key, "target": "lsHistory", "type": "HTML",
                           "display": DRF_PAGE_SIZE, "page": page, "sort": "efdes", **search})
        return self.cached(CACHE / "history" / key / f"{page:03d}.html", f"{BASE}lawSearch.do?{query}", parse)

    def law_version(self, mst: str, effective: str) -> dict:
        return self.drf(CACHE / "versions" / f"{mst}-{effective}.json", "lawService.do", "법령",
                        target="eflaw", MST=mst, efYd=effective)


def drf_index(client: Client, pool: ThreadPoolExecutor, query: str = "") -> list[dict]:
    name = hashlib.sha256(query.encode()).hexdigest()[:16] if query else "all"
    directory = CACHE / "listing" / name
    search = {"search": 2, "query": query} if query else {}

    def page(number: int) -> dict:
        return client.drf(
            directory / f"{number:04d}.json", "lawSearch.do", "DetcSearch",
            target="detc", page=number, display=DRF_PAGE_SIZE, sort="nasc", **search,
        )

    first = page(1)
    total = int(first["totalCnt"])
    pages = (total + DRF_PAGE_SIZE - 1) // DRF_PAGE_SIZE
    index = []
    for number, page_data in enumerate([first, *pool.map(page, range(2, pages + 1))], 1):
        if int(page_data["page"]) != number or int(page_data["totalCnt"]) != total:
            raise ValueError(f"DRF inventory changed on page {number}")
        index.extend(as_list(page_data.get("Detc")))
    if len(index) != total or len({r[DECISION_ID] for r in index}) != total:
        raise ValueError("DRF inventory contains missing or repeated decision serials")
    if query:
        write_json(directory / "selection.json", {"query": query, "ids": [r[DECISION_ID] for r in index]})
    else:
        write_json(CACHE / "index.json", index)
    return index


def outcome_index(client: Client, pool: ThreadPoolExecutor) -> dict[str, list[str]]:
    def parse(body: str):
        count = SITE_TOTAL.search(body)
        if count is None:
            raise ValueError("Missing public outcome index count")
        total = int(count[1].replace(",", ""))
        rows = []
        for serial, cell in CASE_ROW.findall(body):
            label = OUTCOME_CELL.search(cell)
            if label is None:
                continue
            outcomes = sorted({v.strip() for v in unescape(label[1]).split(",")} & OUTCOME_LABELS)
            if outcomes:
                rows.append((serial, outcomes))
        return total, rows

    def page(number: int):
        return client.public(
            CACHE / "outcomes" / f"{number:03d}.html", "/LSW/detcSc.do", parse,
            menuId=7, subMenuId=49, tabMenuId=225, edRltCd=OUTCOME_CODES,
            outmax=OUTCOME_PAGE_SIZE, pg=number,
        )

    total, first = page(1)
    pages = (total + OUTCOME_PAGE_SIZE - 1) // OUTCOME_PAGE_SIZE
    outcomes = dict(first)
    for page_total, rows in pool.map(page, range(2, pages + 1)):
        if page_total != total:
            raise ValueError("Public outcome index changed during pagination")
        outcomes.update(rows)
    if len(outcomes) != total:
        raise ValueError(f"Public outcome index reported {total}, extracted {len(outcomes)}")
    write_json(CACHE / "outcomes.json", outcomes)
    return outcomes


class LedgerTable(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self.row: list[str] = []
        self.cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag == "td":
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None:
            self.row.append("".join(self.cell).strip())
            self.cell = None
        elif tag == "tr" and self.row:
            self.rows.append(self.row)


def case_numbers(value: str) -> list[str]:
    return [f"{1900 + int(year) if len(year) == 2 else int(year)}헌{kind}{int(number)}"
            for year, kind, number in CASE_NUMBER.findall(value)]


def decision_date(value: str) -> str:
    if re.fullmatch(r"\d{8}", value):
        return value
    numbers = re.findall(r"\d+", value)
    if len(numbers) != 3:
        return ""
    year, month, day = map(int, numbers)
    return f"{year:04d}{month:02d}{day:02d}"


def extract_order(raw: str) -> str:
    heading = ORDER_HEADING.search(raw)
    if heading is None:
        return ""
    reason = REASON_HEADING.search(raw, heading.end())
    return raw[heading.end():reason.start()].strip() if reason else ""


def court_indexes(client: Client) -> tuple[list[dict], list[list[str]]]:
    def parse_catalog(body: str) -> list[dict]:
        result = json.loads(body)
        rows = result["returnObject"]["resultList"]
        if not result["success"] or len({r["docId"] for r in rows}) != result["totalResultCount"]:
            raise ValueError("Incomplete Constitutional Court search response")
        return rows

    def parse_ledger(body: str) -> list[list[str]]:
        table = LedgerTable()
        table.feed(body)
        rows = [row for row in table.rows if len(row) == 6 and row[3] in OUTCOME_LABELS]
        if not rows or len(rows) == 1000:
            raise ValueError("Incomplete Constitutional Court statutes ledger")
        return rows

    catalog = client.cached(
        CACHE / "court_catalog.json", COURT_SEARCH, parse_catalog,
        form={"idx": "00", "offset": 1, "limit": 1000, "eventNobCode": "1,2,3,4,5,6,7,8",
              "justiceDepartCode": "1,2", "lev": "1,2,3", "endRstCode": "67,68,69,70",
              "reSearch": '{"flag":"false","reKeyword":""}', "keywordRelationList": "[]"},
    )
    query = urlencode({"year": REF_DATE[:4], "month": REF_DATE[4:6], "pageNo": 1, "numOfRows": 1000})
    ledger = client.cached(CACHE / "court_stat.html", f"{COURT_LEDGER}?{query}", parse_ledger)
    return catalog, ledger


def select_decisions(index: list[dict], outcomes: dict, catalog: list[dict], ledger: list[list[str]]) -> dict:
    by_case: dict[tuple[str, str], set[str]] = {}
    for row in index:
        for case in case_numbers(row["사건번호"]):
            key = (case, decision_date(row["종국일자"]))
            by_case.setdefault(key, set()).add(row[DECISION_ID])

    selected = {serial: {"law_go_kr_outcomes": labels} for serial, labels in outcomes.items()}
    court_only = {}
    aliases: dict[tuple[str, str], set[str]] = {}
    for row in catalog:
        cases = case_numbers(row["eventNo"] + " " + (row.get("eventNoAnnexSearch") or ""))
        serials = set().union(*(by_case.get((case, row["date"]), set()) for case in cases))
        if not serials:
            doc_id = row["docId"]
            court_only[doc_id] = {"cases": list(dict.fromkeys(cases)), "date": row["date"],
                                 "court_outcomes": [row["endRsta"]]}
            serials = {doc_id}
        for case in cases:
            aliases.setdefault((case, row["date"]), set()).update(serials)
        for serial in serials:
            if serial not in court_only:
                item = selected.setdefault(serial, {})
                item.setdefault("court_outcomes", []).append(row["endRsta"])
                item.setdefault("court_cases", []).extend(c for c in cases if c not in item.get("court_cases", []))
                item.setdefault("court_doc_id", row["docId"])

    unmatched_ledger = []
    for provision, number, day, label, *_ in ledger:
        cases = case_numbers(number)
        serials = set().union(*(by_case.get((case, day), set()) | aliases.get((case, day), set()) for case in cases))
        entry = {"provision": provision, "case": number, "date": day, "outcome": label}
        if not serials:
            unmatched_ledger.append(entry)
        for serial in serials:
            item = court_only[serial] if serial in court_only else selected.setdefault(serial, {})
            item.setdefault("ledger", []).append(entry)

    return {"decisions": selected, "court_only": court_only, "unmatched_ledger": unmatched_ledger,
            "drf_index_dates_missing": sum(not decision_date(r["종국일자"]) for r in index),
            "court_catalog_total": len(catalog), "court_ledger_total": len(ledger)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decision", action="append", default=[], type=lambda s: str(int(s)))
    parser.add_argument("--body-query", action="append", default=[])
    parser.add_argument("--index-only", action="store_true")
    args = parser.parse_args()
    client = Client()

    with ThreadPoolExecutor(max_workers=4) as pool:
        court_only = []
        if args.decision or args.body_query:
            serials = set(args.decision)
            for query in args.body_query:
                serials.update(row[DECISION_ID] for row in drf_index(client, pool, query))
        else:
            outcomes = outcome_index(client, pool)
            print(f"Outcome index: {len(outcomes)} decisions", flush=True)
            catalog, ledger = court_indexes(client)
            index = drf_index(client, pool)
            inventory = {r[DECISION_ID] for r in index}
            if missing := sorted(set(outcomes) - inventory):
                raise ValueError(f"Outcome index serials absent from DRF: {missing}")
            print(f"DRF inventory: {len(inventory)} decisions", flush=True)
            selection = select_decisions(index, outcomes, catalog, ledger)
            serials = set(selection["decisions"])
            court_only = sorted(selection["court_only"])
            write_json(CACHE / "selection.json", selection)
            print(f"Decision selection: {len(serials)} DRF serials", flush=True)

        if not args.index_only:
            missing_order = []
            for count, body in enumerate(pool.map(client.decision, sorted(serials, key=int, reverse=True)), 1):
                if count % 100 == 0 or count == len(serials):
                    print(f"Decision bodies: {count}/{len(serials)}", flush=True)
                if not args.decision and not args.body_query and not extract_order(body.get("전문", "")):
                    missing_order.append(body)
            for body in missing_order:
                doc = selection["decisions"][body[DECISION_ID]]
                fallback = doc.get("court_doc_id") or ORDER_SUPPLEMENTS.get(body[DECISION_ID])
                if fallback:
                    source = client.court_decision(fallback)
                    day = decision_date(body["종국일자"])
                    if day and day != source["date"]:
                        raise ValueError(f"Fallback decision date differs for {body[DECISION_ID]}")
                    doc["order_fallback"] = fallback
            for _ in pool.map(client.court_decision, court_only):
                pass
            if court_only:
                print(f"Court-only decision bodies: {len(court_only)}", flush=True)
            if not args.decision and not args.body_query:
                write_json(CACHE / "selection.json", selection)


if __name__ == "__main__":
    main()
