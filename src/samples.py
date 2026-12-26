"""生成独立的教学模拟输入。已有目录绝不覆盖。"""

import argparse
from datetime import date, datetime, time
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

DEFAULT_DAY = "2026-12-27"
ROOT = Path(__file__).resolve().parents[1]
LAYOUTS = {
    "淘宝": (
        "TB",
        8,
        "订单明细",
        1,
        "店铺ID 主订单号 子订单号 规格ID 购买数量 订单状态 付款时间 商品实付 订单实付 买家运费 修改时间",
    ),
    "京东": (
        "JD",
        6,
        "商品清单",
        2,
        "店铺编码 订单号 行项目号 SKU编码 商品数量 当前状态 支付成功时间 商品支付额 订单支付额 运费 更新时间",
    ),
    "拼多多": (
        "PD",
        6,
        "订单商品",
        3,
        "店铺编号 订单编号 明细号 规格编码 件数 交易状态 支付时间 商品实付分 订单实付分 运费分 状态时间",
    ),
}
EXTRA = "支付编号 整单优惠 明细分摊"
LISTS = {
    "交件": "平台 店铺编号 统计日期 交件状态",
    "退款": "平台 店铺编号 退款编号 订单编号 状态 成功时间 商品退款 运费退款 合计",
    "成本": "平台 店铺编号 规格编号 SKU 适用日期 单位成本",
    "凭据": "平台 店铺编号 统计日期 平台净补贴 需恢复成本 退款齐全",
}


def save(path, name, headers, rows, start=1):
    book = Workbook()
    book.properties.title = "模拟数据 · " + name
    sheet = book.active
    sheet.title = name
    if start == 3:
        book.create_sheet("说明").append(["模拟数据，金额单位为分"])
    for _ in range(start - 1):
        sheet.append(["模拟数据 · " + name])
    sheet.append(headers.split())
    for row in rows:
        sheet.append(row)
    for cell in sheet[start]:
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = PatternFill("solid", fgColor="185464")
        sheet.column_dimensions[get_column_letter(cell.column)].width = 23
    sheet.freeze_panes = f"A{start + 1}"
    sheet.oddHeader.center.text = "模拟数据"
    book.create_sheet("模拟数据").append(["教学模拟数据，非真实业务资料"])
    book.save(path)


def generate(folder, day, case="demo"):
    orders = folder / "订单"
    folder.mkdir(parents=True, exist_ok=False)
    orders.mkdir()
    tables = {name: [] for name in LISTS}
    for platform, (prefix, count, sheet, start, columns) in LAYOUTS.items():
        for i in range(1, count + 1):
            shop = f"{prefix}{i:03}"
            base = [platform, shop]
            tables["交件"].append(base + [day.isoformat(), "已交文件"])
            tables["凭据"].append(base + [day.isoformat(), 0, "否", "是"])
            stamp = datetime.combine(day, time(9 + i, 15))
            paid = {"TB": str(stamp), "JD": stamp, "PD": stamp.strftime("%Y/%m/%d %H:%M:%S")}[prefix]
            rows = []
            if i == 1 or case != "check":
                values = {"TB": [(60, 30), (40, 20)], "JD": [(20, 8)], "PD": [(15, 5)]}[prefix]
                if i > 1:
                    values = [(i * 13 + count, i * 5)]
                freight = 5 if shop == "TB001" else 0
                total = sum(v for v, _ in values) + freight

                def money(value):
                    if prefix == "PD":
                        return value * 100
                    return f"￥{value:,}.00" if prefix == "JD" else str(value)

                for j, (amount, cost) in enumerate(values, 1):
                    spec = f"S{j}"
                    rows.append(
                        [
                            shop,
                            "00001",
                            f"{j:03}",
                            spec,
                            1,
                            "已付款",
                            paid,
                            money(amount),
                            money(total),
                            money(freight),
                            paid,
                            "P001",
                            money(0),
                            money(0),
                        ]
                    )
                    if case != "issues" or shop != "JD002":
                        tables["成本"].append(base + [spec, "SKU-" + shop + spec, day.isoformat(), cost])
                if shop == "TB001":
                    rows.append(rows[0].copy())
                    tables["退款"].append(base + ["R001", "00001", "成功", str(stamp), 10, 0, 10])
                if case != "check" and shop == "JD001":
                    tables["退款"].append(base + ["R002", "00001", "申请中", None, 5, 0, 5])
                if case == "issues":
                    if shop == "TB002":
                        rows[0][7] = "-30"
                    if shop == "PD002":
                        rows.append(rows[0].copy())
                        rows[-1][7] = 900
                    if shop == "JD003":
                        rows[0][2] = None
            save(orders / (shop + ".xlsx"), sheet, columns + " " + EXTRA, rows, start)
    for name, headers in LISTS.items():
        save(folder / (name + ".xlsx"), name, headers, tables[name])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, default=DEFAULT_DAY)
    parser.add_argument("--case", choices=["check", "demo", "issues"], default="demo")
    parser.add_argument("--dest", type=Path)
    args = parser.parse_args()
    path = args.dest or ROOT / "data/input" / args.date.isoformat()
    try:
        generate(path, args.date, args.case)
    except FileExistsError:
        parser.error("目录已存在，请用 --dest 指定新的空路径。")
    print("模拟数据已生成", path)
