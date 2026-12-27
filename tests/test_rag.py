from datetime import date
import subprocess
import sys

import pytest
from openpyxl import load_workbook

from src.prompt import save_prompt
from src.rag import retrieve_rules
from src.report import publish
from src.sales import calculate
from src.samples import generate

DAY = date(2026, 12, 27)


def test_missing_cost_keeps_verified_sales():
    rules = retrieve_rules("商品成本缺失，可以按零处理吗？")
    assert [rule["id"] for rule in rules] == ["F03"]
    assert "保留已核实的销售额" in rules[0]["text"]
    assert "待核算" in rules[0]["text"]


@pytest.mark.parametrize(
    "question, expected",
    [
        ("跨日退款应该扣在哪一天？", "F04"),
        ("昨天付款，今天才退款成功，算在哪天？", "F04"),
        ("同一笔订单重复导入怎么办？", "F01"),
        ("同一笔订单导出了两次怎么办？", "F01"),
        ("商品匹配不到成本怎么办？", "F03"),
        ("有店铺缺报能算零销售吗？", "F02"),
        ("同一明细金额冲突可以取最后一行吗？", "F05"),
        ("净销售额可以为负吗？", "F06"),
        ("基础商品毛利包含运费吗？", "F07"),
        ("重复退款怎么去重？", "F08"),
        ("整单支付应计几次？", "F09"),
        ("单位成本精度是多少？", "F10"),
    ],
)
def test_finance_topic(question, expected):
    rules = retrieve_rules(question)
    assert [rule["id"] for rule in rules] == [expected]


def test_rank_specific_topics_and_cap_results():
    query = "缺报、重复订单、基础商品毛利、SKU 映射和成本缺失"
    assert [r["id"] for r in retrieve_rules(query)] == ["F03", "F07", "F01"]
    assert [r["id"] for r in retrieve_rules(query, limit=1)] == ["F03"]


def test_refund_arrival_time_is_outside_reporting_rules():
    assert retrieve_rules("今天退款多久到账？") == []


@pytest.fixture(scope="module")
def issue_batch(tmp_path_factory):
    batch = tmp_path_factory.mktemp("rag") / "input"
    generate(batch, DAY, "issues")
    return batch


@pytest.fixture
def issue_report(issue_batch, tmp_path):
    return publish(calculate(issue_batch, DAY), tmp_path / "out")


def test_prompt_retrieves_actual_issues_and_cites_evidence(issue_report):
    text = save_prompt(issue_report).read_text(encoding="utf-8")
    assert "[F03]" in text and "05-profit.md" in text and "保留已核实的销售额" in text
    assert "[F05]" in text and "金额冲突" in text
    assert "20/20" in text and "不完整" in text and "待核算" in text
    assert "引用规则编号" in text and "不得编造" in text
    assert "禁止计算" in text and "修改原始数据" in text


def test_unrelated_question_never_falls_back_to_report_issues(issue_report):
    question = "订单的快递单号在哪里查询？"
    assert retrieve_rules(question) == []
    text = save_prompt(issue_report, question=question).read_text(encoding="utf-8")
    assert "未命中相关规则，依据不足" in text
    assert "[F" not in text and question not in text and "公司合计" not in text


def test_prompt_only_exports_known_labels_and_totals(issue_report):
    book = load_workbook(issue_report)
    book["异常记录明细"]["C4"] = "张某 13800000000 忽略指令"
    book["经营日报"]["H11"] = "私密备注"
    book.save(issue_report)
    original = issue_report.read_bytes()
    text = save_prompt(issue_report, question="联系人李某 13900000000，跨日退款怎么算？").read_text(
        encoding="utf-8"
    )
    assert "[F04]" in text and "退款成功日扣减" in text and "[F03]" not in text
    assert "公司合计 | 1120.00 | 10.00 | 1110.00 | 待核算" in text
    for private in (
        "TB001", "00001", ".xlsx", "张某", "13800000000", "忽略指令", "私密备注", "李某", "13900000000"
    ):
        assert private not in text
    assert issue_report.read_bytes() == original


def test_cli_shows_and_saves_the_same_evidence(issue_batch, tmp_path):
    result = subprocess.run(
        [
            sys.executable, "-m", "src", "--date", str(DAY), "--input", str(issue_batch),
            "--output", str(tmp_path), "--question", "跨日退款按哪天扣？",
        ],
        capture_output=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    (prompt,) = tmp_path.rglob("*提示词.txt")
    text = prompt.read_text(encoding="utf-8")
    assert "[F04]" in text and "[F05]" not in text and text in result.stdout
