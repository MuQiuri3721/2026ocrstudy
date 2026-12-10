# 第三方许可证归档

本目录归档运行时依赖的许可证文本。Python 依赖从已安装包中提取，
Java 与前端依赖以官方仓库许可证为准，构建时未修改其许可证声明。

| 组件 | 版本 | 许可证 | 归档文件 |
|---|---|---|---|
| fastapi | 0.115.6 | 见归档文本 | pypi_fastapi.txt |
| uvicorn | 0.34.0 | BSD-3-Clause | pypi_uvicorn.txt |
| celery | 5.3.6 | BSD-3-Clause | pypi_celery.txt |
| redis | 5.2.1 | MIT | pypi_redis.txt |
| pydantic | 2.10.4 | 见归档文本 | pypi_pydantic.txt |
| pydantic-settings | 2.7.0 | MIT | pypi_pydantic_settings.txt |
| httpx | 0.28.1 | BSD-3-Clause | pypi_httpx.txt |
| numpy | 2.4.6 | 见归档文本 | pypi_numpy.txt |
| opencv-python-headless | 4.10.0.84 | Apache 2.0 | pypi_opencv_python_headless.txt |
| pypdfium2 | 4.30.0 | (Apache-2.0 OR BSD-3-Clause) AND LicenseRef-PdfiumThirdParty | pypi_pypdfium2.txt |
| pypdf | 5.1.0 | 见归档文本 | pypi_pypdf.txt |
| pillow | 10.4.0 | HPND | pypi_pillow.txt |
| onnxruntime | 1.32.0 | MIT License | pypi_onnxruntime.txt |
| faiss-cpu | 1.9.0.post1 | MIT License | pypi_faiss_cpu.txt |
| tokenizers | 0.20.3 | Apache-2.0 | 未归档（PyPI 包内版权声明） |
| pytest | 8.3.4 | MIT | pypi_pytest.txt |
| packaging | 24.2 | 见归档文本 | pypi_packaging.txt |
| rapidocr-onnxruntime | 1.4.4 | Apache-2.0 | 未随包提供 |
| paddleocr | - | 未安装 | 未归档 |
| paddlepaddle | - | 未安装 | 未归档 |

## 手工登记（Java / 前端 / 数据集）

| 组件 | 版本 | 许可证 | 官方地址 |
|---|---|---|---|
| Spring Boot | 3.2.5 | Apache-2.0 | https://github.com/spring-projects/spring-boot |
| MyBatis-Plus | 3.5.7 | Apache-2.0 | https://github.com/baomidou/mybatis-plus |
| JJWT | 0.12.6 | Apache-2.0 | https://github.com/jwtk/jjwt |
| PDFBox | 3.0.2 | Apache-2.0 | https://github.com/apache/pdfbox |
| sqlite-jdbc | 3.46.0.0 | Apache-2.0 | https://github.com/xerial/sqlite-jdbc |
| ZXing Core | 3.5.3 | Apache-2.0 | https://github.com/zxing/zxing |
| metadata-extractor | 2.19.0 | Apache-2.0 | https://github.com/drewnoakes/metadata-extractor |
| H2 Database | 2.x | MPL-2.0 / EPL-1.0 | https://github.com/h2database/h2database |
| Vue | 3.4.x | MIT | https://github.com/vuejs/core |
| Element Plus | 2.8.x | MIT | https://github.com/element-plus/element-plus |
| ECharts | 5.5.x | Apache-2.0 | https://github.com/apache/echarts |
| KaTeX | 0.16.x | MIT | https://github.com/KaTeX/KaTeX |
| Pinia | 2.2.x | MIT | https://github.com/vuejs/pinia |
| Vue Router | 4.4.x | MIT | https://github.com/vuejs/router |
| Vite | 5.4.x | MIT | https://github.com/vitejs/vite |
| cn-math-taxonomy | v2026.11.27 | CC BY-NC 4.0 | https://github.com/xiaoyang111222/cn-math-taxonomy |
| bge-small-zh-v1.5 (ONNX) | v1.5 | MIT | https://www.modelscope.cn/models/BAAI/bge-small-zh-v1.5 |
| PaddleOCR（可选 OCR） | 3.x | Apache-2.0 | https://github.com/PaddlePaddle/PaddleOCR |
| PaddlePaddle（可选 OCR 推理） | 3.x | Apache-2.0 | https://github.com/PaddlePaddle/Paddle |

## 合规说明

- 内置向量模型 `ai-service/models/bge-small-zh-v1.5/model.onnx` 来自 BAAI，MIT 许可，允许随项目分发与商用。
- 运行时 Python / Java 依赖均为 MIT、Apache-2.0、BSD 或 MPL 等商业友好协议。
- `cn-math-taxonomy` 为 CC BY-NC 4.0：比赛阶段署名使用，商业交付前须替换自建语料或取得授权。
- 项目未引入 GPL-3.0（MaxKB）与 AGPL-3.0（PyMuPDF）组件。
