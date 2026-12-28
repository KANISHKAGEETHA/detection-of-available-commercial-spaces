# Commercial Space Finder — public demo
Add public_demo.py, requirements-public.txt, Dockerfile and .dockerignore to the existing GitHub repository root. Keep app.py and requirements.txt unchanged.

For Render: New Web Service, select the commercial-space repository, Docker runtime, main branch, root blank, Dockerfile ./Dockerfile, free instance if available, health check /health. The container listens on Render's PORT (defaults to 10000). No secrets or external service credentials required.

Test: open the generated HTTPS URL, first /health. Use the built-in synthetic sample, then use a permitted recording of a rental sign, under 12 MB (including form overhead), 30 seconds or shorter. Review the output; no OCR result verifies a property's availability. GPS is optional and browser permission is requested only via the button.

The public demo has no shared SQLite persistence and is intentionally separate from the local prototype. Files are temporarily processed and discarded on completion. The public endpoint has a single concurrent processing slot and bounded OCR sampling (up to twelve sampled frames and bounded fallback OCR attempts). This is a recruiter demonstration, not production hosting.

The project paper describes camera/GPS, Firebase, OpenCV/Tesseract, rental-keyword filtering and map visualisation. This public web adaptation supports mobile camera upload, optional GPS, sampled-frame OCR, timestamped keyword matches, and an explicit OpenStreetMap link. It does not implement Firebase accounts, shared storage, per-frame GPS or native Android. The sample is fictional and does not establish overall detection accuracy.
