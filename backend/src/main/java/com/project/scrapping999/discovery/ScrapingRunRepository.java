package com.project.scrapping999.discovery;

import com.project.scrapping999.domain.ScrapingRun;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ScrapingRunRepository extends JpaRepository<ScrapingRun, UUID> {
}
