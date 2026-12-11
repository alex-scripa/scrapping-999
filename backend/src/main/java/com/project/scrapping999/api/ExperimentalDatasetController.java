package com.project.scrapping999.api;

import com.project.scrapping999.data.ExperimentalDatasetService;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/admin/experimental-datasets")
public class ExperimentalDatasetController {
    private final ListingReviewAuthorization auth;
    private final ExperimentalDatasetService datasets;
    public ExperimentalDatasetController(ListingReviewAuthorization auth,ExperimentalDatasetService datasets) { this.auth=auth; this.datasets=datasets; }
    @PostMapping
    public ResponseEntity<Map<String,Object>> freeze(@RequestHeader(value="Authorization",required=false) String token,
            @RequestBody ExperimentalDatasetService.Criteria criteria) {
        auth.require(token);
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(datasets.freeze(criteria));
    }
    @GetMapping("/{id}/examples")
    public ResponseEntity<Map<String,Object>> examples(@RequestHeader(value="Authorization",required=false) String token,@PathVariable long id,
            @RequestParam(defaultValue="0") int page,@RequestParam(defaultValue="20") int size,
            @RequestParam(defaultValue="observedAt") String sort,@RequestParam(defaultValue="desc") String direction) {
        auth.require(token);
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(datasets.examples(id,page,size,sort,direction));
    }
    @GetMapping(value="/{id}/export",produces=MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<byte[]> export(@RequestHeader(value="Authorization",required=false) String token,@PathVariable long id) {
        auth.require(token);
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).contentType(MediaType.APPLICATION_JSON)
                .body(datasets.export(id).getBytes(StandardCharsets.UTF_8));
    }
}
