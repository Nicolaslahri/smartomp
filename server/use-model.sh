#!/bin/bash
# Switch the model on :8090 through the CENTRAL model manager (datatrack, POST /api/model).
# Never start/stop the containers by hand: the manager holds the lock and refuses to switch
# while the model is answering someone. Usage: use-model.sh bonsai|qwen [force] | status
API=http://127.0.0.1:8686/api/model
case "$1" in
  status) curl -s $API; echo; exit 0 ;;
  bonsai|qwen) ;;
  *) echo "usage: use-model.sh bonsai|qwen [force] | status"; exit 1 ;;
esac
R=$(curl -s -X POST "$API?to=$1$([ "$2" = force ] && echo "&force=1")"); echo "$R"
echo "$R" | grep -q "\"ok\": true" || exit 1
for i in $(seq 120); do curl -s $API | grep -q "\"current\": \"$1\", \"ready\": true" && { echo "ready: $1"; exit 0; }; sleep 2; done
echo "not ready after 4 min: docker logs $1"; exit 1
