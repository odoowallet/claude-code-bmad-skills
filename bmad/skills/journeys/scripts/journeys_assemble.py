#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — merge fanned-out journey parts into journeys.md (planning only).

After a fan-out (templates/fanout-brief.md), each subagent wrote one part file with main journeys
whose Needs use raw makers (`SETUP: … · app:/route`, `J:<title>`, `seed: …`, `outside: …`, `CQ: …`).
This script:
  - numbers the main journeys J-01, J-02 … (skipping ids journeys.md already uses: the setup
    journeys the coordinator wrote first, J-00 and the next free numbers);
  - turns each maker into its final form: a SETUP maker → `J-00 step N` by matching its route with
    the Screen of a setup journey step (longest path prefix), `J:<title>` → `J-NN`, `seed: x` →
    `seed (x)`, `CQ: q` → `<prefix>NN` listed under "## Open questions";
  - names every branch `J-NNa · …`;
  - keeps journeys.md's header, Personas and setup journeys, replaces main journeys with the same
    title, and appends the rest.

Usage (from the project root):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/journeys/scripts/journeys_assemble.py" \
      <parts-dir> [--order "Title A;Title B"] [--cq-prefix CQ-J] [--map "/route=J-00 step 1;text=J-08 step 2"] [--write]
Without --write it only reports (makers it could not resolve, numbering). Exit 1 when a maker is
unresolved. Then run journeys_check.py. PLANNING ONLY: reads and writes planning files.
"""
import glob
import os
import re
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def out_dir():
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", t, re.M)
        if m and "{{" not in m.group(1):
            return os.path.join(ROOT, m.group(1).replace("{project-root}/", ""))
    return os.path.join(ROOT, "bmad-output")


def blocks(text):
    """[(title, body)] for every `## Title` block; body ends before the next ## or a ### tail."""
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    out = []
    for i in range(1, len(parts), 2):
        out.append((parts[i].strip(), parts[i + 1]))
    return parts[0], out


def screen_routes(body):
    """[(n, app, path)] of a journey's steps."""
    out = []
    for r in re.finditer(r"^\|\s*(\d+)\s*\|[^|]*\|[^|]*\|([^|]*)\|", body, re.M):
        s = r.group(2).strip().strip("`")
        app, _, path = s.rpartition(":") if ":/" in s else ("", "", s)
        if path.startswith("/"):
            out.append((int(r.group(1)), app.strip(), path.split("?")[0].rstrip("/") or "/"))
    return out


def route_refs(text):
    """app:/route or bare /route mentions in a maker."""
    refs = []
    for m in re.finditer(r"(?:([\w.-]+):)?(/[\w\-./\[\]]*[\w\]])", text):
        app, path = (m.group(1) or ""), m.group(2).rstrip("/.")
        if app in ("http", "https") or "." in path.split("/")[-1]:   # URLs and file paths are not screens
            continue
        refs.append((app, path))
    return refs


