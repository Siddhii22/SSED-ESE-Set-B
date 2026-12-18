#!/usr/bin/env bash
set -euo pipefail
url=${1:-http://localhost:18080}
k() { kubectl --context minikube -n food-ordering "$@"; }
k get deployments,pods,svc,pvc
k get configmap/food-config secret/mysql-auth
curl -fsS "$url/" | grep -oE 'main-[[:alnum:]]+\.js'
curl -fsS "$url/health"; echo
menu=$(curl -fsS "$url/api/menu")
echo "$menu"
payload=$(python3 -c 'import json,sys; print(json.dumps({"items":[json.load(sys.stdin)[0]]}))' <<< "$menu")
response=$(curl -fsS -H 'Content-Type: application/json' -d "$payload" "$url/api/orders")
echo "$response"
id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["orderId"])' <<< "$response")
[[ $id =~ ^FOOD-[a-f0-9-]+$ ]]
row=$(k exec deploy/mysql -- sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u"$MYSQL_USER" "$MYSQL_DATABASE" -N -e "$1"' sh "SELECT order_id,items,created_at FROM demo_orders WHERE order_id='$id'")
[[ $row == "$id"* ]]
echo "MySQL row: $row"
