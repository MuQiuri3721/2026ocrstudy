package com.zhiyue.common;

import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TraceIdFilterTest {

    @Test
    void keepsIncomingTraceIdAndClearsMdc() throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.addHeader("X-Trace-Id", "tr-test-001");
        MockHttpServletResponse response = new MockHttpServletResponse();
        AtomicReference<String> insideMdc = new AtomicReference<>();

        new TraceIdFilter().doFilter(request, response, (req, res) -> insideMdc.set(MDC.get("traceId")));

        assertEquals("tr-test-001", insideMdc.get());
        assertEquals("tr-test-001", response.getHeader("X-Trace-Id"));
        assertNull(MDC.get("traceId"));
    }

    @Test
    void generatesTraceIdWhenMissing() throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest();
        MockHttpServletResponse response = new MockHttpServletResponse();

        new TraceIdFilter().doFilter(request, response, (req, res) -> {
        });

        String traceId = response.getHeader("X-Trace-Id");
        assertNotNull(traceId);
        assertTrue(traceId.startsWith("tr-"));
        assertTrue(traceId.length() > 10);
    }
}
