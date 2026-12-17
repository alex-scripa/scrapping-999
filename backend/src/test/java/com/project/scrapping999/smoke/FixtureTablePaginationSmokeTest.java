package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

/** Executes server-side sort/page assertions against only the owned disposable fixture database. */
@EnabledIfSystemProperty(named = "fixture.smoke.enabled", matches = "true")
class FixtureTablePaginationSmokeTest {
    private static final String REVIEW_TOKEN = "0123456789abcdef".repeat(4);
    private static final Instant BASE = Instant.parse("2026-01-01T00:00:00Z");
    private static final double HOUSE_LATITUDE = 45.36d;
    private static final double HOUSE_LONGITUDE = 26.56d;
    // ListingMapQueryService uses 0.00375 degrees for zoom 13–19; this fixture selects zoom 16.
    private static final double ZOOM_16_GRID_DEGREES = 0.00375d;
    private FixtureSmokeSupport fixture;

    @BeforeEach @Timeout(120) void start() throws Exception { fixture = new FixtureSmokeSupport("tables"); }
    @AfterEach void stop() { if (fixture != null) fixture.close(); }

    @Test @Timeout(30)
    void serverSortIsAppliedBeforePageLimitsForAllTableEndpoints() throws Exception {
        var jdbc = fixture.context.getBean(JdbcTemplate.class);
        var json = fixture.context.getBean(ObjectMapper.class);
        seedListings(jdbc, "apt", "APARTMENT", false, 5);
        seedListings(jdbc, "house", "HOUSE", false, 5);
        seedListings(jdbc, "review", "APARTMENT", true, 5);
        UUID runId = seedObservations(jdbc);

        verifyListingSearch();
        verifyMapCell();
        verifyObservations(runId);
        verifyAdminReviews(json);
        System.out.println("FIXTURE_TABLE_PAGINATION listings=true mapCell=true observations=true adminReviews=true pages=2 nullsLastBothDirections=true stableTies=true invalidSortRejected=true");
    }

    private void seedListings(JdbcTemplate jdbc, String prefix, String type, boolean pending, int count) {
        for (int i = 0; i < count; i++) {
            String title = switch (i) { case 0, 1 -> "Alpha"; case 2 -> "Bravo"; default -> null; };
            long listingId = jdbc.queryForObject("""
                INSERT INTO property_listing(source,source_listing_id,canonical_url,property_category,property_type,
                    offer_type,title,current_price_mdl,total_area_m2,first_seen_at,last_seen_at,is_active,
                    availability_status,reuse_review_pending,latitude,longitude)
                VALUES ('SOURCE_999_MD',?,?,?,?,'SALE',?,?,?, ?, ?,TRUE,'ACTIVE',?,?,?) RETURNING id
                """, Long.class, prefix + "-" + i, "https://fixture.invalid/" + prefix + "/" + i,
                type, type, title, i < 3 ? 100L + i : null, i < 3 ? 50L + i : null,
                timestamp(BASE.plusSeconds(i)), timestamp(BASE.plusSeconds(i)), pending, HOUSE_LATITUDE, HOUSE_LONGITUDE);
            if (pending) {
                long versionId = jdbc.queryForObject("""
                    INSERT INTO property_listing_version(listing_id,observed_at,fingerprint,payload,origin,lineage_key,review_status)
                    VALUES (?,?,?,?::jsonb,'DETAIL',?,'PENDING') RETURNING id
                    """, Long.class, listingId, timestamp(BASE.plusSeconds(i)), "fixture-review-" + i,
                    "{\"source_listing_id\":\"" + prefix + "-" + i + "\"}", "fixture-review-lineage-" + i);
                jdbc.update("UPDATE property_listing SET current_version_id=? WHERE id=?", versionId, listingId);
            }
        }
    }

