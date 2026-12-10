// The built site in a real browser: the landing page, the staged page, the monitor-placement
// brief, the plume-direction report, the 404 page, and a map page on its own. Run after a build (`make_map_picker.py
// --build`, or CI's build job), with `pnpm test:site`; without a build, these tests skip.
//
// A small server serves outputs/site with the headers from its _headers file, as Cloudflare
// does, so the Content-Security-Policy is in force: anything it blocks shows up as a console
// error and fails the test. Requests to other sites (map tiles, analytics) are blocked.
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { createServer } from "node:http";
import { existsSync, readFileSync, readdirSync, statSync, createReadStream } from "node:fs";
import { extname, join, normalize } from "node:path";

const SITE = process.env.SITE_DIR || new URL("../../scenarios/iowa-aap-lead-azide/outputs/site/", import.meta.url).pathname;
const BUILT = existsSync(join(SITE, "index.html"));
const STAGED = BUILT ? readdirSync(SITE).find((n) => n.startsWith("s-")) : "";
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
  ".png": "image/png", ".jpg": "image/jpeg", ".ico": "image/x-icon", ".json": "application/json", ".txt": "text/plain; charset=utf-8",
  ".xml": "application/xml" };

// _headers: "/path/*" lines, each followed by indented "Name: value" lines.
function headerRules() {
  const rules = [];
  for (const line of readFileSync(join(SITE, "_headers"), "utf8").split("\n")) {
    if (/^\S/.test(line)) rules.push({ pattern: line.trim(), headers: {} });
    else if (line.trim() && rules.length) {
      const i = line.indexOf(":");
      rules[rules.length - 1].headers[line.slice(0, i).trim()] = line.slice(i + 1).trim();
    }
  }
  return rules;
}
const matches = (pattern, path) => (pattern.endsWith("*") ? path.startsWith(pattern.slice(0, -1)) : path === pattern);

let server, origin;
test.beforeAll(async () => {
  if (!BUILT) return;
  const rules = headerRules();
  server = createServer((req, res) => {
    const path = decodeURIComponent(new URL(req.url, "http://x").pathname);
    let file = normalize(join(SITE, path));
    if (!file.startsWith(normalize(SITE))) { res.writeHead(403); return res.end(); }
    if (existsSync(file) && statSync(file).isDirectory()) file = join(file, "index.html");
    let status = 200;
    if (!existsSync(file)) { status = 404; file = join(SITE, "404.html"); }   // as Cloudflare's 404-page handling
    const headers = { "content-type": TYPES[extname(file)] || "application/octet-stream" };
    for (const r of rules) if (matches(r.pattern, path)) Object.assign(headers, r.headers);
    delete headers["Strict-Transport-Security"];
    // upgrade-insecure-requests would send this http:// test server's requests to https
    if (headers["Content-Security-Policy"]) headers["Content-Security-Policy"] = headers["Content-Security-Policy"].replace(/;\s*upgrade-insecure-requests/, "");
    res.writeHead(status, headers);
    createReadStream(file).pipe(res);
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  origin = `http://localhost:${server.address().port}`;
});
test.afterAll(() => server && server.close());
test.skip(!BUILT, "no built site: run make_map_picker.py --build first");

// Open a page of the site; return the errors it (and its map frame) logs.
async function open(page, path) {
  const errors = [];
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() !== "error") return;
    const t = m.text();
    // outside requests are blocked on purpose; anything else (CSP refusals included) is an error
    if (t.startsWith("Failed to load resource: net::ERR_FAILED")) return;
    errors.push(`console: ${t}`);
  });
  await page.route((url) => url.origin !== origin, (r) => r.abort());
  await page.goto(origin + path);
  return errors;
}
const mapFrame = (page) => page.frameLocator("iframe#map");
// Wait until the map frame shows its current src, decoded and drawn (a missing file would
// get the 404 page, which never gets there). Switching maps before that abandons the
// decode, which WebKit logs as errors, so each step waits for it, as a reader would.
async function mapReady(page, base) {
  const src = await page.locator("iframe#map").getAttribute("src");
  const want = new URL(src, base).href.split("#")[0];
  // Say what was seen, so a failure tells a missing frame from a slow one. The frame is read
  // through the <iframe> element (same origin), not Playwright's list of frames: under load,
  // Playwright's Firefox can keep the previous URL in that list after the frame has loaded
  // the new map, which failed this check on maps that had in fact loaded.
  const state = () => page.evaluate((target) => {
    const w = document.getElementById("map").contentWindow, here = w.location.href.split("#")[0];
    if (here !== target) return `the frame is at ${here}, not ${target}`;
    const d = w.document;
    return d.getElementById("loading") ? `loading: ${d.getElementById("loading").textContent}`
      : d.getElementById("title")?.textContent ? "ready" : "no map on the page";
  }, want).catch((e) => `frame busy: ${e.message.split("\n")[0]}`);
  await expect.poll(state, { message: `the map ${src} loads`, timeout: 20000 }).toBe("ready");
}
// Phones: the landing page's map menus are in the "Lead and weather" sheet over the map; open
// it as a reader would. (Wider screens and the staged page have them in the header.)
async function showMenus(page) {
  if (!(await page.locator("#layersbtn").isVisible())) return;
  if (await page.locator("dialog#layers").evaluate((d) => d.open)) return;
  await page.locator("#layersbtn").click();
  await expect(page.locator("dialog#layers")).toHaveAttribute("open", "");
}
// Pick a menu value as a reader does: only when it changes. (Setting a menu to its current
// value still fires "change", and two map loads back to back are more than WebKit handles.)
async function choose(page, sel, value) {
  await showMenus(page);
  if ((await page.locator(sel).inputValue()) !== value) await page.selectOption(sel, value);
}
const noSideScroll = (page) => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);

