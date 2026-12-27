"""从已发布日报提取脱敏汇总，用本地规则生成可手动复制的提示词。"""

from collections import Counter
from contextlib import closing
from datetime import date

from openpyxl import load_workbook

from .rag import retrieve_rules
from .samples import LAYOUTS

# 仅统计程序生成的固定类别，禁止拼接来源、订单号、差额或未知的自由文本。
ISSUE_LABELS = {
    "完全重复": "重复行",
    "缺报": "店铺缺报",
    "零订单声明冲突": "零订单声明冲突",
    "规格映射或当日成本无法唯一确定": "规格映射或当日成本无法唯一确定",
    "SKU 或成本缺失或异常": "SKU 或成本缺失或异常",
    "金额冲突": "金额冲突",
    "整单金额冲突": "整单金额冲突",
    "商品实付与整单金额不符": "商品实付与整单金额不符",
    "负数金额": "负数金额",
    "业务编号缺失或格式错误": "业务编号缺失或格式错误",
    "未付款或非当日支付": "未付款或非当日支付",
    "未成功或非当日退款": "未成功或非当日退款",
    "退款重复": "退款重复",
    "退款事件冲突": "退款事件冲突",
    "退款资料不完整": "退款资料不完整",
    "原单关联待复核": "原单关联待复核",
    "退款拆分缺失": "退款拆分缺失",
}


def issue_counts(sheet):
    counts = Counter()
    for (reason,) in sheet.iter_rows(min_row=4, min_col=3, max_col=3, values_only=True):
        # 冲突原因的逗号后可能跟有争议金额，只保留前面的类别。
        label = ISSUE_LABELS.get(str(reason).partition("，")[0], "其他待核实")
        counts[label] += 1
    return counts


def dashboard_lines(sheet, day):
    # 只允许固定标签和已核算的数字进入提示词，未知文本可能是人工备注。
    expected, received, declared, missing, failed, disputed = (
        sheet[cell].value for cell in ("A8", "C8", "D8", "E8", "F8", "G8")
    )
    if not all(type(n) is int for n in (expected, received, declared, missing, failed, disputed)):
        raise ValueError("覆盖统计应为整数")
    lines = [
        f"统计日 {day}，覆盖 {received + declared}/{expected} 家。",
        f"缺报 {missing} 家，读取失败 {failed} 家，声明冲突 {disputed} 家。",
        "范围 | 支付 | 退款 | 净销售额 | 基础商品毛利 | 状态",
    ]
    for row in sheet.iter_rows(min_row=11, max_row=14, max_col=8, values_only=True):
        scope, _, _, *amounts, state = row
        if scope not in LAYOUTS and scope != "公司合计":
            raise ValueError("无法核实汇总范围")
        if state not in ("已核对", "不完整", "待核算"):
            state = "待核实"
        values = []
        for value in amounts:
            if type(value) in (int, float):
                values.append(f"{value:.2f}")
            else:
                values.append("待核算" if value == "待核算" else "待核实")
        lines.append(" | ".join([scope, *values, state]))
    return lines


def build_prompt(dashboard, counts, question=None):
    # 显式提问只用来检索。无命中时不能拿日报异常冒充问题的依据。
    rules = retrieve_rules("、".join(counts) if question is None else question)
    if question is None:
        task = "请用中文为财务人员撰写简短的当日经营摘要和复核建议。"
    elif not rules:
        return (
            "未命中相关规则，依据不足。不得编造数据或业务规则，禁止计算金额或修改原始数据。"
            "请只回复“依据不足，请财务复核”。"
        )
    else:
        topics = "、".join(rule["title"] for rule in rules)
        task = f"请用中文解释提问主题“{topics}”的处理口径、报表影响及复核步骤。"
    lines = [
        task,
        "以下为教学模拟数据，金额单位为元。",
        "只引用提供的数字和状态。禁止计算、重算或推算财务金额，禁止修改原始数据。",
        "不得编造数据、业务规则、趋势、同比、环比或因果关系。规则解释须逐项引用规则编号，保留方括号。",
        "只用下列依据，未覆盖的问题写“依据不足”，交财务复核。规则本身不能证明某项异常已发生。",
        "如数据不完整，开头说明覆盖范围和缺口影响。部分合计不能视为全量结果，待核算不能当作零。",
        "沿用报表的指标名称，不能把基础商品毛利写成净利润。请先列事实，再给出待核实事项。",
        "",
        "【已发布日报汇总】",
        *dashboard,
    ]
    summary = "、".join(f"{label} {count} 行" for label, count in counts.items())
    lines.extend(["异常表记录（按行）  " + (summary or "无"), "", "【检索到的业务规则】"])
    for rule in rules:
        lines.append(f"[{rule['id']}] {rule['title']}  {rule['text']}（来源 {rule['source']}）")
    if not rules:
        lines.append("未命中相关规则，依据不足，不得补充或猜测规则。")
    return "\n".join(lines)


def save_prompt(path, question=None):
    with closing(load_workbook(path, read_only=True, data_only=True)) as book:
        dashboard = dashboard_lines(book["经营日报"], date.fromisoformat(path.parent.name))
        counts = issue_counts(book["异常记录明细"])
    text = build_prompt(dashboard, counts, question)
    dest = path.with_name(path.stem + "_经营分析提示词.txt")
    with dest.open("x", encoding="utf-8") as file:
        file.write(text)
    return dest
