#!/usr/bin/env bash
# BMAD Planning & Orchestrator — system setup + flow-name discovery (READ-ONLY)
#
#   setup-discover.sh [src-dir ...]          what must be set up before the app can be used (L0–L6)
#   setup-discover.sh --flows [src-dir ...]  where the app names its flows (menus, page titles, i18n)
#
# Setup mode lists CANDIDATE setup signals with path:line, grouped by layer:
#   L0 ENVIRONMENT  env variable NAMES (from .env.example-like files and code reads), services, start commands
#   L1 BOOTSTRAP    first admin / install wizard / migrations / seed commands
#   L2 ORGANIZATION tenant, company, branch, store, warehouse, department
#   L3 ROLES        roles, permissions, policies, grants stored as data
#   L4 USERS        user creation, invitation, role assignment
#   L5 SETTINGS     settings models and screens, system parameters, feature flags
#   L6 MASTER DATA  catalogs, price lists, taxes, units, currencies, document numbering
#
# Flows mode lists the words the app shows people (menu labels, page titles, i18n keys of the
# navigation), so flow names come from the UI, not from class names.
#
# It never reads a real .env file and never prints a value from an env file: only the names.
# It only greps; it never runs, builds or edits code. The skill reads the hits and decides.
# Output is capped per group (SETUP_MAX).
#
# PLANNING ONLY.

set -u
MAX=${SETUP_MAX:-40}

EXCL='--exclude-dir=node_modules --exclude-dir=.git --exclude-dir=dist --exclude-dir=build --exclude-dir=out --exclude-dir=target --exclude-dir=vendor --exclude-dir=.venv --exclude-dir=venv --exclude-dir=__pycache__ --exclude-dir=coverage --exclude-dir=.next --exclude-dir=bmad-output --exclude-dir=.pixi --exclude-dir=.worktrees'
CODE='--include=*.ts --include=*.tsx --include=*.js --include=*.jsx --include=*.po --include=*.erb --include=*.cshtml --include=*.razor --include=*.twig --include=*.hbs --include=*.blade.php --include=*.jinja --include=*.j2 --include=*.properties --include=*.toml --include=*.mjs --include=*.cjs --include=*.vue --include=*.svelte --include=*.py --include=*.java --include=*.kt --include=*.cs --include=*.go --include=*.rb --include=*.php --include=*.rs --include=*.scala --include=*.dart --include=*.sql --include=*.prisma --include=*.yaml --include=*.yml --include=*.json --include=*.xml --include=*.html'

# the planning output folder is never scanned, whatever its name (output_folder of a BMAD config:
# bmad-output/config.yaml, or a */config.yaml that has bmad_version:)
CFGF=""
for c in bmad-output/config.yaml ./*/config.yaml; do
  [ -f "$c" ] || continue
  if [ "$c" = bmad-output/config.yaml ] || grep -q '^bmad_version:' "$c" 2>/dev/null; then CFGF="$c"; break; fi
done
OUTF=""
[ -n "$CFGF" ] && OUTF=$(grep -h -m1 -E '^[[:space:]]*output_folder:' "$CFGF" 2>/dev/null \
       | sed -E "s/^[[:space:]]*output_folder:[[:space:]]*['\"]?([^'\"#[:space:]]+).*/\1/")
