import os
from flask import Flask, jsonify
from urllib.request import Request, urlopen
from urllib.error import URLError
import time

app = Flask(__name__)

@app.route("/")
def home():
    return jsonify({
        "status": "online",
        "name": "ytx-api"
    })

@app.route("/check")
def check():
    targets = {
        "youtube": "https://www.youtube.com/generate_204",
        "google": "https://www.google.com/generate_204"
    }

    results = {}

    for name, url in targets.items():
        started = time.time()

        try:
            request = Request(
                url,
                headers={"User-Agent": "Mozilla/5.0"}
            )
            with urlopen(request, timeout=10) as response:
                results[name] = {
                    "reachable": True,
                    "http_status": response.status,
                    "latency_ms": round(
                        (time.time() - started) * 1000
                    )
                }
        except Exception as error:
            results[name] = {
                "reachable": False,
                "error": type(error).__name__
            }

    return jsonify(results)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
