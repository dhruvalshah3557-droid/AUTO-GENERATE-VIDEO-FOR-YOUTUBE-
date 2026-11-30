from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory

from generator.brand import FORMATS, OUTPUT
from generator.campaigns import CAMPAIGNS
from generator.growth import growth_report
from generator.pipeline import generate_brand_video, list_ready_ads
from generator.trends import trend_plan

app = Flask(__name__, template_folder="web", static_folder="web/static")


@app.get("/")
def home():
    return render_template(
        "index.html",
        videos=list_ready_ads(),
        campaigns=CAMPAIGNS,
        formats=FORMATS,
    )


@app.get("/api/status")
def status():
    return jsonify({"ads": list_ready_ads(), "campaigns": list(CAMPAIGNS), "formats": FORMATS})


@app.get("/api/trends")
def trends():
    try:
        limit = max(1, min(int(request.args.get("limit", 5)), 8))
    except ValueError:
        limit = 5
    fmt = request.args.get("format", "vertical")
    if fmt not in FORMATS:
        return jsonify({"error": f"Unknown format: {fmt}"}), 400
    region = request.args.get("region", "US")[:2].upper() or "US"
    ideas = trend_plan(limit=limit, region=region, fmt=fmt)
    return jsonify({"region": region, "format": fmt, "ideas": ideas, "growth": growth_report()})


@app.get("/api/growth")
def growth():
    return jsonify(growth_report())


@app.post("/api/generate/<campaign>/<fmt>")
def generate(campaign: str, fmt: str):
    if campaign not in CAMPAIGNS:
        return jsonify({"error": f"Unknown campaign: {campaign}"}), 400
    if fmt not in FORMATS:
        return jsonify({"error": f"Unknown format: {fmt}"}), 400
    try:
        result = generate_brand_video(fmt, campaign)
    except Exception as exc:
        return jsonify({"error": str(exc), "campaign": campaign, "format": fmt}), 500
    result["media_url"] = f"/media/{Path(result['video']).name}"
    return jsonify(result)


@app.get("/media/<path:name>")
def media(name: str):
    return send_from_directory(OUTPUT, name)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5173, debug=False)
