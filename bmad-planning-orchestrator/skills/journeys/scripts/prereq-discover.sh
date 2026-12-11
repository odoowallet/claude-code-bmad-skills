#!/usr/bin/env bash
# BMAD Planning & Orchestrator — journey prerequisites from the code (READ-ONLY)
#
#   prereq-discover.sh <handler file or dir> ...          what a step NEEDS before it can succeed
#   prereq-discover.sh --creates <Name> [src-dir ...]     where a <Name> record is CREATED (its maker)
#   prereq-discover.sh --grants <perm|role> [src-dir ...] who holds a permission and what grants it
#                                                          (permissions stored as data, not in code)
#
# A journey step only succeeds when the world is already in a certain shape: the person has the
# right role / scope, the records it reads exist, they are in the right state, the config and
# outside systems are there, the date is inside a validity window. The code says all of that in
# its guards. This script greps those guards in the files that handle a step and prints them with
# path:line, grouped in five kinds that every business domain has:
#
#   PEOPLE   permission / role / scope / ownership checks
#   RECORDS  lookups that fail when a record is missing; foreign keys / relations
#   STATE    status / state guards ("must be open / approved / active")
#   OUTSIDE  config, feature flags, outside systems the step calls
#   TIME     validity windows, expiry, cut-offs, periods
#
# --creates lists the places that make a record (create / insert / save routes and handlers, seeds,
# fixtures, migrations, imports), so each need gets a maker: a person on a screen (a setup journey
# step), a seed, another journey, or an outside system. It only greps; it never runs, builds or
# edits code. The skill reads the hits and decides. Output is capped per group (PREREQ_MAX).
#
# PLANNING ONLY.

set -u
# lines that may carry a secret print as "path:line: [secret line hidden: NAMES]" (shared filter)
MASKF="$(cd "$(dirname "$0")/../../.." && pwd)/scripts/mask-filter.sh"
MAX=${PREREQ_MAX:-40}

EXCL='--exclude-dir=node_modules --exclude-dir=.git --exclude-dir=dist --exclude-dir=build --exclude-dir=out --exclude-dir=target --exclude-dir=vendor --exclude-dir=.venv --exclude-dir=venv --exclude-dir=__pycache__ --exclude-dir=coverage --exclude-dir=.next --exclude-dir=bmad-output --exclude-dir=.pixi'
INCL='--include=*.ts --include=*.tsx --include=*.js --include=*.mjs --include=*.cjs --include=*.vue --include=*.svelte --include=*.py --include=*.java --include=*.kt --include=*.cs --include=*.go --include=*.rb --include=*.php --include=*.rs --include=*.scala --include=*.dart --include=*.sql --include=*.prisma --include=*.yaml --include=*.yml --include=*.json'

section() {  # section TITLE REGEX [grep -i]
  local title="$1" re="$2" ci="${3:-}" out n
  # shellcheck disable=SC2086
  out=$(grep -rnIE $ci $EXCL $INCL -- "$re" "${DIRS[@]}" 2>/dev/null | grep -v -E '(\.test\.|\.spec\.|_test\.(go|py)|/tests?/|/__tests__/|\.min\.js)')
  n=$(printf '%s' "$out" | grep -c . || true)
  echo "== ${title} (${n}$( [ "$n" -gt "$MAX" ] && echo ", first $MAX shown"))"
  [ -n "$out" ] && printf '%s\n' "$out" | head -n "$MAX" | bash "$MASKF" | cut -c1-200 | sed 's/^/  /'
  echo ""
}

