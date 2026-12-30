# Workshop Codex for Marketing – 2

**รุ่น 1.1.0** · [คัดลอกพรอมต์ติดตั้ง](prompts/01-Install-TH.txt) · [คัดลอกพรอมต์อัปเดต](prompts/02-Update-TH.txt) · [สิ่งที่ตรวจและข้อจำกัด](CHECKS-TH.md)

สตูดิโอสารคดีภาษาไทยของ Metafxclub เลือกจาก 8 แนวด้วยรหัส A–H สั่งเป็นชุดเดียว หรือเลือกวิธีเล่า ภาพ แหล่งฟุตเทจ จังหวะตัด และเสียงแยกกันได้ ใช้ Codex ในการค้นคว้าเขียนบทและวางช็อต ใช้ OmniVoice พากย์ในเครื่อง และเรนเดอร์คลิปจากไฟล์ต้นทางด้วย Python กับ FFmpeg

[![เมนู 8 แนว](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/gallery/board.jpg)](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/gallery/board.jpg)

## คัดลอกไปวางใน Codex

เปิด Codex บนเครื่องที่ต้องการใช้ แล้วคัดลอกเพียงหนึ่งกล่อง หากต้องการติดตั้งลงโน้ตบุ๊ก ให้เลือกทำงานในเครื่อง (Local)

### ติดตั้งปลั๊กอินสารคดี

```text
ติดตั้งหรืออัปเดตปลั๊กอินสารคดี Workshop 2 เป็นรุ่นล่าสุดจาก GitHub
https://github.com/metafxclub/workshop-codex-for-marketing-2

อ่าน README.md และ AGENTS.md แล้วทำตามให้ครบ ใช้ OmniVoice เดิมถ้ามี

เมื่อสำเร็จ ให้เปิด Workshop ทันที
แสดงตาราง A–H พร้อมภาพตัวอย่าง วิธีเล่า และแนวเรื่องที่เหมาะ
แสดงตัวอย่างเสียงและลิงก์จับคู่ภาพกับวิธีเล่าทั้ง 64 คู่
แล้วถามผมว่าอยากสร้างคลิปเรื่องอะไร
```

### อัปเดตปลั๊กอินสารคดี

```text
อัปเดตปลั๊กอินสารคดี Workshop 2 เป็นรุ่นล่าสุดจาก GitHub
https://github.com/metafxclub/workshop-codex-for-marketing-2

อ่าน README.md และ AGENTS.md ล่าสุด แล้วทำตามให้ครบ
ใช้โฟลเดอร์และ OmniVoice เดิม เก็บงานเก่าไว้ อัปเดตสกิลให้ครบแล้วแจ้งเลขรุ่น

เมื่อสำเร็จ ให้เปิด Workshop ทันที
แสดงตาราง A–H พร้อมภาพตัวอย่าง วิธีเล่า และแนวเรื่องที่เหมาะ
แสดงตัวอย่างเสียงและลิงก์จับคู่ภาพกับวิธีเล่าทั้ง 64 คู่
แล้วถามผมว่าอยากสร้างคลิปเรื่องอะไร
```

### สิ่งที่ Codex จะทำให้

Codex จะทำตาม [ขั้นตอนสำหรับผู้ช่วย](AGENTS.md) และ [คู่มือติดตั้ง](SETUP-TH.md) ตรวจตำแหน่งติดตั้งกับ OmniVoice เดิม สำรองส่วนที่จะเปลี่ยน ตรวจไฟล์จริง แล้วเปิดเมนูให้เลือกแนว รุ่นที่ติดตั้งอยู่แล้วจะใช้โฟลเดอร์เดิม พร้อมเก็บโปรเจกต์ การตั้งค่าและเสียงส่วนตัวไว้

หลังติดตั้ง ลองเลือกภาพ H กับวิธีเล่า C เพื่อให้ภาพเต็มจอแนวตั้งเล่าเรื่องย้อนจากปลายทาง ดูคำแนะนำทั้ง 64 คู่ได้ในแท็บจับคู่ของเมนูในเครื่อง

[ขั้นตอนติดตั้งสำหรับ Windows, macOS และ Linux](SETUP-TH.md) · [เสียง OmniVoice](plugins/workshop-codex-for-marketing-2/skills/workshop-2/VOICES-TH.md) · [สิทธิ์และวิธีเรนเดอร์](plugins/workshop-codex-for-marketing-2/skills/workshop-2/SOURCES.md)

