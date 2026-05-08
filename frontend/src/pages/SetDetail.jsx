import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api, { resolveImageUrl } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import { Heart, MessageCircle, Send, ArrowLeft } from "lucide-react";
import { toast } from "sonner";

export default function SetDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const [set, setSet] = useState(null);
  const [comments, setComments] = useState([]);
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    const [s, c] = await Promise.all([api.get(`/sets/${id}`), api.get(`/sets/${id}/comments`)]);
    setSet(s.data); setComments(c.data); setLoading(false);
  };

  useEffect(() => { load(); }, [id]);

  const toggleLike = async () => {
    if (!user) { toast.error("Login to like"); return; }
    const { data } = await api.post(`/sets/${id}/like`);
    setSet({ ...set, liked_by_me: data.liked, likes_count: set.likes_count + (data.liked ? 1 : -1) });
  };

  const post = async () => {
    if (!user) { toast.error("Login to comment"); return; }
    if (!text.trim()) return;
    const { data } = await api.post(`/sets/${id}/comments`, { text });
    setComments([...comments, data]);
    setText("");
    setSet({ ...set, comments_count: (set.comments_count || 0) + 1 });
  };

  if (loading || !set) return <div className="min-h-[60vh] flex items-center justify-center font-mono text-xs uppercase tracking-widest">Loading…</div>;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-8 py-12">
      <Link to="/discover" className="font-mono text-xs uppercase tracking-widest inline-flex items-center gap-1 mb-6 hover:text-[#E03C31]">
        <ArrowLeft className="w-3 h-3" /> Back to discover
      </Link>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-10">
        <div
          className="md:col-span-2 border border-[#E5E5E5] bg-white relative"
          style={{
            aspectRatio: "1 / 1",
            backgroundImage: set.backdrop_url ? `url(${resolveImageUrl(set.backdrop_url)})` : undefined,
            backgroundSize: "cover",
            backgroundPosition: "center",
          }}
          data-testid="set-canvas-view"
        >
          {set.items.map((it, i) => {
            const sx = it.flipped_x ? -1 : 1;
            const sy = it.flipped_y ? -1 : 1;
            return (
            <div
              key={i}
              className="absolute"
              style={{
                left: `${(it.x / 800) * 100}%`,
                top: `${(it.y / 800) * 100}%`,
                width: `${(it.width / 800) * 100}%`,
                height: `${(it.height / 800) * 100}%`,
                zIndex: it.z_index,
              }}
            >
              <img
                src={resolveImageUrl(it.image_url)}
                alt=""
                className="w-full h-full object-contain"
                style={{ transform: `rotate(${it.rotation}deg) scale(${sx}, ${sy})` }}
              />
              {it.variant_author_username && (
                <div
                  data-testid={`set-attribution-chip-${i}`}
                  title={`Edited by @${it.variant_author_username}${it.variant_kind ? ` · ${it.variant_kind}` : ""}`}
                  className="absolute -top-2 left-1/2 -translate-x-1/2 inline-flex items-center gap-1 px-1.5 py-[2px] bg-white border border-[#E03C31] font-mono text-[8px] uppercase tracking-[0.2em] whitespace-nowrap shadow-sm"
                >
                  <span className="text-[#E03C31]">◇</span>
                  <span className="text-[#1A1A1A]">@{it.variant_author_username}</span>
                </div>
              )}
            </div>
          );})}
        </div>

        <div>
          <div className="font-mono text-[10px] uppercase tracking-[0.3em] text-[#E03C31]">§ {set.category}</div>
          <h1 className="font-heading text-4xl mt-3" data-testid="set-title">{set.title}</h1>
          {set.description && <p className="font-body text-[#595959] mt-3 leading-relaxed">{set.description}</p>}

          <Link to={`/users/${set.author?.id}`} className="flex items-center gap-3 mt-6 group">
            <div className="w-10 h-10 bg-[#1A1A1A] text-white flex items-center justify-center font-mono text-sm">
              {set.author?.username?.[0]?.toUpperCase()}
            </div>
            <div>
              <div className="font-body text-sm group-hover:text-[#E03C31]">@{set.author?.username}</div>
              <div className="font-mono text-[10px] uppercase tracking-widest text-[#595959]">Curator</div>
            </div>
          </Link>

          {set.tags?.length > 0 && (
            <div className="flex flex-wrap gap-2 mt-6">
              {set.tags.map((t) => <span key={t} className="px-3 py-1 text-[10px] uppercase tracking-widest border border-[#E5E5E5] bg-[#F5F5F3] font-mono">{t}</span>)}
            </div>
          )}

          <div className="flex gap-3 mt-8">
            <Button data-testid="like-set" onClick={toggleLike} variant={set.liked_by_me ? "default" : "outline"} className={`rounded-none ${set.liked_by_me ? "bg-[#E03C31] hover:bg-[#C02F25] text-white" : "border-[#1A1A1A] text-[#1A1A1A]"}`}>
              <Heart className={`w-4 h-4 mr-2 ${set.liked_by_me ? "fill-current" : ""}`} /> {set.likes_count || 0}
            </Button>
            <Button variant="outline" className="rounded-none border-[#1A1A1A]">
              <MessageCircle className="w-4 h-4 mr-2" /> {set.comments_count || 0}
            </Button>
          </div>

          <div className="mt-10 border-t border-[#E5E5E5] pt-6">
            <div className="font-mono text-[10px] uppercase tracking-widest text-[#595959] mb-4">Comments ({comments.length})</div>
            <div className="space-y-3 max-h-80 overflow-y-auto pr-2">
              {comments.length === 0 && <div className="text-sm font-body text-[#595959]">No comments yet — be the first.</div>}
              {comments.map((c) => (
                <div key={c.id} className="border-l-2 border-[#E5E5E5] pl-3" data-testid={`comment-${c.id}`}>
                  <div className="font-mono text-[10px] uppercase tracking-widest text-[#1A1A1A]">@{c.author?.username || "anon"}</div>
                  <div className="font-body text-sm mt-1">{c.text}</div>
                </div>
              ))}
            </div>

            {user && (
              <div className="mt-4 flex gap-2">
                <input
                  data-testid="comment-input"
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && post()}
                  placeholder="Add a comment…"
                  className="flex-1 border border-[#E5E5E5] focus:border-[#1A1A1A] focus:outline-none px-3 py-2 text-sm font-body"
                />
                <Button data-testid="comment-submit" onClick={post} className="rounded-none bg-[#1A1A1A]"><Send className="w-4 h-4" /></Button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