test.describe("landing page", () => {
  test("opens with About on top, focus on its heading, and the map loaded", async ({ page }) => {
    const errors = await open(page, "/");
    const note = page.locator("dialog#note");
    await expect(note).toHaveAttribute("open", "");                       // first visit: About opens
    await expect(page.locator("#note-h")).toBeFocused();
    expect(await note.evaluate((d) => d.scrollTop)).toBe(0);
    await page.keyboard.press("Escape");
    await expect(note).not.toHaveAttribute("open", "");
    await mapReady(page, origin + "/");                                    // the map frame drew a map
    await page.reload();                                                  // seen this build: stays closed
    await expect(page.locator("dialog#note")).not.toHaveAttribute("open", "");
    expect(errors).toEqual([]);
  });

  test("the dialogs open at the top with focus on the heading, and close", async ({ page, isMobile }) => {
    const errors = await open(page, "/");
    await page.keyboard.press("Escape");
    if (isMobile) await page.locator('.bottomnav button[data-go="summary"]').click();   // the header is in the text view
    for (const [button, dialog] of [["#about", "#note"], ["#cites", "#cite"]]) {
      await page.locator(button).click();
      await expect(page.locator(dialog)).toHaveAttribute("open", "");
      await expect(page.locator(`${dialog}-h`)).toBeFocused();
      expect(await page.locator(dialog).evaluate((d) => d.scrollTop)).toBe(0);
      await page.keyboard.press("Escape");
      await expect(page.locator(dialog)).not.toHaveAttribute("open", "");
    }
    expect(errors).toEqual([]);
  });

  test("every combination of weather, case and time loads a map", async ({ page }) => {
    test.setTimeout(120000);   // loads every map, one at a time
    const errors = await open(page, "/");
    await page.keyboard.press("Escape");
    await mapReady(page, origin + "/");
    await showMenus(page);
    const choices = async (sel) => ((await page.locator(sel).isVisible())   // a hidden menu has one choice
      ? page.locator(`${sel} option`).evaluateAll((os) => os.map((o) => o.value)) : [null]);
    let n = 0;
    for (const w of await choices("#w")) for (const c of await choices("#c")) for (const t of await choices("#t")) {
      for (const [sel, v] of [["#w", w], ["#c", c], ["#t", t]]) {
        if (v !== null) await choose(page, sel, v);
        await mapReady(page, origin + "/");   // one map at a time, as a reader sees them
      }
      n++;
    }
    expect(n).toBeGreaterThan(1);
    expect(errors).toEqual([]);
  });

  test("#references opens the references, after the About note on a first visit", async ({ page }) => {
    const errors = await open(page, "/#references");
    await expect(page.locator("dialog#note")).toHaveAttribute("open", "");   // first visit: the note first
    await expect(page.locator("dialog#cite")).not.toHaveAttribute("open", "");
    await page.keyboard.press("Escape");
    await expect(page.locator("dialog#cite")).toHaveAttribute("open", "");   // then the references
    await page.keyboard.press("Escape");
    await page.goto(origin + "/#references");                               // a later visit: straight there
    await expect(page.locator("dialog#cite")).toHaveAttribute("open", "");
    await expect(page.locator("dialog#note")).not.toHaveAttribute("open", "");
    expect(errors).toEqual([]);
  });

  test("the map's detection-limit link opens the references on the page around it", async ({ page }) => {
    const errors = await open(page, "/");
    await page.keyboard.press("Escape");
    await mapReady(page, origin + "/");
    const map = mapFrame(page);
    test.skip(!(await map.locator("#siteswrap").isVisible()), "the opening map has no EPA sites");
    await map.locator("#showSites").check();
    await map.locator("#sitepick").selectOption("AS01");
    const link = map.locator("#legsite a.reflink").first();
    await expect(link).toHaveAttribute("href", "/#references");
    const tabs = page.context().pages().length;
    await link.click();
    await expect(page.locator("dialog#cite")).toHaveAttribute("open", "");
    expect(page.context().pages().length).toBe(tabs);   // in place, not a new tab
    await expect(page.locator("dialog#cite")).toContainText("McFate, L., 2026d");
    expect(errors).toEqual([]);
  });

  test("the U.S./metric switch reaches the map", async ({ page }) => {
    const errors = await open(page, "/");
    await page.keyboard.press("Escape");
    await mapReady(page, origin + "/");
    await showMenus(page);
    await page.locator('#sys button[data-v="metric"]').click();
    await expect(mapFrame(page).locator('#sysseg button[data-v="metric"]')).toHaveAttribute("aria-pressed", "true");
    await page.locator('#sys button[data-v="us"]').click();
    await expect(mapFrame(page).locator('#sysseg button[data-v="us"]')).toHaveAttribute("aria-pressed", "true");
    expect(errors).toEqual([]);
  });

  test("the summary and questions are there, and the page fits the screen", async ({ page, isMobile }) => {
    const errors = await open(page, "/");
    await page.keyboard.press("Escape");
    await mapReady(page, origin + "/");
    // phones: the text is its own view, opened from the bar at the bottom
    await page.locator(isMobile ? '.bottomnav button[data-go="summary"]' : "#tosummary").click();
    await expect(page.locator("#summary-h")).toBeInViewport();
    await expect(page.locator("#faq-h")).toHaveCount(1);
    expect(await noSideScroll(page)).toBe(true);
    if (isMobile) await expect(page.locator(".bottomnav")).toBeVisible();   // the phone's section bar
    expect(errors).toEqual([]);
  });

  // Phones: the map fills the screen between the warning bar and the bottom bar, like a phone
  // maps app, and the page doesn't scroll under it. The bottom bar switches between it and
  // the text, and says which is showing.
  test("phones: the map fills the screen, and the bottom bar switches to the text and back", async ({ page, isMobile }) => {
    test.skip(!isMobile, "the full-screen map is for narrow screens");
    const errors = await open(page, "/");
    await page.keyboard.press("Escape");
    await mapReady(page, origin + "/");
    const vh = page.viewportSize().height;
    const nav = (go) => page.locator(`.bottomnav button[data-go="${go}"]`);
    const layout = () => page.evaluate(() => {
      const r = (el) => el.getBoundingClientRect();
      return { warn: r(document.querySelector(".mapwarn")), map: r(document.getElementById("map")),
        nav: r(document.querySelector(".bottomnav")), scrolls: document.documentElement.scrollHeight > innerHeight + 1 };
    });
    let l = await layout();
    await expect(page.locator(".mapwarn")).toContainText("Unofficial estimate, not from the Army or any government agency");
    await expect(page.locator(".mapwarn")).toContainText("decide if you’re safe");
    expect(Math.abs(l.map.top - l.warn.bottom)).toBeLessThanOrEqual(1);       // under the warning
    expect(Math.abs(l.map.bottom - l.nav.top)).toBeLessThanOrEqual(1);        // down to the bottom bar
    expect(l.map.height).toBeGreaterThanOrEqual(vh - 200);
    expect(l.scrolls, "the page doesn't scroll under the map").toBe(false);
    await expect(nav("top")).toHaveAttribute("aria-current", "true");
    await nav("summary").click();
    await nav("faq").click();
    // a jump, not a glide: the questions are at the top as soon as the tap lands
    const faqTop = await page.evaluate(() => document.getElementById("faq-h").getBoundingClientRect().top);
    expect(faqTop).toBeGreaterThanOrEqual(0);
    expect(faqTop).toBeLessThan(80);
    await expect(page.locator("#faq-h")).toBeInViewport();
    await expect(page.locator("iframe#map")).toBeHidden();
    await expect(nav("faq")).toHaveAttribute("aria-current", "true");
    await nav("top").click();
    await expect(page.locator("iframe#map")).toBeVisible();
    await expect(nav("top")).toHaveAttribute("aria-current", "true");
    l = await layout();
    expect(Math.abs(l.map.bottom - l.nav.top)).toBeLessThanOrEqual(1);
    expect(errors).toEqual([]);
  });

  // A link to a section of the text (#faq) followed on the page stays in the text, and leaves
  // the reader's map choices alone.
  test("phones: a link to a section keeps the reader in the text and keeps the map's choices", async ({ page, isMobile }) => {
    test.skip(!isMobile, "the text view is for narrow screens");
    const errors = await open(page, "/");
    await page.keyboard.press("Escape");
    await mapReady(page, origin + "/");
    await page.locator("#layersbtn").click();
    await page.selectOption("#w", await otherChoice(page, "#w"));     // the weather menu is what a hash resets
    await page.selectOption("#c", await otherChoice(page, "#c"));
    const weather = await page.locator("#w").inputValue(), choice = await page.locator("#c").inputValue();
    await page.keyboard.press("Escape");
    await mapReady(page, origin + "/");
    const src = await page.locator("iframe#map").getAttribute("src");
    await page.locator('.bottomnav button[data-go="summary"]').click();
    await page.evaluate(() => { location.hash = "faq"; });
    await expect(page.locator("#faq-h")).toBeInViewport();
    await expect(page.locator("body")).not.toHaveClass(/mapview/);
    await expect(page.locator("#w")).toHaveValue(weather);
    await expect(page.locator("#c")).toHaveValue(choice);
    expect(await page.locator("iframe#map").getAttribute("src")).toBe(src);
    expect(errors.filter((e) => !abandonedDecode(e))).toEqual([]);
  });

  // Phones: the map's key and controls are in a sheet over the bottom of the map. Its handle
  // is a labeled button a finger can hit; a tap raises it a step (the drag is never the only
  // way), and the color key shows even when it's down.
  test("phones: the map's sheet shows the key, and its handle raises and lowers it", async ({ page, isMobile }) => {
    test.skip(!isMobile, "the sheet is for narrow screens");
    const errors = await open(page, "/");
    await page.keyboard.press("Escape");
    await mapReady(page, origin + "/");
    const map = mapFrame(page), sheet = map.locator("#sheet"), handle = map.locator("#sheethandle");
    await expect(handle).toHaveText(/Key and controls/);
    await expect(handle).toHaveAttribute("aria-expanded", "false");
    const hb = await handle.boundingBox();
    expect(hb.height).toBeGreaterThanOrEqual(44);
    const nav = await page.locator(".bottomnav").boundingBox();
    // the key showing: HYSPLIT's bands where the map opens on HYSPLIT, else the color bar
    const keys = (await map.locator("#leghybands").isVisible()) ? [map.locator("#leghybands")]
      : [map.locator("#legbar"), map.locator("#legticks")];
    // (polled: when the map opens on HYSPLIT, its key replaces the color bar and the sheet
    // glides to the new peek)
    for (const el of [...keys, map.locator("#hour")]) {
      await expect.poll(async () => { const b = await el.boundingBox(); return b.y + b.height; },
        { message: "the key and the time show over the bottom bar" }).toBeLessThanOrEqual(nav.y + 1);
    }
    const height = async () => (await sheet.boundingBox()).height;
    const peek = await height();
    await handle.tap();
    await expect(sheet).toHaveAttribute("data-state", "half");
    await expect(handle).toHaveAttribute("aria-expanded", "true");
    await expect.poll(height).toBeGreaterThan(peek + 50);
    const half = await height();
    await handle.tap();
    await expect(sheet).toHaveAttribute("data-state", "full");
    await map.locator("#basemap").scrollIntoViewIfNeeded();         // the controls, in the sheet
    await expect(map.locator("#basemap")).toBeInViewport();
    await handle.tap();
    await expect(sheet).toHaveAttribute("data-state", "peek");
    await expect.poll(height).toBeLessThan(half - 50);
    expect(errors).toEqual([]);
  });

  test("phones: the map's menus are in the Lead and weather sheet, and change the map", async ({ page, isMobile }) => {
    test.skip(!isMobile, "the menus are in the header on wider screens");
    const errors = await open(page, "/");
    await page.keyboard.press("Escape");
    await mapReady(page, origin + "/");
    await expect(page.locator("header #c")).toHaveCount(0);
    await page.locator("#layersbtn").click();
    await expect(page.locator("dialog#layers")).toHaveAttribute("open", "");
    await expect(page.locator("#layers-h")).toBeFocused();
    await expect(page.locator("dialog#layers #c")).toBeVisible();
    await expect(page.locator("dialog#layers #sys")).toBeVisible();
    for (const sel of ["#d", "#t", "#w", "#c"]) {     // only the menus the header would show
      const shown = await page.locator(`dialog#layers ${sel}`).isVisible();
      expect(shown, sel).toBe(await page.locator(sel).evaluate((el) => !el.closest("[hidden]")));
    }
    const before = await page.locator("iframe#map").getAttribute("src");
    await page.selectOption("#c", await otherChoice(page, "#c"));
    await expect.poll(() => page.locator("iframe#map").getAttribute("src")).not.toBe(before);
    // a button pressed from the keyboard works without closing the sheet
    await page.locator('dialog#layers #sys button[data-v="metric"]').focus();
    await page.keyboard.press("Enter");
    await expect(page.locator('#sys button[data-v="metric"]')).toHaveAttribute("aria-pressed", "true");
    await expect(page.locator("dialog#layers")).toHaveAttribute("open", "");
    await page.keyboard.press("Escape");
    await expect(page.locator("dialog#layers")).not.toHaveAttribute("open", "");
    await expect(page.locator("#layersbtn")).toBeFocused();         // back where the reader was
    await mapReady(page, origin + "/");
    expect(errors.filter((e) => !abandonedDecode(e))).toEqual([]);
  });
});

