"""Single dry narration, original non-musical Foley and measured EBU master."""
import hashlib,json,math,subprocess as sp,wave
from pathlib import Path
import numpy as np
from scipy import signal
SR=48000
EVENTS=dict(A=[.33,4.93,15.03,24.93,34.92,44.9,54.88],B=[.27,9.91,19.92,24.85,39.95,49.91,54.92],
 C=[6.75,10.5,19.35,27.94,33.52,36.66,47.68,54],D=[.19,11.94,13.66,23.92,30.38,36.15,47.91,53.9],
 E=[.22,3.45,4,7.63,9.7,13.73,26.7,37.4,43.6,50.75],F=[.2,6.27,12.34,18.17,24.42,30.31,36.12,42.31,48.13,54.35],
 G=[.34,5.9,17.8,35.8,42,47.9,54],H=[.67,6.1,11.72,17.9,29.8,41.8,53.74])
def texture(k,path):
    rng=np.random.default_rng(ord(k)+20)
    y=np.zeros(SR*60,dtype=np.float32)
    def air(t,d,lo,hi,gain,sharp=False):
        n=round(SR*d);x=np.linspace(0,1,n)
        ns=signal.sosfilt(signal.butter(3,[lo,hi],btype='bandpass',fs=SR,output='sos'),rng.normal(size=n))
        env=(1-np.exp(-x*110))*np.exp(-x*8.2) if sharp else np.sin(np.pi*x)**2.7
        ns=ns*env*gain/max(np.std(ns),.000001)
        off=round(t*SR); y[off:off+n]+=ns[:len(y[off:off+n])]
    if k in 'HD':
        for j in range(0,60,3):
            air(j,5.7,77,430,.0038);air(j+.29,4.1,580,1840,.00097)
    for j,t in enumerate(EVENTS[k]):
        if k in 'FE' or j%3==0:
            air(t,.21,128,365,.081,True);air(t,.082,1050,3900,.023,True)
        elif k=='H':air(t-.28,.83,79,325,.014)
        else:
            air(t-.14,.41,220,1490,.012);air(t+.019,.12,133,314,.045,True)
    y[-SR:]*=np.linspace(1,0,SR)
    with wave.open(str(path),'wb') as f:
        f.setparams((1,2,SR,0,'NONE','not compressed'));f.writeframes((32767*np.clip(y,-1,1)).astype('<i2').tobytes())
def probe(path):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))['streams']
def analyze(path):
    a=sp.run(['ffmpeg','-nostdin','-hide_banner','-nostats','-i',str(path),'-map','0:a:0','-af','loudnorm=I=-16:TP=-2:LRA=9:print_format=json','-f','null','-'],capture_output=True,check=True)
    report=a.stderr.decode(errors='replace')
    return json.loads(report[report.rindex('{'):].split('}')[0]+'}')
def mix(video,voice,out,style,quiet=False,compact=False):
    duration=float(next(i for i in probe(video) if i['codec_type']=='video')['duration'])
    if abs(duration-60)>.044: raise ValueError(f'ภาพต้องยาว 60 วินาที แต่ได้ {duration}')
    t=json.loads((voice/'timeline.json').read_text(encoding='utf8'))
    audio=voice/'narration.wav'
    if abs(t['duration']-60)>.001 or hashlib.sha256(audio.read_bytes()).hexdigest()!=t['voice_sha256']:
        raise ValueError('ไฟล์เสียงเปลี่ยนหลังล็อกเวลา หรือมีความยาวไม่ตรง 60 วินาที')
    tag=out.parent
    fx=tag/'effects.wav'; texture(style,fx)
    dry=tag/'premix.wav'
    base=['ffmpeg','-v','error','-nostdin','-n','-filter_complex_threads','1']
    sp.run(base+['-i',str(audio),'-i',str(fx),'-filter_complex',f'[1:a]volume={0 if quiet else 1}[fx];[0:a][fx]amix=inputs=2:normalize=0:duration=first,pan=stereo|c0=c0|c1=c0[m]','-map','[m]','-c:a','pcm_f32le',str(dry)],check=True)
    r=analyze(dry)
    if not math.isfinite(float(r['input_i'])):raise ValueError('ขาดเสียงพูด')
    norm=('loudnorm=I=-16:LRA=9:TP=-2:linear=true:measured_I={input_i}:measured_LRA={input_lra}:measured_TP={input_tp}:measured_thresh={input_thresh}:offset={target_offset},aresample=48000').format(**r)
    compress=['-c:v','libx264','-threads','2','-preset','veryfast','-pix_fmt','yuv420p','-crf','20','-maxrate','2400k','-bufsize','4800k'] if compact else ['-c:v','copy']
    sp.run(base+['-i',str(video),'-i',str(dry),'-map','0:v:0','-map','1:a:0',*compress,'-af',norm,'-c:a','aac','-b:a','160k','-map_metadata','-1','-movflags','+faststart',str(out)],check=True)
    streams=probe(out)
    if len(streams)!=2 or any(abs(float(s['duration'])-60)>.045 for s in streams):raise ValueError('ตรวจความยาวขั้นสุดท้ายไม่ผ่าน')
    results=analyze(out)
    qc=dict(style=style,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),duration=[s['duration'] for s in streams],dimensions=[streams[0]['width'],streams[0]['height']],fps=streams[0]['avg_frame_rate'],lufs=float(results['input_i']),peak=float(results['input_tp']))
    (tag/'qc.json').write_text(json.dumps(qc,indent=2)+'\n',encoding='utf8')
    if not -18<=qc['lufs']<=-14 or qc['peak']>-.75:raise ValueError('ตรวจระดับเสียงไม่ผ่าน ดู qc.json')
    dry.unlink()
    return qc
