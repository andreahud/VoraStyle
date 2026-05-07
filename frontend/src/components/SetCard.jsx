import { Link } from "react-router-dom";
import { resolveImageUrl } from "@/lib/api";
import { Heart, MessageCircle } from "lucide-react";

export default function SetCard({ set, span = "" }) {
  const cover = set.cover_image || set.items?.[0]?.image_url;
  return (
    <Link
      data-testid={`set-card-${set.id}`}
      to={`/sets/${set.id}`}
      className={`group relative block border border-[#E5E5E5] bg-white overflow-hidden ${span}`}
    >
      <div className="aspect-[4/5] w-full bg-[#F5F5F3] overflow-hidden">
        {cover && (
          <img
            src={resolveImageUrl(cover)}
            alt={set.title}
            className="w-full h-full object-cover transition-transform duration-700 ease-out group-hover:scale-105"
          />
        )}
      </div>
      <div className="p-4 flex items-center justify-between">
        <div className="min-w-0">
          <div className="font-heading text-lg leading-snug truncate">{set.title}</div>
          <div className="font-mono text-[10px] uppercase tracking-widest text-[#595959] mt-1">
            @{set.author?.username || "anon"} · {set.category}
          </div>
        </div>
        <div className="flex items-center gap-3 text-xs font-mono text-[#595959]">
          <span className="flex items-center gap-1"><Heart className="w-3.5 h-3.5" /> {set.likes_count || 0}</span>
          <span className="flex items-center gap-1"><MessageCircle className="w-3.5 h-3.5" /> {set.comments_count || 0}</span>
        </div>
      </div>
    </Link>
  );
}
