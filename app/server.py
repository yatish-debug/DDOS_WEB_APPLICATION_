from flask import Flask, request, jsonify
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
import time

app = Flask(__name__)

REQUEST_COUNTER = Counter(
    "app_http_requests_total",
    "Total HTTP requests",
    ["path", "method", "status", "client_ip"],
)
REQUEST_LATENCY = Histogram(
    "app_http_request_duration_seconds",
    "HTTP request latency",
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5),
    labelnames=("path", "method"),
)


def get_client_ip() -> str:
    # In real deployments, honor X-Forwarded-For. Here we use direct remote_addr.
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        return xff.split(",")[0].strip()
    return request.remote_addr or "unknown"


@app.before_request
def start_timer():
    request._start_time = time.time()


@app.after_request
def record_metrics(response):
    try:
        duration = time.time() - getattr(request, "_start_time", time.time())
        path = request.path
        method = request.method
        status = str(response.status_code)
        client_ip = get_client_ip()
        REQUEST_COUNTER.labels(path=path, method=method, status=status, client_ip=client_ip).inc()
        REQUEST_LATENCY.labels(path=path, method=method).observe(duration)
    except Exception:
        pass
    return response


@app.route("/")
def index():
    return jsonify({"status": "ok"})


@app.route("/api/")
def api_root():
    return jsonify({"message": "api ok"})


@app.route("/login", methods=["GET", "POST"])
def login():
    # Simulates a hot endpoint
    return jsonify({"login": "ready"})


@app.route("/slow")
def slow():
    time.sleep(0.5)
    return jsonify({"slow": True})


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)