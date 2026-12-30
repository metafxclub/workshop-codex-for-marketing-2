from pathlib import Path
from itertools import product
import unittest,json,sys,os,tempfile,subprocess as sp
ROOT=Path(__file__).resolve().parents[1]
SKILL=ROOT/'plugins/workshop-codex-for-marketing-2/skills/workshop-2'
sys.path.insert(0,str(SKILL/'scripts'))
from catalog import CODES,CAT,RECIPES,select,brief
from workshop import extract,read,outside,preflight

class TestDirections(unittest.TestCase):
    def test_defaults(self):
        for key in CODES:
            s=select(key)
            self.assertEqual(set(s[n] for n in ('story','visual','footage','edit')),{key})
            self.assertTrue((SKILL/'scripts'/(CAT[key]['script']+'.py')).is_file())
            self.assertTrue((SKILL/f'assets/voices/{s["voice"]}-voice.mp3').exists())
            self.assertTrue((RECIPES/f'{key}.md').stat().st_size>800)
    def test_mix(self):
        for a,b,c,d in product(CODES,repeat=4):
            v=select('H',a,b,c,d)
            self.assertEqual((v["story"],v["visual"],v["footage"],v["edit"]),(a,b,c,d))
            for name,code in zip(('story','visual','footage','edit'),(a,b,c,d)):
                self.assertIn(CAT[code][name],brief(v,'ทดลอง'))
    def test_shape(self):
        for code in CODES:
            data=read(RECIPES/f'{code}.json')
            lines=extract(data,code)
            self.assertEqual(len(lines),12 if code in 'AB' else 10)
            self.assertAlmostEqual(sum(n for t,n in lines),60)
            self.assertTrue(all(t.strip() for t,_ in lines))
            self.assertEqual(data['width']>data['height'],code in 'CG')
            if code=='D':
                for scene in data['scenes']:
                    self.assertEqual(''.join(scene['phrases']).replace(' ',''),scene['caption'].replace(' ',''))
    def test_no_work_in_skill(self):
        with self.assertRaises(ValueError):outside(SKILL/'project')
    def test_no_menu_input(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); src=SKILL/'assets/gallery/A.jpg'
            p=read(RECIPES/'H.json');(root/'asset.jpg').write_bytes(src.read_bytes())
            for s in p['scenes']:s['src']='asset.jpg'
            (root/'project.json').write_text(json.dumps(p),encoding='utf-8-sig')
            (root/'direction.json').write_text(json.dumps(select('H')),encoding='utf-8-sig')
            with self.assertRaisesRegex(ValueError,'เมนู'):preflight(root)
    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            (root/'project.json').write_bytes((RECIPES/'A.json').read_bytes())
            (root/'direction.json').write_text(json.dumps(select('A')),encoding='utf8')
            with self.assertRaisesRegex(ValueError,'coffee-macro'):preflight(root)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as dest:
            cmd=[sys.executable,'-B','-X','utf8',str(SKILL/'scripts/workshop.py'),'init','B','--topic','ลำแสง','--story','A','--visual','F','--footage','G','--edit','H','--out',dest]
            sp.run(cmd,check=True,capture_output=True)
            config,plan=preflight(Path(dest))
            self.assertEqual(config['story'],'A')
            self.assertEqual(config['voice'],'m09')
            self.assertEqual(len(plan['scenes']),10)
            self.assertEqual(plan['scenes'][0]['pauseBeforeMs'],220)
            self.assertNotEqual(sp.run(cmd,capture_output=True).returncode,0)
if __name__=='__main__': unittest.main()