test("every day, case and time on the staged page, and its buttons, load maps", async ({ page }) => {
  test.setTimeout(120000);   // loads every map, one at a time
  const errors = await open(page, `/${STAGED}/`);
  const loads = () => mapReady(page, `${origin}/${STAGED}/`);
  await loads();
  const choices = (sel) => page.locator(`${sel} option`).evaluateAll((os) => os.map((o) => o.value));
  for (const d of await choices("#d")) {
    await choose(page, "#d", d);   // each day has its own times
    await loads();
    for (const c of await choices("#c")) for (const t of await choices("#t")) {
      await choose(page, "#c", c);
      await loads();
      await choose(page, "#t", t);
      await loads();
    }
  }
  await page.locator("#prev").click(); await loads();
  await page.locator("#next").click(); await loads();
  expect(await noSideScroll(page)).toBe(true);
  expect(errors).toEqual([]);
});

test("the monitor-placement brief shows its map image", async ({ page }) => {
  const errors = await open(page, "/monitor-placement/");
  const img = page.locator("main img").first();
  await expect(img).toBeVisible();
  expect(await img.evaluate((i) => i.complete && i.naturalWidth > 0)).toBe(true);
  expect(await noSideScroll(page)).toBe(true);
  expect(errors).toEqual([]);
});

