package com.project.scrapping999.smoke;

import com.project.scrapping999.config.ScrapingProperties;
import java.io.IOException;
import java.net.HttpURLConnection;
import java.net.URI;
import java.util.HashSet;
import java.util.Set;
import org.springframework.http.HttpMethod;
import org.springframework.http.client.ClientHttpRequest;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

/** SH-001: test-only real URLConnection transport; standard JSSE chain/hostname checks retained. */
final class FixtureHttpTransport {
    private final String base;
    private final Set<URI> temporaryTlsProbes = new HashSet<>();

    FixtureHttpTransport(String base) {
        SmokeSafetyConfiguration.validateBase(base);
        this.base = base;
    }

    void validateRequest(URI uri, HttpMethod method) {
        if (method != HttpMethod.GET || uri.getRawFragment() != null || uri.getRawUserInfo() != null)
            throw new IllegalStateException("Fixture transport requires exact allowlisted HTTPS GET");
        String text = uri.toASCIIString();
        boolean allowed = text.equals(base + "/detail/fixture-sale-1") || text.equals(base + "/probe")
                || text.equals(base + "/redirect-probe");
        if (!allowed && text.startsWith(base + "/bnm?date=")) {
            String date = text.substring((base + "/bnm?date=").length());
            if (date.matches("[0-9]{2}\\.[0-9]{2}\\.[0-9]{4}")) {
                try {
                    java.time.LocalDate.parse(date, java.time.format.DateTimeFormatter.ofPattern("dd.MM.uuuu")
                            .withResolverStyle(java.time.format.ResolverStyle.STRICT));
                    allowed = true;
                } catch (java.time.DateTimeException ignored) { /* deny */ }
            }
        }
        if (!allowed && !temporaryTlsProbes.contains(uri))
            throw new IllegalStateException("Fixture transport blocked request BEFORE connection: " + uri);
    }

    void allowTlsProbe(URI uri) {
        SmokeSafetyConfiguration.validateBase("https://127.0.0.1:" + uri.getPort());
        if (!uri.toASCIIString().equals("https://127.0.0.1:" + uri.getPort() + "/probe"))
            throw new IllegalStateException("Only explicit owned TLS-negative probe URI allowed");
        temporaryTlsProbes.add(uri);
    }

    void revokeTlsProbe(URI uri) { temporaryTlsProbes.remove(uri); }

    ClientHttpRequestInterceptor rejectRedirects() {
        return (request, body, execution) -> {
            validateRequest(request.getURI(), request.getMethod());
            var response = execution.execute(request, body);
            if (response.getStatusCode().is3xxRedirection()) {
                int status = response.getStatusCode().value();
                response.close();
                throw new IOException("Fixture redirects forbidden: HTTP " + status);
            }
            return response;
        };
    }

    RestClient client(ScrapingProperties.Http properties) {
        var factory = new RequestFactory(this);
        factory.setConnectTimeout(properties.connectTimeout());
        factory.setReadTimeout(properties.responseTimeout());
        return RestClient.builder().requestFactory(factory).requestInterceptor(rejectRedirects())
                .defaultHeader("User-Agent", properties.userAgent()).build();
    }

    static class RequestFactory extends SimpleClientHttpRequestFactory {
        private final FixtureHttpTransport policy;
        RequestFactory(FixtureHttpTransport policy) { this.policy = policy; }
        @Override public ClientHttpRequest createRequest(URI uri, HttpMethod method) throws IOException {
            policy.validateRequest(uri, method); // super opens URLConnection only AFTER this check.
            return super.createRequest(uri, method);
        }
        @Override protected void prepareConnection(HttpURLConnection connection, String method) throws IOException {
            super.prepareConnection(connection, method);
            connection.setInstanceFollowRedirects(false); // super enables redirects for GET: override explicitly.
        }
    }
}
