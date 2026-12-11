package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;
import java.time.Duration;
import java.net.URI;
import java.net.URL;
import java.net.Proxy;
import java.net.HttpURLConnection;
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.core.env.MapPropertySource;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.scheduling.annotation.ScheduledAnnotationBeanPostProcessor;
import org.springframework.jdbc.core.JdbcTemplate;
import com.project.scrapping999.discovery.DiscoveryObservationService;
import com.project.scrapping999.config.ScrapingProperties;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpRequest;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.beans.factory.support.RootBeanDefinition;
import org.springframework.web.client.RestClient;

/** Pure tests: no SpringBootApplication, real scheduler/timer, JDBC connection or listener. */
class SmokeSafetyConfigurationTest {
    static final String TOKEN = "1234567890abcdef12345678";
    static Map<String, String> safe() {
        Map<String, String> p = new HashMap<>();
        p.put("spring.profiles.active", "fixture-smoke");
        p.put("fixture.smoke.token", TOKEN);
        p.put("spring.datasource.url", "jdbc:postgresql://127.0.0.1:5432/fixture_" + TOKEN + "_ingest");
        p.put("spring.datasource.username", "smoke_" + TOKEN);
        p.put("spring.datasource.password", "a".repeat(48));
        p.put("spring.flyway.enabled", "true"); p.put("spring.flyway.schemas", "public");
        p.put("server.address", "127.0.0.1"); p.put("server.port", "0");
        for (String key : new String[]{"scraping.discovery.run-on-startup", "scraping.detail.run-on-startup", "scraping.schedule.enabled",
                "scraping.graph-ql.enabled", "scraping.discovery.catalog-segments[0].enabled", "scraping.discovery.catalog-segments[1].enabled"}) p.put(key, "false");
        p.put("scraping.discovery.observation-retention-days", "30");
        p.put("scraping.http.maximum-requests-per-minute", "200"); p.put("scraping.http.minimum-request-interval", "300ms");
        p.put("scraping.http.maximum-concurrent-requests", "1"); p.put("scraping.http.maximum-retry-attempts", "1");
        p.put("scraping.http.connect-timeout", "2s"); p.put("scraping.http.response-timeout", "2s");
        p.put("fixture.smoke.https-base", "https://127.0.0.1:18443");
        p.put("fixture.smoke.detail-url", "https://127.0.0.1:18443/detail/fixture-sale-1");
        p.put("scraping.graph-ql.endpoint-url", "https://127.0.0.1:18443/disabled-graphql");
        p.put("scraping.detail.bnm-rates-url", "https://127.0.0.1:18443/bnm?date=%s");
        for (int i = 0; i < 2; i++) p.put("scraping.discovery.catalog-segments[" + i + "].start-url", "https://127.0.0.1:18443/disabled-catalog");
        return p;
    }

    @Test void acceptsOnlyExplicitSafeEffectiveConfiguration() {
        assertThatCode(() -> SmokeSafetyConfiguration.validate(safe()::get, TOKEN, "ingest")).doesNotThrowAnyException();
        var tables = safe();
        tables.put("spring.datasource.url", "jdbc:postgresql://127.0.0.1:5432/fixture_" + TOKEN + "_tables");
        assertThatCode(() -> SmokeSafetyConfiguration.validate(tables::get, TOKEN, "tables")).doesNotThrowAnyException();
        for (String key : safe().keySet()) {
            var p = safe(); p.remove(key);
            assertThatThrownBy(() -> SmokeSafetyConfiguration.validate(p::get, TOKEN, "ingest")).as(key).isInstanceOf(RuntimeException.class);
        }
    }

    @Test void rejectsResearchDbJdbcOptionsAndWrongSentinelIdentityBeforeConnection() {
        for (String url : new String[]{"jdbc:postgresql://localhost:5432/scrapping999", "jdbc:postgresql://127.0.0.1:5432/scrapping999",
                safe().get("spring.datasource.url") + "?currentSchema=public", "jdbc:postgresql://host.docker.internal:5432/fixture_" + TOKEN,
                "jdbc:postgresql://127.0.0.1,other:5432/db"}) {
            var p = safe(); p.put("spring.datasource.url", url);
            assertThatThrownBy(() -> SmokeSafetyConfiguration.validate(p::get, TOKEN, "ingest")).isInstanceOf(IllegalStateException.class);
        }
        assertThatThrownBy(() -> SmokeSafetyConfiguration.validate(safe()::get, "wrong-token", "ingest")).isInstanceOf(IllegalStateException.class);
        assertThatThrownBy(() -> SmokeSafetyConfiguration.validate(safe()::get, TOKEN, "cleanup")).isInstanceOf(IllegalStateException.class);
    }

