import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api, { resolveImageUrl } from "@/lib/api";
import SetCard from "@/components/SetCard";
import BetaBanner from "@/components/BetaBanner";
import { Plus, Sparkles, Search, ArrowRight } from "lucide-react";

const CATS = ["all", "fashion", "interior", "design_elements"];

/* Curated hero example: a hand-picked, neutral, gallery-style collage that
 * bridges Fashion + Interior + a Design-Element scene. Soft linen palette,
 * no overlaps, designed to feel like a magazine spread. */
const CURATED_NEUTRAL = [
  // 1. Empty room scene — anchors the composition like a backdrop
  { src: "https://images.unsplash.com/photo-1616486338812-3dadae4b4ace?w=900&auto=format", x: 36,  y: 28,  w: 280, h: 380, label: "Linen room", fit: "cover", bg: "#F5F2EC" },
  // 2. Marble side table / vase
  { src: "https://images.unsplash.com/photo-1582582494705-f8ce0b0c24f0?w=600&auto=format", x: 348, y: 30,  w: 220, h: 180, label: "Ceramic vase", fit: "cover", bg: "#FFFFFF" },
  // 3. Camel coat / outerwear
  { src: "https://images.unsplash.com/photo-1551803091-e20673f15770?w=600&auto=format", x: 600, y: 30,  w: 200, h: 280, label: "Camel coat", fit: "cover", bg: "#FFFFFF" },
  // 4. Leather loafer
  { src: "https://images.unsplash.com/photo-1531310197839-ccf54634509e?w=600&auto=format", x: 348, y: 240, w: 200, h: 168, label: "Leather loafer", fit: "cover", bg: "#FFFFFF" },
  // 5. Open book / typography element
  { src: "https://images.unsplash.com/photo-1519682337058-a94d519337bc?w=600&auto=format", x: 600, y: 340, w: 200, h: 70,  label: "Editorial print", fit: "cover", bg: "#FFFFFF" },
];

function HeroCollage() {
  const ref = useRef(null);
  const [items, setItems] = useState(() => CURATED_NEUTRAL.map((it, i) => ({ ...it, id: `n-${i}`, z: i + 1 })));
  const drag = useRef(null);

  useEffect(() => () => {
    window.removeEventListener("mousemove", onMove);
    window.removeEventListener("mouseup", onUp);
  }, []); // eslint-disable-line

  const onDown = (e, id) => {
    const it = items.find((x) => x.id === id);
    const r = ref.current.getBoundingClientRect();
    drag.current = { id, ox: e.clientX - r.left - it.x, oy: e.clientY - r.top - it.y };
    setItems((p) => p.map((x) => x.id === id ? { ...x, z: Math.max(...p.map((q) => q.z)) + 1 } : x));
    window.addEventListener("mousemove", onMove); window.addEventListener("mouseup", onUp);
  };
  const onMove = (e) => {
    const d = drag.current; if (!d) return;
    const r = ref.current.getBoundingClientRect();
    setItems((p) => p.map((x) => x.id === d.id ? { ...x, x: e.clientX - r.left - d.ox, y: e.clientY - r.top - d.oy } : x));
  };
  const onUp = () => { drag.current = null; window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };

  return (
    <div className="relative" data-testid="hero-collage">
      {/* Minimal "live · drag" hint, no colour ticker */}
      <div className="flex items-center justify-end mb-3">
        <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#E03C31]">● live · drag</div>
      </div>

      <div
        ref={ref}
        className="relative w-full h-[440px] bg-[#FAF8F5] border border-[#1A1A1A] overflow-hidden select-none"
      >
        {/* Soft hairlines — gallery grid */}
        <div className="absolute top-0 bottom-0 left-1/3 w-px bg-[#1A1A1A]/[0.05] pointer-events-none" />
        <div className="absolute top-0 bottom-0 left-2/3 w-px bg-[#1A1A1A]/[0.05] pointer-events-none" />

        {items.map((it) => (
          <div
            key={it.id}
            data-testid={`hero-item-${it.id}`}
            onMouseDown={(e) => onDown(e, it.id)}
            className="absolute cursor-grab active:cursor-grabbing"
            style={{
              left: it.x, top: it.y, width: it.w, height: it.h, zIndex: it.z,
              background: it.bg,
              boxShadow: "0 1px 8px rgba(0,0,0,0.05)",
            }}
          >
            <img
              src={it.src}
              alt={it.label}
              draggable={false}
              onError={(e) => {
                // Calm linen fallback so a broken image still looks editorial
                e.currentTarget.style.display = "none";
                const parent = e.currentTarget.parentElement;
                if (parent) {
                  Object.assign(parent.style, {
                    background: "#F5F2EC", color: "#1A1A1A",
                    fontFamily: "'JetBrains Mono', monospace",
                    fontSize: "10px", letterSpacing: "0.2em",
                    textTransform: "uppercase",
                    display: "flex", alignItems: "center", justifyContent: "center",
                    textAlign: "center", padding: "12px",
                  });
                  parent.textContent = it.label;
                }
              }}
              className="w-full h-full pointer-events-none"
              style={{ objectFit: it.fit }}
            />
          </div>
        ))}
      </div>

      {/* Caption — minimalist, no colour-name title */}
      <div className="mt-4 flex items-end justify-between gap-4">
        <div>
          <div className="font-heading text-[18px] leading-tight">Soft Start to the Weekend</div>
          <div className="font-mono text-[9px] uppercase tracking-[0.25em] text-[#595959] mt-1">
            Fashion + Interior · 5 items · By @vorastyle_studio
          </div>
        </div>
        <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959] text-right">
          ♥ 1,284 · 84 saves
        </div>
      </div>
    </div>
  );
}