def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        print(__doc__.split("Usage")[1].split("Without")[0].strip())
        return 2
    parts_dir = os.path.join(ROOT, args[0]) if not os.path.isabs(args[0]) else args[0]
    opt = lambda k, d="": args[args.index(k) + 1] if k in args and args.index(k) + 1 < len(args) else d
    prefix = opt("--cq-prefix", "CQ-J")
    manual = [tuple(x.split("=", 1)) for x in opt("--map").split(";") if "=" in x]   # "/route=J-00 step 1" or "text=J-00 step 1"
    jf = os.path.join(out_dir(), "journeys.md")
    base = open(jf, encoding="utf-8").read() if os.path.isfile(jf) else "# User journeys\n\n"
    head, existing = blocks(base)

    # setup journeys already written: route → "J-00 step N"
    setup_steps, used = [], set()
    kept = []
    for title, body in existing:
        m = re.match(r"(J-\d+)\s*·\s*(.+)", title)
        if not m:
            kept.append((title, body))
            continue
        used.add(m.group(1))
        if re.search(r"^\s*-\s*\*\*Kind:\*\*\s*setup", body, re.M):
            setup_steps += [(m.group(1), n, app, path) for n, app, path in screen_routes(body)]
        kept.append((title, body))

    # parts → main journeys
    mains, tails = [], []
    for pf in sorted(glob.glob(os.path.join(parts_dir, "*.md"))):
        t = open(pf, encoding="utf-8").read()
        _, bl = blocks(t)
        for title, body in bl:
            cut = re.search(r"^###\s", body, re.M)
            if cut:
                tails.append(f"<!-- {os.path.basename(pf)} -->\n" + body[cut.start():])
                body = body[:cut.start()]
            mains.append((re.sub(r"^J-\d+\s*·\s*", "", title), body.rstrip() + "\n"))
    order = [x.strip() for x in opt("--order").split(";") if x.strip()]
    if order:
        mains.sort(key=lambda m: order.index(m[0]) if m[0] in order else len(order))
    existing_titles = {re.sub(r"^J-\d+\s*·\s*", "", t): re.match(r"(J-\d+)", t).group(1)
                       for t, _ in kept if re.match(r"J-\d+", t)}
    ids, nxt = {}, 1
    for title, _ in mains:
        if title in existing_titles:
            ids[title] = existing_titles[title]
            continue
        while f"J-{nxt:02d}" in used:
            nxt += 1
        ids[title] = f"J-{nxt:02d}"
        used.add(ids[title])
    by_title = {t.lower(): i for t, i in ids.items()}
    by_title.update({t.lower(): i for t, i in existing_titles.items()})

    cqs, unresolved = [], []
    prev = re.findall(re.escape(prefix) + r"(\d+)", base)
    cq_n = max([int(x) for x in prev] or [0])

    def maker(cell, jid):
        nonlocal cq_n
        c = cell.strip()
        seed = ""
        m = re.search(r"\s*·?\s*also seed:\s*(.+)$", c)
        if m:
            seed, c = m.group(1).replace("`", "").strip(), c[:m.start()].strip()
        if c.startswith("SETUP:"):
            own = re.search(r"(?:step|bước)\s+(\d+)\s+(?:of this journey|của hành trình này)", c)
            hits = [f"{jid} step {own.group(1)}"] if own else []
            for app, path in route_refs(c):
                best = None
                for sj, n, sapp, spath in setup_steps:
                    if app and sapp and app != sapp:
                        continue
                    if path == spath or path.startswith(spath + "/") or spath.startswith(path + "/"):
                        score = min(len(path), len(spath))
                        if not best or score > best[0]:
                            best = (score, f"{sj} step {n}")
                if best and best[1] not in hits:
                    hits.append(best[1])
            for key, val in manual:
                if key.strip() and key.strip() in c and val.strip() not in hits:
                    hits.append(val.strip())
            if not hits:
                unresolved.append(f"{jid}: {cell.strip()[:140]}")
                return cell
            return " · ".join(hits) + (f" · seed ({seed})" if seed else "")
        if c.startswith("J:"):
            m = re.match(r"J:\s*(.+?)(?:\s*\((?:step|bước)\s+(\d+)\))?\s*$", c)
            name = m.group(1).strip().lower()
            j = by_title.get(name) or next((v for k, v in by_title.items() if k.startswith(name) or name.startswith(k)), None)
            if not j:
                unresolved.append(f"{jid}: {cell.strip()[:140]}")
                return cell
            return f"{j} step {m.group(2)}" if m.group(2) else j
        if c.startswith("seed:"):
            return "seed (" + c[5:].replace("`", "").strip() + ")"
        if c.startswith("CQ:"):
            cq_n += 1
            cid = f"{prefix}{cq_n:02d}"
            cqs.append((cid, jid, c[3:].strip()))
            return cid
        return cell.strip()

    rendered = {}
    for title, body in mains:
        jid = ids[title]
        nm = re.search(r"\*\*Needs:\*\*\s*\n(.*?)(?=^\|\s*#\s*\||^##\s|^\s*-\s*\*\*|\Z)", body, re.S | re.M)
        if nm:
            def fix(m):
                cells = m.group(0).strip().strip("|").split("|")
                if len(cells) != 4 or cells[0].strip().lower() == "need" or set(cells[0].strip()) <= set("-: "):
                    return m.group(0)
                cells[2] = " " + maker(cells[2], jid) + " "
                return "|" + "|".join(cells) + "|"
            body = body[:nm.start(1)] + re.sub(r"^\|.*\|[ \t]*$", fix, nm.group(1), flags=re.M) + body[nm.end(1):]
        letter, in_br, lines = 0, False, []
        for ln in body.split("\n"):
            if re.match(r"^\s*-\s*\*\*Branches:?\*\*", ln):
                in_br = True
            elif re.match(r"^\s*-\s*\*\*Done when", ln):
                in_br = False
            else:
                b = re.match(r"^(\s+)- \*\*(?:[a-z] · )?(?!J-\d)([^*]+?):\*\*(.*)$", ln)
                if in_br and b and len(b.group(1)) <= 2 and letter < 26:
                    ln = f"{b.group(1)}- **{jid}{chr(97 + letter)} · {b.group(2)}:**{b.group(3)}"
                    letter += 1
            lines.append(ln)
        rendered[title] = (jid, "\n".join(lines))

    # write: header + kept blocks (replacing mains with the same title) + new mains + open questions
    out = [head.rstrip() + "\n"]
    done = set()
    for title, body in kept:
        plain = re.sub(r"^J-\d+\s*·\s*", "", title)
        if plain.lower().startswith("open questions") or plain.lower().startswith("câu hỏi mở"):
            continue
        if plain in rendered:
            jid, b = rendered[plain]
            out.append(f"## {jid} · {plain}\n{b}")
            done.add(plain)
        else:
            out.append(f"## {title}\n{body.rstrip()}\n")
    for title, _ in mains:
        if title not in done:
            jid, b = rendered[title]
            out.append(f"## {jid} · {title}\n{b}")
    old_q = re.search(r"^## (?:Open questions|Câu hỏi mở).*?(?=^## |\Z)", base, re.S | re.M)
    rows = re.findall(r"^\|\s*" + re.escape(prefix) + r"\d+.*$", old_q.group(0), re.M) if old_q else []
    rows += [f"| {c} | {j} | {q} |" for c, j, q in cqs]
    if rows:
        out.append("## Open questions\n\nCandidates for `bmad:cq` Raise: each one blocks the need that names it.\n\n"
                   "| ID | Journey | Question |\n|---|---|---|\n" + "\n".join(rows) + "\n")
    text = "\n---\n\n".join(x.rstrip() + "\n" for x in out)

    print(f"{len(mains)} main journey(s) from {parts_dir}: " + ", ".join(f"{ids[t]} {t}" for t, _ in mains))
    print(f"setup steps with a screen: {len(setup_steps)} · new open questions: {len(cqs)}")
    for u in unresolved:
        print("  ! unresolved maker — " + u)
    if tails:
        tp = os.path.join(parts_dir, "_tails.md")
        open(tp, "w", encoding="utf-8").write("\n\n".join(tails))
        print(f"setup makers and notes from the parts: {os.path.relpath(tp, ROOT)}")
    if "--write" in args:
        open(jf, "w", encoding="utf-8").write(text)
        print(f"wrote {os.path.relpath(jf, ROOT)} — now run journeys_check.py")
    else:
        print("(dry run: add --write to write journeys.md)")
    return 1 if unresolved else 0


if __name__ == "__main__":
    sys.exit(main())
