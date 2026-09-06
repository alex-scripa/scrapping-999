package com.project.scrapping999.http;

import org.springframework.http.HttpHeaders;

public record CatalogHttpResponse(int statusCode, HttpHeaders headers, String body) {
}
