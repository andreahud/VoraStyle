import { Link, useLocation } from "react-router-dom";
import { Facebook, Instagram } from "lucide-react";

// Pinterest "P" mark — lucide doesn't ship one, so we hand-draw a minimalist mark
// that matches the same stroke-based aesthetic as Facebook/Instagram.
const PinterestIcon = ({ className = "w-4 h-4" }) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
    <circle cx="12" cy="12" r="10" />
    <path d="M9 21l3-12" />
    <path d="M9.5 14.5c.5 1.4 1.7 2 3 2 2.5 0 4.5-2.2 4.5-5.2 0-2.9-2.3-5.3-5.6-5.3C7.6 6 5 8.6 5 11.7c0 1.7.7 3 2 3.5" />
  </svg>
);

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
          <div className="flex items-center gap-4 mt-5">
            <a
              href="https://www.facebook.com/vorastyle"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="VoraStyle on Facebook"
              data-testid="footer-social-facebook"
              className="w-9 h-9 inline-flex items-center justify-center border border-[#E5E5E5] text-[#595959] hover:text-[#E03C31] hover:border-[#E03C31] transition-colors"
            >
              <Facebook className="w-4 h-4" strokeWidth={1.6} />
            </a>
            <a
              href="https://www.instagram.com/vorastyle"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="VoraStyle on Instagram"
              data-testid="footer-social-instagram"
              className="w-9 h-9 inline-flex items-center justify-center border border-[#E5E5E5] text-[#595959] hover:text-[#E03C31] hover:border-[#E03C31] transition-colors"
            >
              <Instagram className="w-4 h-4" strokeWidth={1.6} />
            </a>
            <a
              href="https://www.pinterest.com/vorastyle"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="VoraStyle on Pinterest"
              data-testid="footer-social-pinterest"
              className="w-9 h-9 inline-flex items-center justify-center border border-[#E5E5E5] text-[#595959] hover:text-[#E03C31] hover:border-[#E03C31] transition-colors"
            >
              <PinterestIcon className="w-4 h-4" />
            </a>
          </div>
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