# drop hits under that folder by PATH (an --exclude-dir by name would also hide any other folder
# with the same name deeper in the code); "." or a path outside the project is ignored
OUTF=$(printf '%s' "$OUTF" | sed -E 's#^\./##; s#/+$##')
case "$OUTF" in ""|"."|..*|/*|*"{{"*) OUTF="" ;; esac
drop_outf() {  # relative hits (./plans/x) and hits under an absolute folder argument (/abs/plans/x)
  if [ -n "$OUTF" ]; then
    awk -v p="$OUTF/" -v a="$PWD/$OUTF/" '{ s = $0; sub(/^\.\//, "", s); if (index(s, p) != 1 && index(s, a) != 1) print }'
  else cat; fi
}

MODE=setup
if [ "${1:-}" = "--flows" ]; then MODE=flows; shift; fi
DIRS=(); for a in "$@"; do [ -n "$a" ] && DIRS+=("$a"); done
[ ${#DIRS[@]} -eq 0 ] && DIRS=(".")

# this plugin's own folder, from where this script lives (CLAUDE_PLUGIN_ROOT may name another plugin)
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT_P=$(cd "$HERE/../../.." && pwd)
mask() {  # a line that may carry a secret prints as "path:line: [secret line hidden: NAMES]"
  bash "$ROOT_P/scripts/mask-filter.sh"  # same rules for setup and --flows
}

section() {  # section TITLE REGEX [grep -i]
  local title="$1" re="$2" ci="${3:-}" out n
  # shellcheck disable=SC2086
  out=$(grep -rnIE $ci $EXCL $CODE -- "$re" "${DIRS[@]}" 2>/dev/null \
        | grep -v -E '(\.test\.|\.spec\.|_test\.(go|py)|/tests?/|/__tests__/|\.min\.js|package-lock\.json|yarn\.lock|pnpm-lock|\.lock:)' | drop_outf)
  n=$(printf '%s' "$out" | grep -c . || true)
  echo "== ${title} (${n}$( [ "$n" -gt "$MAX" ] && echo ", first $MAX shown"))"
  [ -n "$out" ] && printf '%s\n' "$out" | head -n "$MAX" | mask | cut -c1-200 | sed 's/^/  /'
  echo ""
}

if [ "$MODE" = "flows" ]; then
  echo "setup-discover --flows — read-only, in: ${DIRS[*]}"
  echo ""
  section "MENUS / NAVIGATION (labels people click)" \
    '((menu|nav|sidebar|drawer|navigation)[A-Za-z_]*\s*[:=(\[]|<(Menu|Nav|Sidebar)[A-Za-z]*\b|\b(label|title|text|name)\s*[:=]\s*["'"'"'][^"'"'"']{3,}["'"'"'].*(path|route|href|to|url|icon)|(path|route|href|to|url)\s*[:=].*\b(label|title|text)\s*[:=])' -i
  section "PAGE TITLES (what a screen calls itself)" \
    '(<title>|document\.title|useTitle\(|setTitle\(|pageTitle|page_title|meta:\s*\{[^}]*title|<h1[^>]*>|\{%\s*block\s+title|ViewData\["Title"\]|\btitle\s*[:=]\s*["'"'"'][^"'"'"']{3,})' -i
  section "NAMED ROUTES (route names often carry the business verb)" \
    '(\bname\s*[:=]\s*["'"'"'][a-z][A-Za-z0-9_.:-]+["'"'"'].*(path|component)|(path|component).*\bname\s*[:=]\s*["'"'"'][a-z]|->name\(["'"'"']|\bname=["'"'"'][a-z_]+["'"'"']\s*\))' -i
  section "I18N KEYS of menus / pages (the business words, often in the users' language)" \
    '(["'"'"'](menu|nav|sidebar|page|title|module)[._][A-Za-z0-9_.-]+["'"'"']\s*:|^msgid\s+"[^"]{3,}"|^msgstr\s+"[^"]{3,}")' -i
  section "ACTION BUTTONS (verbs: create, approve, cancel, refund, post, close…)" \
    '(<(button|Button|v-btn|el-button|a-button)\b[^>]*>[^<]{3,}|\b(onCreate|onApprove|onReject|onSubmit|onConfirm|onCancel|onRefund|onPost|onClose|onPay)\b)'
  echo "Next: group the routes from bpm-discover.sh into flows; name each flow with the words above"
  echo "(verb + business object, in the users' language); the code name goes in the Code alias column."
  exit 0
fi

echo "setup-discover — read-only, in: ${DIRS[*]}"
echo ""

echo "== L0 ENVIRONMENT · env files (names only, values never printed)"
found=0
for d in "${DIRS[@]}"; do
  while IFS= read -r f; do
    [ -z "$f" ] && continue
    found=1
    keys=$(grep -E '^[[:space:]]*(export[[:space:]]+)?[A-Za-z_][A-Za-z0-9_]*[[:space:]]*=' "$f" 2>/dev/null \
           | sed -E 's/^[[:space:]]*(export[[:space:]]+)?([A-Za-z_][A-Za-z0-9_]*).*/\2/' | sort -u | tr '\n' ' ')
    echo "  $f: ${keys:-(no keys)}"
  done < <(find "$d" -maxdepth 4 \( -name node_modules -o -name .git -o -name .venv -o -name .pixi -o -name dist -o -name build \) -prune -o \
             -type f \( -name '.env.example' -o -name '.env.sample' -o -name '.env.template' -o -name '.env.dist' -o -name '.env.defaults' -o -name 'example.env' -o -name 'sample.env' -o -name '*.env.example' -o -name '.env.*.example' -o -name '.env.*.sample' -o -name '*.example.env' \) -print 2>/dev/null)
