"""Collect evidence from a bounded set of approved HTML pages."""

import asyncio
import csv
import hashlib
import io
import os
import re
from html.parser import HTMLParser

from packages.core import Tool, patterns, register

from .sources import page, verify_page


class Evidence(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tag = None
        self.fields = {"title": [], "h1": []}

    def handle_starttag(self, tag, attrs):
        if tag in self.fields:
            self.tag = tag

    def handle_endtag(self, tag):
        if tag == self.tag:
            self.tag = None

    def handle_data(self, data):
        if self.tag:
            self.fields[self.tag].append(data)

    def cell(self, key):
        text = " ".join(" ".join(self.fields[key]).split())[:512]
        return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def urls(value):
    return list(
        dict.fromkeys(line.strip() for line in value.splitlines() if line.strip())
    )


columns = ["URL", "Title", "Heading", "SHA256"]


async def collect(value):
    targets = urls(value)
    if not 1 <= len(targets) <= 100 or not set(targets) <= set(
        os.getenv("VYOM_PAGES", "").split(",")
    ):
        raise ValueError("All pages must be approved")
    limit = asyncio.Semaphore(5)

    async def extract(url):
        async with limit:
            doc = await page(url)
        if not verify_page(url, doc):
            raise ValueError("Missing HTML evidence")
        parser = Evidence()
        parser.feed(doc)
        parser.close()
        return [
            url,
            parser.cell("title"),
            parser.cell("h1"),
            hashlib.sha256(doc.encode()).hexdigest(),
        ]

    async with asyncio.TaskGroup() as group:
        jobs = [group.create_task(extract(url)) for url in targets]
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(columns)
    writer.writerows(j.result() for j in jobs)
    return stream.getvalue()


def verify(value, out):
    header, *rows = csv.reader(io.StringIO(out))
    return (
        header == columns
        and [row[0] for row in rows] == urls(value)
        and all(
            len(row) == 4
            and (row[1] or row[2])
            and not any(cell.startswith(("=", "+", "-", "@")) for cell in row)
            and re.fullmatch("[0-9a-f]{64}", row[3])
            for row in rows
        )
    )


if os.getenv("VYOM_PAGES"):
    register("research", Tool(collect, verify, "network"))
    patterns["research"] = "research|spreadsheet"
