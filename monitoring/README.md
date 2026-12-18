# Set B Q2 · Food Ordering Application Performance

Use Ubuntu in WSL with the existing Q1 deployment, Python 3, curl, kubectl and OpenSSL. No Helm chart, exporter or additional application build is required.

## Verified 18 December 2026

At 08:43:38 UTC all five pods were Ready with zero restarts and the MySQL PVC was Bound. Prometheus reported UP. During a bounded 1,800-request menu traffic run, the endpoint showed 1,169 successful menu requests cumulatively at the evidence snapshot. The raw queries returned 4.148 requests/s, P95 of 2.065 ms and an empty 5xx vector. Grafana returned numeric data through its datasource API for all four panels, including the zero fallback and availability 1. Instant queries and chart samples use slightly different timestamps.

The live rule evaluated successfully and stayed Normal. The temporary test group used Grafana's default 60-second interval. Its evaluation timestamps show Pending at 08:40:30 and Firing at 08:42:30 UTC. The test rule was removed at 08:43:23. The live group evaluates every 30 seconds. No production latency was injected.

- [Queries, panel samples, metrics and cluster output](verification.txt)
- [Recorded simulation states](simulation.txt)
- [Dashboard exported from Grafana](dashboard-export.json)
- [Prometheus configuration](../prometheus/prometheus.yml) and [Grafana alert provisioning](alert.yaml)

## Reproduce

```bash
cd /mnt/d/SSED-Exam/SSED-ESE-Set-B
kubectl config current-context  # minikube
df -h /mnt/c /mnt/d
bash monitoring/deploy.sh
kubectl -n food-ordering get deploy,pods,svc
```

Use a separate Ubuntu terminal for each missing forward. Leave existing forwards running.

```bash
kubectl -n food-ordering port-forward svc/frontend 18080:80
kubectl -n food-ordering port-forward svc/prometheus 9090:9090
kubectl -n food-ordering port-forward svc/grafana 3000:3000
```

The Services are cluster-local. Keep the forwards on loopback. Grafana allows anonymous viewing for this lab. The scripts use the generated food-grafana administrator Secret in memory. Do not display Secret contents in evidence.

Both monitoring containers request 50m CPU and 96 MiB and are capped at 500m and 384 MiB each. Prometheus keeps six hours with a 128 MB retention target (WAL and active data can use extra space). Monitoring history is ephemeral. Recreating pods reloads provisioned resources but loses local history. The existing MySQL PVC is untouched.

## Capture evidence

1. Open [Campus Eats](http://localhost:18080/) and [Prometheus Targets](http://localhost:9090/targets). Expand food-ordering-spring. The backend Service is scraped every 15 seconds at http://backend.food-ordering.svc.cluster.local:8080/actuator/prometheus. Capture the UP state and last scrape.
2. Start read-only menu traffic in a separate terminal. Allow at least two scrapes for rates and approximately five minutes for a full window.

```bash
bash monitoring/traffic.sh 1200
```

3. Capture the Spring metrics, resources, live queries and Grafana panel samples.

```bash
curl -fsS http://localhost:18080/actuator/prometheus | grep -E '^http_server_requests_seconds_(count|bucket).*uri="/api/menu"' | tail -6
kubectl -n food-ordering get pods,svc
python3 monitoring/check.py
```

4. Paste each expression into [Prometheus](http://localhost:9090/query), click Execute and capture the expression and Table or Graph. The verification script also prints query links.

### HTTP request rate

```promql
sum(rate(http_server_requests_seconds_count[5m]))
```

Average requests per second across all HTTP series over the previous five minutes, including probes and scrapes.

### P95 latency

```promql
histogram_quantile(0.95, sum by (le) (rate(http_server_requests_seconds_bucket[5m])))
```

Combine per-second histogram bucket increases by upper bound before estimating the 95th percentile in seconds. This is an estimate, not a maximum.

### HTTP 5xx response rate

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
```

Average server error responses per second over five minutes. With no matching status series, Prometheus returns an empty vector. Capture that raw result and run the dashboard expression below to display zero. A missing scrape can also yield zero, so check availability.

```promql
(sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))) or vector(0)
```

5. Capture all four panels on [Food Ordering Application Performance](http://localhost:3000/d/food-performance/food-ordering-application-performance?from=now-30m&to=now). The fourth panel uses `up{job="food-ordering-spring"}` because kube-state-metrics is absent. It represents Service scrape success, not individual pod readiness. Use kubectl for pod readiness. The provisioned model is dashboard.json. To export the deployed Grafana model again, run `python3 monitoring/check.py --export`.

6. Open [Alert rules](http://localhost:3000/alerting/list) and expand **Food API P95 above 1 second**. [View the rule](http://localhost:3000/alerting/grafana/food-p95/view). Capture its query, threshold, evaluation interval, pending period and status.

The live rule evaluates every 30 seconds. Query A filters the P95 vector using `and` with a rate of at least 1 request/s across the same five minutes. Below the gate the query returns no data, treated as OK. Query errors remain errors. Threshold B requires strictly more than 1 second continuously for two minutes. An intervening normal evaluation resets the pending period.

### Controlled alert test

```bash
python3 -u monitoring/check.py --simulate
```

Refresh the alert list during the run. Capture **Food API SIMULATION 1.25s** in Pending and Firing, or capture the recorded terminal states with `cat monitoring/simulation.txt`. The script copies the deployed threshold and hold time into a separate group, replacing only the query inputs with `vector(1.25) and (vector(2) >= 1)`. These represent synthetic 1.25 seconds and 2 requests/s. The live rule and application metrics remain unchanged. The script removes its temporary rule 45 seconds after detecting firing. No external notification is needed.
