# ADR-006: Product Variants

- Status: Accepted
- A Product represents the coffee bean identity and origin.
- A ProductVariant represents a sellable package/grind configuration.
- A variant is unique by `(product_id, weight_grams, grind_type)` and has a unique case-insensitive SKU.
- Price belongs to the variant, not the product.
