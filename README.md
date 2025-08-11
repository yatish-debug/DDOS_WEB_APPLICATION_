# DDoS Protection System for Cloud: Architecture and Tool (Ready-to-Run PoC)

This repository provides a production-inspired, cloud-agnostic DDoS protection demo you can run locally with Docker Compose. It includes:

- Edge-like ingress (OpenResty/NGINX) with per-client rate limiting and dynamic IP blocking via Redis (no reloads)
- A sample web app (Flask) exporting Prometheus metrics with per-path and per-client visibility
- A lightweight controller `ddos-guardian` that detects anomalies from Prometheus and pushes mitigations by blocking abusive IPs (via Redis) with auto-expiry
- Observability: Prometheus, Grafana (pre-provisioned dashboard), NGINX Prometheus exporter
- Prometheus alert rules for anomaly detection and SLO burn
- k6 script to simulate a hot-endpoint flood attack

You can extend this to cloud providers (Cloudflare/AWS WAF/GCP Cloud Armor) by wiring provider API credentials and enabling the optional code stubs.


## Quick start

Prerequisites:
- Docker and Docker Compose

Steps:
1. Copy environment example and adjust if needed
   ```bash
   cp .env.example .env
   ```
2. Start the stack
   ```bash
   docker compose up -d --build
   ```
3. Open the following in your browser:
   - App via NGINX (protected): `http://localhost:8080/`
   - Prometheus: `http://localhost:9090/`
   - Grafana: `http://localhost:3000/` (login: `admin` / `admin`)
     - Dashboard auto-provisioned: “DDoS Overview”


## What’s running

- openresty (NGINX + Lua): L7 ingress proxy with per-IP rate limiting and Redis-backed dynamic blocklist
- app: Flask sample service with endpoints `/`, `/api/`, `/login`, `/slow` and Prometheus metrics at `/metrics`
- redis: Stores temporary IP blocks with TTL set by `ddos-guardian`
- ddos-guardian: A controller that pulls Prometheus metrics, detects anomalies, and writes offending IPs to Redis
- prometheus: Scrapes app metrics and NGINX exporter; loads alert rules
- nginx-exporter: Exposes NGINX metrics from `stub_status` for Prometheus
- grafana: Pre-provisioned Prometheus datasource and a dashboard


## Simulate an attack and see auto-mitigation

1. Generate normal baseline traffic (optional) in another shell:
   ```bash
   docker compose exec k6 sh -lc "k6 run /scripts/baseline.js"
   ```

2. Launch a hot-endpoint flood to `/login`:
   ```bash
   docker compose exec k6 sh -lc "k6 run /scripts/hot-endpoint.js"
   ```

3. Watch Grafana dashboard (“DDoS Overview”):
   - RPS rises; hot endpoint share spikes
   - ddos-guardian detects anomaly (z-score or hot endpoint > 60%)
   - Offending IPs are added to Redis with TTL -> OpenResty blocks via Lua in real-time (HTTP 403)

4. Observe recovery:
   - As traffic normalizes, blocked IP entries expire automatically
   - Dashboard returns to normal


## Key environment variables (.env)

- PROMETHEUS_URL: default `http://prometheus:9090`
- REDIS_URL: default `redis://redis:6379/0`
- BLOCK_TTL_SECONDS: TTL for IP blocks (default `900`)
- ANOMALY_ZSCORE: z-score threshold (default `6.0`)
- HOT_ENDPOINT_SKEW: hot endpoint share threshold (default `0.6`)
- PER_IP_RPS_LIMIT: per-IP RPS threshold to consider IP abusive (default `50`)

Optional (for future cloud integration):
- CF_API_TOKEN, CF_ZONE_ID (Cloudflare)
- AWS credentials for AWS WAF (not wired by default)


## Endpoints

- App via proxy: `http://localhost:8080/`
  - `/` simple OK
  - `/api/` simulated API
  - `/login` hot endpoint used in demo
  - `/slow` simulates heavy processing
- Metrics:
  - App: `http://localhost:8000/metrics` (internal)
  - NGINX exporter: `http://localhost:9113/metrics` (internal)
  - Prometheus: `http://localhost:9090/`
- NGINX status (internal): `http://openresty:8080/stub_status`


## Tuning

- NGINX rate limits: see `openresty/conf.d/app.conf` (`limit_req_zone` and per-location `limit_req`)
- ddos-guardian thresholds: set via `.env`
- Alerting rules: `prometheus/alerts.yml`
- Grafana dashboard: `grafana/dashboards/ddos.json`


## Clean up

```bash
docker compose down -v
```


## Extending to cloud providers

- Cloudflare: Provide `CF_API_TOKEN` and `CF_ZONE_ID` in `.env` and extend `ddos-guardian` to call the Cloudflare Firewall API (stubs provided in code comments)
- AWS WAF: Add Terraform and credentials; wire additional mitigation calls from `ddos-guardian`


## Security notes

This is a PoC. For production:
- Terminate TLS at the edge and enforce HSTS
- Use Anycast CDN + managed DDoS/WAF before your origin
- Store logs centrally, enforce least privilege on automation tokens
- Run chaos drills and load tests regularly