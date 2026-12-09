package com.zhiyue.dto;

public record FileUploadResponse(Long fileId, String originalName, Integer pageCount, Long size) {
}
