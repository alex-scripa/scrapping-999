package com.project.scrapping999.scraping;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ScrapingJobConfiguration {
    @Bean(name = "scrapingTaskExecutor")
    public ThreadPoolTaskExecutor scrapingTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(1);
        executor.setMaxPoolSize(1);
        executor.setQueueCapacity(2);
        executor.setThreadNamePrefix("scraping-job-");
        executor.initialize();
        return executor;
    }
}
