-- Some sellers type Latin look-alike letters inside Russian words ("Eвроремонт", "Kирпичный"), which split one
-- category into two for filters and the price model. Inside words that mix both alphabets the Latin look-alikes become
-- Cyrillic; fully Latin words are untouched. Same rule as ScriptLookalikes, which applies it during collection.
CREATE FUNCTION v23_fix_lookalikes(value text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN value IS NULL OR value !~ '[A-Za-z]' OR value !~ '[А-Яа-яЁё]' THEN value ELSE (
    SELECT string_agg(CASE WHEN m.part[1] ~ '[А-Яа-яЁё]' AND m.part[1] ~ '[A-Za-z]'
                           THEN translate(m.part[1], 'ABCEHKMOPTXYaceopxy', 'АВСЕНКМОРТХУасеорху')
                           ELSE m.part[1] END, '' ORDER BY m.ord)
      FROM regexp_matches(value, '[^\s_]+|[\s_]+', 'g') WITH ORDINALITY AS m(part, ord)) END
$$;

UPDATE property_listing
   SET condition_raw        = v23_fix_lookalikes(condition_raw),
       condition_normalized = v23_fix_lookalikes(condition_normalized),
       renovation_level     = v23_fix_lookalikes(renovation_level),
       building_type        = v23_fix_lookalikes(building_type),
       housing_stock        = v23_fix_lookalikes(housing_stock),
       layout_type          = v23_fix_lookalikes(layout_type),
       construction_stage   = v23_fix_lookalikes(construction_stage),
       heating_type         = v23_fix_lookalikes(heating_type)
 WHERE concat_ws(' ', condition_raw, condition_normalized, renovation_level, building_type, housing_stock,
                 layout_type, construction_stage, heating_type) ~ '[A-Za-z][А-Яа-яЁё]|[А-Яа-яЁё][A-Za-z]';

DROP FUNCTION v23_fix_lookalikes(text);