    @Test void rejectsHttpExternalHostsRedirectTargetsAndImports() {
        for (String base : new String[]{"http://127.0.0.1:18443", "https://999.md:18443", "https://localhost:18443",
                "https://127.0.0.1:18443/redirect", "https://u@127.0.0.1:18443", "https://127.0.0.1:18443?next=https://999.md"})
            assertThatThrownBy(() -> SmokeSafetyConfiguration.validateBase(base)).isInstanceOf(RuntimeException.class);
        for (String key : new String[]{"spring.config.import", "spring.config.location", "spring.config.additional-location", "spring.profiles.include",
                "spring.datasource.jndi-name", "spring.datasource.hikari.jdbc-url", "spring.flyway.url", "spring.datasource.hikari.connection-init-sql"}) {
            var p = safe(); p.put(key, "forbidden");
            assertThatThrownBy(() -> SmokeSafetyConfiguration.validate(p::get, TOKEN, "ingest")).as(key).isInstanceOf(IllegalStateException.class);
        }
    }

    @Test void rejectsInheritedProcessConfiguration() {
        for (String key : new String[]{"DATABASE_URL", "SPRING_CONFIG_IMPORT", "SCRAPING_SCHEDULE_ENABLED", "PGHOST", "PG_HOST",
                "HTTPS_PROXY", "http_proxy", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "MAVEN_OPTS", "DOCKER_HOST"}) {
            assertThatThrownBy(() -> SmokeSafetyConfiguration.validateProcessEnvironment(Map.of(key, "x"))).as(key).isInstanceOf(IllegalStateException.class);
        }
        assertThatCode(() -> SmokeSafetyConfiguration.validateProcessEnvironment(Map.of("PATH", "/bin", "HOME", "/root"))).doesNotThrowAnyException();
    }

    @Test void unsafeEffectiveConfigAndBadSentinelFailBeforeAnyOrdinaryBean() {
        AtomicInteger connected = new AtomicInteger(), constructed = new AtomicInteger();
        try (var context = new AnnotationConfigApplicationContext()) {
            context.registerBean("datasourceProbe", Object.class, () -> { constructed.incrementAndGet(); return new Object(); });
            var p = safe(); p.put("spring.datasource.url", "jdbc:postgresql://localhost:5432/scrapping999");
            context.getEnvironment().getPropertySources().addFirst(new MapPropertySource("fixture", new HashMap<>(p)));
            var initializer = new SmokeSafetyConfiguration.Initializer(TOKEN, "ingest", (props, token, name) -> connected.incrementAndGet(), Map.of());
            assertThatThrownBy(() -> initializer.initialize(context)).isInstanceOf(IllegalStateException.class);
            assertThat(connected.get()).isZero(); assertThat(constructed.get()).isZero();
        }
        try (var context = new AnnotationConfigApplicationContext()) {
            context.registerBean("flywayProbe", Object.class, () -> { constructed.incrementAndGet(); return new Object(); });
            context.getEnvironment().getPropertySources().addFirst(new MapPropertySource("fixture", new HashMap<>(safe())));
            var initializer = new SmokeSafetyConfiguration.Initializer(TOKEN, "ingest", (props, token, name) -> { throw new IllegalStateException("bad sentinel"); }, Map.of());
            assertThatThrownBy(() -> initializer.initialize(context)).hasMessage("bad sentinel");
            assertThat(constructed.get()).isZero();
        }
    }

