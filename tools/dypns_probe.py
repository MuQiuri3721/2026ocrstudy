"""阿里云短信认证服务(dypns) SendSmsVerifyCode 直连探针，打印完整响应。

用法：python tools/dypns_probe.py 18252799290
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from urllib.parse import quote

import httpx

ENDPOINT = "https://dypnsapi.aliyuncs.com/"
AK = os.environ["ALIYUN_SMS_ACCESS_KEY_ID"]
SK = os.environ["ALIYUN_SMS_ACCESS_KEY_SECRET"]


def _sign(params: dict[str, str]) -> str:
    canonical = "&".join(
        f"{quote(k, safe='~')}={quote(v, safe='~')}" for k, v in sorted(params.items())
    )
    string_to_sign = "POST&%2F&" + quote(canonical, safe="~")
    digest = hmac.new((SK + "&").encode(), string_to_sign.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


def call(extra: dict[str, str]) -> dict:
    params = {
        "AccessKeyId": AK,
        "Action": "SendSmsVerifyCode",
        "Format": "JSON",
        "RegionId": "cn-hangzhou",
        "SignatureMethod": "HMAC-SHA1",
        "SignatureNonce": uuid.uuid4().hex,
        "SignatureVersion": "1.0",
        "Timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "Version": "2017-05-25",
        **extra,
    }
    params["Signature"] = _sign(params)
    resp = httpx.post(ENDPOINT, data=params, timeout=20, trust_env=False)
    return {"status": resp.status_code, "body": resp.json() if resp.text else {}}


if __name__ == "__main__":
    phone = sys.argv[1] if len(sys.argv) > 1 else "18252799290"
    variants = [
        {
            "name": "完整参数",
            "params": {
                "PhoneNumber": phone,
                "SignName": "恒创联众",
                "TemplateCode": "100001",
                "TemplateParam": json.dumps({"code": "123456", "min": "5"}, ensure_ascii=False),
                "CodeLength": "6",
                "ValidTime": "300",
            },
        },
        {
            "name": "只给 code",
            "params": {
                "PhoneNumber": phone,
                "SignName": "恒创联众",
                "TemplateCode": "100001",
                "TemplateParam": json.dumps({"code": "123456"}, ensure_ascii=False),
            },
        },
    ]
    for variant in variants:
        print("==", variant["name"])
        print(json.dumps(call(variant["params"]), ensure_ascii=False, indent=2))
