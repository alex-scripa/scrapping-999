package com.project.scrapping999.property;

import com.project.scrapping999.domain.ListingSource;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PropertyListingRepository extends JpaRepository<PropertyListing, Long> {
    Optional<PropertyListing> findBySourceAndSourceListingId(ListingSource source, String sourceListingId);
}
