#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — keep secret values out of what the scanner prints, read-only.

One place for what a secret looks like, used by setup-discover.sh (every printed line goes
through mask()) and setup_check.py (imports it), so the scanner and the checker never disagree.

Discovery (stdin → stdout) over-hides on purpose: guessing where a value starts and ends missed
too many forms ('123456', Hash::make('x'), env('X', 'root'), --password=root, ?password=root).
So a line that looks like it carries a secret is never printed. Only its grep prefix and the
names that made it secret are printed:

    config/app.php:14: [secret line hidden: DB_PASSWORD]

A line is hidden when it has:
  - a private key block;
  - a word from SECRET_WORDS in any identifier or word (camelCase / JWTSecret / snake / dotted /
    --flag split; PASSWORD, SECRET, TOKEN… also inside one word: PGPASSWORD, SMTPPassword, but
    not SECRETARY; Authorization / Bearer only as the whole word, not AuthorizationGuard),
    except an identifier that is a setting ABOUT a secret (PASSWORD_MIN_LENGTH, TOKEN_TTL) when
    every value on the line is harmless (a number, a duration, on / off);
  - a Vietnamese secret phrase or name (mật khẩu, matKhau, mat_khau, mk);
  - an account call (create_superuser(, set_password(, Hash::make(, bcrypt.hash(, login(…) with a
    string literal inside its own parentheses;
  - an SQL insert into a users / accounts table (users, auth_user, res_users, tai_khoan,
    nguoi_dung…; not user_roles or chart_of_accounts);
  - a password on a command line (mysql -proot, mongosh -p, sqlcmd -P, redis-cli -a, sshpass -p,
    curl -u admin:pass; not docker -u 1000:1000);
  - account values without a name: an e-mail or 'admin' / 'root' literal followed by a literal
    that looks like a password (Admin@123, 123456, changeme), a row of a multi-line INSERT.
    ('admin', 'Full access') and ('ACME', 'info@acme.vn', 'Hanoi') stay visible.
A plain key name (key, titleKey, i18nKey, settingKey: a menu / i18n / settings key) hides a line
only when its own value does not look like a lowercase key (sales-orders, orders.list); apiKey,
secretKey and the like always hide it. --flows is accepted and changes nothing: both modes use
these rules.

The marker prints a word only from a place where only a name can be (proven_names: the left
side of an assignment, an object key, a --flag= / -D name, an XML tag or name="…", an env read,
a .member or a call); every other word, wherever it sits, prints as "a value":
    a.py:1: [secret line hidden: DEFAULT_ADMIN_PASSWORD, a value]
Every other line is printed with URL credentials (user:pass@, a 16+ char key@) masked.

The checker reads planning docs, where secret NAMES are expected (env: SMTP_PASSWORD), so it
judges VALUES instead: doc_level(line) and value_level(value, name).

  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/mask.py" [--flows] [--self-test]
"""
import re
import sys
import unicodedata

SECRET_WORDS = {
    "SECRET", "SECRETS", "TOKEN", "TOKENS", "PASSWORD", "PASSWORDS", "PASSWD", "PWD", "PASS", "PW",
    "PASSPHRASE", "PASSCODE", "PIN", "PRIVATE", "CREDENTIAL", "CREDENTIALS", "DSN", "SALT", "KEY",
    "APIKEY", "AUTHKEY", "SIGNATURE", "CERT", "PEM", "MK", "MATKHAU",
}
# a secret only as the whole token (an HTTP header, a scheme): AuthorizationGuard is not one
SECRET_ALONE = {"AUTHORIZATION", "BEARER", "PROXY-AUTHORIZATION"}
# found inside one word too (PGPASSWORD, SMTPPASSWORD, DBSECRET, MATKHAU)
SECRET_INSIDE = re.compile(r"PASSWORD|PASSWD|SECRET(?!AR)|TOKEN|CREDENTIAL|PASSPHRASE|PASSCODE|"
                           r"APIKEY|PRIVATEKEY|MATKHAU")
# common passwords: a seed row with one of these next to a login is an account
COMMON_PW = {"changeme", "password", "secret", "letmein", "qwerty", "admin", "root", "123456",
             "12345678", "123456789", "abc123", "pass", "test", "demo", "default", "welcome", "guest",
             "password1", "111111", "000000", "1234", "12345", "iloveyou", "passw0rd", "p@ssw0rd"}
SECRET_PHRASES = ("mật khẩu", "mat khau", "khóa bí mật", "khoá bí mật", "mã bí mật", "api key")
# a name with one of these words is a setting about a secret (length, lifetime…), not the secret
SETTING_WORDS = {
    "LENGTH", "LEN", "MIN", "MAX", "TTL", "LIFETIME", "TIMEOUT", "EXPIRY", "EXPIRES", "EXPIRE",
    "EXPIRATION", "DURATION", "INTERVAL", "PERIOD", "WINDOW", "ATTEMPTS", "RETRIES", "RETRY",
    "POLICY", "STRENGTH", "ROTATION", "AGE", "COMPLEXITY", "HISTORY", "REQUIRED", "ENABLED",
    "COUNT", "LIMIT", "SIZE", "BITS", "ITERATIONS", "ITERATION", "ROUNDS", "COST", "THRESHOLD",
    "LOCKOUT", "DAYS", "HOURS", "MINUTES", "SECONDS", "VALIDITY", "DIGITS", "CHARS",
}
SETTING_PHRASES = ("độ dài", "thời hạn", "số lần", "tối thiểu", "tối đa", "hết hạn", "min length")
# words that make "…Key" a menu / i18n / settings key, not a secret
KEY_NAME_WORDS = {
    "KEY", "TITLE", "I18N", "LABEL", "MENU", "ROUTE", "TRANSLATION", "MESSAGE", "MSG", "NAME", "NAV",
    "TEXT", "PAGE", "ITEM", "TAB", "SORT", "ROW", "LIST", "GROUP", "CACHE", "STORAGE", "PRIMARY",
    "FOREIGN", "UNIQUE", "LOOKUP", "SETTING", "SETTINGS", "CONFIG", "OPTION", "FIELD", "COLUMN",
    "QUERY", "EVENT", "LOCALE", "LANG", "FORM", "STATE", "ICON", "SECTION", "MODULE",
}
SECRET_OK = re.compile(r"^\s*(secret|bí mật)\s*,\s*(set by|do)\s+\S", re.I)
HARMLESS = re.compile(
    r"^[-+]?\d+([.,]\d+)?(\s*(–|-|to|đến)\s*\d+([.,]\d+)?)?\s*"
    r"(%|s|sec|secs|seconds?|m|mins?|minutes?|h|hours?|d|days?|weeks?|months?|years?|"
    r"chars?|characters?|ký tự|giây|phút|giờ|ngày|tuần|tháng|năm|lần|times|attempts?|bits?)?$|"
    r"^(on|off|true|false|yes|no|bật|tắt|có|không|enabled|disabled|required|optional|none|null|any)$", re.I)
PREFIX = re.compile(r"^((?:[A-Za-z]:[\\/])?[^:\n]+?:\d+:)")
KEY_BLOCK = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
URL_CRED = re.compile(r"(://)(?:[^\s/\"'<>@:]*:[^\s/\"'<>]*|[A-Za-z0-9_\-.~%+]{16,}[^\s/\"'<>]*)@")
CLI_CRED = re.compile(
    r"\b(?:mysql|mysqldump|mysqladmin|mariadb)\b[^\n]*?\s-p\S|"
    r"\b(?:mongosh|mongo|mongodump|mongorestore|mongoimport)\b[^\n]*?\s(?:-p|--password)[\s=]+\S|"
    r"\bsqlcmd\b[^\n]*?\s-P\s*\S|\bredis-cli\b[^\n]*?\s(?:-a|--pass)\s+\S|\bsshpass\s+-p\s*\S|"
    r"\b(?:pg_dump|psql|pg_restore)\b[^\n]*?password=\S|"
    r"(?:^|\s)(?:-u|--user)[\s=]+(?!\d+:\d+\b)[^\s:]+:\S+")
TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[_.\-][A-Za-z0-9]+)*")
ASSIGN = re.compile(
    r"""(?<![A-Za-z0-9_./\-])(?P<name>[A-Za-z_][A-Za-z0-9_.\-]*)(?P<sep>["']?\s*(?:=>|[:=])\s*)"""
    r"""(?:"(?P<dq>[^"\n]*)"|'(?P<sq>[^'\n]*)'|(?P<val>[^\s"',;}<>)|`]+))""")
VI_ASSIGN = re.compile(r"(?P<name>mật khẩu|mat khau|khóa bí mật|khoá bí mật|mã bí mật)\s*[:=]\s*(?P<val>[^\s|,;]+)", re.I)
ACCOUNT_CALL = re.compile(
    r"(?<![A-Za-z0-9_])(create_superuser|createsuperuser|createSuperUser|create_user|createUser|"
    r"set_password|setPassword|make_password|generate_password_hash|password_hash|hashpw|hashSync|bcrypt|"
    r"authenticate|login|signIn|sign_in)\s*\(|"
    r"(?:Hash::make|(?:bcrypt|bcryptjs|argon2)\.hash(?:Sync)?)\s*\(|"
    r"(?i:insert\s+into\s+(?:[\w`\"\[\]]+\.)?[`\"'\[]?(?:auth_?|app_?|res_?|sys_?|core_?|tbl_?|wp_?|system_?)?"
    r"(?:users?|accounts?|admins?|administrators?|credentials?|members?|staffs?|tai_?khoan|nguoi_?dung|"
    r"nhan_?vien|quan_?tri)\b[`\"'\]]?)")
LITERAL = re.compile(r""""(?:[^"\\\n]|\\.)+"|'(?:[^'\\\n]|\\.)+'""")
EMAIL = re.compile(r"^[\w.+\-]+@[\w\-]+(\.[\w\-]+)+$")
ADMIN_NAMES = {"admin", "root", "administrator", "superadmin", "sa", "superuser", "quantri"}
CODE_REF = re.compile(
    r"^[A-Z][A-Z0-9_]{2,}$|process\.env|import\.meta\.env|os\.environ|getenv|env\(|ENV\[|ENV\.fetch|"
    r"^\$\{|^\$[A-Z_]|^env:|\(|^<[^>]+>$")
DOC_REF = re.compile(  # a citation, an id, a path or a route: where the value is, not the value
    r"^\[|^(CQ|D|S|F|J|BP|R|L|THR|SWI|ABU)-\d+\b|^/|^[\w.\-]+(/[\w.\-]+)+(:\d+)?$|\.\w{1,6}:\d+")
ID_SHAPE = re.compile(r"^[a-z][a-z0-9_]*(?:[._\-][a-z0-9_]+)*$")


def words(name):
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", name or "")  # JWTSecret → JWT Secret
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    return {w.upper() for w in re.split(r"[\s_.\-/:]+", name) if w}


def secret_hits(name):
    """The secret words in a name (whole words, or a long one inside a word: PGPASSWORD)."""
    ws = words(name)
    hits = ws & SECRET_WORDS
    joined = re.sub(r"[^A-Z0-9]", "", (name or "").upper())
    hits |= set(SECRET_INSIDE.findall(joined))
    if (name or "").upper().strip("\"'") in SECRET_ALONE:
        hits.add("AUTHORIZATION")
    return hits


def printable_name(tok):
    """A name that is safe to print in the hidden-line marker: an identifier, never a value.
    PGPASSWORD, DB_PASSWORD, smtpPassword, OAUTH2_TOKEN are names; password123, rootpassword,
    S3cr3tPw are not (a secret word inside one lowercase word, or digits inside a word)."""
    parts = [w for w in re.split(r"[\s_.\-/:]+", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", tok)) if w]
    if not parts or any(not re.fullmatch(r"[A-Za-z]+\d*", w) for w in parts):
        return False
    if len(parts) == 1 and re.search(r"\d", parts[0]):
        return False
    if words(tok) & (SECRET_WORDS | SETTING_WORDS | KEY_NAME_WORDS) or tok.upper().strip("\"'") in SECRET_ALONE:
        return True  # a whole secret word: DB_PASSWORD, apiKey
    if {"MAT", "KHAU"} <= words(tok):
        return True  # matKhau, mat_khau
    return tok.isupper()  # PGPASSWORD: an env name; rootpassword: a value


def is_key_name(name):
    """titleKey, i18nKey, key, settingKey: a key of a menu, a translation or a setting."""
    return secret_hits(name) <= {"KEY"} and words(name) <= KEY_NAME_WORDS


def is_secret_name(name):
    low = (name or "").lower()
    return bool(secret_hits(name)) or any(p in low for p in SECRET_PHRASES)


def is_setting_name(name):
    """A name for a setting about a secret (PASSWORD_MIN_LENGTH, TOKEN_TTL, độ dài mật khẩu)."""
    low = (name or "").lower()
    return bool(words(name) & SETTING_WORDS) or any(p in low for p in SETTING_PHRASES)


def is_secret_ok(value):
    """A cell that names who holds the secret instead of holding it."""
    return bool(SECRET_OK.match(value or ""))


def is_harmless(value):
    """A value about a secret, not the secret: numbers, durations, ranges, on / off, empty."""
    parts = [x.strip() for x in re.split(r"\s*(?:/|,|\bor\b|\bhoặc\b)\s*", (value or "").strip()) if x.strip()]
    return not parts or all(HARMLESS.match(p) for p in parts)


def is_code_ref(value):
    """A value that points at where the secret lives (an env name, process.env.X, ${X}, a call)."""
    return bool(CODE_REF.search((value or "").strip().strip("`\"'")))


def is_key_value(value):
    """sales-orders, orders.list, approval_limit: a lowercase key, not a secret."""
    v = (value or "").strip().strip("`\"'")
    return len(v) < 16 and bool(ID_SHAPE.match(v)) and not re.search(r"[a-z]\d|\d[a-z]", v)


def looks_like_credential(value):
    """Strong sign the value IS a secret: one token, 6+ chars, letters with digits or symbols, or 16+."""
    v = (value or "").strip().strip("`\"'")
    if not v or " " in v or is_harmless(v) or is_secret_ok(v) or is_code_ref(v) or DOC_REF.search(v):
        return False
    if re.fullmatch(r"[a-z]+(?:-[a-z]+)+", v):  # auto-generated, set-by-ops: a description
        return False
    return len(v) >= 16 or (len(v) >= 6 and bool(re.search(r"[A-Za-z]", v)) and bool(re.search(r"[\d\W_]", v)))


def value_level(value, name=""):
    """For a value written next to a secret-looking name in a planning doc:
    'fail' when it looks like the secret itself, 'concern' when it is not clearly fine, None when fine."""
    v = (value or "").strip().strip("`\"'").strip()
    if v.lower() in ("", "—", "-", "–", "***", "n/a", "none", "secret", "secret,", "bí", "tbd") or is_secret_ok(v):
        return None
    if is_code_ref(v) or DOC_REF.search(v) or re.fullmatch(r"[a-z]+(?:-[a-z]+)+", v):
        return None
    if name and is_key_name(name) and is_key_value(v):
        return None  # titleKey: orders.list
    if re.fullmatch(r"\d{4,}", v) and not is_setting_name(name):
        return "fail"  # DEFAULT_ADMIN_PASSWORD = 123456 is a password, not a length
    if is_harmless(v):
        return None
    return "fail" if looks_like_credential(v) else "concern"


def has_url_credential(text):
    return bool(URL_CRED.search(text or ""))


def has_key_block(text):
    return bool(KEY_BLOCK.search(text or ""))


def split_prefix(line):
    m = PREFIX.match(line)
    head = m.group(1) if m else ""
    return head, line[len(head):]


def _values(body):
    vals = [next(v for v in (a.group("dq"), a.group("sq"), a.group("val")) if v is not None) for a in ASSIGN.finditer(body)]
    return vals + [x[1:-1] for x in LITERAL.findall(body)]


def looks_like_password(v):
    """A literal after a login in a seed row that is a password, not a label or a role."""
    v = (v or "").strip()
    if not v or " " in v or EMAIL.match(v) or DOC_REF.search(v) or is_code_ref(v):
        return False
    # 4–8 digits is a PIN-like password; a phone or tax number (9+) is not
    return v.lower() in COMMON_PW - ADMIN_NAMES or bool(re.fullmatch(r"\d{4,8}", v)) or looks_like_credential(v)


def _safe(v):
    return is_harmless(v) or is_key_value(v) or is_code_ref(v)


def _call_args(text, call):
    """The text inside the call's own parentheses (an SQL insert: the rest of the line)."""
    if not call.group(0).rstrip().endswith("("):
        return text[call.end():]
    depth, i = 1, call.end()
    while i < len(text) and depth:
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        i += 1
    return text[call.end():i - 1 if depth == 0 else i]


def secret_reasons(body, flows=False):
    """Why this line must not be printed: the names / signs found (empty list = safe to print).
    `flows` is accepted for older callers; both modes use the same rules (a key name is judged by
    its own value, so menu and i18n keys stay visible everywhere)."""
    found = []
    if KEY_BLOCK.search(body):
        found.append("·private key")
    vals = _values(body)
    assigned = {}
    for a in ASSIGN.finditer(body):
        assigned.setdefault(a.group("name"), []).append(
            next(v for v in (a.group("dq"), a.group("sq"), a.group("val")) if v is not None))
    about_only = True
    for tok in dict.fromkeys(TOKEN.findall(body)):
        if not secret_hits(tok):
            continue
        if is_key_name(tok) and all(_safe(v) for v in assigned.get(tok, [])):
            continue  # key: 'approval_limit', titleKey: 'orders.list': judged by its own value
        found.append(tok)
        if not is_setting_name(tok):
            about_only = False
    low = body.lower()
    for p in SECRET_PHRASES:
        if p in low:
            found.append("·" + p)
            about_only = about_only and is_setting_name(body)
    if CLI_CRED.search(body):
        found.append("·command-line password")
        about_only = False
    call = ACCOUNT_CALL.search(body)
    if call and LITERAL.search(_call_args(body, call)):
        g = call.group(0).rstrip("( ")
        found.append("§" + (re.sub(r"[`\"'\[\]]", "", g.split()[-1]) if g.lower().startswith("insert") else g))
        about_only = False
    lits = [x[1:-1].strip() for x in LITERAL.findall(body)]
    logins = [i for i, x in enumerate(lits) if EMAIL.match(x) or x.lower() in ADMIN_NAMES]
    nxt = lits[logins[0] + 1] if logins and logins[0] + 1 < len(lits) else ""
    if logins and (any(i > logins[0] and looks_like_password(x) for i, x in enumerate(lits))
                   or (nxt.islower() and (nxt == lits[logins[0]] or nxt in COMMON_PW))):
        found.append("·account values")  # ('admin@congty.vn', 'Admin@123', 'ADMIN') — not ('admin', 'Full access')
        about_only = False
    if found and about_only and "·private key" not in found and all(is_harmless(v) for v in vals):
        return []  # PASSWORD_MIN_LENGTH = 8: a setting about a secret, safe to show
    return found


# positions where a word is known to be a NAME; anything else on a hidden line prints "a value"
NAME_AT = [
    re.compile(r"(?:^|[\s;(])--?(?:D)?(?P<n>[A-Za-z_][\w.\-]*)[=\s]"),          # --password=…, -Dspring.x.password=…
    re.compile(r"<(?P<n>[A-Za-z_][\w.\-:]*)[\s>/]"),                           # <password>…
    re.compile(r"\bname\s*=\s*[\"'](?P<n>[^\"']+)[\"']"),                        # <field name="password">
    re.compile(r"(?:process\.env|import\.meta\.env)\.(?P<n>\w+)|"
               r"(?:getenv|env|ENV\.fetch|Getenv|env::var|GetEnvironmentVariable|define|config)\(\s*[\"'](?P<m>\w[\w.]*)|"
               r"(?:os\.environ|ENV)\s*(?:\.get\(|\[)\s*[\"'](?P<o>\w+)|\$\{(?P<p>\w+)|\$(?P<q>[A-Z_][A-Z0-9_]*)"),
    re.compile(r"\.(?P<n>[A-Za-z_]\w*)\b"),                                      # .password
    re.compile(r"\b(?P<n>[A-Za-z_]\w*)\s*\("),                                     # setPassword(
]


def proven_names(body):
    """The words of a line that sit where only a name can be: the left side of an assignment, an
    object key (after { , [ ( or at the start), a --flag / -D name, an XML tag or name="…", an env
    read, a .member or a call. A value never sits there, so only these may be printed."""
    out = set()
    for a in ASSIGN.finditer(body):
        b = a.start("name")
        if b and body[b - 1] in "\"'":  # a quoted key only after { , [ ( or at the start
            before = body[:b - 1].rstrip()
            if before and before[-1] not in "{[,(":
                continue
        out.add(a.group("name"))
    for rx in NAME_AT:
        for m in rx.finditer(body):
            out |= {v for v in m.groupdict().values() if v}
    return out


def mask(line, flows=False):
    nl = "\n" if line.endswith("\n") else ""
    head, body = split_prefix(unicodedata.normalize("NFC", line.rstrip("\r\n")))
    found = secret_reasons(body, flows)
    if found:
        names_ok = proven_names(body)

        def as_name(tok):
            """tok, or the part of a dotted token that is a proven name (process.env.X → X)."""
            tok = tok.strip("\"'")
            parts = tok.split(".")
            cands = [tok] + ([tok[1:]] if tok.startswith("D") else []) + [".".join(parts[i:]) for i in range(1, len(parts))]
            return next((c for c in cands if c in names_ok and printable_name(c)), "a value")
        shown = [f[1:] if f.startswith("§") else f if f.startswith("·") else as_name(f) for f in found]
        shown = [x.lstrip("·") for x in shown]
        names = ", ".join(dict.fromkeys(shown))[:120]
        return f"{head} [secret line hidden: {names}]{nl}"
    return head + URL_CRED.sub(r"\1***@", body) + nl


def doc_level(line):
    """For one line of a planning doc: ('fail' | 'concern' | None, names). Names are expected there;
    only a value that looks like the secret itself counts."""
    line = unicodedata.normalize("NFC", line)
    if has_url_credential(line) or has_key_block(line):
        return "fail", ["URL credentials or private key"]
    worst, names = None, []

    def judge(lvl, name):
        nonlocal worst
        if lvl:
            names.append(name)
            worst = "fail" if "fail" in (lvl, worst) else "concern"
    for a in ASSIGN.finditer(line):
        if is_secret_name(a.group("name")):
            val = next(v for v in (a.group("dq"), a.group("sq"), a.group("val")) if v is not None)
            judge(value_level(val, a.group("name")), a.group("name"))
    for a in VI_ASSIGN.finditer(line):
        judge(value_level(a.group("val"), a.group("name")), a.group("name"))
    call = ACCOUNT_CALL.search(line)
    if call:
        for lit in LITERAL.findall(_call_args(line, call)):
            if "://" not in lit and not EMAIL.match(lit[1:-1]) and lit[1:-1].lower() not in ADMIN_NAMES:
                judge(value_level(lit, "password"), call.group(0).rstrip("( "))
    return worst, names


CASES = [  # (input, flows, must not appear in output, must stay in output) — every example from the audits
    ("a/settings.py:3:DEFAULT_ADMIN_PASSWORD = 'admin123'", False, "admin123", "DEFAULT_ADMIN_PASSWORD"),
    ("a/settings.py:4:DEFAULT_ADMIN_PASSWORD = '123456'", False, "123456", "a/settings.py:4:"),
    ("x.properties:2:superadmin.password=S3cret", False, "S3cret", "superadmin.password"),
    ("key_store.py:12:API_KEY='abc'", False, "abc", "key_store.py:12:"),
    ("C:\\app\\cfg.py:7:SECRET_KEY = 'zz9'", False, "zz9", "C:\\app\\cfg.py:7:"),
    ("DATABASE_URL: postgres://u:p@ss@db/x", False, "p@ss", "@db/x"),
    ("SENTRY=https://abc123def456ghi789@o1.ingest.sentry.io/5", False, "abc123def456ghi789", "sentry.io"),
    ("git clone ssh://git@github.com/x", False, "", "ssh://git@github.com"),
    ('JWT_SECRET: "abc 123 xyz"  api_key=xyz token = "t0k"', False, "abc 123", "JWT_SECRET"),
    ('appKey: "zz", compass = north', False, '"zz"', "appKey"),
    ("Server=x;Pwd=hunter2;", False, "hunter2", "Pwd"),
    ("'password' => Hash::make('admin123'),", False, "admin123", "password"),
    ("$u->password = Hash::make('admin123');", False, "admin123", ""),
    ("'password' => env('DB_PASSWORD', 'root'),", False, "root'", "DB_PASSWORD"),
    ("const pw = process.env.ADMIN_PASSWORD || 'admin123'", False, "admin123", "ADMIN_PASSWORD"),
    ('pw = os.getenv("ADMIN_PASSWORD", "admin")', False, '"admin"', "ADMIN_PASSWORD"),
    ("define('DB_PASSWORD', 'root');", False, "'root'", "DB_PASSWORD"),
    ("mysql -u root --password=root mydb", False, "=root", "password"),
    ("url=jdbc:mysql://h/db?user=root&password=root", False, "password=root", "secret line hidden"),
    ("db.users.insert({name: 'a', password: 'x9'})", False, "x9", "password"),
    ("User.objects.create_superuser('admin', 'a@b.c', 'hunter2')", False, "hunter2", "create_superuser"),
    ("INSERT INTO users (login, pw) VALUES ('admin', 'hunter2');", False, "hunter2", "users"),
    ('INSERT INTO "User" (email, hash) VALUES (\'a@b.c\', \'h4sh\');', False, "h4sh", "User"),
    ("insert into auth.users values ('root', 'r00t');", False, "r00t", "users"),
    ("INSERT INTO USERS VALUES ('root', 'r00t');", False, "r00t", "USERS"),
    ('KEY = "-----BEGIN RSA PRIVATE KEY-----MIIabc"', False, "MIIabc", "private key"),
    ("seed.sql:3:-- Mật khẩu: Admin@123", False, "Admin@123", "mật khẩu"),
    ("PASSWORD_MIN_LENGTH = 8", False, "", "= 8"),
    ("TOKEN_LIFETIME: 60 min", False, "", "60 min"),
    ("PASSWORD_LENGTH: 6–32", False, "", "6–32"),
    ("const ttl = 60", False, "", "const ttl = 60"),
    ("mongoose.connect('mongodb://localhost/app')", False, "", "mongodb://localhost/app"),
    ("PASSPORT_NO=123456", False, "", "123456"),
    ("menu.xml:4:<menuitem id='m1' name='Sales Orders' key='sales-orders'/>", True, "", "sales-orders"),
    ("en.json:9:  \"titleKey\": \"orders.list\",", True, "", "orders.list"),
    ("en.json:10:  \"reset_token\": \"Reset\",", True, '"Reset"', "reset_token"),
    ("PGPASSWORD=postgres psql -h db", False, "postgres", "PGPASSWORD"),
    ("smtp.SMTPPassword = 'm4il!'", False, "m4il", "SMTPPassword"),
    ("JWTSecret: 'jw7'", False, "jw7", "JWTSecret"),
    ("matKhau: '123456'", False, "123456", "matKhau"),
    ("mk: 'Ab12'", False, "Ab12", ""),
    ("pw = 'admin123'", False, "admin123", ""),
    ("headers: { Authorization: 'Basic YWRtaW46YWRt' }", False, "YWRt", "Authorization"),
    ("mysql -u root -proot mydb", False, "proot", "command-line password"),
    ("curl -u admin:admin123 http://x", False, "admin123", ""),
    ("seed.sql:12:  ('admin@congty.vn', 'Admin@123', 'ADMIN'),", False, "Admin@123", "seed.sql:12:"),
    ("INSERT INTO tai_khoan VALUES ('root', 'r00t');", False, "r00t", "tai_khoan"),
    ("INSERT INTO \"User\" VALUES ('a', 'pw1x');", False, "pw1x", "[secret line hidden: User]"),
    ("my dir/a b.py:3:API_KEY='abc'", False, "abc", "my dir/a b.py:3:"),
    ("Setting::create(['key' => 'approval_limit', 'value' => '1000']);", False, "", "approval_limit"),
    ("TOKEN_EXPIRATION = 86400", False, "", "86400"),
    ("KEY_SIZE = 2048", False, "", "2048"),
    ("x.js:3:apiKey: 'AIzaSyD-abc123'", True, "AIzaSy", "apiKey"),
    ("x.js:4:i18nKey: 'menu.orders'", True, "", "menu.orders"),
    ("crlf.py:1:const ttl = 60\r\n", False, "\r", "const ttl = 60"),
    ("seed.sql:2:-- Ma\u0302\u0323t khẩu: Zz9!x", False, "Zz9", ""),
    # round 6: the marker never prints a value; narrower account / table / word rules
    ("a.py:1:DEFAULT_ADMIN_PASSWORD = 'password123'", False, "password123", "DEFAULT_ADMIN_PASSWORD"),
    ("x = 'my-jwt-secret-key'", False, "my-jwt", "secret line hidden"),
    ("--password=rootpassword", False, "rootpassword", "secret line hidden"),
    ("PASSWORD=MySecretPass", False, "MySecretPass", "PASSWORD"),
    ("redis-cli -a S3cr3tPw", False, "S3cr3tPw", "command-line password"),
    ("b.sql:2:  ('admin@congty.vn', '123456', 'ADMIN'),", False, "123456", "account values"),
    ("  ('admin', 'Full access'),", False, "", "Full access"),
    ("{path:'/admin', name:'admin', title:'Quản trị'}", False, "", "Quản trị"),
    ("ROLE_CHOICES = [('admin', 'Administrator'), ('staff', 'Staff')]", False, "", "Administrator"),
    ("  ('ACME', 'info@acme.vn', 'Hanoi'),", False, "", "info@acme.vn"),
    ("class AuthorizationGuard implements CanActivate", False, "", "AuthorizationGuard"),
    ("secretary_name = 'Lan'", False, "", "secretary_name"),
    ("docker run -u 1000:1000 img", False, "", "1000:1000"),
    ("mongosh -p S3cr", False, "S3cr", ""),
    ("sqlcmd -S db -U sa -P Pa55w0rd", False, "Pa55w0rd", ""),
    ("sshpass -p hunter22 ssh x", False, "hunter22", ""),
    ("bcrypt.hash('Admin@123', 10)", False, "Admin@123", "bcrypt.hash"),
    ("const h = bcrypt.hashSync('Zx9!pass', 10)", False, "Zx9", ""),
    ("INSERT INTO user_roles VALUES (1, 2);", False, "", "user_roles"),
    ("INSERT INTO chart_of_accounts VALUES ('111', 'Cash');", False, "", "chart_of_accounts"),
    ("headers: { Authorization: 'Bearer abc' }", False, "abc", "Authorization"),
    # round 7: names print only from a name position
    ("a:1:mysqld --password=MySecretPass", False, "MySecretPass", "password"),
    ("java -Dspring.datasource.password=AdminPassword -jar app.jar", False, "AdminPassword", "spring.datasource.password"),
    ("<password>SuperSecret</password>", False, "SuperSecret", "password"),
    ('<field name="password">AdminPassword</field>', False, "AdminPassword", "password"),
    ("const pw = isDev ? 'DevPassword' : prod", False, "DevPassword", "pw"),
    ("-- login: admin@x.vn / AdminPass", False, "AdminPass", "secret line hidden"),
    ("// don't use 'AdminPass' here, password is set", False, "AdminPass", "secret line hidden"),
    ("DB_PASSWORD=SUPERSECRET", False, "SUPERSECRET", "DB_PASSWORD"),
    ("  ('ACME', 'info@acme.vn', '0281234567'),", False, "", "0281234567"),
    ("  ('admin', 'admin', 'ADMIN'),", False, "'admin', 'ADMIN'", "account values"),
    ("  ('root', 'root'),", False, "'root'),", "account values"),
    ("  ('admin@x.vn', 'welcome'),", False, "welcome", "account values"),
    ("  ('admin', 'Admin'),", False, "", "'Admin'"),
    ("TOKEN_VALIDITY = 86400", False, "", "86400"),
]
DOC_CASES = [  # (planning-doc line, expected level)
    ("| S-03 | L0 | SMTP_PASSWORD | yes | secret, set by ops | env: SMTP_PASSWORD | — | all | [Source: .env.example:3] |", None),
    ("| 1 | x | `src/auth/token.service.ts:88` | low | y |", None),
    ("| S-09 | L5 | Login (staff) | yes | — | screen: app:/login | — | — | 'x' |", None),
    ("JWT_SECRET: process.env.JWT_SECRET", None),
    ("JWT_SECRET = ${JWT_SECRET}", None),
    ("ADMIN_PASSWORD: auto-generated", None),
    ("PASSWORD_MIN_LENGTH = 8", None),
    ("DEFAULT_ADMIN_PASSWORD = 123456", "fail"),
    ("ADMIN_PASSWORD = admin123", "fail"),
    ("ADMIN_PASSWORD = changeme", "concern"),
    ("Mật khẩu: Admin@123", "fail"),
    ("create_superuser('admin', 'a@b.c', 'hunter2')", "fail"),
    ("DATABASE_URL: postgres://u:p@db/x", "fail"),
    ("Admin password: [Source: db/seed.ts:4]", None),
    ("SMTP password: CQ-007", None),
    ("| F-02 | Sign in | critical | — | — | `AuthController.login()` | — | — | 'x' |", None),
    ("| S-01 | i18n key: menu.orders | titleKey: orders.list |", None),
    ("TOKEN_EXPIRATION = 86400", None),
    ("KEY_SIZE = 2048", None),
    ("matKhau = Abc@1234", "fail"),
    ("PGPASSWORD=postgres", "concern"),
    ("TOKEN_VALIDITY = 86400", None),
    ("OTP_DIGITS = 6", None),
]


def self_test():
    bad = 0
    for text, flows, gone, kept in CASES:
        out = mask(text, flows)
        if (gone and gone in out) or (kept and kept not in out):
            bad += 1
            print(f"FAIL: {text!r} -> {out!r}")
    for text, want in DOC_CASES:
        got = doc_level(text)[0]
        if got != want:
            bad += 1
            print(f"FAIL doc: {text!r} -> {got!r}, want {want!r}")
    total = len(CASES) + len(DOC_CASES)
    print(f"mask self-test: {total - bad}/{total} ok")
    return 1 if bad else 0


if __name__ == "__main__":
    try:  # UTF-8 both ways; "\n" endings on Windows too (no CRLF in what bash reads)
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", newline="\n")
    except (AttributeError, ValueError):
        pass
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    flows_mode = "--flows" in sys.argv
    for ln in sys.stdin:
        sys.stdout.write(mask(ln, flows_mode))