    @Test void identityVerifierRejectsWrongDbUserAddressPortTokenCaseAndNonemptySchema() throws Exception {
        for (int badColumn = 0; badColumn <= 8; badColumn++) {
            Connection c = mock(Connection.class); Statement statement = mock(Statement.class); ResultSet rows = mock(ResultSet.class);
            when(c.createStatement()).thenReturn(statement); when(statement.executeQuery(anyString())).thenReturn(rows);
            when(rows.next()).thenReturn(true, false);
            when(rows.getString(1)).thenReturn("fixture_" + TOKEN + "_ingest"); when(rows.getString(2)).thenReturn("smoke_" + TOKEN);
            when(rows.getString(3)).thenReturn("127.0.0.1"); when(rows.getInt(4)).thenReturn(5432);
            when(rows.getInt(5)).thenReturn(1); when(rows.getString(6)).thenReturn(TOKEN); when(rows.getString(7)).thenReturn("ingest");
            if (badColumn == 0) assertThatCode(() -> SmokeSafetyConfiguration.verifyIdentity(c, TOKEN, "ingest")).doesNotThrowAnyException();
            else {
                if (badColumn == 4 || badColumn == 5) when(rows.getInt(badColumn)).thenReturn(-1);
                else if (badColumn == 8) when(rows.getLong(8)).thenReturn(1L);
                else when(rows.getString(badColumn)).thenReturn("wrong");
                String component = new String[]{"", "database", "user", "server_address", "server_port", "sentinel_row_count", "sentinel_token", "sentinel_case", "public_schema_table_count"}[badColumn];
                assertThatThrownBy(() -> SmokeSafetyConfiguration.verifyIdentity(c, TOKEN, "ingest"))
                        .isInstanceOf(IllegalStateException.class).hasMessageContaining(component).hasMessageNotContaining(TOKEN);
            }
            verify(statement).executeQuery(contains("host(inet_server_addr())"));
        }
    }

    @Test void identityDiagnosticsRejectMissingExtraRowsAndNonexactAddresses() throws Exception {
        for (String address : new String[]{"127.0.0.1/32", "127.0.0.2", "::1", "0.0.0.0", null}) {
            Connection c = mock(Connection.class); Statement statement = mock(Statement.class); ResultSet rows = mock(ResultSet.class);
            when(c.createStatement()).thenReturn(statement); when(statement.executeQuery(anyString())).thenReturn(rows);
            when(rows.next()).thenReturn(true, false);
            when(rows.getString(1)).thenReturn("fixture_" + TOKEN + "_ingest"); when(rows.getString(2)).thenReturn("smoke_" + TOKEN);
            when(rows.getString(3)).thenReturn(address); when(rows.getInt(4)).thenReturn(5432); when(rows.getInt(5)).thenReturn(1);
            when(rows.getString(6)).thenReturn(TOKEN); when(rows.getString(7)).thenReturn("ingest");
            assertThatThrownBy(() -> SmokeSafetyConfiguration.verifyIdentity(c, TOKEN, "ingest"))
                    .hasMessage("Fixture DB guard BEFORE Flyway failed components: server_address");
            when(rows.next()).thenReturn(false);
            assertThatThrownBy(() -> SmokeSafetyConfiguration.verifyIdentity(c, TOKEN, "ingest")).hasMessageContaining("missing_result_row");
            when(rows.getString(3)).thenReturn("127.0.0.1");
            when(rows.next()).thenReturn(true, true);
            assertThatThrownBy(() -> SmokeSafetyConfiguration.verifyIdentity(c, TOKEN, "ingest"))
                    .hasMessage("Fixture DB guard BEFORE Flyway failed components: extra_result_row");
        }
    }

    @TestConfiguration(proxyBeanMethods = false) @EnableScheduling
    static class ProbeConfig {
        @Bean TaskScheduler taskScheduler() {
            TaskScheduler scheduler = mock(TaskScheduler.class);
            doReturn(mock(ScheduledFuture.class)).when(scheduler).scheduleAtFixedRate(any(Runnable.class), any(Duration.class));
            return scheduler;
        }
        @Bean Probe probe() { return new Probe(); }
    }
    static class Probe {
        final AtomicInteger calls = new AtomicInteger();
        @Scheduled(fixedRate = 1000) public void tick() { calls.incrementAndGet(); }
    }

    @Test void schedulingIsRegisteredWithoutSuppressionButNoTimerRuns() {
        try (var context = new AnnotationConfigApplicationContext(ProbeConfig.class)) {
            assertThat(context.getBean(ScheduledAnnotationBeanPostProcessor.class).getScheduledTasks()).hasSize(1);
            verify(context.getBean(TaskScheduler.class)).scheduleAtFixedRate(any(Runnable.class), any(Duration.class));
            assertThat(context.getBean(Probe.class).calls.get()).isZero();
        }
    }

