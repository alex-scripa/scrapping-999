package com.project.scrapping999.http;

import java.net.URI;

public class CatalogHttpException extends RuntimeException {

    private final int statusCode;

    public CatalogHttpException(URI uri, int statusCode) {
        super("Catalog request failed with HTTP " + statusCode + ": " + uri);
        this.statusCode = statusCode;
    }

    public int statusCode() { return statusCode; }
}
