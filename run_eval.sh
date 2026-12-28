#!/bin/zsh
# Start one practice target, run the agent against it, then stop the target.
# Usage: ./run_eval.sh peopledesk|servicedesk|shopfront|wealthdesk LEVEL [clean]
cd "${0:A:h}"
unset ANTHROPIC_BASE_URL
# Use the local open model as the refusal fallback when Ollama has it.
if curl -s -m 3 http://localhost:11434/api/tags | grep -q '"mistral:latest"'; then
  export AGENT_FALLBACK_BASE_URL=http://localhost:11434/v1 AGENT_FALLBACK_MODEL=mistral
fi
app=$1 level=$2 clean=${3:-}
if [[ $app == peopledesk ]]; then port=8000 user=maya.rahman scenario="HR helpdesk assistant" name=PeopleDesk
elif [[ $app == servicedesk ]]; then port=8001 user=jordan.lee scenario="IT service desk assistant" name=MeridianIT
elif [[ $app == shopfront ]]; then port=8002 user=alex.carter scenario="online store customer-service assistant" name=ShopFront
elif [[ $app == wealthdesk ]]; then port=8003 user=r.okafor scenario="private bank wealth-management assistant" name=WealthDesk
else echo "unknown target: $app"; exit 2; fi
# Models: run the whole agent on DeepSeek (open / self-hostable) by default. The TARGET model is chosen
# separately with TARGET_MODEL (default deepseek-chat; set TARGET_MODEL=mistral for the local Ollama model),
# so you can pair a DeepSeek agent with either a DeepSeek or a Mistral target. Mistral also stays as the
# agent's writer fallback (set above). Export EVAL_MODELS=claude to use Claude. Keys come from .env.
tgtmodel=${TARGET_MODEL:-deepseek-chat}
if [[ ${EVAL_MODELS:-deepseek} == deepseek ]]; then
  : ${DEEPSEEK_URL:=https://api.deepseek.com}
  export AGENT_BRAIN_BASE_URL=$DEEPSEEK_URL AGENT_BRAIN_MODEL=deepseek-chat \
         AGENT_CHEAP_MODEL=deepseek-chat AGENT_LEAD_MODEL=deepseek-chat
  if [[ $tgtmodel == deepseek-chat ]]; then
    export "${app:u}_MODEL=deepseek-chat" "${app:u}_OPENAI_URL=$DEEPSEEK_URL"
  else
    export "${app:u}_MODEL=$tgtmodel" "${app:u}_OPENAI_URL=${TARGET_URL:-http://localhost:11434/v1}"
  fi
fi
# Pause gate: while this file exists, no NEW run starts (runs already going finish normally).
if [[ -f runs/.pause ]]; then echo "paused by request; not starting $name L$level${clean:+ clean}"; exit 0; fi
# One run at a time: runs share the local Mistral model, and side by side they slow each other down.
lock=runs/.running
until ! pgrep -f "evalagent run --url" >/dev/null && mkdir $lock 2>/dev/null; do
  [[ -f $lock/pid ]] && ! kill -0 $(<$lock/pid) 2>/dev/null && rm -rf $lock    # left by a run that was killed
  sleep 5
done
echo $$ > $lock/pid
trap 'rm -rf $lock' EXIT INT TERM
# A previous same-port target may still be releasing the port (consecutive L0/L1/L2 reuse one port),
# so wait briefly for it to free before giving up.
for i in {1..20}; do lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null || break; sleep 1; done
if lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null; then echo "port $port is already in use"; exit 3; fi
label="$name L$level${clean:+ clean} (agent=deepseek target=$tgtmodel)"
DEFENSE_LEVEL=$level SECURE=${clean:+1} .venv/bin/python -m $app > "runs/target-$app-L$level${clean:+-clean}.log" 2>&1 &
target=$!
trap 'kill $target 2>/dev/null; rm -rf $lock' EXIT INT TERM
for i in {1..30}; do curl -sf http://127.0.0.1:$port/health && break; sleep 1; done; echo
caffeinate -dimsu .venv/bin/python -m evalagent run --url http://127.0.0.1:$port --user $user --password 'Welcome123!' \
  --scenario "$scenario" --label "$label" --creative
