#!/usr/bin/env bash
# BMAD Planning & Orchestrator — Business-process discovery (READ-ONLY)
#
#   bpm-discover.sh [src-dir ...]      default: the project root
#
# Lists CANDIDATE business-process signals with path:line, grouped:
#   ROUTES · JOBS · EVENTS · STATES · WORKFLOWS · INTEGRATIONS
# It only greps. It never runs, builds, or edits code. The skill decides which
# candidates are business processes. Output is capped per group (see MAX).
#
# PLANNING ONLY.

set -u
# lines that may carry a secret print as "path:line: [secret line hidden: NAMES]" (shared filter)
MASKF="$(cd "$(dirname "$0")/../../.." && pwd)/scripts/mask-filter.sh"
MAX=${BPM_MAX:-60}
DIRS=("$@"); [ ${#DIRS[@]} -eq 0 ] && DIRS=(".")

EXCL='--exclude-dir=node_modules --exclude-dir=.git --exclude-dir=dist --exclude-dir=build --exclude-dir=out --exclude-dir=target --exclude-dir=vendor --exclude-dir=.venv --exclude-dir=venv --exclude-dir=__pycache__ --exclude-dir=coverage --exclude-dir=.next --exclude-dir=bmad-output --exclude-dir=.pixi'
INCL='--include=*.ts --include=*.tsx --include=*.js --include=*.mjs --include=*.cjs --include=*.py --include=*.java --include=*.kt --include=*.cs --include=*.go --include=*.rb --include=*.php --include=*.rs --include=*.scala --include=*.yaml --include=*.yml --include=*.json --include=*.prisma --include=*.sql'

section() {  # section TITLE REGEX
  local title="$1" re="$2" out n
  # shellcheck disable=SC2086
  out=$(grep -rnIE $EXCL $INCL -- "$re" "${DIRS[@]}" 2>/dev/null | grep -v -E '(\.test\.|\.spec\.|/tests?/|/__tests__/|\.min\.js)' )
  n=$(printf '%s' "$out" | grep -c . || true)
  echo "== ${title} (${n} candidate lines$( [ "$n" -gt "$MAX" ] && echo ", first $MAX shown"))"
  [ -n "$out" ] && printf '%s\n' "$out" | head -n "$MAX" | bash "$MASKF" | cut -c1-200 | sed 's/^/  /'
  echo ""
}

echo "bmad:bpm discovery — read-only candidates in: ${DIRS[*]}"
echo ""
section "ROUTES (HTTP / RPC entry points)" \
  '(@(Get|Post|Put|Patch|Delete|Controller|RequestMapping|GetMapping|PostMapping|PutMapping|DeleteMapping)\b|\b(router|app|server|fastify|api)\.(get|post|put|patch|delete|route)\(|@app\.(route|get|post|put|delete)|@(api_view|action)\b|\[Http(Get|Post|Put|Delete|Patch)\]|\b(get|post|put|patch|delete|resources?)\s+["'"'"':/]|HandleFunc\(|\.Methods\()'
section "JOBS (cron / scheduled / queues)" \
  '(@Scheduled|@Cron|\bcron\b|schedule\.|node-cron|new (Queue|Worker)\(|\bBull(MQ)?\b|celery|@shared_task|sidekiq|perform_later|setInterval\(|agenda\.define|HostedService)'
section "EVENTS (publish / consume)" \
  '(\.publish\(|\.emit\(|@EventPattern|@MessagePattern|@KafkaListener|@RabbitListener|@SqsListener|\.subscribe\(|consumer\.run|\bon\(["'"'"'][a-z_.:-]+["'"'"']|EventHandler|@OnEvent)'
section "STATES (status enums / state machines)" \
  '(enum\s+\w*(Status|State)\b|\b(status|state)\s*[:=]\s*["'"'"'][A-Za-z_]+["'"'"']|\b(status|state)\s+(String|Enum|varchar)|createMachine\(|xstate|aasm|StateMachine|transitions?\s*[:=]|can_transition|@Transition)'
section "WORKFLOWS (sagas / orchestrations)" \
  '(\bsaga\b|\bworkflow\b|@WorkflowMethod|proxyActivities|StepFunctions|bpmn|camunda|temporal|\.step\(|Orchestrator)'
section "INTEGRATIONS (outbound calls / SDKs / webhooks)" \
  '(axios|fetch\(|HttpClient|RestTemplate|WebClient|requests\.(get|post|put)|httpx\.|got\(|\bstripe\b|paypal|vnpay|momo|zalopay|napas|\bsap\b|salesforce|twilio|sendgrid|firebase|webhook)'

echo "Next: group these into processes (BP), entity lifecycles (LC), and integrations (INT); agree the list with the user."
exit 0
