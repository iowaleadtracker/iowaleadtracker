// The map page in a real browser: template.html with saved map data put in the way
// dispersal/output.py does it. No build, no server: the page is served from memory and
// every other request (map tiles) is blocked.
//
// Fixtures: tests/frontend/fixtures/forecast.json (sky layer, Army outlines, model spread)
// and archived.json (NOAA HYSPLIT overlay). Remake with tools/refresh_map_fixtures.py.
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { readFileSync } from "node:fs";

const TEMPLATE = readFileSync(new URL("../../template.html", import.meta.url), "utf8");
const fixture = (name) => JSON.parse(readFileSync(new URL(`fixtures/${name}.json`, import.meta.url), "utf8"));
const URL_ = "http://map.test/map.html";

// As dispersal/output.py write_html: no string in the data can close the <script>.
const embed = (data) => TEMPLATE.replace("/*__DATA__*/null", JSON.stringify(data)
  .replace(/</g, "\\u003c").replace(/>/g, "\\u003e").replace(/&/g, "\\u0026")
  .replace(/\u2028/g, "\\u2028").replace(/\u2029/g, "\\u2029"));

// Open the map; return the errors it logs (blocked tiles aside).
async function openMap(page, data, hash = "") {
  const errors = [];
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error" && !m.text().startsWith("Failed to load resource")) errors.push(`console: ${m.text()}`);
  });
  const html = embed(data);
  await page.route("**/*", (r) => (r.request().url().split("#")[0] === URL_
    ? r.fulfill({ contentType: "text/html", body: html }) : r.abort()));
  await page.goto(URL_ + hash);
  await expect(page.locator("#loading")).toHaveCount(0);   // decoded and drawn
  return errors;
}

// Phones: the key and controls are in a sheet over the bottom of the map. Bring it to a
// height ("peek", "half" or "full") by tapping its handle, as a reader would. No-op on
// wide screens, where there is no sheet.
async function sheetTo(page, state) {
  const sheet = page.locator("#sheet");
  if (!(await sheet.isVisible())) return;
  for (let i = 0; i < 3 && (await sheet.getAttribute("data-state")) !== state; i++) await page.locator("#sheethandle").click();
  await expect(sheet).toHaveAttribute("data-state", state);
}

const num = (text) => parseFloat(text.replace(/,/g, ""));
const visible = async (loc) => (await loc.count()) > 0 && loc.isVisible();

for (const name of ["forecast", "archived"]) {
  test(`${name}: loads and every control works without errors`, async ({ page }) => {
    const data = fixture(name);
    const errors = await openMap(page, data);
    await expect(page.locator("#title")).toHaveText(data.meta.title);
    await sheetTo(page, "full");
    // a map with a HYSPLIT run opens on it, which turns some views off: start on this model
    if (await visible(page.locator("#modelseg"))) await page.locator("#ownbtn").click();
    await page.locator("#hour").fill(String(data.hours.length));
    await page.locator("#hour").fill("2");
    for (const v of ["peak", "snap", "dep", "zones", "conc"]) await page.locator(`#fieldseg button[data-v="${v}"]`).click();
    for (const v of ["metric", "us"]) await page.locator(`#sysseg button[data-v="${v}"]`).click();
    for (const u of await page.locator("#units option").evaluateAll((os) => os.map((o) => o.value))) await page.selectOption("#units", u);
    if (await visible(page.locator("#modelseg"))) {
      await page.locator('#modelseg button[data-v="hysplit"]').click();
      await page.locator("#ownbtn").click();
    }
    for (const b of ["imagery", "topo", "none", "dark", "light", "auto"]) await page.selectOption("#basemap", b);
    for (const cb of await page.locator('input[type="checkbox"]').all()) {
      if (await cb.isVisible()) { await cb.click(); await cb.click(); }
    }
    await page.locator("#decades").fill("7");
    await page.locator("#play").click();
    await page.waitForTimeout(400);
    await page.locator("#play").click();
    await sheetTo(page, "peek");   // the map and its buttons
    for (const z of ["#zin", "#zout", "#zfit"]) await page.locator(z).click();
    const box = await page.locator("#map").boundingBox();
    const [cx, cy] = [box.x + box.width / 2, box.y + box.height / 2];
    await page.mouse.move(cx, cy);
    await page.mouse.down();
    await page.mouse.move(cx + 60, cy + 30);
    await page.mouse.up();
    await page.mouse.move(cx - 20, cy);   // hover: the value under the pointer
    expect(errors).toEqual([]);
  });
}

// The map opens with the blast site in the middle of the map in view (left of the legend on
// wide screens, above the sheet on phones), not under the legend or at an edge.
for (const name of ["forecast", "archived"]) {
  test(`${name}: the map opens centered on the blast site, with nothing over it`, async ({ page, isMobile }) => {
    await openMap(page, fixture(name));
    const cv = page.locator("#map");
    const [vw, vh] = (await cv.getAttribute("data-view-box")).split(",").map(Number);
    const [x, y] = (await cv.getAttribute("data-source-spot")).split(",").map(Number);
    expect(Math.abs(x - vw / 2)).toBeLessThanOrEqual(2);
    expect(Math.abs(y - vh / 2)).toBeLessThanOrEqual(2);
    const m = await cv.boundingBox();
    if (isMobile) {   // above the sheet
      expect(m.y + y).toBeLessThan((await page.locator("#sheet").boundingBox()).y);
    } else {          // left of the legend
      expect(m.x + x).toBeLessThan((await page.locator(".legend").boundingBox()).x);
    }
  });
}

test("each fixture shows only the layers its data has", async ({ page }) => {
  await openMap(page, fixture("forecast"));
  await expect(page.locator("#skywrap")).toBeVisible();
  await expect(page.locator("#refwrap")).toBeVisible();     // the Army's zones
  await expect(page.locator("#envwrap")).toBeVisible();     // the model spread
  await expect(page.locator("#modelseg")).toBeHidden();     // no saved HYSPLIT run
  await expect(page.locator("#siteswrap")).toBeVisible();   // EPA's sampling sites
  await expect(page.locator("#bndwrap")).toBeVisible();     // DoD's plant boundary
  await openMap(page, fixture("archived"));
  await expect(page.locator("#skywrap")).toBeHidden();      // built without the weather layer
  await expect(page.locator("#modelseg")).toBeVisible();    // NOAA HYSPLIT
});

test("a map with a HYSPLIT run opens on it, labeled an estimate, not a NOAA forecast", async ({ page }) => {
  const data = fixture("archived");
  await openMap(page, data);
  await expect(page.locator("#ownbtn")).toHaveText(data.meta.homeName);   // the site's own model
  await expect(page.locator('#modelseg button[data-v="hysplit"]')).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#ownbtn")).toHaveAttribute("aria-pressed", "false");
  await expect(page.locator("#hynote")).toBeAttached();
  await expect(page.locator("#hynote")).not.toHaveAttribute("hidden", "");
  await expect(page.locator("#legtitle")).toHaveText(/^NOAA HYSPLIT: /);
  await expect(page.locator("#leghytext")).toContainText("Not a NOAA forecast.");
  await expect(page.locator("#budgetsec")).toBeHidden();
  for (const v of ["peak", "snap", "zones"]) await expect(page.locator(`#fieldseg button[data-v="${v}"]`)).toBeDisabled();
  for (const v of ["conc", "dep"]) await expect(page.locator(`#fieldseg button[data-v="${v}"]`)).toBeEnabled();
  await page.locator("#ownbtn").click();
  await expect(page.locator("#hynote")).toHaveAttribute("hidden", "");
  await expect(page.locator("#legtitle")).not.toHaveText(/HYSPLIT/);
  for (const v of ["peak", "snap", "zones"]) await expect(page.locator(`#fieldseg button[data-v="${v}"]`)).toBeEnabled();
});

// A switch to this site's model is remembered, so the next map (another case or weather)
// opens on it; a map without a HYSPLIT run doesn't change the choice.
test("the model choice is remembered, and a map without HYSPLIT leaves it alone", async ({ page }) => {
  await openMap(page, fixture("archived"));
  await page.locator("#ownbtn").click();
  await page.reload();
  await expect(page.locator("#loading")).toHaveCount(0);
  await expect(page.locator("#ownbtn")).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#legtitle")).not.toHaveText(/HYSPLIT/);
  await page.locator('#modelseg button[data-v="hysplit"]').click();
  const saved = () => page.evaluate(() => JSON.parse(localStorage.getItem("puffmap.prefs") || "{}").model);
  expect(await saved()).toBe("hysplit");
  // a map without a run (the forecast fixture), with a setting saved there: the choice stays
  await openMap(page, fixture("forecast"));
  await expect(page.locator("#modelseg")).toBeHidden();
  await page.selectOption("#basemap", "topo");
  expect(await saved()).toBe("hysplit");
});

test("the Army's zones are off until ticked", async ({ page }) => {
  await openMap(page, fixture("forecast"));
  await expect(page.locator("#showRef")).not.toBeChecked();
  await expect(page.locator("#legref")).toBeHidden();
  await page.locator("#showRef").check();
  await expect(page.locator("#legref")).toBeVisible();
});

