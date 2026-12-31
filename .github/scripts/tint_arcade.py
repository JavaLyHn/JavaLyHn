"""Recolor just the animated day cells of the profile's existing flight graph."""
from bisect import bisect_right
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


COLORS = ('transparent', '#baedbf', '#6dc074', '#53a258', '#2d6230')
THRESHOLDS = (1, 2, 3, 5)
WEEKS = 53


def calendar(weeks):
    days = {}
    for week in weeks:
        for row in week['contributionDays']:
            day = date.fromisoformat(row['date'])
            count = row['contributionCount']
            if day in days or type(count) is not int or count < 0:
                raise ValueError(f'Invalid contribution data for {day}')
            days[day] = count
    if not days:
        raise ValueError('Empty GitHub calendar')
    return days


def shade(count):
    if type(count) is not int or count < 0:
        raise ValueError('Invalid contribution count')
    return COLORS[bisect_right(THRESHOLDS, count)]


def hit_colors(values, count):
    frames = values.split(';')
    initial = shade(count)
    if (initial == 'transparent') != (frames[0] == 'transparent'):
        raise ValueError('Calendar and animation disagree about an active day')
    # The renderer can give a cell several lives. Preserve every hit and
    # the original destruction frame, including a duplicate end keyframe.
    level = COLORS.index(initial)
    result = []
    for i, frame in enumerate(frames):
        if i and frame != frames[i - 1]:
            level = max(1, level - 1)
        result.append('transparent' if frame == 'transparent' else COLORS[level])
    return ';'.join(result)


def recolor(root, days, today):
    # The upstream renderer uses Sunday columns and UTC day boundaries.
    end = max(today, max(days))
    start = end - timedelta(weeks=WEEKS - 1, days=(end.weekday() + 1) % 7)
    seen = set()
    for cell in root.findall('{*}rect'):
        animation = cell.find("{*}animate[@attributeName='fill']")
        if animation is None:
            continue
        # 20px cells on a 22px pitch, below the 15px month labels.
        week, dx = divmod(int(cell.attrib['x']), 22)
        row, dy = divmod(int(cell.attrib['y']) - 15, 22)
        if dx or dy or not (0 <= week < WEEKS and 0 <= row < 7):
            raise ValueError('Unexpected contribution grid layout')
        day = start + timedelta(weeks=week, days=row)
        if day in seen:
            raise ValueError(f'Duplicate grid cell for {day}')
        seen.add(day)
        values = hit_colors(animation.attrib['values'], days.get(day, 0))
        animation.set('values', values)
        cell.set('fill', values.split(';', 1)[0])  # fallback for static SVG viewers
    if len(seen) != WEEKS * 7:
        raise ValueError('Incomplete contribution grid')


def render(folder, days, today):
    ET.register_namespace('', 'http://www.w3.org/2000/svg')
    for suffix in ('', '-dark'):
        path = folder / f'galaga-contribution-graph{suffix}.svg'
        tree = ET.parse(path)
        root = tree.getroot()
        recolor(root, days, today)
        root.set('viewBox', f"0 0 {root.attrib['width']} {root.attrib['height']}")
        tree.write(path, encoding='utf-8')


if __name__ == '__main__':
    # Use the same default date window as the arcade generator.
    query = """query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar { weeks { contributionDays { date contributionCount } } }
        }
      }
    }"""
    response = subprocess.check_output([
        'gh', 'api', 'graphql', '-f', 'query=' + query, '-f', 'login=' + sys.argv[1],
    ])
    data = json.loads(response)['data']['user']['contributionsCollection']
    days = calendar(data['contributionCalendar']['weeks'])
    render(Path('dist'), days, datetime.now(timezone.utc).date())
    print(f'Applied fixed green shades to both animations ({len(days)} calendar days)')
