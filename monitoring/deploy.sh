#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
k() { kubectl --context minikube -n food-ordering "$@"; }
config() { k create configmap "$@" --dry-run=client -o yaml | k apply -f -; }
config food-scrape --from-file=../prometheus/prometheus.yml
k apply -f prometheus.yaml
if [[ ${1:-} == --prometheus-only ]]; then exit 0; fi
if [[ -z $(k get secret food-grafana --ignore-not-found -o name) ]]; then
  openssl rand -hex 24 | tr -d '\n' | k create secret generic food-grafana --from-file=password=/dev/stdin
fi
config food-provision --from-file=source.yaml --from-file=provider.yaml --from-file=alert.yaml
config food-dashboard --from-file=dashboard.json
k apply -f grafana.yaml
for app in prometheus grafana; do
  k rollout status deploy/$app --timeout=15m
done
