package com.project.scrapping999.watch;

import com.project.scrapping999.model.ModelSegment;
import com.project.scrapping999.notify.Notifier;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

/**
 * Followed listings. Every few minutes the current price and availability are compared with what was last seen;
 * a price change or a removal is sent through the notification channels and shown on the list.
 */
@Service
public class WatchlistService {
    private static final Pattern LISTING_NUMBER = Pattern.compile("(\\d{6,12})(?!.*\\d{6,12})");

    private final JdbcTemplate jdbc;
    private final Notifier notifier;

    public WatchlistService(JdbcTemplate jdbc, Notifier notifier) {
        this.jdbc = jdbc;
        this.notifier = notifier;
    }

    public record Item(long listingId, String sourceListingId, String url, String title, String city, String district,
                       BigDecimal totalAreaM2, Integer rooms, boolean active, BigDecimal priceAtAdd, BigDecimal priceEur,
                       BigDecimal changePct, Instant addedAt, Instant lastChangeAt, String verdict, BigDecimal diffPct,
                       BigDecimal estimateEur) { }

    private static final String CURRENT_PRICE = ModelSegment.PRICE_EUR;

    public List<Item> list() {
        return jdbc.query("""
                SELECT w.listing_id, p.source_listing_id, p.canonical_url, p.title, p.city, p.district, p.total_area_m2,
                       p.rooms, p.is_active, w.price_at_add, %s AS price_eur, w.added_at, w.last_change_at,
                       a.verdict, a.diff_pct, a.estimate_eur
                  FROM watched_listing w
                  JOIN property_listing p ON p.id = w.listing_id
                """.formatted(CURRENT_PRICE) + ModelSegment.PRICE_JOINS + """
                  LEFT JOIN listing_price_assessment a ON a.listing_id = p.id
                 ORDER BY w.added_at DESC
                """, (rs, n) -> {
            BigDecimal before = rs.getBigDecimal("price_at_add");
            BigDecimal now = rs.getBigDecimal("price_eur");
            BigDecimal change = before == null || now == null || before.signum() == 0 ? null
                    : now.divide(before, 6, RoundingMode.HALF_UP).subtract(BigDecimal.ONE).movePointRight(2).setScale(1, RoundingMode.HALF_UP);
            return new Item(rs.getLong("listing_id"), rs.getString("source_listing_id"), rs.getString("canonical_url"),
                    rs.getString("title"), rs.getString("city"), rs.getString("district"), rs.getBigDecimal("total_area_m2"),
                    (Integer) rs.getObject("rooms"), rs.getBoolean("is_active"), before, now, change,
                    rs.getTimestamp("added_at").toInstant(),
                    rs.getTimestamp("last_change_at") == null ? null : rs.getTimestamp("last_change_at").toInstant(),
                    rs.getString("verdict"), rs.getBigDecimal("diff_pct"), rs.getBigDecimal("estimate_eur"));
        });
    }

    /** Follows a listing given its id in our database, or else its 999.md link or number. */
    @Transactional
    public Item add(Long listingId, String url) {
        long id = listingId != null ? existing(listingId) : resolve(url);
        jdbc.update("""
                INSERT INTO watched_listing (listing_id, price_at_add, last_price_eur, last_active)
                SELECT p.id, %1$s, %1$s, p.is_active FROM property_listing p
                """.formatted(CURRENT_PRICE) + ModelSegment.PRICE_JOINS + """
                 WHERE p.id = ?
                ON CONFLICT (listing_id) DO NOTHING
                """, id);
        return list().stream().filter(i -> i.listingId() == id).findFirst().orElseThrow();
    }

    public void remove(long listingId) {
        jdbc.update("DELETE FROM watched_listing WHERE listing_id = ?", listingId);
    }

    private long existing(long listingId) {
        if (jdbc.queryForList("SELECT id FROM property_listing WHERE id = ?", Long.class, listingId).isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Объявление не найдено");
        }
        return listingId;
    }

    private long resolve(String reference) {
        String text = reference == null ? "" : reference.trim();
        Matcher matcher = LISTING_NUMBER.matcher(text);
        if (!matcher.find()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Укажите ссылку на объявление 999.md или его номер");
        List<Long> ids = jdbc.queryForList("""
                SELECT id FROM property_listing WHERE source = 'SOURCE_999_MD' AND source_listing_id = ? ORDER BY id DESC LIMIT 1
                """, Long.class, matcher.group(1));
        if (ids.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND,
                "Объявления №" + matcher.group(1) + " нет в базе. Сначала проверьте его цену — тогда оно загрузится.");
        return ids.getFirst();
    }

    /** Reports price changes and removals of followed listings since the previous check. */
    @Scheduled(initialDelayString = "${watchlist.initial-delay:PT1M}", fixedDelayString = "${watchlist.interval:PT5M}")
    public void scheduledCheck() {
        check();
    }

    public synchronized int check() {
        record Change(long id, String url, String title, BigDecimal before, BigDecimal now, boolean wasActive, boolean active) { }
        List<Change> changes = jdbc.query("""
                SELECT w.listing_id, p.canonical_url, p.title, w.last_price_eur, %s AS price_eur, w.last_active, p.is_active
                  FROM watched_listing w
                  JOIN property_listing p ON p.id = w.listing_id
                """.formatted(CURRENT_PRICE) + ModelSegment.PRICE_JOINS + """
                 WHERE w.last_price_eur IS DISTINCT FROM %s OR w.last_active <> p.is_active
                """.formatted(CURRENT_PRICE), (rs, n) -> new Change(rs.getLong(1), rs.getString(2), rs.getString(3),
                rs.getBigDecimal(4), rs.getBigDecimal(5), rs.getBoolean(6), rs.getBoolean(7)));
        for (Change c : changes) {
            String name = "«%s»".formatted(c.title() == null ? "объявление" : c.title());
            if (c.wasActive() && !c.active()) {
                notifier.send("WATCH_REMOVED", "Отслеживаемое объявление снято: %s %s".formatted(name, c.url()));
            } else if (!c.wasActive() && c.active()) {
                notifier.send("WATCH_BACK", "Отслеживаемое объявление снова активно: %s %s".formatted(name, c.url()));
            }
            if (c.before() != null && c.now() != null && c.before().compareTo(c.now()) != 0) {
                BigDecimal pct = c.now().divide(c.before(), 6, RoundingMode.HALF_UP).subtract(BigDecimal.ONE).movePointRight(2)
                        .setScale(1, RoundingMode.HALF_UP);
                notifier.send(c.now().compareTo(c.before()) < 0 ? "WATCH_PRICE_DROP" : "WATCH_PRICE_UP",
                        "Цена %s: %s € → %s € (%s%s%%) %s".formatted(name, c.before().setScale(0, RoundingMode.HALF_UP),
                                c.now().setScale(0, RoundingMode.HALF_UP), pct.signum() > 0 ? "+" : "", pct, c.url()));
            }
            jdbc.update("UPDATE watched_listing SET last_price_eur = ?, last_active = ?, last_change_at = now() WHERE listing_id = ?",
                    c.now(), c.active(), c.id());
        }
        return changes.size();
    }
}
