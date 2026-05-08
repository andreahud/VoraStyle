import { useEffect, useState } from "react";
import api from "@/lib/api";
import SetCard from "@/components/SetCard";
import { Input } from "@/components/ui/input";
import { Search } from "lucide-react";

const CATS = ["all", "fashion", "interior", "design_elements"];

export default function Discover() {
  const [sets, setSets] = useState([]);
  const [cat, setCat] = useState("all");
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (cat !== "all") params.set("category", cat);
    if (q) params.set("q", q);
    const { data } = await api.get(`/sets?${params.toString()}`);
    setSets(data);
    setLoading(false);
  };

  useEffect(() => {
    const t = setTimeout(load, 200);
    return () => clearTimeout(t);
    // eslint-disable-next-line
  }, [cat, q]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-8 py-12">
      <div className="border-b border-[#E5E5E5] pb-8 mb-10">
        <div className="font-mono text-xs uppercase tracking-[0.3em] text-[#E03C31] mb-3">§ Discover</div>
        <h1 className="font-heading text-5xl sm:text-6xl tracking-tight">Sets from the community</h1>
        <p className="font-body text-[#595959] mt-3 max-w-xl">Browse curated moods. Click any set to view, like or remix.</p>

        <div className="mt-8 flex flex-col sm:flex-row gap-4 sm:items-center sm:justify-between">
          <div className="flex gap-2">
            {CATS.map((c) => (
              <button
                key={c}
                data-testid={`filter-${c}`}
                onClick={() => setCat(c)}
                className={`px-4 py-2 font-mono text-[10px] uppercase tracking-widest border ${cat === c ? "bg-[#1A1A1A] text-white border-[#1A1A1A]" : "bg-white text-[#1A1A1A] border-[#E5E5E5] hover:border-[#1A1A1A]"}`}
              >
                {c === "design_elements" ? "elements" : c === "interior" ? "home" : c}
              </button>
            ))}
          </div>
          <div className="relative max-w-sm w-full">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#595959]" />
            <Input
              data-testid="search-input"
              placeholder="Search sets, tags, descriptions"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              className="rounded-none border-[#E5E5E5] focus-visible:ring-0 focus-visible:border-[#1A1A1A] pl-10 py-5"
            />
          </div>
        </div>
      </div>

      {loading ? (
        <div className="font-mono text-xs uppercase tracking-widest text-[#595959]">Loading…</div>
      ) : sets.length === 0 ? (
        <div className="font-body text-[#595959] py-20 text-center" data-testid="discover-empty">No sets found. Be the first to create one.</div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6">
          {sets.map((s, i) => (
            <SetCard key={s.id} set={s} span={i % 7 === 0 ? "md:col-span-2 md:row-span-2" : ""} />
          ))}
        </div>
      )}
    </div>
  );
}
