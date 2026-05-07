import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import api from "@/lib/api";
import SetCard from "@/components/SetCard";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";

export default function Profile() {
  const { id } = useParams();
  const { user } = useAuth();
  const [profile, setProfile] = useState(null);
  const [sets, setSets] = useState([]);
  const [following, setFollowing] = useState(false);

  useEffect(() => {
    api.get(`/users/${id}`).then(({ data }) => setProfile(data));
    api.get(`/sets?author_id=${id}`).then(({ data }) => setSets(data));
  }, [id]);

  const toggleFollow = async () => {
    if (!user) { toast.error("Login to follow"); return; }
    const { data } = await api.post(`/users/${id}/follow`);
    setFollowing(data.following);
    setProfile({ ...profile, followers_count: profile.followers_count + (data.following ? 1 : -1) });
  };

  if (!profile) return <div className="min-h-[60vh] flex items-center justify-center font-mono text-xs uppercase tracking-widest">Loading…</div>;
  const isMe = user?.id === profile.id;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-8 py-12">
      <div className="border-b border-[#E5E5E5] pb-10 mb-10 flex flex-col md:flex-row gap-8 items-start">
        <div className="w-32 h-32 bg-[#1A1A1A] text-white flex items-center justify-center font-heading text-5xl">
          {profile.username[0]?.toUpperCase()}
        </div>
        <div className="flex-1">
          <div className="font-mono text-[10px] uppercase tracking-[0.3em] text-[#E03C31]">◇ {profile.plan} member</div>
          <h1 className="font-heading text-5xl mt-3" data-testid="profile-username">@{profile.username}</h1>
          {profile.bio && <p className="font-body text-[#595959] mt-3 max-w-xl">{profile.bio}</p>}
          <div className="flex gap-8 mt-6 font-mono text-xs uppercase tracking-widest">
            <div><span className="font-heading text-2xl text-[#1A1A1A]">{profile.sets_count}</span><div className="text-[#595959] mt-1">Sets</div></div>
            <div><span className="font-heading text-2xl text-[#1A1A1A]">{profile.followers_count}</span><div className="text-[#595959] mt-1">Followers</div></div>
            <div><span className="font-heading text-2xl text-[#1A1A1A]">{profile.following_count}</span><div className="text-[#595959] mt-1">Following</div></div>
          </div>
          {!isMe && (
            <Button data-testid="follow-btn" onClick={toggleFollow} className={`rounded-none mt-6 ${following ? "bg-white border border-[#1A1A1A] text-[#1A1A1A] hover:bg-[#F5F5F3]" : "bg-[#1A1A1A] text-white hover:bg-[#333]"}`}>
              {following ? "Following" : "Follow"}
            </Button>
          )}
        </div>
      </div>

      <div className="font-mono text-xs uppercase tracking-[0.3em] text-[#E03C31] mb-6">§ Sets</div>
      {sets.length === 0 ? (
        <div className="font-body text-[#595959] py-20 text-center">No sets yet.</div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6">
          {sets.map((s) => <SetCard key={s.id} set={s} />)}
        </div>
      )}
    </div>
  );
}