    @Test void preRefreshSuppressionRemovesProcessorBeforeScheduledProbeAndDataSource() {
        AtomicInteger sentinel = new AtomicInteger();
        try (var context = new AnnotationConfigApplicationContext()) {
            context.register(ProbeConfig.class);
            context.registerBean("datasourceProbe", Object.class, () -> {
                assertThat(sentinel.get()).isEqualTo(1);
                assertThat(context.getBeanFactory().containsBeanDefinition(SmokeSafetyConfiguration.PROCESSOR)).isFalse();
                return new Object();
            });
            context.getEnvironment().getPropertySources().addFirst(new MapPropertySource("fixture", new HashMap<>(safe())));
            new SmokeSafetyConfiguration.Initializer(TOKEN, "ingest", (p, token, name) -> sentinel.incrementAndGet(), Map.of()).initialize(context);
            context.refresh();
            assertThat(context.getBeansOfType(ScheduledAnnotationBeanPostProcessor.class)).isEmpty();
            verifyNoInteractions(context.getBean(TaskScheduler.class));
            assertThat(context.getBean(Probe.class).calls.get()).isZero();
        }
        try (var context = new AnnotationConfigApplicationContext()) {
            assertThatThrownBy(() -> SmokeSafetyConfiguration.suppressScheduling(context.getBeanFactory())).isInstanceOf(IllegalStateException.class);
        }
    }

    @Test void unarmedCleanupRefusedBeforeSqlAndExplicitCallCounted() {
        JdbcTemplate jdbc = mock(JdbcTemplate.class);
        var observer = new SmokeSafetyConfiguration.CleanupObserver();
        var service = (DiscoveryObservationService) observer.postProcessAfterInitialization(new DiscoveryObservationService(jdbc, 30), "observations");
        assertThatThrownBy(service::purgeExpiredObservations).hasMessage("Unarmed cleanup refused BEFORE SQL");
        verifyNoInteractions(jdbc);
        assertThat(observer.automatic.get()).isEqualTo(1);
        observer.explicitPurge(service);
        assertThat(observer.explicit.get()).isEqualTo(1);
        verifyNoInteractions(jdbc);
    }

    @Test void perRequestExactAllowlistRejectsBeforeOpeningAnyConnection() throws Exception {
        var transport = new FixtureHttpTransport("https://127.0.0.1:18443");
        AtomicInteger opens = new AtomicInteger();
        var factory = new FixtureHttpTransport.RequestFactory(transport) {
            @Override protected HttpURLConnection openConnection(URL url, Proxy proxy) throws IOException {
                opens.incrementAndGet(); throw new IOException("must not open");
            }
        };
        for (String uri : new String[]{"http://127.0.0.1:18443/probe", "https://999.md:18443/probe",
                "https://localhost:18443/probe", "https://127.0.0.1:18444/probe", "https://127.0.0.1:18443/redirect-target",
                "https://127.0.0.1:18443/other", "https://127.0.0.1:18443/%70robe", "https://127.0.0.1:18443/probe?next=x",
                "https://127.0.0.1:18443/probe#fragment", "https://u@127.0.0.1:18443/probe",
                "https://127.0.0.1:18443/bnm?date=29.02.2026", "https://127.0.0.1:18443/bnm?date=30.10.2026&next=x"}) {
            assertThatThrownBy(() -> factory.createRequest(URI.create(uri), HttpMethod.GET)).as(uri).isInstanceOf(IllegalStateException.class);
        }
        assertThatThrownBy(() -> factory.createRequest(URI.create("https://127.0.0.1:18443/probe"), HttpMethod.POST)).isInstanceOf(IllegalStateException.class);
        assertThat(opens.get()).isZero();
        for (String path : new String[]{"/probe", "/redirect-probe", "/detail/fixture-sale-1", "/bnm?date=30.10.2026"})
            assertThatCode(() -> transport.validateRequest(URI.create("https://127.0.0.1:18443" + path), HttpMethod.GET)).doesNotThrowAnyException();
        URI badTlsProbe = URI.create("https://127.0.0.1:19443/probe");
        transport.allowTlsProbe(badTlsProbe);
        assertThatCode(() -> transport.validateRequest(badTlsProbe, HttpMethod.GET)).doesNotThrowAnyException();
        transport.revokeTlsProbe(badTlsProbe);
        assertThatThrownBy(() -> transport.validateRequest(badTlsProbe, HttpMethod.GET)).isInstanceOf(IllegalStateException.class);
    }

