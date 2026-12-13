# 短信验证码接入手册（阿里云）

本文把"从零到真机收到验证码"拆成 3 步：**你买与开权限**、**我改配置**、**一起验证**。

代码侧已经就绪，只差 4 个值。

---

## 0. 为什么推荐「短信认证服务」

| 产品 | 个人能否开通 | 资质 | 价格 | 本项目适配 |
|---|---|---|---|---|
| **短信认证服务**（dypnsapi） | ✅ 可 | 免资质核验，用平台默认签名/模板 | 约 0.06 元/次起，阶梯降价 | `ALIYUN_SMS_API=dypns`（**推荐**） |
| 短信服务（dysmsapi） | ⚠️ 需签名+模板审核 | 个人签名常被驳回 | 约 0.045–0.055 元/条 | `ALIYUN_SMS_API=dysms` |
| 腾讯云 / 云片 | ❌ 基本要企业资质 | 要备案 | — | 不建议 |

演示用量很小：60 秒冷却 + 每号每天 5 条，答辩跑 20 条 = **约 1.2 元**，买最小资源包即可。

---

## 1. 你要做的（约 10 分钟）

### 1.1 开通并买资源包

1. 登录 [阿里云控制台](https://home.console.aliyun.com/)（支付宝实名过的账号即可）。
2. 搜索「**短信认证服务**」→ 进入产品页 → **开通服务**。
3. 左侧「**资源包**」→ 购买最小规格（通常几十元 / 几千次），或先按量付费跑通再说。
4. 左侧「**签名管理**」确认有一个可用签名（新开通一般自带「阿里云短信测试专用」之类的默认签名）。
5. 左侧「**模板管理**」确认有一个验证码模板，记下 **模板 CODE**（形如 `SMS_2xxxxxxx`），并确认模板变量名（默认是 `${code}`）。

> 如果控制台里默认签名/模板不可见，直接在产品页搜「快速入门」，按它的默认签名+默认模板走即可。

### 1.2 建一个只给短信用的 AccessKey（别用主账号 key）

1. 右上角头像 → **AccessKey 管理** → 选择「**继续使用 AccessKey**」。
2. **创建 RAM 用户**（勾选「使用永久 AccessKey 访问」）。
3. 给这个 RAM 用户授权：搜 `AliyunDypnsFullAccess` → 勾选（若用 dysms 则授 `AliyunDysmsFullAccess`）。
4. 创建完成后**立刻复制保存** AccessKey ID 和 Secret（Secret 只显示一次）。

### 1.3 把 4 个值发我

```
ALIYUN_SMS_ACCESS_KEY_ID=...
ALIYUN_SMS_ACCESS_KEY_SECRET=...
ALIYUN_SMS_SIGN_NAME=（签名原文，不是 ID）
ALIYUN_SMS_TEMPLATE_CODE=SMS_xxxxxxx
```

> Secret 属于敏感信息：你可以直接发我，我只写进本机 `.env`（已在 `.gitignore` 里，不会进仓库）；也可以自己填进 `.env` 后告诉我"填好了"。

---

## 2. 我要做的（拿到值之后 2 分钟）

```powershell
# 1) 写进 .env（不提交）
ALIYUN_SMS_API=dypns
ALIYUN_SMS_ACCESS_KEY_ID=...
ALIYUN_SMS_ACCESS_KEY_SECRET=...
ALIYUN_SMS_SIGN_NAME=...
ALIYUN_SMS_TEMPLATE_CODE=...

# 2) 先用探针直接打一次，不启动整个服务
$env:SMS_PROBE_PHONE="你的手机号"
mvn -q -Dtest=SmsProbeTest test

# 3) 通了再切服务
SMS_PROVIDER=aliyun   # 重启后端
```

`SmsProbeTest` 会把服务商**原始返回**打印出来，失败时按返回值改就行：

| 返回 Code | 含义 | 处理 |
|---|---|---|
| `OK` | 已受理 | 手机应收到短信 |
| `isv.AMOUNT_NOT_ENOUGH` | 余量不足 | 买资源包 |
| `isv.SMS_SIGNATURE_ILLEGAL` | 签名不对 | 用控制台里的签名**原文** |
| `isv.SMS_TEMPLATE_ILLEGAL` | 模板不对 | 用模板 **CODE** |
| `isv.BUSINESS_LIMIT_CONTROL` | 发太频 | 等 1 分钟 |
| `InvalidAccessKeyId.NotFound` | Key 错 | 检查 ID 与地域 |
| `SignatureDoesNotMatch` | Secret 错 | 重新复制 Secret |

---

## 3. 验证清单（通了之后我跑）

- [ ] `POST /api/auth/sms-code` 返回 200，后端日志出现 `aliyun sms accepted ... bizId=...`
- [ ] 手机真机收到 6 位数字
- [ ] 60 秒内重复请求被拒（冷却）
- [ ] 同号第 6 次被拒（每日限流）
- [ ] 错误验证码 5 次后锁定
- [ ] 注册流程走通：手机号 + 短信码 + 图形码 → 登录成功

---

## 4. 代码侧现状（已完成，不需要你动）

| 位置 | 作用 |
|---|---|
| `backend/.../service/AliyunSmsSender.java` | RPC 签名（HMAC-SHA1），`api=dypns/dysms` 双产品，错误码翻译成中文 |
| `backend/.../service/SmsSender.java` | 通道接口，`log` / `aliyun` / `webhook` 三实现按配置装配 |
| `backend/.../service/AuthService.java` | 图形码校验 → 冷却 → 日限 → 发码 → 存 Redis/H2（5 分钟有效） |
| `backend/.../service/SmsProbeTest.java` | 不启服务直接验证 Key/签名/模板 |
| `application.yml` / `.env.example` | `ALIYUN_SMS_API` 等配置项 |

换通道只改环境变量，不碰代码。

## 附：实机验证记录（2026-12-13）

### 已验证通过的配置

```dotenv
SMS_PROVIDER=aliyun
ALIYUN_SMS_API=dypns
ALIYUN_SMS_SIGN_NAME=\u6052\u521b\u8054\u4f17   # 恒创联众
ALIYUN_SMS_TEMPLATE_CODE=100001
```

### 三个必须知道的坑

1. **签名要写成 `\uXXXX` 转义**
   `.env` 被 Spring 以 `[.properties]` 方式加载，properties 默认按 ISO-8859-1 解码，
   直接写中文会变成乱码并报 `签名或者模版无效`。

2. **dypns 与 dysms 的 endpoint 不同**
   - dypns：`https://dypnsapi.aliyuncs.com/`，Action `SendSmsVerifyCode`
   - dysms：`https://dysmsapi.aliyuncs.com/`
   用错会报 `Specified api is not found, please check your url and method.`
   `AliyunSmsSender` 已按 `app.sms.aliyun.api` 自动切换。

3. **模板参数要带 `min`**
   dypns 模板内容含 `${code}` 与 `${min}`，只传 code 会报 `isv.INVALID_PARAMETERS`。

### 频控与额度

| 限制 | 值 | 触发报错 |
|---|---|---|
| 同号重发间隔 | 60 秒 | `biz.FREQUENCY` / `check frequency failed` |
| 单号每日上限 | 5 条 | 应用层 `SMS_DAILY_LIMIT` |
| 计费 | 1000 次 39 元 / 按量约 0.05 元/条 | 余额不足会被拦 |

### 端到端验证结果

| 步骤 | 结果 |
|---|---|
| 图形验证码 -> 获取短信 | `POST /api/auth/code/sms` 返回 `{"code":0}`，手机真实收到 |
| 短信验证码注册 | `POST /api/auth/register` 返回 JWT，userId=2 |
| 验证码复用 | 400「短信验证码已过期，请重新获取」，一次性 |
| 手机号登录 | `POST /api/auth/login {username:"182****9290"}` 登录成功 |
