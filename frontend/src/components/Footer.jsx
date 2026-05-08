import { Link, useLocation } from "react-router-dom";
import SocialIcons from "@/components/SocialIcons";

const SUPPORT_EMAIL = "Support@VoraStyle.com";

export default function Footer() {
  const location = useLocation();
  // Hide the footer inside the Editor (canvas needs the full viewport).
  if (location.pathname.startsWith("/editor")) return null;

  return (
    <footer className="mt-16 border-t border-[#EFEFEF] bg-white" data-testid="site-footer">
      <div className="max-w-[1400px] mx-auto px-6 py-12 grid grid-cols-1 md:grid-cols-[1.4fr_1fr_1fr_1fr] gap-10">
        {/* Brand */}
        <div>
          <Link to="/" data-testid="footer-logo" className="font-heading text-2xl tracking-tight text-[#1A1A1A]">VoraStyle</Link>
          <p className="font-body text-sm text-[#595959] mt-3 max-w-xs leading-relaxed">
            The creative curation collective for fashion &amp; interior design.
          </p>
          <SocialIcons size="md" variant="boxed" className="mt-5" testidPrefix="footer-" />
        </div>

        {/* Explore */}
        <div>
          <div className="font-mono text-[10px] uppercase tracking-[0.25em] text-[#1A1A1A] mb-4">Explore</div>
          <ul className="space-y-2.5 font-body text-sm text-[#595959]">
            <li><Link to="/discover" data-testid="footer-link-discover" className="hover:text-[#1A1A1A]">Discover sets</Link></li>
            <li><Link to="/products" data-testid="footer-link-products" className="hover:text-[#1A1A1A]">The Clipper library</Link></li>
            <li><Link to="/editor" data-testid="footer-link-editor" className="hover:text-[#1A1A1A]">Create a set</Link></li>
            <li><Link to="/clipper" data-testid="footer-link-extension" className="hover:text-[#1A1A1A]">Browser extension</Link></li>
          </ul>
        </div>

        {/* Company */}
        <div>
          <div className="font-mono text-[10px] uppercase tracking-[0.25em] text-[#1A1A1A] mb-4">Company</div>
          <ul className="space-y-2.5 font-body text-sm text-[#595959]">
            <li><Link to="/about" data-testid="footer-link-about" className="hover:text-[#1A1A1A]">About</Link></li>
            <li><Link to="/contact" data-testid="footer-link-contact" className="hover:text-[#1A1A1A]">Contact</Link></li>
            <li><Link to="/support" data-testid="footer-link-support" className="hover:text-[#1A1A1A]">Tip the collective</Link></li>
            <li><Link to="/privacy" data-testid="footer-link-privacy" className="hover:text-[#1A1A1A]">Privacy Policy</Link></li>
            <li><Link to="/terms" data-testid="footer-link-terms" className="hover:text-[#1A1A1A]">Terms of Service</Link></li>
          </ul>
        </div>

        {/* Support */}
        <div>
          <div className="font-mono text-[10px] uppercase tracking-[0.25em] text-[#1A1A1A] mb-4">Support</div>
          <p className="font-body text-sm text-[#595959] leading-relaxed">
            Questions, partnerships, or feedback?
          </p>
          <a
            href={`mailto:${SUPPORT_EMAIL}`}
            data-testid="footer-support-email"
            className="inline-block mt-3 font-body text-sm text-[#1A1A1A] underline underline-offset-4 decoration-[#E03C31] hover:text-[#E03C31] break-all"
          >
            {SUPPORT_EMAIL}
          </a>
        </div>
      </div>

      <div className="border-t border-[#EFEFEF]">
        <div className="max-w-[1400px] mx-auto px-6 py-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 font-mono text-[10px] uppercase tracking-[0.25em] text-[#595959]">
          <div data-testid="footer-copyright">© 2026 VoraStyle · Creative Curation Collective</div>
          <div className="flex items-center gap-2">
            <span className="inline-block w-1.5 h-1.5 bg-[#E03C31]" />
            <span>v0.1 · Beta</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
