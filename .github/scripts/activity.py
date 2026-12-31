"""Generate a rolling year of GitHub contribution cells using only the standard library."""
from bisect import bisect_right
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys


def calendar(rows, start):
    days = []
    for offset, row in enumerate(sorted(rows, key=lambda row: row["date"])):
        day = date.fromisoformat(row["date"])
        count = row["contributionCount"]
        if day != start + timedelta(days=offset) or type(count) is not int or count < 0:
            raise ValueError(f"Unexpected contribution data on {day}")
        days.append((day, count))
    if len(days) != 365:
        raise ValueError(f"Expected 365 days, received {len(days)}")
    return days


def fetch(login, end):
    start = end - timedelta(days=364)
    query = """query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar { weeks { contributionDays { date contributionCount } } }
        }
      }
    }"""
    result = subprocess.check_output([
        "gh", "api", "graphql", "-f", "query=" + query, "-f", "login=" + login,
        "-f", f"from={start}T00:00:00Z", "-f", f"to={end}T23:59:59Z",
    ])
    data = json.loads(result)["data"]["user"]["contributionsCollection"]
    weeks = data["contributionCalendar"]["weeks"]
    return calendar([d for week in weeks for d in week["contributionDays"]], start)


def render(days, *, dark, compact):
    colors = (("#202a35", "#006b65", "#02bb85", "#55f4a0", "#d5ff71") if dark else
              ("#e9eef2", "#2ec99b", "#00865d", "#00473e", "#071c2a"))
    ink, muted = ("#f0f6fc", "#acbbc9") if dark else ("#1f2328", "#526375")
    columns, width, height = (27, 512, 432) if compact else (53, 954, 211)
    total = sum(n for _, n in days)
    active = sum(n > 0 for _, n in days)
    first, last = days[0][0], days[-1][0]
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" font-family="Arial, Helvetica, sans-serif">',
        f'<title>{total:,} contributions on {active} active days, {first} to {last}</title>',
        '<desc>Daily GitHub contributions, including backfilled commits. '
        'Custom scale: 0, 1, 2, 3–4, 5 or more.</desc>',
    ]

    def label(x, y, value, *, size=15, bold=False, align="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" '
                   f'font-weight="{700 if bold else 400}" fill="{ink if bold else muted}">{value}</text>')

    label(2, 23, f"{total:,} contributions", size=19, bold=True)
    label(width - 3 if compact else 223, 23, f"{active} active days",
          size=16, align="end" if compact else "start")
    legend_x, legend_y = (4, 383) if compact else (width - 343, 10)
    label(legend_x, legend_y + 13, "Per day", size=16)
    for i, name in enumerate(("0", "1", "2", "3–4", "5+")):
        x = legend_x + 73 + i * 51 + (17 if i == 4 else 0)
        svg.append(f'<rect x="{x}" y="{legend_y}" width="14" height="14" rx="3" fill="{colors[i]}"/>')
        label(x + 20, legend_y + 13, name, size=16)

    # Sunday starts each column. The compact version wraps at a whole week.
    offset = (first.weekday() + 1) % 7
    for band in range(2 if compact else 1):
        for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
            label(2, 74 + band * 170 + row * 17, name)
    for i, (day, count) in enumerate(days):
        week, row = divmod(i + offset, 7)
        band, column = divmod(week, columns)
        x, top = 51 + column * 17, 62 + band * 170
        if day.day == 1:
            if compact and not band and column >= columns - 2:
                label(51, top + 170 - 12, day.strftime("%b"))
            elif column < columns - 1 or x + 32 <= width:
                label(x, top - 12, day.strftime("%b"))
        fill = colors[bisect_right((1, 2, 3, 5), count)]
        svg.append(f'<rect data-date="{day}" x="{x}" y="{top + 17 * row}" '
                   f'width="14" height="14" rx="3" fill="{fill}"><title>{day} · {count}</title></rect>')
    label(4 if compact else 51, height - 7, "Last 365 days · Includes backfilled commits", size=14)
    label(width - 3, height - 7, last.isoformat(), align="end", size=15)
    return "\n".join(svg + ["</svg>", ""])


if __name__ == "__main__":
    days = fetch(sys.argv[1], datetime.now(timezone.utc).date())
    output = Path("dist")
    output.mkdir(exist_ok=True)
    for theme in ("light", "dark"):
        for suffix in ("", "-compact"):
            path = output / f"activity{suffix}-{theme}.svg"
            path.write_text(render(days, dark=theme == "dark", compact=bool(suffix)), encoding="utf-8")
