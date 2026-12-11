package com.zhiyue.common;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpInputMessage;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class GlobalExceptionHandlerTest {

    private final GlobalExceptionHandler handler = new GlobalExceptionHandler();

    @Test
    void notFoundReturnsUnifiedResponse() {
        ResponseEntity<ApiResponse<Void>> response =
                handler.handleNotFound(new NoResourceFoundException(HttpMethod.GET, "/api/unknown"));
        assertEquals(HttpStatus.NOT_FOUND, response.getStatusCode());
        assertNotNull(response.getBody());
        assertEquals(404, response.getBody().code());
        assertEquals("接口不存在", response.getBody().message());
    }

    @Test
    void methodNotAllowedReturnsUnifiedResponse() {
        ResponseEntity<ApiResponse<Void>> response =
                handler.handleMethodNotAllowed(new HttpRequestMethodNotSupportedException("PUT"));
        assertEquals(HttpStatus.METHOD_NOT_ALLOWED, response.getStatusCode());
        assertNotNull(response.getBody());
        assertEquals(405, response.getBody().code());
    }

    @Test
    void unreadableBodyReturnsBadRequest() {
        ResponseEntity<ApiResponse<Void>> response = handler.handleUnreadable(
                new HttpMessageNotReadableException("bad json", (HttpInputMessage) null));
        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertNotNull(response.getBody());
        assertEquals(400, response.getBody().code());
    }
}
