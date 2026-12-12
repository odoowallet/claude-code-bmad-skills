#!/usr/bin/env python3
"""User guide from the tours: a voice-over per step, a short clip per step, and guide.html.

Used by runner.py (`tour plan --guide`, `tour index`). Standard library only; external tools are
optional and found on PATH:
- voice: macOS `say` (a voice for the guide's language, e.g. Linh for Vietnamese), `espeak-ng`, or the
  command in `evidence.tts` (`{text}` / `{out}` placeholders). None → guide.html reads the line with the
  browser's own voice (speechSynthesis).
- clips: `ffmpeg` cuts tours/<slug>/<run>/steps/NN.mp4 from the run's video and lays the voice over it.
  None → guide.html plays the step's part of the run video and the voice file beside it.
"""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess

LOCALES = {"vi": "vi-VN", "en": "en-US", "fr": "fr-FR", "de": "de-DE", "es": "es-ES", "ja": "ja-JP", "zh": "zh-CN",
           "ko": "ko-KR", "th": "th-TH", "id": "id-ID", "ar": "ar-AE", "pt": "pt-BR", "it": "it-IT", "ru": "ru-RU"}


def lang_code(v):
    """'vi', 'Vietnamese', 'vi-VN', 'Tiếng Việt' → 'vi'; '' → 'en'."""
    v = (v or "").strip().lower()
    if not v:
        return "en"
    if v.startswith(("vi", "tiếng việt", "tieng viet")) or "viet" in v:
        return "vi"
    return re.split(r"[-_ ]", v)[0][:2] if re.match(r"^[a-z]{2}\b", v) else "en"


def locale_of(lang):
    return LOCALES.get(lang, lang + "-" + lang.upper() if len(lang) == 2 else "en-US")