test("the plume-direction report shows its four figures", async ({ page }) => {
  const errors = await open(page, "/plume-direction/");
  const imgs = page.locator("main figure img");
  await expect(imgs).toHaveCount(4);
  for (const img of await imgs.all()) {
    await img.scrollIntoViewIfNeeded();  // the figures load when they come into view
    await expect.poll(() => img.evaluate((i) => i.complete && i.naturalWidth > 0)).toBe(true);
  }
  expect(await noSideScroll(page)).toBe(true);
  expect(errors).toEqual([]);
});

test("a missing address gets the 404 page, which links home", async ({ page }) => {
  const errors = await open(page, "/no-such-page");
  const res = await page.request.get(`${origin}/no-such-page`);
  expect(res.status()).toBe(404);
  await expect(page.locator('a[href="/"]').first()).toBeVisible();
  // the browser logs the 404 status of the page itself; nothing else may fail
  expect(errors.filter((e) => !e.includes("status of 404"))).toEqual([]);
});

test("a map opened on its own works, including the HYSPLIT file download", async ({ page, isMobile }) => {
  const name = readdirSync(join(SITE, "m")).find((n) => n.startsWith("archived-mid-"));
  const errors = await open(page, `/m/${name}`);
  await expect(page.locator("#standalone")).toBeVisible();
  const button = page.locator("#hysplit button").first();
  if (!isMobile) await page.locator("#techdetails > summary").click().catch(() => {});
  if (await button.isVisible()) {
    const download = page.waitForEvent("download");
    await button.click();
    expect((await download).suggestedFilename()).toMatch(/\S/);
  }
  expect(errors).toEqual([]);
});