test("the plant's DoD boundary is on from the start, with a key, and the box hides it", async ({ page }) => {
  const data = fixture("forecast");
  const errors = await openMap(page, data);
  await expect(page.locator("#bndwrap")).toBeVisible();
  await expect(page.locator("#bndlabel")).toHaveText(data.meta.boundary.name);
  await expect(page.locator("#showBnd")).toBeChecked();
  await expect(page.locator("#legbnd")).toBeVisible();
  await expect(page.locator("#legbnd")).toContainText("not a surveyed property line");
  await page.locator("#showBnd").uncheck();
  await expect(page.locator("#legbnd")).toBeHidden();
  await page.locator("#showBnd").check();
  await expect(page.locator("#legbnd")).toBeVisible();
  expect(errors).toEqual([]);
});

test("a map without a boundary offers no box", async ({ page }) => {
  const data = fixture("forecast");
  delete data.meta.boundary;
  await openMap(page, data);
  await expect(page.locator("#bndwrap")).toBeHidden();
  await expect(page.locator("#legbnd")).toBeHidden();
});

test("EPA's sites are on from the start, with a key, turn off, and open in the legend when tapped", async ({ page, isMobile }) => {
  const data = fixture("forecast"), sites = data.meta.sites;
  const errors = await openMap(page, data);
  await sheetTo(page, "full");
  await expect(page.locator("#showSites")).toBeChecked();
  await expect(page.locator("#legsites")).toBeVisible();
  await expect(page.locator("#map")).toHaveAttribute("data-site-labels", /^[1-9]/);   // drawn, with labels
  await page.locator("#showSites").uncheck();
  await expect(page.locator("#legsites")).toBeHidden();
  await page.locator("#showSites").check();
  await expect(page.locator("#legsites")).toBeVisible();
  for (const k of Object.values(sites.kinds)) await expect(page.locator("#legsites")).toContainText(k.label);
  await expect(page.locator("#legsites")).toContainText("A reading near zero doesn't show");
  // from the list: the map centers on the site and its details open
  const as01 = sites.sites.find((s) => s.id === "AS01");
  await page.selectOption("#sitepick", "AS01");
  const detail = page.locator("#legsite");
  await expect(detail).toBeVisible();
  await expect(detail).toContainText("Continuous lead monitor");
  const xact = as01.readings.xact;
  await expect(detail).toContainText(`${xact.max.v.toFixed(3)} ${xact.unit}`);
  await expect(detail).toContainText(`${xact.posted} since the blast, ${xact.zero} posted as 0`);
  // "Measurements collected" links to EPA's map, filtered to this site, in a new tab
  const src = detail.locator("dt a.srclink");
  await expect(src).toHaveText("Measurements collected · on EPA's map ↗");   // says where it goes, for phones without hover text
  await expect(src).toHaveAttribute("href", xact.url);
  await expect(src).toHaveAttribute("target", "_blank");
  expect(xact.url).toContain("data_filter=");
  expect(xact.url).toContain("%27AS01%27");
  // beside the air results: the published limit, linked to where its source is listed
  await expect(detail).toContainText("Army's published detection limit0.18 µg/m³");   // whose, in plain sight
  const limit = detail.locator("a.reflink");
  await expect(limit).toHaveAttribute("href", sites.instruments.xact.limit.url);
  await expect(limit).toHaveAttribute("title", /^Source: the Army's lead air sampling method/);
  await expect(limit).toHaveAttribute("target", "_blank");   // opened on its own; in the site, the dialog
  await expect(detail.locator(".insthead").first()).toHaveText(sites.instruments.xact.name);   // the kind's own instrument first
  await expect(detail.locator(".insthead svg")).toHaveCount(1);   // with its symbol
  await expect(detail).toContainText(sites.instruments.xact.text);
  await expect(detail).toContainText("Also here, no results posted: DustTrak, AreaRAE, Air cassette, Summa canister.");   // the rest (null), named
  await expect(detail).not.toContainText(sites.instruments.dusttrak.text);
  await expect(detail).toContainText("Measurements, not model estimates.");
  // EPA's note sits closed under a line that says what it is; a click opens it
  const note = detail.locator("details.sitenote");
  expect(await note.evaluate((d) => d.open)).toBe(false);
  await expect(note.locator("summary")).toHaveText("About EPA’s data: preliminary, as posted");
  const closedH = (await note.boundingBox()).height;
  await note.locator("summary").click();
  expect(await note.evaluate((d) => d.open)).toBe(true);
  expect((await note.boundingBox()).height).toBeGreaterThan(closedH * 3);   // the note shows
  await expect(page.locator("#legsites details.sitenote")).toHaveCount(1);   // the key's copy too
  await page.locator("#siteclose").click();
  await expect(detail).toBeHidden();
  // a click or tap on the site (now at the map's center) opens it again; a drag doesn't
  await page.locator("#map").scrollIntoViewIfNeeded();
  const [cx, cy] = await pickedSpot(page);   // where the list put AS01
  if (isMobile) await page.touchscreen.tap(cx, cy);
  else {
    await page.mouse.move(cx, cy); await page.mouse.down(); await page.mouse.move(cx + 40, cy + 20); await page.mouse.up();
    await expect(detail).toBeHidden();
    await page.mouse.move(cx + 40, cy + 20); await page.mouse.down(); await page.mouse.move(cx, cy); await page.mouse.up();   // and back
    await page.mouse.click(cx, cy);
  }
  await expect(detail).toBeVisible();
  await expect(detail.locator(".sitehead")).toContainText("AS01");
  await page.locator("#showSites").uncheck();
  await expect(detail).toBeHidden();
  expect(errors).toEqual([]);
});

test("the sites key's distances follow the U.S./metric switch", async ({ page }) => {
  const errors = await openMap(page, fixture("forecast"));
  const names = () => page.locator("#sitepick option").allTextContents().then((t) => t.join(" "));
  for (const [sys, unit] of [["metric", / km /], ["us", / mi /]]) {
    await page.locator(`#sysseg button[data-v="${sys}"]`).click();
    await expect.poll(names).toMatch(unit);                // sites without an id are named by distance
  }
  expect(errors).toEqual([]);
});

// made-up areas in the shape tools/refresh_epa.py writes for EPA's residential results: one
// far larger than the map in view, and one with an outline and no results
function withAreas(data) {
  const { lat, lon } = data.meta, n = (locations, detect, exceed) => ({ locations, detect, exceed });
  const box = (d) => [[lat + d, lon - d], [lat + d, lon + d], [lat - d, lon + d], [lat - d, lon - d], [lat + d, lon - d]];
  data.meta.sites.areas = { name: "EPA residential results by area", note: "Counts as posted. Measurements, not model estimates.",
    links: [{ text: "EPA's one-page summary (PDF)", url: "https://response.epa.gov/x.pdf" }],
    areas: [{ id: "SW", label: "Southwest <5 miles", lines: [box(8)], cautions: ["EPA draws this area <b>out</b> to about 10 miles."], rows: [
      { sample: "Dust, <b>inside</b>", pre: n(26, 6, 0), post: n(19, 15, 1), total: n(26, 16, 1),
        amounts: { unit: "µg/ft²", pre: { average: 2, min: 0.25, max: 4.27 }, post: { average: null, min: 0.25, max: 9.53 }, total: { average: 1.57, min: 0.25, max: 9.53 } } },
      { sample: "Spigot water", pre: null, post: n(1, 0, 0), total: n(1, 0, 0),
        amounts: { unit: "ug/L", pre: null, post: { average: 2, min: 2, max: 2 }, total: { average: 2, min: 2, max: 2 } } },
      { sample: "Dust, limits", pre: n(3, 0, 0), post: null, total: n(3, 0, 0),
        amounts: { unit: "mg", pre: { average: 2, min: 0.25, max: 2.32 }, post: null, total: { average: 2, min: 0.25, max: 2.32 } } }] },
    { id: "NE", label: "Northeast", lines: [box(0.1)], rows: [] }] };
  return data;
}

test("results by area: a slow double click zooms and picks nothing", async ({ page, isMobile }) => {
  test.skip(isMobile, "for a mouse");
  const data = withAreas(fixture("forecast"));
  data.meta.sites.sites = [];
  const errors = await openMap(page, data);
  await page.locator("#map").scrollIntoViewIfNeeded();
  const map = await page.locator("#map").boundingBox(), detail = page.locator("#areadetail");
  await page.mouse.move(map.x + map.width * 0.3, map.y + map.height * 0.3);
  for (const picked of [false, true]) {
    if (picked) await page.selectOption("#areapick", "SW");
    // the second click comes after the wait for a double tap, as some systems allow
    await page.mouse.move(map.x + map.width * 0.3, map.y + map.height * 0.3);
    await page.mouse.down(); await page.mouse.up();
    await page.waitForTimeout(420);
    await page.mouse.down({ clickCount: 2 }); await page.mouse.up({ clickCount: 2 });
    await page.waitForTimeout(600);
    if (picked) await expect(detail.locator("caption")).toHaveText("Southwest <5 miles");
    else await expect(detail).toBeEmpty();
  }
  expect(errors).toEqual([]);
});

test("results by area: a site picked under a long area table comes into view", async ({ page, isMobile }) => {
  test.skip(isMobile, "the sheet has its own scrolling");
  const data = withAreas(fixture("forecast")), area = data.meta.sites.areas.areas[0];
  area.rows = Array.from({ length: 8 }, (_, i) => ({ ...area.rows[0], sample: `Sample ${i + 1}` }));
  const errors = await openMap(page, data);
  await page.locator("#map").scrollIntoViewIfNeeded();
  // center the map on a site, close it, and open the area's table
  await page.selectOption("#sitepick", { index: 1 });
  const spot = (await page.locator("#map").getAttribute("data-site-spot")).split(",").map(Number);
  await page.locator("#siteclose").click();
  await page.selectOption("#areapick", "SW");
  const legend = page.locator(".legend");
  await legend.evaluate((el) => { el.scrollTop = 0; });
  const map = await page.locator("#map").boundingBox();
  await page.mouse.click(map.x + spot[0], map.y + spot[1]);
  await expect(page.locator("#legsite")).toBeVisible();
  await expect.poll(async () => {
    const box = await legend.boundingBox(), head = await page.locator("#legsite .sitehead").boundingBox();
    return head.y >= box.y - 1 && head.y + head.height <= box.y + box.height + 1;
  }).toBe(true);
  expect(errors).toEqual([]);
});

test("results by area: on at first, and the list or a tap opens an area's counts as posted", async ({ page, isMobile }) => {
  const data = withAreas(fixture("forecast"));
  data.meta.sites.sites = data.meta.sites.sites.slice(0, 1);
  data.meta.sites.sites[0].lat += 4;   // in the large area, but not under the taps below
  const errors = await openMap(page, data);
  const key = page.locator("#legareas"), detail = page.locator("#areadetail");
  await sheetTo(page, "full");
  await expect(page.locator("#showAreas")).toBeChecked();
  await expect(key).toBeVisible();
  await expect(detail).toBeEmpty();   // the outlines only, until someone picks an area
  await expect(key).toContainText("EPA residential results by area");
  await expect(key.locator("a")).toHaveAttribute("href", "https://response.epa.gov/x.pdf");
  // without a pointer: the list
  await page.selectOption("#areapick", "SW");
  await expect(detail.locator("caption")).toHaveText("Southwest <5 miles");
  const row = (name) => detail.locator("tr", { hasText: name }).first().locator("td");
  await expect(row("Lead detected")).toHaveText(["6 of 26", "15 of 19", "16 of 26"]);
  await expect(row("Exceedances")).toHaveText(["0", "1", "1"]);
  await expect(row("Average, µg/ft²")).toHaveText(["2", "not given", "1.57"]);
  await expect(row("Lowest to highest")).toHaveText(["0.25 to 4.27", "0.25 to 9.53", "0.25 to 9.53"]);
  await expect(detail).toContainText("Dust, <b>inside</b>");   // text, not markup
  // in view with the table, not in the closed note
  await expect(detail.getByText("EPA draws this area <b>out</b> to about 10 miles.")).toBeVisible();
  await expect(detail.locator("tr", { hasText: "Lead detected" }).nth(1).locator("td")).toHaveText(["–", "0 of 1", "0 of 1"]);   // no samples: not 0
  // no lead detected: EPA's amounts are only reporting limits, so the table doesn't show them
  await expect(row("Average, ug/L")).toHaveText(["–", "none detected", "none detected"]);
  await expect(detail.locator("tr", { hasText: "Lowest to highest" }).nth(1).locator("td")).toHaveText(["–", "none detected", "none detected"]);
  // but a range that EPA gives with no detections shows as posted
  await expect(row("Average, mg")).toHaveText(["2", "–", "2"]);
  await expect(detail.locator("tr", { hasText: "Lowest to highest" }).nth(2).locator("td")).toHaveText(["0.25 to 2.32", "–", "0.25 to 2.32"]);
  await expect(detail).toContainText("EPA counts the lab’s reporting limit");
  const { violations } = await new AxeBuilder({ page }).include("#legareas").analyze();
  expect(violations).toEqual([]);
  await page.selectOption("#areapick", "NE");
  await expect(detail).toContainText("EPA’s table has no results for this area.");
  // a tap on the map opens the area there; another closes it
  await page.selectOption("#areapick", "");
  await expect(detail).toBeEmpty();
  await sheetTo(page, "peek");
  await page.locator("#map").scrollIntoViewIfNeeded();
  const map = await page.locator("#map").boundingBox(), x = map.x + map.width * 0.3, y = map.y + map.height * 0.3;
  const press = (dx = 0, dy = 0) => (isMobile ? page.touchscreen.tap(x + dx, y + dy) : page.mouse.click(x + dx, y + dy));
  const tap = async (times = 1) => {
    // on a phone, the sheet can still be on its way down: wait until the map is under the tap
    await expect.poll(() => page.evaluate(([a, b]) => document.elementFromPoint(a, b)?.tagName, [x, y])).toBe("CANVAS");
    for (let i = 0; i < times; i++) await press();
  };
  await tap();
  await expect(detail.locator("caption")).toHaveText("Southwest <5 miles");
  await page.waitForTimeout(400);                 // later than a double tap
  if (isMobile) await sheetTo(page, "peek");
  await tap();
  await expect(detail).toBeEmpty();
  // a double tap zooms the map: it opens no area, and leaves the sheet down
  await page.waitForTimeout(400);
  await tap(2);
  await page.waitForTimeout(600);
  await expect(detail).toBeEmpty();
  if (isMobile) await expect(page.locator("#sheet")).toHaveAttribute("data-state", "peek");
  // a tap, then at once a drag: the map moves, and no area opens
  await page.waitForTimeout(400);
  await press();
  await page.mouse.move(x, y); await page.mouse.down();
  await page.mouse.move(x + 60, y + 20, { steps: 4 });
  await page.waitForTimeout(500);
  await expect(detail).toBeEmpty();
  await page.mouse.up();
  await expect(detail).toBeEmpty();
  // two quick taps far apart aren't a double tap: the second one opens its area
  await page.waitForTimeout(400);
  await press();
  await press(60, 20);                            // the same place as before the drag
  await expect(detail.locator("caption")).toHaveText("Southwest <5 miles");
  await page.selectOption("#areapick", "");
  await expect(detail).toBeEmpty();
  // also when its first tap closes a site's details
  await sheetTo(page, "full");
  await page.selectOption("#sitepick", { index: 1 });
  await expect(page.locator("#legsite")).toBeVisible();
  await sheetTo(page, "peek");
  await tap(2);
  await page.waitForTimeout(600);
  await expect(page.locator("#legsite")).toBeHidden();
  await expect(detail).toBeEmpty();
  await sheetTo(page, "full");
  await page.locator("#showAreas").uncheck();
  await expect(key).toBeHidden();
  await page.locator("#showAreas").check();
  await expect(key).toBeVisible();
  expect(errors).toEqual([]);
});

test("a soil site whose results EPA only calls available shows the lab's results alone", async ({ page }) => {
  // the shape tools/refresh_epa.py writes since EPA's December soil layer
  const data = fixture("forecast"), sites = data.meta.sites;
  const spot = sites.sites.find((s) => s.kind === "soil");
  spot.id = "SS-01-A";
  spot.readings.soil = { unit: "mg/kg", posted: 1, untimed: 1, available: 1, zero: 0, before: 1, background: 0, pending: 0, flagged: 0, max: null, maxBefore: null, last: null,
    labMax: { v: 9.5, date: "2026-11-25" },
    samples: [{ id: "SS-01-A", t: null, when: "no time given", result: "Lab results posted", status: "available" }],
    lab: [{ id: "L-01", at: "SS-01-A", date: "2026-11-23", when: "pre", v: 8.25, flag: "D" },
      { id: "L-02", at: "SS-01-A", date: "2026-11-25", when: "post", v: 9.5, flag: "D" }] };
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const detail = page.locator("#legsite");
  await page.selectOption("#sitepick", spot.id);
  await expect(detail).toContainText("2 lab results: 1 labeled post-detonation by EPA, 1 pre-detonation, with dates and no times");
  await expect(detail).not.toContainText("with no sampling time");
  await expect(detail).not.toContainText("no time given");
  await expect(detail).not.toContainText("background");
  await expect(detail.locator(".samples")).toHaveCount(1);   // the lab's list only
  expect(errors).toEqual([]);
});

test("a site shows each instrument's results, and says which have none", async ({ page }) => {
  // made-up lab results for one air cassette, to stand in for results EPA hasn't posted
  const data = fixture("forecast"), sites = data.meta.sites;
  const as06 = sites.sites.find((s) => s.id === "AS06"), as01 = sites.sites.find((s) => s.id === "AS01");
  expect(as06.readings.cassette).toBeNull();
  as06.readings.cassette = { unit: "µg/m³", posted: 1, zero: 0, max: { v: 0.123, t: "2026-11-25T21:00Z" }, maxBefore: null, first: "2026-11-25T21:00Z", last: { v: 0.123, t: "2026-11-25T21:00Z" } };
  as01.readings.cassette = { unit: "µg/m³", posted: 1, zero: 1, max: { v: 0, t: "2026-11-25T21:00Z" }, maxBefore: null, first: "2026-11-25T21:00Z", last: { v: 0, t: "2026-11-25T21:00Z" } };
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const detail = page.locator("#legsite");
  // a filter site: the cassette is its own sample, so its results come right after its description
  await page.selectOption("#sitepick", "AS06");
  await expect(detail.locator(".insthead").first()).toHaveText("Air cassette");
  await expect(detail).toContainText("0.123 µg/m³");
  await expect(detail).toContainText("1 since the blast, 0 posted as 0");
  await expect(detail.locator("dt", { hasText: "Measurements collected" }).locator("a")).toHaveCount(0);   // no url: plain text
  await expect(detail).toContainText("Also here, no results posted: DustTrak, AreaRAE, Summa canister.");
  await expect(detail).not.toContainText("No results posted.");
  // a lead monitor with a cassette result too: both instruments' results, the rest named
  await page.locator("#siteclose").click();
  await page.selectOption("#sitepick", "AS01");
  await expect(detail.locator("dl")).toHaveCount(2);
  await expect(detail.locator(".insthead")).toHaveText([sites.instruments.xact.name, "Air cassette"]);   // each result under its symbol and name
  await expect(detail.locator(".insthead svg")).toHaveCount(2);
  await expect(detail.locator("dt", { hasText: "Army's published detection limit" })).toHaveCount(2);   // both are lead in air
  await expect(detail).toContainText(`${as01.readings.xact.posted} since the blast, ${as01.readings.xact.zero} posted as 0`);
  await expect(detail).toContainText("1 since the blast, 1 posted as 0");
  await expect(detail).toContainText("Also here, no results posted: DustTrak, AreaRAE, Summa canister.");
  // a site with nothing posted says so
  await page.locator("#siteclose").click();
  const as12 = sites.sites.find((s) => s.id === "AS12");
  expect(Object.values(as12.readings).every((r) => r === null)).toBe(true);
  await page.selectOption("#sitepick", "AS12");
  await expect(detail).toContainText("No results posted.");
  await expect(detail.locator("dl")).toHaveCount(0);
  await expect(detail).not.toContainText("detection limit");   // only beside results
  expect(errors).toEqual([]);
});

test("a water spot lists each lab sample as EPA posted it, with no number where there is none", async ({ page }) => {
  const data = fixture("forecast"), sites = data.meta.sites;
  // a spot with a non-detect since the blast (filled), and one with a sample still to come
  const water = sites.sites.filter((s) => s.kind === "water");
  const after = water.find((s) => s.id && s.readings.water.posted > 0 && s.readings.water.nondetect > 0);
  const pending = water.find((s) => s.readings.water.pending > 0);
  expect(after).toBeTruthy();
  expect(pending).toBeTruthy();
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const detail = page.locator("#legsite");
  const key = (s) => s.id || `${s.kind}-${sites.sites.indexOf(s)}`;   // as the page keys a site
  await page.selectOption("#sitepick", key(after));
  await expect(detail.locator(".insthead").first()).toHaveText(sites.instruments.water.name);
  await expect(detail).toContainText(`${after.readings.water.posted} collected since the blast`);
  await expect(detail).toContainText("NON DETECT");
  for (const x of after.readings.water.samples) await expect(detail.locator(".samples")).toContainText(x.id);
  await expect(detail.locator("dt", { hasText: "Detection limit" }).locator("+ dd")).toHaveText("not published by EPA");
  await expect(detail).not.toContainText("Highest since the blast");   // a non-detect isn't a number
  await expect(detail).not.toContainText("posted as 0");
  await expect(detail).not.toContainText("Army's published detection limit");   // that one is for lead in air
  // filled in EPA's blue: results were posted from it since the blast
  expect(await detail.locator(".sitehead svg path").getAttribute("fill")).toBe(sites.kinds.water.fill.color);
  if (!after.readings.water.pending) expect(await detail.locator(".sitehead svg path").getAttribute("stroke-dasharray")).toBeNull();   // nothing pending: a solid outline
  await page.locator("#siteclose").click();
  // the key says what a dotted outline means, and how many sites have one
  const nPending = sites.sites.filter((s) => Object.values(s.readings || {}).some((r) => r && r.pending > 0)).length;
  await expect(page.locator("#legsites")).toContainText(`Dotted outline: a result still pending (${nPending} site${nPending > 1 ? "s" : ""})`);
  await expect(page.locator("#legsites .lz", { hasText: "Dotted outline" }).locator("svg path").first()).toHaveAttribute("stroke-dasharray", "2 2");
  // a sample still to be collected: listed as such, not counted, and outlined with dots
  await page.selectOption("#sitepick", key(pending));
  await expect(detail).toContainText("Still to come");
  await expect(detail.locator(".samples")).toContainText("not yet collected");
  await expect(detail.locator(".sitehead svg path")).toHaveAttribute("stroke-dasharray", "2 2");
  expect(errors).toEqual([]);
});

test("a soil result says only what EPA posted: within or below background, no time, no level", async ({ page }) => {
  // the shape tools/refresh_epa.py writes for EPA's soil results layer (Nov. 30)
  const data = fixture("forecast"), sites = data.meta.sites;
  const i = sites.sites.findIndex((s) => s.kind === "soil");
  const spot = sites.sites[i];
  spot.id = "SS-01-A, SS-D-1-T5";
  spot.readings.soil = { unit: "", posted: 0, untimed: 1, zero: 0, before: 0, background: 1, pending: 1, max: null, maxBefore: null, last: null,
    samples: [{ id: "SS-01-A", t: null, when: "no time given", result: "Within or below background", status: "background" },
      { id: "SS-D-1-T5", t: null, when: "no time given", result: "Pending", status: "pending" }] };
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const detail = page.locator("#legsite");
  await page.selectOption("#sitepick", spot.id);
  await expect(detail.locator(".insthead").first()).toHaveText(sites.instruments.soil.name);
  await expect(detail).toContainText("1 posted by EPA, with no sampling time");
  await expect(detail).not.toContainText("since the blast, 0 before it");   // EPA doesn't say when
  await expect(detail.locator("dt", { hasText: "within or below background" }).locator("+ dd")).toHaveText("1 of 1");
  await expect(detail.locator("dt", { hasText: "Background level" }).locator("+ dd")).toHaveText("not published by EPA");
  await expect(detail.locator("dt", { hasText: "Detection limit" }).locator("+ dd")).toHaveText("not published by EPA");
  await expect(detail.locator(".samples")).toContainText("SS-01-A no time given: Within or below background");
  await expect(detail.locator(".samples")).toContainText("SS-D-1-T5 no time given: Pending");
  await expect(detail).not.toContainText("not yet collected");   // pending is the result, not the sample
  await expect(detail.locator("dt", { hasText: "Results pending" }).locator("+ dd")).toHaveText("1");
  await expect(detail).not.toContainText("Still to come");
  // outlined: a result not known to be from after the blast doesn't fill the site
  expect(await detail.locator(".sitehead svg path").getAttribute("fill")).toBe("#fff");
  await expect(detail.locator(".sitehead svg path")).toHaveAttribute("stroke-dasharray", "2 2");   // SS-D-1-T5 is pending
  expect(errors).toEqual([]);
});

test("a soil site lists EPA's lab results: amount, flag, date and before or after, and is filled", async ({ page }) => {
  // the shape tools/refresh_epa.py writes once it reads EPA's table of soil lab results (Dec. 2)
  const data = fixture("forecast"), sites = data.meta.sites;
  const i = sites.sites.findIndex((s) => s.kind === "soil");
  const spot = sites.sites[i];
  spot.id = "SS-01-A";
  spot.readings.soil = { unit: "mg/kg", posted: 2, untimed: 1, zero: 0, before: 1, background: 1, pending: 0, flagged: 1, max: null, maxBefore: null, last: null,
    labMax: { v: 9.5, date: "2026-11-25" },
    samples: [{ id: "SS-01-A", t: null, when: "no time given", result: "Within or below background", status: "background" }],
    lab: [{ id: "L-01", at: "SS-01-A", date: "2026-11-23", when: "pre", v: 8.25, flag: "D" },
      { id: "L-02", at: "SS-01-A", date: "2026-11-25", when: "post", v: 9.5, flag: "D" },
      { id: "<b>L-03</b>", at: "SS-01-A", date: "2026-11-26", when: "post", v: 4.9, flag: "U" }] };
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const detail = page.locator("#legsite");
  await page.selectOption("#sitepick", spot.id);
  await expect(detail).toContainText("1 posted by EPA, with no sampling time");
  await expect(detail).toContainText("3 lab results: 2 labeled post-detonation by EPA, 1 pre-detonation, with dates and no times");
  await expect(detail.locator("dt", { hasText: "Highest lab result labeled post-detonation" }).locator("+ dd")).toContainText("9.5 mg/kg");
  await expect(detail.locator("dt", { hasText: "Highest lab result labeled post-detonation" }).locator("+ dd")).toContainText("Nov. 25");
  await expect(detail.locator("dt", { hasText: "Flagged U or UJ by EPA" }).locator("+ dd")).toContainText("1 of 3");
  await expect(detail.locator("dt", { hasText: "Flagged U or UJ by EPA" }).locator("+ dd")).toContainText("EPA doesn’t say what its flags mean");
  await expect(detail.locator("dt", { hasText: "Detection limit" }).locator("+ dd")).toHaveText("not published by EPA");
  await expect(detail.locator("dt", { hasText: "Background level" }).locator("+ dd")).toHaveText("EPA gives a range for the region, none for this location");
  const lab = detail.locator(".samples.lab");
  await expect(lab).toContainText("L-01 SS-01-A, Nov. 23, pre-detonation per EPA: 8.25 mg/kg, flagged D");
  await expect(lab).toContainText("L-02 SS-01-A, Nov. 25, post-detonation per EPA: 9.5 mg/kg, flagged D");
  await expect(lab).toContainText("<b>L-03</b> SS-01-A, Nov. 26, post-detonation per EPA: 4.9 mg/kg, flagged U");   // as text, not markup
  expect(await lab.locator("b").count()).toBe(0);
  // EPA's own verdict for the location stays listed, apart from the lab results
  await expect(detail.locator(".samples").first()).toContainText("SS-01-A no time given: Within or below background");
  // filled in EPA's soil color: it has results EPA labels post-detonation; soil doesn't label the map
  expect(await detail.locator(".sitehead svg path").getAttribute("fill")).toBe(sites.kinds.soil.fill.color);
  expect(errors).toEqual([]);
});

test("a water site lists EPA's lab results: amount, flag or none, raw or finished, before or after", async ({ page }) => {
  // the shape tools/refresh_epa.py writes for EPA's water locations and lab table (Dec. 2)
  const data = fixture("forecast"), sites = data.meta.sites;
  const spot = sites.sites.find((s) => s.kind === "water");
  spot.id = "Keokuk Municipal Water Works (IA5640019)";
  spot.readings.water = { unit: "µg/L", posted: 2, zero: 0, before: 1, pending: 0, flagged: 2, flagNames: ["U", "UB", "UJ"],
    max: null, maxBefore: null, last: null, samples: [], labMax: { v: 2.54, date: "2026-11-26" },
    floor: 1, above: 1, aboveMax: { v: 2.54, date: "2026-11-26", when: "post", flag: "" },
    lab: [{ id: "W-01", at: "IA5640019", date: "2026-11-22", when: "pre", v: 1, flag: "U", activity: "raw" },
      { id: "W-02", at: "IA5640019", date: "2026-11-25", when: "post", v: 1, flag: "UB", activity: "finished" },
      { id: "W-03", at: "IA5640019", date: "2026-11-26", when: "post", v: 2.54, flag: "", activity: "raw" }] };
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const detail = page.locator("#legsite");
  await page.selectOption("#sitepick", spot.id);
  await expect(detail.locator(".insthead").first()).toHaveText(sites.instruments.water.name);
  await expect(detail).toContainText("3 lab results: 2 labeled post-detonation by EPA, 1 pre-detonation, with dates and no times");
  await expect(detail).not.toContainText("collected since the blast");
  await expect(detail.locator("dt", { hasText: "Flagged U, UB or UJ by EPA" }).locator("+ dd")).toContainText("2 of 3");
  await expect(detail.locator("dt", { hasText: "Detection limit" }).locator("+ dd")).toHaveText("not published by EPA");
  const above = detail.locator("dt", { hasText: "Results above 1 µg/L" }).locator("+ dd");
  await expect(above).toContainText("1 of 3");
  await expect(above).toContainText("highest: 2.54 µg/L");
  await expect(above).toContainText("Nov. 26, after the blast, no flag");
  // the same as the "not flagged" line, which water leaves out
  await expect(detail.locator("dt", { hasText: "Highest lab result labeled post-detonation" })).toHaveCount(0);
  await expect(detail.locator(".samples")).toHaveCount(1);   // no text results: only the lab's
  const lab = detail.locator(".samples.lab");
  await expect(lab).toContainText("W-01 IA5640019, Nov. 22, raw water, pre-detonation per EPA: 1 µg/L, flagged U");
  await expect(lab).toContainText("W-02 IA5640019, Nov. 25, finished water, post-detonation per EPA: 1 µg/L, flagged UB");
  await expect(lab).toContainText("W-03 IA5640019, Nov. 26, raw water, post-detonation per EPA: 2.54 µg/L, no flag");
  await expect(detail).not.toContainText("Army's published detection limit");   // that one is for lead in air
  // filled in EPA's blue (results EPA labels post-detonation), solid: nothing pending
  expect(await detail.locator(".sitehead svg path").getAttribute("fill")).toBe(sites.kinds.water.fill.color);
  expect(await detail.locator(".sitehead svg path").getAttribute("stroke-dasharray")).toBeNull();
  // the key says what a water site's number means
  await page.locator("#siteclose").click();
  await expect(page.locator("#legsites")).toContainText("Water sites labeled with a number (1): a lab result above 1 µg/L, the value EPA gives every result it flags U or UJ.");
  expect(errors).toEqual([]);
});

test("EPA's earlier water results are their own kind, and the key says their color isn't EPA's", async ({ page }) => {
  // the shape tools/refresh_epa.py writes for EPA's earlier water layer, at spots its map dropped
  const data = fixture("forecast"), sites = data.meta.sites;
  const water = sites.sites.find((s) => s.kind === "water");
  sites.kinds.water_earlier = { label: "Water sampling location, EPA's earlier results", shape: "circle", instrument: "water_earlier",
    fill: { color: "#a9b4f5" }, note: "pale blue: not shown on EPA's map since Dec. 2" };
  sites.instruments.water_earlier = { name: "Water sample, EPA's earlier results", shape: "circle", text: "From EPA's earlier water layer." };
  sites.sites.push({ id: "SW-72, SW-72-FD", lat: water.lat + 0.05, lon: water.lon, kind: "water_earlier", instruments: ["water_earlier"],
    readings: { water_earlier: { unit: "µg/L", posted: 2, zero: 0, before: 0, nondetect: 2, pending: 0, max: null, maxBefore: null, last: null, first: "2026-11-25T18:00Z",
      samples: [{ id: "SW-72", t: "2026-11-25T18:00Z", result: "NON DETECT", status: "nd" }, { id: "SW-72-FD", t: "2026-11-25T18:30Z", result: "NON DETECT", status: "nd" }] } } });
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const key = page.locator("#legsites");
  await expect(key).toContainText("except gray where EPA uses green and where noted");
  await expect(key).toContainText("Water sampling location, EPA's earlier results, results posted (pale blue: not shown on EPA's map since Dec. 2)");
  await expect(key.locator("optgroup[label=\"Water sampling location, EPA's earlier results\"] option")).toHaveText(["SW-72, SW-72-FD"]);
  await page.selectOption("#sitepick", "SW-72, SW-72-FD");
  const detail = page.locator("#legsite");
  await expect(detail.locator(".insthead").first()).toHaveText("Water sample, EPA's earlier results");
  await expect(detail).toContainText("2 collected since the blast, 0 before it");
  await expect(detail.locator(".samples")).toContainText("SW-72-FD");
  await expect(detail.locator(".samples")).toContainText("NON DETECT");
  expect(await detail.locator(".sitehead svg path").getAttribute("fill")).toBe("#a9b4f5");
  expect(errors).toEqual([]);
});

test("an air cassette result without a time says what EPA labels it, and gives no limit", async ({ page }) => {
  // the shape tools/refresh_epa.py writes for EPA's air cassette layer (no time, no unit)
  const data = fixture("forecast"), sites = data.meta.sites;
  const as06 = sites.sites.find((s) => s.id === "AS06"), as01 = sites.sites.find((s) => s.id === "AS01");
  const nd = (id, note) => ({ id, t: null, when: "“during event,” no time given", result: "NON DETECT", status: "nd", ...(note ? { note } : {}) });
  const summary = (x) => ({ unit: "", posted: 1, during: 1, zero: 0, before: 0, nondetect: 1, pending: 0, max: null, maxBefore: null, last: null, samples: [x] });
  as06.readings.cassette = summary(nd("AS-6", "EPA’s map puts this result 0.4 mi from the site"));
  as01.readings.cassette = summary(nd("AS-1"));
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const detail = page.locator("#legsite");
  await page.selectOption("#sitepick", "AS06");
  await expect(detail.locator(".insthead").first()).toHaveText("Air cassette");
  await expect(detail).toContainText("1 labeled “during event” by EPA, with no sampling time");
  await expect(detail).not.toContainText("collected since the blast");   // EPA gives no time
  await expect(detail.locator(".samples")).toHaveText("AS-6 “during event,” no time given: NON DETECT (EPA’s map puts this result 0.4 mi from the site)");
  await expect(detail.locator("dt", { hasText: "Detection limit" }).locator("+ dd")).toHaveText("not published by EPA");
  await expect(detail).not.toContainText("Army's published detection limit");   // not EPA's, and not for these
  await expect(detail).not.toContainText("Highest since the blast");   // a non-detect isn't a number
  expect(await detail.locator(".sitehead svg path").getAttribute("fill")).toBe(sites.kinds[as06.kind].fill.color);
  await page.locator("#siteclose").click();
  // at a lead monitor: the Xact's results, then the cassette's under its own name
  await page.selectOption("#sitepick", "AS01");
  await expect(detail.locator(".insthead")).toHaveText([sites.instruments.xact.name, "Air cassette"]);
  await expect(detail.locator(".samples")).toHaveText("AS-1 “during event,” no time given: NON DETECT");
  await expect(detail).toContainText("Also here, no results posted: DustTrak, AreaRAE, Summa canister.");
  expect(errors).toEqual([]);
});

test("closing a site's details: focus goes to the list, Escape closes too, and the × fits a finger", async ({ page, isMobile }) => {
  const errors = await openMap(page, fixture("forecast"));
  await page.locator("#showSites").check();
  await page.selectOption("#sitepick", "AS01");
  const close = page.locator("#siteclose");
  await expect(close).toBeFocused();   // opened from the list: focus on the ×
  const b = await close.boundingBox();
  if (isMobile) expect(Math.min(b.width, b.height)).toBeGreaterThanOrEqual(44);   // touch: a finger-sized target
  else expect(Math.min(b.width, b.height)).toBeGreaterThanOrEqual(24);   // the WCAG minimum
  expect(await page.locator(".legend").evaluate((l) => l.scrollWidth <= l.clientWidth)).toBe(true);   // no sideways scroll
  if (isMobile) { await close.scrollIntoViewIfNeeded(); const c = await close.boundingBox(); await page.touchscreen.tap(c.x + c.width / 2, c.y + c.height / 2); }
  else await close.click();
  await expect(page.locator("#legsite")).toBeHidden();
  await expect(page.locator("#legsites")).toBeVisible();
  await expect(page.locator("#sitepick")).toBeFocused();   // not lost to the page
  await expect(page.locator("#sitepick")).toBeInViewport();   // the key in view, even where the legend shrank
  // the keyboard: pick again, then Escape from inside the details
  await page.selectOption("#sitepick", "AS02");
  await expect(page.locator("#legsite")).toContainText("AS02");
  await page.keyboard.press("Escape");
  await expect(page.locator("#legsite")).toBeHidden();
  await expect(page.locator("#sitepick")).toBeFocused();
  expect(errors).toEqual([]);
});

// A point on the map with no site under it (the hover tip isn't a site's) and clear of the
// zoom buttons and the legend: for a click on "empty map".
async function emptyMapSpot(page) {
  const m = await page.locator("#map").boundingBox(), lg = await page.locator(".legend").boundingBox();
  const right = lg && lg.x > m.x ? lg.x - 10 : m.x + m.width - 10;
  for (let y = m.y + m.height - 30; y > m.y + 30; y -= 37) for (let x = m.x + 70; x < right; x += 41) {
    await page.mouse.move(x, y);
    const tip = await page.evaluate(() => { const t = document.getElementById("tip"); return t.style.display === "block" ? t.textContent : ""; });
    if (!tip.includes("Click for details")) return [x, y];
  }
  throw new Error("no empty spot on the map");
}
// Where the list put the last site it was asked for, on the page: the map's center, or on
// wide screens midway across the part the legend doesn't cover (the page records it).
async function pickedSpot(page) {
  const m = await page.locator("#map").boundingBox();
  const [x, y] = (await page.locator("#map").getAttribute("data-site-spot")).split(",").map(Number);
  return [m.x + x, m.y + y];
}
// Center the map on a site with the list, close its details, put the map at the top of the
// screen, and return the site's spot, ready to tap.
async function siteAtCenter(page, id) {
  await sheetTo(page, "half");
  if (await page.locator("#legsite").isVisible()) await page.locator("#siteclose").click();   // the list is in the key
  await page.selectOption("#sitepick", id);
  await page.locator("#siteclose").click();
  await page.evaluate(() => window.scrollTo(0, 0));
  return pickedSpot(page);
}

test("on a phone, a tapped site's details scroll into view, and a double tap keeps them open", async ({ page, isMobile }) => {
  test.skip(!isMobile, "taps and the details under the map are for narrow touch screens");
  const errors = await openMap(page, fixture("forecast"));
  await page.locator("#showSites").check();
  const vh = page.viewportSize().height;
  let [x, y] = await siteAtCenter(page, "AS03");
  await page.touchscreen.tap(x, y);
  const head = page.locator("#legsite .sitehead");
  await expect(head).toContainText("AS03");
  await expect.poll(async () => (await head.boundingBox()).y).toBeLessThanOrEqual(vh * 0.6);   // the heading on screen
  expect((await head.boundingBox()).y).toBeGreaterThanOrEqual(0);
  // a double tap: the second tap doesn't close what the first opened
  [x, y] = await siteAtCenter(page, "AS03");
  await page.touchscreen.tap(x, y);
  await page.touchscreen.tap(x, y);
  await page.waitForTimeout(400);
  await expect(page.locator("#legsite")).toBeVisible();
  await expect(head).toContainText("AS03");
  // a later tap on the open site closes it
  await page.evaluate(() => window.scrollTo(0, 0));
  [x, y] = await pickedSpot(page);
  await page.touchscreen.tap(x, y);
  await expect(page.locator("#legsite")).toBeHidden();
  expect(errors).toEqual([]);
});

test("crowded labels: some are left out at a wide zoom, all are back zoomed in", async ({ page, isMobile }) => {
  const data = fixture("forecast");
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const [sx, sy] = await siteAtCenter(page, "AS02");
  // zoom about AS02: on phones it is at the map's center, where the buttons zoom (mobile
  // WebKit has no mouse wheel); on wide screens the legend moves it left, so the wheel there
  const zoom = async (n) => {
    if (isMobile) for (let i = 0; i < Math.abs(n); i++) await page.locator(n > 0 ? "#zin" : "#zout").click();
    else { await page.mouse.move(sx, sy); for (let i = 0; i < Math.abs(n); i++) await page.mouse.wheel(0, n > 0 ? -400 : 400); }
  };
  await zoom(-5);   // the monitors crowd together
  const labels = async () => (await page.locator("#map").getAttribute("data-site-labels")).split("/").map(Number);
  await expect.poll(async () => { const [shown, wanted] = await labels(); return shown < wanted && shown >= 1; }).toBe(true);
  await zoom(7);   // zoomed in: room for every label on screen
  await expect.poll(async () => { const [shown, wanted] = await labels(); return wanted >= 1 && shown === wanted; }).toBe(true);
  // only results are labeled, however far in: no names of sites without one, unless open
  const withResult = data.meta.sites.sites.filter((s) => Object.values(s.readings || {}).some((r) => r && r.max)).length;
  await zoom(3);
  expect((await labels())[1]).toBeLessThanOrEqual(withResult + 1);   // + the open site's name, if one is open
  expect(errors).toEqual([]);
});

test("every \"Measurements collected\" link opens EPA's map in a new tab, by tap, click or Enter", async ({ page, isMobile }) => {
  const data = fixture("forecast");
  // the new tab is another page: answer EPA's address with a stub, so the test stays offline
  await page.context().route("https://experience.arcgis.com/**", (r) => r.fulfill({ contentType: "text/html", body: "<title>stub</title>" }));
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const linked = data.meta.sites.sites.filter((s) => Object.values(s.readings || {}).some((r) => r && r.url));
  expect(linked.map((s) => s.id)).toEqual(["AS01", "AS02", "AS03", "AS04"]);
  for (const s of linked) {
    for (const how of ["pointer", "Enter"]) {
      if (await page.locator("#legsite").isVisible()) await page.locator("#siteclose").click();
      await page.selectOption("#sitepick", s.id);
      const link = page.locator("#legsite a.srclink");
      await expect(link).toHaveAttribute("target", "_blank");
      await expect(link).toHaveAttribute("rel", /noopener/);
      if (isMobile) for (const a of [link, page.locator("#legsite a.reflink").first()])   // finger-sized, not overlapping
        expect((await a.boundingBox()).height).toBeGreaterThanOrEqual(44);
      await link.scrollIntoViewIfNeeded();
      const before = page.url();
      const act = async () => {
        if (how === "Enter") { await link.focus(); await page.keyboard.press("Enter"); }
        else if (isMobile) { const b = await link.boundingBox(); await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2); }
        else await link.click();
      };
      const [tab] = await Promise.all([page.context().waitForEvent("page"), act()]);
      await tab.waitForLoadState("domcontentloaded");
      expect(tab.url()).toBe(s.readings.xact.url);   // EPA's map, filtered to this site
      expect(page.url()).toBe(before);   // the map stays where it was
      await expect(page.locator("#legsite .sitehead")).toContainText(s.id);   // with the site still open
      await tab.close();
    }
  }
  expect(errors).toEqual([]);
});