done
[ "$found" = 0 ] && echo "  (no .env.example-like file: env names come only from the code reads below)"
echo ""

echo "== L0 ENVIRONMENT · env names read by the code (first place each is read)"
# shellcheck disable=SC2086
grep -rnoIE $EXCL $CODE '(\$\{[A-Z_][A-Z0-9_]*|Getenv\("[A-Z_][A-Z0-9_]*|env::var\("[A-Z_][A-Z0-9_]*|ENV\.fetch\(["'"'"'][A-Z_][A-Z0-9_]*|process\.env\.[A-Z_][A-Z0-9_]*|process\.env\[["'"'"'][A-Z_][A-Z0-9_]*|os\.environ(\.get)?[\[(]["'"'"'][A-Z_][A-Z0-9_]*|os\.getenv\(["'"'"'][A-Z_][A-Z0-9_]*|getenv\(["'"'"'][A-Z_][A-Z0-9_]*|env\(["'"'"'][A-Z_][A-Z0-9_]*|import\.meta\.env\.[A-Z_][A-Z0-9_]*|Environment\.GetEnvironmentVariable\("[A-Z_][A-Z0-9_]*|System\.getenv\("[A-Z_][A-Z0-9_]*|ENV\[["'"'"'][A-Z_][A-Z0-9_]*)' "${DIRS[@]}" 2>/dev/null \
  | grep -v -E '(\.test\.|\.spec\.|/tests?/|/__tests__/)' | drop_outf \
  | sed -E 's/^([^:]+):([0-9]+):.*[^A-Z0-9_]([A-Z_][A-Z0-9_]*)$/\3 \1:\2/' \
  | sort -u -k1,1 > "${TMPDIR:-/tmp}/setup-env.$$"
n=$(grep -c . "${TMPDIR:-/tmp}/setup-env.$$" || true)
echo "  ($n name(s)$( [ "$n" -gt "$MAX" ] && echo ", first $MAX shown; SETUP_MAX=200 for all"))"
head -n "$MAX" "${TMPDIR:-/tmp}/setup-env.$$" | sed 's/^/  /'
rm -f "${TMPDIR:-/tmp}/setup-env.$$"
# shellcheck disable=SC2086
destr=$(grep -rnIE $EXCL $CODE '\}\s*=\s*(process\.env|import\.meta\.env)\b' "${DIRS[@]}" 2>/dev/null | drop_outf | head -n 10 | mask | cut -c1-200)
[ -n "$destr" ] && { echo "  destructured reads (names on these lines):"; printf '%s\n' "$destr" | sed 's/^/    /'; }
echo ""

