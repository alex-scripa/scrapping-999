package com.project.scrapping999.catalog;

public class CatalogContractException extends RuntimeException {

    public CatalogContractException(String message) {
        super(message);
    }

    public CatalogContractException(String message, Throwable cause) {
        super(message, cause);
    }
}