test("Escape closes a site opened by a click, and closing from the map keeps keyboard focus", async ({ page, isMobile }) => {
  test.skip(isMobile, "pointer clicks and the keyboard");
  const errors = await openMap(page, fixture("forecast"));
  await page.locator("#showSites").check();
  // opened by a click on the map: focus isn't in the details, Escape still closes them
  let [x, y] = await siteAtCenter(page, "AS02");
  await page.mouse.click(x, y);
  await expect(page.locator("#legsite .sitehead")).toContainText("AS02");
  await page.keyboard.press("Escape");
  await expect(page.locator("#legsite")).toBeHidden();
  // picked from the list (focus on the ×), then closed by a click on the open site: focus to the list
  await page.selectOption("#sitepick", "AS02");
  await expect(page.locator("#siteclose")).toBeFocused();
  [x, y] = await pickedSpot(page);
  await page.waitForTimeout(400);   // past a double click's time
  await page.mouse.click(x, y);
  await expect(page.locator("#legsite")).toBeHidden();
  await expect(page.locator("#sitepick")).toBeFocused();
  // the same with a click on empty map
  await page.selectOption("#sitepick", "AS02");
  await page.mouse.click(...(await emptyMapSpot(page)));
  await expect(page.locator("#legsite")).toBeHidden();
  await expect(page.locator("#sitepick")).toBeFocused();
  expect(errors).toEqual([]);
});