section "L0 ENVIRONMENT · services the app needs (compose services, images, connection URLs)" \
  '(^\s*image:\s|DATABASE_URL|REDIS_URL|MONGO(DB)?_URI|AMQP_URL|SMTP_HOST|MAIL_HOST|S3_BUCKET|ELASTIC(SEARCH)?_URL|KAFKA_BROKERS)'
section "L0 ENVIRONMENT · how it starts (scripts, tasks, Procfile)" \
  '("(dev|start|serve|start:dev|migrate|seed|db:seed|db:migrate|setup)"\s*:\s*"|^\s*(dev|start|serve|migrate|seed|setup)\s*=\s*|^web:\s|^release:\s)' -i
section "L1 BOOTSTRAP · first admin, install wizard, migrations, seed commands" \
  '(createsuperuser|create_superuser|createSuperUser|superadmin|super_admin|initial_?admin|default_?admin|admin@|install(er|ation)?[_ -]?wizard|setup[_ -]?wizard|first[_ -]?run|onboarding|db:seed|seed(er|s)?\b.*(run|call|admin|user)|loaddata|fixtures?\b.*load|migrate\b)' -i
section "L2 ORGANIZATION · tenants, companies, branches, stores, warehouses" \
  '((class|model|interface|type|entity|table|create\s+table)\s+["'"'"'`]?(Tenant|Company|Organi[sz]ation|Org|Branch|Store|Shop|Warehouse|Department|Location|Site|Outlet|Facility|Workspace)s?\b|@Entity.*(Tenant|Company|Branch|Store|Warehouse)|(tenants|companies|branches|stores|warehouses|departments)\b.*(create|table|schema))' -i
section "L3 ROLES · roles, permissions, policies, grants" \
  '((enum|class|model|const|type|table|create\s+table)\s+["'"'"'`]?(Role|Permission|Policy|Ability|Grant|AccessRight|UserGroup)s?\b|\b(ROLE_[A-Z_]+|PERMISSIONS?\s*=|roles?\s*[:=]\s*\[|permissions?\s*[:=]\s*\[)|(has_?role|has_?permission|assign_?role|give_?permission|syncRoles|addRole|grantPermission)\b|ir\.model\.access|security\.yml|casbin|policy\.(csv|yaml|json))' -i
section "L4 USERS · creating users, inviting, assigning roles" \
  '((register|signup|sign_up|invite|createUser|create_user|addUser|add_user|newUser|users?\.(create|insert|save))\b|(post|put)[A-Za-z]*\(?["'"'"'][^"'"'"']*/(users?|members?|staff|employees?|accounts?)\b)' -i
section "L5 SETTINGS · settings models and screens, parameters, feature flags" \
  '((class|model|table|create\s+table|entity)\s+["'"'"'`]?(Setting|Settings|Config(uration)?|Parameter|Preference|SystemParam|AppConfig|Option)s?\b|/settings\b|/config(uration)?\b|/preferences\b|getSetting|get_setting|@Value\(|@ConfigurationProperties|settings\.get\(|config\.get\(|feature[_-]?flag|isFeatureEnabled|isEnabled\(|unleash|launchdarkly|growthbook|res\.config\.settings|ir\.config_parameter)' -i
section "L6 MASTER DATA · catalogs, prices, taxes, units, currencies, numbering" \
  '((class|model|table|create\s+table|entity|interface)\s+["'"'"'`]?(Category|Product|Item|Sku|PriceList|Price|Tax|TaxRate|Unit|Uom|Currency|PaymentMethod|PaymentTerm|Sequence|NumberSeries|Numbering|Account|ChartOfAccount|Lookup|Reference|Master)[A-Za-z]*s?\b|ir\.sequence|next_?number|document_?number|invoice_?number)' -i

echo "Next: one setup item per thing that must be set (S-NN), with its layer, maker (screen / seed /"
echo "env / cli / migration / outside / runtime), what must come first, and the flows it changes."
echo "Roles: prereq-discover.sh --grants <role> shows who holds it and what grants it."
exit 0