> เงื่อนไขของ [OmniVoice](https://huggingface.co/k2-fsa/OmniVoice#license) แยกโค้ด Apache 2.0 และโมเดล CC BY-NC ตรวจสิทธิ์ก่อนใช้กับคอร์สเสียเงิน บริการเชิงพาณิชย์หรือกระบวนการทำคลิปหารายได้ โมเดลไม่รวมอยู่ในชุดนี้ ไม่มีการแจกเสียงอ้างอิงส่วนตัวของเจ้าของเครื่อง

## เริ่มจากภาพและบท

เปิดเมนูบนเครื่องหลังติดตั้ง กดที่รูปเพื่อดูก่อน หรือกด **ใช้ชุด** เพื่อกำหนดค่าทั้งชุด จากนั้นเลือกภาพ วิธีเล่า แหล่งฟุตเทจ จังหวะตัด และเสียงแยกได้ กด **คัดลอกคำสั่ง** แล้ววางใน Codex หากเลือกทั้งชุดใหม่จะกลับไปใช้ค่าของชุดนั้น ถ้ารีเฟรชจะเริ่มที่ A

[ตารางลองจับคู่ทั้ง 64 แบบ](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/gallery/menu.html#pairs) อยู่ในเมนูที่ติดตั้งในเครื่อง บน GitHub ไฟล์ HTML จะแสดงซอร์ส ให้เปิดผ่านไฟล์ในเครื่องหรือเซิร์ฟเวอร์ในคู่มือ

รุ่นนี้ Codex ต้องเติมโครงเรื่อง เหตุผลเลือกวัตถุดิบ และแนวตัดใน `plan.json` พร้อมแก้บทเต็มและช็อตใน `project.json` และระบุที่มาใน `sources.md` ตาม [ขั้นตอนสร้างคลิป](plugins/workshop-codex-for-marketing-2/skills/workshop-2/SKILL.md) สคริปต์จะหยุดก่อนพากย์ถ้าแผนขาด ตัวเลือกไม่ตรง หรือยังใช้บทสาธิต ตรวจวิธีเล่าจากบทจริงอีกครั้งก่อนส่ง

## เปิดดูตัวอย่างโดยไม่ต้องลงโมเดล

แตก ZIP ทั้งชุดก่อนเปิดไฟล์ บน Windows ดับเบิลคลิก **Open-Menu.cmd** หรือเปิด [menu.html](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/gallery/menu.html) จากโฟลเดอร์ที่แตกแล้ว หากเปิดไฟล์ตรง ๆ ไม่ได้ ใช้ **Open-Menu-Local.cmd** บนเครื่องที่มี Python แล้วคงหน้าต่างไว้จนดูเสร็จ บน macOS และ Linux ใช้คำสั่งต่อไปนี้

```sh
python3 plugins/workshop-codex-for-marketing-2/skills/workshop-2/scripts/gallery_server.py --open
```

กดภาพเพื่อดูคลิป กดใช้ชุดเพื่อเลือกทั้งแนว ตัวเลือกด้านล่างผสมแยกได้ ฟังเสียงไทย ใส่หัวข้อ แล้วคัดลอกคำสั่งไปวางใน Codex เมนูทำงานในเครื่อง ไม่มีการอัปโหลด

## เลือกทีเดียวหรือผสมหลายวิธี

- `$workshop-2 เลือก B ทำเรื่องทำไมนักบินอวกาศถึงลอยได้` ใช้บท ภาพ แหล่งภาพ จังหวะ และเสียงของ B
- `$workshop-2 เลือก H เล่าแบบ C ภาพ H ฟุตเทจ G ตัดแบบ A ใช้เสียง f07 เรื่องทะเลบนดวงจันทร์` ใช้ลำดับแบบประวัติศาสตร์ ภาพแนวตั้งแบบลึกลับ สื่อจากหอจดหมายเหตุอวกาศ และจังหวะเผยรายละเอียดของ A
- `$workshop-2 เปิดเมนู A–H ให้เลือก แล้วให้ลองเสียงผู้หญิงสองเสียง`

คำสั่งผสมเป็นโจทย์กำกับที่ Codex ต้องนำไปเขียนและจัดช็อตใหม่ สัดส่วนตามแนวภาพ หากวัตถุดิบไม่รองรับต้องตรวจความเป็นไปได้ก่อน ไม่มีการเอาภาพปุ่มเลือกมาทำคลิป กรณีรัน CLI อย่างเดียว init สร้างแบบแปลนสำหรับแก้ไข ยังต้องใช้บทและวัตถุดิบจริงของงาน [คู่มือปฏิบัติและตัวอย่าง JSON](plugins/workshop-codex-for-marketing-2/skills/workshop-2/SKILL.md)

## ตัวอย่างใหม่หนึ่งนาทีต่อแบบ

| แบบ | คลิป | สัดส่วน | เสียง | วิธีทำ |
|---|---|---|---|---|
| A · เรื่องเล่าแบรนด์ | [แก้วแรกที่ลูกค้าส่งคืน](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/samples/A.mp4) | 9:16 | [f02](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/voices/f02-voice.mp3) | [อ่านวิธีทำ](plugins/workshop-codex-for-marketing-2/skills/workshop-2/recipes/A.md) |
| B · หนังกับวิทยาศาสตร์ | [นาฬิกาเรือนไหนเดินผิด](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/samples/B.mp4) | 9:16 | [m09](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/voices/m09-voice.mp3) | [อ่านวิธีทำ](plugins/workshop-codex-for-marketing-2/skills/workshop-2/recipes/B.md) |
| C · ประวัติศาสตร์บนแผนที่ | [ใครหยุดทัพอเล็กซานเดอร์](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/samples/C.mp4) | 16:9 | [m08](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/voices/m08-voice.mp3) | [อ่านวิธีทำ](plugins/workshop-codex-for-marketing-2/skills/workshop-2/recipes/C.md) |
| D · ไวรัลจับจุด | [จุดสีชมพูใต้ทะเล](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/samples/D.mp4) | 9:16 | [f09](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/voices/f09-voice.mp3) | [อ่านวิธีทำ](plugins/workshop-codex-for-marketing-2/skills/workshop-2/recipes/D.md) |
| E · ฟุตบอลอ่านเกม | [ก่อนสัมผัสแรก](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/samples/E.mp4) | 9:16 | [m03](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/voices/m03-voice.mp3) | [อ่านวิธีทำ](plugins/workshop-codex-for-marketing-2/skills/workshop-2/recipes/E.md) |
| F · ข่าวหุ้นการ์ดเข้ม | [รายได้โต กำไรหายไปไหน](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/samples/F.mp4) | 9:16 | [f08](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/voices/f08-voice.mp3) | [อ่านวิธีทำ](plugins/workshop-codex-for-marketing-2/skills/workshop-2/recipes/F.md) |
| G · สารคดีอวกาศ | [ทำไมดวงจันทร์หันด้านเดิม](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/samples/G.mp4) | 16:9 | [m09](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/voices/m09-voice.mp3) | [อ่านวิธีทำ](plugins/workshop-codex-for-marketing-2/skills/workshop-2/recipes/G.md) |
| H · ลึกลับใต้ทะเล | [ซี่โครงกลางความมืด](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/samples/H.mp4) | 9:16 | [f07](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/voices/f07-voice.mp3) | [อ่านวิธีทำ](plugins/workshop-codex-for-marketing-2/skills/workshop-2/recipes/H.md) |

หาก GitHub ไม่เปิดข้อมูล HTML หรือวิดีโอในหน้าเว็บ ให้ดาวน์โหลด ZIP แล้วเปิดเมนูในเครื่อง คลิปทุกตัวมีซับ .srt แยกในโฟลเดอร์ samples แหล่งภาพ ระดับสิทธิ์ และข้อแตกต่างของตัวเรนเดอร์อยู่ในคู่มือรายแบบ


[ผลตรวจไฟล์ตัวอย่าง](plugins/workshop-codex-for-marketing-2/skills/workshop-2/assets/samples/quality.json) มีความยาวภาพและเสียงจริง จำนวนเฟรม ระดับเสียง และ SHA-256 ตัวติดตั้งจะตรวจความครบถ้วนก่อนแก้ไขเครื่อง

## เมื่อต้องการใช้เครื่องมือตัดต่อเดิม

ชุดมาตรฐานมีโค้ดสำหรับเรนเดอร์เองทุกแนว หากคุณมีปลั๊กอินเดิมที่ได้รับอนุญาตให้ใช้ในเครื่อง สามารถส่ง `--engine` ให้ `scripts/workshop.py render` พร้อมพาธตามที่อธิบายในคู่มือ A B C D E หรือ G ได้ ระบบตรวจไฟล์ที่ต้องรันกับรุ่นที่ตรวจแล้วก่อนพากย์ หากไฟล์ไม่ตรงจะหยุดและแจ้งสาเหตุ รายละเอียดส่วนที่ใช้ของเดิมในแต่ละแบบอยู่ใน [วิธีเรนเดอร์](plugins/workshop-codex-for-marketing-2/skills/workshop-2/SOURCES.md) ตัวเลือกดังกล่าวไม่รวมโค้ดต้นฉบับของปลั๊กอินอื่น