test("a site's counts go into the page as text, not markup", async ({ page }) => {
  const data = fixture("forecast");
  const as01 = data.meta.sites.sites.find((s) => s.id === "AS01");
  as01.readings.xact.posted = "<b id=injected>84</b>";   // the build refuses this; the page must not trust it either
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  await page.selectOption("#sitepick", "AS01");
  await expect(page.locator("#legsite")).toContainText("<b id=injected>84</b> since the blast");
  await expect(page.locator("#injected")).toHaveCount(0);
  expect(errors).toEqual([]);
});

test("a site's symbol is filled, in EPA's colors, only once it has results since the blast", async ({ page }) => {
  const data = fixture("forecast"), sites = data.meta.sites;
  // a made-up air-cassette result at a filter site (EPA hasn't posted one)
  const as06 = sites.sites.find((s) => s.id === "AS06");
  as06.readings.cassette = { unit: "µg/m³", posted: 1, zero: 0, max: { v: 0.1, t: "2026-11-25T21:00Z" }, maxBefore: null, first: "2026-11-25T21:00Z", last: { v: 0.1, t: "2026-11-25T21:00Z" } };
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  const headFill = () => page.locator("#legsite .sitehead svg path").getAttribute("fill");
  // the lead monitors: EPA's color for results below 32 µg/m³
  await page.selectOption("#sitepick", "AS01");
  expect(await headFill()).toBe(sites.kinds.lead.fill.breaks[0].color);
  await page.locator("#siteclose").click();
  // a site with nothing posted: outlined
  await page.selectOption("#sitepick", "AS12");
  expect(await headFill()).toBe("#fff");
  await page.locator("#siteclose").click();
  // the filter site with a result: its kind's color
  await page.selectOption("#sitepick", "AS06");
  expect(await headFill()).toBe(sites.kinds[as06.kind].fill.color);
  await page.locator("#siteclose").click();
  // the key says what filled means, with the colors in use
  await expect(page.locator("#legsites")).toContainText("Filled: results posted since the blast, in the colors EPA’s map uses, except gray where EPA uses green. Outlined: none yet.");
  expect(sites.kinds.lead.fill.breaks[0].color).toBe("#8f8f8f");   // neutral, not EPA's green: no "safe" color
  await expect(page.locator("#legsites")).toContainText("Continuous lead monitor (Xact), highest result below 32 µg/m³");
  expect(errors).toEqual([]);
});

