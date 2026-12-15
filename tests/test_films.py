"""Run with python -m unittest discover -s tests -v."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

class FilmDeliveryTests(unittest.TestCase):
    def test_container_ships_films(self):
        dockerfile = (ROOT / 'Dockerfile').read_text()
        self.assertIn('COPY films/ /usr/share/caddy/films/', dockerfile)

    def _sections(self):
        from html.parser import HTMLParser
        class Sections(HTMLParser):
            def __init__(self):
                super().__init__(); self.sections = []; self.current = None
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag in ('section', 'header'):
                    self.current = {'id': attrs.get('id'), 'class': attrs.get('class', ''), 'films': []}
                    self.sections.append(self.current)
                elif tag == 'video' and self.current is not None:
                    self.current['films'].append(attrs.get('poster'))
            def handle_endtag(self, tag):
                if tag in ('section', 'header'): self.current = None
        parser = Sections(); parser.feed((ROOT / 'index.html').read_text(encoding='utf-8'))
        return parser.sections

    def test_seasons_sit_behind_their_sections(self):
        sections = {s['id']: s for s in self._sections()}
        self.assertEqual(sections['top']['films'], ['films/morning-frame.jpg'])
        self.assertEqual(sections['diagnosis']['films'], ['films/spring.jpg'])
        self.assertEqual(sections['board']['films'], ['films/summer.jpg'])
        self.assertEqual(sections['method']['films'], ['films/autumn.jpg'])
        self.assertEqual(sections['contact']['films'], ['films/night.jpg'])
        for paper in ('executives', 'plan-example'):
            self.assertEqual(sections[paper]['films'], [])
            self.assertIn('section--paper-soft', sections[paper]['class'])

    def test_no_two_films_back_to_back(self):
        films = [bool(s['films']) for s in self._sections()]
        for a, b in zip(films, films[1:]):
            self.assertFalse(a and b, 'two film sections touch: off-white breathing space is missing')

    def test_plan_example_is_off_white_and_still(self):
        html = (ROOT / 'index.html').read_text(encoding='utf-8')
        self.assertIn('class="section section--paper-soft" id="plan-example"', html)
        example = html.split('id="plan-example"', 1)[1].split('</section>', 1)[0]
        self.assertIn('Your AI plan, written down', example)
        self.assertNotIn('<video', example)

    def test_no_visible_film_control(self):
        from html.parser import HTMLParser
        class Controls(HTMLParser):
            def __init__(self):
                super().__init__(); self.film_controls = []
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if attrs.get('id') == 'filmToggle' or (tag == 'video' and 'controls' in attrs):
                    self.film_controls.append(attrs)
        parser = Controls(); parser.feed((ROOT / 'index.html').read_text(encoding='utf-8'))
        self.assertEqual(parser.film_controls, [])

    def test_every_film_has_mp4_fallback_and_poster(self):
        from html.parser import HTMLParser
        class Videos(HTMLParser):
            def __init__(self):
                super().__init__(); self.videos = []; self.current = None
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == 'video':
                    self.current = {'attrs': attrs, 'sources': []}
                    self.videos.append(self.current)
                elif tag == 'source' and self.current is not None:
                    self.current['sources'].append(attrs)
            def handle_endtag(self, tag):
                if tag == 'video': self.current = None
        parser = Videos(); parser.feed((ROOT / 'index.html').read_text(encoding='utf-8'))
        self.assertEqual(len(parser.videos), 5)
        for video in parser.videos:
            self.assertIn('poster', video['attrs'])
            if video['attrs']['poster'] in ('films/autumn.jpg', 'films/spring.jpg', 'films/summer.jpg'):
                self.assertEqual(video['attrs'].get('data-playback-rate'), '0.5')
            self.assertTrue((ROOT / video['attrs']['poster']).is_file())
            self.assertTrue(any(s.get('type') == 'video/mp4' for s in video['sources']))
            for source in video['sources']:
                self.assertTrue((ROOT / source['data-src']).is_file())

if __name__ == '__main__':
    unittest.main()
