-- Root and secondary pages in the 2026-09-01, 2026-10-01 and 2026-11-01 crawls that hit
-- DOMClobberedShadowedDocumentPropertyAccessed (4872). Rows with page = '(total)' give the number
-- of pages per date, client and page type.
WITH p AS (
  SELECT
    date,
    client,
    is_root_page,
    page,
    root_page,
    rank,
    EXISTS(SELECT 1 FROM UNNEST(features) WHERE id = '4872' AND type = 'default') AS hit
  FROM `httparchive.crawl.pages`
  WHERE date IN ('2026-09-01', '2026-10-01', '2026-11-01')
)
SELECT date, client, is_root_page, page, root_page, rank FROM p WHERE hit
UNION ALL
SELECT date, client, is_root_page, '(total)', NULL, COUNT(*) FROM p GROUP BY date, client, is_root_page
ORDER BY date, client, is_root_page, rank
