#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for app in frontend backend; do
  image=siddhi226/food-$app:q1
  docker build -t food-$app:q1 "$app"
  docker tag food-$app:q1 "$image"
  docker push "$image"
  minikube image load "$image"
done
