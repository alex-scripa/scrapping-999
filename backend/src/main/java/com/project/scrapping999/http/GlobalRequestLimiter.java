package com.project.scrapping999.http;

import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.Semaphore;
public class GlobalRequestLimiter {

    private final Semaphore concurrentRequests;
    private final Duration minimumInterval;
    private Instant nextRequestStart = Instant.EPOCH;

    public GlobalRequestLimiter() {
        this(1, Duration.ofSeconds(3));
    }

    GlobalRequestLimiter(int maximumConcurrentRequests, Duration minimumInterval) {
        if (maximumConcurrentRequests < 1 || minimumInterval.isNegative()) {
            throw new IllegalArgumentException("Invalid HTTP limiter settings");
        }
        this.concurrentRequests = new Semaphore(maximumConcurrentRequests);
        this.minimumInterval = minimumInterval;
    }

    public Permit acquire() {
        boolean permitAcquired = false;
        try {
            concurrentRequests.acquire();
            permitAcquired = true;
            synchronized (this) {
                Duration wait = Duration.between(Instant.now(), nextRequestStart);
                if (!wait.isNegative() && !wait.isZero()) {
                    Thread.sleep(wait);
                }
                nextRequestStart = Instant.now().plus(minimumInterval);
            }
            return new Permit(concurrentRequests);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            if (permitAcquired) {
                concurrentRequests.release();
            }
            throw new IllegalStateException("Interrupted while waiting for HTTP rate limit", exception);
        }
    }

    public static final class Permit implements AutoCloseable {
        private final Semaphore semaphore;
        private boolean released;

        private Permit(Semaphore semaphore) {
            this.semaphore = semaphore;
        }

        @Override
        public synchronized void close() {
            if (!released) {
                released = true;
                semaphore.release();
            }
        }
    }
}