# ---------------------------------------------------------------- narration text
def pronunciation(text):
    """journeys.md `## Pronunciation` (or `## Cách đọc`) table `| Text | Say as |` → [(text, say as)].
    Applied to every voice-over line before the voice reads it (MLRO, AED, goAML, product codes…)."""
    m = re.search(r"^##\s+(?:Pronunciation|Cách đọc)\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S | re.I)
    out = []
    for r in re.finditer(r"^\|([^|\n]+)\|([^|\n]+)\|", m.group(1) if m else "", re.M):
        a, b = r.group(1).strip(), r.group(2).strip()
        if a and not set(a) <= set("-: ") and a.lower() not in ("text", "chữ", "viết"):
            out.append((a.strip("`"), b))
    return out


def _plain(s):
    s = re.sub(r"<!--.*?-->", "", s or "")
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"\*\*([^*]*)\*\*|\*([^*]*)\*", lambda m: m.group(1) or m.group(2) or "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def narration(step, lang, total=None):
    """The voice-over line of a step: the journey's Say column when written (a person approved it), else
    a plain line made from the step (marked draft in the guide)."""
    if step.get("say"):
        return _plain(step["say"]), True
    n = step["n"]
    if lang == "vi":
        head = f"Bước {n}" + (f" trên {total}" if total else "") + ". "
        return _plain(head + step["do"].rstrip(".") + ". Kết quả: " + step["expect"]), False
    head = f"Step {n}" + (f" of {total}" if total else "") + ". "
    return _plain(head + step["do"].rstrip(".") + ". You should see: " + step["expect"]), False


def spoken(text, pron):
    for a, b in pron:
        text = re.sub(r"(?<!\w)" + re.escape(a) + r"(?!\w)", b, text)
    return text


# ---------------------------------------------------------------- voice engines
def _say_voice(lang):
    try:
        r = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    want = locale_of(lang).replace("-", "_").lower()
    voices = [ln for ln in r.stdout.splitlines() if re.search(r"\s" + re.escape(want) + r"\s", ln.lower() + " ")]
    if not voices:
        voices = [ln for ln in r.stdout.splitlines() if re.search(r"\s" + re.escape(lang) + r"_", ln.lower())]
    return re.split(r"\s{2,}", voices[0].strip())[0] if voices else ""


def engine(setting, lang):
    """→ (name, fn(text, out_base) → file or '') or (reason, None). setting: evidence.tts —
    auto (default) | off | a command with {text} and {out} (out without extension; write {out}.wav)."""
    setting = (setting or "auto").strip()
    if setting.lower() in ("off", "no", "false", "none"):
        return "off (evidence.tts)", None
    if "{text}" in setting and "{out}" in setting:
        def custom(text, out):
            cmd = setting.replace("{text}", text.replace('"', "'")).replace("{out}", out)
            subprocess.run(cmd, shell=True, capture_output=True, timeout=120)
            return next((out + e for e in (".m4a", ".mp3", ".wav") if os.path.isfile(out + e)), "")
        return "evidence.tts command", custom
    if shutil.which("say"):
        voice = _say_voice(lang)
        if voice:
            def mac(text, out):
                subprocess.run(["say", "-v", voice, "-o", out + ".m4a", "--file-format=m4af", "--data-format=aac", text],
                               capture_output=True, timeout=120)
                return out + ".m4a" if os.path.isfile(out + ".m4a") else ""
            return f"say -v {voice}", mac
    for exe in ("espeak-ng", "espeak"):
        if shutil.which(exe):
            def esp(text, out, exe=exe):
                subprocess.run([exe, "-v", lang, "-s", "150", "-w", out + ".wav", text], capture_output=True, timeout=120)
                return out + ".wav" if os.path.isfile(out + ".wav") else ""
            return f"{exe} -v {lang}", esp
    return (f"no voice for '{lang}' on this machine (macOS say with a {locale_of(lang)} voice, espeak-ng, or "
            "evidence.tts): the guide page reads each line with the browser's voice"), None


def duration(path):
    """Seconds of an audio file, or 0.0."""
    if path.endswith(".wav"):
        import wave
        try:
            with wave.open(path) as w:
                return w.getnframes() / float(w.getframerate() or 1)
        except (OSError, EOFError, wave.Error):
            return 0.0
    for cmd in (["afinfo", path], ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]):
        if shutil.which(cmd[0]):
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            except (OSError, subprocess.SubprocessError):
                continue
            m = re.search(r"duration:\s*([\d.]+)", r.stdout) or re.search(r"^([\d.]+)\s*$", r.stdout.strip())
            if m:
                return float(m.group(1))
    return 0.0


def make_voices(ev_dir, journeys, lang, eng_fn, pron):
    """tours/<slug>/voice/NN.(m4a|wav) per step, remade only when the line changed (NN.txt keeps it).
    → {slug: {n: {"text", "approved", "ms", "file"}}}. Without an engine: text and an estimated ms only."""
    out = {}
    for j in journeys:
        vd = os.path.join(ev_dir, "tours", j["slug"], "voice")
        per = {}
        total = len(j["steps"])
        for s in j["steps"]:
            text, ok = narration(s, lang, total)
            say = spoken(text, pron)
            ms = int(len(say) / 13.0 * 1000) + 600   # about 13 characters a second
            f = ""
            if eng_fn:
                os.makedirs(vd, exist_ok=True)
                base = os.path.join(vd, f"{s['n']:02d}")
                key = hashlib.sha1(say.encode("utf-8")).hexdigest()[:12]
                old = next((base + e for e in (".m4a", ".mp3", ".wav") if os.path.isfile(base + e)), "")
                try:
                    same = open(base + ".txt", encoding="utf-8").read().startswith(key)
                except OSError:
                    same = False
                f = old if old and same else eng_fn(say, base)
                if f:
                    open(base + ".txt", "w", encoding="utf-8").write(key + "\n" + say + "\n")
                    d = duration(f)
                    if d:
                        ms = int(d * 1000)
            per[s["n"]] = {"text": text, "approved": ok, "ms": ms, "file": os.path.relpath(f, os.path.join(ev_dir, "tours")) if f else ""}
        out[j["slug"]] = per
    return out


