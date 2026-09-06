package com.project.scrapping999.http;

import java.net.URI;

public class CatalogAccessBlockedException extends RuntimeException {

    public CatalogAccessBlockedException(URI uri, String reason) {
        super("Catalog access blocked for " + uri + ": " + reason);
    }
}
