
import os
import re
import time

from flask import Flask, jsonify, request, Response
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


app = Flask(__name__)

DEFAULT_VIDEO_ID = "M7lc1UVf-VE"

TEST_VIDEO_URL = (
    "https://interactive-examples.mdn.mozilla.net/"
    "media/cc0-videos/flower.mp4"
)


def valid_video_id(video_id):
    return bool(
        re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id)
    )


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
        "version": "4.0"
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

            data = upstream.read(5 * 1024 * 1024 + 1)

            if len(data) > 5 * 1024 * 1024:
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
            "error": "YouTube HTTP error",
            "status": error.code
        }), 502

    except Exception as error:
        return jsonify({
            "error": type(error).__name__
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
    </body>
    </html>
    """

    return Response(html, mimetype="text/html")


@app.route("/test-video")
def test_video():
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "video/mp4,*/*"
    }

    client_range = request.headers.get("Range")

    if client_range:
        headers["Range"] = client_range

    req = Request(
        TEST_VIDEO_URL,
        headers=headers
    )

    try:
        upstream = urlopen(req, timeout=30)

        content_type = upstream.headers.get_content_type()

        if content_type != "video/mp4":
            upstream.close()

            return jsonify({
                "error": "Unexpected content type",
                "content_type": content_type
            }), 502

        response_headers = {
            "Content-Type": "video/mp4",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff"
        }

        for header in (
            "Content-Length",
            "Content-Range",
            "Accept-Ranges",
            "Last-Modified",
            "ETag"
        ):
            value = upstream.headers.get(header)

            if value:
                response_headers[header] = value

        status = upstream.status

        def generate():
            try:
                while True:
                    chunk = upstream.read(64 * 1024)

                    if not chunk:
                        break

                    yield chunk

            finally:
                upstream.close()

        return Response(
            generate(),
            status=status,
            headers=response_headers,
            direct_passthrough=True
        )

    except HTTPError as error:
        content_range = error.headers.get("Content-Range")
        error.close()

        response = jsonify({
            "error": "Upstream HTTP error",
            "status": error.code
        })

        if content_range:
            response.headers["Content-Range"] = content_range

        if error.code == 416:
            response.status_code = 416
        else:
            response.status_code = 502

        return response

    except URLError as error:
        return jsonify({
            "error": "Upstream connection failed",
            "reason": str(error.reason)
        }), 502

    except Exception as error:
        return jsonify({
            "error": "Video streaming failed",
            "type": type(error).__name__
        }), 502


@app.route("/test-player")
def test_player():
    html = """
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">

        <meta name="viewport"
              content="width=device-width, initial-scale=1">

        <title>YTX Video Test</title>

        <style>
            * {
                box-sizing: border-box;
            }

            body {
                margin: 0;
                padding: 24px;
                background: #111;
                color: white;
                font-family: Arial, sans-serif;
            }

            main {
                width: 100%;
                max-width: 1000px;
                margin: 40px auto;
            }

            video {
                width: 100%;
                aspect-ratio: 16 / 9;
                background: black;
                border-radius: 12px;
            }

            .status {
                color: #aaa;
                margin-top: 15px;
            }
        </style>
    </head>

    <body>
        <main>
            <h2>YTX — Video Test 4.0</h2>

            <video
                controls
                playsinline
                preload="metadata">

                <source
                    src="/test-video"
                    type="video/mp4">

                Ваш браузер не поддерживает MP4.
            </video>

            <p class="status">
                Video source: Railway Backend
            </p>
        </main>
    </body>
    </html>
    """

    return Response(html, mimetype="text/html")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))

    app.run(
        host="0.0.0.0",
        port=port
    )
