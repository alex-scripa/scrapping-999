package com.project.scrapping999.scraping;

/** Internal cooperative cancellation signal, checked between HTTP requests/batches. */
public class RunCancelledException extends RuntimeException {
    public RunCancelledException() { super("Run cancelled by API request"); }
}
