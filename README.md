# Cynelle Insight
Experimental SaaS for US short-video editing studios. Synthetic training data, no real billing or claims of commercial accuracy.

## Run
Install Docker Desktop, open this folder in a terminal and run `docker compose up --build`. Wait for training and app startup. Open http://localhost:8001 and register. MLflow UI: http://localhost:5000. Stop with Ctrl+C; `docker compose down` preserves volumes. `docker compose down -v` deletes all data.

CSV example: `sample.csv`. Hook 0=other, 1=visual, 2=question. Subtitles 0/1. Historical is channel stayed-to-watch percentage. Each row consumes one prediction. Plans are selected for demonstration only.

Tests: `docker compose run --rm --no-deps app python -m pytest -q`. CI runs on every push; enable required status checks in GitHub branch protection to block merges. Capture a failing run by temporarily changing a test expectation, push, then restore and push again. Do not submit fabricated evidence.

Publish landing folder via Netlify Drop; first save an actual app screenshot as landing/demo.png and replace the localhost CTA with a public demo URL if deployed, or explain local demo requirements. Do not expose this development server publicly without production security hardening.

## Specification
Inputs duration 1–180 seconds, cuts/min 0–180, subtitles 0/1, hook 0/1/2, historical 0–100. All finite. Output 0–100. Invalid batches rejected atomically. Representation invariant: each prediction belongs to one authenticated account, has a timestamp, model version and valid inputs/output; monthly count cannot exceed selected plan. SQLite immediate transaction serializes quota check and insertion. Actual labels can only be updated by owner.

## Operations
Quality SLI: MAE on actual user-entered outcomes; target <=10 percentage points over last 30 days with at least 30 labels. Latency SLI: >=95% successful predictions within 2 seconds over 7 days. Current report shows all retained rows and per-day drift (standardized mean difference); windowed alert evaluation is manual. Synthetic holdout metrics are not live quality.

Alerts: MAE >10 with >=30 labels/30d: investigate; latency compliance <95% with >=20 predictions/7d: investigate; drift >0.5 standard deviations with >=30 rows/day for 2 days: review inputs; health endpoint fails for 5 min: page operator. No automatic alert delivery implemented.

## Delivery checklist
Run clean Docker test, inspect MLflow registered model and metrics, run tests, push public repository, capture CI pass/fail, publish landing, record video. These external actions are not yet verified.
