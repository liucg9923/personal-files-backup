(function () {
  "use strict";

  if (globalThis.__BSM_CONTENT_INJECTED) {
    return;
  }
  globalThis.__BSM_CONTENT_INJECTED = true;

  const BUILT_IN_DEFAULTS = {
    strictKeywords: true,
    hideComments: true,
    hideDanmaku: true,
    hideHeaderNav: true,
    allowedTerms: ["汇编语言", "计算机网络", "数据库", "数据库系统", "编译原理"],
    quickLinks: [
      { title: "汇编语言", value: "汇编语言" },
      { title: "计算机网络", value: "计算机网络" },
      { title: "数据库", value: "数据库" },
      { title: "数据库系统", value: "数据库系统" },
      { title: "编译原理", value: "编译原理" }
    ]
  };
  const DEFAULTS = normalizeConfig(globalThis.BSM_DEFAULTS || BUILT_IN_DEFAULTS, BUILT_IN_DEFAULTS);
  const STORAGE_KEY = "bsmConfig";
  const LOCAL_STORAGE_KEY = "bsmLocalConfig";
  const TOOLBAR_COLLAPSED_KEY = "bsmToolbarCollapsed";
  const FORBIDDEN_PATHS = [
    /^\/v\/popular\b/,
    /^\/ranking\b/,
    /^\/anime\b/,
    /^\/bangumi\b/,
    /^\/movie\b/,
    /^\/tv\b/,
    /^\/guochuang\b/,
    /^\/variety\b/,
    /^\/documentary\b/,
    /^\/cinema\b/,
    /^\/manga\b/,
    /^\/blackboard\b/
  ];
  const DISTRACTION_TITLES = /相关推荐|热门推荐|综合热门|排行榜|直播推荐|广告|推广|活动|番剧推荐|接下来播放|猜你想看|更多视频/;

  let config = { ...DEFAULTS };
  let observer = null;
  let gateRendered = false;
  let cleanupQueued = false;

  whenDocumentElementReady((root) => {
    root.classList.add("bsm-active");
  });

  loadConfig().then((nextConfig) => {
    config = normalizeConfig(nextConfig);
    applyRouteClasses();
    enforceRoute();
    installSameWindowLinkGuards();
    installRouteChangeWatcher();
    installToolbarWhenReady();
    startCleanupLoop();
  });

  if (typeof chrome !== "undefined" && chrome.storage && chrome.storage.onChanged) {
    chrome.storage.onChanged.addListener((changes) => {
      if (changes[STORAGE_KEY]) {
        config = normalizeConfig(changes[STORAGE_KEY].newValue || DEFAULTS);
        applyRouteClasses();
        enforceRoute();
      }
    });
  }

  function loadConfig() {
    return new Promise((resolve) => {
      if (typeof chrome === "undefined" || !chrome.storage || !chrome.storage.sync) {
        resolve(readLocalConfig());
        return;
      }
      chrome.storage.sync.get({ [STORAGE_KEY]: DEFAULTS }, (items) => {
        resolve(items[STORAGE_KEY] || DEFAULTS);
      });
    });
  }

  function readLocalConfig() {
    try {
      const saved = JSON.parse(localStorage.getItem(LOCAL_STORAGE_KEY) || "null");
      return saved ? { ...DEFAULTS, ...saved } : DEFAULTS;
    } catch {
      return DEFAULTS;
    }
  }

  function saveConfig(nextConfig) {
    return new Promise((resolve) => {
      if (typeof chrome !== "undefined" && chrome.storage && chrome.storage.sync) {
        chrome.storage.sync.set({ [STORAGE_KEY]: nextConfig }, resolve);
        return;
      }
      localStorage.setItem(LOCAL_STORAGE_KEY, JSON.stringify(nextConfig));
      resolve();
    });
  }

  function normalizeConfig(value, fallback = DEFAULTS) {
    const source = value && typeof value === "object" ? value : {};
    const base = fallback && typeof fallback === "object" ? fallback : BUILT_IN_DEFAULTS;
    return {
      ...base,
      ...source,
      strictKeywords: "strictKeywords" in source ? Boolean(source.strictKeywords) : Boolean(base.strictKeywords),
      hideComments: "hideComments" in source ? Boolean(source.hideComments) : Boolean(base.hideComments),
      hideDanmaku: "hideDanmaku" in source ? Boolean(source.hideDanmaku) : Boolean(base.hideDanmaku),
      hideHeaderNav: "hideHeaderNav" in source ? Boolean(source.hideHeaderNav) : Boolean(base.hideHeaderNav),
      allowedTerms: Array.isArray(source.allowedTerms)
        ? source.allowedTerms.map((term) => String(term).trim()).filter(Boolean)
        : [...base.allowedTerms],
      quickLinks: Array.isArray(source.quickLinks)
        ? source.quickLinks
            .map((item) => ({
              title: String(item.title || "").trim(),
              value: String(item.value || "").trim()
            }))
            .filter((item) => item.title && item.value)
        : base.quickLinks.map((item) => ({ ...item }))
    };
  }

  function applyRouteClasses() {
    const root = document.documentElement;
    if (!root) {
      return;
    }
    root.classList.toggle("bsm-hide-comments", Boolean(config.hideComments));
    root.classList.toggle("bsm-hide-danmaku", Boolean(config.hideDanmaku));
    root.classList.toggle("bsm-hide-header-nav", Boolean(config.hideHeaderNav));
    root.classList.toggle("bsm-home", isHomePage() || isForbiddenPage());
    root.classList.toggle("bsm-watch", isWatchPage());
    root.classList.toggle("bsm-search", isSearchPage());
  }

  function enforceRoute() {
    if (isHomePage() || isForbiddenPage()) {
      renderGate(routeReason());
      return;
    }

    if (config.strictKeywords && isSearchPage()) {
      const query = getSearchQuery();
      if (query && !matchesAllowedTerm(query)) {
        renderGate(`已拦截非学习关键词: ${query}`);
      }
    }
  }

  function isHomePage() {
    return location.hostname === "www.bilibili.com" && (location.pathname === "/" || location.pathname === "");
  }

  function isForbiddenPage() {
    if (location.hostname === "live.bilibili.com" || location.hostname === "t.bilibili.com") {
      return true;
    }
    return location.hostname === "www.bilibili.com" && FORBIDDEN_PATHS.some((pattern) => pattern.test(location.pathname));
  }

  function isWatchPage() {
    return /\/(video|list|medialist\/play|cheese\/play|bangumi\/play)\b/.test(location.pathname);
  }

  function isSearchPage() {
    return location.hostname === "search.bilibili.com" || /^\/search\b/.test(location.pathname);
  }

  function routeReason() {
    const tag = new URL(location.href).searchParams.get("bsm");
    const messages = {
      home: "首页已替换为学习入口",
      popular: "热门页已拦截",
      ranking: "排行榜已拦截",
      dynamic: "动态页已拦截",
      live: "直播页已拦截",
      entertainment: "娱乐分区已拦截",
      launcher: "学习会话已启动"
    };
    return messages[tag] || "容易分心的入口已拦截";
  }

  function getSearchQuery() {
    const params = new URL(location.href).searchParams;
    return (params.get("keyword") || params.get("q") || "").trim();
  }

  function normalizeText(value) {
    return String(value || "").toLowerCase().replace(/\s+/g, "");
  }

  function matchesAllowedTerm(value) {
    const text = normalizeText(value);
    return config.allowedTerms.some((term) => text.includes(normalizeText(term)));
  }

  function toBilibiliUrl(value) {
    if (/^https?:\/\//i.test(value)) {
      return value;
    }
    return `https://search.bilibili.com/all?keyword=${encodeURIComponent(value)}`;
  }

  function isBilibiliNavigationUrl(value) {
    try {
      const url = new URL(value, location.href);
      return url.hostname === "bilibili.com" || url.hostname.endsWith(".bilibili.com");
    } catch {
      return false;
    }
  }

  function installSameWindowLinkGuards() {
    if (globalThis.__BSM_LINK_GUARDS_INSTALLED) {
      sanitizeBilibiliLinks();
      return;
    }
    globalThis.__BSM_LINK_GUARDS_INSTALLED = true;

    const originalOpen = window.open.bind(window);
    window.open = (url, target, features) => {
      if (url && isBilibiliNavigationUrl(url)) {
        location.href = new URL(url, location.href).href;
        return window;
      }
      return originalOpen(url, target, features);
    };

    document.addEventListener(
      "click",
      (event) => {
        if (event.defaultPrevented) {
          return;
        }
        const anchor = event.target && event.target.closest ? event.target.closest("a[href]") : null;
        if (!anchor || !isBilibiliNavigationUrl(anchor.href)) {
          return;
        }
        event.preventDefault();
        event.stopPropagation();
        location.href = anchor.href;
      },
      true
    );

    sanitizeBilibiliLinks();
  }

  function installRouteChangeWatcher() {
    if (globalThis.__BSM_ROUTE_WATCHER_INSTALLED) {
      return;
    }
    globalThis.__BSM_ROUTE_WATCHER_INSTALLED = true;

    const refresh = () => {
      window.setTimeout(() => {
        applyRouteClasses();
        enforceRoute();
        sanitizeBilibiliLinks();
      }, 60);
    };

    for (const method of ["pushState", "replaceState"]) {
      const original = history[method];
      if (typeof original !== "function") {
        continue;
      }
      history[method] = function (...args) {
        const result = original.apply(this, args);
        refresh();
        return result;
      };
    }

    window.addEventListener("popstate", refresh);
    window.addEventListener("hashchange", refresh);
  }

  function sanitizeBilibiliLinks() {
    if (!document.querySelectorAll) {
      return;
    }
    for (const anchor of document.querySelectorAll("a[href]")) {
      if (isBilibiliNavigationUrl(anchor.href)) {
        anchor.removeAttribute("target");
      }
    }
  }

  function renderGate(reason) {
    if (gateRendered) {
      return;
    }
    gateRendered = true;
    whenDocumentElementReady((root) => {
      root.classList.add("bsm-gate-page");
    });
    whenBodyReady(() => {
      document.title = "B站学习模式";
      document.body.innerHTML = "";
      const gate = document.createElement("main");
      gate.className = "bsm-gate";
      gate.innerHTML = `
        <div class="bsm-gate__brand">Bilibili Study Mode</div>
        <h1>B站只作为课堂入口</h1>
        <p class="bsm-gate__sub">推荐流、热门、排行、动态、直播已经被挡在外面。先搜课程，再进视频；视频页会保留播放器和分集，弱化相关推荐、评论和弹幕。</p>
        <section class="bsm-gate__panel">
          <div class="bsm-warning" data-warning></div>
          <form class="bsm-search-form" data-search-form>
            <input data-query autocomplete="off" value="计算机网络 王道 408" aria-label="课程关键词" />
            <button class="bsm-button" type="submit">搜课程</button>
          </form>
          <div class="bsm-link-grid" data-links></div>
          <p class="bsm-gate__hint">${escapeHtml(reason)}。关键词白名单开启时，只允许明显和计网学习相关的搜索；可以在设置里增删关键词和课程入口。</p>
          <button class="bsm-settings" type="button" data-options>设置关键词和课程入口</button>
        </section>
      `;
      document.body.appendChild(gate);

      const warning = gate.querySelector("[data-warning]");
      const input = gate.querySelector("[data-query]");
      const form = gate.querySelector("[data-search-form]");
      const links = gate.querySelector("[data-links]");
      const options = gate.querySelector("[data-options]");

      for (const link of config.quickLinks) {
        const anchor = document.createElement("a");
        anchor.className = "bsm-chip";
        anchor.href = toBilibiliUrl(link.value);
        anchor.textContent = link.title;
        links.appendChild(anchor);
      }

      form.addEventListener("submit", (event) => {
        event.preventDefault();
        const query = input.value.trim();
        if (!query) {
          showWarning(warning, "先输入一个明确的课程关键词。");
          return;
        }
        if (config.strictKeywords && !matchesAllowedTerm(query)) {
          showWarning(warning, `这个关键词不在学习白名单里: ${query}`);
          return;
        }
        location.href = toBilibiliUrl(query);
      });

      options.addEventListener("click", () => {
        if (typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.openOptionsPage) {
          chrome.runtime.openOptionsPage();
        } else {
          openSettingsPanel();
        }
      });
    });
  }

  function showWarning(node, message) {
    node.textContent = message;
    node.classList.add("is-visible");
  }

  function escapeHtml(value) {
    return String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function installToolbarWhenReady() {
    whenBodyReady(() => {
      if (gateRendered || document.querySelector(".bsm-toolbar")) {
        return;
      }
      const toolbar = document.createElement("aside");
      toolbar.className = "bsm-toolbar";
      toolbar.innerHTML = `
        <button type="button" class="bsm-toolbar__toggle" data-toolbar-toggle title="收起学习工具条">-</button>
        <span class="bsm-toolbar__label">学习模式</span>
        <form data-toolbar-form>
          <input data-toolbar-query autocomplete="off" placeholder="搜课程" aria-label="课程关键词" />
          <button type="submit">搜</button>
          <button type="button" data-toolbar-options title="设置">设</button>
        </form>
      `;
      document.body.appendChild(toolbar);

      const form = toolbar.querySelector("[data-toolbar-form]");
      const input = toolbar.querySelector("[data-toolbar-query]");
      const options = toolbar.querySelector("[data-toolbar-options]");
      const toggle = toolbar.querySelector("[data-toolbar-toggle]");
      const setCollapsed = (collapsed) => {
        toolbar.classList.toggle("is-collapsed", collapsed);
        toggle.textContent = collapsed ? "学" : "-";
        toggle.title = collapsed ? "展开学习工具条" : "收起学习工具条";
        toggle.setAttribute("aria-label", toggle.title);
        try {
          localStorage.setItem(TOOLBAR_COLLAPSED_KEY, collapsed ? "1" : "0");
        } catch {
          // Ignore storage failures on restricted browser pages.
        }
      };

      try {
        setCollapsed(localStorage.getItem(TOOLBAR_COLLAPSED_KEY) === "1");
      } catch {
        setCollapsed(false);
      }

      form.addEventListener("submit", (event) => {
        event.preventDefault();
        const query = input.value.trim();
        if (!query) {
          return;
        }
        if (config.strictKeywords && !matchesAllowedTerm(query)) {
          input.value = "";
          input.placeholder = "关键词不在白名单";
          return;
        }
        location.href = toBilibiliUrl(query);
      });

      options.addEventListener("click", () => {
        if (typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.openOptionsPage) {
          chrome.runtime.openOptionsPage();
        } else {
          openSettingsPanel();
        }
      });

      toggle.addEventListener("click", () => {
        setCollapsed(!toolbar.classList.contains("is-collapsed"));
      });

      input.addEventListener("focus", () => setCollapsed(false));
    });
  }

  function openSettingsPanel() {
    const existing = document.querySelector(".bsm-settings-overlay");
    if (existing) {
      existing.remove();
      return;
    }

    const overlay = document.createElement("div");
    overlay.className = "bsm-settings-overlay";
    overlay.innerHTML = `
      <section class="bsm-settings-dialog" role="dialog" aria-modal="true" aria-label="B站学习模式设置">
        <div class="bsm-settings-dialog__head">
          <h2>学习模式设置</h2>
          <button type="button" data-close aria-label="关闭">x</button>
        </div>
        <label class="bsm-check"><input data-strict type="checkbox" /> 只允许白名单关键词搜索</label>
        <label class="bsm-check"><input data-comments type="checkbox" /> 隐藏评论区</label>
        <label class="bsm-check"><input data-danmaku type="checkbox" /> 隐藏弹幕</label>
        <label class="bsm-check"><input data-nav type="checkbox" /> 隐藏顶部频道导航</label>
        <label class="bsm-field">
          <span>关键词白名单</span>
          <textarea data-terms spellcheck="false"></textarea>
        </label>
        <label class="bsm-field">
          <span>课程入口</span>
          <textarea data-links spellcheck="false"></textarea>
        </label>
        <div class="bsm-settings-dialog__actions">
          <button type="button" class="bsm-button" data-save>保存并刷新</button>
          <button type="button" class="bsm-settings" data-reset>恢复默认</button>
        </div>
        <p class="bsm-gate__hint">课程入口格式：标题 | 搜索词。每行一个。</p>
      </section>
    `;
    document.body.appendChild(overlay);

    const strict = overlay.querySelector("[data-strict]");
    const comments = overlay.querySelector("[data-comments]");
    const danmaku = overlay.querySelector("[data-danmaku]");
    const nav = overlay.querySelector("[data-nav]");
    const terms = overlay.querySelector("[data-terms]");
    const links = overlay.querySelector("[data-links]");

    fillSettingsForm({ strict, comments, danmaku, nav, terms, links }, config);

    overlay.querySelector("[data-close]").addEventListener("click", () => overlay.remove());
    overlay.addEventListener("click", (event) => {
      if (event.target === overlay) {
        overlay.remove();
      }
    });

    overlay.querySelector("[data-save]").addEventListener("click", async () => {
      const nextConfig = normalizeConfig({
        strictKeywords: strict.checked,
        hideComments: comments.checked,
        hideDanmaku: danmaku.checked,
        hideHeaderNav: nav.checked,
        allowedTerms: parseLines(terms.value),
        quickLinks: parseQuickLinks(links.value)
      });
      await saveConfig(nextConfig);
      location.reload();
    });

    overlay.querySelector("[data-reset]").addEventListener("click", async () => {
      localStorage.removeItem(LOCAL_STORAGE_KEY);
      await saveConfig(DEFAULTS);
      location.reload();
    });
  }

  function fillSettingsForm(fields, value) {
    fields.strict.checked = Boolean(value.strictKeywords);
    fields.comments.checked = Boolean(value.hideComments);
    fields.danmaku.checked = Boolean(value.hideDanmaku);
    fields.nav.checked = Boolean(value.hideHeaderNav);
    fields.terms.value = (value.allowedTerms || []).join("\n");
    fields.links.value = (value.quickLinks || []).map((item) => `${item.title} | ${item.value}`).join("\n");
  }

  function parseLines(value) {
    return String(value || "")
      .split(/\n+/)
      .map((line) => line.trim())
      .filter(Boolean);
  }

  function parseQuickLinks(value) {
    return parseLines(value)
      .map((line) => {
        const [title, ...rest] = line.split("|");
        return {
          title: String(title || "").trim(),
          value: rest.join("|").trim()
        };
      })
      .filter((item) => item.title && item.value);
  }

  function startCleanupLoop() {
    const run = () => {
      cleanupQueued = false;
      applyRouteClasses();
      sanitizeBilibiliLinks();
      if (config.hideComments) {
        hideCommentBlocks();
      }
      hideDistractingBlocks();
      if (config.hideDanmaku) {
        turnOffDanmaku();
      }
    };

    whenBodyReady(() => {
      run();
      observer = new MutationObserver(() => {
        if (!cleanupQueued) {
          cleanupQueued = true;
          window.setTimeout(run, 160);
        }
      });
      observer.observe(document.body, { childList: true, subtree: true });
    });

    window.addEventListener("pagehide", () => {
      if (observer) {
        observer.disconnect();
      }
    });
  }

  function hideDistractingBlocks() {
    if (!isWatchPage()) {
      return;
    }
    const headers = document.querySelectorAll("h2, h3, .title, .rec-title, .rank-title, .right-title");
    for (const header of headers) {
      const text = (header.textContent || "").trim();
      if (!DISTRACTION_TITLES.test(text)) {
        continue;
      }
      const block = header.closest(
        "#reco_list, .recommend-list-v1, .recommend-list, .right-container > div, .rec-list, .rank-list, .video-page-card-small"
      );
      if (block) {
        block.style.setProperty("display", "none", "important");
      }
    }
  }

  function hideCommentBlocks() {
    if (!isWatchPage()) {
      return;
    }
    const selectors = [
      "#comment",
      "#commentapp",
      "#comment-module",
      ".bili-comment",
      ".bili-comments",
      ".reply-warp",
      ".reply-container",
      ".reply-list",
      ".reply-box",
      ".reply-header",
      ".reply-notice",
      ".comment-container",
      ".comment-list",
      ".comment-area",
      ".comment-wrapper",
      ".comment-main",
      ".comment-send",
      ".comment-input",
      ".comment-m",
      ".m-comment",
      ".bb-comment",
      ".video-comment",
      ".video-comments",
      "bili-comments",
      "bili-comment",
      "[class*='Comment']",
      "[class*='comment']",
      "[class*='reply']",
      "[id*='comment']",
      "[id*='reply']"
    ];

    for (const selector of selectors) {
      for (const node of document.querySelectorAll(selector)) {
        hideNode(node);
      }
    }

    const markers = [];
    for (const node of document.querySelectorAll("body *")) {
      const text = (node.textContent || "").trim().replace(/\s+/g, " ");
      if (
        /^评论(?:\\s*\\d+)?(?:\\s+最热\\s+最新)?$/.test(text) ||
        text.includes("进来来和UP唠会嗑") ||
        text.includes("共") && text.includes("条回复") ||
        text.includes("最热") && text.includes("最新") && text.includes("评论")
      ) {
        markers.push(node);
      }
    }

    for (const marker of markers) {
      const block = findCommentBlock(marker);
      if (block) {
        hideNode(block);
      }
    }
  }

  function findCommentBlock(marker) {
    const candidates = [];
    let node = marker;
    for (let depth = 0; node && depth < 8; depth += 1) {
      candidates.push(node);
      node = node.parentElement;
    }

    const viewportHeight = Math.max(window.innerHeight || 0, 1);
    for (const candidate of candidates) {
      const rect = candidate.getBoundingClientRect();
      const text = (candidate.textContent || "").trim();
      if (
        rect.width > 260 &&
        rect.height > 40 &&
        rect.top > 80 &&
        rect.height < viewportHeight * 1.2 &&
        /评论|最热|最新|回复|UP/.test(text)
      ) {
        return candidate;
      }
    }
    return marker;
  }

  function hideNode(node) {
    if (!node || node === document.body || node === document.documentElement) {
      return;
    }
    node.style.setProperty("display", "none", "important");
    node.setAttribute("aria-hidden", "true");
  }

  function turnOffDanmaku() {
    const candidates = document.querySelectorAll(
      ".bpx-player-dm-switch input, .bilibili-player-video-danmaku-switch input, input[aria-label*='弹幕']"
    );
    for (const input of candidates) {
      if (input.checked) {
        input.click();
      }
    }
  }

  function whenBodyReady(callback) {
    if (document.body) {
      callback();
      return;
    }
    document.addEventListener("DOMContentLoaded", callback, { once: true });
  }

  function whenDocumentElementReady(callback) {
    if (document.documentElement) {
      callback(document.documentElement);
      return;
    }
    document.addEventListener(
      "DOMContentLoaded",
      () => {
        if (document.documentElement) {
          callback(document.documentElement);
        }
      },
      { once: true }
    );
  }
})();
