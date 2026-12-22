import test from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const publicRoot = path.join(root, "public");
const mime = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8", ".txt": "text/plain; charset=utf-8" };

async function withServer(run) {
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, "http://127.0.0.1");
    if (url.pathname === "/api/public-office") {
      res.writeHead(503, { "content-type": "application/json", "cache-control": "no-store" });
      return res.end(JSON.stringify({ error: "fixture telemetry unavailable" }));
    }
    const pathname = url.pathname === "/" || url.pathname === "/office" || url.pathname === "/office/" ? "/office.html" : url.pathname;
    const file = path.resolve(publicRoot, "." + pathname);
    if (!file.startsWith(publicRoot + path.sep)) {
      res.writeHead(403); return res.end("forbidden");
    }
    fs.readFile(file, (error, data) => {
      if (error) { res.writeHead(404); return res.end("not found"); }
      res.writeHead(200, { "content-type": mime[path.extname(file)] || "application/octet-stream", "cache-control": "no-store" });
      res.end(data);
    });
  });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  try { await run("http://127.0.0.1:" + server.address().port); }
  finally { await new Promise(resolve => server.close(resolve)); }
}

test("public office renders a real WebGL frame using the checked-in Three.js bundle", async () => {
  await withServer(async base => {
    const browser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--disable-dev-shm-usage"] });
    try {
      const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
      const errors = [];
      const consoleErrors = [];
      const failedRequests = [];
      page.on("pageerror", error => errors.push(error.message));
      page.on("console", message => { if (message.type() === "error") consoleErrors.push(message.text()); });
      page.on("requestfailed", request => failedRequests.push(request.url() + " :: " + request.failure()?.errorText));
      await page.goto(base + "/office", { waitUntil: "domcontentloaded" });
      await page.waitForFunction(() => {
        const canvas = document.querySelector("#scene");
        const panel = document.querySelector("#renderError");
        const gl = canvas && (canvas.getContext("webgl2") || canvas.getContext("webgl"));
        return Boolean(panel && !panel.hidden) || Boolean(canvas && canvas.width > 0 && canvas.height > 0 && window.THREE && gl);
      }, { timeout: 15000 }).catch(async error => {
        const diagnostic = await page.evaluate(() => ({
          readyState: document.readyState,
          threeLoaded: Boolean(window.THREE),
          canvas: (() => { const c=document.querySelector("#scene"); return c ? {width:c.width,height:c.height} : null; })(),
          renderError: document.querySelector("#renderError")?.innerText || null,
          webgl: (() => { const c=document.querySelector("#scene"); try { return Boolean(c && (c.getContext("webgl2") || c.getContext("webgl"))); } catch(e) { return e.message; } })()
        }));
        throw new Error("3D initialization timed out: " + JSON.stringify({diagnostic,errors,consoleErrors,failedRequests,error:error.message}));
      });
      const initFailure = await page.locator("#renderError").isVisible();
      assert.equal(initFailure, false, "3D initialization must succeed; details: " + JSON.stringify({errors,consoleErrors,failedRequests,renderError: await page.locator("#renderError").innerText().catch(() => "")}));
      await page.waitForTimeout(500);
      const rendered = await page.evaluate(() => {
        const canvas = document.querySelector("#scene");
        const gl = canvas.getContext("webgl2") || canvas.getContext("webgl");
        if (!gl) return { hasContext: false };
        const pixels = new Uint8Array(4);
        gl.readPixels(Math.floor(canvas.width / 2), Math.floor(canvas.height / 2), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
        return {
          hasContext: true,
          width: canvas.width,
          height: canvas.height,
          version: gl.getParameter(gl.VERSION),
          pixel: Array.from(pixels),
          png: canvas.toDataURL("image/png").length
        };
      });
      assert.equal(rendered.hasContext, true, "WebGL context must be available");
      assert.ok(rendered.width >= 640 && rendered.height >= 400, "canvas must have a real drawing size");
      assert.ok(rendered.version.includes("WebGL"), "browser must expose a WebGL implementation");
      assert.ok(rendered.png > 1000, "canvas must produce a non-empty image");
      assert.deepEqual(errors, [], "3D page must not throw browser errors");
      assert.equal(await page.locator("#renderError").isVisible(), false);
      const desktopOverlays = await page.evaluate(() => { const r=selector=>{const b=document.querySelector(selector).getBoundingClientRect();return {left:b.left,right:b.right,top:b.top,bottom:b.bottom};};return {header:r("header"),summary:r("#summary"),hint:r("#hint"),tour:r("#tour"),activity:r("#activity"),toolbar:r("#toolbar")}; });
      assert.ok(desktopOverlays.hint.right < desktopOverlays.summary.left && desktopOverlays.hint.left > desktopOverlays.header.right, "desktop interaction hint must not cover header or summary: " + JSON.stringify(desktopOverlays));
      assert.ok(desktopOverlays.hint.bottom < desktopOverlays.tour.top, "desktop interaction hint must stay clear of guided-tour controls: " + JSON.stringify(desktopOverlays));
      assert.ok(desktopOverlays.activity.right < desktopOverlays.toolbar.left, "desktop activity and room navigation docks must not overlap: " + JSON.stringify(desktopOverlays));
      assert.ok(desktopOverlays.activity.top > desktopOverlays.tour.bottom && desktopOverlays.toolbar.top > desktopOverlays.tour.bottom, "desktop bottom docks must remain below the guided tour: " + JSON.stringify(desktopOverlays));
      await page.screenshot({ path: "/tmp/albiruni-office-webgl.png", fullPage: true });
      for (const [id, file] of [["floor1", "lantai1"], ["floor2", "lantai2"], ["floor3", "lantai3"]]) {
        await page.locator("#" + id).click();
        await page.waitForTimeout(900);
        assert.equal(await page.locator("#" + id).getAttribute("aria-pressed"), "true", id + " must become the active camera preset");
        const frame = await page.locator("#scene").evaluate(canvas => canvas.toDataURL("image/png").length);
        assert.ok(frame > 1000, id + " must produce a non-empty WebGL frame");
        await page.screenshot({ path: "/tmp/albiruni-" + file + "-desktop.png", fullPage: true });
      }
    } finally { await browser.close(); }
  });
});

test("public office remains usable at common mobile viewport widths", async () => {
  await withServer(async base => {
    const browser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--disable-dev-shm-usage"] });
    try {
      const page = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
      const errors = [];
      page.on("pageerror", error => errors.push(error.message));
      await page.goto(base + "/office", { waitUntil: "domcontentloaded" });
      await page.waitForFunction(() => {
        const canvas = document.querySelector("#scene");
        const panel = document.querySelector("#renderError");
        return Boolean(panel && !panel.hidden) || Boolean(canvas && canvas.width > 0 && canvas.height > 0 && window.THREE);
      }, { timeout: 15000 });
      assert.equal(await page.locator("#renderError").isVisible(), false, "mobile viewport must initialize 3D");
      for (const width of [390, 360, 320]) {
        await page.setViewportSize({ width, height: 800 });
        const layout = await page.evaluate(() => {
          const rect = selector => { const r=document.querySelector(selector).getBoundingClientRect(); return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height}; };
          return {
            viewport: window.innerWidth,
            document: document.documentElement.scrollWidth,
            canvasWidth: document.querySelector("#scene").getBoundingClientRect().width,
            canvasHeight: document.querySelector("#scene").getBoundingClientRect().height,
            canvasTop: document.querySelector("#scene").getBoundingClientRect().top,
            canvasBottom: document.querySelector("#scene").getBoundingClientRect().bottom,
            header: rect("header"),
            summary: rect("#summary"),
            activity: rect("#activity"),
            toolbar: rect("#toolbar"),
            tour: rect("#tour")
          };
        });
        assert.ok(layout.document <= layout.viewport, "mobile layout must not overflow horizontally at " + width + "px: " + JSON.stringify(layout));
        assert.ok(layout.canvasWidth >= width - 1 && layout.canvasHeight >= 400, "3D canvas must retain a substantial mobile rendering area: " + JSON.stringify(layout));
        assert.ok(layout.canvasTop >= layout.summary.bottom && layout.canvasBottom <= layout.tour.top, "mobile 3D viewport must stay between dashboard metrics and navigation controls: " + JSON.stringify(layout));
        assert.ok(layout.toolbar.left >= 0 && layout.toolbar.right <= width, "room controls must remain within the viewport: " + JSON.stringify(layout));
        assert.ok(layout.tour.left >= 0 && layout.tour.right <= width, "tour controls must remain within the viewport: " + JSON.stringify(layout));
        assert.ok(layout.header.bottom < layout.summary.top, "summary must not cover the header: " + JSON.stringify(layout));
        assert.ok(layout.summary.bottom < layout.tour.top, "summary must not overlap the tour dock: " + JSON.stringify(layout));
        assert.ok(layout.tour.bottom < layout.toolbar.top, "tour and room navigation must have separate rows: " + JSON.stringify(layout));
        assert.ok(layout.toolbar.bottom < layout.activity.top, "room navigation and role activity must have separate rows: " + JSON.stringify(layout));
      }
      for (const [id, file] of [["floor1", "lantai1"], ["floor2", "lantai2"], ["floor3", "lantai3"]]) {
        await page.locator("#" + id).click();
        await page.waitForTimeout(900);
        assert.equal(await page.locator("#" + id).getAttribute("aria-pressed"), "true", id + " must activate on mobile");
        const frame = await page.locator("#scene").evaluate(canvas => canvas.toDataURL("image/png").length);
        assert.ok(frame > 1000, id + " must keep a non-empty mobile WebGL frame");
        await page.screenshot({ path: "/tmp/albiruni-" + file + "-mobile.png", fullPage: true });
      }
      await page.locator("#research").click();
      assert.equal(await page.locator("#research").getAttribute("aria-pressed"), "true", "room navigation must work on mobile");
      await page.locator("#tourToggle").click();
      assert.equal(await page.locator("#tourToggle").getAttribute("aria-pressed"), "true", "guided tour must start on mobile");
      await page.locator("#tourToggle").click();
      assert.equal(await page.locator("#tourToggle").getAttribute("aria-pressed"), "false", "guided tour must pause on mobile");
      await page.setViewportSize({ width: 390, height: 844 });
      await page.screenshot({ path: "/tmp/albiruni-office-mobile.png", fullPage: true });
      assert.deepEqual(errors, [], "mobile page must not throw browser errors");
    } finally { await browser.close(); }
  });
});

test("public office shows an accessible fallback when its local Three.js bundle cannot load", async () => {
  await withServer(async base => {
    const browser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
    try {
      const page = await browser.newPage();
      await page.route("**/vendor/three-r128.min.js", route => route.abort());
      await page.goto(base + "/office", { waitUntil: "domcontentloaded" });
      await page.locator("#renderError").waitFor({ state: "visible", timeout: 10000 });
      assert.match(await page.locator("#renderError").innerText(), /Ruang 3D belum dapat ditampilkan/);
      assert.equal(await page.locator("#renderError").getAttribute("role"), "alert");
    } finally { await browser.close(); }
  });
});
