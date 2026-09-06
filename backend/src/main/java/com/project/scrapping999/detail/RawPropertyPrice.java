package com.project.scrapping999.detail;

import java.math.BigDecimal;

public record RawPropertyPrice(BigDecimal amount, String currency, Boolean negotiable) { }
