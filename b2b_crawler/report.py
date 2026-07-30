"""Render crawl results as markdown, CSV, or JSON."""

import csv
import json
from io import StringIO


def to_markdown(assets):
    if not assets:
        return "No new white papers, ebooks, or reports found in the lookback window."

    lines = ["| Company | Type | Title | Published | URL |", "| --- | --- | --- | --- | --- |"]
    for asset in sorted(assets, key=lambda a: (a.company, a.published_at or "")):
        published = asset.published_at.isoformat() if asset.published_at else "unknown"
        title = asset.title.replace("|", "\\|")
        lines.append(f"| {asset.company} | {asset.asset_type} | {title} | {published} | {asset.url} |")
    return "\n".join(lines)


def to_csv(assets):
    buf = StringIO()
    writer = csv.DictWriter(
        buf, fieldnames=["company", "title", "url", "asset_type", "published_at", "source"]
    )
    writer.writeheader()
    for asset in assets:
        writer.writerow(asset.to_dict())
    return buf.getvalue()


def to_json(assets):
    return json.dumps([asset.to_dict() for asset in assets], indent=2)


FORMATTERS = {"markdown": to_markdown, "csv": to_csv, "json": to_json}
