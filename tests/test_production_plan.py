from pathlib import Path
import json
import sys
import unittest
import tempfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'plugins/workshop-codex-for-marketing-2/skills/workshop-2/scripts'))
from workshop import save,read,preflight,select,RECIPES,GALLERY
from production_plan import template,check_plan,check_stills

class ProductionTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.direction=dict(topic='ตลาดเรือ',**select('H','C','F','G','A'))
        self.plan=template(self.direction)
        self.plan.update(story={'opening':'เรือ','turn':'น้ำ','ending':'ฝั่ง'},footage='ภาพจากข้อมูล',edit='หยุดอ่าน')
        self.write('plan', self.plan)
        self.write('direction',self.direction)
        self.write('project',read(RECIPES/'F.json'))
        (self.root/'sources.md').write_text('ภาพวาดเองจากตัวเลขสมมติ',encoding='utf-8')
        self.rows=[{'caption':'เรื่องทดสอบ'}]
    def write(self,name,doc):
        save(self.root/(name+'.json'),doc)
    def test_no_demo_script(self):
        sel,plan=preflight(self.root)
        with self.assertRaisesRegex(ValueError,'บทสาธิต'):
            check_plan(self.root,sel,plan['scenes'])
    def test_change_any_direction(self):
        checked=check_plan(self.root,self.direction,self.rows)
        self.assertEqual(checked['selection'],self.direction)
        for k in self.direction:
            with self.subTest(k=k),self.assertRaisesRegex(ValueError,'ตัวเลือก'):
                check_plan(self.root,{**self.direction,k:'X'},self.rows)
    def test_unfinished_plan(self):
        self.write('plan',template(self.direction))
        with self.assertRaisesRegex(ValueError,'กรอกบทเปิด'):
            check_plan(self.root,self.direction,self.rows)
    def test_blank_sources(self):
        (self.root/'sources.md').write_text('# ที่มา\n| ชื่อไฟล์ | เจ้าของ |\n|---|---|',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'ที่มา'):
            check_plan(self.root,self.direction,self.rows)
    def test_menu_still_transcoded(self):
        try:from PIL import Image
        except ImportError:self.skipTest('Requires visual environment')
        with Image.open(GALLERY/'H.jpg') as img:
            img.save(self.root/'different.png')
        with self.assertRaisesRegex(ValueError,'เมนู'):
            check_stills(self.root,['different.png'])
