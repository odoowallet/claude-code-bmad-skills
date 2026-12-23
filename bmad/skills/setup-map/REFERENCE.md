# bmad-setup-map — Reference

## 1. The seven layers

Every business app, whatever its domain, needs the same kinds of setup, in roughly this order.
The layers are prompts so nothing is missed; they never add an item the code or a document does
not show.

| Layer | What belongs here | Typical code signals | Typical maker |
|---|---|---|---|
| **L0 environment** | how each app starts (command, port, URL), services it needs (database, cache, mail, storage, queue), env variable **names** | `.env.example`, `docker-compose.yml`, `package.json` scripts, pixi tasks, `Procfile`, `process.env.X`, `os.environ["X"]` | `env: NAME`, `cli: <start command>` |
| **L1 bootstrap** | migrations, the first admin account, an install / setup wizard, licence, the seed command | `createsuperuser`, admin in a seed, `/setup`, `/install`, `db:seed`, `loaddata` | `cli: …`, `migration`, `seed (…)`, `screen: app:/setup` |
| **L2 organization** | tenant, company, branch, store, warehouse, department, fiscal year / period | models and tables with those names, `tenant_id` / `branch_id` scopes | `screen: …` (an admin creates it) or `seed` |
| **L3 roles** | roles, permissions, policies; which role may do what, where, up to which limit | role enums, permission lists, policy files, `ROLE_*`, `hasPermission`, ACL tables, grants in migrations | `seed` / `migration` (built-in roles), `screen: …` (custom roles) |
| **L4 users** | creating users, invitations, assigning a role and a scope (branch, limit) | `/users` POST, `register`, `invite`, `assignRole` | `screen: …` |
| **L5 settings** | settings screens, system parameters, key-value config tables, feature flags | `Setting` / `Config` models, `/settings`, `getSetting`, feature-flag clients | `screen: …`, `env: …`, `runtime` |
| **L6 master data** | what the flows read: products, categories, price lists, taxes, units, currencies, payment methods, document numbering | models with those names, sequences, `next_number` | `screen: …`, `seed`, `outside: <import>` |

**Required** = a main flow fails without it (`yes`), it only changes behavior (`no`), or it is
required only in some cases (`when <condition>`). An L5 setting that changes a flow always gets a
row in **Settings that change a flow**, with the effect in plain words ("on: orders over
50,000,000 wait for a manager's approval") and the F-ids.

**Roles matrix.** One row per role, one column per module (or permission group); `✓` holds it,
`scope` limits it (own branch, up to an amount), `—` does not. A role nobody can be given (no
screen, no seed) is a CQ. More than ~12 columns: group by module here and put the full list in an
appendix at the end of the file.

## 2. Makers

| Made by | Means | Becomes |
|---|---|---|
| `screen: app:/route` | a person sets it on a screen | a step of the setup journey `J-00` when a flow needs it (its **Needs setup**); `bmad-journeys` then adds `· J-00 step N` |
| `seed (<command or file>)` | the seed / fixture creates it | the journeys' Demo data line, `evidence.seed` |
| `env: NAME` | an environment variable | the L0 env table; the person who runs the app sets it |
| `cli: <command>` | a command someone runs once | L0 / L1; the tour plan shows it |
| `migration` | created by the schema migrations | nothing to do by hand |
| `outside: <system>` | another system provides it (SSO, ERP import, payment sandbox) | a test account or stub to arrange; none known → CQ |
| `runtime` | stored only in the database, no seed, no default in code, and no screen found | never a `J-00` step. Not secret: the user gives the value when confirming the map, unknown → CQ. Secret: never asked |
| `screen: app:/route · runtime` | set on a screen, its value lives only in the database | a `J-00` step like any screen item; the value comes from the user (not secret) |
| `CQ-NNN` | neither the code nor a document says | an open question |

**Needs setup decides J-00.** A screen item goes into the setup journey only when a flow lists
it under Needs setup. Each entry carries its own why, like a Need: `S-02 (guard:
src/sales/guard.ts:40)` from a guard in the code, or `S-02 [Inference]` when the flow plainly
cannot run without it (the user confirms the catalog). `bmad-journeys` turns every entry into a
Need row of the journey with that source, so the journeys' rule still holds (needs are derived
and cited, never copied from a list), `journeys_check.py` sees them, and a tour of that one
journey films `J-00` first. A setting that only changes behavior (`Required: no`) stays out
unless a flow is about that behavior. This keeps tours short.