# ---------------------------------------------------------------- clips
def cut_clips(ev_dir, slug_, steps, ff):
    """With ffmpeg: one clip per step, tours/<run>/steps/NN.mp4, cut from the run's video between the step's
    t and t_end (or the next step's t), the voice laid over it and the last frame held while it speaks.
    steps = evidence.tour_steps(). → number of clips written."""
    if not ff:
        return 0
    made = 0
    by_run = {}
    for n, r in steps.items():
        if r.get("video") and r.get("t") is not None:
            by_run.setdefault(r["run"], []).append((n, r))
    tours = os.path.join(ev_dir, "tours")
    for run, items in by_run.items():
        items.sort(key=lambda x: x[1]["t"])
        for i, (n, r) in enumerate(items):
            start = max(0.0, r["t"] - 0.3)
            end = r.get("t_end") or (items[i + 1][1]["t"] if i + 1 < len(items) else None)
            src = os.path.join(tours, r["video"])
            dst = os.path.join(tours, run, "steps", f"{n:02d}.mp4")
            voice = os.path.join(tours, r["voice"]) if r.get("voice") else ""
            if os.path.isfile(dst) and os.path.getmtime(dst) >= max(os.path.getmtime(src), os.path.getmtime(voice) if voice else 0):
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            cmd = [ff, "-y", "-loglevel", "error", "-ss", f"{start:.2f}"] + (["-to", f"{end:.2f}"] if end else []) + ["-i", src]
            if voice:
                vlen = duration(voice)
                clip = (end - start) if end else 0
                hold = max(0.0, vlen - clip + 0.4) if clip else 0.0
                cmd += ["-i", voice, "-filter_complex",
                        f"[0:v]tpad=stop_mode=clone:stop_duration={hold:.2f}[v];[1:a]apad[a]", "-map", "[v]", "-map", "[a]",
                        "-shortest", "-c:a", "aac"]
            cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", dst]
            r_ = subprocess.run(cmd, capture_output=True, text=True)
            if r_.returncode == 0:
                made += 1
    return made


# ---------------------------------------------------------------- guide.html
TEXT = {
    "vi": {"title": "Hướng dẫn sử dụng", "overview": "Tổng quan", "role": "Tôi là", "all": "Mọi vai",
           "order": "Làm theo thứ tự này: phần dựng hệ thống trước, rồi các luồng hằng ngày.",
           "steps": "bước", "login": "Đăng nhập bằng", "screen": "Mở màn", "do": "Làm", "enter": "Nhập",
           "field": "Ô trên màn hình", "value": "Giá trị", "expect": "Kết quả phải thấy", "made": "Tạo ra",
           "repeat": "Làm tương tự cho", "say": "Lời đọc", "draft": "bản nháp, chưa duyệt", "listen": "▶ Nghe",
           "prev": "← Bước trước", "next": "Bước sau →", "ok": "Làm được", "stuck": "Bị kẹt",
           "notrun": "Chưa quay", "skipped": "Dữ liệu đã có sẵn, bước này không làm gì. Bình thường làm như trên",
           "noclip": "Bước này chưa có video. Xem ảnh và làm theo dữ liệu bên phải.",
           "error": "Lỗi ở bước này", "kind": "Loại", "cause": "Nguyên nhân", "fix": "Hướng sửa", "where": "Chỗ trong code",
           "conf": "độ tin cậy", "question": "Cần người quyết", "report": "Báo cáo đầy đủ", "req": "Request lỗi",
           "notfix": "Bước này chưa làm được trên app. Hướng dẫn dừng ở đây cho đến khi sửa xong.",
           "seen": "Thấy trên màn hình", "goal": "Mục tiêu", "who": "Ai làm", "data": "Dữ liệu dùng", "docs": "Tài liệu liên quan",
           "start": "Trước khi bắt đầu", "seed": "Dữ liệu demo", "bootstrap": "Đội kỹ thuật nạp trước (app không có màn hình cho phần này)",
           "made_on": "Tạo lúc", "commit": "code ở commit", "lang": "Giao diện app", "note": "Ghi chú"},
    "en": {"title": "User guide", "overview": "Overview", "role": "I am", "all": "Every role",
           "order": "Do them in this order: the system setup first, then the daily flows.",
           "steps": "steps", "login": "Log in as", "screen": "Open", "do": "Do", "enter": "Enter",
           "field": "Field on screen", "value": "Value", "expect": "You should see", "made": "Creates",
           "repeat": "Do the same for", "say": "Voice-over", "draft": "draft, not approved", "listen": "▶ Listen",
           "prev": "← Previous", "next": "Next →", "ok": "Works", "stuck": "Stuck",
           "notrun": "Not filmed", "skipped": "The data was already there, so this step did nothing. Normally you do it as above",
           "noclip": "No video for this step yet. Use the screenshot and the data on the right.",
           "error": "Error at this step", "kind": "Kind", "cause": "Cause", "fix": "How to fix", "where": "Where in the code",
           "conf": "confidence", "question": "A person decides", "report": "Full report", "req": "Failed request",
           "notfix": "This step does not work on the app yet. The guide stops here until it is fixed.",
           "seen": "Seen on screen", "goal": "Goal", "who": "Who", "data": "Data used", "docs": "Related documents",
           "start": "Before you start", "seed": "Demo data", "bootstrap": "Loaded by the technical team first (the app has no screen for it)",
           "made_on": "Made", "commit": "code at", "lang": "App language", "note": "Note"},
}


