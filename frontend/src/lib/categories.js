/* Single source of truth for VoraStyle category/subcategory taxonomy.
 * Used by Products, Editor, Clipper, Admin, and the browser extension popup.
 *
 * NOTE: the "interior" value is kept on disk for backward-compat with the
 * 138 seeded products + every previously-clipped item. Display label is "Home".
 */

export const CATEGORIES = [
  { value: "fashion",         label: "Fashion" },
  { value: "interior",        label: "Home" },
  { value: "design_elements", label: "Design Elements" },
];

export const SUBCATEGORIES = {
  fashion: [
    { value: "women",       label: "Women" },
    { value: "men",         label: "Men" },
    { value: "kids",        label: "Kids" },
    { value: "dresses",     label: "Dresses" },
    { value: "outerwear",   label: "Outerwear" },
    { value: "denim",       label: "Denim" },
    { value: "pants",       label: "Pants" },
    { value: "knitwear",    label: "Knitwear" },
    { value: "tops",        label: "Tops" },
    { value: "shorts",      label: "Shorts" },
    { value: "skirts",      label: "Skirts" },
    { value: "shoes",       label: "Shoes" },
    { value: "bags",        label: "Bags" },
    { value: "beachwear",   label: "Beachwear" },
    { value: "intimates",   label: "Intimates" },
    { value: "accessories", label: "Accessories" },
    { value: "jewelry",     label: "Jewelry" },
    { value: "beauty",      label: "Beauty" },
  ],
  interior: [
    { value: "furniture", label: "Furniture" },
    { value: "art",       label: "Art" },
    { value: "lighting",  label: "Lighting" },
    { value: "bath",      label: "Bath" },
    { value: "bedding",   label: "Bedding" },
    { value: "decor",     label: "Decor" },
    { value: "dining",    label: "Dining" },
    { value: "kitchen",   label: "Kitchen" },
    { value: "outdoors",  label: "Outdoors" },
    { value: "rugs",      label: "Rugs" },
  ],
  design_elements: [
    { value: "people_print",       label: "People & Print" },
    { value: "typography",         label: "Text & Typography" },
    { value: "shapes",             label: "Shapes" },
    { value: "frames_borders",     label: "Frames & Borders" },
    { value: "magazine_articles",  label: "Magazine Articles" },
    { value: "writings_pictures",  label: "Writings & Pictures" },
    { value: "scenes",             label: "Scenes (empty rooms)" },
    { value: "paints",             label: "Paint chips & colors" },
  ],
};

export const ALL_CATEGORY_VALUES = CATEGORIES.map(c => c.value);
export const ALL_SUBCATEGORY_VALUES = Object.values(SUBCATEGORIES).flat().map(s => s.value);

export function getSubcats(category) {
  return SUBCATEGORIES[category] || [];
}

export function getCategoryLabel(value) {
  return CATEGORIES.find(c => c.value === value)?.label || value;
}