**Secrets.** An item whose name has a secret word (password, pass, pwd, token, secret, key, salt,
private, credential, DSN, mật khẩu…: the list in the plugin's shared `scripts/mask.py`) never has a value anywhere:
Default and Values say `secret, set by <who>`; a URL is written without user / password / key.
Never ask anyone for it, and never make it a `J-00` step: in journeys it is a Need made by
`outside: set by <who> (secret)`. A setting *about* a secret (password minimum length, token
lifetime, 2FA on / off) is not a secret: its value is written as usual. A bare number is a
setting only when the name says so (`PASSWORD_MIN_LENGTH = 8`); `ADMIN_PASSWORD = 123456` is a
password.

**What the scanner prints.** `setup-discover.sh` (and `prereq-discover.sh`, `bpm-discover.sh`,
which this skill also runs) pipe every line through the shared `scripts/mask-filter.sh`, which
hides a whole line rather than guess where a value starts. These print as
`path:line: [secret line hidden: NAMES]`:
- a secret word in any name (also inside one word: `PGPASSWORD`, `JWTSecret`; `matKhau`, `mk`;
  not `SECRETARY`; `Authorization` only as the whole word, not `AuthorizationGuard`);
- a Vietnamese secret phrase;
- an account call with a literal in its own parentheses (`create_superuser(…)`, `Hash::make(…)`,
  `bcrypt.hash(…)`, `login(…)`);
- an SQL insert into a users / accounts table (`users`, `auth_user`, `tai_khoan`, `nguoi_dung`;
  not `user_roles` or `chart_of_accounts`);
- a password on a command line (`mysql -proot`, `mongosh -p`, `sqlcmd -P`, `redis-cli -a`,
  `sshpass -p`, `curl -u a:b`; not `docker -u 1000:1000`);
- an e-mail or `'admin'` literal followed by a value that looks like a password (`Admin@123`,
  `123456`, `changeme`): a row of a multi-line insert. `('admin', 'Full access')`, role lists and
  a company row with an e-mail stay visible.

The marker prints a word only from a place where only a name can be (the left side of an
assignment, an object key, a `--flag=` / `-D` name, an XML tag or `name="…"`, an env read, a
member or a call); every other word shows as `a value`, so a value in an odd place (prose, a
ternary, XML text) is never printed. A setting
about a secret with only harmless values is shown (`KEY_SIZE = 2048`). A plain key (`key`,
`titleKey`, `i18nKey`) hides a line only when its own value is not a lowercase key
(`sales-orders`, `approval_limit`); `apiKey`, `secretKey` always hide it. `--flows` uses the same
rules. URL credentials are masked on every other line. With no Python, `mask-filter.sh` uses a
wider word list (any `pass` / `pw` / `mk` name, any e-mail or admin row with another quoted
value) and hides lines without names.

A screen item that a seed also creates gets both: `screen: app:/branches · seed (db/seeds/branches.ts)`.
People who will run the product must see how it is set up, so the screen stays the maker of record.

## 3. Fan-out (large codebases)

More than ~3 apps or ~10 modules: write the shared frame first (the L0 table and the module list),
then one read-only `general-purpose` subagent per app or module, spawned in one message. Each
brief names: the module's folders, the layers to scan, the table header from the template, the
maker grammar above, "cite `[Source: path:line]` or write `[Inference]`", "never read `.env`,
never write a value of a secret", the reading budget and the `[Broken: …]` rule of
`resources/reading-broken-code.md`, and a part file
`{outputFolder}/.local/setup-parts/<module>.md`. Each part holds two tables (setup rows without
ids, flow rows without ids). The coordinator merges them: removes duplicates (the same table or
setting found twice), numbers `S-NN` in layer order and `F-NN` by module, fixes **After**, then
runs `setup_check.py`. A subagent that ran out of budget leaves `[Broken: not traced — budget]`
rows; the coordinator keeps them and Update re-scans them first.

## 4. Naming flows

| Rule | Good | Not |
|---|---|---|
| Verb + business object | Create sales order · Approve refund · Close shift | Orders · OrderController@store · `create_order` |
| The users' words and language (`languages.document_output`) | Lập đơn bán · Duyệt hoàn tiền | SalesOrder create |
| Take words from the UI first: menu label > page title > button > i18n key > route name > class | menu "Phiếu nhập kho" → "Lập phiếu nhập kho" | "Stock move in" from the class name |
| One flow = one goal reached from start to end | Sell a ring paid in cash | The cart screen (a step, not a flow) |
| Branches are not flows | "Out of stock" is a branch of "Create sales order" | a separate flow "Out of stock" |
| A name is unique in the catalog | — | two flows called "Approve" |
| Precedence: decided D-ID > SDD feature name > existing BP name > UI words; two that disagree → CQ | spec "Đặt lịch khám" → flow "Đặt lịch khám", spec id in Spec | a new name for the same thing |

**Priority.** `critical`: the product is useless without it (usually the flow that creates the
core record: an order, a loan, a ticket, a visit), at most one or two. `important`: approvals,
returns, payments, the daily reports people act on. `nice`: everything else.

**Inferred names.** A name with no UI label or document behind it is `[Inference]` in Source.
When more than 30 % are inferred, `setup_check.py` says so; ask the user about those names first.

## 5. setup_check.py

| Finding | Level |
|---|---|
| A row without an id, a duplicate id, a layer outside L0–L6, an After id that does not exist, a cycle, a credential-looking value next to a secret-looking name (Setup items Default, Settings Values / Default, any line), a URL with a user / password / key before `@`, a private key, two flows with the same name, a required item with no maker | FAIL |
| A maker outside the grammar, no source, a flow name that reads like code, no `critical` flow, a priority outside the three, a link to an S / F / BP / J id that does not exist, a Needs setup id with no why, a screen item a flow needs with no real `J-00 step N` once `journeys.md` exists, a `runtime` item linked to a J-00 step, `[Broken: …]` with no `## Code findings` or no `(partial)` Status, any other value next to a secret-looking name that is not clearly harmless | CONCERNS |
| `runtime` items, CQ makers, `[Broken: …]` markers (partial work), more than 30 % inferred names | note |

Exit 0 = PASS, 1 = FAIL, 2 = CONCERNS. `--json` prints the same as JSON. Cells may be written in
backticks. The whole setup order is printed, ready to paste. A value next to a secret-looking name
is a FAIL only when it looks like a credential (one token, letters with digits or symbols, or 16+
characters, or 4+ digits next to a name that is not a setting); a word value (`strong / medium`,
`changeme`) is a CONCERN; numbers next to a setting name (length, TTL, attempts…), durations,
ranges, on / off, references to where the secret lives (`SMTP_PASSWORD`, `process.env.X`,
`${X}`) and descriptions (`auto-generated`) pass. Findings name the field, never repeat the value. Citations, ids (`CQ-007`), paths and routes next to a secret name pass; i18n keys
(`titleKey: orders.list`) pass. On an account row (L1 / L4, or a name with admin / user / login),
a Default that holds a password FAILs even with no secret word in the name: a part that looks
like a credential or 4+ digits (`admin@x.com / Admin@123`, `root / 123456`), or a login followed
by a common password (`admin / admin`). Labels (`password: secret, set by ops`, `email:`),
e-mails, role keys (`sales_staff`, `ROLE_STAFF`), paths and time zones pass. After changing the
plugin's `scripts/mask.py`, run its self-test (every case the audits found):
`bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/mask.py" --self-test`.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). All methodology credit belongs to the BMAD Code Organization.
