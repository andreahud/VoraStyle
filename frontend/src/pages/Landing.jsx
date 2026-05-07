import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api, { resolveImageUrl } from "@/lib/api";
import SetCard from "@/components/SetCard";
import { Button } from "@/components/ui/button";
import { ArrowRight, Plus, Sparkles, MousePointer2, Link2 } from "lucide-react";

/* Demo canvas: floating product cutouts the visitor can drag around. */
function HeroCanvas({ products }) {
  const canvasRef = useRef(null);
  const [items, setItems] = useState([]);
  const drag = useRef(null);

  useEffect(() => {
    if (!products?.length) return;
    const picks = products.slice(0, 6);
    const layout = [
      { x: 30, y: 40, w: 170, h: 170, r: -6 },
      { x: 230, y: 20, w: 200, h: 200, r: 4 },
      { x: 460, y: 60, w: 160, h: 160, r: -3 },
      { x: 80, y: 240, w: 180, h: 180, r: 8 },
      { x: 290, y: 250, w: 160, h: 160, r: -4 },
      { x: 470, y: 270, w: 150, h: 150, r: 6 },
    ];
    setItems(picks.map((p, i) => ({
      id: `hi-${i}`, image_url: p.image_url, ...layout[i % layout.length], z: i + 1,
    })));
  }, [products]);

  const onDown = (e, id) => {
    const item = items.find((i) => i.id === id);
    const rect = canvasRef.current.getBoundingClientRect();
    drag.current = {
      id,
      offX: e.clientX - rect.left - item.x,
      offY: e.clientY - rect.top - item.y,
    };
    setItems((prev) => prev.map((i) => i.id === id ? { ...i, z: Math.max(...prev.map((p) => p.z)) + 1 } : i));
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };
  const onMove = (e) => {
    const d = drag.current; if (!d) return;
    const rect = canvasRef.current.getBoundingClientRect();
    setItems((prev) => prev.map((i) => i.id === d.id ? { ...i, x: e.clientX - rect.left - d.offX, y: e.clientY - rect.top - d.offY } : i));
  };
  const onUp = () => {
    drag.current = null;
    window.removeEventListener("mousemove", onMove);
    window.removeEventListener("mouseup", onUp);
  };

  return (
    <div
      ref={canvasRef}
      data-testid="hero-canvas"
      className="relative w-full bg-white border border-[#E5E5E5] overflow-hidden select-none"
      style={{
        height: 460,
        backgroundImage: "linear-gradient(#EBEBE8 1px, transparent 1px), linear-gradient(90deg, #EBEBE8 1px, transparent 1px)",
        backgroundSize: "24px 24px",
      }}
    >
      <div className="absolute top-3 left-3 right-3 flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.25em] text-[#595959] pointer-events-none">
        <span>◆ untitled set · drag me</span>
        <span className="text-[#E03C31]">● live</span>
      </div>
      {items.map((it) => (
        <div
          key={it.id}
          onMouseDown={(e) => onDown(e, it.id)}
          className="absolute cursor-grab active:cursor-grabbing"
          style={{
            left: it.x, top: it.y, width: it.w, height: it.h,
            transform: `rotate(${it.r}deg)`, zIndex: it.z,
          }}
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

  useEffect(() => {
    api.get("/sets?limit=8").then(({ data }) => setSets(data));
    api.get("/products?limit=12").then(({ data }) => setProducts(data));
  }, []);

  return (
    <div className="bg-white text-[#1A1A1A]">
      {/* Hero — canvas first */}
      <section className="max-w-7xl mx-auto px-4 sm:px-8 pt-8 sm:pt-14 pb-20">
        <div className="grid grid-cols-12 gap-8 items-center">
          <div className="col-span-12 lg:col-span-5">
            <div className="font-mono text-xs uppercase tracking-[0.3em] text-[#E03C31] mb-5 inline-flex items-center gap-2">
              <Sparkles className="w-3.5 h-3.5" /> Style + Space · Free forever
            </div>
            <h1 className="font-heading font-medium text-5xl sm:text-6xl lg:text-7xl tracking-tight leading-[0.98]">
              Style your<br /><span className="italic">wardrobe</span>.<br />
              Style your <span className="italic">space</span>.
            </h1>
            <p className="font-body text-base sm:text-lg text-[#595959] mt-6 max-w-md leading-relaxed">
              Moodly is the modern Polyvore — a free creative canvas for fashion <em>and</em> interior moodboards. Clip any product, drag it onto your canvas, share with the community.
            </p>
            <div className="flex flex-wrap gap-3 mt-8">
              <Button
                data-testid="hero-cta-primary"
                onClick={() => nav("/editor")}
                className="rounded-none bg-[#E03C31] hover:bg-[#C02F25] text-white px-7 py-6 text-base font-body"
              >
                <Plus className="w-4 h-4 mr-2" /> Start a Set
              </Button>
              <Link to="/products" data-testid="hero-cta-products">
                <Button variant="outline" className="rounded-none border-[#1A1A1A] text-[#1A1A1A] hover:bg-[#F5F5F3] px-7 py-6 text-base font-body">
                  <Link2 className="w-4 h-4 mr-2" /> Browse Products
                </Button>
              </Link>
              <Link to="/discover" data-testid="hero-cta-secondary" className="self-center font-mono text-xs uppercase tracking-widest underline underline-offset-4 ml-1">
                Or explore feed →
              </Link>
            </div>
            <div className="flex items-center gap-2 mt-6 font-mono text-[10px] uppercase tracking-[0.25em] text-[#595959]">
              <MousePointer2 className="w-3 h-3" /> Try the canvas — drag any item on the right.
            </div>
          </div>

          <div className="col-span-12 lg:col-span-7">
            <HeroCanvas products={products} />
            <div className="mt-3 grid grid-cols-3 sm:grid-cols-6 gap-2">
              {products.slice(0, 6).map((p) => (
                <Link key={p.id} to="/editor" data-testid={`hero-product-${p.id}`} className="group border border-[#E5E5E5] aspect-square bg-[#F5F5F3] overflow-hidden hover:border-[#1A1A1A] transition-colors">
                  <img src={resolveImageUrl(p.image_url)} alt="" className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" />
                </Link>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Workflow strip (compact) */}
      <section className="border-t border-b border-[#E5E5E5] bg-[#F5F5F3]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 py-10 grid grid-cols-1 md:grid-cols-3 gap-6">
          {[
            ["01", "Clip", "Paste any product URL — we extract the image, brand and price."],
            ["02", "Compose", "Drag onto your canvas. Resize, rotate, layer. No grids, no rules."],
            ["03", "Share", "Publish to the feed. Get likes, comments, followers — Polyvore-style."],
          ].map(([n, t, d]) => (
            <div key={n} className="flex gap-4 items-start">
              <div className="font-mono text-[#E03C31] text-xs tracking-widest pt-1.5">{n}</div>
              <div>
                <div className="font-heading text-2xl">{t}</div>
                <div className="font-body text-sm text-[#595959] mt-1 leading-relaxed">{d}</div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Dual focus — Style + Space */}
      <section className="border-t border-[#E5E5E5]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 py-20">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <div className="font-mono text-xs uppercase tracking-[0.3em] text-[#E03C31] mb-3">⊕ Two worlds, one canvas</div>
            <h2 className="font-heading text-4xl sm:text-5xl tracking-tight">Fashion <span className="italic">and</span> interior — equal billing.</h2>
            <p className="font-body text-[#595959] mt-4">Moodly was built for both. Switch with one click. Mix freely on the same canvas.</p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-0 border border-[#E5E5E5]">
            <div className="p-10 bg-white relative">
              <div className="font-mono text-[10px] uppercase tracking-[0.3em] text-[#E03C31]">A · Fashion</div>
              <h3 className="font-heading text-3xl sm:text-4xl mt-3">Wardrobe sets</h3>
              <p className="font-body text-[#595959] mt-3 text-sm leading-relaxed">Outfits, lookbooks, capsule wardrobes. Clip from any retailer, layer pieces, share looks.</p>
              <div className="grid grid-cols-3 gap-2 mt-6">
                {products.filter((p) => p.category === "fashion").slice(0, 3).map((p) => (
                  <div key={p.id} className="aspect-square bg-[#F5F5F3] border border-[#E5E5E5] overflow-hidden">
                    <img src={resolveImageUrl(p.image_url)} alt="" className="w-full h-full object-cover" />
                  </div>
                ))}
              </div>
              <Link to="/discover?category=fashion" data-testid="dual-fashion" className="font-mono text-xs uppercase tracking-widest underline underline-offset-4 mt-6 inline-block">Browse fashion sets →</Link>
            </div>
            <div className="p-10 bg-[#1A1A1A] text-white relative md:border-l border-[#E5E5E5]">
              <div className="font-mono text-[10px] uppercase tracking-[0.3em] text-[#E03C31]">B · Interior</div>
              <h3 className="font-heading text-3xl sm:text-4xl mt-3">Space moodboards</h3>
              <p className="font-body text-white/70 mt-3 text-sm leading-relaxed">Living rooms, kitchens, studio nooks. Source furniture, layer textures, design rooms before they exist.</p>
              <div className="grid grid-cols-3 gap-2 mt-6">
                {products.filter((p) => p.category === "interior").slice(0, 3).map((p) => (
                  <div key={p.id} className="aspect-square bg-white/10 border border-white/15 overflow-hidden">
                    <img src={resolveImageUrl(p.image_url)} alt="" className="w-full h-full object-cover" />
                  </div>
                ))}
              </div>
              <Link to="/discover?category=interior" data-testid="dual-interior" className="font-mono text-xs uppercase tracking-widest underline underline-offset-4 mt-6 inline-block text-white">Browse interior sets →</Link>
            </div>
          </div>
        </div>
      </section>

      {/* Featured sets */}
      <section className="max-w-7xl mx-auto px-4 sm:px-8 py-20">
        <div className="flex items-end justify-between mb-10">
          <div>
            <div className="font-mono text-xs uppercase tracking-[0.3em] text-[#E03C31] mb-3">§ Trending sets</div>
            <h2 className="font-heading text-4xl sm:text-5xl tracking-tight">Mood boards by the community</h2>
          </div>
          <Link to="/discover" className="hidden sm:block font-mono text-xs uppercase tracking-widest underline underline-offset-4">
            View all →
          </Link>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {sets.slice(0, 8).map((s) => <SetCard key={s.id} set={s} />)}
        </div>
      </section>

      {/* Product strip */}
      <section className="border-t border-[#E5E5E5]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 py-20">
          <div className="flex items-end justify-between mb-10">
            <div>
              <div className="font-mono text-xs uppercase tracking-[0.3em] text-[#E03C31] mb-3">⌗ Library</div>
              <h2 className="font-heading text-4xl sm:text-5xl tracking-tight">Clip from anywhere.<br /> Use in any set.</h2>
            </div>
            <Link to="/products" className="hidden sm:block font-mono text-xs uppercase tracking-widest underline underline-offset-4" data-testid="see-all-products">
              See library →
            </Link>
          </div>
          <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-6 gap-3">
            {products.slice(0, 12).map((p) => (
              <Link key={p.id} to="/editor" className="group border border-[#E5E5E5] bg-white">
                <div className="aspect-square bg-[#F5F5F3] overflow-hidden">
                  <img src={resolveImageUrl(p.image_url)} alt="" className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" />
                </div>
                <div className="p-2">
                  <div className="text-xs font-body truncate">{p.title}</div>
                  <div className="text-[10px] font-mono text-[#595959] uppercase tracking-wider truncate">{p.brand}</div>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Big CTA — free + tip jar */}
      <section className="bg-[#1A1A1A] text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 py-20 grid grid-cols-1 md:grid-cols-2 gap-10 items-center">
          <div>
            <div className="font-mono text-xs uppercase tracking-[0.3em] text-[#E03C31] mb-4">◇ Always free</div>
            <h2 className="font-heading text-4xl sm:text-6xl tracking-tight leading-[0.95]">
              Every feature.<br /> Every category.<br /><span className="italic">$0.</span>
            </h2>
            <p className="font-body text-white/70 mt-6 max-w-md">
              Moodly stays free. If it helps you create, drop a tip in the jar — that's how we keep the lights on.
            </p>
          </div>
          <div className="flex flex-col gap-3 max-w-sm">
            <Button onClick={() => nav("/register")} className="rounded-none bg-[#E03C31] hover:bg-[#C02F25] text-white py-7 text-base">
              Create free account <ArrowRight className="w-4 h-4 ml-2" />
            </Button>
            <Button onClick={() => nav("/editor")} variant="outline" className="rounded-none bg-transparent border-white text-white hover:bg-white hover:text-[#1A1A1A] py-7 text-base">
              Open canvas now
            </Button>
            <Button onClick={() => nav("/support")} data-testid="cta-tip" variant="outline" className="rounded-none bg-transparent border-[#E03C31] text-[#E03C31] hover:bg-[#E03C31] hover:text-white py-7 text-base">
              ☕ Tip the collective
            </Button>
            <div className="font-mono text-[10px] uppercase tracking-[0.3em] text-white/50 mt-2">
              No credit card · Membership tier coming later
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[#E5E5E5] bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 py-10 flex flex-col sm:flex-row items-start justify-between gap-6">
          <div>
            <div className="font-heading text-2xl">Moodly</div>
            <div className="font-mono text-[10px] uppercase tracking-[0.3em] text-[#595959] mt-2">
              Drag · Clip · Share
            </div>
          </div>
          <div className="flex gap-8 font-mono text-xs uppercase tracking-widest">
            <Link to="/discover">Discover</Link>
            <Link to="/products">Products</Link>
            <Link to="/support">Support</Link>
            <Link to="/register">Sign up</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
