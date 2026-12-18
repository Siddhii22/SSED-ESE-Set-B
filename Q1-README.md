# Campus Eats · Set B Q1

Use Ubuntu in WSL with Docker, the minikube context, kubectl, OpenSSL, curl and Python 3. Keep the original examination paper in README.md.

```bash
cd /mnt/d/SSED-Exam/SSED-ESE-Set-B
df -h /mnt/c /mnt/d
minikube status
kubectl config current-context
# For the authenticated publisher only, build, tag, push and load into Minikube
bash publish-q1.sh
# With published images, other users can start here
bash deploy-q1.sh
kubectl -n food-ordering port-forward service/frontend 18080:80
```

Open http://localhost:18080/ while forwarding. Direct WSL access to the Docker node IP timed out. Test NodePort from inside the node with `minikube ssh -- curl -fsS http://$(minikube ip):30080/api/menu`. The optional Ingress in 07-ingress.yaml uses food.local and requires an nginx Ingress controller. The script uses NodePort alone.

## Observed on 18 December 2026

All three pods were 1/1 Running with zero restarts. mysql-data was Bound (1 Gi, standard). Windows localhost and the in-node NodePort both returned Margherita Pizza, Veg Burger and Pasta Alfredo. The HTTP test through Nginx returned status 200 for POST /api/orders. Browser interaction remains unverified.

```text
MySQL row: FOOD-e0f2b52c-7c01-4ae3-8588-4ad2686fd879  [{"id": 1, "name": "Margherita Pizza", "price": 249}]  2026-12-18 08:30:57
frontend q1: digest: sha256:7d2671e2ddf99142e14bf3d1091b4274402e348c50792bcb2fd0e7d1b84dac55
backend q1: digest: sha256:cf04aad22cd6fe1f842c86938f9524c37a0854d43da6a331393331a10ff08b9e
```

The deployment script renders 02-secret.yaml in memory on first use and reuses mysql-auth on subsequent runs. Avoid applying the template directly. Preserve the Secret alongside the PVC. The backend only receives the application account. Spring initializes demo_orders over JDBC with TLS via mysql:3306. Both probes use /health as requested. The separate SQL check verifies database access.

The Angular 18 production bundle runs under unprivileged Nginx. Requests to /api/ retain their path through backend:8080. The frontend also proxies /health and /actuator/prometheus. HTTP latency buckets are enabled.

## Evidence from a second Ubuntu terminal

```bash
cd /mnt/d/SSED-Exam/SSED-ESE-Set-B
kubectl -n food-ordering get pods,svc,pvc
kubectl -n food-ordering describe deploy backend | grep -E -A 10 'Limits:'
docker image ls 'siddhi226/food-*'
bash verify-q1.sh
```

Each check creates one demo order using the first menu item. Capture the returned ID and matching SQL row. In the browser capture the menu, then click **Place demo order** and capture the confirmation.

- [siddhi226/food-frontend:q1](https://hub.docker.com/r/siddhi226/food-frontend/tags)
- [siddhi226/food-backend:q1](https://hub.docker.com/r/siddhi226/food-backend/tags)

Use a new tag in both the publishing script and Deployments for a changed release so cached images cannot mask an update.
