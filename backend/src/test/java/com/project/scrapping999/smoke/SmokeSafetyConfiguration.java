package com.project.scrapping999.smoke;

import com.project.scrapping999.discovery.DiscoveryObservationService;
import java.net.URI;
import java.sql.Connection;
import java.sql.DriverManager;
import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import org.mockito.Mockito;
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.beans.factory.config.BeanFactoryPostProcessor;
import org.springframework.beans.factory.support.RootBeanDefinition;
import org.springframework.beans.factory.support.BeanDefinitionRegistry;
import org.springframework.beans.factory.config.ConfigurableListableBeanFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.ApplicationContextInitializer;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.event.ContextRefreshedEvent;
import org.springframework.scheduling.annotation.ScheduledAnnotationBeanPostProcessor;
import org.springframework.scheduling.config.TaskManagementConfigUtils;
import org.springframework.core.env.Environment;
import org.springframework.web.client.RestClient;
import com.project.scrapping999.config.ScrapingProperties;

/** Test sources only. Guard runs in initializer BEFORE refresh/DataSource/Flyway. */
@TestConfiguration(proxyBeanMethods = false)
public class SmokeSafetyConfiguration {
    static final String PROCESSOR = TaskManagementConfigUtils.SCHEDULED_ANNOTATION_PROCESSOR_BEAN_NAME;

    static String require(Function<String, String> properties, String key) {
        String value = properties.apply(key);
        if (value == null || value.isBlank()) throw new IllegalStateException("Missing explicit fixture property: " + key);
        return value;
    }

    static void equal(Function<String, String> p, String key, String expected) {
        if (!expected.equals(require(p, key))) throw new IllegalStateException("Unsafe effective property: " + key);
    }

    static void validate(Function<String, String> p, String token, String caseName) {
        if (token == null || !token.matches("[0-9a-f]{24}") || !caseName.matches("ingest|cleanup|tables"))
            throw new IllegalStateException("Invalid owned run identity");
        equal(p, "spring.profiles.active", "fixture-smoke");
        equal(p, "fixture.smoke.token", token);
        equal(p, "spring.datasource.url", "jdbc:postgresql://127.0.0.1:5432/fixture_" + token + "_" + caseName);
        equal(p, "spring.datasource.username", "smoke_" + token);
        if (!require(p, "spring.datasource.password").matches("[0-9a-f]{48}"))
            throw new IllegalStateException("Invalid fixture credentials");
        for (String key : new String[]{"spring.config.import", "spring.config.location", "spring.config.additional-location",
                "spring.profiles.include", "spring.datasource.jndi-name", "spring.flyway.url", "spring.flyway.user",
                "spring.flyway.password", "spring.datasource.hikari.data-source-class-name",
                "spring.datasource.hikari.jdbc-url", "spring.datasource.hikari.connection-init-sql"}) {
            if (p.apply(key) != null) throw new IllegalStateException("External/alternate configuration forbidden: " + key);
        }
        equal(p, "spring.flyway.enabled", "true");
        equal(p, "spring.flyway.schemas", "public");
        equal(p, "server.address", "127.0.0.1");
        equal(p, "server.port", "0");
        for (String key : new String[]{"scraping.discovery.run-on-startup", "scraping.detail.run-on-startup",
                "scraping.schedule.enabled", "scraping.graph-ql.enabled",
                "scraping.discovery.catalog-segments[0].enabled", "scraping.discovery.catalog-segments[1].enabled"}) equal(p, key, "false");
        equal(p, "scraping.discovery.observation-retention-days", "30");
        equal(p, "scraping.http.maximum-requests-per-minute", "200");
        equal(p, "scraping.http.minimum-request-interval", "300ms");
        equal(p, "scraping.http.maximum-concurrent-requests", "1");
        equal(p, "scraping.http.maximum-retry-attempts", "1");
        equal(p, "scraping.http.connect-timeout", "2s");
        equal(p, "scraping.http.response-timeout", "2s");
        String base = require(p, "fixture.smoke.https-base");
        validateBase(base);
        equal(p, "scraping.graph-ql.endpoint-url", base + "/disabled-graphql");
        equal(p, "scraping.detail.bnm-rates-url", base + "/bnm?date=%s");
        equal(p, "fixture.smoke.detail-url", base + "/detail/fixture-sale-1");
        for (int i = 0; i < 2; i++) equal(p, "scraping.discovery.catalog-segments[" + i + "].start-url", base + "/disabled-catalog");
    }