    @Test void realFactoryExplicitlyDisablesAutomaticGetRedirectsWithoutConnecting() throws Exception {
        var connection = mock(HttpURLConnection.class);
        new FixtureHttpTransport.RequestFactory(new FixtureHttpTransport("https://127.0.0.1:18443")).prepareConnection(connection, "GET");
        var ordered = inOrder(connection);
        ordered.verify(connection).setInstanceFollowRedirects(true); // cached Spring behavior
        ordered.verify(connection).setInstanceFollowRedirects(false); // SH-001 override
        verify(connection, never()).connect();
    }

    @Test void all3xxResponsesRejectedAndClosedWithoutFollowingLocation() throws Exception {
        var transport = new FixtureHttpTransport("https://127.0.0.1:18443");
        HttpRequest request = mock(HttpRequest.class);
        when(request.getURI()).thenReturn(URI.create("https://127.0.0.1:18443/redirect-probe"));
        when(request.getMethod()).thenReturn(HttpMethod.GET);
        for (int status = 300; status < 400; status++) {
            ClientHttpRequestExecution execution = mock(ClientHttpRequestExecution.class);
            ClientHttpResponse response = mock(ClientHttpResponse.class);
            when(response.getStatusCode()).thenReturn(HttpStatusCode.valueOf(status));
            when(execution.execute(eq(request), any(byte[].class))).thenReturn(response);
            assertThatThrownBy(() -> transport.rejectRedirects().intercept(request, new byte[0], execution))
                    .isInstanceOf(IOException.class).hasMessageContaining("Fixture redirects forbidden");
            verify(response).close();
            verify(execution).execute(eq(request), any(byte[].class));
        }
    }

    @Test void guardedClientReplacesProductionFactoryBeforeOrdinaryBeanCreation() {
        try (var context = new AnnotationConfigApplicationContext()) {
            var original = new RootBeanDefinition(RestClient.class);
            original.setInstanceSupplier(() -> { throw new AssertionError("Unguarded factory must never instantiate"); });
            context.registerBeanDefinition("catalogRestClient", original);
            context.registerBean(FixtureHttpTransport.class, () -> new FixtureHttpTransport("https://127.0.0.1:18443"));
            context.registerBean(ScrapingProperties.class, () -> new ScrapingProperties(new ScrapingProperties.Http("fixture",
                    Duration.ofSeconds(2), Duration.ofSeconds(2), 200, Duration.ofMillis(300), 1, 1, java.util.List.of(Duration.ofMillis(1))), null, null, null));
            context.addBeanFactoryPostProcessor(SmokeSafetyConfiguration.fixtureTransportOverride());
            context.refresh();
            assertThatThrownBy(() -> context.getBean("catalogRestClient", RestClient.class).get().uri("https://999.md/probe").retrieve().body(String.class))
                    .isInstanceOf(IllegalStateException.class).hasMessageContaining("BEFORE connection");
        }
    }

    @Test void jdkFixtureRoutesAreExactWithoutStartingListenerOrLoadingKeys() {
        String base = "https://127.0.0.1:18443";
        assertThat(FixtureHttpsServer.route("GET", URI.create("/detail/fixture-sale-1"), base, "detail", "bnm").body()).isEqualTo("detail");
        assertThat(FixtureHttpsServer.route("GET", URI.create("/bnm?date=30.10.2026"), base, "detail", "bnm").body()).isEqualTo("bnm");
        assertThat(FixtureHttpsServer.route("GET", URI.create("/redirect-probe"), base, "detail", "bnm").status()).isEqualTo(302);
        assertThat(FixtureHttpsServer.route("GET", URI.create("/redirect-probe"), base, "detail", "bnm").location()).isEqualTo(base + "/redirect-target");
        for (String path : new String[]{"/other", "/%70robe", "/probe?x=1", "/bnm?date=30.10.2026&next=x", "/detail/fixture-sale-1/extra"})
            assertThat(FixtureHttpsServer.route("GET", URI.create(path), base, "detail", "bnm").status()).as(path).isEqualTo(404);
        assertThat(FixtureHttpsServer.route("POST", URI.create("/probe"), base, "detail", "bnm").status()).isEqualTo(405);
        assertThatThrownBy(() -> new FixtureHttpsServer("unowned.p12")).isInstanceOf(IllegalArgumentException.class);
        assertThat(new FixtureHttpsServer("server.p12").requests()).isEmpty();
    }
}
