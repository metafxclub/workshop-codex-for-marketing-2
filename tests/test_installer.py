"""No network or real profile operations. Test copying, backups and reuse independently."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install
from install import rt


class WorkshopInstall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.state = self.root/"app"
        self.previous = self.root/"old"
        env = mock.patch.dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root),
                              CODEX_HOME=str(self.root/"codex"), WORKSHOP_HOME=str(self.previous),
                              WORKSHOP2_HOME=str(self.state))
        env.start()
        self.addCleanup(env.stop)
        self.source = self.root/"source"
        self.source.mkdir()
        (self.source/"SKILL.md").write_text("first")
        self.folder = self.root/"skills"

    def test_previous_runtime_is_read_only_and_no_download(self):
        self.previous.mkdir()
        old = self.previous/"runtime.json"
        data = json.dumps(dict(provider="OmniVoice",voice_python="test-python",model="test-model"))
        old.write_text(data)
        self.assertEqual(next(rt.previous_settings())["voice_python"], "test-python")
        options = SimpleNamespace(python=None,model=None,visual_python=None,ffmpeg_dir=None,
                                  offline=False,check=False)
        with mock.patch.object(rt,"find_python",return_value="python"), \
             mock.patch.object(rt,"find_model",return_value="model") as find, \
             mock.patch.object(rt,"find_ffmpeg",return_value=("ffmpeg","ffprobe")), \
             mock.patch.object(rt,"install_python") as install_env, \
             mock.patch.object(rt,"fetch_model") as fetch:
            cfg = rt.setup(options)
            self.assertEqual(find.call_args.args[0][1]["model"],"test-model")
            self.assertEqual(cfg["model"],"model")
            install_env.assert_not_called()
            fetch.assert_not_called()
        self.assertEqual(data,old.read_text())
        self.assertFalse(self.state.exists())

    def test_missing_offline_does_not_install(self):
        args=SimpleNamespace(python=None,model=None,visual_python=None,ffmpeg_dir=None,
                             offline=True,check=False)
        with mock.patch.object(rt,"find_python",return_value=None), \
             mock.patch.object(rt,"find_model",return_value=None), \
             mock.patch.object(rt,"install_python") as install_env, \
             mock.patch.object(rt,"fetch_model") as fetch:
            with self.assertRaisesRegex(ValueError,"Missing"):
                rt.setup(args)
            install_env.assert_not_called()
            fetch.assert_not_called()

    def test_runtime_protected(self):
        for invalid in (self.previous,self.previous/"sub",rt.SKILL,rt.SKILL/"private"):
            with mock.patch.dict(os.environ,WORKSHOP2_HOME=str(invalid)), self.assertRaises(ValueError):
                rt.home()

    def test_backup_and_idempotence(self):
        cfg = dict(provider="OmniVoice",workshop=2,model="one")
        rt.save_config(cfg)
        rt.save_config(cfg)
        self.assertFalse((self.state/"backups").exists())
        rt.save_config(dict(cfg, model="two"))
        self.assertEqual(rt.read_config()["model"],"two")
        old = list((self.state/"backups").glob("runtime-*.json"))
        self.assertEqual(len(old),1)
        self.assertEqual(rt.read_json(old[0]),cfg)

    def test_standalone_rerun_upgrade_skips_other_skill(self):
        one=self.folder/"workshop-1"
        one.mkdir(parents=True)
        (one/"SKILL.md").write_text("keep")
        with mock.patch.object(install,"SKILL",self.source):
            dest=install.copy_skill(self.folder)
            self.assertEqual(install.copy_skill(self.folder),dest)
            self.assertFalse((self.state/"backups").exists())
            (self.source/"SKILL.md").write_text("second")
            install.copy_skill(self.folder)
        self.assertEqual((one/"SKILL.md").read_text(),"keep")
        self.assertEqual((dest/"SKILL.md").read_text(),"second")
        previous = list((self.state/"backups").glob("workshop-2-*/SKILL.md"))
        self.assertEqual(len(previous),1)
        self.assertEqual(previous[0].read_text(),"first")

    def test_unmanaged_destination_protected(self):
        existing=self.folder/"workshop-2"
        existing.mkdir(parents=True)
        (existing/"SKILL.md").write_text("user")
        with self.assertRaises(ValueError):
            install.copy_skill(self.folder)
        self.assertEqual((existing/"SKILL.md").read_text(),"user")

    def test_native_only_selects_workshop_2(self):
        listing={"installed":[dict(pluginId=install.SELECTOR,enabled=True,installed=True,version="1")]}
        with mock.patch.object(install.sp,"check_output",side_effect=[
                "{}",json.dumps(dict(installedPath=str(install.PLUGIN))),json.dumps(listing)]) as cli:
            self.assertEqual(install.native("codex","1"),install.SKILL)
            commands=[c.args[0] for c in cli.call_args_list]
            self.assertEqual(commands[0],["codex","plugin","marketplace","add",str(install.ROOT),"--json"])
            self.assertEqual(commands[1],["codex","plugin","add",install.SELECTOR,"--json"])
            self.assertEqual(commands[2],["codex","plugin","list","--json"])

    def test_custom_model_bad_path_fails_without_download(self):
        with self.assertRaisesRegex(ValueError,"No download"):
            rt.find_model([],str(self.root/"missing"),None)

    def test_model_hash_and_hf_cache(self):
        hub=self.root/"hf"
        model=hub/"models--k2-fsa--OmniVoice"/"snapshots"/rt.REV
        model.mkdir(parents=True)
        item=model/"file"
        item.write_bytes(b"test")
        weights={"file":{"bytes":4,"sha256":rt.digest(item)}}
        with mock.patch.dict(os.environ,HF_HUB_CACHE=str(hub)),mock.patch.object(rt,"read_json",return_value=weights):
            self.assertEqual(rt.find_model([],None,None),model)
            item.write_bytes(b"TEST")
            self.assertFalse(rt.valid_model(model))


if __name__=="__main__":
    unittest.main()
