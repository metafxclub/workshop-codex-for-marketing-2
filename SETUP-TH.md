# ติดตั้ง Workshop Codex for Marketing 2

Workshop 2 เพิ่มสกิล `$workshop-2` สำหรับสารคดีไทย เก็บงานและการตั้งค่าคนละที่กับ Workshop 1 เครื่องที่มี OmniVoice เดิมสามารถใช้ Python และโมเดลชุดนั้นต่อได้

> [OmniVoice](https://huggingface.co/k2-fsa/OmniVoice#license) ระบุว่าโมเดลที่ฝึกแล้วอยู่ภายใต้ CC BY-NC ตรวจสอบสิทธิ์กับเจ้าของก่อนใช้ในคอร์สเก็บเงิน โฆษณา ช่องสร้างรายได้ หรืองานเชิงพาณิชย์ สิทธิ์ในเสียงอ้างอิงเป็นอีกเรื่องหนึ่ง ดู [รายละเอียดเสียง](plugins/workshop-codex-for-marketing-2/skills/workshop-2/VOICES-TH.md)

## 1. เตรียมเครื่อง

แตก ZIP ทั้งชุดหรือเก็บสำเนา Git ไว้ในที่ถาวร เปิด Terminal ที่โฟลเดอร์เดียวกับไฟล์ `install.py` เก็บสำเนานี้ไว้เพื่ออัปเดตและให้ Codex หาต้นทางเจอ

- แนะนำ Python 3.11 หรือ 3.12 รุ่น 64 บิต พร้อม `venv` และ `pip` สภาพแวดล้อมเดิมที่มีแพ็กเกจพร้อมแล้วใช้ Python 3.10 ขึ้นไปได้
- ติดตั้ง Codex สำหรับบัญชีผู้ใช้ปัจจุบัน หาก CLI รองรับคำสั่งปลั๊กอิน ตัวติดตั้งจะลงทะเบียนปลั๊กอินเดียวใน marketplace `metafxclub-workshop-2` หากไม่มีคำสั่งนี้ ตัวติดตั้งจะวางสกิลเดี่ยวใน `~/.agents/skills/workshop-2`
- การติดตั้งครั้งแรกต้องใช้อินเทอร์เน็ตสำหรับส่วนที่ขาด โมเดลประมาณ 3.27 GB ยังมีแพ็กเกจและพื้นที่งานอีกหลาย GB งานเสียงใช้ CPU ในเครื่อง ไม่ต้องใส่ API key
- เครื่องที่เก็บ OmniVoice หรือโมเดลในที่เฉพาะ ให้ข้ามไปอ่านข้อ 3 ก่อนติดตั้งเพื่อลดโอกาสดาวน์โหลดซ้ำ

## 2. เลือกคำสั่งเดียวตามเครื่อง

**Windows PowerShell**

```powershell
powershell.exe -NoProfile -File .\Install.ps1
```

สคริปต์ค้นหา Python ที่รองรับ ถ้ายังไม่มีจะลองติดตั้ง Python 3.12 สำหรับผู้ใช้ปัจจุบันผ่าน uv หรือ winget หากนโยบาย Windows ไม่ให้รันสคริปต์ ใช้ Python โดยตรง

```powershell
py -3.12 -B -X utf8 install.py
```

**macOS หรือ Linux**

```sh
sh Install.sh
```

หากไม่พบ Python ให้ติดตั้ง Python 3.11 หรือ 3.12 พร้อม venv และ pip ก่อน บนเครื่องที่มี Python ตรงรุ่นอยู่แล้วใช้ `python3.12 -B -X utf8 install.py` ได้

ตัวติดตั้งตรวจ Python เสียง โมเดล Python ฝั่งภาพ FFmpeg และ FFprobe แยกกัน สร้างสภาพแวดล้อมเสมือนสำหรับส่วนที่ขาด การติดตั้งใหม่สำหรับเสียงใช้ OmniVoice 0.2.1 กับ PyTorch และ torchaudio 2.8.0 ส่วนงานภาพใช้ Pillow ที่มี RAQM, NumPy, SciPy, OpenCV แบบ headless, Requests และ pyshp หากหา FFmpeg ที่รองรับ libass และ libx264 พร้อม FFprobe ไม่พบ จะลองใช้แพ็กเกจ `ffmpeg-binaries` ในโฟลเดอร์เครื่องมือของ Workshop 2

## 3. ใช้ OmniVoice เดิม

ตัวติดตั้งอ่านการตั้งค่า Workshop 2 และ Workshop 1 เดิม ดู Python ที่เปิดใช้อยู่ โฟลเดอร์ OmniVoice และแคช Hugging Face ที่รู้จัก แล้วตรวจขนาดกับ SHA-256 ของโมเดลตาม [รายการรุ่น](plugins/workshop-codex-for-marketing-2/skills/workshop-2/scripts/omni_weights.json) หากเคยเก็บไฟล์ไว้นอกตำแหน่งมาตรฐาน ให้ระบุพาธจริงตั้งแต่ครั้งแรก

```powershell
powershell.exe -NoProfile -File .\Install.ps1 -OmniPython "D:\OmniVoice\venv\Scripts\python.exe" -OmniModel "D:\OmniVoice\model"
```

```sh
python3.12 -B -X utf8 install.py --python "$HOME/OmniVoice/venv/bin/python" --model "$HOME/OmniVoice/model"
```

โฟลเดอร์โมเดลต้องมีทั้ง `model.safetensors` และ `audio_tokenizer` รวมถึงไฟล์การตั้งค่า อย่าชี้ไปที่ไฟล์น้ำหนักเพียงไฟล์เดียว ถ้าพาธที่ระบุไม่ตรง ตัวติดตั้งจะหยุดและบอกสาเหตุ ตรวจตำแหน่งก่อนลองใหม่

| ตัวเลือก install.py | ตัวเลือก Install.ps1 | ผล |
|---|---|---|
| `--check` | `-CheckOnly` | ตรวจไฟล์ต้นทาง คลังเสียง โมเดล Python และ FFmpeg โดยไม่ติดตั้งหรือเปิดใช้งานปลั๊กอิน |
| `--offline` | `-Offline` | ใช้ทรัพยากรในเครื่องเท่านั้น หยุดและแจ้งส่วนที่ขาด |
| `--python PATH` | `-OmniPython PATH` | ระบุ Python ที่โหลด OmniVoice ได้ หรือโฟลเดอร์ venv ของเสียง |
| `--model PATH` | `-OmniModel PATH` | ระบุโฟลเดอร์โมเดลที่มีอยู่ |
| `--visual-python PATH` | `-VisualPython PATH` | ระบุ Python ที่มีแพ็กเกจภาพครบ |
| `--ffmpeg-dir PATH` | `-FFmpegDir PATH` | ระบุโฟลเดอร์ที่มีทั้ง FFmpeg และ FFprobe |
| `--skill-dir PATH` | `-SkillDir PATH` | บังคับติดตั้งสกิลเดี่ยวที่ PATH/workshop-2 เลือกโฟลเดอร์ที่ Codex อ่านสกิลได้ |
| `--home PATH` | `-RuntimeDir PATH` | ระบุโฟลเดอร์ส่วนตัวนอกรีโป หากเปลี่ยนให้ตั้ง WORKSHOP2_HOME ในสภาพแวดล้อมของ Codex ด้วย |

อีกทางหนึ่งตั้ง `OMNIVOICE_PYTHON`, `OMNIVOICE_MODEL_DIR` หรือ `OMNIVOICE_MODEL`, `WORKSHOP2_VISUAL_PYTHON` และ `WORKSHOP2_FFMPEG_DIR` ก่อนรันได้ งานเปิดใช้สกิลตามปกติจะอ่านพาธจาก `~/.workshop-marketing-2/runtime.json`

## 4. ตรวจผลและเลือกเสียง

เมื่อสำเร็จ โปรแกรมพิมพ์โหมดติดตั้ง ตำแหน่ง SKILL.md เมนู ตัวอย่างเสียง และลิงก์ในเครื่อง

- [บอร์ดรวม](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/gallery/board.jpg) และ [เมนูแยกแนว](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/gallery/menu.html) เปิดไฟล์ HTML ในเครื่องด้วยเบราว์เซอร์
- [ฟังตัวอย่างเสียงรวม](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/voices/OmniVoice-Reel.mp3) และ [อ่านวิธีใช้เสียงส่วนตัว](plugins/workshop-codex-for-marketing-2/skills/workshop-2/VOICES-TH.md)
- เปิดแชตใหม่ใน Codex แล้วพิมพ์ **$workshop-2 เปิดเมนูและให้ลองฟังเสียงแพรกับวาดก่อน** ถ้าไม่เห็นสกิล ให้ตรวจโหมดและพาธที่พิมพ์หลังติดตั้ง ปิดเปิด Codex ใหม่แล้วลองอีกครั้ง

## 5. อัปเดตหรือแก้ปัญหา

ใช้สำเนาเดิมและเก็บโฟลเดอร์ผลงานแยกออกไป อัปเดตซอร์สเมื่อไม่มีงานค้างใน Git แล้วรันคำสั่งติดตั้งเดิมอีกครั้ง สกิลเดี่ยวที่มีไฟล์เปลี่ยนจะถูกสำรองก่อนแทนที่ ข้อมูลเดิมของ Workshop 2 ที่มีการเปลี่ยนการตั้งค่าจะอยู่ใน `~/.workshop-marketing-2/backups` หากเจอโฟลเดอร์ที่ตัวติดตั้งไม่ได้สร้าง โปรแกรมจะไม่เขียนทับสกิลเดี่ยวดังกล่าว

- เมื่อตรวจไม่พบ FFmpeg ให้ติดตั้ง FFmpeg ที่รองรับ libass และ libx264 พร้อม FFprobe แล้วชี้ `--ffmpeg-dir` ไปยังโฟลเดอร์ bin ของรุ่นนั้น
- เมื่อ Pillow ขาด RAQM ให้เลือก Python ฝั่งภาพที่รองรับการวางสระและวรรณยุกต์ไทย หรือละตัวเลือก `--visual-python` เพื่อให้สร้างสภาพแวดล้อมใหม่
- ถ้าเคยเก็บโมเดลไว้คนละไดรฟ์แล้วเครื่องหาไม่พบ ให้ต่อไดรฟ์กลับแล้วตรวจด้วย `--offline --check` ก่อนติดตั้งใหม่
- สร้างเสียงได้ในเครื่องหลังเตรียมทรัพยากรครบ การใช้ Codex และค้นหาฟุตเทจจากเว็บไซต์อาจต้องใช้อินเทอร์เน็ตแยกต่างหาก

[กลับไปที่คู่มือหลัก](README.md)
