package com.project.scrapping999.scraping;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import java.util.concurrent.atomic.AtomicBoolean;

/** Periodically requests work and durably dispatches coalesced ticks when the worker becomes free. */
@Component
@ConditionalOnProperty(prefix = "scraping.schedule", name = "enabled", havingValue = "true")
public class ScrapingSchedule {
    private static final Logger log = LoggerFactory.getLogger(ScrapingSchedule.class);
    private final ScrapingJobService jobs;
    private final ScheduledWorkQueueService workQueue;
    private final int refreshBatchSize;
    private final AtomicBoolean dispatching = new AtomicBoolean();

    public ScrapingSchedule(ScrapingJobService jobs, ScheduledWorkQueueService workQueue,
                            @Value("${scraping.schedule.refresh-batch-size:2000}") int refreshBatchSize) {
        this.jobs = jobs;
        this.workQueue = workQueue;
        this.refreshBatchSize = refreshBatchSize;
    }

    @Scheduled(cron = "${scraping.schedule.discovery-cron:0 */15 * * * *}", zone = "Europe/Chisinau")
    public void discovery() {
        requestAndDispatch("DISCOVERY");
    }

    @Scheduled(cron = "${scraping.schedule.refresh-cron:0 5,20,35,50 * * * *}", zone = "Europe/Chisinau")
    public void refresh() {
        requestAndDispatch("DETAIL_REFRESH");
    }

    @Scheduled(fixedDelayString = "${scraping.schedule.dispatch-delay:10000ms}")
    public void dispatchPendingWork() {
        if (!dispatching.compareAndSet(false, true)) return;
        try {
            if (jobs.hasActiveJob()) return;
            var pending = workQueue.nextPending();
            if (pending.isEmpty()) return;
            var work = pending.get();
            var job = switch (work.taskType()) {
                case "DISCOVERY" -> jobs.startDiscovery();
                case "DETAIL_REFRESH" -> jobs.startScheduledDetail(refreshBatchSize, 24);
                default -> throw new IllegalStateException("Unsupported scheduled task: " + work.taskType());
            };
            if (!workQueue.markDispatched(work, job.runId())) {
                log.warn("Scheduled task {} was started as job {}, but its pending signal changed before acknowledgement",
                        work.taskType(), job.runId());
            } else {
                log.info("Dispatched scheduled task {} as job {} after {} coalesced ticks",
                        work.taskType(), job.runId(), work.pendingTickCount());
            }
        } catch (RuntimeException exception) {
            log.error("Unable to dispatch pending scheduled scraping work; the signal will remain queued", exception);
        } finally {
            dispatching.set(false);
        }
    }

    private void requestAndDispatch(String taskType) {
        try {
            workQueue.request(taskType);
            dispatchPendingWork();
        } catch (RuntimeException exception) {
            log.error("Unable to persist scheduled scraping request {}", taskType, exception);
        }
    }
}