test("every site, named or not, is in the \"Details for\" list", async ({ page }) => {
  const data = fixture("forecast"), sites = data.meta.sites;
  const errors = await openMap(page, data);
  await page.locator("#showSites").check();
  // soil spots have no id: they are listed by when sampling started and where
  expect(await page.locator("#sitepick option[value]:not([value=''])").count()).toBe(sites.sites.length);
  const i = sites.sites.findIndex((s) => s.kind === "soil" && !s.id);   // the page keys a site by id, else kind and index
  await page.selectOption("#sitepick", `soil-${i}`);
  await expect(page.locator("#legsite .sitehead")).toContainText(sites.kinds.soil.label);
  await expect(page.locator("#legsite")).toContainText("No results posted.");
  await expect(page.locator("#siteclose")).toBeFocused();
  expect(errors).toEqual([]);
});

test("deposition opens at the map's minimum, with a box that brings lower values back", async ({ page }) => {
  await openMap(page, fixture("forecast"));   // built with --dep-scale-min 5ug/ft2
  await page.locator('#fieldseg button[data-v="dep"]').click();
  await expect(page.locator("#fixtopwrap")).toBeVisible();
  await expect(page.locator("#fixtop")).toBeChecked();
  await expect(page.locator("#fixtoplabel")).toHaveText("show only ≥ 5 µg/ft²");
  await page.locator('#fieldseg button[data-v="conc"]').click();   // air has its own minimum
  await expect(page.locator("#fixtoplabel")).toHaveText(/^show only ≥ [\d.]+ µg\/m³$/);
});

