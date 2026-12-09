# 知阅启思 · 封版验证清单

> 版本：v0.1.0　验证时间：2026-12-10 01:57
> 环境：Windows 10 / JDK 21（release 17）/ Maven 3.9.14 / Python 3.11.9 / Node 20

## 一、自动化验证结果

| 项目 | 命令 | 实测结果 |
|---|---|---|
| 后端单元与集成测试 | `mvn -f zhiyue-qisi/backend/pom.xml test` | Tests run: 42, Failures: 0, Errors: 0；BUILD SUCCESS |
| AI 服务测试 | `python -m pytest zhiyue-qisi/ai-service/tests/` | 58 passed |
| 知识库规模 | `python scripts/import_taxonomy.py` | 271 个高中数学知识点 |
| 知识卡片规模 | `python scripts/generate_cards.py` | 1626 条卡片，definition/method/pitfall/example 全覆盖 |
| FAISS 索引 | `python scripts/build_index.py` | chunks=1626 dim=2048 faiss=True |
| 召回延迟 | `python scripts/bench_faiss.py --rounds 200` | INDEX_P50=0.2989ms，INDEX_P95=0.7697ms |
| 七类指标 | `python scripts/run_eval.py` | 切分 100%、红笔 100%、Top-3 97.73%、Top-5 100%、双校验违规率 0.00%、拒答率 9.09%、P95 4.367ms |
| 代码卫生 | `python scripts/audit_hygiene.py` | 扫描 165 文件，TODO=0，FIXME=0，硬编码密钥=0 |
| Compose 校验 | `docker compose -f deploy/docker-compose.yml config --quiet` | 完整版与 lite 版均通过 |
| OpenAPI 契约 | YAML 解析统计 | 25 条路径 / 27 个操作（24 个对外 + 3 个内部） |
| 许可证归档 | `python scripts/collect_licenses.py` | 17 个组件，`docs/licenses/` 含 INDEX 与许可证文本 |

## 二、demo 模式端到端实测

启动：`mvn -q spring-boot:run -Dspring-boot.run.profiles=demo`

| 检查项 | 结果 |
|---|---|
| 登录 `demo / demo1234` | 成功 |
| 历史任务数 | 2 |
| 今日待复习 | 2 |
| 题目列表（任务 1） | 3 道 |
| Markdown 导出 | HTTP 200，1171 字节 |

## 三、合规与安全

- 运行时依赖均为 MIT / Apache-2.0 / BSD / MPL 等商业友好协议，未引入 GPL-3.0 与 AGPL-3.0 组件。
- `cn-math-taxonomy` 为 CC BY-NC 4.0：比赛阶段署名使用，商业交付前须替换自建语料或取得授权。
- 全仓库无硬编码真实密钥，敏感配置统一走环境变量，`.env.example` 仅保留占位符。
- 11 张用户业务表全部由 MyBatis-Plus 拦截器强制 `user_id` 隔离；跨用户越权用例全部返回 404。

## 四、已知边界

1. demo 与离线评测使用 `mock_demo` OCR 适配器与本地 mock 大模型；真实 OCR / VLM / DeepSeek 需在 `.env` 配置密钥后联调。
2. Docker 守护进程在本机未启动，镜像构建与容器运行未实测；Compose 配置已通过语法与依赖校验。
3. 前端页面由总指挥负责，本清单不包含前端验收。
4. 手写潦草字迹仍依赖人工校对，不承诺全自动识别。

## 五、封版结论

后端、AI 服务、知识库、评测与部署配置均通过当前可执行的全部验证；在配置真实密钥并启动 Docker 后，可进入真实材料联调与演示录制阶段。
