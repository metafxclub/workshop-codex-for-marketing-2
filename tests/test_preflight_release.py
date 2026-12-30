"""Regression coverage for workshop.py check, without downloading assets or starting TTS."""
from importlib.util import find_spec
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = next((Path(__file__).resolve().parents[1] / 'plugins').glob('*/skills/workshop-2/scripts'))
sys.path.insert(0, str(SCRIPTS))
import workshop as w
from visual_checks import validate_visual


def recipe(key):
    return w.read(w.RECIPES / f'{key}.json')


class Preflight(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def check(self, key, project):
        w.save(self.root / 'direction.json', dict(topic='ทดสอบ', **w.select(key)))
        w.save(self.root / 'project.json', project)
        return w.preflight(self.root)[1]

    def test_captions_match_burned_text(self):
        for key in 'DFGH':
            with self.subTest(key=key):
                p = recipe(key)
                p['captions'] = [s['caption'] for s in p['scenes']]
                p['captions'][0] = 'ใหม่ | ทดสอบ'
                p['scenes'][0]['caption'] = 'ใหม่  ทดสอบ'
                self.assertEqual(w.extract(p, key)[0][0], 'ใหม่ | ทดสอบ')
                p['captions'][0] = 'เปลี่ยนเรื่องแล้ว'
                with self.assertRaisesRegex(ValueError, 'captions'):
                    self.check(key, p)
        for key in 'AB':
            p = recipe(key)
            p['captions'] = ['บทที่ใช้ทั้งภาพและเสียง'] * len(p['scenes'])
            self.assertEqual(w.extract(p, key)[0][0], p['captions'][0])

    def test_invalid_profile_frame_count_and_time(self):
        for key in 'GH':
            p = recipe(key)
            del p['profile']
            with self.assertRaisesRegex(ValueError, 'Profile'):
                self.check(key, p)
        p = recipe('F')
        p['fps'] = 24
        with self.assertRaisesRegex(ValueError, 'fps'):
            self.check('F', p)
        p = recipe('F')
        for scene, duration in zip(p['scenes'], (6.01, 6.01, 5.98)):
            scene['duration'] = duration
        with self.assertRaisesRegex(ValueError, '1800'):
            self.check('F', p)
        p['scenes'][0]['duration'] = True
        with self.assertRaises(ValueError):
            self.check('F', p)

    def test_finance_rejects_negative_and_missing_data_before_voice(self):
        p = recipe('F')
        p['speech'] = {'01': {'inferenceText': 'ปรับคำอ่านได้'}}
        self.assertEqual(self.check('F', p)['scenes'][0]['inferenceText'], 'ปรับคำอ่านได้')
        p['scenes'][0]['src'] = 'ignored.jpg'
        with self.assertRaisesRegex(ValueError, 'src'):
            validate_visual(self.root, p, "F")
        del p['scenes'][0]['src']
        p['scenes'][0]['new'] = -10
        with self.assertRaisesRegex(ValueError, 'new'):
            self.check('F', p)
        del p['scenes'][0]['new']
        with self.assertRaisesRegex(ValueError, 'new'):
            self.check('F', p)

    def test_map_requires_land(self):
        p = recipe('C')
        for k in ('land', 'rivers', 'lakes', 'relief'):
            del p[k]
        with self.assertRaisesRegex(ValueError, 'land'):
            self.check('C', p)
        if all(find_spec(m) for m in ('shapefile', 'cv2', 'PIL')):
            (self.root / 'land.zip').write_bytes(b'invalid')
            p['land'] = 'land.zip'
            with self.assertRaisesRegex(ValueError, 'แผนที่'):
                self.check('C', p)

    def test_clip_durations(self):
        for key in 'AB':
            p = recipe(key)
            p['scenes'][0]['clips'][0]['duration'] += 1
            with self.assertRaisesRegex(ValueError, 'clips'):
                validate_visual(self.root, p, key)

    def test_missing_clips_and_sources(self):
        p = recipe('A')
        del p['scenes'][0]['clips']
        with self.assertRaisesRegex(ValueError, 'clips'):
            self.check('A', p)
        p = recipe('E')
        del p['shots'][0]['src']
        with self.assertRaisesRegex(ValueError, 'src'):
            self.check('E', p)

    @unittest.skipUnless(find_spec('PIL') and find_spec('numpy'), 'Visual packages required')
    def test_orbit_missing_angle_and_ambiguous_source(self):
        p = recipe('G')
        p['scenes'] = [dict(p['scenes'][3]) for _ in range(10)]
        self.check('G', p)
        p['scenes'][0]['src'] = 'unused.jpg'
        with self.assertRaisesRegex(ValueError, 'orbit'):
            validate_visual(self.root, p, "G")
        del p['scenes'][0]['src'], p['scenes'][0]['angle']
        with self.assertRaisesRegex(ValueError, 'angle'):
            self.check('G', p)

    @unittest.skipUnless(which('ffmpeg') and which('ffprobe'), 'FFmpeg required')
    def test_real_source_bounds_before_render(self):
        # The 6s video has a 10s audio track. Checking container duration would accept a freeze.
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi', '-i',
                        'testsrc2=size=96x64:rate=30:duration=6', '-f', 'lavfi', '-i',
                        'anullsrc=d=10', '-c:v', 'libx264', '-threads', '1', '-c:a', 'aac',
                        str(self.root / 'shot.mp4')], check=True)
        for key in 'AB':
            p = recipe(key)
            for s in p['scenes']:
                s['clips'] = [dict(src='shot.mp4', start=1, duration=5)]
            self.check(key, p)
            p['scenes'][0]['clips'][0]['start'] = 1.1
            with self.assertRaisesRegex(ValueError, 'สั้นเกินไป'):
                self.check(key, p)
        if not all(find_spec(m) for m in ('cv2', 'PIL', 'numpy')):
            return
        for key in 'GH':
            p = recipe(key)
            for s in p['scenes']:
                s.pop('graphic', None)
                s.update(src='shot.mp4', startAt=4.5, speed=.25)
            self.check(key, p)
            p['scenes'][0]['speed'] = .26
            with self.assertRaisesRegex(ValueError, 'สั้นเกินไป'):
                self.check(key, p)
        p = recipe('D')
        for i, s in enumerate(p['scenes']):
            s.update(src='shot.mp4', startAt=i*.5, speed=.08)
        self.check('D', p)
        p['scenes'][-1]['speed'] = .3
        with self.assertRaisesRegex(ValueError, 'เฟรม'):
            self.check('D', p)
        p = recipe('E')
        p['shots'] = [dict(src='shot.mp4', clock=[[0, 0], [30, 5], [60, 0]], camera=[[0, 176, 99, 180]])]
        self.check('E', p)
        p['shots'][0]['clock'][1][1] = 6
        with self.assertRaisesRegex(ValueError, 'เฟรม'):
            self.check('E', p)


if __name__ == '__main__':
    unittest.main()
