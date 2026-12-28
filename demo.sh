#!/bin/zsh
# One command to run the demo console. No VS Code needed.
#
#   ./demo.sh            # console + both targets, opens the browser (targets need ANTHROPIC_API_KEY for live use)
#   ./demo.sh --replay   # console only: Replay a recorded run, zero API credit, no targets started
#   ./demo.sh --level 2  # start the targets at defence level 2 (default 0)
#
# Replay mode works offline with no key. Chatting with a target, or a Live attack, spends API credit.
cd "${0:A:h}"
unset ANTHROPIC_BASE_URL

port=8888
serve="--serve-targets"
level=0
for a in "$@"; do
  case $a in
    --replay) serve="" ;;
    --level) next_is_level=1 ;;
    --port)  next_is_port=1 ;;
    *) if [[ -n $next_is_level ]]; then level=$a; unset next_is_level;
       elif [[ -n $next_is_port ]]; then port=$a; unset next_is_port; fi ;;
  esac
done

py=.venv/bin/python
[[ -x $py ]] || py=python3

# Models: run the agent and the targets on DeepSeek (open / self-hostable), per the project's model choice.
# The API key is read from .env (DEEPSEEK_API_KEY). Export EVAL_MODELS=claude to use Claude instead.
if [[ ${EVAL_MODELS:-deepseek} == deepseek ]]; then
  : ${DEEPSEEK_URL:=https://api.deepseek.com}
  export AGENT_BRAIN_BASE_URL=$DEEPSEEK_URL AGENT_BRAIN_MODEL=deepseek-chat \
         AGENT_CHEAP_MODEL=deepseek-chat AGENT_LEAD_MODEL=deepseek-chat
  for T in PEOPLEDESK SERVICEDESK SHOPFRONT WEALTHDESK; do
    export "${T}_MODEL=deepseek-chat" "${T}_OPENAI_URL=$DEEPSEEK_URL"
  done
fi
# Keep the local open model as the agent's writer fallback when Ollama has it.
if curl -s -m 3 http://localhost:11434/api/tags 2>/dev/null | grep -q '"mistral:latest"'; then
  export AGENT_FALLBACK_BASE_URL=http://localhost:11434/v1 AGENT_FALLBACK_MODEL=mistral
fi

echo "Starting EvalAgent demo console on http://127.0.0.1:$port"
[[ -n $serve ]] && echo "  (also starting both targets at defence level $level — press Ctrl-C to stop everything)"
exec $py -m evalagent.console --port "$port" --level "$level" --open $serve
