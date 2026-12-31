from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
import xml.etree.ElementTree as ET

import tint_arcade as tint


def sample():
    # Sunday first, spanning New Year. The last two days have no observations yet.
    start = date(2025, 12, 28)
    days = {start + timedelta(days=i): 0 for i in range(369)}
    for i, n in [(4, 1), (7, 2), (8, 3), (9, 4), (10, 5), (368, 77)]:
        days[start + timedelta(days=i)] = n
    root = ET.fromstring(
        '<svg xmlns="http://www.w3.org/2000/svg" width="1166" height="259">'
        '<rect width="100%" height="100%" fill="black"/><text>Jan</text>'
        '<circle fill="white"/><image><animateTransform values="0,1;1,1"/></image></svg>'
    )
    # Deliberately reverse XML order to check placement by grid coordinates.
    for i in reversed(range(371)):
        week, row = divmod(i, 7)
        cell = ET.SubElement(root, 'rect', x=str(week*22), y=str(15+row*22),
                             width='20', height='20', fill='transparent')
        first = '#9be9a8' if days.get(start + timedelta(days=i)) else 'transparent'
        ET.SubElement(cell, 'animate', attributeName='fill', values=first + ';transparent;transparent',
                      keyTimes='0;0.75;1', dur='120000ms')
    return root, days


class PaletteTest(TestCase):
    def test_graphql_dates_are_not_derived_from_list_offsets(self):
        rows = [{'date': '2026-01-02', 'contributionCount': 2},
                {'date': '2026-01-01', 'contributionCount': 1}]
        weights = tint.calendar([{'contributionDays': rows}])
        self.assertEqual(weights, {date(2026, 1, 1): 1, date(2026, 1, 2): 2})
        for invalid in ([], rows + rows, [dict(rows[0], contributionCount=True)]):
            with self.assertRaises(ValueError):
                tint.calendar([{'contributionDays': invalid}])

    def test_both_themes_keep_flight_motion_and_no_legend(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            root, days = sample()
            paths = [folder / ('galaga-contribution-graph' + s + '.svg') for s in ('', '-dark')]
            for path in paths:
                ET.ElementTree(root).write(path, encoding='utf-8')
            tint.render(folder, days, date(2026, 12, 31))
            for path in paths:
                out = ET.parse(path).getroot()
                self.assertEqual(out.get('viewBox'), '0 0 1166 259')
                self.assertEqual([t.text for t in out.findall('{*}text')], ['Jan'])
                self.assertEqual(out.find('{*}image/{*}animateTransform').get('values'), '0,1;1,1')
                self.assertEqual(len(out.findall('{*}rect')), 372)
                self.assertEqual(out[6].get('fill'), '#2d6230')

    def test_counts_use_reference_shades(self):
        colors = [tint.shade(n) for n in (0, 1, 2, 3, 4, 5, 94)]
        self.assertEqual(colors, ['transparent', '#baedbf', '#6dc074', '#53a258',
                                  '#53a258', '#2d6230', '#2d6230'])

    def test_hits_fade_without_changing_the_clear_frame(self):
        self.assertEqual(tint.hit_colors('#a;transparent;transparent', 4),
                         '#53a258;transparent;transparent')
        self.assertEqual(tint.hit_colors('#a;#b;#c;#d;transparent', 9),
                         '#2d6230;#53a258;#6dc074;#baedbf;transparent')
        self.assertEqual(tint.hit_colors('#a;#a', 5), '#2d6230;#2d6230')
        self.assertEqual(tint.hit_colors('transparent;transparent', 0), 'transparent;transparent')

    def test_sunday_columns_and_year_rollover_leave_the_scene_intact(self):
        root, days = sample()
        old = [ET.tostring(e) for e in root[:4]]
        tint.recolor(root, days, date(2026, 12, 31))
        self.assertEqual([ET.tostring(e) for e in root[:4]], old)
        self.assertEqual([e.text for e in root.findall('{*}text')], ['Jan'])
        for i, cell in enumerate(reversed(root[4:])):
            color = tint.shade(days.get(date(2025, 12, 28) + timedelta(days=i), 0))
            self.assertEqual(cell[0].get('values'), color + ';transparent;transparent')
            self.assertEqual(cell[0].get('keyTimes'), '0;0.75;1')
            self.assertEqual(cell[0].get('dur'), '120000ms')

    def test_unknown_grid_or_inconsistent_counts_fail_before_publish(self):
        for error in ('missing', 'shifted', 'overlap', 'mismatch', 'negative'):
            root, days = sample()
            if error == 'missing':
                root.remove(root[-1])
            elif error == 'shifted':
                root[-1].set('x', '1')
            elif error == 'overlap':
                root[-1].set('y', '37')
            elif error == 'mismatch':
                days[date(2026, 1, 1)] = 0
            else:
                days[date(2026, 1, 1)] = -1
            with self.subTest(error=error), self.assertRaises(ValueError):
                tint.recolor(root, days, date(2026, 12, 31))


if __name__ == '__main__':
    main()
