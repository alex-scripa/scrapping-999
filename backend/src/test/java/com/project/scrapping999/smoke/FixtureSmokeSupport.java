package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.*;
import com.project.scrapping999.Scrapping999Application;
import com.project.scrapping999.http.CatalogHttpClient;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.env.MapPropertySource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.client.ResourceAccessException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

/** No static listeners, DB connections, Spring contexts or certificate generation. */
final class FixtureSmokeSupport implements AutoCloseable {
    final FixtureHttpsServer https;
    ConfigurableApplicationContext context;
    final String base;

    FixtureSmokeSupport(String caseName) throws Exception {
        String token = System.getProperty("fixture.smoke.token");
        if (!"true".equals(System.getProperty("fixture.smoke.enabled")) || token == null || !token.matches("[0-9a-f]{24}")
                || !caseName.matches("ingest|cleanup|tables"))
            throw new IllegalStateException("Explicit owned fixture launch required BEFORE listener/startup");
        SmokeSafetyConfiguration.validateProcessEnvironment(System.getenv());
        for (String key : System.getProperties().stringPropertyNames()) {
            if (key.startsWith("spring.config.") || key.startsWith("spring.profiles.") || key.startsWith("spring.datasource.")
                    || key.startsWith("spring.flyway.") || key.startsWith("spring.main.") || key.startsWith("scraping.")
                    || key.equals("spring.application.json"))
                throw new IllegalStateException("External JVM application configuration refused BEFORE Spring: " + key);
        }
        verifyTlsArtifacts();
        https = server("server.p12");
        https.start();
        base = "https://127.0.0.1:" + https.httpsPort();
        try {
            Map<String, Object> properties = new LinkedHashMap<>();
            properties.put("spring.profiles.active", "fixture-smoke");
            properties.put("fixture.smoke.token", token);
            properties.put("listing-review.enabled", true);
            properties.put("listing-review.bearer-token", "0123456789abcdef".repeat(4)); // Synthetic, fixture-only capability.
            properties.put("spring.datasource.url", "jdbc:postgresql://127.0.0.1:5432/fixture_" + token + "_" + caseName);
            properties.put("spring.datasource.username", "smoke_" + token);
            properties.put("spring.datasource.password", System.getProperty("fixture.smoke.password", ""));
            properties.put("fixture.smoke.https-base", base);
            properties.put("fixture.smoke.detail-url", base + "/detail/fixture-sale-1");
            properties.put("scraping.detail.bnm-rates-url", base + "/bnm?date=%s");
            properties.put("scraping.graph-ql.endpoint-url", base + "/disabled-graphql");
            for (int i = 0; i < 2; i++) properties.put("scraping.discovery.catalog-segments[" + i + "].start-url", base + "/disabled-catalog");
            var application = new SpringApplication(Scrapping999Application.class, SmokeSafetyConfiguration.class);
            application.setDefaultProperties(properties);
            application.setAddCommandLineProperties(false);
            application.addInitializers(ctx -> {
                ctx.getEnvironment().getPropertySources().addFirst(new MapPropertySource("owned-fixture", properties));
                new SmokeSafetyConfiguration.Initializer(token, caseName).initialize(ctx);
            });
            context = application.run();
            assertThat(context.getBeansOfType(org.springframework.scheduling.annotation.ScheduledAnnotationBeanPostProcessor.class)).isEmpty();
            assertThat(audit().automatic.get()).isZero();
            var jdbc = context.getBean(JdbcTemplate.class);
            var applied = jdbc.queryForList("SELECT version,checksum,success FROM flyway_schema_history WHERE version IS NOT NULL ORDER BY installed_rank");
            assertThat(applied).hasSize(21);
            assertThat(applied).allMatch(row -> Boolean.TRUE.equals(row.get("success")));
            System.out.println("FIXTURE_SCHEMA " + applied);
        } catch (Throwable error) { close(); throw error; }
    }

    static FixtureHttpsServer server(String store) {
        return new FixtureHttpsServer(store);
    }

