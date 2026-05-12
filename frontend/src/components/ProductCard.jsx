import { resolveImageUrl } from "@/lib/api";

export default function ProductCard({ product, onAdd, draggable = false }) {
  const handleDragStart = (e) => {
    e.dataTransfer.setData("application/moodly-product", JSON.stringify(product));
    e.dataTransfer.effectAllowed = "copy";
  };
  return (
    <div
      data-testid={`product-card-${product.id}`}
      draggable={draggable}
      onDragStart={draggable ? handleDragStart : undefined}
      onClick={onAdd ? () => onAdd(product) : undefined}
      className="group relative border border-[#E5E5E5] bg-white cursor-pointer hover:border-[#333333] transition-colors"
    >
      <div className="aspect-square bg-[#F2EDE3] overflow-hidden">
        <img
          src={resolveImageUrl(product.image_url)}
          alt={product.title}
          className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
          draggable={false}
        />
      </div>
      <div className="p-2">
        <div className="text-xs font-body truncate">{product.title}</div>
        <div className="text-[10px] font-mono text-[#595959] uppercase tracking-wider truncate">
          {product.brand} {product.price && `· ${product.price}`}
        </div>
      </div>
    </div>
  );
}