    private UUID seedObservations(JdbcTemplate jdbc) {
        UUID run = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO scraping_run(id,run_type,source,status,started_at,catalog_segment)
            VALUES (?,'DISCOVERY','SOURCE_999_MD','SUCCESS',?,'FIXTURE')
            """, run, timestamp(BASE));
        for (int i = 0; i < 5; i++) {
            String title = switch (i) { case 0, 1 -> "Alpha"; case 2 -> "Bravo"; default -> null; };
            jdbc.update("""
                INSERT INTO discovery_listing_observation(scraping_run_id,source_listing_id,first_page_number,last_page_number,
                    first_position_in_page,last_position_in_page,occurrence_count,preview_title,first_observed_at,last_observed_at)
                VALUES (?,?,?,?,?,?,1,?,?,?)
                """, run, "observation-" + i, i + 1, i + 1, 1, 1, title,
                    timestamp(BASE.plusSeconds(i)), timestamp(BASE.plusSeconds(i)));
        }
        return run;
    }

    private void verifyListingSearch() throws Exception {
        String basePath = "/api/v1/listings?q=apt-&size=2";
        JsonNode defaultPage = fixture.get(basePath + "&page=0");
        assertThat(defaultPage.get("sort").asText()).isEqualTo("firstSeenAtAsc");
        assertThat(sourceIds(defaultPage.get("items"), "sourceListingId")).containsExactly("apt-0", "apt-1");
        verifyPagedTitles(basePath, "titleAsc", "titleDesc", "sourceListingId", "title",
                List.of("apt-0", "apt-1", "apt-2", "apt-3", "apt-4"),
                List.of("apt-2", "apt-1", "apt-0", "apt-4", "apt-3"), null, false);
        assertBadRequest(basePath + "&page=0&sort=notAllowed");
    }

    private void verifyMapCell() throws Exception {
        long gridY = (long) Math.floor(HOUSE_LATITUDE / ZOOM_16_GRID_DEGREES);
        long gridX = (long) Math.floor(HOUSE_LONGITUDE / ZOOM_16_GRID_DEGREES);
        String basePath = "/api/v1/listings/map/cell?propertyType=HOUSE&offerType=SALE&activeOnly=true&zoom=16&gridX=" + gridX
                + "&gridY=" + gridY + "&size=2";
        JsonNode defaultPage = fixture.get(basePath + "&page=0");
        assertThat(sourceIds(defaultPage.get("items"), "sourceListingId")).containsExactly("house-4", "house-3");
        verifyPagedTitles(basePath, "titleAsc", "titleDesc", "sourceListingId", "title",
                List.of("house-0", "house-1", "house-2", "house-3", "house-4"),
                List.of("house-2", "house-1", "house-0", "house-4", "house-3"), null, false);
        assertBadRequest(basePath + "&page=0&sort=notAllowed");
    }

    private void verifyObservations(UUID runId) throws Exception {
        String basePath = "/api/v1/scraping-runs/" + runId + "/observations?size=2";
        JsonNode defaultPage = fixture.get(basePath + "&page=0");
        assertThat(defaultPage.get("sort").asText()).isEqualTo("pageAsc");
        assertThat(sourceIds(defaultPage.get("items"), "source_listing_id"))
                .containsExactly("observation-0", "observation-1");
        verifyPagedTitles(basePath, "titleAsc", "titleDesc", "source_listing_id", "preview_title",
                List.of("observation-0", "observation-1", "observation-2", "observation-3", "observation-4"),
                List.of("observation-2", "observation-1", "observation-0", "observation-4", "observation-3"), null, false);
        assertBadRequest(basePath + "&page=0&sort=notAllowed");
    }

    private void verifyAdminReviews(ObjectMapper json) throws Exception {
        String basePath = "/api/v1/admin/listing-reviews?size=2";
        JsonNode defaultPage = requestJson("GET", basePath + "&page=0", null, REVIEW_TOKEN, json);
        assertThat(sourceIds(defaultPage.get("items"), "source_listing_id")).containsExactly("review-4", "review-3");
        verifyPagedTitles(basePath, "title", "title", "source_listing_id", "title",
                List.of("review-1", "review-0", "review-2", "review-4", "review-3"),
                List.of("review-2", "review-1", "review-0", "review-4", "review-3"), json, true);
        assertBadRequest(basePath + "&page=0&sort=notAllowed&direction=asc", REVIEW_TOKEN, json);
    }

    private void verifyPagedTitles(String basePath, String ascSort, String descSort, String idKey, String titleKey,
                                  List<String> expectedAsc, List<String> expectedDesc, ObjectMapper mapper, boolean reviews) throws Exception {
        List<String> asc = collectPages(basePath, ascSort, "asc", idKey, titleKey, mapper, reviews);
        List<String> desc = collectPages(basePath, descSort, "desc", idKey, titleKey, mapper, reviews);
        assertOrderedPageValues(asc, expectedAsc);
        assertOrderedPageValues(desc, expectedDesc);
        String pagePath = reviews ? "&sort=title&direction=asc" : "&sort=" + ascSort;
        JsonNode outOfRange = requestJson("GET", basePath + "&page=3" + pagePath, null, reviews ? REVIEW_TOKEN : null,
                mapper == null ? fixture.context.getBean(ObjectMapper.class) : mapper);
        assertThat(outOfRange.get("items").size()).isZero();
    }

    private List<String> collectPages(String basePath, String sort, String direction, String idKey, String titleKey,
                                      ObjectMapper mapper, boolean reviews) throws Exception {
        List<String> all = new ArrayList<>();
        for (int page = 0; page < 3; page++) {
            String parameters = reviews ? "&sort=" + sort + "&direction=" + direction : "&sort=" + sort;
            JsonNode body = requestJson("GET", basePath + "&page=" + page + parameters, null,
                    reviews ? REVIEW_TOKEN : null, mapper == null ? fixture.context.getBean(ObjectMapper.class) : mapper);
            JsonNode items = body.get("items");
            assertThat(body.get("page").asInt()).isEqualTo(page);
            assertThat(body.get("size").asInt()).isEqualTo(2);
            assertThat(body.get("totalElements").asLong()).isEqualTo(5L);
            if (!reviews) assertThat(body.get("totalPages").asInt()).isEqualTo(3);
            for (JsonNode item : items) {
                JsonNode title = item.get(titleKey);
                all.add((title == null || title.isNull() ? "null:" : "value:") + item.get(idKey).asText());
            }
        }
        return all;
    }

    private void assertOrderedPageValues(List<String> actual, List<String> expected) {
        assertThat(actual).containsExactly("value:" + expected.get(0), "value:" + expected.get(1), "value:" + expected.get(2),
                "null:" + expected.get(3), "null:" + expected.get(4));
    }

    private List<String> sourceIds(JsonNode rows, String key) {
        List<String> result = new ArrayList<>();
        for (JsonNode row : rows) result.add(row.get(key).asText());
        return result;
    }

    private static Timestamp timestamp(Instant value) { return Timestamp.from(value); }

    private void assertBadRequest(String path) throws Exception { assertBadRequest(path, null, fixture.context.getBean(ObjectMapper.class)); }
    private void assertBadRequest(String path, String token, ObjectMapper mapper) throws Exception {
        assertThat(request("GET", path, null, token).statusCode()).isEqualTo(400);
    }

    private JsonNode requestJson(String method, String path, String body, String token, ObjectMapper mapper) throws Exception {
        var response = request(method, path, body, token);
        assertThat(response.statusCode()).isEqualTo(200);
        return mapper.readTree(response.body());
    }

    private HttpResponse<String> request(String method, String path, String body, String token) throws Exception {
        int port = fixture.context.getEnvironment().getRequiredProperty("local.server.port", Integer.class);
        var builder = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path)).timeout(Duration.ofSeconds(5));
        if (token != null) builder.header("Authorization", "Bearer " + token);
        if (body == null) builder.method(method, HttpRequest.BodyPublishers.noBody());
        else builder.header("Content-Type", "application/json").method(method, HttpRequest.BodyPublishers.ofString(body));
        try (var client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).followRedirects(HttpClient.Redirect.NEVER).build()) {
            return client.send(builder.build(), HttpResponse.BodyHandlers.ofString());
        }
    }
}
