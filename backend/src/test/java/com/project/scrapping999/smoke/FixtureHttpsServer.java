package com.project.scrapping999.smoke;

import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;

/** Exact synthetic routes only. JDK HTTPS replaces unavailable WireMock/Jetty test runtime. */
final class FixtureHttpsServer {
    record Reply(int status, String type, String body, String location) { }
    private final String store;
    private final List<String> requests = new CopyOnWriteArrayList<>();
    private final List<String> unmatched = new CopyOnWriteArrayList<>();
    private HttpsServer server;
    private ThreadPoolExecutor executor;
    private volatile String detailOverride;
    private volatile java.util.concurrent.CountDownLatch detailEntered;
    private volatile java.util.concurrent.CountDownLatch detailRelease;

    FixtureHttpsServer(String store) {
        if (!List.of("server.p12", "wrong-san-server.p12", "untrusted-server.p12").contains(store))
            throw new IllegalArgumentException("Unowned fixture TLS store");
        this.store = store;
    }

    void start() throws Exception {
        if (server != null) throw new IllegalStateException("Fixture already started");
        var keys = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
        keys.init(FixtureSmokeSupport.loadStore(store), "fixture-only".toCharArray());
        var tls = SSLContext.getInstance("TLS");
        tls.init(keys.getKeyManagers(), null, null); // server identity only; client JSSE trust/hostname unchanged
        String detail = FixtureSmokeSupport.resource("smoke/sale.html");
        String bnm = FixtureSmokeSupport.resource("smoke/bnm-eur.xml");
        try {
            server = HttpsServer.create(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0), 8);
            server.setHttpsConfigurator(new HttpsConfigurator(tls));
            executor = new ThreadPoolExecutor(1, 1, 0, TimeUnit.MILLISECONDS, new ArrayBlockingQueue<>(16), runnable -> {
                Thread thread = new Thread(runnable, "fixture-https-loopback"); thread.setDaemon(true); return thread;
            }, new ThreadPoolExecutor.AbortPolicy());
            server.setExecutor(executor);
            server.createContext("/", exchange -> {
                try (exchange) {
                    String uri = exchange.getRequestURI().toASCIIString();
                    if (requests.size() >= 32) {
                        if (unmatched.size() < 32) unmatched.add("request-limit");
                        exchange.sendResponseHeaders(503, -1); return;
                    }
                    requests.add(uri);
                    if (uri.equals("/detail/fixture-sale-1") && detailEntered != null) {
                        detailEntered.countDown();
                        try {
                            if (!detailRelease.await(3, TimeUnit.SECONDS)) throw new IllegalStateException("Fixture detail gate timeout");
                        } catch (InterruptedException error) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(error);
                        }
                    }
                    Reply reply = route(exchange.getRequestMethod(), exchange.getRequestURI(),
                            "https://127.0.0.1:" + httpsPort(), detailOverride == null ? detail : detailOverride, bnm);
                    if (reply.status() == 404 || reply.status() == 405) unmatched.add(uri);
                    exchange.getResponseHeaders().set("Content-Type", reply.type());
                    if (reply.location() != null) exchange.getResponseHeaders().set("Location", reply.location());
                    byte[] bytes = reply.body().getBytes(StandardCharsets.UTF_8);
                    exchange.sendResponseHeaders(reply.status(), bytes.length);
                    exchange.getResponseBody().write(bytes);
                }
            });
            server.start();
        } catch (Exception error) { stop(); throw error; }
    }

    static Reply route(String method, URI uri, String base, String detail, String bnm) {
        if (!"GET".equals(method)) return new Reply(405, "text/plain", "GET only", null);
        String raw = uri.toASCIIString();
        if (raw.equals("/detail/fixture-sale-1")) return new Reply(200, "text/html; charset=UTF-8", detail, null);
        if (raw.matches("/bnm\\?date=[0-9]{2}\\.[0-9]{2}\\.[0-9]{4}"))
            return new Reply(200, "application/xml; charset=UTF-8", bnm, null);
        if (raw.equals("/probe")) return new Reply(200, "text/plain", "fixture-probe", null);
        if (raw.equals("/redirect-probe")) return new Reply(302, "text/plain", "redirect forbidden", base + "/redirect-target");
        if (raw.equals("/redirect-target")) return new Reply(200, "text/plain", "must-not-be-requested", null);
        return new Reply(404, "text/plain", "unmatched fixture request", null);
    }

    int httpsPort() { return server.getAddress().getPort(); }
    void overrideDetail(String body) { detailOverride = body; }
    void gateDetail(java.util.concurrent.CountDownLatch entered, java.util.concurrent.CountDownLatch release) {
        detailEntered = entered;
        detailRelease = release;
    }
    void resetDetail() { detailOverride = null; detailEntered = null; detailRelease = null; }
    long count(String exactPath) {
        return requests.stream().filter(value -> URI.create(value).getRawPath().equals(exactPath)).count();
    }
    List<String> requests() { return List.copyOf(requests); }
    List<String> unmatched() { return List.copyOf(unmatched); }
    void resetRequests() { requests.clear(); unmatched.clear(); }
    void restoreRequests(List<String> baseline) {
        requests.clear();
        requests.addAll(baseline);
        unmatched.clear();
    }
    void stop() {
        if (server != null) { server.stop(0); server = null; }
        if (executor != null) { executor.shutdownNow(); executor = null; }
    }
}
