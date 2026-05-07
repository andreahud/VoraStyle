/* VoraStyle Clipper — popup logic v0.2
 * Adds: live taxonomy fetch + default category/subcategory selectors that are
 * persisted in chrome.storage and applied to every clip the extension makes.
 */
const DEFAULT_API = "https://vorastyle.com";

const $ = (id) => document.getElementById(id);
const signedOut = $("signed-out");
const signedIn = $("signed-in");

async function getApi() {
  return ((await chrome.storage.local.get("vs_api")).vs_api || DEFAULT_API).replace(/\/$/, "");
}

async function fetchTaxonomy() {
  try {
    const r = await fetch(`${await getApi()}/api/categories`);
    if (!r.ok) throw new Error("taxonomy");
    return await r.json();
  } catch {
    return null;
  }
}

async function populateCategorySelectors() {
  const tax = await fetchTaxonomy();
  if (!tax) return;
  const catSel = $("default-category");
  const subSel = $("default-subcategory");
  catSel.innerHTML = tax.categories.map(c => `<option value="${c.value}">${c.label}</option>`).join("");

  const { vs_default_cat, vs_default_sub } = await chrome.storage.local.get(["vs_default_cat", "vs_default_sub"]);
  if (vs_default_cat) catSel.value = vs_default_cat;

  const fillSubs = () => {
    const c = catSel.value;
    const subs = tax.subcategories[c] || [];
    subSel.innerHTML = '<option value="">— None —</option>' + subs.map(s => `<option value="${s.value}">${s.label}</option>`).join("");
    if (vs_default_sub && subs.some(s => s.value === vs_default_sub)) subSel.value = vs_default_sub;
  };
  fillSubs();

  catSel.addEventListener("change", async () => {
    fillSubs();
    await chrome.storage.local.set({ vs_default_cat: catSel.value, vs_default_sub: "" });
  });
  subSel.addEventListener("change", async () => {
    await chrome.storage.local.set({ vs_default_sub: subSel.value });
  });
}

async function init() {
  $("api").value = (await chrome.storage.local.get("vs_api")).vs_api || DEFAULT_API;
  $("docs").href = (await getApi()) + "/clipper";

  const { vs_token, vs_user } = await chrome.storage.local.get(["vs_token", "vs_user"]);
  if (vs_token) {
    try {
      const r = await fetch(`${await getApi()}/api/auth/me`, { headers: { Authorization: `Bearer ${vs_token}` } });
      if (r.ok) { showSignedIn(await r.json()); return; }
    } catch (_) {}
  }
  if (vs_user) showSignedIn(vs_user);
  else showSignedOut();
}

function showSignedOut() {
  signedOut.classList.remove("hidden");
  signedIn.classList.add("hidden");
}
async function showSignedIn(user) {
  signedIn.classList.remove("hidden");
  signedOut.classList.add("hidden");
  $("hello").textContent = `@${user?.username || "you"}`;
  await chrome.storage.local.set({ vs_user: user });
  populateCategorySelectors();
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
  const [{ result } = {}] = await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    func: () => {
      // Pull the highest-resolution candidate from <meta og:image>, schema.org Product,
      // <link rel="image_src">, or the largest DOM <img>.
      const get = (s) => document.querySelector(s)?.content;
      let best = get('meta[property="og:image"]') || get('meta[name="twitter:image"]') || "";
      // schema.org JSON-LD
      if (!best) {
        const ld = document.querySelector('script[type="application/ld+json"]');
        try {
          const d = ld && JSON.parse(ld.textContent || "{}");
          const arr = Array.isArray(d) ? d : [d];
          for (const x of arr) {
            const t = x?.["@type"];
            if (t === "Product" || (Array.isArray(t) && t.includes("Product"))) {
              best = (Array.isArray(x.image) ? x.image[0] : x.image) || best;
              break;
            }
          }
        } catch {}
      }
      if (!best) {
        let area = 0;
        for (const img of document.images) {
          if (!img.src.startsWith("http")) continue;
          const w = img.naturalWidth || img.width || 0;
          const h = img.naturalHeight || img.height || 0;
          if (w < 120 || h < 120) continue; // skip icons/sprites
          const a = w * h;
          if (a > area) { best = img.src; area = a; }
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
  if (!result?.imageUrl) { $("status").textContent = "No suitable product image found on this page."; return; }
  chrome.runtime.sendMessage({ type: "VS_CLIP_IMAGE", payload: result }, (resp) => {
    $("status").textContent = resp ? `Clipped: ${resp.title || "Item"}` : "Failed";
  });
});

$("open-lib").addEventListener("click", async () => {
  chrome.tabs.create({ url: `${await getApi()}/products` });
});

init();
