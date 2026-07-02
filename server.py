"""
Psyche · analysis web service  (free Render web service, no cron)
-----------------------------------------------------------------
Same job as the cron, but triggered ON DEMAND instead of on a schedule, so it
runs on Render's free tier (no credit card). Hit /rebuild when you want fresh
clusters; the rest of the time the service sleeps and costs nothing.

Endpoints:
  GET /                       health + info
  GET /rebuild?token=SECRET   recompute KMeans clusters, write population_stats
  GET /clusters               return the current stored clusters (convenience)

Env (set in the Render dashboard):
  SUPABASE_URL, SUPABASE_SERVICE_KEY   (as before)
  REBUILD_TOKEN                        secret that guards /rebuild
"""
import os
import json
import urllib.request

from flask import Flask, request, jsonify

import build_population as bp   # reuse fetch_readings / build / write_stats

app = Flask(__name__)
TOKEN = os.environ.get("REBUILD_TOKEN", "")


@app.get("/")
def home():
    return jsonify(service="psyche-analysis", ok=True,
                   usage="GET /rebuild?token=… to recompute clusters")


@app.get("/rebuild")
def rebuild():
    if not TOKEN or request.args.get("token") != TOKEN:
        return jsonify(ok=False, error="unauthorized"), 401
    try:
        rows = bp.fetch_readings()
        payload = bp.build(rows)
        status = bp.write_stats(payload)
        return jsonify(ok=True, count=payload["count"], k=payload["k"],
                       clusters=payload["clusters"], wrote_http=status)
    except Exception as e:                       # surface the reason in the response
        return jsonify(ok=False, error=str(e)), 500


@app.get("/clusters")
def clusters():
    try:
        req = urllib.request.Request(
            f"{bp.URL}/rest/v1/population_stats?select=payload,updated_at&id=eq.1",
            headers={"apikey": bp.KEY, "Authorization": f"Bearer {bp.KEY}"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)
        return jsonify(data[0] if data else {"empty": True})
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