// A reader who changes two menus before the first map has loaded must end up on the map
// the menus show. (Safari could drop the second change; the pages now load one map at a
// time.) WebKit may log the abandoned first decode; that's allowed here, nothing else.
const abandonedDecode = (e) => /NotReadableError|due to access control checks/.test(e);
const otherChoice = async (page, sel) => page.locator(`${sel} option`).evaluateAll(
  (os, cur) => os.map((o) => o.value).find((v) => v !== cur), await page.locator(sel).inputValue());
// Wait until the frame's src is the file `fileExpr` names (evaluated in the page), then
// until that map has loaded.
async function endsOn(page, base, fileExpr) {
  const file = await page.evaluate(fileExpr);
  expect(file, "the menus name a map").toBeTruthy();
  await expect.poll(async () => (await page.locator("iframe#map").getAttribute("src")).split("#")[0],
    { message: "the frame moves to the map the menus show", timeout: 20000 }).toContain(file);
  await mapReady(page, base);
}

test("two quick menu changes on the landing page end on the right map", async ({ page }) => {
  const errors = await open(page, "/");
  await page.keyboard.press("Escape");
  await mapReady(page, origin + "/");
  const [weather, cas] = [await otherChoice(page, "#w"), await otherChoice(page, "#c")];
  await showMenus(page);
  await page.selectOption("#w", weather);   // no wait: the second change comes while the first loads
  await page.selectOption("#c", cas);
  // the key the page's show() builds from the menus
  await endsOn(page, origin + "/", `MAP_FILES[(document.getElementById("w").value === "forecast" ? "" : document.getElementById("w").value + "-")
    + document.getElementById("d").value + "-" + document.getElementById("c").value + "-" + document.getElementById("t").value.replace(":", "")]`);
  expect(errors.filter((e) => !abandonedDecode(e))).toEqual([]);
});

