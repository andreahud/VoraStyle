/* VoraStyle Clipper — background service worker
 * Responsibilities:
 *  - Register the context-menu items ("Clip image", "Clip page") on install
 *  - Handle context-menu clicks → call the VoraStyle backend
 *  - Read auth token + API base URL from chrome.storage.local (set by popup)
 *  - Show desktop notification on success/failure
 */

const DEFAULT_API = "https://curate-collective.preview.emergentagent.com";

async function getConfig() {
  const { vs_api, vs_token } = await chrome.storage.local.get(["vs_api", "vs_token"]);
  return { api: (vs_api || DEFAULT_API).replace(/\/$/, ""), token: vs_token || "" };
}

async function clipImage({ imageUrl, pageUrl, title, brand, price, category }) {
  const { api, token } = await getConfig();
  if (!token) {
    notify("VoraStyle", "Please sign in via the extension popup first.");
    chrome.action.openPopup?.();
    return;
  }
  try {
    const resp = await fetch(`${api}/api/products/clip-image`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${token}`,
      },
      body: JSON.stringify({
        image_url: imageUrl,
        source_url: pageUrl || "",
        title: title || "",
        brand: brand || "",
        price: price || "",
        category: category || "fashion",
      }),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    notify("Clipped to VoraStyle", `${data.title || "Item"} added to your library.`);
    return data;
  } catch (e) {
    notify("Clip failed", e.message || "Could not reach VoraStyle.");
  }
}

function notify(title, message) {
  chrome.notifications.create({
    type: "basic",
    iconUrl: "icons/icon128.png",
    title,
    message,
    priority: 1,
  });
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "vs-clip-image",
    title: "Clip image to VoraStyle",
    contexts: ["image"],
  });
  chrome.contextMenus.create({
    id: "vs-clip-page",
    title: "Clip this page to VoraStyle",
    contexts: ["page", "selection", "link"],
  });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  // Ask the content script for richer page metadata (og:title, og:price, etc.)
  let meta = {};
  try {
    const [{ result } = {}] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => {
        const get = (sel) => document.querySelector(sel)?.getAttribute("content");
        return {
          title: get("meta[property='og:title']") || document.title || "",
          brand: get("meta[property='og:site_name']") || "",
          price: get("meta[property='product:price:amount']") || get("meta[property='og:price:amount']") || "",
          ogImage: get("meta[property='og:image']") || "",
        };
      },
    });
    meta = result || {};
  } catch (_) { /* ignore */ }

  if (info.menuItemId === "vs-clip-image") {
    await clipImage({
      imageUrl: info.srcUrl,
      pageUrl: tab.url,
      title: meta.title,
      brand: meta.brand,
      price: meta.price,
    });
  } else if (info.menuItemId === "vs-clip-page") {
    if (meta.ogImage) {
      await clipImage({
        imageUrl: meta.ogImage,
        pageUrl: tab.url,
        title: meta.title,
        brand: meta.brand,
        price: meta.price,
      });
    } else {
      // Fall back to URL-based clipper which scrapes server-side
      const { api, token } = await getConfig();
      try {
        const r = await fetch(`${api}/api/products/clip`, {
          method: "POST",
          headers: { "Content-Type": "application/json", "Authorization": `Bearer ${token}` },
          body: JSON.stringify({ url: tab.url }),
        });
        const d = await r.json();
        if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
        notify("Clipped to VoraStyle", `${d.title || "Item"} added.`);
      } catch (e) {
        notify("Clip failed", e.message);
      }
    }
  }
});

// Allow popup or content script to trigger clips programmatically
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg?.type === "VS_CLIP_IMAGE") {
    clipImage(msg.payload).then(sendResponse);
    return true;
  }
});
