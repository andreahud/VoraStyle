import { Link } from "react-router-dom";
import { useEffect, useState } from "react";
import api from "@/lib/api";
import SetCard from "@/components/SetCard";
import { Button } from "@/components/ui/button";
import { ArrowRight } from "lucide-react";

const HERO_IMG = "https://images.unsplash.com/photo-1766299233598-76fee044482e?w=1200";
const HERO_IMG_2 = "https://images.unsplash.com/photo-1547587091-f883cf8f0c12?w=900";
const HERO_IMG_3 = "https://images.unsplash.com/photo-1771591393474-1c32da40db7d?w=900";

export default function Landing() {
  const [sets, setSets] = useState([]);
  useEffect(() => {
    api.get("/sets?limit=8").then(({ data }) => setSets(data));
  }, []);

  return (
    <div className="bg-white text-[#1A1A1A]">
      {/* Hero */}
      <section className="relative max-w-7xl mx-auto px-4 sm:px-8 pt-10 sm:pt-20 pb-24">
        <div className="grid grid-cols-12 gap-6 items-end">
          <div className="col-span-12 md:col-span-7">
            <div className="font-mono text-xs uppercase tracking-[0.3em] text-[#E03C31] mb-6">
              ◇ Issue 001 — Curated by community
            </div>
            <h1 className="font-heading font-medium text-5xl sm:text-7xl lg:text-8xl tracking-tight leading-[0.95]">
              Compose<br />
              <span className="italic">moods</span>, not<br />
              just outfits.
            </h1>
            <p className="font-body text-lg text-[#595959] mt-8 max-w-md leading-relaxed">
              Moodly is the modern Polyvore — a creative canvas for fashion and interior sets, with a community of stylists, designers and dreamers.
            </p>
            <div className="flex gap-4 mt-10">
              <Link to="/register" data-testid="hero-cta-primary">
                <Button className="rounded-none bg-[#1A1A1A] hover:bg-[#333] text-white px-8 py-6 text-base font-body">
                  Start a Set <ArrowRight className="w-4 h-4 ml-2" />
                </Button>
              </Link>
              <Link to="/discover" data-testid="hero-cta-secondary">
                <Button variant="outline" className="rounded-none border-[#1A1A1A] text-[#1A1A1A] hover:bg-[#F5F5F3] px-8 py-6 text-base font-body">
                  Browse Feed
                </Button>
              </Link>
            </div>
          </div>

          <div className="col-span-12 md:col-span-5">
            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2 border border-[#E5E5E5] aspect-[4/5] overflow-hidden bg-[#F5F5F3]">
                <img src={HERO_IMG} alt="" className="w-full h-full object-cover" />
              </div>
              <div className="border border-[#E5E5E5] aspect-square overflow-hidden bg-[#F5F5F3]">
                <img src={HERO_IMG_2} alt="" className="w-full h-full object-cover" />
              </div>
              <div className="border border-[#E5E5E5] aspect-square overflow-hidden bg-[#F5F5F3]">
                <img src={HERO_IMG_3} alt="" className="w-full h-full object-cover" />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Stat strip */}
      <section className="border-t border-b border-[#E5E5E5] bg-[#F5F5F3]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 grid grid-cols-2 md:grid-cols-4 divide-x divide-[#E5E5E5]">
          {[
            ["12K+", "Active Curators"],
            ["180K", "Sets Published"],
            ["2.4M", "Products Clipped"],
            ["96", "Brand Partners"],
          ].map(([n, l]) => (
            <div key={l} className="px-6 py-10 text-center">
              <div className="font-heading text-3xl sm:text-4xl">{n}</div>
              <div className="font-mono text-[10px] uppercase tracking-[0.25em] text-[#595959] mt-2">{l}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Featured sets */}
      <section className="max-w-7xl mx-auto px-4 sm:px-8 py-24">
        <div className="flex items-end justify-between mb-12">
          <div>
            <div className="font-mono text-xs uppercase tracking-[0.3em] text-[#E03C31] mb-3">§ Trending</div>
            <h2 className="font-heading text-4xl sm:text-5xl tracking-tight">Sets curated this week</h2>
          </div>
          <Link to="/discover" className="hidden sm:block font-mono text-xs uppercase tracking-widest underline underline-offset-4">
            View all →
          </Link>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
          {sets.slice(0, 8).map((s) => <SetCard key={s.id} set={s} />)}
        </div>
      </section>

      {/* How it works */}
      <section className="border-t border-[#E5E5E5] bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 py-24 grid grid-cols-12 gap-8">
          <div className="col-span-12 md:col-span-4">
            <div className="font-mono text-xs uppercase tracking-[0.3em] text-[#E03C31] mb-3">⌗ Workflow</div>
            <h2 className="font-heading text-4xl tracking-tight">Three steps. One set.</h2>
          </div>
          {[
            ["01", "Clip", "Paste any product URL or upload images. Moodly extracts photo, brand, price."],
            ["02", "Compose", "Drag onto a sharp white canvas. Resize, rotate, layer. No grids, no rules."],
            ["03", "Publish", "Share your set with the community. Likes, comments, follows — all of it."],
          ].map(([n, t, d]) => (
            <div key={n} className="col-span-12 md:col-span-2.66 md:col-span-3 border-l border-[#1A1A1A] pl-6">
              <div className="font-mono text-[#E03C31] text-xs tracking-widest">{n}</div>
              <div className="font-heading text-2xl mt-3">{t}</div>
              <div className="font-body text-sm text-[#595959] mt-2 leading-relaxed">{d}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[#E5E5E5] bg-[#1A1A1A] text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 py-12 flex flex-col sm:flex-row items-start justify-between gap-6">
          <div>
            <div className="font-heading text-2xl">Moodly</div>
            <div className="font-mono text-[10px] uppercase tracking-[0.3em] text-white/60 mt-2">
              Editorial · Curated · Always</div>
          </div>
          <div className="flex gap-8 font-mono text-xs uppercase tracking-widest">
            <Link to="/discover">Discover</Link>
            <Link to="/pricing">Pricing</Link>
            <Link to="/register">Sign up</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
