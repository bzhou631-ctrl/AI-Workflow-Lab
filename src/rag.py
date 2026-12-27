"""在本地 MVP 规则库中按业务短语检索。"""

import json
from pathlib import Path

RULES_PATH = Path(__file__).resolve().parents[1] / "prompts" / "finance_rules.json"


def retrieve_rules(query: str, limit: int = 3) -> list[dict]:
    """按命中的业务短语长度之和排序，同分按规则编号，零分不返回。"""
    if not 1 <= limit <= 3:
        raise ValueError("检索条数须在 1 至 3 之间")
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    query = "".join(query.split()).casefold()
    ranked = []
    for rule in rules:
        keywords = (keyword.casefold() for keyword in rule["keywords"])
        hits = {word for word in keywords if word in query}
        # 同一短语只计一次，命中“基础商品毛利”时不再叠加“商品毛利”。
        score = 0
        for word in hits:
            if not any(word in other for other in hits - {word}):
                score += len(word)
        if score:
            ranked.append((score, rule))
    ranked.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    return [rule for _, rule in ranked[:limit]]
