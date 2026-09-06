package com.project.scrapping999.api;

import com.project.scrapping999.data.DataIntelligenceQueryService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Read-only property listing endpoints for search screens and detail views. */
@RestController
@RequestMapping("/api/v1/listings")
@Tag(name = "Property listings", description = "Поиск объявлений, карточки, атрибуты и история цены")
public class PropertyListingController {
    private final PropertyListingQueryService listings;
    private final DataIntelligenceQueryService intelligence;

    public PropertyListingController(PropertyListingQueryService listings, DataIntelligenceQueryService intelligence) {
        this.listings = listings;
        this.intelligence = intelligence;
    }

    @GetMapping
    @Operation(summary = "Поиск объявлений с фильтрами и пагинацией")
    public PropertyListingQueryService.SearchPage search(
            @RequestParam(required = false) String propertyType,
            @RequestParam(required = false) String offerType,
            @RequestParam(required = false) String region,
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String district,
            @RequestParam(required = false) BigDecimal minPriceMdl,
            @RequestParam(required = false) BigDecimal maxPriceMdl,
            @RequestParam(required = false) BigDecimal minAreaM2,
            @RequestParam(required = false) BigDecimal maxAreaM2,
            @RequestParam(required = false) Integer rooms,
            @RequestParam(required = false) Boolean isActive,
            @RequestParam(required = false, name = "q") String query,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "50") int size,
            @RequestParam(defaultValue = "firstSeenAtAsc") String sort) {
        return listings.search(new PropertyListingQueryService.SearchCriteria(propertyType, offerType, region, city, district,
                minPriceMdl, maxPriceMdl, minAreaM2, maxAreaM2, rooms, isActive, query, page, size, sort));
    }

    @GetMapping("/facets")
    @Operation(summary = "Получить значения фильтров и количества объявлений")
    public PropertyListingQueryService.FacetsResponse facets(
            @RequestParam(required = false) String propertyType,
            @RequestParam(required = false) String offerType,
            @RequestParam(required = false) String region,
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String district,
            @RequestParam(required = false) Boolean isActive) {
        return listings.facets(new PropertyListingQueryService.FacetCriteria(propertyType, offerType, region, city, district, isActive));
    }

    @GetMapping("/{id}")
    @Operation(summary = "Получить полную типизированную карточку объявления")
    public Map<String, Object> detail(@PathVariable long id) {
        return listings.detail(id);
    }

    @GetMapping("/{id}/price-history")
    @Operation(summary = "Получить историю цены объявления")
    public List<PropertyListingQueryService.PriceHistoryPoint> priceHistory(@PathVariable long id) {
        return listings.priceHistory(id);
    }

    @GetMapping("/{id}/snapshots")
    @Operation(summary = "Получить полную историю изменённых состояний объявления")
    public List<DataIntelligenceQueryService.ListingSnapshot> snapshots(@PathVariable long id) {
        listings.detail(id);
        return intelligence.snapshots(id);
    }

    @GetMapping("/{id}/lifecycle")
    @Operation(summary = "Получить события жизненного цикла объявления")
    public List<DataIntelligenceQueryService.LifecycleEvent> lifecycle(@PathVariable long id) {
        listings.detail(id);
        return intelligence.lifecycle(id);
    }

    @GetMapping("/{id}/physical-object")
    @Operation(summary = "Получить физический объект и связанные объявления-дубликаты")
    public Map<String, Object> physicalObject(@PathVariable long id) {
        listings.detail(id);
        return intelligence.objectForListing(id);
    }

    @GetMapping("/{id}/attributes")
    @Operation(summary = "Получить raw-атрибуты и удобства объявления")
    public PropertyListingQueryService.AttributesResponse attributes(
            @PathVariable long id,
            @RequestParam(defaultValue = "false") boolean includeRaw) {
        return listings.attributes(id, includeRaw);
    }

    @GetMapping("/dashboard/summary")
    @Operation(summary = "Получить агрегированную сводку для dashboard")
    public PropertyListingQueryService.DashboardSummary dashboard() {
        return listings.dashboard();
    }
}
