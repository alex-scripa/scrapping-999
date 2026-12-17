package com.project.scrapping999.api;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;
import com.project.scrapping999.data.ExperimentalDatasetService;
import org.junit.jupiter.api.Test;

class ExperimentalDatasetAuthorizationTest {
    @Test void capabilityGuardsFreezeExamplesAndExportBeforeServiceAccess() {
        var service=mock(ExperimentalDatasetService.class);
        for(var auth:new ListingReviewAuthorization[]{new ListingReviewAuthorization(false,""),new ListingReviewAuthorization(true,"a".repeat(64))}) {
            var controller=new ExperimentalDatasetController(auth,service);
            assertThatThrownBy(()->controller.freeze(null,null)).isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
            assertThatThrownBy(()->controller.examples(null,1,0,20,"observedAt","desc")).isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
            assertThatThrownBy(()->controller.export(null,1)).isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
        }
        verifyNoInteractions(service);
    }
}
