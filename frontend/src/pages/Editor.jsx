import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import api, { resolveImageUrl } from "@/lib/api";
import ProductCard from "@/components/ProductCard";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { useAuth } from "@/contexts/AuthContext";
import { toast } from "sonner";
import { Search, X, RotateCw, ArrowUp, ArrowDown, Trash2, Link2, Upload, ChevronLeft, Sparkles, FlipHorizontal, FlipVertical } from "lucide-react";

const CATS = ["all", "fashion", "interior"];

export default function Editor() {
  const { user } = useAuth();
  const nav = useNavigate();
  const { id } = useParams();

  const [products, setProducts] = useState([]);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("all");
  const [items, setItems] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [title, setTitle] = useState("Untitled set");
  const [description, setDescription] = useState("");
  const [setCategory, setSetCategory] = useState("fashion");
  const [tags, setTags] = useState("");
  const [clipUrl, setClipUrl] = useState("");
  const [clipping, setClipping] = useState(false);
  const [saving, setSaving] = useState(false);
  const fileInputRef = useRef(null);
  const canvasRef = useRef(null);
  const dragState = useRef(null);

  // Load existing set if editing
  useEffect(() => {
    if (id) {
      api.get(`/sets/${id}`).then(({ data }) => {
        setTitle(data.title); setDescription(data.description || "");
        setSetCategory(data.category || "fashion");
        setTags((data.tags || []).join(", "));
        setItems((data.items || []).map((it, i) => ({ ...it, id: `it-${i}-${Math.random().toString(36).slice(2, 8)}` })));
      }).catch(() => {});
    }
  }, [id]);

  const loadProducts = async () => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (cat !== "all") params.set("category", cat);
    const { data } = await api.get(`/products?${params.toString()}`);
    setProducts(data);
  };
  useEffect(() => { const t = setTimeout(loadProducts, 200); return () => clearTimeout(t); /* eslint-disable-line */ }, [q, cat]);

  // Keyboard
  useEffect(() => {
    const handler = (e) => {
      if (!selectedId) return;
      if (e.key === "Delete" || e.key === "Backspace") {
        if (document.activeElement?.tagName === "INPUT" || document.activeElement?.tagName === "TEXTAREA") return;
        setItems((prev) => prev.filter((i) => i.id !== selectedId));
        setSelectedId(null);
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [selectedId]);

  const addProduct = (p) => {
    const newItem = {
      id: `it-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      product_id: p.id, image_url: p.image_url,
      x: 80 + Math.random() * 60, y: 60 + Math.random() * 40,
      width: 180, height: 180, rotation: 0,
      flipped_x: false, flipped_y: false,
      z_index: items.length + 1,
    };
    setItems((prev) => [...prev, newItem]);
    setSelectedId(newItem.id);
  };

  const onCanvasDrop = (e) => {
    e.preventDefault();
    const data = e.dataTransfer.getData("application/moodly-product");
    if (!data) return;
    const p = JSON.parse(data);
    const rect = canvasRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left - 90;
    const y = e.clientY - rect.top - 90;
    const newItem = {
      id: `it-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      product_id: p.id, image_url: p.image_url,
      x, y, width: 180, height: 180, rotation: 0,
      flipped_x: false, flipped_y: false,
      z_index: items.length + 1,
    };
    setItems((prev) => [...prev, newItem]);
    setSelectedId(newItem.id);
  };

  const onItemDragStart = (e, item) => {
    e.stopPropagation();
    setSelectedId(item.id);
    const rect = canvasRef.current.getBoundingClientRect();
    dragState.current = {
      mode: "move", id: item.id,
      offsetX: e.clientX - rect.left - item.x,
      offsetY: e.clientY - rect.top - item.y,
    };
    window.addEventListener("mousemove", onDragMove);
    window.addEventListener("mouseup", onDragEnd);
  };

  const onResizeStart = (e, item) => {
    e.stopPropagation();
    dragState.current = {
      mode: "resize", id: item.id,
      startX: e.clientX, startY: e.clientY,
      startW: item.width, startH: item.height,
    };
    window.addEventListener("mousemove", onDragMove);
    window.addEventListener("mouseup", onDragEnd);
  };

  const onDragMove = (e) => {
    const ds = dragState.current; if (!ds) return;
    const rect = canvasRef.current.getBoundingClientRect();
    if (ds.mode === "move") {
      const x = e.clientX - rect.left - ds.offsetX;
      const y = e.clientY - rect.top - ds.offsetY;
      setItems((prev) => prev.map((i) => i.id === ds.id ? { ...i, x, y } : i));
    } else if (ds.mode === "resize") {
      const dx = e.clientX - ds.startX; const dy = e.clientY - ds.startY;
      const delta = Math.max(dx, dy);
      const w = Math.max(40, ds.startW + delta);
      const h = Math.max(40, ds.startH + delta);
      setItems((prev) => prev.map((i) => i.id === ds.id ? { ...i, width: w, height: h } : i));
    }
  };
  const onDragEnd = () => {
    dragState.current = null;
    window.removeEventListener("mousemove", onDragMove);
    window.removeEventListener("mouseup", onDragEnd);
  };

  const updateItem = (itemId, patch) => setItems((prev) => prev.map((i) => i.id === itemId ? { ...i, ...patch } : i));
  const removeItem = (itemId) => { setItems((prev) => prev.filter((i) => i.id !== itemId)); if (selectedId === itemId) setSelectedId(null); };
  const bringForward = (itemId) => updateItem(itemId, { z_index: Math.max(...items.map((i) => i.z_index || 0)) + 1 });
  const sendBack = (itemId) => updateItem(itemId, { z_index: Math.min(...items.map((i) => i.z_index || 0)) - 1 });

  const [removingBg, setRemovingBg] = useState(false);
  const removeBg = async (item) => {
    if (!item) return;
    setRemovingBg(true);
    toast.loading("Removing background…", { id: "rmbg" });
    try {
      const { data } = await api.post("/images/remove-bg", { image_url: item.image_url });
      updateItem(item.id, { image_url: data.image_url });
      toast.success("Background removed", { id: "rmbg" });
    } catch (e) {
      toast.error("Could not remove background", { id: "rmbg" });
    } finally { setRemovingBg(false); }
  };

  const clipFromUrl = async () => {
    if (!clipUrl) return;
    setClipping(true);
    try {
      const { data } = await api.post("/products/clip", { url: clipUrl });
      toast.success(`Clipped: ${data.title}`);
      setClipUrl("");
      loadProducts();
      addProduct(data);
    } catch (e) {
      toast.error("Failed to clip URL — try another link");
    } finally { setClipping(false); }
  };

  const onUpload = async (file) => {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("title", file.name.replace(/\.[^.]+$/, ""));
    fd.append("category", setCategory);
    try {
      const { data } = await api.post("/products/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
      toast.success("Uploaded");
      loadProducts();
      addProduct(data);
    } catch {
      toast.error("Upload failed");
    }
  };

  const save = async () => {
    if (items.length === 0) { toast.error("Add at least one item"); return; }
    setSaving(true);
    try {
      const cover = items[0]?.image_url;
      const payload = {
        title, description, cover_image: cover,
        category: setCategory,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
        items: items.map(({ id, ...rest }) => rest),
      };
      const { data } = await api.post("/sets", payload);
      toast.success("Set published");
      nav(`/sets/${data.id}`);
    } catch (e) {
      toast.error("Failed to save");
    } finally { setSaving(false); }
  };

  if (!user) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <h2 className="font-heading text-3xl">Login to create a set</h2>
          <Button onClick={() => nav("/login")} className="rounded-none mt-4 bg-[#1A1A1A]">Sign in</Button>
        </div>
      </div>
    );
  }

  const selected = items.find((i) => i.id === selectedId);

  return (
    <div className="h-screen w-full flex flex-col bg-white">
      {/* Top bar */}
      <div className="h-14 border-b border-[#E5E5E5] bg-white flex items-center px-4 gap-4 shrink-0">
        <button data-testid="editor-back" onClick={() => nav("/discover")} className="flex items-center gap-1 text-xs font-mono uppercase tracking-widest hover:text-[#E03C31]">
          <ChevronLeft className="w-4 h-4" /> Back
        </button>
        <div className="font-heading text-xl">Moodly</div>
        <Input
          data-testid="set-title-input"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="rounded-none border-[#E5E5E5] focus-visible:ring-0 focus-visible:border-[#1A1A1A] max-w-sm font-body"
          placeholder="Set title"
        />
        <select data-testid="set-category" value={setCategory} onChange={(e) => setSetCategory(e.target.value)} className="border border-[#E5E5E5] px-3 py-2 font-mono text-xs uppercase tracking-widest">
          <option value="fashion">Fashion</option>
          <option value="interior">Interior</option>
        </select>
        <Input
          value={tags} onChange={(e) => setTags(e.target.value)}
          placeholder="tags, comma, separated"
          className="rounded-none border-[#E5E5E5] focus-visible:ring-0 max-w-xs font-mono text-xs"
          data-testid="set-tags"
        />
        <div className="ml-auto flex gap-2">
          <Button data-testid="editor-save" onClick={save} disabled={saving} className="rounded-none bg-[#E03C31] hover:bg-[#C02F25] text-white font-body">
            {saving ? "Publishing…" : "Publish set"}
          </Button>
        </div>
      </div>

      {/* Main */}
      <div className="flex-1 flex overflow-hidden">
        {/* Sidebar */}
        <aside className="w-80 border-r border-[#E5E5E5] flex flex-col bg-[#F5F5F3]">
          <div className="p-4 border-b border-[#E5E5E5] space-y-3">
            <div className="font-mono text-[10px] uppercase tracking-widest text-[#595959]">⌗ Library</div>
            <div className="relative">
              <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#595959]" />
              <Input
                data-testid="library-search"
                placeholder="Search products"
                value={q} onChange={(e) => setQ(e.target.value)}
                className="rounded-none border-[#E5E5E5] focus-visible:ring-0 pl-9 bg-white"
              />
            </div>
            <div className="flex gap-1">
              {CATS.map((c) => (
                <button key={c} data-testid={`lib-cat-${c}`} onClick={() => setCat(c)}
                  className={`px-2 py-1 text-[10px] font-mono uppercase tracking-widest border flex-1 ${cat === c ? "bg-[#1A1A1A] text-white border-[#1A1A1A]" : "bg-white border-[#E5E5E5]"}`}>
                  {c}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <Dialog>
                <DialogTrigger asChild>
                  <Button data-testid="open-clip" variant="outline" className="rounded-none flex-1 border-[#1A1A1A] text-xs font-mono uppercase tracking-widest">
                    <Link2 className="w-3 h-3 mr-1.5" /> Clip URL
                  </Button>
                </DialogTrigger>
                <DialogContent className="rounded-none border-[#E5E5E5]">
                  <DialogHeader><DialogTitle className="font-heading text-2xl">Clip from URL</DialogTitle></DialogHeader>
                  <div className="space-y-3">
                    <Input data-testid="clip-url-input" placeholder="https://shop.example.com/product/..." value={clipUrl} onChange={(e) => setClipUrl(e.target.value)} className="rounded-none border-[#E5E5E5] focus-visible:ring-0" />
                    <Button data-testid="clip-url-submit" onClick={clipFromUrl} disabled={clipping} className="rounded-none w-full bg-[#1A1A1A]">
                      {clipping ? "Clipping…" : "Clip product"}
                    </Button>
                    <p className="text-xs font-mono text-[#595959]">We extract the product image, title and price from the page metadata.</p>
                  </div>
                </DialogContent>
              </Dialog>
              <Button data-testid="open-upload" onClick={() => fileInputRef.current?.click()} variant="outline" className="rounded-none border-[#1A1A1A] text-xs font-mono uppercase tracking-widest">
                <Upload className="w-3 h-3 mr-1.5" /> Upload
              </Button>
              <input data-testid="upload-input" ref={fileInputRef} type="file" accept="image/*" className="hidden" onChange={(e) => onUpload(e.target.files[0])} />
            </div>
          </div>
          <div className="overflow-y-auto p-3 grid grid-cols-2 gap-2">
            {products.map((p) => (
              <ProductCard key={p.id} product={p} draggable onAdd={addProduct} />
            ))}
          </div>
        </aside>

        {/* Canvas */}
        <div className="flex-1 relative overflow-auto bg-white" style={{
          backgroundImage: "linear-gradient(#EBEBE8 1px, transparent 1px), linear-gradient(90deg, #EBEBE8 1px, transparent 1px)",
          backgroundSize: "24px 24px",
        }}>
          <div
            ref={canvasRef}
            data-testid="canvas-area"
            onDragOver={(e) => e.preventDefault()}
            onDrop={onCanvasDrop}
            onClick={() => setSelectedId(null)}
            className="relative mx-auto my-8 bg-white border border-[#E5E5E5]"
            style={{ width: 800, height: 800 }}
          >
            {items.map((it) => {
              const sx = it.flipped_x ? -1 : 1;
              const sy = it.flipped_y ? -1 : 1;
              return (
              <div
                key={it.id}
                data-testid={`canvas-item-${it.id}`}
                onMouseDown={(e) => onItemDragStart(e, it)}
                onClick={(e) => { e.stopPropagation(); setSelectedId(it.id); }}
                className={`absolute select-none ${selectedId === it.id ? "outline outline-2 outline-[#E03C31]" : ""}`}
                style={{
                  left: it.x, top: it.y, width: it.width, height: it.height,
                  transform: `rotate(${it.rotation}deg) scale(${sx}, ${sy})`, zIndex: it.z_index,
                  cursor: "move",
                }}
              >
                <img
                  src={resolveImageUrl(it.image_url)}
                  alt=""
                  draggable={false}
                  className="w-full h-full object-contain pointer-events-none"
                />
                {selectedId === it.id && (
                  <div
                    onMouseDown={(e) => onResizeStart(e, it)}
                    className="absolute -bottom-1.5 -right-1.5 w-4 h-4 bg-[#E03C31] cursor-se-resize"
                    style={{ transform: `scale(${sx}, ${sy})` }}
                  />
                )}
              </div>
            );})}
            {items.length === 0 && (
              <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                <div className="text-center">
                  <div className="font-mono text-[10px] uppercase tracking-[0.3em] text-[#E03C31]">◇ Empty Canvas</div>
                  <div className="font-heading text-3xl mt-3 text-[#1A1A1A]">Drag products here</div>
                  <div className="font-body text-sm text-[#595959] mt-2">Or click any product in the library</div>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right inspector */}
        <aside className="w-72 border-l border-[#E5E5E5] bg-[#F5F5F3] p-4 space-y-4">
          <div className="font-mono text-[10px] uppercase tracking-widest text-[#595959]">⌗ Inspector</div>
          {selected ? (
            <div className="space-y-3" data-testid="inspector-panel">
              <div className="border border-[#E5E5E5] p-3 bg-white">
                <div className="aspect-square bg-[#F5F5F3] mb-2 overflow-hidden">
                  <img src={resolveImageUrl(selected.image_url)} alt="" className="w-full h-full object-contain" />
                </div>
                <div className="space-y-2">
                  <label className="font-mono text-[10px] uppercase tracking-widest text-[#595959]">Width</label>
                  <input data-testid="inspector-width" type="range" min={40} max={600} value={selected.width} onChange={(e) => updateItem(selected.id, { width: +e.target.value })} className="w-full" />
                  <label className="font-mono text-[10px] uppercase tracking-widest text-[#595959]">Height</label>
                  <input data-testid="inspector-height" type="range" min={40} max={600} value={selected.height} onChange={(e) => updateItem(selected.id, { height: +e.target.value })} className="w-full" />
                  <label className="font-mono text-[10px] uppercase tracking-widest text-[#595959]">Rotation</label>
                  <input data-testid="inspector-rotation" type="range" min={-180} max={180} value={selected.rotation} onChange={(e) => updateItem(selected.id, { rotation: +e.target.value })} className="w-full" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <Button data-testid="layer-up" onClick={() => bringForward(selected.id)} variant="outline" className="rounded-none text-xs font-mono uppercase tracking-widest border-[#1A1A1A]"><ArrowUp className="w-3 h-3 mr-1" /> Front</Button>
                <Button data-testid="layer-down" onClick={() => sendBack(selected.id)} variant="outline" className="rounded-none text-xs font-mono uppercase tracking-widest border-[#1A1A1A]"><ArrowDown className="w-3 h-3 mr-1" /> Back</Button>
                <Button data-testid="rotate-90" onClick={() => updateItem(selected.id, { rotation: (selected.rotation + 15) % 360 })} variant="outline" className="rounded-none text-xs font-mono uppercase tracking-widest border-[#1A1A1A]"><RotateCw className="w-3 h-3 mr-1" /> Rotate</Button>
                <Button data-testid="delete-item" onClick={() => removeItem(selected.id)} variant="outline" className="rounded-none text-xs font-mono uppercase tracking-widest text-[#E03C31] border-[#E03C31]"><Trash2 className="w-3 h-3 mr-1" /> Delete</Button>
                <Button data-testid="flip-h" onClick={() => updateItem(selected.id, { flipped_x: !selected.flipped_x })} variant="outline" className={`rounded-none text-xs font-mono uppercase tracking-widest border-[#1A1A1A] ${selected.flipped_x ? "bg-[#1A1A1A] text-white" : ""}`}><FlipHorizontal className="w-3 h-3 mr-1" /> Flip H</Button>
                <Button data-testid="flip-v" onClick={() => updateItem(selected.id, { flipped_y: !selected.flipped_y })} variant="outline" className={`rounded-none text-xs font-mono uppercase tracking-widest border-[#1A1A1A] ${selected.flipped_y ? "bg-[#1A1A1A] text-white" : ""}`}><FlipVertical className="w-3 h-3 mr-1" /> Flip V</Button>
              </div>
              <Button
                data-testid="remove-bg"
                onClick={() => removeBg(selected)}
                disabled={removingBg}
                className="rounded-none w-full bg-[#E03C31] hover:bg-[#C02F25] text-white text-xs font-mono uppercase tracking-widest py-3"
              >
                <Sparkles className="w-3 h-3 mr-1.5" /> {removingBg ? "Removing…" : "Remove background"}
              </Button>
            </div>
          ) : (
            <div className="text-xs font-body text-[#595959]">Select an item on the canvas to edit it.</div>
          )}

          <div className="pt-4 border-t border-[#E5E5E5]">
            <label className="font-mono text-[10px] uppercase tracking-widest text-[#595959]">Description</label>
            <textarea
              data-testid="set-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full mt-2 border border-[#E5E5E5] focus:border-[#1A1A1A] focus:outline-none p-2 text-sm font-body"
              rows={4}
            />
          </div>
        </aside>
      </div>
    </div>
  );
}
