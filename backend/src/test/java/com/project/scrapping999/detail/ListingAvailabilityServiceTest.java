package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.sql.ResultSet;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;

class ListingAvailabilityServiceTest {
    private static final Instant FIRST = Instant.parse("2026-10-01T00:00:00Z");

    @ParameterizedTest
    @CsvSource({"0,0,true,1,false", "1,86399,false,1,false", "1,86400,true,2,false",
            "2,86399,false,2,false", "2,86400,true,3,true", "2,90000,true,3,true",
            "1,0,false,1,false", "1,-1,false,1,false"})
    void spacedConfirmationBoundaries(int previousCount, long seconds, boolean accepted,
                                     int expectedCount, boolean deactivated) throws Exception {
        JdbcTemplate jdbc = state(true, previousCount == 0 ? "ACTIVE" : "SUSPECTED_UNAVAILABLE",
                previousCount, previousCount == 0 ? null : FIRST);
        var result = new ListingAvailabilityService(jdbc).recordHttp404("SOURCE_999_MD", "synthetic", FIRST.plusSeconds(seconds));
        assertThat(result.listingFound()).isTrue();
        assertThat(result.confirmationCount()).isEqualTo(expectedCount);
        assertThat(result.deactivated()).isEqualTo(deactivated);
        var update = mockingDetails(jdbc).getInvocations().stream()
                .filter(i -> i.getMethod().getName().equals("update") && i.getArgument(0).toString().contains("UPDATE property_listing"))
                .findFirst().orElseThrow().getArguments();
        assertThat(update[1]).isEqualTo(deactivated ? "INACTIVE_CONFIRMED" : "SUSPECTED_UNAVAILABLE");
        assertThat(update[3]).isEqualTo(accepted);
        assertThat(update[5]).isEqualTo(!deactivated);
        assertThat(deactivationEvents(jdbc)).isEqualTo(deactivated ? 1 : 0);
    }

    @ParameterizedTest
    @CsvSource({"INACTIVE_CONFIRMED,3", "INACTIVE_LEGACY_UNCONFIRMED,0"})
    void inactiveListingsNeverEmitAnotherDeactivation(String status, int count) throws Exception {
        JdbcTemplate jdbc = state(false, status, count, FIRST);
        var result = new ListingAvailabilityService(jdbc).recordHttp404("SOURCE_999_MD", "synthetic", FIRST.plusSeconds(86400 * 3));
        assertThat(result.deactivated()).isFalse();
        assertThat(result.confirmationCount()).isEqualTo(count);
        assertThat(result.reason()).isEqualTo("ALREADY_INACTIVE_OR_CONFIRMED");
        assertThat(deactivationEvents(jdbc)).isZero();
    }

    @Test void absentListingDoesNotInventHistory() {
        JdbcTemplate jdbc = mock(JdbcTemplate.class);
        var result = new ListingAvailabilityService(jdbc).recordHttp404("SOURCE_999_MD", "synthetic", FIRST);
        assertThat(result.listingFound()).isFalse();
        assertThat(mockingDetails(jdbc).getInvocations()).noneMatch(i -> i.getMethod().getName().equals("update"));
    }

    private long deactivationEvents(JdbcTemplate jdbc) {
        return mockingDetails(jdbc).getInvocations().stream().filter(i -> i.getMethod().getName().equals("update")
                && i.getArgument(0).toString().contains("VALUES (?, 'DEACTIVATED'")).count();
    }

    @SuppressWarnings("unchecked")
    private JdbcTemplate state(boolean active, String status, int count, Instant last) throws Exception {
        JdbcTemplate jdbc = mock(JdbcTemplate.class);
        ResultSet rs = mock(ResultSet.class);
        when(rs.getLong("id")).thenReturn(1L);
        when(rs.getBoolean("is_active")).thenReturn(active);
        when(rs.getString("availability_status")).thenReturn(status);
        when(rs.getInt("http_404_confirmation_count")).thenReturn(count);
        when(rs.getTimestamp("last_http_404_at")).thenReturn(last == null ? null : Timestamp.from(last));
        doAnswer(i -> List.of(((RowMapper<?>) i.getArgument(1)).mapRow(rs, 0)))
                .when(jdbc).query(anyString(), any(RowMapper.class), eq("SOURCE_999_MD"), eq("synthetic"));
        return jdbc;
    }
}
