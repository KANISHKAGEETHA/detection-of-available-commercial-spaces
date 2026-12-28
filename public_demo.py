"""Public, non-persistent OCR demo; the original app.py stays local."""
from __future__ import annotations

import math
import re
import tempfile
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import pytesseract
from flask import Flask, jsonify, render_template_string, request
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024
cv2.setNumThreads(1)
BUSY = threading.Lock()
PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Commercial Space Finder</title><style>
body{font:16px/1.55 system-ui,sans-serif;max-width:900px;margin:40px auto;padding:0 18px;color:#17212b;background:#f6f8fa}
h1{margin-bottom:4px;line-height:1.15}.muted{color:#52616b}.card{background:white;padding:20px;border-radius:12px;margin:18px 0;box-shadow:0 2px 12px #14212b12}
label{display:block;font-weight:600;margin-top:12px}.field{padding:10px;width:min(100%,440px);box-sizing:border-box;border:1px solid #b9c4cd;border-radius:6px}
button{margin-top:16px;padding:10px 18px;background:#145da0;color:white;border:0;border-radius:6px;cursor:pointer;font:inherit}
button:disabled{opacity:.65;cursor:wait}.secondary{background:#e6edf5;color:#145da0}.row{border-top:1px solid #ddd;padding:14px 0}
.text{white-space:pre-wrap;overflow-wrap:anywhere}.tag{color:#176b42}.error{color:#a11}.consent{display:flex;align-items:flex-start;gap:9px;font-weight:400}
.consent input{margin-top:5px;flex-shrink:0}.muted,small{font-size:.92rem}footer{margin:24px 0;color:#52616b}
</style></head><body>
<h1>Commercial Space Finder</h1>
<p class="muted">Public demo of the academic team project · Kanishka P G (co-author)</p>
<section class="card">
<h2>Try a sample</h2>
<p>Run the same OCR pipeline on a short synthetic rental sign video. No upload or location permission needed.</p>
<form method="post" action="/sample" id="sample"><button type="submit">Run sample video</button><p id="sample-progress" role="status"></p></form>
</section>
<section class="card">
<h2>Analyse a video</h2>
<p>Upload a short, authorised recording of a commercial rental sign. The system samples frames using OpenCV, extracts visible text using Tesseract OCR, and looks for rental-related phrases.</p>
<form id="upload" method="post" action="/analyze" enctype="multipart/form-data">
<label>Video file (MP4, AVI, MOV, MKV)<input class="field" type="file" name="video" accept=".mp4,.avi,.mov,.mkv,video/*"></label>
<label>Or record a video on your phone<input class="field" type="file" name="recording" accept="video/*" capture="environment"></label>
<small class="muted">Request limit: 12 MB including form data. Videos must be 30 seconds or shorter.</small>
<label>Area / location label<input class="field" maxlength="200" name="location" placeholder="e.g. Erode, Tamil Nadu"></label>
<label>Latitude (optional)<input class="field" id="latitude" name="latitude" type="number" step="any" min="-90" max="90"></label>
<label>Longitude (optional)<input class="field" id="longitude" name="longitude" type="number" step="any" min="-180" max="180"></label>
<button type="button" id="gps" class="secondary">Use my current location</button>
<p class="muted" id="gps-status" role="status">Only request GPS at the location where the video was recorded. You can leave coordinates blank.</p>
<label class="consent"><input required type="checkbox" name="consent" value="yes"><span>I have permission to upload this recording. I understand the video and optional location are sent to the server for temporary processing.</span></label>
<button id="submit" type="submit">Extract text</button>
<p id="progress" role="status"></p>
</form></section>
{% if error %}<section class="card error" role="alert"><strong>{{error}}</strong></section>{% endif %}
{% if result is not none %}
<section class="card" aria-live="polite"><h2>OCR results</h2>
<div class="row"><strong>{{result.location or 'Unspecified location'}}</strong>
{% if result.lat is not none %}<p class="muted">GPS: {{result.lat}}, {{result.lon}} · <a href="https://www.openstreetmap.org/?mlat={{result.lat}}&amp;mlon={{result.lon}}#map=17/{{result.lat}}/{{result.lon}}" target="_blank" rel="noopener noreferrer">View recording location on OpenStreetMap</a> (opens an external map)</p>{% endif %}
<p class="tag">{{result.frames}} sampled frame(s) analysed</p>
{% if result.matches %}<p class="tag"><strong>Potential rental sign detected</strong></p>
{% for hit in result.matches %}<div class="row"><strong>{{'%.1f'|format(hit.seconds)}} seconds · {{hit.keyword}}</strong><p class="text">{{hit.text}}</p></div>{% endfor %}
{% else %}<p>No rental-related keywords detected in the sampled frames.</p>{% endif %}
<details><summary>All extracted OCR text</summary><p class="text">{{result.text or 'No readable text detected. Try a clear, closer video of the sign.'}}</p></details></div>
<p class="muted">Extracted text may contain errors and does not prove availability. Review it manually before contacting anyone.</p>
<a href="/">Clear results and start again</a></section>{% endif %}
<footer>Research demonstration only. Uploaded media is processed in a temporary directory and deleted when processing completes. No shared saved-lead database is used. Results are returned only in your request response. The web demo uses an optional recording location, not GPS tracking along the entire video. Firebase authentication and persistent cloud storage described in the academic paper are not part of this public prototype.</footer>
<script>
const gps=document.getElementById('gps'), msg=document.getElementById('gps-status');
gps.addEventListener('click',()=>{
  if(!navigator.geolocation){msg.textContent='Location unavailable in this browser.';return;}
  gps.disabled=true;msg.textContent='Requesting location…';
  navigator.geolocation.getCurrentPosition(p=>{
    document.getElementById('latitude').value=p.coords.latitude;
    document.getElementById('longitude').value=p.coords.longitude;
    msg.textContent='Location added. You can edit or clear it.';gps.disabled=false;
  },()=>{msg.textContent='Unable to get location. Enter coordinates manually or leave blank.';gps.disabled=false;},{timeout:10000});
});
document.getElementById('sample').addEventListener('submit',e=>{
 e.currentTarget.querySelector('button').disabled=true;
 document.getElementById('sample-progress').textContent='Analysing the synthetic sample…';
});
document.getElementById('upload').addEventListener('submit',()=>{
 document.getElementById('submit').disabled=true;
 document.getElementById('progress').textContent='Analysing your video. This may take up to a minute…';
});
</script></body></html>"""

def page(error=None, result=None, status=200):
    return render_template_string(PAGE, error=error, result=result), status

@app.after_request
def privacy_headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(self), camera=(), microphone=()"
    return response

@app.errorhandler(413)
def too_large(_):
    return page("Upload is too large. Use a video smaller than 12 MB.", status=413)

@app.get("/")
def index():
    return page()

@app.get("/health")
def health():
    return jsonify(ok=True)

RENTAL_PHRASE = re.compile(r"\b(?:for\s+(?:rent|lease)|to\s+let|available\s+for\s+(?:rent|lease))\b", re.I)

def rental_match(text,enhanced=False):
    exact = RENTAL_PHRASE.search(text)
    if exact:
        return " ".join(exact.group(0).split()), False
    # Conservative OCR correction: a recognised property word + an exact
    # rental keyword, with a likely damaged three-letter "for" token.
    tokens = re.findall(r"[A-Za-z]+", text.lower())
    property_words = {"room","shop","office","space","house","warehouse","godown","building","property","flat"}
    for a,b,c in zip(tokens,tokens[1:],tokens[2:]):
        if a in property_words and len(b)==3 and (sum(x!=y for x,y in zip(b,"for"))<=1 or b.startswith("f") and c in {"rent","lease"}):
            for target in ("rent","lease"):
                if len(c)==len(target) and sum(x!=y for x,y in zip(c,target))<=1:
                    return f"Possible FOR {target.upper()} (uncertain OCR)", True
    single=re.search(r"\b(?:rent|lease)\b",text,re.I)
    if enhanced and single:
        return f"Possible rental sign · {single.group(0).upper()} keyword (review)",True
    return None, False

def paper_region(frame):
    h,w=frame.shape[:2]
    hsv=cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)
    mask=cv2.inRange(hsv,(0,0,140),(179,55,255))
    k=max(5,int(min(w,h)*.033))|1
    mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((k,k),np.uint8))
    _,_,stats,_=cv2.connectedComponentsWithStats(mask)
    for x,y,bw,bh,a in sorted(stats[1:],key=lambda v:v[4],reverse=True)[:3]:
        if bw>=w*.2 and bh>=h*.08 and a>=.65*bw*bh and .025*w*h<=a<=.85*w*h:
            crop=frame[y+int(bh*.12):y+bh-int(bh*.12),x+int(bw*.08):x+bw-int(bw*.06)]
            if crop.size:
                wide=frame[y+int(bh*.04):y+bh-int(bh*.01),x+int(bw*.06):x+bw-int(bw*.06)]
                return crop, a/(w*h), wide
    return None,0,None

def enhance_line(crop, rotation, threshold=4):
    gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    if rotation:
        code={180:cv2.ROTATE_180,90:cv2.ROTATE_90_CLOCKWISE,270:cv2.ROTATE_90_COUNTERCLOCKWISE}[rotation]
        gray=cv2.rotate(gray,code)
    gray=gray[:max(1,int(gray.shape[0]*.45)),:]
    scale=min(3,1600/max(gray.shape))
    gray=cv2.resize(gray,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
    bg=cv2.GaussianBlur(gray,(0,0),12)
    high=cv2.subtract(bg,gray)
    bw=255-np.where(high>threshold,255,0).astype(np.uint8)
    return cv2.copyMakeBorder(bw,30,30,30,30,cv2.BORDER_CONSTANT,value=255)

def extract_video(path):
    capture = cv2.VideoCapture(str(path))
    try:
        if not capture.isOpened():
            raise ValueError("Unable to open this video.")
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        frames = float(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        width = float(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = float(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if not all(math.isfinite(v) and v > 0 for v in (fps, frames, width, height)):
            raise ValueError("Unable to read video metadata.")
        if frames/fps > 30.1 or width*height > 3840*2160 or fps > 120:
            raise ValueError("Use a video up to 30 seconds, 4K resolution and 120 FPS.")
        duration=frames/fps
        count=min(12,max(1,math.ceil(duration/.75)))
        step=max(.75,duration/count)
        indices=sorted(set(min(int(frames)-1,round(i*step*fps)) for i in range(count)))
        snippets=[]
        analysed=set()
        matches=[]
        candidates=[]
        sampled=[]
        deadline=time.monotonic()+70
        def save_text(snippet,index,enhanced=False):
            if not snippet:
                return
            if snippet not in snippets:
                snippets.append(snippet)
            keyword,uncertain=rental_match(snippet,enhanced)
            if keyword and (not any(m["seconds"]==index/fps for m in matches) or not uncertain and any(m["seconds"]==index/fps and m["uncertain"] for m in matches)):
                matches[:]=[m for m in matches if m["seconds"]!=index/fps]
                matches.append(dict(seconds=index/fps,keyword=keyword,text=snippet,uncertain=uncertain))
        current=0
        for index in indices:
            if time.monotonic()>=deadline-30:
                break
            if duration<12 and fps<=60:
                while current<index:
                    if not capture.grab():
                        break
                    current+=1
                ok,frame=capture.read()
                current+=1
            else:
                capture.set(cv2.CAP_PROP_POS_FRAMES,index)
                ok,frame=capture.read()
            if not ok:
                continue
            h,w=frame.shape[:2]
            scale=min(1.0,1280/max(h,w))
            if scale<1:
                frame=cv2.resize(frame,(max(1,int(w*scale)),max(1,int(h*scale))),interpolation=cv2.INTER_AREA)
            crop,area,wide=paper_region(frame)
            if crop is not None:
                candidates.append((area,index,crop,wide))
            sampled.append((index,frame,area))
        # Reserve time for restoration on difficult signs. Start with the two
        # largest candidate frames instead of spending the whole budget on full frames.
        ranked=sorted(sampled,key=lambda item:item[2],reverse=True)
        def read_raw(item):
            index,frame,_=item
            try:
                snippet=pytesseract.image_to_string(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),config="--psm 3",timeout=5).strip()[:4000]
                save_text(snippet,index)
            except RuntimeError:
                pass
            analysed.add(index)
        initial=ranked[:2] if candidates else ranked[:4]
        for item in initial:
            if time.monotonic()>=deadline-30:
                break
            read_raw(item)
        # Try the largest sign regions at all four orientations, with local
        # background removal for faint handwriting and a single-line OCR pass.
        # Keep this bounded for the public free-hosting instance.
        if not any(not x["uncertain"] for x in matches):
            top=sorted(candidates,key=lambda item:item[0],reverse=True)[:4]
            for rotation in ((270,90,180,0) if width>height else (180,0,270,90)):
                if time.monotonic()>=deadline or any(not x["uncertain"] for x in matches) or len(matches)>=2:
                    break
                for area,index,crop,wide in top:
                    if time.monotonic()>=deadline or any(not x["uncertain"] for x in matches) or len(matches)>=2:
                        break
                    for threshold in (4,2,3):
                        if time.monotonic()>=deadline:
                            break
                        try:
                            snippet=pytesseract.image_to_string(enhance_line(wide if rotation in (90,270) else crop,rotation,threshold),config="--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789\\ ",timeout=5).strip()[:4000]
                            save_text(snippet,index,True)
                            analysed.add(index)
                            if any(not x["uncertain"] for x in matches) or len(matches)>=2:
                                break
                        except RuntimeError:
                            pass
        for item in ranked:
            if time.monotonic()>=deadline or item[0] in analysed:
                continue
            read_raw(item)
        if not analysed:
            raise ValueError("No frames could be analysed. Try a shorter MP4.")
        return "\n\n--- sampled frame ---\n\n".join(snippets), len(analysed), matches
    finally:
        capture.release()

def create_sample_video(path):
    """Generate a small fictional rental sign video, not actual property data."""
    frame = np.full((480, 800, 3), 255, dtype=np.uint8)
    cv2.rectangle(frame, (30, 30), (770, 450), (20, 20, 20), 5)
    for content, y, scale in [("COMMERCIAL SPACE", 140, 1.55),
                              ("FOR RENT", 260, 2.5),
                              ("SAMPLE ONLY", 375, 1.8)]:
        size, _ = cv2.getTextSize(content, cv2.FONT_HERSHEY_SIMPLEX, scale, 3)
        cv2.putText(frame, content, ((800-size[0])//2, y),
                    cv2.FONT_HERSHEY_SIMPLEX, scale, (0,0,0), 3, cv2.LINE_AA)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 5, (800, 480))
    try:
        if not writer.isOpened():
            raise RuntimeError("Unable to generate sample.")
        for _ in range(15):
            writer.write(frame)
    finally:
        writer.release()

@app.post("/sample")
def sample():
    if not BUSY.acquire(blocking=False):
        return page("Another video is being processed. Wait a moment and try again.",status=503)
    try:
        with tempfile.TemporaryDirectory(prefix="commercial-ocr-") as folder:
            file = Path(folder)/"sample.avi"
            create_sample_video(file)
            text, frames, matches = extract_video(file)
        return page(result=dict(location="Synthetic sample (not a real property)",lat=None,lon=None,text=text,frames=frames,matches=matches))
    except Exception:
        return page("Sample processing failed. Please try again.",status=500)
    finally:
        BUSY.release()

@app.post("/analyze")
def analyze():
    if request.form.get("consent") != "yes":
        return page("Permission to process the recording is required.", status=400)
    uploads = [f for f in [request.files.get("video"), request.files.get("recording")] if f and f.filename]
    if len(uploads) > 1:
        return page("Choose either a video file or a phone recording, not both.", status=400)
    uploaded = uploads[0] if uploads else None
    if not uploaded or not uploaded.filename:
        return page("Choose a video first.", status=400)
    ext = Path(secure_filename(uploaded.filename)).suffix.lower()
    if ext not in {".mp4",".avi",".mov",".mkv"}:
        return page("Choose an MP4, AVI, MOV or MKV video.", status=400)
    location = request.form.get("location","").strip()[:200]
    lat_raw, lon_raw = request.form.get("latitude","").strip(), request.form.get("longitude","").strip()
    lat = lon = None
    if lat_raw or lon_raw:
        try:
            lat, lon = float(lat_raw),float(lon_raw)
            if not (math.isfinite(lat) and math.isfinite(lon) and -90<=lat<=90 and -180<=lon<=180):
                raise ValueError()
        except ValueError:
            return page("Enter both valid coordinates or leave both blank.",status=400)
    if not BUSY.acquire(blocking=False):
        return page("Another video is being processed. Wait a moment and try again.",status=503)
    try:
        with tempfile.TemporaryDirectory(prefix="commercial-ocr-") as folder:
            file = Path(folder)/("capture"+ext)
            uploaded.save(file)
            text, frames, matches = extract_video(file)
        return page(result=dict(location=location,lat=lat,lon=lon,text=text,frames=frames,matches=matches))
    except ValueError as error:
        return page(str(error),status=400)
    except Exception:
        return page("Video processing failed. Try a smaller, valid video.",status=500)
    finally:
        BUSY.release()

if __name__=="__main__":
    app.run(host="127.0.0.1",port=5000,debug=False)
