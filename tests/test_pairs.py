"""Check the published Thai pair recommendations and local, client-side selection."""
import json
import unittest
from importlib.util import find_spec
from pathlib import Path
from shutil import which

ROOT = Path(__file__).resolve().parents[1]
MENU = next((ROOT / 'plugins').glob('*/skills/workshop-2/assets/gallery/menu.html'))
HTML = MENU.read_text(encoding='utf-8')
CODES = 'ABCDEFGH'


class PairTests(unittest.TestCase):
    def test_unique_ideas(self):
        ideas, _ = json.JSONDecoder().raw_decode(HTML.split('const pairIdeas=', 1)[1])
        self.assertEqual(list(ideas), list(CODES))
        for base in CODES:
            self.assertEqual(len(ideas[base]), 8)
            for idea in ideas[base]:
                self.assertRegex(idea, '[ก-ฮ]')
        self.assertEqual(len({idea for row in ideas.values() for idea in row}), 64)

    @unittest.skipUnless(which('chromium') and find_spec('playwright'), 'Requires local Chromium and Playwright')
    def test_selection_offline(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as driver:
            browser = driver.chromium.launch(executable_path=which('chromium'), headless=True)
            page = browser.new_page(offline=True, viewport={'width': 375, 'height': 850})
            page.set_default_timeout(5000)
            page.set_content(HTML)
            self.assertFalse(page.locator('#pairs').evaluate('section => section.open'))
            page.evaluate("location.hash='pairs'")
            page.wait_for_selector('#pairAA')
            self.assertEqual(page.locator('#matrix button').count(), 64)
            self.assertEqual(page.locator('#voice option').count(), 19)
            self.assertEqual(page.input_value('#story'), 'A')
            page.fill('#topic', 'ทดสอบ')
            rows = page.evaluate("""() => [...document.querySelectorAll('#matrix button')].map(button => {
                button.click()
                return [button.textContent, ...['story','visual','footage','edit','voice','prompt'].map(k => el(k).value),
                        el('pairIdea').textContent, button.getAttribute('aria-pressed')]
            })""")
            catalog, _ = json.JSONDecoder().raw_decode(HTML.split('const catalog=', 1)[1])
            for pair, story, visual, footage, edit, voice, prompt, _, pressed in rows:
                a, b = pair
                self.assertEqual((story, visual, footage, edit), (b, a, a, a))
                self.assertEqual(voice, catalog[a]['voice'])
                self.assertIn(f'เลือก {a} เรื่อง ทดสอบ ใช้วิธีเล่า {b}', prompt)
                self.assertEqual(pressed, 'true')
            self.assertEqual(len({row[-2] for row in rows}), 64)
            page.focus('#pairHB')
            page.keyboard.press('ArrowRight')
            page.keyboard.press('Enter')
            self.assertEqual(page.input_value('#story'), 'C')
            self.assertEqual(page.input_value('#visual'), 'H')
            self.assertTrue(page.evaluate('el("pairs").scrollWidth <= el("pairs").clientWidth'))
            page.click('#undo')
            self.assertEqual(page.input_value('#story'), 'H')
            browser.close()
