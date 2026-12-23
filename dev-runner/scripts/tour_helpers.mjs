// Shared Playwright helpers for dev-runner tour & guide specs.
// Imported directly from `plan.helper_script` so capture specs do not hand-code capture or visuals.

const AUTH_URL = /\/(auth|login|session|token|otp|password)/i;

function reqId(headers = {}) {
  return (
    headers['x-request-id'] ||
    headers['x-correlation-id'] ||
    headers['request-id'] ||
    headers['x-trace-id'] ||
    (headers['traceparent'] || '').split('-')[1] ||
    ''
  );
}

/**
 * Attach HTTP (>=400 & requestfailed), console error, and pageerror capture to `page`.
 * Call `await cap.flush()` before reading `cap.http` / `cap.console` so in-flight `r.text()` reads finish.
 */
export function attachFailureCapture(page) {
  const http = [];
  const cons = [];
  const pending = new Set();

  page.on('response', (r) => {
    if (r.status() < 400) return;
    const p = (async () => {
      let body = '';
      let req = '';
      if (!AUTH_URL.test(r.url())) {
        try {
          body = (await r.text()).slice(0, 4000);
        } catch {}
        req = (r.request().postData() || '').slice(0, 2000);
      }
      http.push({
        t: Date.now(),
        method: r.request().method(),
        url: r.url(),
        status: r.status(),
        rid: reqId(r.headers()),
        req,
        body,
      });
    })();
    pending.add(p);
    p.finally(() => pending.delete(p));
  });

  page.on('requestfailed', (r) => {
    http.push({
      t: Date.now(),
      method: r.method(),
      url: r.url(),
      status: 0,
      rid: '',
      req: AUTH_URL.test(r.url()) ? '' : (r.postData() || '').slice(0, 2000),
      body: r.failure()?.errorText || '',
    });
  });

  page.on('console', (m) => {
    if (m.type() !== 'error') return;
    const l = m.location() || {};
    cons.push(m.text().slice(0, 1500) + (l.url ? ` @ ${l.url}:${l.lineNumber}` : ''));
  });

  page.on('pageerror', (e) => {
    cons.push('pageerror: ' + String(e?.stack || e).slice(0, 2000));
  });

  return {
    http,
    console: cons,
    async flush() {
      if (pending.size) await Promise.allSettled([...pending]);
    },
  };
}

/**
 * Install the top caption bar (and optional 18 px visible mouse cursor for --guide) on `page`.
 */
export async function installTourOverlay(page, { cursor = false } = {}) {
  await page.addInitScript((showCursor) => {
    const draw = () => {
      if (!document.body) return;
      if (!document.getElementById('__tour_cap')) {
        const d = document.createElement('div');
        d.id = '__tour_cap';
        d.style.cssText =
          'position:fixed;left:0;right:0;top:0;z-index:2147483647;padding:10px 20px;' +
          'background:rgba(15,23,42,.88);color:#fff;font:600 20px/1.4 system-ui,sans-serif;pointer-events:none';
        d.textContent = sessionStorage.getItem('__tour_cap') || '';
        document.body.appendChild(d);
      }
      if (showCursor && !document.getElementById('__tour_cur')) {
        const c = document.createElement('div');
        c.id = '__tour_cur';
        c.style.cssText =
          'position:fixed;width:18px;height:18px;border-radius:50%;pointer-events:none;z-index:2147483647;' +
          'border:2px solid #fff;background:rgba(47,111,222,.78);box-shadow:0 0 8px rgba(0,0,0,.35);' +
          'transform:translate(-50%,-50%);left:-40px;top:-40px';
        document.body.appendChild(c);
        window.addEventListener('mousemove', (e) => {
          c.style.left = e.clientX + 'px';
          c.style.top = e.clientY + 'px';
        }, { passive: true });
      }
    };
    document.addEventListener('DOMContentLoaded', draw);
    draw();
  }, Boolean(cursor));
}

export async function setCaption(page, text) {
  await page.evaluate((t) => {
    sessionStorage.setItem('__tour_cap', t);
    const d = document.getElementById('__tour_cap');
    if (d) d.textContent = t;
  }, text || '');
}

/**
 * Highlight a locator, move the mouse over it, and optionally type slowly (learner pace for --guide).
 */
export async function highlight(locator, ms = 700) {
  try {
    await locator.scrollIntoViewIfNeeded();
    const box = await locator.boundingBox();
    if (box) await locator.page().mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 8 });
    await locator.evaluate((el) => {
      el.dataset.__prevOutline = el.style.outline || '';
      el.dataset.__prevShadow = el.style.boxShadow || '';
      el.style.outline = '3px solid #2f6fde';
      el.style.boxShadow = '0 0 0 5px rgba(47,111,222,.28)';
    });
    if (ms > 0) await locator.page().waitForTimeout(ms);
    await locator.evaluate((el) => {
      el.style.outline = el.dataset.__prevOutline || '';
      el.style.boxShadow = el.dataset.__prevShadow || '';
    });
  } catch {}
}

export async function guideFill(locator, value, { highlightMs = 700, typeDelayMs = 70 } = {}) {
  await highlight(locator, highlightMs);
  await locator.fill('');
  await locator.pressSequentially(String(value), { delay: typeDelayMs });
}

export async function guidePause(page, sayMs = 0, minMs = 2500) {
  const wait = Math.max(Number(sayMs) || 0, Number(minMs) || 0);
  if (wait > 0) await page.waitForTimeout(wait);
}
