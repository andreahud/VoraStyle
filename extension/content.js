/* VoraStyle Clipper — content script
 * Adds a small floating "Clip to VoraStyle" button in the corner of every page.
 * Clicking it picks the best product image on the current page (largest <img>
 * or the og:image) and sends it to the backend via the background worker.
 * Shows an inline toast confirmation.
 */
(function () {
  if (window.__vorastyle_clipper_loaded) return;
  window.__vorastyle_clipper_loaded = true;

  const HOST_ID = "__vorastyle_clipper_host__";
  if (document.getElementById(HOST_ID)) return;

  const host = document.createElement("div");
  host.id = HOST_ID;
  host.style.cssText = "position:fixed;right:18px;bottom:18px;z-index:2147483646;font-family:'Outfit','Helvetica Neue',sans-serif";
  document.documentElement.appendChild(host);

  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = `
    <style>
      .btn{display:flex;align-items:center;gap:8px;padding:10px 14px;background:#1A1A1A;color:#fff;border:1px solid #1A1A1A;font:600 11px/1 'Outfit',sans-serif;letter-spacing:.18em;text-transform:uppercase;cursor:pointer;border-radius:0;box-shadow:0 4px 18px rgba(0,0,0,.18)}
      .btn:hover{background:#E03C31;border-color:#E03C31}
      .btn svg{width:14px;height:14px}
      .toast{position:fixed;right:18px;bottom:62px;padding:10px 14px;background:#fff;border:1px solid #1A1A1A;color:#1A1A1A;font:500 12px/1.4 'Outfit',sans-serif;max-width:260px;box-shadow:0 4px 18px rgba(0,0,0,.18)}
      .toast b{font-family:'Playfair Display',Georgia,serif;font-weight:600}
      .hidden{display:none}
    </style>
    <button class="btn" id="vs-clip-btn" title="Clip the main image of this page to VoraStyle">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 5v14M5 12h14"/></svg>
      Clip to VoraStyle
    </button>
    <div class="toast hidden" id="vs-toast"></div>
  `;

  const btn = root.getElementById("vs-clip-btn");
  const toast = root.getElementById("vs-toast");

  function showToast(html, ms = 2800) {
    toast.innerHTML = html;
    toast.classList.remove("hidden");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => toast.classList.add("hidden"), ms);
  }

  function pickBestImage() {
    // 1. og:image / twitter:image (canonical product image when retailers ship one)
    const og = document.querySelector('meta[property="og:image"]')?.content
            || document.querySelector('meta[name="twitter:image"]')?.content;
    if (og) return og;

    // 2. schema.org JSON-LD Product image
    try {
      for (const ld of document.querySelectorAll('script[type="application/ld+json"]')) {
        const d = JSON.parse(ld.textContent || "{}");
        const arr = Array.isArray(d) ? d : [d];
        for (const x of arr) {
          const t = x?.["@type"];
          if (t === "Product" || (Array.isArray(t) && t.includes("Product"))) {
            const img = Array.isArray(x.image) ? x.image[0] : x.image;
            if (typeof img === "string" && /^https?:/.test(img)) return img;
            if (img && typeof img === "object" && img.url) return img.url;
          }
        }
      }
    } catch (_) { /* ignore */ }

    // 3. Largest visible <img> on the page (skip icons/sprites smaller than 200²)
    const imgs = Array.from(document.images || []);
    let best = null, bestArea = 0;
    for (const img of imgs) {
      const rect = img.getBoundingClientRect();
      if (rect.width < 120 || rect.height < 120) continue;
      const w = img.naturalWidth || img.width || rect.width || 0;
      const h = img.naturalHeight || img.height || rect.height || 0;
      const a = w * h;
      if (a > bestArea && img.src && /^https?:/.test(img.src) && !img.src.includes("data:")) {
        // Prefer highest-res URL from srcset if present
        let url = img.currentSrc || img.src;
        if (img.srcset) {
          const candidates = img.srcset.split(",").map(s => s.trim());
          const last = candidates[candidates.length - 1]?.split(/\s+/)[0];
          if (last && /^https?:/.test(last)) url = last;
        }
        best = url; bestArea = a;
      }
    }
    return best || "";
  }

  function readMeta() {
    const get = (sel) => document.querySelector(sel)?.getAttribute("content");
    return {
      title: get('meta[property="og:title"]') || document.title || "",
      brand: get('meta[property="og:site_name"]') || "",
      price: get('meta[property="product:price:amount"]') || get('meta[property="og:price:amount"]') || "",
    };
  }

  btn.addEventListener("click", async () => {
    const imageUrl = pickBestImage();
    if (!imageUrl) {
      showToast(`<b>VoraStyle</b><br/>Couldn't find a product image on this page.`);
      return;
    }
    const meta = readMeta();
    showToast(`<b>Clipping…</b><br/>Sending to your VoraStyle library.`);
    chrome.runtime.sendMessage(
      { type: "VS_CLIP_IMAGE", payload: { imageUrl, pageUrl: location.href, ...meta } },
      (resp) => {
        if (chrome.runtime.lastError || !resp) {
          showToast(`<b>Clip failed</b><br/>Sign in via the extension popup.`);
          return;
        }
        showToast(`<b>Clipped ✓</b><br/>${resp.title || "Item"} added to your library.`);
      }
    );
  });
})();
