"""Run the demo workload or the Prometheus forecast exporter."""
import json
import math
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from urllib.parse import urlencode
from urllib.request import urlopen

QUERY = 'sum(rate(demo_requests_total{job="workload"}[30s]))'
BASE = os.getenv("PROMETHEUS_URL", "http://prometheus:9090")
lock = Lock()
requests = 0
last = (0, 0)


def predict(values):
    """Forecast three 10s steps ahead. Bound extrapolation on noisy ramps."""
    if len(values) < 6 or any(not math.isfinite(x) or x < 0 for x in values):
        raise ValueError("Need six valid readings")
    a, b, c, d, e, f = values[-6:]
    slope = (-5*a - 3*b - c + d + 3*e + 5*f) / 35
    return min(2*f, max(0, f + 3*slope))


def history(now):
    params = urlencode(dict(query=QUERY, start=now-590, end=now, step=10))
    with urlopen(BASE + "/api/v1/query_range?" + params, timeout=4) as response:
        rows = json.load(response)["data"]["result"][0]["values"]
    if now - rows[-1][0] > 10 or any(y[0]-x[0] != 10 for x,y in zip(rows,rows[1:])):
        raise ValueError("Missing samples")
    return [float(v) for _, v in rows]


def refresh():
    global last
    model = predict
    if os.getenv("MODEL") == "transformer":
        from model import load
        model = load()
    while True:
        try:
            values = history(int(time.time()))
            predict(values)
            result = model(values)
            if not math.isfinite(result):
                raise ValueError("Invalid forecast")
            last = (time.monotonic(), result)
        except (LookupError, ValueError, OSError) as error:
            print(error, flush=True)
        time.sleep(10)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        global requests
        if self.path == "/health":
            body = "ok"
        elif self.path == "/metrics":
            if self.server.exporter:
                stamp, value = last
                fresh = bool(stamp and time.monotonic()-stamp < 25)
                body = f"forecast_ready {int(fresh)}\n"
                if fresh:
                    body += f"forecast_rps {value}\n"
            else:
                body = f"# TYPE demo_requests_total counter\ndemo_requests_total {requests}\n"
        elif self.path == "/" and not self.server.exporter:
            with lock:
                requests += 1
            body = "ok"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("", 8080), Handler)
    server.exporter = sys.argv[1:] == ["exporter"]
    if server.exporter:
        Thread(target=refresh, daemon=True).start()
    server.serve_forever()
