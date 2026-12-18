#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
k() { kubectl --context minikube -n food-ordering "$@"; }
render_secret() {
  local app_pw root_pw
  app_pw=$(openssl rand -hex 24 | tr -d '\n' | openssl base64 -A) || return 1
  root_pw=$(openssl rand -hex 24 | tr -d '\n' | openssl base64 -A) || return 1
  [[ -n $app_pw && -n $root_pw && $app_pw != "$root_pw" ]] || return 1
  sed -e "s|\${MYSQL_PASSWORD}|$app_pw|" \
      -e "s|\${MYSQL_ROOT_PASSWORD}|$root_pw|" k8s/02-secret.yaml
}
if [[ ${1:-} == --check-secret ]]; then
  render_secret | sed 's/name: mysql-auth/generateName: mysql-auth-test-/' |
    k create --dry-run=server -f - -o name
  exit 0
fi
kubectl --context minikube apply -f k8s/00-namespace.yaml
k apply -f k8s/01-configmap.yaml
existing=$(k get secret mysql-auth --ignore-not-found -o name)
if [[ -z $existing ]]; then
  claim=$(k get pvc mysql-data --ignore-not-found -o name)
  if [[ -n $claim ]]; then
    echo "Restore the original mysql-auth Secret for the existing PVC." >&2
    exit 1
  fi
  render_secret | k create -f -
fi
k apply -f k8s/03-database-pvc.yaml -f k8s/04-database.yaml
k rollout status deployment/mysql --timeout=15m
if [[ ${1:-} == --database-only ]]; then exit 0; fi
k apply -f k8s/05-backend.yaml -f k8s/06-frontend.yaml
for app in backend frontend; do
  k rollout status deployment/$app --timeout=15m
done
k get pods,svc,pvc
