#!/usr/bin/env node
"use strict";

const fs = require("node:fs");
const net = require("node:net");
const path = require("node:path");
const os = require("node:os");
const { spawn } = require("node:child_process");

let chromium;
try {
  ({ chromium } = require("playwright"));
} catch (error) {
  console.error("缺少 Playwright，无法启动专用学习窗口。");
  console.error("请在 Codex 环境中运行，或安装依赖: npm install playwright");
  console.error(error && error.message ? error.message : String(error));
  process.exit(1);
}

const rootDir = __dirname;
const configPath = path.join(rootDir, "config.json");
const contentPath = path.join(rootDir, "extension", "content.js");
const cssPath = path.join(rootDir, "extension", "content.css");
const profileDir = path.join(os.homedir(), ".bilibili-study-mode-app-profile");
const defaultUrl = "https://www.bilibili.com/?bsm=launcher";
const preparedPages = new WeakSet();

const args = process.argv.slice(2);
const verify = args.includes("--verify");
const startUrl = args.find((arg) => /^https?:\/\//i.test(arg)) || defaultUrl;

main().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});

async function main() {
  const browserPath = findBrowser();
  if (!browserPath) {
    throw new Error("没有找到 Google Chrome / Microsoft Edge / Brave / Chromium。");
  }

  const config = readJson(configPath);
  const css = fs.readFileSync(cssPath, "utf8");

  if (!verify) {
    await runAppMode({ browserPath, config, css, startUrl });
    return;
  }

  const context = await chromium.launchPersistentContext(profileDir, {
    executablePath: browserPath,
    headless: false,
    viewport: null,
    args: ["--start-maximized", "--no-first-run"]
  });

  await installInitScripts(context, config, css);

  const page = context.pages()[0] || await context.newPage();

  const result = await verifyBehavior(page);
  await context.close();
  console.log(JSON.stringify(result, null, 2));
}

async function runAppMode({ browserPath, config, css, startUrl }) {
  const port = await findFreePort();
  const browserProcess = spawn(
    browserPath,
    [
      `--user-data-dir=${profileDir}`,
      `--remote-debugging-port=${port}`,
      `--app=${startUrl}`,
      "--no-first-run",
      "--new-window"
    ],
    {
      detached: true,
      stdio: ["ignore", "ignore", "pipe"]
    }
  );

  const stopBrowser = () => {
    if (!browserProcess.pid) {
      return;
    }
    try {
      process.kill(-browserProcess.pid, "SIGTERM");
    } catch {
      browserProcess.kill("SIGTERM");
    }
  };

  process.once("SIGINT", () => {
    stopBrowser();
    process.exit(130);
  });
  process.once("SIGTERM", () => {
    stopBrowser();
    process.exit(143);
  });

  browserProcess.stderr.on("data", (chunk) => {
    process.stderr.write(chunk);
  });

  await waitForDebugger(port);

  let announced = false;
  while (await isDebuggerAvailable(port)) {
    const browser = await chromium.connectOverCDP(`http://127.0.0.1:${port}`);
    const context = browser.contexts()[0];
    await installInitScripts(context, config, css);

    let appPage = null;
    context.on("page", (page) => {
      if (appPage && page !== appPage) {
        routePopupToApp(page, appPage, config, css).catch(() => {});
        return;
      }
      prepareLivePage(page, config, css).catch(() => {});
    });

    appPage = await waitForFirstPage(context);
    await prepareLivePage(appPage, config, css);
    appPage.on("popup", (page) => {
      routePopupToApp(page, appPage, config, css).catch(() => {});
    });

    for (const page of context.pages()) {
      if (page !== appPage) {
        routePopupToApp(page, appPage, config, css).catch(() => {});
      }
    }

    if (!announced) {
      console.log("Bilibili Study Mode 控制器已启动。");
      console.log("窗口模式: 真 App 精简窗口");
      console.log(`浏览器: ${browserPath}`);
      console.log(`学习配置: ${configPath}`);
      console.log(`专用浏览器配置: ${profileDir}`);
      console.log(`调试端口: ${port}`);
      announced = true;
    } else {
      console.log("调试连接已恢复，控制器重新接管学习窗口。");
    }

    await new Promise((resolve) => {
      browser.on("disconnected", resolve);
    });
    await sleep(1000);
  }
}

async function installInitScripts(context, config, css) {
  await context.addInitScript((injectedConfig) => {
    globalThis.BSM_DEFAULTS = injectedConfig;
  }, config);

  await context.addInitScript((injectedCss) => {
    const install = () => {
      if (document.getElementById("bsm-style")) {
        return;
      }
      const style = document.createElement("style");
      style.id = "bsm-style";
      style.textContent = injectedCss;
      (document.head || document.documentElement).appendChild(style);
    };

    if (document.documentElement) {
      install();
    } else {
      document.addEventListener("DOMContentLoaded", install, { once: true });
    }
  }, css);

  await context.addInitScript({ path: contentPath });
}