test("opened on its own, the map says it's an unofficial estimate", async ({ page }) => {
  const data = fixture("forecast");
  await openMap(page, data);
  await expect(page.locator("#standalone")).toBeVisible();
  await expect(page.locator("#standalone")).toContainText("Unofficial estimate, not from the Army or any government agency");
  await expect(page.locator("#legnote")).toContainText("Unofficial estimate");
});

test("the panel's peak values are the data's, in the units chosen", async ({ page }) => {
  const data = fixture("forecast");
  await openMap(page, data);
  const h = data.hours[0];   // hour 1; kg/m³ and kg/m² in the data
  const dd = (label) => page.locator("#peak dt", { hasText: label }).locator("xpath=following-sibling::dd[1]");
  // the map was built for U.S. units: deposition in µg/ft², air in µg/m³
  await expect(dd("Air, hourly mean")).toHaveText(/µg\/m³$/);
  const air = num(await dd("Air, hourly mean").textContent());
  expect(Math.abs(air / (h.cmax * 1e9) - 1)).toBeLessThan(0.01);
  await expect(dd("Deposition")).toHaveText(/µg\/ft²$/);
  const ugft2 = num(await dd("Deposition").textContent());
  expect(Math.abs(ugft2 / (h.dmax * 1e9 * 0.09290304) - 1)).toBeLessThan(0.01);
  await page.locator('#sysseg button[data-v="metric"]').click();
  await expect(dd("Deposition")).toHaveText(/µg\/m²$/);
  const ugm2 = num(await dd("Deposition").textContent());
  expect(Math.abs(ugm2 / (h.dmax * 1e9) - 1)).toBeLessThan(0.01);
});

