"""只提取已发布日报首页的汇总单元格，不联网。"""

from openpyxl import load_workbook


def save_prompt(path):
    book = load_workbook(path, data_only=True)
    sheet = book["经营日报"]
    lines = [
        "请用中文为财务人员撰写简短的当日经营摘要和复核建议。以下为教学模拟数据，金额单位为元。",
        "只引用提供的数字和状态，不得编造金额、趋势、同比、环比或因果关系，不要推算未知值。",
        "如数据不完整，开头说明覆盖范围和缺口影响。部分合计不能视为全量结果，待核算不能当作零。",
        "基础商品毛利不含买家运费及其退款，不代表公司净利润。请先列事实，再给出待核实事项。",
        f"统计日 {path.parent.name}，覆盖 {sheet['C8'].value + sheet['D8'].value}/{sheet['A8'].value} 家。",
        f"缺报 {sheet['E8'].value} 家，读取失败 {sheet['F8'].value} 家，声明冲突 {sheet['G8'].value} 家。",
        "范围 | 支付 | 退款 | 净销售额 | 基础商品毛利 | 状态",
    ]
    for row in range(11, 15):
        values = [sheet.cell(row, i).value for i in (1, 4, 5, 6, 7, 8)]
        lines.append(" | ".join(f"{v:.2f}" if isinstance(v, (int, float)) else str(v) for v in values))
    dest = path.with_name(path.stem + "_经营分析提示词.txt")
    with dest.open("x", encoding="utf-8") as file:
        file.write("\n".join(lines))
    return dest
