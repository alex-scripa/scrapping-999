package com.project.scrapping999.http;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class GlobalRequestLimiterTest {

    @Test
    void interruptedWaiterDoesNotReleaseAnotherThreadsPermit() throws Exception {
        GlobalRequestLimiter limiter = new GlobalRequestLimiter(1, Duration.ZERO);
        GlobalRequestLimiter.Permit held = limiter.acquire();
        CountDownLatch waiting = new CountDownLatch(1);
        CountDownLatch waiterInterrupted = new CountDownLatch(1);
        AtomicInteger concurrent = new AtomicInteger();
        AtomicInteger maximumConcurrent = new AtomicInteger();
        CountDownLatch contendersReady = new CountDownLatch(2);
        CountDownLatch startContenders = new CountDownLatch(1);
        CountDownLatch firstEntered = new CountDownLatch(1);
        CountDownLatch secondAttemptingAcquire = new CountDownLatch(1);
        AtomicBoolean secondAcquiredPermit = new AtomicBoolean();
        CountDownLatch release = new CountDownLatch(1);

        Thread waiter = new Thread(() -> {
            waiting.countDown();
            try {
                limiter.acquire();
            } catch (IllegalStateException expected) {
                waiterInterrupted.countDown();
            }
        });
        waiter.start();
        assertTrue(waiting.await(1, TimeUnit.SECONDS));
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(1);
        while (waiter.getState() != Thread.State.WAITING && System.nanoTime() < deadline) {
            Thread.yield();
        }
        assertEquals(Thread.State.WAITING, waiter.getState());
        waiter.interrupt();
        waiter.join(1000);
        assertFalse(waiter.isAlive());
        assertEquals(0, waiterInterrupted.getCount());

        held.close();
        Runnable firstContender = () -> {
            contendersReady.countDown();
            try {
                startContenders.await();
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                return;
            }
            try (GlobalRequestLimiter.Permit ignored = limiter.acquire()) {
                int active = concurrent.incrementAndGet();
                maximumConcurrent.accumulateAndGet(active, Math::max);
                firstEntered.countDown();
                release.await(10, TimeUnit.SECONDS);
                concurrent.decrementAndGet();
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
            }
        };
        Runnable secondContender = () -> {
            contendersReady.countDown();
            try {
                startContenders.await();
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                return;
            }
            secondAttemptingAcquire.countDown();
            try (GlobalRequestLimiter.Permit ignored = limiter.acquire()) {
                secondAcquiredPermit.set(true);
                int active = concurrent.incrementAndGet();
                maximumConcurrent.accumulateAndGet(active, Math::max);
                release.await(1, TimeUnit.SECONDS);
                concurrent.decrementAndGet();
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
            }
        };
        Thread first = new Thread(firstContender, "limiter-first-contender");
        Thread second = new Thread(secondContender, "limiter-second-contender");
        // The second contender starts only after the first holds the permit; started together they race,
        // and on a slow machine the "second" could win and make the test fail for no fault of the limiter.
        first.start();
        try {
            startContenders.countDown();
            assertTrue(firstEntered.await(5, TimeUnit.SECONDS), "first contender should acquire the permit");
            second.start();
            assertTrue(contendersReady.await(5, TimeUnit.SECONDS), "both contenders must be ready");
            assertTrue(secondAttemptingAcquire.await(5, TimeUnit.SECONDS), "second contender should attempt acquisition");
            long blockedDeadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
            while (second.getState() != Thread.State.WAITING
                    && !secondAcquiredPermit.get()
                    && System.nanoTime() < blockedDeadline) {
                Thread.yield();
            }
            assertFalse(secondAcquiredPermit.get(), "second contender must remain blocked while first holds the permit");
            assertEquals(Thread.State.WAITING, second.getState(), "second contender should be waiting in semaphore acquisition");
            assertEquals(1, maximumConcurrent.get());
        } finally {
            startContenders.countDown();
            release.countDown();
            first.join(5000);
            if (second.getState() != Thread.State.NEW) second.join(5000);
        }
        assertFalse(first.isAlive());
        assertFalse(second.isAlive());
    }
}
