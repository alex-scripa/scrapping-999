package com.project.scrapping999;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@ConfigurationPropertiesScan
@EnableScheduling
public class Scrapping999Application {

    public static void main(String[] args) {
        SpringApplication.run(Scrapping999Application.class, args);
    }

}
