package com.project.scrapping999.detail;

import java.math.BigDecimal;

/** Location returned in public listing content, without seller-profile data. */
public record RawPropertyLocation(
        String country, String region, String city, String locality, String district, String subdistrict,
        String street, String streetNumber, String addressRaw, BigDecimal latitude, BigDecimal longitude) { }
