"""知阅启思 AI 服务包入口。

PaddlePaddle 与 onnxruntime 各自静态链接了不同的 OpenMP 运行时（libiomp5md / libomp），
同一进程内先后加载会触发 "OMP: Error #15" 并直接终止进程（真实链路：bge ONNX 向量检索
先加载，PaddleOCR 识别后加载）。必须在任何原生库导入前显式允许重复 OpenMP 运行时，
否则「PaddleOCR + ONNX 检索」会在解析任务中途把 AI 服务打崩。
"""

import os

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
