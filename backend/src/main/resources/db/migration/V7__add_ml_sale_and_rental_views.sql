-- Stable database contracts for the future Python ML module. They intentionally
-- expose property facts and current price subtype fields, not JPA internals.
CREATE VIEW ml_sale_properties AS
SELECT p.*, s.sale_price, s.currency AS sale_currency, s.price_mdl, s.price_eur,
       s.price_per_m2, s.price_negotiable, s.exchange_rate, s.exchange_rate_date, s.exchange_rate_source
FROM property_listing p
JOIN property_sale_listing s ON s.listing_id = p.id
WHERE p.is_active = TRUE AND p.offer_type = 'SALE';

CREATE VIEW ml_rental_properties AS
SELECT p.*, r.rent_amount, r.currency AS rent_currency, r.rent_amount_mdl, r.rent_amount_eur,
       r.rent_per_m2, r.rental_period_type, r.deposit_amount, r.deposit_currency, r.advance_months,
       r.minimum_rental_period, r.utilities_included, r.price_negotiable, r.exchange_rate,
       r.exchange_rate_date, r.exchange_rate_source
FROM property_listing p
JOIN property_rental_listing r ON r.listing_id = p.id
WHERE p.is_active = TRUE AND p.offer_type IN ('RENT_MONTHLY', 'RENT_DAILY', 'RENT_WEEKLY', 'RENT_LONG_TERM', 'RENT_OTHER');
