from dataclasses import dataclass


@dataclass(frozen=True)
class Claim:
    claim_id: str
    text: str


def validate_citations(
    claims: list[Claim],
    citations: list[dict],
    allowed_chunk_codes: set[str],
) -> list[str]:
    """引用闭合校验（防线 A）。

    返回错误列表；为空表示通过。规则：
    1. 每条 claim 至少绑定一个 chunk_code；
    2. 所有 chunk_code 必须落在本次召回集合内；
    3. 不允许出现未定义的 claim_id。
    """
    errors: list[str] = []
    claim_ids = {c.claim_id for c in claims}

    mapping: dict[str, list[str]] = {}
    for item in citations:
        claim_id = str(item.get("claim_id", ""))
        raw_codes = item.get("chunk_codes", [])
        if isinstance(raw_codes, str):
            codes = [raw_codes] if raw_codes.strip() else []
        elif isinstance(raw_codes, list):
            codes = [str(code) for code in raw_codes]
        else:
            codes = []
        mapping.setdefault(claim_id, []).extend(codes)

    for claim in claims:
        codes = mapping.get(claim.claim_id, [])
        if not codes:
            errors.append(f"claim {claim.claim_id} 缺少引用")
            continue
        for code in codes:
            if code not in allowed_chunk_codes:
                errors.append(f"claim {claim.claim_id} 引用了未召回的 {code}")

    for claim_id in mapping:
        if claim_id not in claim_ids:
            errors.append(f"引用指向不存在的 claim {claim_id}")

    return errors