    static String resource(String path) throws Exception {
        try (var stream = FixtureSmokeSupport.class.getClassLoader().getResourceAsStream(path)) {
            if (stream == null) throw new IllegalStateException("Missing synthetic fixture " + path);
            return new String(stream.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    static void verifyTlsArtifacts() throws Exception {
        assertThat(System.getProperty("javax.net.ssl.trustStore")).isEqualTo("/smoke/tls/truststore.p12");
        assertThat(System.getProperty("javax.net.ssl.trustStoreType")).isEqualTo("PKCS12");
        KeyStore trust = loadStore("truststore.p12");
        assertThat(trust.size()).isEqualTo(1);
        assertThat(trust.isCertificateEntry("fixture-ca")).isTrue();
        var ca = (X509Certificate) trust.getCertificate("fixture-ca");
        ca.checkValidity();
        assertThat(ca.getBasicConstraints()).isGreaterThanOrEqualTo(0);
        var chain = loadStore("server.p12").getCertificateChain("server");
        assertThat(chain).hasSize(2);
        var leaf = (X509Certificate) chain[0];
        leaf.checkValidity();
        leaf.verify(ca.getPublicKey());
        assertThat(chain[1]).isEqualTo(ca);
        assertThat(leaf.getExtendedKeyUsage()).contains("1.3.6.1.5.5.7.3.1");
        assertThat(leaf.getSubjectAlternativeNames()).anyMatch(san -> Integer.valueOf(7).equals(san.get(0)) && "127.0.0.1".equals(san.get(1)));
        assertThat(Files.readString(Path.of("/smoke/tls/hashes.txt"))).contains("server.p12", "truststore.p12");
    }

    static KeyStore loadStore(String name) throws Exception {
        var store = KeyStore.getInstance("PKCS12");
        try (var input = Files.newInputStream(Path.of("/smoke/tls/" + name))) { store.load(input, "fixture-only".toCharArray()); }
        return store;
    }

    void proveProductionTlsClient() throws Exception {
        var client = context.getBean(CatalogHttpClient.class);
        var transport = context.getBean(FixtureHttpTransport.class);
        assertThat(client.get(URI.create(base + "/probe")).body()).isEqualTo("fixture-probe");
        for (String store : new String[]{"wrong-san-server.p12", "untrusted-server.p12"}) {
            var bad = server(store);
            URI probe = null;
            try {
                bad.start();
                probe = URI.create("https://127.0.0.1:" + bad.httpsPort() + "/probe");
                transport.allowTlsProbe(probe);
                assertThatThrownBy(() -> client.get(URI.create("https://127.0.0.1:" + bad.httpsPort() + "/probe")))
                        .isInstanceOf(ResourceAccessException.class).hasCauseInstanceOf(javax.net.ssl.SSLHandshakeException.class);
                assertThat(bad.requests()).isEmpty();
            } finally { if (probe != null) transport.revokeTlsProbe(probe); bad.stop(); }
        }
        assertThatThrownBy(() -> client.get(URI.create(base + "/redirect-probe")))
                .isInstanceOf(ResourceAccessException.class).hasMessageContaining("Fixture redirects forbidden");
        assertThat(https.count("/redirect-probe")).isEqualTo(2); // configured one retry
        assertThat(https.count("/redirect-target")).isZero();
        assertThat(https.unmatched()).isEmpty();
        System.out.println("FIXTURE_REDIRECT refused; targetRequestCount=0 before upsert");
        https.resetRequests();
    }

    SmokeSafetyConfiguration.CleanupObserver audit() { return context.getBean(SmokeSafetyConfiguration.CleanupObserver.class); }

    JsonNode get(String path) throws Exception {
        return get(path, 200);
    }

    JsonNode get(String path, int expectedStatus) throws Exception {
        assertThat(path).startsWith("/api/v1/");
        int port = context.getEnvironment().getRequiredProperty("local.server.port", Integer.class);
        try (var client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).followRedirects(HttpClient.Redirect.NEVER).build()) {
            var response = client.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path))
                    .timeout(Duration.ofSeconds(5)).GET().build(), HttpResponse.BodyHandlers.ofString());
            assertThat(response.statusCode()).isEqualTo(expectedStatus);
            return context.getBean(ObjectMapper.class).readTree(response.body());
        }
    }

    JsonNode post(String path, int expectedStatus) throws Exception {
        assertThat(path).startsWith("/api/v1/");
        int port = context.getEnvironment().getRequiredProperty("local.server.port", Integer.class);
        try (var client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER).build()) {
            var response = client.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path))
                    .timeout(Duration.ofSeconds(5)).POST(HttpRequest.BodyPublishers.noBody()).build(),
                    HttpResponse.BodyHandlers.ofString());
            assertThat(response.statusCode()).isEqualTo(expectedStatus);
            return context.getBean(ObjectMapper.class).readTree(response.body());
        }
    }

    @Override public void close() {
        if (context != null) context.close();
        https.stop();
    }
}