if [ "${1:-}" = "--creates" ]; then
  NAME="${2:-}"
  [ -z "$NAME" ] && { echo "usage: prereq-discover.sh --creates <Name> [src-dir ...]" >&2; exit 2; }
  shift 2
  DIRS=("$@"); [ ${#DIRS[@]} -eq 0 ] && DIRS=(".")
  # snake / kebab / lower forms of the name, so Order, order_item, order-items all match
  SNAKE=$(printf '%s' "$NAME" | sed -E 's/([a-z0-9])([A-Z])/\1_\2/g' | tr 'A-Z-' 'a-z_')
  LOW=$(printf '%s' "$NAME" | tr 'A-Z' 'a-z')
  N="(${NAME}|${SNAKE}|${LOW}|${SNAKE//_/-})"
  echo "prereq-discover --creates ${NAME} — read-only, in: ${DIRS[*]}"
  echo ""
  section "SCREENS / ROUTES that create it (a person does it → a setup journey step)" \
    "((post|put)[A-Za-z]*\(?[\"'][^\"']*${N}|create${N}|${N}[A-Za-z]*\.(create|insert|save|add|new)\b|new${N}|add${N}|Create${NAME}|Add${NAME}|New${NAME})" -i
  section "WRITES (insert / save of the record)" \
    "(insert\s+into\s+[\"\`]?${N}|${N}[A-Za-z]*(Repository|Repo|Model|Table|Store|Dao)?\.(create|insert|save|bulkCreate|createMany|upsert)\(|objects\.create|\.Create\(&?${N})" -i
  section "SEEDS / FIXTURES / MIGRATIONS / IMPORTS (no person → seed or migration)" \
    "(seed|fixture|factory|faker|migration|import|bootstrap|sample|demo).*${N}|${N}.*(seed|fixture|factory|import)" -i
  section "EVENTS / JOBS that create it (made by another flow or a timer)" \
    "(on|handle|consume|subscribe|cron|schedule|job|worker)[A-Za-z_]*.*${N}[A-Za-z_]*(Created|Approved|Opened)?" -i
  echo "Next: pick the maker for each need — a screen a person uses (setup journey step), a seed, another"
  echo "journey, or an outside system. No maker found → a CQ."
  exit 0
fi

if [ "${1:-}" = "--grants" ]; then
  NAME="${2:-}"
  [ -z "$NAME" ] && { echo "usage: prereq-discover.sh --grants <permission or role> [src-dir ...]" >&2; exit 2; }
  shift 2
  DIRS=("$@"); [ ${#DIRS[@]} -eq 0 ] && DIRS=(".")
  Q=$(printf '%s' "$NAME" | sed 's/[][\.*^$/]/\\&/g')
  echo "prereq-discover --grants ${NAME} — read-only, in: ${DIRS[*]}"
  echo ""
  section "DATA (migrations / SQL / seeds that grant it: who has it without a screen)" \
    "(insert|values|grant|update).*${Q}|${Q}.*(role|grant|permission)" -i
  section "CONFIG (role maps, policy files, YAML / JSON)" \
    "${Q}"
  section "SCREENS / ROUTES that grant or request it (a person does it → a setup journey step)" \
    "(grant|assign|role|permission|access).*${Q}|${Q}.*(grant|assign|request)" -i
  echo "Next: the role that holds it is the need's \"people\" fact; who gives that role is its maker"
  echo "(a setup step on a screen, or seed when only data grants it)."
  exit 0
fi

DIRS=(); for a in "$@"; do [ -n "$a" ] && DIRS+=("$a"); done
[ ${#DIRS[@]} -eq 0 ] && { echo "usage: prereq-discover.sh <handler file or dir> ... | --creates <Name> [dir ...]" >&2; exit 2; }

echo "prereq-discover — read-only guards in: ${DIRS[*]}"
echo ""
section "PEOPLE (role / permission / scope / ownership)" \
  '(@(Roles|PreAuthorize|Secured|RolesAllowed|Authorize|UseGuards|permission_required|login_required)\b|\[Authorize|\b(has|check|require|ensure|assert)_?(Role|Permission|Scope|Access|Any|All)|\bcan\(|\bauthorize\(|\bpolicy\b|abilit(y|ies)|rbac|acl\b|\bForbidden|\b403\b|tenant_?id|branch_?id|store_?id|org(anization)?_?id|owner_?id|created_?by|\bscope\b)' -i
section "RECORDS (lookups that fail when missing; relations)" \
  '(NotFound|not[ _-]?found|\b404\b|ErrNoRows|RecordNotFound|DoesNotExist|get_object_or_404|findOrFail|firstOrFail|getOrThrow|orElseThrow|OrFail\(|\bmust exist|REFERENCES\s|FOREIGN KEY|ForeignKey|@ManyToOne|@JoinColumn|belongs_?[Tt]o|references:|@relation\()' -i
section "STATE (status / state guards)" \
  '((status|state|phase|stage)\s*(!==?|===?|!=|==|not in|in)\s|\b(is|must ?be|not|already)_?(Open|Closed|Active|Inactive|Approved|Pending|Locked|Enabled|Verified|Expired|Paid|Cancel)|InvalidState|IllegalState|\b409\b|Conflict|PreconditionFailed|\b412\b|\b422\b|Unprocessable|can_?transition|assert_?status)' -i
section "OUTSIDE (config / feature flags / outside systems)" \
  '(process\.env|os\.(environ|getenv)|getenv\(|config\.(get|[A-Za-z_]+)|settings\.[A-Z_]{3,}|getSetting|feature_?flag|isEnabled\(|flag\(|axios|fetch\(|HttpClient|RestTemplate|WebClient|requests\.(get|post)|httpx\.|webhook|sdk|client\.)' -i
section "TIME (validity windows / expiry / cut-off / period)" \
  '(expire|expiry|valid_?(from|until|to)|effective_?(from|to|date|at)|deadline|cut_?off|due_?(date|at)|period|business_?(day|date|hours)|opening_?hours|shift|window|before\(|after\(|isBefore|isAfter|now\(\)|today\()' -i
echo "Next: for each guard, write a Need (kind · what must be true · source path:line), then"
echo "  prereq-discover.sh --creates <Name>  to find what makes it."
exit 0
