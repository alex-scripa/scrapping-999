package com.project.scrapping999.scraping;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Instant;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class ScrapingScheduleTest {
    @Test
    void persistsDueSignalsWhenAnotherJobIsActive() {
        ScrapingJobService jobs = mock(ScrapingJobService.class);
        ScheduledWorkQueueService workQueue = mock(ScheduledWorkQueueService.class);
        when(jobs.hasActiveJob()).thenReturn(true);
        ScrapingSchedule schedule = new ScrapingSchedule(jobs, workQueue, 2000);

        schedule.discovery();
        schedule.refresh();

        verify(workQueue).request("DISCOVERY");
        verify(workQueue).request("DETAIL_REFRESH");
        verify(jobs, never()).startDiscovery();
        verify(jobs, never()).startScheduledDetail(2000, 24);
    }

    @Test
    void dispatchesOldestQueuedDiscoveryWhenWorkerBecomesIdle() {
        ScrapingJobService jobs = mock(ScrapingJobService.class);
        ScheduledWorkQueueService workQueue = mock(ScheduledWorkQueueService.class);
        var pending = new ScheduledWorkQueueService.PendingWork("DISCOVERY", Instant.now(), 1);
        var job = new ScrapingJobService.JobRef(UUID.randomUUID(), "RUNNING", "DISCOVERY");
        when(workQueue.nextPending()).thenReturn(Optional.of(pending));
        when(jobs.startDiscovery()).thenReturn(job);
        when(workQueue.markDispatched(pending, job.runId())).thenReturn(true);
        ScrapingSchedule schedule = new ScrapingSchedule(jobs, workQueue, 2000);

        schedule.discovery();

        verify(workQueue).request("DISCOVERY");
        verify(jobs).startDiscovery();
        verify(workQueue).markDispatched(pending, job.runId());
        verify(jobs, never()).startScheduledDetail(2000, 24);
    }

    @Test
    void leavesQueuedRefreshSignalWhenJobStartFails() {
        ScrapingJobService jobs = mock(ScrapingJobService.class);
        ScheduledWorkQueueService workQueue = mock(ScheduledWorkQueueService.class);
        var pending = new ScheduledWorkQueueService.PendingWork("DETAIL_REFRESH", Instant.now(), 3);
        when(workQueue.nextPending()).thenReturn(Optional.of(pending));
        when(jobs.startScheduledDetail(2000, 24)).thenThrow(new IllegalStateException("worker busy"));
        ScrapingSchedule schedule = new ScrapingSchedule(jobs, workQueue, 2000);

        schedule.refresh();

        verify(workQueue).request("DETAIL_REFRESH");
        verify(jobs).startScheduledDetail(2000, 24);
        verify(workQueue, never()).markDispatched(org.mockito.ArgumentMatchers.any(), org.mockito.ArgumentMatchers.any());
    }
}
