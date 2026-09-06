-- Additional typed characteristic exposed by the house catalog.
-- Unknown/future characteristics continue to be preserved in raw_attributes
-- and property_listing_attribute.
ALTER TABLE property_listing
    ADD COLUMN attic_area_m2 NUMERIC(12, 2);
