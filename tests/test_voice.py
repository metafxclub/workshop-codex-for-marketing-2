"""Run with the OmniVoice interpreter for audio assembly tests. No TTS inference required."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
SCRIPTS=ROOT/"plugins"/"workshop-codex-for-marketing-2"/"skills"/"workshop-2"/"scripts"
sys.path.insert(0,str(SCRIPTS))
import voice
from voice import rt

try:
    import omni_speak as worker
except ImportError:
    worker=None


class Workspace(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        env=mock.patch.dict(os.environ,HOME=str(self.root),USERPROFILE=str(self.root),
                            WORKSHOP2_HOME=str(self.root/"runtime"),WORKSHOP_HOME=str(self.root/"old"))
        env.start()
        self.addCleanup(env.stop)

    def save(self,rows,**kwargs):
        p=self.root/"plan.json"
        p.write_text(json.dumps(dict(scenes=rows,**kwargs)),encoding="utf8")
        return voice.load_plan(p)


class VoicePlan(Workspace):
    def test_complete_voice_bank(self):
        rt.verify_bank()
        self.assertEqual(sum(k.startswith("m") for k in voice.BANK),10)
        self.assertEqual(sum(k.startswith("f") for k in voice.BANK),9)
        self.assertEqual(sum(k.startswith("a") for k in voice.BANK),5)
        self.assertEqual(len(voice.VARIANTS),60)

    def test_variant_belongs_to_speaker(self):
        variant=voice.VARIANTS[0]
        self.assertEqual(voice.select(variant["voice"],variant=variant["file"])[0].name,variant["file"])
        with self.assertRaises(ValueError):
            voice.select("a01",variant=variant["file"])

    def test_inference_text_separate_from_caption_and_cache(self):
        row=dict(id="01",voice="f02",caption="NASA",inferenceText="นาซา",duration=2.1)
        first=self.save([row])["scenes"][0]
        args=voice.recipe(first)
        self.assertEqual(first["caption"],"NASA")
        self.assertEqual(args[2]["text"],"นาซา")
        self.assertEqual(args[2]["duration"],2.1)
        self.assertNotIn("speed",args[2])
        self.assertEqual(voice.recipe(dict(first,caption="นาซา",pauseBeforeMs=300))[-1],args[-1])
        self.assertNotEqual(voice.recipe(dict(first,take="B"))[-1],args[-1])
        self.assertNotEqual(voice.recipe(dict(first,voice="m08"))[-1],args[-1])

    def test_missing_private_does_not_fall_back(self):
        with self.assertRaisesRegex(ValueError,"not installed"):
            voice.select("sea-clear-b")
        for bad in ("../../example","..","con","f02","UPPER"):
            with self.assertRaises(ValueError):
                voice.private_dir(bad)

    def test_safety(self):
        row=dict(id="01",voice="f02",caption="ทดสอบ")
        for bad in (dict(slotSeconds=.01),dict(duration=5,speed=1),dict(duration=float("nan")),
                    dict(seed=-1),dict(mood="unknown"),dict(pauseBeforeMs=-3),dict(take="../path")):
            with self.assertRaises(ValueError):
                self.save([dict(row,**bad)])
        with self.assertRaises(ValueError):
            self.save([row,row])
        with self.assertRaises(ValueError):
            self.save([dict(id="01",caption="ทดสอบ",file="../outside.wav")])

    def test_private_archive_hash(self):
        source=self.root/"src"
        folder=self.root/"deep-sea-series"/"voice-reference"/"OmniVoice-EP43-B"/"clarity-test"
        folder.mkdir(parents=True)
        rt.save_config(dict(provider="OmniVoice",workshop=2,source=str(source)))
        rec=folder/"reference-lossless.wav"
        rec.write_bytes(b"fixture")
        (folder/"B.json").write_text(json.dumps(dict(referenceSha256=rt.digest(rec),referenceTranscript="test")))
        self.assertEqual(voice.discover(),(rec,"test"))
        rec.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            voice.discover()


@unittest.skipUnless(worker is not None and shutil.which("ffmpeg"),"Needs the voice interpreter and FFmpeg")
class Audio(Workspace):
    def setUp(self):
        super().setUp()
        rt.save_config(dict(provider="OmniVoice",workshop=2,voice_python=sys.executable,ffmpeg=shutil.which("ffmpeg")))
        self.recording=self.root/"voice.wav"
        np=worker.np
        samples=np.random.default_rng(1).normal(0,.05,16000*2)
        samples[:1600]=samples[-1600:]=0
        worker.sf.write(self.recording,samples,16000)
        self.row=dict(id="01",file=self.recording.name,caption="คำพูด",pauseBeforeMs=170)

    def test_private_reference_local_clear_preset(self):
        voice.save_private("sea-clear-b",self.recording,"อ้างอิง")
        voice.save_private("sea-clear-b",self.recording,"อ้างอิง")
        with self.assertRaises(ValueError):
            voice.save_private("sea-clear-b",self.recording,"ต่างกัน")
        row=self.save([dict(id="01",caption="ทดสอบ")],voice="sea-clear-b")["scenes"][0]
        src,_,args,seed,_=voice.recipe(row)
        self.assertTrue(src.is_relative_to(self.root/"runtime"))
        self.assertEqual(args["num_step"],16)
        self.assertEqual(seed,43046)
        self.assertNotIn("speed",args)
        self.assertNotIn("instruct",args)

    def test_slots_match_exact_cuts(self):
        for n in (10,12):
            rows=[dict(self.row,id=f"{i+1:02d}",slotSeconds=60/n) for i in range(n)]
            plan=self.save(rows,seconds=60)
            # Simulate only the final gain stage. Sample count and pause logic use real PCM throughout.
            def final(_,src,dest):
                shutil.copyfile(src,dest)
                return 0
            with mock.patch.object(worker,"master",side_effect=final):
                worker.assemble(plan,worker.Takes({},18),self.root,"ffmpeg")
            timeline=rt.read_json(self.root/"timeline.json")
            self.assertEqual(timeline["duration"],60)
            for i,s in enumerate(timeline["scenes"]):
                self.assertEqual(s["start"],i*60/n)
                self.assertEqual(s["end"],(i+1)*60/n)
                self.assertAlmostEqual(s["voiceStart"],i*60/n+.17)

    def test_slot_overrun_fails_before_export(self):
        self.save([dict(self.row,slotSeconds=1)])
        with self.assertRaisesRegex(ValueError,r"01: voice exceeds .* by [0-9]+ ms"):
            worker.render(self.root/"plan.json",self.root/"out")
        self.assertFalse((self.root/"out").exists())

    def test_silent_recording_fails(self):
        with self.assertRaisesRegex(ValueError,"Silent"):
            worker.speech(worker.np.zeros(16000),16000)

    def test_preserve_existing_output_and_pause(self):
        self.save([self.row,dict(self.row,id="02",pauseBeforeMs=620)])
        out=self.root/"out"
        worker.render(self.root/"plan.json",out)
        data=rt.read_json(out/"timeline.json")
        self.assertEqual(data["voice_sha256"],rt.digest(out/"narration.wav"))
        self.assertEqual(data["scenes"][1]["effectivePauseMs"],620)
        self.assertEqual(worker.sf.info(out/"narration.wav").subtype,"PCM_24")
        with self.assertRaises(ValueError):
            worker.render(self.root/"plan.json",out)


if __name__=="__main__":
    unittest.main()
