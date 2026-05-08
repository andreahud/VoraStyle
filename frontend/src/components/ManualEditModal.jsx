import { useEffect, useRef, useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import api, { resolveImageUrl, formatApiError } from "@/lib/api";
import { toast } from "sonner";
import { Crop, Save, RotateCcw } from "lucide-react";

const baseBtn = "inline-flex items-center justify-center gap-1 px-3 py-2 font-mono text-[11px] uppercase tracking-[0.18em] border cursor-pointer transition-colors disabled:opacity-40 disabled:cursor-not-allowed";

/**
 * Crop + (later) eraser modal for a canvas item.
 * Saves the result either:
 *   - just to the local canvas (no community contribution)
 *   - OR as a `product_variant` so other curators see this as an option when they drag the same product
 */
export default function ManualEditModal({ open, item, productId, onClose, onApply }) {
  const [imgEl, setImgEl] = useState(null);
  const [box, setBox] = useState(null); // {x,y,w,h} in image-natural coords
  const [drag, setDrag] = useState(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const wrapRef = useRef(null);
  const imgRef = useRef(null);

  // Initialise crop box to the centre 80% of the image once it loads
  useEffect(() => {
    if (!imgEl) return;
    const w = imgEl.naturalWidth, h = imgEl.naturalHeight;
    setBox({ x: Math.round(w * 0.1), y: Math.round(h * 0.1), w: Math.round(w * 0.8), h: Math.round(h * 0.8) });
  }, [imgEl]);

  const naturalSize = imgEl ? { w: imgEl.naturalWidth, h: imgEl.naturalHeight } : { w: 0, h: 0 };
  const wrap = wrapRef.current;
  const wrapRect = wrap?.getBoundingClientRect();
  const scale = wrapRect && naturalSize.w ? wrapRect.width / naturalSize.w : 1;

  // Drag handlers — must be declared before any early return so all hooks run unconditionally
  useEffect(() => {
    if (!drag || !box) return;
    const onMove = (e) => {
      const dx = (e.clientX - drag.sx) / scale;
      const dy = (e.clientY - drag.sy) / scale;
      setBox(b => {
        let nb = { ...drag.sb };
        if (drag.mode === "move") {
          nb.x = Math.max(0, Math.min(naturalSize.w - nb.w, drag.sb.x + dx));
          nb.y = Math.max(0, Math.min(naturalSize.h - nb.h, drag.sb.y + dy));
        } else if (drag.mode === "br") {
          nb.w = Math.max(20, Math.min(naturalSize.w - nb.x, drag.sb.w + dx));
          nb.h = Math.max(20, Math.min(naturalSize.h - nb.y, drag.sb.h + dy));
        } else if (drag.mode === "tl") {
          const newX = Math.max(0, drag.sb.x + dx);
          const newY = Math.max(0, drag.sb.y + dy);
          nb.w = Math.max(20, drag.sb.w - (newX - drag.sb.x));
          nb.h = Math.max(20, drag.sb.h - (newY - drag.sb.y));
          nb.x = newX; nb.y = newY;
        }
        return nb;
      });
    };
    const onUp = () => setDrag(null);
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
  }, [drag, scale, naturalSize.w, naturalSize.h, box]);

  if (!open || !item) return null;

  const onMouseDown = (e, mode) => {
    e.preventDefault(); e.stopPropagation();
    setDrag({ mode, sx: e.clientX, sy: e.clientY, sb: { ...box } });
  };

  const renderCroppedBlob = async () => {
    if (!imgEl || !box) return null;
    const c = document.createElement("canvas");
    c.width = box.w; c.height = box.h;
    const ctx = c.getContext("2d");
    ctx.drawImage(imgEl, box.x, box.y, box.w, box.h, 0, 0, box.w, box.h);
    return await new Promise((res) => c.toBlob(res, "image/png", 0.95));
  };

  const applyToCanvas = async () => {
    setBusy(true);
    try {
      const blob = await renderCroppedBlob();
      if (!blob) throw new Error("Crop failed");
      const fd = new FormData();
      fd.append("file", blob, "crop.png");
      const { data } = await api.post("/images/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
      onApply?.({ image_url: data.image_url, asVariant: false });
      onClose?.();
      toast.success("Applied to canvas");
    } catch (e) { toast.error(formatApiError(e)); }
    finally { setBusy(false); }
  };

  const saveAsVariant = async () => {
    if (!productId) { toast.error("This item isn't linked to a product, so it can't be shared as a variant."); return; }
    setBusy(true);
    try {
      const blob = await renderCroppedBlob();
      if (!blob) throw new Error("Crop failed");
      const fd = new FormData();
      fd.append("file", blob, "crop.png");
      const { data: up } = await api.post("/images/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
      await api.post(`/products/${productId}/variants`, {
        product_id: productId,
        image_url: up.image_url,
        kind: "crop",
        note: note,
      });
      onApply?.({ image_url: up.image_url, asVariant: true });
      onClose?.();
      toast.success("Saved & shared with the collective");
    } catch (e) { toast.error(formatApiError(e)); }
    finally { setBusy(false); }
  };

  const reset = () => {
    if (!imgEl) return;
    const w = imgEl.naturalWidth, h = imgEl.naturalHeight;
    setBox({ x: Math.round(w * 0.1), y: Math.round(h * 0.1), w: Math.round(w * 0.8), h: Math.round(h * 0.8) });
  };

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose?.()}>
      <DialogContent className="rounded-none border-[#E5E5E5] max-w-4xl" data-testid="manual-edit-modal">
        <DialogHeader>
          <DialogTitle className="font-heading text-2xl flex items-center gap-2">
            <Crop className="w-5 h-5 text-[#E03C31]" /> Manual edit
            <span className="font-mono text-[9px] uppercase tracking-[0.25em] text-[#E03C31] border border-[#E03C31] px-1.5 py-[1px] ml-2">Beta</span>
          </DialogTitle>
        </DialogHeader>

        <div className="font-mono text-[10px] uppercase tracking-[0.18em] text-[#595959]">
          Crop · drag the corners to trim. Eraser & lasso tools coming soon.
        </div>

        <div ref={wrapRef} className="relative bg-[#FAFAFA] border border-[#E5E5E5] mt-2 mx-auto" style={{ maxWidth: 720 }}>
          {/* Hidden source image — used as the canvas drawImage source */}
          <img
            ref={imgRef}
            src={resolveImageUrl(item.image_url)}
            alt=""
            crossOrigin="anonymous"
            onLoad={(e) => setImgEl(e.currentTarget)}
            className="block w-full h-auto select-none"
            draggable={false}
          />
          {box && imgEl && (
            <div
              data-testid="crop-box"
              onMouseDown={(e) => onMouseDown(e, "move")}
              className="absolute border-2 border-[#E03C31] cursor-move"
              style={{
                left: box.x * scale, top: box.y * scale,
                width: box.w * scale, height: box.h * scale,
                boxShadow: "0 0 0 9999px rgba(0,0,0,0.45)",
              }}
            >
              <div data-testid="crop-handle-tl" onMouseDown={(e) => onMouseDown(e, "tl")} className="absolute -left-1.5 -top-1.5 w-3 h-3 bg-[#E03C31] cursor-nwse-resize" />
              <div data-testid="crop-handle-br" onMouseDown={(e) => onMouseDown(e, "br")} className="absolute -right-1.5 -bottom-1.5 w-3 h-3 bg-[#E03C31] cursor-nwse-resize" />
            </div>
          )}
        </div>

        <div className="mt-3">
          <Input
            data-testid="manual-edit-note"
            placeholder="Optional note for the collective — e.g. 'tighter crop'"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            className="rounded-none border-[#E5E5E5]"
          />
        </div>

        <DialogFooter className="mt-4 gap-2 flex-wrap">
          <button type="button" data-testid="manual-edit-reset" onClick={reset} className={`${baseBtn} border-[#E5E5E5] text-[#595959] hover:border-[#1A1A1A] hover:text-[#1A1A1A]`}>
            <RotateCcw className="w-3 h-3" /> Reset
          </button>
          <button type="button" data-testid="manual-edit-cancel" onClick={onClose} className={`${baseBtn} border-[#E5E5E5] text-[#595959] hover:border-[#1A1A1A] hover:text-[#1A1A1A]`}>
            Cancel
          </button>
          <button type="button" data-testid="manual-edit-apply" disabled={busy} onClick={applyToCanvas} className={`${baseBtn} border-[#1A1A1A] text-[#1A1A1A] hover:bg-[#1A1A1A] hover:text-white`}>
            Apply to canvas
          </button>
          <button type="button" data-testid="manual-edit-save-variant" disabled={busy || !productId} onClick={saveAsVariant} className={`${baseBtn} border-[#E03C31] bg-[#E03C31] text-white hover:bg-[#C02F25]`}>
            <Save className="w-3 h-3" /> Save & share
          </button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
