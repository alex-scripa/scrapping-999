package com.project.scrapping999.watch;

import com.project.scrapping999.api.ApiExceptionHandler.ApiError;
import org.springframework.http.HttpStatus;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/watchlist")
@Tag(name = "Watchlist", description = "Отслеживаемые объявления: изменения цены и снятие с публикации")
public class WatchlistController {
    private final WatchlistService watchlist;

    public WatchlistController(WatchlistService watchlist) {
        this.watchlist = watchlist;
    }

    public record AddRequest(Long listingId, String url) { }

    @GetMapping
    @Operation(summary = "Отслеживаемые объявления с текущей ценой и изменением с момента добавления")
    public List<WatchlistService.Item> list() {
        return watchlist.list();
    }

    @PostMapping
    @Operation(summary = "Начать отслеживать объявление (по id в базе или ссылке 999.md)")
    public WatchlistService.Item add(@RequestBody AddRequest request) {
        return watchlist.add(request.listingId(), request.url());
    }

    @DeleteMapping("/{listingId}")
    @Operation(summary = "Перестать отслеживать объявление")
    public ResponseEntity<Void> remove(@PathVariable long listingId) {
        watchlist.remove(listingId);
        return ResponseEntity.noContent().build();
    }

    @ExceptionHandler(ResponseStatusException.class)
    public ResponseEntity<ApiError> rejected(ResponseStatusException exception) {
        HttpStatus status = HttpStatus.valueOf(exception.getStatusCode().value());
        return ResponseEntity.status(status).body(new ApiError(status.name(), exception.getReason()));
    }
}
