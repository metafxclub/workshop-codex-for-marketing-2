"""Opt-in example data for C/E. Never downloads URLs from a user project."""
from __future__ import annotations
import argparse, hashlib, json, shutil, tempfile
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

RECIPES = Path(__file__).resolve().parents[1] / "recipes"
DOMAINS = {"C":"naturalearth.s3.amazonaws.com", "E":"videos.pexels.com"}
MAX_BYTES = 128*1024*1024


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda:src.read(1024*1024), b""):
            value.update(chunk)
    return value.hexdigest()


def fetch(letter,folder,offline=False):
    recipe=RECIPES/(letter+".json")
    data=json.loads(recipe.read_text(encoding="utf-8-sig"))
    folder=folder.resolve()
    if folder.is_relative_to(RECIPES.parent):
        raise ValueError("เก็บโครงการไว้นอกโฟลเดอร์สกิล")
    folder.mkdir(parents=True, exist_ok=True)
    for filename,entry in data["sources"].items():
        url=entry.get("url") or entry["download"]
        parts=urlsplit(url)
        if (parts.scheme!="https" or parts.netloc!=DOMAINS[letter] or
            filename!=Path(filename).name or Path(filename).suffix.lower() not in (".mp4",".zip")):
            raise ValueError("ตรวจชื่อไฟล์หรือแหล่งข้อมูลในแม่แบบ")
        dst=folder/filename
        if dst.is_symlink():
            raise ValueError("ไม่รับทางลัด "+str(dst))
        if dst.exists():
            if not dst.is_file() or digest(dst)!=entry["sha256"]:
                raise ValueError(f"ไฟล์เดิมต่างจากตัวอย่าง เก็บไว้และเลือกโฟลเดอร์ใหม่ {dst}")
            print("Verified",filename)
            continue
        if offline:
            raise FileNotFoundError(dst)
        print("Fetching",filename,flush=True)
        try:
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                pending=Path(tmp)/filename
                with urlopen(Request(url,headers={"User-Agent":"Workshop-map-soccer/1.0"}),timeout=50) as resp:
                    if urlsplit(resp.geturl()).netloc!=DOMAINS[letter]:
                        raise ValueError("แหล่งไฟล์เปลี่ยน กรุณาตรวจสิทธิ์ใหม่")
                    with pending.open("xb") as target:
                        for chunk in iter(lambda:resp.read(1024*1024),b""):
                            if target.tell()+len(chunk)>MAX_BYTES:
                                raise ValueError("ไฟล์ใหญ่กว่าขีดจำกัด")
                            target.write(chunk)
                if digest(pending)!=entry["sha256"]:
                    raise ValueError("ไฟล์ที่แหล่งต้นทางเปลี่ยนไป ตรวจสิทธิ์และคีย์เฟรมใหม่")
                with pending.open("rb") as saved,dst.open("xb") as target:
                    shutil.copyfileobj(saved,target)
        except Exception as exc:
            page=entry.get("page",url)
            raise RuntimeError(f"{filename} ใช้งานไม่ได้ ตรวจต้นทางที่ {page} หรือใช้วัตถุดิบของคุณเอง") from exc
    out=folder/recipe.name
    if not offline and not out.exists():
        with out.open("xb") as project:
            project.write(recipe.read_bytes())
        print("Created",out)
    elif not offline:
        print("Existing project preserved",out)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("letter",choices=("C","E"))
    ap.add_argument("folder",type=Path)
    ap.add_argument("--verify",action="store_true",help="Check local sample file hashes only")
    args=ap.parse_args()
    fetch(args.letter,args.folder,args.verify)