def personas(j):
    """'System Admin Minh, Founder Rashid' → [{"name": "Minh", "role": "System Admin", "label": …}]."""
    out = []
    for p in re.split(r"[,;]\s*", j.get("persona") or ""):
        p = _plain(p)
        if not p:
            continue
        words = p.split()
        out.append({"label": p, "name": words[-1] if len(words) > 1 else p, "role": " ".join(words[:-1]) or p})
    return out


def guide_html(ev_dir, journeys, ctx):
    """evidence/tours/guide.html — the user guide, opened from disk (no server, no CDN). ctx: lang,
    voices {slug: {n: …}}, steps {slug: tour_steps()}, failures {slug: tour_failure()+kind/next/report},
    status {slug: tour_status()}, apps, seed, bootstrap, ui_locale, generated, commit, docs [(label, href)]."""
    lang = ctx.get("lang") or "en"
    T = TEXT.get(lang, TEXT["en"])
    out = []
    for j in journeys:
        rec = (ctx.get("steps") or {}).get(j["slug"], {})
        voices = (ctx.get("voices") or {}).get(j["slug"], {})
        fl = (ctx.get("failures") or {}).get(j["slug"])
        steps = []
        for s in j["steps"]:
            r = rec.get(s["n"]) or {}
            v = voices.get(s["n"]) or {}
            text, ok = (v.get("text"), v.get("approved")) if v else narration(s, lang, len(j["steps"]))
            steps.append({"n": s["n"], "do": _plain(s["do"]), "expect": _plain(s["expect"]), "screen": s["screen"],
                          "repeat": s.get("repeat"), "say": text, "approved": ok,
                          "voice": r.get("voice") or v.get("file") or "", "clip": r.get("clip") or "",
                          "video": r.get("video") or "", "t": r.get("t"), "t_end": r.get("t_end"),
                          "img": r.get("img") or "", "as": r.get("as") or "", "inputs": r.get("inputs") or [],
                          "made": r.get("made") or "", "note": r.get("note") or "", "skipped": r.get("skipped") or "",
                          "state": ("stuck" if fl and fl.get("step") == s["n"] else
                                    "ok" if r and r.get("ok") else "notrun")})
        out.append({"id": j["id"], "slug": j["slug"], "title": _plain(j["title"]), "kind": j.get("kind", "main"),
                    "goal": _plain(j.get("goal", "")), "data": _plain(j.get("data", "")), "persona": personas(j),
                    "login": (rec.get(0) or {}).get("inputs", []), "status": (ctx.get("status") or {}).get(j["slug"], {}),
                    "failure": fl, "steps": steps})
    data = {"lang": lang, "locale": locale_of(lang), "T": T, "journeys": out, "generated": ctx.get("generated", ""),
            "commit": ctx.get("commit", ""), "seed": ctx.get("seed", ""), "bootstrap": ctx.get("bootstrap", ""),
            "ui_locale": ctx.get("ui_locale", ""), "docs": ctx.get("docs") or [],
            "apps": [{"app": a.get("app") or ".", "url": a.get("url") or "", "start": a.get("start") or ""}
                     for a in ctx.get("apps") or []]}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return GUIDE_HTML.replace("__LANG__", lang).replace("__TITLE__", html.escape(T["title"])).replace("__DATA__", blob)


