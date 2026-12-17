package com.project.scrapping999.model;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Periodically checks whether enough new listings arrived to retrain the price model automatically. */
@Component
@ConditionalOnProperty(name = "model.retrain.schedule-enabled", havingValue = "true", matchIfMissing = true)
public class ModelRetrainSchedule {
    private final ModelOpsService ops;

    public ModelRetrainSchedule(ModelOpsService ops) {
        this.ops = ops;
    }

    @Scheduled(fixedDelayString = "${model.retrain.check-interval:PT5M}", initialDelayString = "${model.retrain.initial-delay:PT1M}")
    public void check() {
        ops.checkAutoRetrain();
    }
}
