
import os
import re
import time

from flask import Flask, jsonify, request, Response
from urllib.request import Request, urlopen
from urllib.error import HTTPError


app = Flask(__name__)

DEFAULT_VIDEO_ID = "M7lc1UVf-VE"
MAX_IMAGE_SIZE = 5 * 1024 * 1024


def valid_video_id(video_id):
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id))


def probe(url):
    started = time.monotonic()

    req = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0"
        }
    )

    try:
        with urlopen(req, timeout=15) as response:
            return {
                "responded": True,
                "http_status": response.status,
                "latency_ms": round(
                    (time.monotonic() - started) * 1000
                )
            }

    except HTTPError as error:
        return {
            "responded": True,
            "http_status": error.code
        }

    except Exception as error:
        return {
            "responded": False,
            "error": type(error).__name__
        }


@app.route("/")
def home():
    return jsonify({
        "name": "ytx-api",
        "status": "online",
        "version": "3.0"
    })


@app.route("/check")
def check():
    return jsonify({
        "google": probe(
            "https://www.google.com/generate_204"
        ),
        "youtube": probe(
            "https://www.youtube.com/generate_204"
        )
    })


@app.route("/video-check")
def video_check():
    video_id = request.args.get(
        "id", DEFAULT_VIDEO_ID
    ).strip()

    if not valid_video_id(video_id):
        return jsonify({
            "error": "Invalid video ID"
        }), 400

    return jsonify({
        "video_id": video_id,

        "watch_page": probe(
            f"https://www.youtube.com/watch?v={video_id}"
        ),

        "thumbnail": probe(
            f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
        ),

        "embed_page": probe(
            f"https://www.youtube.com/embed/{video_id}"
        )
    })


@app.route("/thumbnail")
def thumbnail():
    video_id = request.args.get(
        "id", DEFAULT_VIDEO_ID
    ).strip()

    if not valid_video_id(video_id):
        return jsonify({
            "error": "Invalid video ID"
        }), 400

    url = (
        f"https://i.ytimg.com/vi/"
        f"{video_id}/hqdefault.jpg"
    )

    req = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0"
        }
    )

    try:
        with urlopen(req, timeout=15) as upstream:
            content_type = upstream.headers.get_content_type()

            if not content_type.startswith("image/"):
                return jsonify({
                    "error": "Unexpected content type"
                }), 502

            data = upstream.read(MAX_IMAGE_SIZE + 1)

            if len(data) > MAX_IMAGE_SIZE:
                return jsonify({
                    "error": "Image too large"
                }), 502

            return Response(
                data,
                mimetype=content_type,
                headers={
                    "Cache-Control": "public, max-age=3600",
                    "X-Content-Type-Options": "nosniff"
                }
            )

    except HTTPError as error:
        return jsonify({
            "error": "YouTube returned an HTTP error",
            "status": error.code
        }), 502

    except Exception as error:
        return jsonify({
            "error": "Request failed",
            "type": type(error).__name__
        }), 502


@app.route("/watch")
def watch():
    video_id = request.args.get(
        "id", DEFAULT_VIDEO_ID
    ).strip()

    if not valid_video_id(video_id):
        return jsonify({
            "error": "Invalid video ID"
        }), 400

    html = f"""
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport"
              content="width=device-width, initial-scale=1">

        <title>YTX Player</title>

        <style>
            body {{
                margin: 0;
                padding: 24px;
                background: #111;
                color: white;
                font-family: Arial, sans-serif;
            }}

            .player {{
                width: 100%;
                max-width: 1000px;
                margin: 40px auto;
                aspect-ratio: 16 / 9;
            }}

            iframe {{
                width: 100%;
                height: 100%;
                border: 0;
            }}

            h2 {{
                max-width: 1000px;
                margin: 20px auto;
            }}
        </style>
    </head>

    <body>
        <h2>YTX Player</h2>

        <div class="player">
            <iframe
                src="https://www.youtube.com/embed/{video_id}"
                title="YouTube video player"
                allow="accelerometer; autoplay; clipboard-write;
                       encrypted-media; gyroscope;
                       picture-in-picture; web-share"
                allowfullscreen>
            </iframe>
        </div>

        <p style="text-align:center">
            Video ID: {video_id}
        </p>
    </body>
    </html>
    """

    return Response(
        html,
        mimetype="text/html"
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))

    app.run(
        host="0.0.0.0",
        port=port
    )
