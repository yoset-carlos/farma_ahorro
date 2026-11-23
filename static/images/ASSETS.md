# Local visual assets

- `productos/*.webp`: product photographs cached from the corresponding official Inkafarma product pages. Original page and image URLs are recorded per SKU in `productos/sources.json`. Product imagery identifies the registered medicine; the selected presentation and observed price remain those in the local catalog. `artifacts/ui/fetch_catalog_images.py` refreshes this cache. If no matching photograph is available, the card displays a neutral medicine icon.

- `inicio-comparar.webp`, `inicio-fuentes.webp`, `inicio-estadisticas.webp`, `inicio-informacion.webp`: four illustrations supplied by the user for the home carousel. Converted to WebP at 1000 × 1250 pixels, preserving the complete compositions. Prices and figures inside these illustrations are visual examples, not observations from the catalog.

- `pharmacy.webp`: interior of a pharmacy, from Unsplash, photo ID `1576602976047-174e57a47881`. Source: https://images.unsplash.com/photo-1576602976047-174e57a47881 . Used under the Unsplash License: https://unsplash.com/license . Resized to 1000 px and converted to WebP. Decorative editorial context; does not depict a monitored pharmacy or verify a product.
- `mark.svg`: original FarmaAhorro pill mark, created for this project.
- Fonts: Manrope variable font from https://github.com/google/fonts/tree/main/ofl/manrope . SIL Open Font License included in `../fonts/OFL.txt`. Regular and semibold instances are used by Matplotlib.