test("two quick menu changes on the staged page end on the right map", async ({ page }) => {
  const errors = await open(page, `/${STAGED}/`);
  await mapReady(page, `${origin}/${STAGED}/`);
  const [cas, time] = [await otherChoice(page, "#c"), await otherChoice(page, "#t")];
  await page.selectOption("#c", cas);
  await page.selectOption("#t", time);
  await endsOn(page, `${origin}/${STAGED}/`, `FILES[document.getElementById("d").value + "-" + document.getElementById("c").value + "-"
    + document.getElementById("t").value.replace(":", "")]`);
  expect(errors.filter((e) => !abandonedDecode(e))).toEqual([]);
});

test("the Content-Security-Policy is in force in these tests", async ({ page }) => {
  const errors = await open(page, "/404.html");
  // a data: image, which the policy no longer allows: the browser must refuse it
  await page.evaluate(() => { const i = new Image(); i.src = "data:image/gif;base64,R0lGODlhAQABAAAAACw="; document.body.append(i); });
  await expect.poll(() => errors.some((e) => /Content Security Policy|img-src/.test(e))).toBe(true);
});

test.describe("accessibility (axe, WCAG 2.1 A and AA)", () => {
  const PAGES = [["landing, About open", "/", true], ["landing", "/", false], ["staged", () => `/${STAGED}/`],
    ["monitor-placement brief", "/monitor-placement/"], ["plume-direction report", "/plume-direction/"],
    ["404", "/no-such-page"]];
  for (const [name, path, keepAbout] of PAGES) {
    test(name, async ({ page }) => {
      await open(page, typeof path === "function" ? path() : path);
      if (path === "/" && !keepAbout) await page.keyboard.press("Escape");
      const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
      expect(r.violations.map((v) => `${v.id}: ${v.help} (${v.nodes.length}): ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
    });
  }
});
