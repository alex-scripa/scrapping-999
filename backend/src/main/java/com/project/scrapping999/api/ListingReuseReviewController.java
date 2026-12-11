package com.project.scrapping999.api;

import java.util.*;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/admin/listing-reviews")
public class ListingReuseReviewController {
    private final ListingReviewAuthorization auth;
    private final ListingReuseReviewService reviews;
    public ListingReuseReviewController(ListingReviewAuthorization auth, ListingReuseReviewService reviews) { this.auth=auth; this.reviews=reviews; }
    @GetMapping
    public ResponseEntity<Map<String,Object>> list(@RequestHeader(value="Authorization",required=false) String token,
        @RequestParam(defaultValue="0") int page,@RequestParam(defaultValue="20") int size,
        @RequestParam(defaultValue="observedAt") String sort,@RequestParam(defaultValue="desc") String direction) {
        auth.require(token);
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(reviews.list(page,size,sort,direction));
    }
    @PostMapping("/{listingId}/decision")
    public ResponseEntity<Void> decide(@RequestHeader(value="Authorization",required=false) String token,
        @PathVariable long listingId,@RequestBody Decision request) {
        auth.require(token); reviews.decide(listingId,request.versionId(),request.decision());
        return ResponseEntity.noContent().cacheControl(CacheControl.noStore()).build();
    }
    @GetMapping("/{listingId}/versions")
    public ResponseEntity<Map<String,Object>> history(@RequestHeader(value="Authorization",required=false) String token,@PathVariable long listingId,
        @RequestParam(defaultValue="0") int page,@RequestParam(defaultValue="20") int size,
        @RequestParam(defaultValue="observedAt") String sort,@RequestParam(defaultValue="desc") String direction) {
        auth.require(token);
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(Map.of("versions",reviews.historyPage(listingId,false,page,size,sort,direction),
            "legacyUnknownIdentityPrices",reviews.historyPage(listingId,true,page,size,sort,direction)));
    }
    public record Decision(long versionId,String decision) { }
}
