import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import { Search, Coffee } from "lucide-react";

export default function Navbar() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const isEditor = location.pathname.startsWith("/editor");

  if (isEditor) return null;

  return (
    <nav className="sticky top-0 z-50 backdrop-blur-xl bg-white/75 border-b border-[#E5E5E5]/60">
      <div className="max-w-7xl mx-auto px-4 sm:px-8 h-16 flex items-center justify-between">
        <Link to="/" data-testid="nav-logo" className="flex items-baseline gap-1.5">
          <span className="font-heading text-2xl tracking-tight text-[#1A1A1A]">Moodly</span>
          <span className="font-mono text-[10px] uppercase tracking-[0.25em] text-[#E03C31]">style+space</span>
        </Link>

        <div className="hidden md:flex items-center gap-7 font-body text-sm">
          <Link data-testid="nav-discover" to="/discover" className="hover:text-[#E03C31] transition-colors">Discover</Link>
          <Link data-testid="nav-products" to="/products" className="hover:text-[#E03C31] transition-colors">Products</Link>
          <Link data-testid="nav-support" to="/support" className="hover:text-[#E03C31] transition-colors">Support</Link>
        </div>

        <div className="flex items-center gap-3">
          <Link to="/support" data-testid="nav-tip" className="hidden sm:inline-flex">
            <Button variant="outline" className="rounded-none border-[#E03C31] text-[#E03C31] hover:bg-[#E03C31] hover:text-white px-3 py-2 h-9 text-xs uppercase tracking-widest font-mono">
              <Coffee className="w-3.5 h-3.5 mr-1.5" /> Tip
            </Button>
          </Link>
          <Link to="/editor" data-testid="nav-create">
            <Button className="rounded-none bg-[#1A1A1A] hover:bg-[#333] text-white font-body px-4 py-2 h-9 text-xs uppercase tracking-widest font-mono">
              + Create Set
            </Button>
          </Link>
          <button
            data-testid="nav-search"
            onClick={() => navigate("/discover")}
            className="hidden md:inline-flex items-center gap-2 px-3 py-2 border border-[#E5E5E5] text-xs font-mono uppercase tracking-widest hover:border-[#1A1A1A] transition-colors"
          >
            <Search className="w-3.5 h-3.5" /> Search
          </button>
          {user ? (
            <>
              <Link
                data-testid="nav-profile"
                to={`/users/${user.id}`}
                className="hidden sm:flex items-center gap-2 px-3 py-2 border border-transparent hover:border-[#E5E5E5] text-sm"
              >
                <span className="w-7 h-7 bg-[#1A1A1A] text-white flex items-center justify-center font-mono text-xs">
                  {user.username?.[0]?.toUpperCase()}
                </span>
                <span>@{user.username}</span>
              </Link>
              <Button
                data-testid="nav-logout"
                variant="ghost"
                onClick={async () => { await logout(); navigate("/"); }}
                className="rounded-none text-xs font-mono uppercase tracking-widest"
              >
                Logout
              </Button>
            </>
          ) : (
            <>
              <Link data-testid="nav-login" to="/login" className="text-sm hidden sm:inline">Login</Link>
              <Link to="/register" data-testid="nav-signup">
                <Button className="rounded-none bg-[#1A1A1A] hover:bg-[#333] text-white font-body px-5">
                  Get Started
                </Button>
              </Link>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}