test("the levels-of-concern inputs follow the units", async ({ page }) => {
  await openMap(page, fixture("forecast"));   // built for U.S. units
  await page.locator('#fieldseg button[data-v="zones"]').click();
  await page.selectOption("#zmetric", "dep");
  await expect(page.locator("#zonenote")).toContainText("Levels in µg/ft².");
  await page.locator('#sysseg button[data-v="metric"]').click();
  await expect(page.locator("#zonenote")).toContainText("Levels in µg/m².");
  await page.selectOption("#zmetric", "m60");
  await expect(page.locator("#zonenote")).toContainText("Levels in µg/m³.");
  await page.selectOption("#units", "mass");                 // no fixed unit: mg
  await expect(page.locator("#zonenote")).toContainText("Levels in mg/m³.");
});

test("hovering the levels of concern gives mass, even with particle counts chosen", async ({ page, isMobile }) => {
  test.skip(isMobile, "hover needs a mouse");
  await openMap(page, fixture("forecast"));
  await page.selectOption("#units", "count");
  await page.locator('#fieldseg button[data-v="zones"]').click();
  await page.locator("#hour").fill("8");
  const box = await page.locator("#map").boundingBox();
  let text = "";
  // look for a cell the cloud reached: scan the map until the tip shows a value
  for (let y = 0.2; y <= 0.8 && !/so far: \d/.test(text); y += 0.05) {
    for (let x = 0.2; x <= 0.8 && !/so far: \d/.test(text); x += 0.05) {
      await page.mouse.move(box.x + box.width * x, box.y + box.height * y);
      text = (await page.locator("#tip").textContent()) || "";
    }
  }
  expect(text, "no scanned point reached a cell the cloud reached").toMatch(/so far: \d/);
  // a mass in a readable unit (metric, or U.S. ounces, pounds, tons for big amounts), not particles
  // (big numbers may be written ×10⁴ and up; a negative power would mean a too-large unit)
  expect(text).toMatch(/so far: [\d.,]+(?:×10[⁰-⁹]+)? (?:[mµnpfk]?g|t|oz|lb|tons)\/m[²³]/);
  await expect(page.locator("#units")).toHaveValue("count");   // the choice is untouched
});

test("the air minimum's label follows the units", async ({ page }) => {
  await openMap(page, fixture("forecast"));   // built with --scale-min 0.15ug (per m³)
  const label = page.locator("#fixtoplabel");
  await expect(label).toHaveText("show only ≥ 0.15 µg/m³");
  await page.selectOption("#units", "cm3");
  await expect(label).toHaveText("show only ≥ 1.5×10⁻⁷ µg/cm³");   // 1 m³ = 10⁶ cm³
  await page.selectOption("#units", "mass");   // no fixed unit: the legend's, picked by size
  const unit = (await page.locator("#legtitle").textContent()).match(/\(([^)]+)\)$/)[1];
  await expect(label).toHaveText(new RegExp(`^show only ≥ [\\d.,]+ ${unit.replace("/", "\\/")}$`));
  await page.locator('#fieldseg button[data-v="dep"]').click();   // deposition: its own minimum, same rule
  const depUnit = (await page.locator("#legtitle").textContent()).match(/\(([^)]+)\)$/)[1];
  await expect(label).toHaveText(new RegExp(`^show only ≥ [\\d.,]+ ${depUnit.replace("/", "\\/")}$`));
});

