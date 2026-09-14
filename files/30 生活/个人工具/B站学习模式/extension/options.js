(function () {
  "use strict";

  const DEFAULTS = globalThis.BSM_DEFAULTS;
  const STORAGE_KEY = "bsmConfig";
  const fields = {
    strictKeywords: document.getElementById("strictKeywords"),
    hideComments: document.getElementById("hideComments"),
    hideDanmaku: document.getElementById("hideDanmaku"),
    hideHeaderNav: document.getElementById("hideHeaderNav"),
    allowedTerms: document.getElementById("allowedTerms"),
    quickLinks: document.getElementById("quickLinks"),
    save: document.getElementById("save"),
    reset: document.getElementById("reset"),
    status: document.getElementById("status")
  };

  load();

  fields.save.addEventListener("click", () => {
    const nextConfig = {
      strictKeywords: fields.strictKeywords.checked,
      hideComments: fields.hideComments.checked,
      hideDanmaku: fields.hideDanmaku.checked,
      hideHeaderNav: fields.hideHeaderNav.checked,
      allowedTerms: parseLines(fields.allowedTerms.value),
      quickLinks: parseQuickLinks(fields.quickLinks.value)
    };
    chrome.storage.sync.set({ [STORAGE_KEY]: nextConfig }, () => {
      setStatus("已保存");
    });
  });

  fields.reset.addEventListener("click", () => {
    chrome.storage.sync.set({ [STORAGE_KEY]: DEFAULTS }, () => {
      render(DEFAULTS);
      setStatus("已恢复默认");
    });
  });

  function load() {
    chrome.storage.sync.get({ [STORAGE_KEY]: DEFAULTS }, (items) => {
      render({ ...DEFAULTS, ...(items[STORAGE_KEY] || {}) });
    });
  }

  function render(config) {
    fields.strictKeywords.checked = Boolean(config.strictKeywords);
    fields.hideComments.checked = Boolean(config.hideComments);
    fields.hideDanmaku.checked = Boolean(config.hideDanmaku);
    fields.hideHeaderNav.checked = Boolean(config.hideHeaderNav);
    fields.allowedTerms.value = (config.allowedTerms || []).join("\n");
    fields.quickLinks.value = (config.quickLinks || [])
      .map((item) => `${item.title} | ${item.value}`)
      .join("\n");
  }

  function parseLines(value) {
    return value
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

  function setStatus(message) {
    fields.status.textContent = message;
    window.setTimeout(() => {
      fields.status.textContent = "";
    }, 1800);
  }
})();
