import { useEffect, useState } from "react";
import { X, Sparkles } from "lucide-react";

const STORAGE_KEY = "vs_beta_banner_dismissed_v1";

export default function BetaBanner() {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    try {
      if (localStorage.getItem(STORAGE_KEY) !== "1") setOpen(true);
    } catch {
      setOpen(true);
    }
  }, []);

  const dismiss = () => {
    setOpen(false);
    try { localStorage.setItem(STORAGE_KEY, "1"); } catch { /* ignore */ }
  };

  if (!open) return null;

  return (
    <div data-testid="beta-banner" className="bg-[#1A1A1A] text-white border-b border-black">
      <div className="max-w-[1400px] mx-auto px-6 py-2.5 flex items-center gap-4">
        <span className="hidden sm:inline-flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.25em] text-[#E03C31] shrink-0 border border-[#E03C31] px-2 py-0.5">
          <Sparkles className="w-3 h-3" /> Beta
        </span>
        <p className="flex-1 font-body text-[12.5px] sm:text-[13px] leading-snug text-white/85">
          <span className="sm:hidden font-mono text-[10px] uppercase tracking-[0.25em] text-[#E03C31] mr-2">◆ Beta —</span>
          VoraStyle is currently in <strong className="text-white">Beta</strong>. We're building this for the community — the more you clip and create, the more efficient and curated our library becomes <em className="text-white/70">for everyone</em>.
        </p>
        <button
          data-testid="beta-banner-close"
          onClick={dismiss}
          aria-label="Dismiss beta banner"
          className="shrink-0 w-7 h-7 flex items-center justify-center text-white/60 hover:text-white hover:bg-white/10 transition-colors"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