test("text from the data can't inject markup or script", async ({ page }) => {
  const data = fixture("forecast");
  const evil = '<img src=x onerror="window.__xss=1">';
  data.meta.title = evil;
  data.meta.outlines.name = evil;
  data.meta.outlines.links = [{ url: "javascript:window.__xss=1", text: evil }];
  data.meta.boundary.note = evil;
  data.meta.boundary.links = [{ url: "javascript:window.__xss=1", text: evil }];
  data.hours.forEach((h) => { h.stab = evil; });
  if (data.meta.explosionOpts) data.meta.explosionOpts.layers = evil;
  const errors = await openMap(page, data);
  await expect(page.locator("#title")).toHaveText(evil);           // shown as text
  await page.locator("#showRef").check();
  await expect(page.locator("#legref")).toContainText(evil);
  await expect(page.locator("#legbnd")).toContainText(evil);
  for (const id of ["#legref", "#legbnd", "#met", "#expl", "#title"]) await expect(page.locator(`${id} img`)).toHaveCount(0);
  for (const id of ["#legref", "#legbnd"]) await expect(page.locator(`${id} a[href^="javascript:"]`)).toHaveCount(0);
  expect(await page.evaluate(() => window.__xss)).toBeUndefined();
  expect(errors).toEqual([]);
});

test("a map made with HotSpot's starting cloud says so", async ({ page }) => {
  const data = fixture("forecast");
  Object.assign(data.meta.explosionOpts, {
    radiusFrac: 0.1, layerHeights: [0, 0.2, 0.4, 0.6, 0.8], layerShares: [0.04, 0.16, 0.25, 0.35, 0.2], sigmaZFrac: 0.2,
  });
  const errors = await openMap(page, data);
  await expect(page.locator("#expl")).toContainText("HotSpot's 5 layers, σy");
  await expect(page.locator("#expl")).toContainText("σz");
  expect(errors).toEqual([]);
});

test("an older map keeps its even layers", async ({ page }) => {
  const errors = await openMap(page, fixture("forecast"));   // saved before HotSpot's cloud
  await expect(page.locator("#expl")).toContainText("5 layers, σy");
  await expect(page.locator("#expl")).not.toContainText("HotSpot");
  expect(errors).toEqual([]);
});

test("the attribution follows the basemap", async ({ page }) => {
  await openMap(page, fixture("forecast"));
  await page.selectOption("#basemap", "none");
  await expect(page.locator("#attrib")).toHaveText("Weather: Open-Meteo");
  await page.selectOption("#basemap", "light");
  await expect(page.locator("#attrib")).toContainText("©");
  await expect(page.locator("#attrib")).toContainText("Weather: Open-Meteo");
});

test("switching to dark mode redraws the map", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await openMap(page, fixture("forecast"));
  // the canvas's own pixels: a screenshot would change with the page's dark CSS alone
  const pixels = () => page.locator("#map").evaluate((c) => c.toDataURL());
  const light = await pixels();
  await page.emulateMedia({ colorScheme: "dark" });
  await expect.poll(pixels).not.toBe(light);
});

test("saved basemap and unit choices are used", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("puffmap.prefs", JSON.stringify({ base: "none", sys: "metric" })));
  await openMap(page, fixture("forecast"));
  await expect(page.locator("#basemap")).toHaveValue("none");
  await expect(page.locator('#sysseg button[data-v="metric"]')).toHaveAttribute("aria-pressed", "true");
});

test("bad saved data is ignored, and #u= picks the units", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("puffmap.prefs", "{not json"));
  const errors = await openMap(page, fixture("forecast"), "#u=metric");
  await expect(page.locator('#sysseg button[data-v="metric"]')).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#basemap")).toHaveValue("auto");
  expect(errors).toEqual([]);
});

test("the page fits the screen, with the legend in the sheet on narrow screens", async ({ page, isMobile }) => {
  await openMap(page, fixture("forecast"));
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  const where = await page.evaluate(() => {
    const legend = document.querySelector(".legend"), sheet = document.getElementById("sheet");
    return { cls: legend.classList.contains("below"), inMap: document.getElementById("mapwrap").contains(legend),
      inSheet: sheet.contains(legend), sheet: !sheet.hidden, controlsInSheet: sheet.contains(document.querySelector(".controls")) };
  });
  expect(where).toEqual(isMobile ? { cls: true, inMap: false, inSheet: true, sheet: true, controlsInSheet: true }
    : { cls: false, inMap: true, inSheet: false, sheet: false, controlsInSheet: false });
  if (isMobile) {   // the map fills the screen under the page's title, and the page doesn't scroll
    const r = await page.evaluate(() => {
      const m = document.getElementById("map").getBoundingClientRect();
      return { top: m.top, bottom: m.bottom, under: document.querySelector("header").getBoundingClientRect().bottom,
        vh: innerHeight, sh: document.documentElement.scrollHeight };
    });
    expect(Math.abs(r.top - r.under)).toBeLessThanOrEqual(1);
    expect(Math.abs(r.bottom - r.vh)).toBeLessThanOrEqual(1);
    expect(r.sh).toBeLessThanOrEqual(r.vh + 1);
  }
});

// Phones: the sheet's handle works by keyboard (arrows, Enter, Escape), and tabbing to a
// control the sheet hides raises it, so focus is never out of sight.
test("the sheet works by keyboard, and raises itself for a hidden control", async ({ page, isMobile }) => {
  test.skip(!isMobile, "the sheet is for narrow screens");
  const errors = await openMap(page, fixture("forecast"));
  const sheet = page.locator("#sheet"), handle = page.locator("#sheethandle");
  await handle.focus();
  await page.keyboard.press("ArrowUp");
  await expect(sheet).toHaveAttribute("data-state", "half");
  await page.keyboard.press("ArrowUp");
  await expect(sheet).toHaveAttribute("data-state", "full");
  await page.keyboard.press("ArrowDown");
  await expect(sheet).toHaveAttribute("data-state", "half");
  await page.keyboard.press("Enter");
  await expect(sheet).toHaveAttribute("data-state", "full");
  await page.locator("#basemap").focus();
  await page.keyboard.press("Escape");
  await expect(sheet).toHaveAttribute("data-state", "peek");
  await expect(handle).toBeFocused();
  await page.locator("#basemap").focus();                    // below the peek: the sheet comes up
  await expect(sheet).toHaveAttribute("data-state", "full");
  await expect(page.locator("#basemap")).toBeInViewport();
  expect(errors).toEqual([]);
});

// Phones: Escape closes a site's details without raising the sheet from its peek.
test("Escape at the sheet's peek closes a site's details and leaves the sheet down", async ({ page, isMobile }) => {
  test.skip(!isMobile, "the sheet is for narrow screens");
  const errors = await openMap(page, fixture("forecast"));
  await sheetTo(page, "full");
  await page.selectOption("#sitepick", "AS01");
  await expect(page.locator("#legsite")).toBeVisible();
  await sheetTo(page, "peek");
  await page.locator("#sheethandle").focus();
  await page.keyboard.press("Escape");
  await expect(page.locator("#legsite")).toBeHidden();
  await expect(page.locator("#sheet")).toHaveAttribute("data-state", "peek");
  expect(errors).toEqual([]);
});

// Phones: with NOAA HYSPLIT chosen, the peek still shows its color key.
test("the sheet's peek shows the HYSPLIT key", async ({ page, isMobile }) => {
  test.skip(!isMobile, "the sheet is for narrow screens");
  const errors = await openMap(page, fixture("archived"));
  await sheetTo(page, "full");
  await page.locator('#modelseg button[data-v="hysplit"]').click();
  await sheetTo(page, "peek");
  const bands = page.locator("#leghybands");
  await expect(bands).toBeVisible();
  await expect.poll(async () => { const b = await bands.boundingBox(); return b.y + b.height; })
    .toBeLessThanOrEqual(page.viewportSize().height);
  expect(errors).toEqual([]);
});

// Phones: a drag on the handle moves the sheet with the finger and settles at a height.
test("dragging the sheet's handle raises it", async ({ page, isMobile }) => {
  test.skip(!isMobile, "the sheet is for narrow screens");
  const errors = await openMap(page, fixture("forecast"));
  const b = await page.locator("#sheethandle").boundingBox();
  const [x, y] = [b.x + b.width / 2, b.y + b.height / 2];
  await page.mouse.move(x, y); await page.mouse.down();
  for (let i = 1; i <= 10; i++) await page.mouse.move(x, y - i * 50);
  await page.mouse.up();
  await expect(page.locator("#sheet")).not.toHaveAttribute("data-state", "peek");
  expect(errors).toEqual([]);
});

test("no accessibility violations (axe, WCAG 2.1 A and AA)", async ({ page }) => {
  for (const name of ["forecast", "archived"]) {
    await openMap(page, fixture(name));
    const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    expect(r.violations.map((v) => `${name}: ${v.id}: ${v.help} (${v.nodes.length}): ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
  }
});
