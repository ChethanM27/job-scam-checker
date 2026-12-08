"""
Flask front end. Two routes:

    GET/POST /        the form, and the result below it
    POST /api/check   the same check as JSON, for scripts and tests

    python app.py     # http://localhost:5000
"""

import os

from flask import Flask, jsonify, render_template, request

from scamcheck import check

app = Flask(__name__)
MAX_TEXT_CHARS = 20_000      # a job post is never this long; stops huge pastes


def _int_or_none(value):
    """Form fields arrive as strings; blank means 'not provided'."""
    try:
        return int(value) if str(value).strip() else None
    except ValueError:
        return None


def _run(form):
    return check(
        text=(form.get("text") or "")[:MAX_TEXT_CHARS],
        website=form.get("website", ""),
        email=form.get("email", ""),
        postings=_int_or_none(form.get("postings", "")),
        hires=_int_or_none(form.get("hires", "")),
    )


@app.route("/", methods=["GET", "POST"])
def index():
    result = None
    if request.method == "POST" and request.form.get("text", "").strip():
        result = _run(request.form)
    return render_template("index.html", result=result, form=request.form)


@app.route("/api/check", methods=["POST"])
def api_check():
    data = request.get_json(silent=True) or {}
    if not str(data.get("text", "")).strip():
        return jsonify({"error": "text is required"}), 400
    return jsonify(_run(data))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
