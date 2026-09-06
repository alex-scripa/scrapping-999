package com.project.scrapping999.http;

import com.project.scrapping999.config.ScrapingProperties;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class CatalogHttpClientConfiguration {

    @Bean
    RestClient catalogRestClient(ScrapingProperties properties) {
        SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(properties.http().connectTimeout());
        requestFactory.setReadTimeout(properties.http().responseTimeout());
        return RestClient.builder()
                .requestFactory(requestFactory)
                .defaultHeader("User-Agent", properties.http().userAgent())
                .build();
    }

    @Bean
    GlobalRequestLimiter globalRequestLimiter(ScrapingProperties properties) {
        return new GlobalRequestLimiter(
                properties.http().maximumConcurrentRequests(), properties.http().minimumRequestInterval());
    }
}
