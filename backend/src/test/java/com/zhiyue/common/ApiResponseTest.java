package com.zhiyue.common;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class ApiResponseTest {

    @Test
    void okCarriesZeroCodeAndPayload() {
        ApiResponse<String> response = ApiResponse.ok("payload");
        assertEquals(0, response.code());
        assertEquals("ok", response.message());
        assertEquals("payload", response.data());
        assertNull(response.traceId());
    }

    @Test
    void failCarriesCodeAndNullData() {
        ApiResponse<Void> response = ApiResponse.fail(400, "参数错误");
        assertEquals(400, response.code());
        assertEquals("参数错误", response.message());
        assertNull(response.data());
    }
}
