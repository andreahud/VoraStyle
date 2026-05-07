/* VoraStyle Clipper — popup logic.
 * Handles: sign-in (stores JWT in chrome.storage.local), session check,
 * sign-out, "Clip current page" trigger, library deep-link.
 */
const DEFAULT_API = "https://curate-collective.preview.emergentagent.com";

const $ = (id) => document.getElementById(id);
const signedOut = $("signed-out");
const signedIn = $("signed-in");

async function api(path, opts = {}) {
  const { vs_api } = await chrome.storage.local.get(["vs_api"]);
  const base = (vs_api || DEFAULT_API).replace(/\/$/, "");
  return fetch(base + path, opts);
}

async function init() {
  $("api").value = (await chrome.storage.local.get("vs_api")).vs_api || DEFAULT_API;
  $("docs").href = ((await chrome.storage.local.get("vs_api")).vs_api || DEFAULT_API) + "/support";

  const { vs_token, vs_user } = await chrome.storage.local.get(["vs_token", "vs_user"]);
  if (vs_token) {
    try {
      const r = await api("/api/auth/me", { headers: { Authorization: `Bearer ${vs_token}` } });
      if (r.ok) {
        const u = await r.json();
        showSignedIn(u);
        return;
      }
    } catch (_) {}
  }
  if (vs_user) showSignedIn(vs_user);
  else showSignedOut();
}

function showSignedOut() {
  signedOut.classList.remove("hidden");
  signedIn.classList.add("hidden");
}
function showSignedIn(user) {
  signedIn.classList.remove("hidden");
  signedOut.classList.add("hidden");
  $("hello").textContent = `@${user?.username || "you"}`;
  chrome.storage.local.set({ vs_user: user });
}

$("login-btn").addEventListener("click", async () => {
  $("login-err").textContent = "";
  const apiBase = $("api").value.trim() || DEFAULT_API;
  await chrome.storage.local.set({ vs_api: apiBase });
  try {
    const r = await fetch(`${apiBase.replace(/\/$/, "")}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: $("email").value.trim(), password: $("password").value }),
    });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || "Sign-in failed");
    await chrome.storage.local.set({ vs_token: d.token, vs_user: d.user });
    showSignedIn(d.user);
  } catch (e) {
    $("login-err").textContent = e.message;
  }
});

$("logout").addEventListener("click", async () => {
  await chrome.storage.local.remove(["vs_token", "vs_user"]);
  showSignedOut();
});

$("clip-page").addEventListener("click", async () => {
  $("status").textContent = "Clipping current page…";
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  // Pull the best image from the page using a one-off scripting call
  const [{ result } = {}] = await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    func: () => {
      const get = (s) => document.querySelector(s)?.content;
      const og = get('meta[property="og:image"]');
      let best = og || "";
      if (!best) {
        let area = 0;
        for (const img of document.images) {
          const a = (img.naturalWidth || 0) * (img.naturalHeight || 0);
          if (a > area && img.src.startsWith("http")) { best = img.src; area = a; }
        }
      }
      return {
        imageUrl: best,
        pageUrl: location.href,
        title: get('meta[property="og:title"]') || document.title || "",
        brand: get('meta[property="og:site_name"]') || "",
        price: get('meta[property="product:price:amount"]') || get('meta[property="og:price:amount"]') || "",
      };
    },
  });
  if (!result?.imageUrl) { $("status").textContent = "No image found on the page."; return; }
  chrome.runtime.sendMessage({ type: "VS_CLIP_IMAGE", payload: result }, (resp) => {
    $("status").textContent = resp ? `Clipped: ${resp.title || "Item"}` : "Failed";
  });
});

$("open-lib").addEventListener("click", async () => {
  const { vs_api } = await chrome.storage.local.get("vs_api");
  chrome.tabs.create({ url: `${(vs_api || DEFAULT_API).replace(/\/$/, "")}/products` });
});

init();
