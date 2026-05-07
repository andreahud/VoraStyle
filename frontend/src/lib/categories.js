/* Single source of truth for VoraStyle category/subcategory taxonomy.
 * Used by Products, Editor, Clipper, Admin, and the browser extension popup. */

export const CATEGORIES = [
  { value: "fashion",         label: "Fashion" },
  { value: "interior",        label: "Interior" },
  { value: "design_elements", label: "Design Elements" },
];

export const SUBCATEGORIES = {
  fashion: [
    { value: "dresses",     label: "Dresses" },
    { value: "tops",        label: "Tops" },
    { value: "bottoms",     label: "Bottoms" },
    { value: "shoes",        label: "Shoes" },
    { value: "accessories", label: "Accessories" },
    { value: "outerwear",   label: "Outerwear" },
  ],
  interior: [
    { value: "furniture",   label: "Furniture" },
    { value: "lighting",    label: "Lighting" },
    { value: "decor",       label: "Decor" },
    { value: "rugs",        label: "Rugs" },
    { value: "textiles",    label: "Textiles" },
  ],
  design_elements: [
    { value: "scenes",      label: "Scenes (empty rooms)" },
    { value: "backgrounds", label: "Backgrounds" },
    { value: "paints",      label: "Paint chips & colors" },
  ],
};

export const ALL_CATEGORY_VALUES = CATEGORIES.map(c => c.value);
export const ALL_SUBCATEGORY_VALUES = Object.values(SUBCATEGORIES).flat().map(s => s.value);

export function getSubcats(category) {
  return SUBCATEGORIES[category] || [];
}