export default function Landing() {
  const nav = useNavigate();
  const [sets, setSets] = useState([]);
  const [products, setProducts] = useState([]);
  const [cat, setCat] = useState("all");
  const [q, setQ] = useState("");
  const [sub, setSub] = useState("all");

  useEffect(() => {
    let cancelled = false;
    const fetchProducts = async (retry = 0) => {
      try {
        const { data } = await api.get("/products?limit=8");
        if (!cancelled) setProducts(data || []);
      } catch (e) {
        if (!cancelled && retry < 2) setTimeout(() => fetchProducts(retry + 1), 600 * (retry + 1));
      }
    };
    fetchProducts();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => { setSub("all"); }, [cat]);

  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams();
    if (cat !== "all") params.set("category", cat);
    if (sub !== "all") params.set("subcategory", sub);
    if (q) params.set("q", q);
    params.set("limit", "32");
    const fetchSets = async (retry = 0) => {
      try {
        const { data } = await api.get(`/sets?${params.toString()}`);
        if (!cancelled) setSets(data || []);
      } catch (e) {
        if (!cancelled && retry < 2) setTimeout(() => fetchSets(retry + 1), 600 * (retry + 1));
      }
    };
    const t = setTimeout(fetchSets, 200);
    return () => { cancelled = true; clearTimeout(t); };
  }, [cat, sub, q]);

  return (
    <div className="bg-[#FAFAFA] text-[#1A1A1A] min-h-screen">
      <BetaBanner />
      {/* Hero — slim & functional */}
      <section className="bg-white border-b border-[#EFEFEF]">
        <div className="max-w-[1400px] mx-auto px-6 pt-10 pb-12 grid grid-cols-12 gap-10 items-center">
          <div className="col-span-12 lg:col-span-5 text-center lg:text-left">
            <div className="font-mono text-[11px] uppercase tracking-[0.3em] text-[#E03C31] mb-4 inline-flex items-center gap-2">
              <Sparkles className="w-3 h-3" /> Creative Curation Collective
            </div>
            {/* Brand wordmark — front-and-center above the slogan */}
            <div className="flex items-baseline justify-center lg:justify-start gap-2 mb-5" data-testid="hero-brand">
              <span className="font-heading text-7xl sm:text-8xl tracking-tight leading-none">VoraStyle</span>
              <span className="font-mono text-[10px] uppercase tracking-[0.25em] text-[#E03C31] border border-[#E03C31] px-1.5 py-[2px] leading-none translate-y-[-12px]">Beta</span>
            </div>
            <h1 data-testid="hero-slogan" className="font-heading font-medium tracking-tight leading-[1.15]">
              <span className="block text-2xl sm:text-3xl">Create style. Curate space.</span>
              <span className="block text-2xl sm:text-3xl mt-1">Be a part of the <span className="italic">collective</span>.</span>
            </h1>
            <p className="font-body text-[15px] text-[#595959] mt-5 max-w-md mx-auto lg:mx-0 leading-relaxed">
              VoraStyle is a free creative canvas for fashion <em>and</em> interior moodboards — with AI background removal, a web clipper, and a community feed. The modernised Polyvore, built for the way curators actually work.
            </p>
            <div className="flex flex-wrap justify-center lg:justify-start gap-3 mt-7">
              <button
                data-testid="hero-cta-primary"
                onClick={() => nav("/editor")}
                className="inline-flex items-center gap-2 px-6 py-3.5 bg-[#E03C31] hover:bg-[#C02F25] text-white font-mono text-[12px] uppercase tracking-[0.18em]"
              >
                <Plus className="w-3.5 h-3.5" /> Create a Set
              </button>
              <Link
                to="/products"
                data-testid="hero-cta-products"
                className="inline-flex items-center gap-2 px-6 py-3.5 border border-[#1A1A1A] hover:bg-[#1A1A1A] hover:text-white font-mono text-[12px] uppercase tracking-[0.18em] transition-colors"
              >
                Shop items <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
          <div className="col-span-12 lg:col-span-7">
            <HeroCollage />
          </div>
        </div>
      </section>

      {/* Feed — Polyvore mosaic grid */}
      <section className="max-w-[1400px] mx-auto px-6 py-12">
        <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4 mb-8">
          <div>
            <div className="font-mono text-[11px] uppercase tracking-[0.3em] text-[#E03C31] mb-2">§ Latest sets</div>
            <h2 className="font-heading text-4xl tracking-tight">Sets from the community</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex gap-1">
              {CATS.map((c) => (
                <button
                  key={c}
                  type="button"
                  data-testid={`feed-filter-${c}`}
                  onClick={() => setCat(c)}
                  className={`px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.2em] border cursor-pointer transition-colors ${cat === c ? "bg-[#1A1A1A] text-white border-[#1A1A1A]" : "bg-white text-[#1A1A1A] border-[#E5E5E5] hover:border-[#1A1A1A]"}`}
                >
                  {c === "design_elements" ? "elements" : c === "interior" ? "home" : c}
                </button>
              ))}
            </div>
            {/* Sub-cat chips appear when a top-level filter is active */}
            {cat !== "all" && (
              <div className="flex gap-1 flex-wrap" data-testid="feed-subcat-row">
                {[{ value: "all", label: "all" }, ...((cat === "fashion" ? [
                  { value: "women", label: "women" }, { value: "men", label: "men" }, { value: "dresses", label: "dresses" },
                  { value: "outerwear", label: "outerwear" }, { value: "shoes", label: "shoes" }, { value: "bags", label: "bags" },
                  { value: "jewelry", label: "jewelry" }, { value: "accessories", label: "accessories" },
                ] : cat === "interior" ? [
                  { value: "furniture", label: "furniture" }, { value: "lighting", label: "lighting" },
                  { value: "decor", label: "decor" }, { value: "art", label: "art" },
                  { value: "rugs", label: "rugs" }, { value: "kitchen", label: "kitchen" },
                ] : [
                  { value: "scenes", label: "scenes" }, { value: "typography", label: "typography" },
                  { value: "frames_borders", label: "frames" }, { value: "shapes", label: "shapes" },
                ]))].map((s) => (
                  <button
                    key={s.value}
                    type="button"
                    data-testid={`feed-sub-${s.value}`}
                    onClick={() => setSub(s.value)}
                    className={`px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.18em] border cursor-pointer transition-colors ${sub === s.value ? "bg-[#E03C31] text-white border-[#E03C31]" : "bg-white text-[#595959] border-[#E5E5E5] hover:border-[#E03C31] hover:text-[#E03C31]"}`}
                  >
                    {s.label}
                  </button>
                ))}
              </div>
            )}
            <div className="relative">
              <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-[#595959]" />
              <input
                data-testid="feed-search"
                placeholder="Search sets, tags…"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                className="w-56 border border-[#E5E5E5] bg-white pl-8 pr-3 py-1.5 text-sm font-body focus:outline-none focus:border-[#1A1A1A]"
              />
            </div>
          </div>
        </div>

        {sets.length === 0 ? (
          <div className="text-[#595959] py-20 text-center font-body">No sets found.</div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-5">
            {sets.map((s) => <SetCard key={s.id} set={s} />)}
          </div>
        )}
      </section>

      {/* Three-step workflow strip */}
      <section className="bg-white border-y border-[#EFEFEF]">
        <div className="max-w-[1400px] mx-auto px-6 py-14 grid grid-cols-1 md:grid-cols-3 gap-8">
          {[
            ["01", "Clip", "Paste any product URL — image, brand and price extracted."],
            ["02", "Compose", "Drag onto the canvas. AI cutouts. Layer, flip, rotate."],
            ["03", "Share", "Publish. Likes, comments, follows — Polyvore-style."],
          ].map(([n, t, d]) => (
            <div key={n} className="flex gap-4 items-start">
              <div className="font-mono text-[#E03C31] text-[11px] tracking-[0.2em] pt-1">{n}</div>
              <div>
                <div className="font-heading text-2xl">{t}</div>
                <div className="font-body text-sm text-[#595959] mt-1 leading-relaxed">{d}</div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Big CTA */}
      <section className="bg-[#1A1A1A] text-white">
        <div className="max-w-[1400px] mx-auto px-6 py-16 grid grid-cols-1 md:grid-cols-2 gap-10 items-center">
          <div>
            <div className="font-mono text-[11px] uppercase tracking-[0.3em] text-[#E03C31] mb-3">◇ The Collective</div>
            <h2 className="font-heading text-4xl sm:text-5xl tracking-tight leading-[1]">
              Curate the<br /> world the way<br /><span className="italic">you see it.</span>
            </h2>
            <p className="font-body text-sm text-white/60 mt-5 max-w-md leading-relaxed">
              An open community of curators building beautiful sets together. Bring your eye, share your edits, find your people.
            </p>
          </div>
          <div className="flex flex-col gap-3 max-w-sm">
            <button onClick={() => nav("/register")} data-testid="cta-join" className="px-5 py-4 bg-[#E03C31] hover:bg-[#C02F25] text-white font-mono text-[12px] uppercase tracking-[0.18em] inline-flex items-center justify-center gap-2">
              Join the collective <ArrowRight className="w-3.5 h-3.5" />
            </button>
            <button onClick={() => nav("/editor")} className="px-5 py-4 bg-transparent border border-white text-white hover:bg-white hover:text-[#1A1A1A] font-mono text-[12px] uppercase tracking-[0.18em] transition-colors">
              Open canvas
            </button>
            <button onClick={() => nav("/support")} data-testid="cta-tip" className="px-5 py-4 bg-transparent border border-[#E03C31] text-[#E03C31] hover:bg-[#E03C31] hover:text-white font-mono text-[12px] uppercase tracking-[0.18em] inline-flex items-center justify-center gap-2 transition-colors">
              ☕ Tip the collective
            </button>
          </div>
        </div>
      </section>

    </div>
  );
}