    static void validateBase(String base) {
        URI uri = URI.create(base);
        if (!"https".equals(uri.getScheme()) || !"127.0.0.1".equals(uri.getHost())
                || uri.getPort() < 1024 || uri.getPort() > 65535 || uri.getUserInfo() != null
                || !uri.getRawPath().isEmpty() || uri.getRawQuery() != null || uri.getRawFragment() != null)
            throw new IllegalStateException("Only exact fixture HTTPS loopback origin allowed");
    }

    static void validateProcessEnvironment(Map<String, String> environment) {
        for (String key : environment.keySet()) {
            String upper = key.toUpperCase(java.util.Locale.ROOT);
            if (upper.matches("(SPRING|SCRAPING|DATABASE|DATASOURCE|DOCKER)_.*") || upper.startsWith("PG")
                    || upper.matches(".*PROXY.*") || Arrays.asList("JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS", "MAVEN_OPTS").contains(upper))
                throw new IllegalStateException("Inherited process configuration forbidden: " + key);
        }
    }

    /** Invoked after ConfigurationClassPostProcessor definitions but before any ordinary beans/BPP. */
    static void suppressScheduling(ConfigurableListableBeanFactory factory) {
        if (!(factory instanceof BeanDefinitionRegistry registry) || !registry.containsBeanDefinition(PROCESSOR)
                || factory.containsSingleton(PROCESSOR)) throw new IllegalStateException("Unexpected scheduling registration/order");
        registry.removeBeanDefinition(PROCESSOR);
        if (factory.getBeanNamesForType(ScheduledAnnotationBeanPostProcessor.class, true, false).length != 0)
            throw new IllegalStateException("Unexpected second scheduling processor");
        if (factory.getBeanNamesForType(ApplicationRunner.class, true, false).length != 0
                || factory.getBeanNamesForType(CommandLineRunner.class, true, false).length != 0
                || factory.containsBeanDefinition("scrapingSchedule"))
            throw new IllegalStateException("Unexpected startup/scraping runner");
    }

    static void verifyIdentity(Connection connection, String token, String caseName) throws Exception {
        try (var statement = connection.createStatement(); var rows = statement.executeQuery(
                "SELECT current_database(),current_user,host(inet_server_addr()),inet_server_port(),"
                + "(SELECT count(*) FROM smoke_guard.identity),"
                + "(SELECT token FROM smoke_guard.identity),(SELECT case_name FROM smoke_guard.identity),"
                + "(SELECT count(*) FROM information_schema.tables WHERE table_schema='public')")) {
            if (!rows.next()) throw new IllegalStateException("Fixture DB guard BEFORE Flyway failed components: missing_result_row");
            var failed = new java.util.ArrayList<String>();
            if (!("fixture_" + token + "_" + caseName).equals(rows.getString(1))) failed.add("database");
            if (!("smoke_" + token).equals(rows.getString(2))) failed.add("user");
            if (!"127.0.0.1".equals(rows.getString(3))) failed.add("server_address");
            if (rows.getInt(4) != 5432) failed.add("server_port");
            if (rows.getInt(5) != 1) failed.add("sentinel_row_count");
            if (!token.equals(rows.getString(6))) failed.add("sentinel_token");
            if (!caseName.equals(rows.getString(7))) failed.add("sentinel_case");
            if (rows.getLong(8) != 0) failed.add("public_schema_table_count");
            if (rows.next()) failed.add("extra_result_row");
            if (!failed.isEmpty()) throw new IllegalStateException("Fixture DB guard BEFORE Flyway failed components: " + String.join(",", failed));
        }
    }

