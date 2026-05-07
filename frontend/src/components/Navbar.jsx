import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { Coffee, Plus, LogOut } from "lucide-react";
import SocialIcons from "@/components/SocialIcons";

export default function Navbar() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const isEditor = location.pathname.startsWith("/editor");

  if (isEditor) return null;

  const navItem = (to, label, testid) => {
    const active = location.pathname === to || (to !== "/" && location.pathname.startsWith(to));
    return (
      <Link
        to={to}
        data-testid={testid}
        className={`font-body text-[13px] tracking-wide transition-colors hover:text-[#1A1A1A] ${active ? "text-[#1A1A1A]" : "text-[#595959]"}`}
      >
        {label}
      </Link>
    );
  };

  return (
    <nav className="sticky top-0 z-50 bg-white/85 backdrop-blur-xl border-b border-[#EFEFEF]">
      <div className="max-w-[1400px] mx-auto px-6 h-14 grid grid-cols-3 items-center">
        {/* Left: nav links */}
        <div className="hidden md:flex items-center gap-7">
          {navItem("/", "Home", "nav-home")}
          {navItem("/discover", "Sets", "nav-discover")}
          {navItem("/editor", "Create", "nav-create-link")}
          {navItem("/products", "The Clipper", "nav-products")}
          {user?.role === "admin" && navItem("/admin", "Admin", "nav-admin")}
        </div>
        <div className="md:hidden" />

        {/* Center: logo */}
        <Link to="/" data-testid="nav-logo" className="flex justify-center items-baseline gap-1.5">
          <span className="font-heading text-[26px] tracking-tight text-[#1A1A1A]">VoraStyle</span>
          <span data-testid="nav-beta-tag" className="font-mono text-[8px] uppercase tracking-[0.25em] text-[#E03C31] border border-[#E03C31] px-1 py-[1px] leading-none translate-y-[-3px]">
            Beta
          </span>
          <span className="hidden lg:inline font-mono text-[9px] uppercase tracking-[0.3em] text-[#595959] ml-1">creative curation collective</span>
        </Link>

        {/* Right: social icons + actions */}
        <div className="flex items-center justify-end gap-3">
          <SocialIcons size="sm" variant="ghost" className="hidden sm:flex mr-1" testidPrefix="nav-" />
          <Link
            to="/support"
            data-testid="nav-tip"
            className="hidden sm:inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-[0.18em] text-[#E03C31] hover:underline underline-offset-4"
          >
            <Coffee className="w-3.5 h-3.5" /> Tip
          </Link>
          <Link
            to="/editor"
            data-testid="nav-create"
            className="hidden md:inline-flex items-center gap-1 px-3 py-1.5 bg-[#1A1A1A] text-white font-mono text-[11px] uppercase tracking-[0.18em] hover:bg-[#333]"
          >
            <Plus className="w-3 h-3" /> Create
          </Link>
          {user ? (
            <>
              <Link
                data-testid="nav-profile"
                to={`/users/${user.id}`}
                className="hidden sm:flex items-center gap-2 group"
              >
                <span className="w-7 h-7 bg-[#1A1A1A] text-white flex items-center justify-center font-mono text-[11px]">
                  {user.username?.[0]?.toUpperCase()}
                </span>
              </Link>
              <button
                data-testid="nav-logout"
                onClick={async () => { await logout(); navigate("/"); }}
                className="text-[#595959] hover:text-[#1A1A1A]"
                aria-label="Sign out"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </>
          ) : (
            <>
              <Link data-testid="nav-login" to="/login" className="font-body text-[13px] text-[#595959] hover:text-[#1A1A1A]">
                Sign in
              </Link>
              <Link
                to="/register"
                data-testid="nav-signup"
                className="hidden sm:inline-flex items-center px-3 py-1.5 border border-[#1A1A1A] text-[#1A1A1A] font-mono text-[11px] uppercase tracking-[0.18em] hover:bg-[#1A1A1A] hover:text-white transition-colors"
              >
                Join
              </Link>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}
