package com.project.scrapping999.discovery;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/** Explicit opt-in entry point; discovery never starts merely because the application starts. */
@Component
@ConditionalOnProperty(name = "scraping.discovery.run-on-startup", havingValue = "true")
class DiscoveryOnStartupRunner implements ApplicationRunner {

    private final CatalogDiscoveryService discoveryService;

    DiscoveryOnStartupRunner(CatalogDiscoveryService discoveryService) {
        this.discoveryService = discoveryService;
    }

    @Override
    public void run(ApplicationArguments args) {
        discoveryService.discoverConfiguredSegments();
    }
}