GUIDE_HTML = r"""<!DOCTYPE html>
<html lang="__LANG__">
<head>
<meta charset="utf-8">
<title>__TITLE__</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root { --line: #d8dde3; --mute: #5b6672; --ok: #1f7a4d; --bad: #b42318; --warn: #9a6700; --info: #2f6fde; --side: 290px; }
  * { box-sizing: border-box; }
  body { margin: 0; font: 15px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif; color: #1d2733; background: #f6f7f9; }
  aside { position: fixed; inset: 0 auto 0 0; width: var(--side); overflow: auto; background: #fff; border-right: 1px solid var(--line); padding: 14px 0; }
  aside h1 { font-size: 16px; margin: 0 16px 8px; }
  aside select { margin: 0 16px 10px; width: calc(100% - 32px); font: inherit; padding: 4px; }
  aside a { display: block; padding: 5px 16px; color: inherit; text-decoration: none; cursor: pointer; }
  aside a:hover { background: #f0f3f6; } aside a.on { background: #eef4ff; font-weight: 600; }
  aside .j > a { font-weight: 600; margin-top: 6px; } aside .st a { padding-left: 30px; font-size: 13.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  aside .st { display: none; } aside .j.open .st { display: block; }
  .dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 7px; vertical-align: middle; background: #c4cbd3; }
  .dot.ok { background: var(--ok); } .dot.stuck { background: var(--bad); } .dot.skip { background: var(--warn); }
  main { margin-left: var(--side); padding: 22px 30px 60px; max-width: 1450px; }
  h2 { margin: 0 0 6px; font-size: 21px; } h3 { margin: 18px 0 6px; font-size: 16px; }
  .meta { color: var(--mute); } .card { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; margin: 0 0 16px; }
  .grid { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(340px, 1fr); gap: 18px; align-items: start; }
  video, .shot { width: 100%; border-radius: 8px; background: #000; display: block; }
  .shot { background: #fff; border: 1px solid var(--line); margin-top: 10px; }
  .none { color: var(--mute); padding: 50px 20px; text-align: center; border: 1px dashed #c4cbd3; border-radius: 8px; background: #fff; }
  table { border-collapse: collapse; width: 100%; } th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #eef0f3; vertical-align: top; }
  th { color: var(--mute); font-weight: 600; font-size: 13px; }
  code, .val { background: #f0f3f6; padding: 1px 5px; border-radius: 4px; font-size: 13.5px; word-break: break-word; }
  .val { font-weight: 600; background: #fff7d6; }
  .badge { display: inline-block; padding: 1px 9px; border-radius: 10px; font-size: 12.5px; font-weight: 600; }
  .b-ok { background: #e3f4ea; color: var(--ok); } .b-stuck { background: #fde8e7; color: var(--bad); } .b-notrun { background: #eef0f3; color: var(--mute); }
  .say { border-left: 4px solid var(--info); background: #f5f8ff; padding: 8px 12px; border-radius: 6px; }
  .say button, .pager button { font: inherit; padding: 4px 12px; border: 1px solid var(--line); background: #fff; border-radius: 16px; cursor: pointer; }
  .err { border-left: 4px solid var(--bad); } .warnc { border-left: 4px solid var(--warn); }
  pre { white-space: pre-wrap; word-break: break-word; background: #f6f8fa; padding: 8px; border-radius: 6px; font-size: 12.5px; max-height: 260px; overflow: auto; }
  .pager { display: flex; justify-content: space-between; margin-top: 14px; }
  ol.flow { padding-left: 22px; } ol.flow li { margin: 6px 0; }
  @media (max-width: 1000px) { aside { position: static; width: auto; } main { margin: 0; } .grid { grid-template-columns: 1fr; } }
  @media print { aside, .pager, .say button { display: none; } main { margin: 0; } }
</style>
</head>
<body>
<aside><h1 id="h"></h1><select id="role"></select><div id="nav"></div></aside>
<main id="view"></main>
<script>
const G = __DATA__, T = G.T;
let ROLE = '';
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) { if (k === 'class') e.className = v; else if (k.startsWith('on')) e[k] = v; else if (v != null) e.setAttribute(k, v); }
  for (const k of kids.flat(Infinity)) if (k != null && k !== '' && k !== false) e.append(k instanceof Node ? k : String(k));
  return e;
}
const code = t => el('code', {}, t), card = (cls, ...k) => el('div', { class: 'card ' + (cls || '') }, ...k);
const roles = [...new Map(G.journeys.flatMap(j => j.persona).map(p => [p.role, p])).values()];
function stepFor(s, j) {
  if (!ROLE) return true;
  const ps = j.persona.filter(p => p.role === ROLE).map(p => p.name.toLowerCase());
  const txt = (s.as + ' ' + s.do).toLowerCase();
  return ps.some(n => txt.includes(n)) || txt.includes(ROLE.toLowerCase());
}
function dot(s) { return el('span', { class: 'dot ' + (s.state === 'ok' ? (s.skipped ? 'skip' : 'ok') : s.state === 'stuck' ? 'stuck' : '') }); }
function nav(cur) {
  const n = document.getElementById('nav'); n.innerHTML = '';
  n.append(el('a', { class: cur ? '' : 'on', onclick: () => go('') }, T.overview));
  G.journeys.forEach(j => {
    const steps = j.steps.filter(s => stepFor(s, j)); if (!steps.length) return;
    const open = cur && cur.startsWith(j.slug + '/');
    n.append(el('div', { class: 'j' + (open ? ' open' : '') },
      el('a', { onclick: () => go(j.slug + '/' + steps[0].n) }, j.id + ' · ' + j.title),
      el('div', { class: 'st' }, steps.map(s => el('a', { class: cur === j.slug + '/' + s.n ? 'on' : '', title: s.do, onclick: () => go(j.slug + '/' + s.n) }, dot(s), s.n + '. ' + s.do)))));
  });
}
function go(k) { location.hash = k; }
function overview() {
  const v = [el('h2', {}, T.title), el('p', { class: 'meta' }, [G.generated && T.made_on + ' ' + G.generated, G.commit && T.commit + ' ' + G.commit, G.ui_locale && T.lang + ': ' + G.ui_locale].filter(Boolean).join(' · '))];
  const pre = [];
  G.apps.forEach(a => pre.push(el('li', {}, code(a.app), ' → ', a.url ? el('a', { href: a.url }, a.url) : '?', a.start ? [' (', code(a.start), ')'] : '')));
  if (G.bootstrap) pre.push(el('li', {}, T.bootstrap + ': ', code(G.bootstrap)));
  else if (G.seed) pre.push(el('li', {}, T.seed + ': ', code(G.seed)));
  v.push(card('', el('h3', {}, T.start), el('ul', {}, pre)));
  v.push(card('', el('p', {}, T.order), el('ol', { class: 'flow' }, G.journeys.map(j => {
    const ok = j.steps.filter(s => s.state === 'ok').length, stuck = j.steps.find(s => s.state === 'stuck');
    return el('li', {}, el('a', { href: '#' + j.slug + '/' + (j.steps[0] || {}).n }, el('b', {}, j.id + ' · ' + j.title)),
      ' — ', ok + '/' + j.steps.length + ' ' + T.steps, stuck ? [' · ', el('span', { class: 'badge b-stuck' }, T.stuck + ' ' + stuck.n)] : '',
      j.goal ? el('div', { class: 'meta' }, T.goal + ': ' + j.goal) : '',
      j.persona.length ? el('div', { class: 'meta' }, T.who + ': ' + j.persona.map(p => p.label).join(', ')) : '');
  }))));
  if (G.docs.length) v.push(card('', el('h3', {}, T.docs), el('ul', {}, G.docs.map(d => el('li', {}, el('a', { href: d[1] }, d[0]))))));
  return v;
}
function speak(s, audio) {
  if (audio) { audio.currentTime = 0; audio.play(); return; }
  if (!window.speechSynthesis) return;
  speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(s.say); u.lang = G.locale;
  const vv = speechSynthesis.getVoices().find(x => x.lang && x.lang.toLowerCase().startsWith(G.lang)); if (vv) u.voice = vv;
  speechSynthesis.speak(u);
}
function stepView(j, s) {
  const v = [], i = j.steps.indexOf(s);
  v.push(el('h2', {}, j.id + ' · ' + j.title), el('p', { class: 'meta' }, (i + 1) + '/' + j.steps.length + ' · ',
    el('span', { class: 'badge b-' + s.state }, s.state === 'ok' ? T.ok : s.state === 'stuck' ? T.stuck : T.notrun)));
  const left = el('div', {}), right = el('div', { class: 'card' });
  let video = null, audio = s.voice ? el('audio', { src: s.voice, preload: 'auto' }) : null;
  if (s.clip) { video = el('video', { src: s.clip, controls: '', preload: 'metadata' }); }
  else if (s.video && s.t != null) {
    video = el('video', { src: s.video + '#t=' + s.t + (s.t_end ? ',' + s.t_end : ''), controls: '', preload: 'metadata' });
    video.addEventListener('timeupdate', () => { if (s.t_end && video.currentTime >= s.t_end) video.pause(); });
  }
  if (video) { left.append(video); if (audio && !s.clip) { video.addEventListener('play', () => { audio.currentTime = Math.max(0, video.currentTime - s.t); audio.play(); }); video.addEventListener('pause', () => audio.pause()); } }
  else left.append(el('div', { class: 'none' }, T.noclip));
  if (s.img) left.append(el('img', { class: 'shot', src: s.img, alt: '' }));
  const who = s.as || (j.persona.find(p => s.do.toLowerCase().includes(p.name.toLowerCase())) || {}).label || '';
  right.append(el('div', { class: 'say' }, el('b', {}, T.say), s.approved ? '' : el('span', { class: 'meta' }, ' (' + T.draft + ')'), ' ',
    el('button', { onclick: () => speak(s, audio) }, T.listen), el('div', {}, s.say)), audio || '');
  right.append(el('h3', {}, T.do), el('p', {}, s.do));
  if (who) right.append(el('p', {}, el('b', {}, T.login + ': '), who));
  if (i === 0 && j.login.length) right.append(el('table', {}, j.login.map(x => el('tr', {}, el('td', {}, x.field), el('td', {}, el('span', { class: 'val' }, x.value))))));
  right.append(el('p', {}, el('b', {}, T.screen + ': '), code(s.screen)));
  if (s.inputs.length) right.append(el('h3', {}, T.enter), el('table', {}, el('tr', {}, el('th', {}, T.field), el('th', {}, T.value)),
    s.inputs.map(x => el('tr', {}, el('td', {}, x.field), el('td', {}, el('span', { class: 'val' }, x.value))))));
  if (s.repeat && s.repeat.rows.length) right.append(el('h3', {}, T.repeat + ' ' + s.repeat.rows.length + (s.repeat.note ? ' — ' + s.repeat.note : '')),
    el('table', {}, el('tr', {}, s.repeat.head.map(h => el('th', {}, h))), s.repeat.rows.map(r => el('tr', {}, r.map(c => el('td', {}, c))))));
  right.append(el('h3', {}, T.expect), el('p', {}, s.expect));
  if (s.made) right.append(el('p', {}, el('b', {}, T.made + ': '), s.made));
  if (s.note) right.append(el('p', { class: 'meta' }, T.note + ': ' + s.note));
  if (s.skipped) right.prepend(el('div', { class: 'card warnc' }, T.skipped + ' (' + s.skipped + ').'));
  v.push(el('div', { class: 'grid' }, left, right));
  const f = j.failure;
  if (s.state === 'stuck' && f) {
    const h = f.hint || {};
    v.push(card('err', el('h3', {}, T.error + (f.kind ? ' — ' + T.kind + ': ' + f.kind : '')), el('p', {}, T.notfix),
      el('p', {}, el('b', {}, T.seen + ': '), f.seen || ''),
      f.hint ? [el('p', {}, el('b', {}, T.cause + ' '), el('span', { class: 'meta' }, '(' + T.conf + ': ' + (h.confidence || '?') + ')'), ': ', h.cause || ''),
        (h.fix || []).length ? [el('b', {}, T.fix), el('ul', {}, h.fix.map(x => el('li', {}, x)))] : '',
        h.question ? el('p', {}, el('b', {}, T.question + ': '), h.question) : '',
        h.command ? el('p', {}, code(h.command)) : ''] : el('p', { class: 'meta' }, f.next || ''),
      ((h.where || []).length || (f.where || []).length) ? [el('b', {}, T.where), el('ul', {}, (h.where || f.where).map(w => el('li', {}, code(w))))] : '',
      f.http && f.http.length ? [el('b', {}, T.req), f.http.slice(-3).map(x => el('div', {}, code(x.method + ' ' + x.url + ' → ' + x.status + (x.rid ? ' · id ' + x.rid : '')), x.req ? el('pre', {}, x.req) : '', el('pre', {}, x.body)))] : '',
      f.console && f.console.length ? el('pre', {}, f.console.join('\n')) : '',
      f.report ? el('p', {}, el('a', { href: f.report }, T.report)) : ''));
  }
  const vis = j.steps.filter(x => stepFor(x, j)), k = vis.indexOf(s);
  v.push(el('div', { class: 'pager' },
    k > 0 ? el('button', { id: 'prev', onclick: () => go(j.slug + '/' + vis[k - 1].n) }, T.prev) : el('span'),
    k < vis.length - 1 ? el('button', { id: 'next', onclick: () => go(j.slug + '/' + vis[k + 1].n) }, T.next) : el('span')));
  return v;
}
function render() {
  const k = decodeURIComponent(location.hash.slice(1)), [slug, n] = k.split('/');
  const j = G.journeys.find(x => x.slug === slug), s = j && j.steps.find(x => String(x.n) === n);
  document.getElementById('h').textContent = T.title; nav(s ? k : '');
  const view = document.getElementById('view'); view.innerHTML = '';
  view.append(...(s ? stepView(j, s) : overview())); window.scrollTo(0, 0);
}
const sel = document.getElementById('role');
sel.append(el('option', { value: '' }, T.role + ': ' + T.all), roles.map(p => el('option', { value: p.role }, T.role + ': ' + p.role)));
sel.onchange = () => { ROLE = sel.value; render(); };
document.addEventListener('keydown', e => { if (e.target.tagName === 'INPUT') return;
  const b = document.getElementById(e.key === 'ArrowRight' ? 'next' : e.key === 'ArrowLeft' ? 'prev' : ''); if (b) b.click(); });
window.onhashchange = render; render();
</script>
</body>
</html>
"""
