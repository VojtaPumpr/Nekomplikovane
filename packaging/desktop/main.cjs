// Electron main process – desktop obal pouze pro frontend.
//
// Zbuilděný frontend servíruje malý HTTP server na 127.0.0.1 a volání /api/*
// proxuje na běžící backend (Docker / `make dev-backend`). Díky tomu zůstává
// zachované same-origin chování (relativní /api, BrowserRouter) a v Electronu
// není zabalený žádný Python.
"use strict";

const { app, BrowserWindow, dialog, shell } = require("electron");
const fs = require("node:fs");
const http = require("node:http");
const https = require("node:https");
const path = require("node:path");
const { URL } = require("node:url");
const pkg = require("./package.json");

const TITLE = "Komplikace mezi řádky";
const DEFAULT_API_URL = "http://localhost:8000"; // backend z docker-compose / make dev-backend
// TODO(release): výchozí adresa se do buildu zapéká z package.json (desktopApiUrl).
// Release workflow ji nastavuje z DESKTOP_API_URL v .github/workflows/release-desktop.yml.
const BUILD_API_URL =
  typeof pkg.desktopApiUrl === "string" && pkg.desktopApiUrl.trim() ? pkg.desktopApiUrl.trim() : DEFAULT_API_URL;

let mainWindow = null;
let staticServer = null;
let appUrl = null;

app.setName(TITLE);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".webmanifest": "application/manifest+json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".gif": "image/gif",
  ".ico": "image/x-icon",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
  ".ttf": "font/ttf",
  ".wasm": "application/wasm",
};

function webDir() {
  if (process.env.DESKTOP_WEB_DIR) return path.resolve(process.env.DESKTOP_WEB_DIR);
  if (app.isPackaged) return path.join(process.resourcesPath, "web");
  return path.join(__dirname, "build", "web");
}

function apiUrl() {
  const flag = process.argv.indexOf("--api-url");
  if (flag !== -1 && process.argv[flag + 1]) return process.argv[flag + 1];
  return process.env.DESKTOP_API_URL || BUILD_API_URL;
}

function sendFile(res, file, headOnly = false) {
  fs.stat(file, (err, stat) => {
    if (err || !stat.isFile()) {
      res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Not found");
      return;
    }
    res.writeHead(200, {
      "Content-Type": MIME[path.extname(file).toLowerCase()] || "application/octet-stream",
      "Content-Length": stat.size,
    });
    if (headOnly) {
      res.end();
      return;
    }
    fs.createReadStream(file)
      .on("error", () => res.destroy())
      .pipe(res);
  });
}

function proxyApi(req, res, url, api, basePath) {
  const client = api.protocol === "https:" ? https : http;
  const headers = { ...req.headers, host: api.host };
  const proxyReq = client.request(
    {
      protocol: api.protocol,
      hostname: api.hostname,
      port: api.port || undefined,
      method: req.method,
      path: `${basePath}${url.pathname}${url.search}`,
      headers,
    },
    (proxyRes) => {
      res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
      proxyRes.pipe(res);
    },
  );
  proxyReq.on("error", (err) => {
    if (!res.headersSent) {
      res.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
    }
    res.end(JSON.stringify({ detail: `Backend ${api.origin} není dostupný: ${err.message}` }));
  });
  req.pipe(proxyReq);
}

function startServer(web, rawApiUrl) {
  const api = new URL(rawApiUrl);
  const basePath = api.pathname.replace(/\/+$/, "");
  const indexFile = path.join(web, "index.html");

  const server = http.createServer((req, res) => {
    let url;
    try {
      url = new URL(req.url, "http://127.0.0.1");
    } catch {
      res.writeHead(400, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Bad request");
      return;
    }

    if (url.pathname === "/api" || url.pathname.startsWith("/api/")) {
      proxyApi(req, res, url, api, basePath);
      return;
    }

    if (req.method !== "GET" && req.method !== "HEAD") {
      res.writeHead(405, { Allow: "GET, HEAD", "Content-Type": "text/plain; charset=utf-8" });
      res.end("Method not allowed");
      return;
    }

    let pathname;
    try {
      pathname = decodeURIComponent(url.pathname);
    } catch {
      res.writeHead(400, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Bad request");
      return;
    }

    const candidate = path.normalize(path.join(web, pathname));
    if (candidate !== indexFile && !candidate.startsWith(web + path.sep)) {
      res.writeHead(403, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Forbidden");
      return;
    }

    const headOnly = req.method === "HEAD";
    fs.stat(candidate, (err, stat) => {
      // SPA fallback: neexistující cesta (např. /patients/...) vrátí index.html
      if (err || !stat.isFile()) sendFile(res, indexFile, headOnly);
      else sendFile(res, candidate, headOnly);
    });
  });

  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => resolve(server));
  });
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1024,
    minHeight: 700,
    backgroundColor: "#f3f5fa",
    title: TITLE,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:/i.test(url)) shell.openExternal(url);
    return { action: "deny" };
  });
  mainWindow.webContents.on("will-navigate", (event, url) => {
    if (appUrl && !url.startsWith(appUrl)) {
      event.preventDefault();
      if (/^https?:/i.test(url)) shell.openExternal(url);
    }
  });
  mainWindow.on("closed", () => {
    mainWindow = null;
  });
  return mainWindow;
}

function loadApp(win) {
  if (appUrl) win.loadURL(`${appUrl}/`);
}

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (!mainWindow) return;
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.focus();
  });

  app.whenReady().then(async () => {
    try {
      const web = webDir();
      if (!fs.existsSync(path.join(web, "index.html"))) {
        throw new Error(`Frontend není zbuilděný (${web}/index.html chybí). Spusť: make desktop-web`);
      }
      staticServer = await startServer(web, apiUrl());
      appUrl = `http://127.0.0.1:${staticServer.address().port}`;
      console.log(`Frontend: ${appUrl}  →  API: ${apiUrl()}`);
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err);
      dialog.showErrorBox("Aplikaci nelze spustit", detail);
      app.quit();
      return;
    }

    const win = createWindow();
    loadApp(win);

    app.on("activate", () => {
      if (BrowserWindow.getAllWindows().length === 0) loadApp(createWindow());
    });
  });

  app.on("window-all-closed", () => {
    if (process.platform !== "darwin") app.quit();
  });

  app.on("before-quit", () => {
    if (staticServer) staticServer.close();
  });
}
