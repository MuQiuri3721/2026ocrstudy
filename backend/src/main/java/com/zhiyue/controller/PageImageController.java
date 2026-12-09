package com.zhiyue.controller;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.entity.DocPage;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.mapper.DocPageMapper;
import com.zhiyue.mapper.ParseTaskMapper;
import com.zhiyue.service.StorageService;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

@RestController
@RequestMapping("/api")
public class PageImageController {

    private final ParseTaskMapper taskMapper;
    private final DocPageMapper docPageMapper;
    private final StorageService storageService;

    public PageImageController(ParseTaskMapper taskMapper,
                               DocPageMapper docPageMapper,
                               StorageService storageService) {
        this.taskMapper = taskMapper;
        this.docPageMapper = docPageMapper;
        this.storageService = storageService;
    }

    @GetMapping("/tasks/{taskId}/pages/{pageNo}/image")
    public ResponseEntity<byte[]> image(@PathVariable Long taskId,
                                        @PathVariable Integer pageNo,
                                        @RequestParam(defaultValue = "raw") String type) {
        ParseTask task = taskMapper.selectById(taskId);
        if (task == null) {
            throw new BizException(404, "任务不存在");
        }
        DocPage page = docPageMapper.selectOne(new LambdaQueryWrapper<DocPage>()
                .eq(DocPage::getTaskId, taskId)
                .eq(DocPage::getPageNo, pageNo));
        if (page == null) {
            throw new BizException(404, "页面不存在");
        }

        String relative = "processed".equalsIgnoreCase(type)
                ? page.getProcessedImagePath()
                : page.getRawImagePath();
        Path file = storageService.resolvePreview(relative);

        try {
            byte[] content = Files.readAllBytes(file);
            MediaType mediaType = mediaType(file.getFileName().toString());
            return ResponseEntity.ok()
                    .contentType(mediaType)
                    .cacheControl(CacheControl.maxAge(60, TimeUnit.SECONDS).cachePrivate())
                    .body(content);
        } catch (IOException ex) {
            throw new BizException(500, "图片读取失败");
        }
    }

    private MediaType mediaType(String fileName) {
        String lower = fileName.toLowerCase();
        if (lower.endsWith(".png")) {
            return MediaType.IMAGE_PNG;
        }
        if (lower.endsWith(".jpg") || lower.endsWith(".jpeg")) {
            return MediaType.IMAGE_JPEG;
        }
        return MediaType.APPLICATION_OCTET_STREAM;
    }
}
