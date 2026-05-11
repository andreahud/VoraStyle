/* Single source of truth for VoraStyle category/subcategory taxonomy.
 *
 * Phase 2 (Feb 2026): platform is now exclusively Interior Design & Aesthetics.
 * The Fashion category has been retired. "interior" is kept on disk for
 * backward-compat with existing seed data + clipper history; surfaced as "Home".
 */

export const CATEGORIES = [
  { value: "interior",        label: "Home" },
  { value: "design_elements", label: "Design Elements" },
];

export const SUBCATEGORIES = {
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
