# Detection of Available Commercial Spaces

A smart-city academic team project, **Towards a Smart City Solution: Utilizing Mobile Video for Real-Time Detection of Available Commercial Spaces**, with Kanishka P G as a co-author at Velalar College of Engineering and Technology.

These mobile-friendly web adaptations help users identify potential commercial rental signs from short videos rather than relying solely on listings.

## Website

**[Try the live GitHub Pages demo](https://kanishkageetha.github.io/detection-of-available-commercial-spaces/)**

**[Try the live Python/OpenCV version on Render](https://commercial-space-finder.onrender.com/)** (free hosting may take a minute to wake up).

The GitHub Pages edition (`index.html`) runs real OCR in the browser using Tesseract.js. Try the fictional sample video or upload a short recording. If automatic sampling misses a difficult sign, pause the video at the clearest frame and select **Analyse current frame**. No video is submitted to a backend. The Python/OpenCV implementation (`public_demo.py`) provides a separate server-side demo for local or Render hosting.

## Features

- Record a short video on a phone or upload an existing recording.
- Add a location label and optional GPS coordinates with explicit browser permission.
- Sample video frames and extract text using Tesseract OCR (Python/OpenCV server edition; canvas/Tesseract.js browser edition).
- Highlight rental phrases (such as "For Rent" and "To Let") with sample timestamps. A denser frame scan and rotated, high-contrast light-sign crop can help with faint or rotated writing (0°, 90°, 180° and 270°). When only RENT/LEASE or a damaged phrase is recognised in an enhanced crop, it is labelled as a possible match requiring review, not a confirmed full phrase.
- Open the recording location on OpenStreetMap when coordinates are supplied.
- Try a fictional rental-sign video without uploading personal data.
- Process media temporarily, with no shared database in the public demo.

## Architecture

```text
Mobile camera / video upload + optional GPS
                |
                v
       Flask upload validation
                |
                v
       OpenCV frame sampling
                |
                v
   Tesseract OCR + keyword filtering
                |
                v
 Timestamped matches + location map link
```

**Technology:** Python, Flask, OpenCV, Tesseract OCR, NumPy, HTML/CSS/JavaScript, Tesseract.js, browser geolocation, OpenStreetMap, Docker and Gunicorn.

## Run the public demo locally

Install Python 3.11+ and Tesseract OCR (English language data), with Tesseract available on PATH.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-public.txt
python public_demo.py
```

Open http://127.0.0.1:5000. Select **Run sample video** to test the actual OCR pipeline without uploading a recording.

Use a video of 30 seconds or less, with the full request below 12 MB. GPS is optional, and refers to the recording location, not a per-frame track.

## Deployment

For GitHub Pages, publish the main branch root. The static website uses an external Tesseract.js CDN and English OCR model files; internet access is needed on the first run. The Dockerfile installs the OCR engine and launches Gunicorn on the hosting service's PORT. See [DEPLOY-PUBLIC.md](DEPLOY-PUBLIC.md) for Render configuration.

## Academic design vs. this web adaptation

The academic paper describes mobile camera and GPS integration, video compression, Firebase Authentication and Cloud Storage, Python image processing, geotagged results and a dynamic map. This repository includes an accessible, non-persistent Flask adaptation of the core camera/GPS/OCR workflow; Firebase authentication, Firebase storage, per-frame GPS, and a fully interactive multi-marker map are not implemented here.

The original local SQLite prototype is retained as `app.py`, with `requirements.txt`. Do not deploy that version publicly because all saved leads are shared.

## Validation and limits

Local checks passed for the health endpoint, synthetic sample OCR, video upload, coordinate handling, rental-keyword detection, map link, input validation and request isolation. These are functional checks, not a benchmark of real-world detection accuracy. OCR matches are potential leads and require human verification; they do not establish property availability.
