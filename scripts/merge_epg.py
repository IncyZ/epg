#!/usr/bin/env python3
"""Fetch and merge XMLTV sources into one validated guide.xml."""

from __future__ import annotations

import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

SOURCES = [
    # Existing combined/master guide (currently Canada); preserve all its data.
    "https://raw.githubusercontent.com/IncyZ/epg/main/guide.xml",
    # Supplemental Australian guide: 7plus, 9Now and 10Play FAST channels.
    "https://raw.githubusercontent.com/Eurotrasz/australia-epg/main/au_epg.xml",
]

OUTPUT = Path("guide.xml")
USER_AGENT = "IncyZ-Combined-EPG/1.0"


def fetch_xml(url: str) -> ET.Element:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise RuntimeError(f"Invalid XML from {url}: {exc}") from exc


def children_by_tag(root: ET.Element, tag: str):
    return [child for child in root if child.tag == tag]


def main() -> int:
    merged = ET.Element("tv", {
        "generator-info-name": "IncyZ combined XMLTV",
        "generator-info-url": "https://github.com/IncyZ/epg",
    })

    channel_map: dict[str, ET.Element] = {}
    programme_keys: set[tuple[str, str, str, str]] = set()
    channel_count = 0
    programme_count = 0

    for url in SOURCES:
        print(f"Fetching {url}", flush=True)
        root = fetch_xml(url)
        if root.tag != "tv":
            raise RuntimeError(f"Unexpected root element in {url}: {root.tag}")

        for channel in children_by_tag(root, "channel"):
            channel_id = channel.get("id")
            if not channel_id:
                continue
            if channel_id not in channel_map:
                channel_map[channel_id] = channel
                merged.append(channel)
                channel_count += 1
            # The first source wins on duplicate channel IDs. Later sources
            # still contribute programmes for that channel.

        for programme in children_by_tag(root, "programme"):
            channel = programme.get("channel", "")
            start = programme.get("start", "")
            stop = programme.get("stop", "")
            title = "".join(programme.findtext("title", default="") or "")
            key = (channel, start, stop, title)
            if key in programme_keys:
                continue
            programme_keys.add(key)
            merged.append(programme)
            programme_count += 1

    # Write atomically so a failed run cannot leave a truncated guide.
    temp = OUTPUT.with_suffix(".xml.tmp")
    ET.ElementTree(merged).write(
        temp, encoding="utf-8", xml_declaration=True
    )
    # Validate the exact bytes that will be published.
    ET.parse(temp)
    temp.replace(OUTPUT)

    print(
        f"Combined guide ready: {channel_count} unique channels, "
        f"{programme_count} programmes, {OUTPUT.stat().st_size} bytes",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"EPG build failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