    static final class Initializer implements ApplicationContextInitializer<ConfigurableApplicationContext> {
        private final String token, caseName;
        private final IdentityVerifier verifier;
        private final Map<String, String> processEnvironment;
        Initializer(String token, String caseName) { this(token, caseName, Initializer::connectAndVerify, System.getenv()); }
        Initializer(String token, String caseName, IdentityVerifier verifier, Map<String, String> processEnvironment) {
            this.token = token; this.caseName = caseName; this.verifier = verifier; this.processEnvironment = processEnvironment;
        }
        @Override public void initialize(ConfigurableApplicationContext context) {
            var env = context.getEnvironment();
            validateProcessEnvironment(processEnvironment);
            validate(env::getProperty, token, caseName); // No connection until effective config passes.
            verifier.verify(env::getProperty, token, caseName);
            context.addBeanFactoryPostProcessor(SmokeSafetyConfiguration::suppressScheduling);
            context.addApplicationListener(event -> {
                if (event instanceof ContextRefreshedEvent && !context.getBeansOfType(ScheduledAnnotationBeanPostProcessor.class).isEmpty())
                    throw new IllegalStateException("Scheduling suppression lost");
            });
        }
        private static void connectAndVerify(Function<String, String> p, String token, String caseName) {
            DriverManager.setLoginTimeout(5);
            try (Connection connection = DriverManager.getConnection(require(p, "spring.datasource.url"),
                    require(p, "spring.datasource.username"), require(p, "spring.datasource.password"))) {
                connection.setReadOnly(true);
                verifyIdentity(connection, token, caseName);
            } catch (Exception error) { throw new IllegalStateException("Pre-refresh fixture identity refused", error); }
        }
    }

    @FunctionalInterface interface IdentityVerifier {
        void verify(Function<String, String> properties, String token, String caseName);
    }

    @Bean static CleanupObserver fixtureCleanupObserver() { return new CleanupObserver(); }

    @Bean FixtureHttpTransport fixtureHttpTransport(Environment environment) {
        return new FixtureHttpTransport(environment.getRequiredProperty("fixture.smoke.https-base"));
    }

    @Bean static BeanFactoryPostProcessor fixtureTransportOverride() {
        return factory -> {
            String name = "catalogRestClient";
            if (!(factory instanceof BeanDefinitionRegistry registry) || !registry.containsBeanDefinition(name)
                    || factory.containsSingleton(name)) throw new IllegalStateException("Unexpected HTTP transport registration/order");
            var guarded = new RootBeanDefinition(RestClient.class);
            guarded.setInstanceSupplier(() -> factory.getBean(FixtureHttpTransport.class)
                    .client(factory.getBean(ScrapingProperties.class).http()));
            registry.removeBeanDefinition(name);
            registry.registerBeanDefinition(name, guarded);
        };
    }

    static final class CleanupObserver implements BeanPostProcessor {
        final AtomicInteger automatic = new AtomicInteger(), explicit = new AtomicInteger();
        private Thread permittedThread;
        @Override public Object postProcessAfterInitialization(Object bean, String name) {
            if (!(bean instanceof DiscoveryObservationService service)) return bean;
            DiscoveryObservationService spy = Mockito.spy(service);
            Mockito.doAnswer(call -> {
                if (Thread.currentThread() != permittedThread) {
                    automatic.incrementAndGet();
                    throw new IllegalStateException("Unarmed cleanup refused BEFORE SQL");
                }
                explicit.incrementAndGet();
                return call.callRealMethod();
            }).when(spy).purgeExpiredObservations();
            return spy;
        }
        void explicitPurge(DiscoveryObservationService service) {
            if (permittedThread != null) throw new IllegalStateException("Nested cleanup");
            permittedThread = Thread.currentThread();
            try { service.purgeExpiredObservations(); } finally { permittedThread = null; }
        }
    }
}
