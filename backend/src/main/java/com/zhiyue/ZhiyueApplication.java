package com.zhiyue;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@EnableScheduling
@SpringBootApplication
public class ZhiyueApplication {

    public static void main(String[] args) {
        SpringApplication.run(ZhiyueApplication.class, args);
    }
}
