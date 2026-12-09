package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.entity.KpChunk;
import com.zhiyue.entity.VariantQuestion;
import com.zhiyue.service.ResultService;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class ResultController {

    private final ResultService resultService;

    public ResultController(ResultService resultService) {
        this.resultService = resultService;
    }

    @GetMapping("/tasks/{id}/analysis")
    public ApiResponse<Map<String, Object>> analysis(@PathVariable Long id) {
        return ApiResponse.ok(resultService.analysis(id));
    }

    @GetMapping("/tasks/{id}/variants")
    public ApiResponse<List<VariantQuestion>> variants(@PathVariable Long id) {
        return ApiResponse.ok(resultService.variants(id));
    }

    @GetMapping("/chunks/{chunkCode}")
    public ApiResponse<KpChunk> chunk(@PathVariable String chunkCode) {
        return ApiResponse.ok(resultService.chunk(chunkCode));
    }

    @GetMapping("/tasks/{id}/export/markdown")
    public ResponseEntity<byte[]> exportMarkdown(@PathVariable Long id) {
        byte[] content = resultService.exportMarkdown(id).getBytes(StandardCharsets.UTF_8);
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(new MediaType("text", "markdown", StandardCharsets.UTF_8));
        headers.setContentDisposition(ContentDisposition.attachment()
                .filename("zhiyue-report-" + id + ".md", StandardCharsets.UTF_8).build());
        return ResponseEntity.ok().headers(headers).body(content);
    }
}
