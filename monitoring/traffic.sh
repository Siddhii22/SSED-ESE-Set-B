#!/usr/bin/env bash
set -eu
# Four requests per second at most. Only read the demo menu.
for ((i=0; i<${1:-1200}; i++)); do
  curl -fsS --max-time 5 http://localhost:18080/api/menu -o /dev/null
  sleep 0.25
done
echo "$i successful menu requests"
