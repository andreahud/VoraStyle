import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api, { resolveImageUrl } from "@/lib/api";
import SetCard from "@/components/SetCard";
import { Plus, Sparkles, Search, ArrowRight } from "lucide-react";

const CATS = ["all", "fashion", "interior"];

function MiniDemo({ products }) {
  const ref = useRef(null);
  const [items, setItems] = useState([]);
  const drag = useRef(null);

  useEffect(() => {
    if (!products?.length) return;
    const picks = products.slice(0, 5);
    const layout = [
      { x: 50, y: 60, w: 130, h: 130, r: -4 },
      { x: 200, y: 30, w: 160, h: 160, r: 3 },
      { x: 380, y: 70, w: 130, h: 130, r: -2 },
      { x: 100, y: 230, w: 150, h: 150, r: 5 },
      { x: 280, y: 220, w: 160, h: 160, r: -3 },
    ];
    setItems(picks.map((p, i) => ({ id: `d-${i}`, image_url: p.image_url, ...layout[i % layout.length], z: i + 1 })));
  }, [products]);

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
    <div ref={ref} className="relative w-full h-[420px] bg-white border border-[#EFEFEF] overflow-hidden select-none">
      <div className="absolute top-3 left-3 font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959]">◆ untitled set · drag me</div>
      <div className="absolute top-3 right-3 font-mono text-[10px] uppercase tracking-[0.2em] text-[#E03C31]">● live</div>
      {items.map((it) => (
        <div
          key={it.id}
          onMouseDown={(e) => onDown(e, it.id)}
          className="absolute cursor-grab active:cursor-grabbing"
          style={{ left: it.x, top: it.y, width: it.w, height: it.h, transform: `rotate(${it.r}deg)`, zIndex: it.z }}
        >
          <img src={resolveImageUrl(it.image_url)} alt="" draggable={false} className="w-full h-full object-contain pointer-events-none" />
        </div>
      ))}
    </div>
  );
}

export default function Landing() {
  const nav = useNavigate();
  const [sets, setSets] = useState([]);
  const [products, setProducts] = useState([]);
  const [cat, setCat] = useState("all");
  const [q, setQ] = useState("");

  useEffect(() => {
    api.get("/products?limit=8").then(({ data }) => setProducts(data));
  }, []);

  useEffect(() => {
    const params = new URLSearchParams();
    if (cat !== "all") params.set("category", cat);
    if (q) params.set("q", q);
    params.set("limit", "32");
    const t = setTimeout(() => api.get(`/sets?${params.toString()}`).then(({ data }) => setSets(data)), 200);
    return () => clearTimeout(t);
  }, [cat, q]);

  return (
    <div className="bg-[#FAFAFA] text-[#1A1A1A] min-h-screen">
      {/* Hero — slim & functional */}
      <section className="bg-white border-b border-[#EFEFEF]">
        <div className="max-w-[1400px] mx-auto px-6 pt-10 pb-12 grid grid-cols-12 gap-10 items-center">
          <div className="col-span-12 lg:col-span-5">
            <div className="font-mono text-[11px] uppercase tracking-[0.3em] text-[#E03C31] mb-4 inline-flex items-center gap-2">
              <Sparkles className="w-3 h-3" /> Polyvore, modernised · free forever
            </div>
            <h1 className="font-heading font-medium text-5xl sm:text-6xl tracking-tight leading-[0.98]">
              Make sets. <span className="italic">Style</span> your<br /> world.
            </h1>
            <p className="font-body text-[15px] text-[#595959] mt-5 max-w-md leading-relaxed">
              A free creative canvas for fashion <em>and</em> interior moodboards — with AI background removal, a web clipper, and a community feed.
            </p>
            <div className="flex flex-wrap gap-3 mt-7">
              <button
                data-testid="hero-cta-primary"
                onClick={() => nav("/editor")}
                className="inline-flex items-center gap-2 px-5 py-3 bg-[#1A1A1A] hover:bg-[#333] text-white font-mono text-[12px] uppercase tracking-[0.18em]"
              >
                <Plus className="w-3.5 h-3.5" /> Create a Set
              </button>
              <Link
                to="/products"
                data-testid="hero-cta-products"
                className="inline-flex items-center gap-2 px-5 py-3 border border-[#1A1A1A] hover:bg-[#1A1A1A] hover:text-white font-mono text-[12px] uppercase tracking-[0.18em] transition-colors"
              >
                Shop items <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
          <div className="col-span-12 lg:col-span-7">
            <MiniDemo products={products} />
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
                  data-testid={`feed-filter-${c}`}
                  onClick={() => setCat(c)}
                  className={`px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.2em] border ${cat === c ? "bg-[#1A1A1A] text-white border-[#1A1A1A]" : "bg-white text-[#1A1A1A] border-[#E5E5E5] hover:border-[#1A1A1A]"}`}
                >
                  {c}
                </button>
              ))}
            </div>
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
            <div className="font-mono text-[11px] uppercase tracking-[0.3em] text-[#E03C31] mb-3">◇ Always free</div>
            <h2 className="font-heading text-4xl sm:text-5xl tracking-tight leading-[1]">
              Every feature.<br /> Every category.<br /><span className="italic">$0.</span>
            </h2>
          </div>
          <div className="flex flex-col gap-3 max-w-sm">
            <button onClick={() => nav("/register")} className="px-5 py-4 bg-[#E03C31] hover:bg-[#C02F25] text-white font-mono text-[12px] uppercase tracking-[0.18em] inline-flex items-center justify-center gap-2">
              Create free account <ArrowRight className="w-3.5 h-3.5" />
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

      <footer className="bg-white border-t border-[#EFEFEF]">
        <div className="max-w-[1400px] mx-auto px-6 py-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="font-heading text-xl">Moodly</div>
          <div className="flex gap-6 font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959]">
            <Link to="/discover">Sets</Link>
            <Link to="/editor">Create</Link>
            <Link to="/products">Shop</Link>
            <Link to="/support">Tip</Link>
          </div>
          <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959]">
            © 2026 · Style + Space
          </div>
        </div>
      </footer>
    </div>
  );
}
