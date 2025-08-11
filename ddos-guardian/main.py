import os
import time
import statistics
import requests
import redis

PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://prometheus:9090")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
BLOCK_TTL_SECONDS = int(os.getenv("BLOCK_TTL_SECONDS", "900"))
ANOMALY_ZSCORE = float(os.getenv("ANOMALY_ZSCORE", "6.0"))
HOT_ENDPOINT_SKEW = float(os.getenv("HOT_ENDPOINT_SKEW", "0.6"))
PER_IP_RPS_LIMIT = float(os.getenv("PER_IP_RPS_LIMIT", "50"))

# Metric names
APP_REQ = "app_http_requests_total"


def prom_instant(query: str) -> float:
    resp = requests.get(f"{PROMETHEUS_URL}/api/v1/query", params={"query": query}, timeout=5)
    resp.raise_for_status()
    data = resp.json().get("data", {}).get("result", [])
    if not data:
        return 0.0
    try:
        return float(data[0]["value"][1])
    except Exception:
        return 0.0


def prom_vector(query: str) -> list:
    resp = requests.get(f"{PROMETHEUS_URL}/api/v1/query", params={"query": query}, timeout=5)
    resp.raise_for_status()
    return resp.json().get("data", {}).get("result", [])


def block_ip(r: redis.Redis, ip: str, ttl: int):
    try:
        r.setex(f"block:{ip}", ttl, "1")
        print(f"[mitigation] blocked ip={ip} ttl={ttl}s")
    except Exception as e:
        print(f"[error] redis setex failed for {ip}: {e}")


def detect_and_mitigate():
    r = redis.from_url(REDIS_URL)
    window = []
    while True:
        try:
            # Overall RPS over 1s rate
            total_rps = prom_instant(f"sum(rate({APP_REQ}[10s]))")
            window.append(total_rps)
            if len(window) > 600:
                window.pop(0)

            mean = statistics.fmean(window) if window else 0.0
            stdev = statistics.pstdev(window) if len(window) > 2 else 1.0
            stdev = stdev or 1.0
            z = (total_rps - mean) / stdev

            # Hot endpoint skew: share of top path vs total
            top_path_vec = prom_vector(f"topk(1, sum by (path)(rate({APP_REQ}[10s])))")
            top_path_val = float(top_path_vec[0]["value"][1]) if top_path_vec else 0.0
            total_10s = prom_instant(f"sum(rate({APP_REQ}[10s]))")
            skew = (top_path_val / total_10s) if total_10s > 0 else 0.0

            print(f"[metrics] rps={total_rps:.2f} mean={mean:.2f} z={z:.2f} skew={skew:.2f}")

            anomaly = z > ANOMALY_ZSCORE or skew > HOT_ENDPOINT_SKEW

            # Identify abusive IPs by per-IP rate
            offenders = []
            per_ip = prom_vector(f"sum by (client_ip)(rate({APP_REQ}[10s]))")
            for item in per_ip:
                ip = item["metric"].get("client_ip")
                val = float(item["value"][1])
                if val >= PER_IP_RPS_LIMIT:
                    offenders.append((ip, val))

            if anomaly or offenders:
                # Block top offenders even if z-score not tripped, as protection
                offenders = sorted(offenders, key=lambda x: x[1], reverse=True)[:50]
                for ip, rate in offenders:
                    block_ip(r, ip, BLOCK_TTL_SECONDS)
            time.sleep(1)
        except Exception as e:
            print(f"[error] loop: {e}")
            time.sleep(2)


if __name__ == "__main__":
    print("ddos-guardian starting...")
    detect_and_mitigate()