async function prepareLivePage(page, config, css) {
  if (preparedPages.has(page)) {
    await injectLivePage(page, config, css);
    return;
  }
  preparedPages.add(page);
  page.on("domcontentloaded", () => {
    injectLivePage(page, config, css).catch(() => {});
  });
  await injectLivePage(page, config, css);
}

async function injectLivePage(page, config, css) {
  if (page.isClosed()) {
    return;
  }
  await page.evaluate((injectedConfig) => {
    globalThis.BSM_DEFAULTS = injectedConfig;
  }, config).catch(() => {});
  await page.evaluate((injectedCss) => {
    const install = () => {
      let style = document.getElementById("bsm-style");
      if (!style) {
        style = document.createElement("style");
        style.id = "bsm-style";
        (document.head || document.documentElement).appendChild(style);
      }
      if (style.textContent !== injectedCss) {
        style.textContent = injectedCss;
      }
    };

    if (document.documentElement) {
      install();
    } else {
      document.addEventListener("DOMContentLoaded", install, { once: true });
    }
  }, css).catch(() => {});
  await page.addScriptTag({ path: contentPath }).catch(() => {});
}

async function routePopupToApp(page, appPage, config, css) {
  await prepareLivePage(page, config, css).catch(() => {});
  await waitForConcreteUrl(page);
  const url = page.url();
  if (!isBilibiliUrl(url)) {
    return;
  }
  if (!appPage.isClosed()) {
    await safeGoto(appPage, url);
  }
  if (!page.isClosed()) {
    await page.close().catch(() => {});
  }
}

async function waitForConcreteUrl(page) {
  if (page.url() !== "about:blank") {
    return;
  }
  await page
    .waitForURL((url) => String(url) !== "about:blank", { timeout: 5000 })
    .catch(() => {});
}

function isBilibiliUrl(value) {
  try {
    const url = new URL(value);
    return url.hostname === "bilibili.com" || url.hostname.endsWith(".bilibili.com");
  } catch {
    return false;
  }
}

async function waitForFirstPage(context) {
  const existing = context.pages()[0];
  if (existing) {
    return existing;
  }
  return context.waitForEvent("page", { timeout: 15000 });
}

async function verifyBehavior(page) {
  const result = {};

  await safeGoto(page, defaultUrl);
  await page.waitForSelector(".bsm-gate", { timeout: 15000 });
  result.homeGateTitle = await page.locator(".bsm-gate h1").innerText();
  result.homeGateCount = await page.locator(".bsm-gate").count();

  await safeGoto(page, "https://search.bilibili.com/all?keyword=%E5%A8%B1%E4%B9%90%E5%85%AB%E5%8D%A6");
  await page.waitForSelector(".bsm-gate", { timeout: 15000 });
  result.nonStudySearchBlocked = await page.locator(".bsm-gate").count();

  await safeGoto(page, "https://search.bilibili.com/all?keyword=%E8%AE%A1%E7%AE%97%E6%9C%BA%E7%BD%91%E7%BB%9C%20%E7%8E%8B%E9%81%93");
  await page.waitForTimeout(2000);
  result.studySearchGateCount = await page.locator(".bsm-gate").count();
  result.studySearchHtmlClass = await page.evaluate(() => document.documentElement.className);
  await page.screenshot({
    path: path.join(rootDir, "verification-home.png"),
    fullPage: true
  }).catch(() => {});

  return result;
}

async function safeGoto(page, url) {
  try {
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: 45000 });
  } catch (error) {
    if (!String(error && error.message).includes("ERR_ABORTED")) {
      throw error;
    }
    await page.waitForLoadState("domcontentloaded", { timeout: 15000 }).catch(() => {});
  }
}

function findFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      const port = address && typeof address === "object" ? address.port : 0;
      server.close(() => resolve(port));
    });
  });
}

async function waitForDebugger(port) {
  const deadline = Date.now() + 15000;
  while (Date.now() < deadline) {
    if (await isDebuggerAvailable(port)) {
      return;
    }
    await sleep(250);
  }
  throw new Error(`Chrome 调试端口没有启动: ${port}`);
}

async function isDebuggerAvailable(port) {
  try {
    const response = await fetch(`http://127.0.0.1:${port}/json/version`);
    return response.ok;
  } catch {
    return false;
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function readJson(file) {
  return JSON.parse(fs.readFileSync(file, "utf8"));
}

function findBrowser() {
  const candidates = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Chromium.app/Contents/MacOS/Chromium"
  ];
  return candidates.find((candidate) => fs.existsSync(candidate)) || "";
}
