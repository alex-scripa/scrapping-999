package com.project.scrapping999.api;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/market")
@Tag(name = "Market analytics", description = "Медианные цены предложения по местам и их недельная динамика")
public class MarketAnalyticsController {
    private final MarketAnalyticsService market;

    public MarketAnalyticsController(MarketAnalyticsService market) {
        this.market = market;
    }

    @GetMapping("/overview")
    @Operation(summary = "Медианы по населённым пунктам и районам Кишинёва и недельные ряды (новые и все объявления на рынке)")
    public MarketAnalyticsService.MarketOverview overview(
            @RequestParam(defaultValue = "APARTMENT") String propertyType,
            @RequestParam(defaultValue = "SALE") String offerType,
            @RequestParam(defaultValue = "EUR") String currency) {
        return market.overview(new MarketAnalyticsService.Criteria(propertyType, offerType, currency));
    }
}
