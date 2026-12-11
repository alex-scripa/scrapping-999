package com.project.scrapping999.api;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;

import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;

class ListingMapQueryServiceTest {
    @Test
    void choosesCoarserCellsAtLowerZoomAndFinerCellsAtHigherZoom() {
        assertEquals(0.12, ListingMapQueryService.gridDegreesForZoom(7));
        assertEquals(0.06, ListingMapQueryService.gridDegreesForZoom(8));
        assertEquals(0.015, ListingMapQueryService.gridDegreesForZoom(10));
        assertEquals(0.00375, ListingMapQueryService.gridDegreesForZoom(15));
        assertEquals(0.00375, ListingMapQueryService.gridDegreesForZoom(19));
    }

    @Test
    void rejectsUnsupportedZoomBeforeQueryingDatabase() {
        ListingMapQueryService service = new ListingMapQueryService(mock(JdbcTemplate.class));
        assertThrows(IllegalArgumentException.class, () -> service.overview(null, null, false, 5));
        assertThrows(IllegalArgumentException.class, () -> service.overview(null, null, false, 20));
        assertThrows(IllegalArgumentException.class, () -> service.cell(null, null, false, 19, 0, 0, -1, 25, "activeDesc"));
        assertThrows(IllegalArgumentException.class, () -> service.cell(null, null, false, 19, 0, 0, 0, 51, "activeDesc"));
        assertThrows(IllegalArgumentException.class, () -> service.cell(null, null, false, 19, 0, 0, 0, 25, "unsafe"));
    }

    @Test
    void rejectsUnsupportedFilterValuesBeforeQueryingDatabase() {
        ListingMapQueryService service = new ListingMapQueryService(mock(JdbcTemplate.class));
        assertThrows(IllegalArgumentException.class, () -> service.overview("VILLA", null, false, 7));
        assertThrows(IllegalArgumentException.class, () -> service.overview(null, "PURCHASE", false, 7));
    }

    @Test
    void individualPointsRequireAValidDetailedViewport() {
        ListingMapQueryService service = new ListingMapQueryService(mock(JdbcTemplate.class));
        assertThrows(IllegalArgumentException.class,
                () -> service.points(null, null, false, 14, 47.0, 47.1, 28.7, 28.8, null));
        assertThrows(IllegalArgumentException.class,
                () -> service.points(null, null, false, 15, null, 47.1, 28.7, 28.8, null));
        assertThrows(IllegalArgumentException.class,
                () -> service.points(null, null, false, 15, 47.1, 47.0, 28.7, 28.8, null));
    }

    @Test
    void rejectsOverlongListingIdForSinglePointLookup() {
        ListingMapQueryService service = new ListingMapQueryService(mock(JdbcTemplate.class));
        assertThrows(IllegalArgumentException.class,
                () -> service.points(null, null, false, 7, null, null, null, null, "x".repeat(81)));
    }
}
