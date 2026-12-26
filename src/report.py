"""只写结果快照。临时文件复读成功后再发布，禁止覆盖已有版本。"""

from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile
import os

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.page import PageMargins

from .intake import PLATFORMS

NAVY, TEAL, INK = "153452", "006F68", "183751"
PALE, MINT, ALERT = "EFF4FA", "E2F5EF", "FFE6D9"
MONEY = "#,##0.00;[Red](#,##0.00);0.00"
TABS = ["经营日报", "店铺汇总", "有效交易明细", "异常记录明细"]


def put(ws, row, col, value, bg="FFFFFF", fg=INK, bold=False, size=10, span=1, align="left"):
    if span > 1:
        ws.merge_cells(start_row=row, end_row=row, start_column=col, end_column=col + span - 1)
    cell = ws.cell(row, col)
    cell.value = value
    if isinstance(value, str):
        cell.data_type = "s"  # 不执行外部文本中的公式
    if isinstance(value, Decimal):
        cell.number_format = MONEY
        align = "right"
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.font = Font(name="Microsoft YaHei", size=size, bold=bold, color=fg)
    cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=True, indent=1)


def sheet(book, title, caption, widths, headers=None):
    ws = book.create_sheet(title)
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 85
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.page_margins = PageMargins(left=0.25, right=0.25, top=0.45, bottom=0.45)
    ws.sheet_properties.tabColor = "B44A25" if title == TABS[-1] else TEAL
    for i, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    put(ws, 1, 1, title + "    /    " + book.properties.subject, NAVY, "FFFFFF", True, 17, len(widths))
    put(ws, 2, 1, caption, PALE, INK, False, 10, len(widths))
    ws.row_dimensions[1].height = 42
    ws.row_dimensions[2].height = 28
    if headers:
        band(ws, 3, headers, TEAL, "FFFFFF", True)
        ws.freeze_panes = "C4"
        ws.print_title_rows = "1:3"
    return ws


def band(ws, row, values, bg=None, fg=INK, bold=False):
    for col, value in enumerate(values, 1):
        put(
            ws,
            row,
            col,
            value,
            bg or (PALE if row % 2 else "FFFFFF"),
            fg,
            bold,
            align="right" if isinstance(value, int) else "left",
        )
    ws.row_dimensions[row].height = 30


def coverage(result):
    shops = list(result.data.shops.values())
    ok = [s for s in shops if s.coverage in ("空表", "已收")]
    return [
        len(shops),
        result.data.files,
        len(ok),
        sum(s.coverage == "零订单声明" for s in shops),
        sum(s.coverage == "缺报" for s in shops),
        sum(s.coverage == "读取失败" for s in shops),
        sum(s.coverage == "声明冲突" for s in shops),
        sum(i[3] == "重复" for i in result.data.issues),
    ]


def status(result, codes):
    if any(
        c in result.payment_gaps or c in result.refund_gaps or c in result.data.unchecked for c in codes
    ):
        return "不完整"
    if any(c in result.pending for c in codes):
        return "待核算"
    return "已核对"


def amount(v):
    return v if v is not None else "待核实"


def metrics(summary):
    return [
        amount(summary.paid),
        amount(summary.refund),
        amount(summary.net),
        summary.margin if summary.margin is not None else "待核算",
    ]


def dashboard(book, r):
    state = status(r, r.shops)
    ws = sheet(
        book,
        TABS[0],
        "多店铺销售    /    模拟数据     ·     北京时间自然日     ·     人民币元     /     " + state,
        [17, 15, 17, 16, 16, 17, 18, 19],
    )
    ws.freeze_panes = "A3"
    for i, (label, value) in enumerate(
        zip(["支付金额", "成功退款", "净销售额", "基础商品毛利"], metrics(r.company))
    ):
        col = 2 * i + 1
        color = MINT if i == 2 else PALE
        put(ws, 4, col, label, color, TEAL, True, 11, 2)
        put(ws, 5, col, value, color, NAVY, True, 19, 2)
    ws.row_dimensions[4].height = 26
    ws.row_dimensions[5].height = 39
    band(
        ws,
        7,
        "预期店铺 实收文件 成功店铺 零单声明 缺报店铺 读取失败 声明冲突 重复记录".split(),
        NAVY,
        "FFFFFF",
        True,
    )
    band(ws, 8, coverage(r), PALE, INK, True)
    band(
        ws,
        10,
        "平台 店铺数 付款笔数 支付金额 成功退款 净销售额 基础商品毛利 核算状态".split(),
        TEAL,
        "FFFFFF",
        True,
    )
    for n, (platform, totals) in enumerate([*r.platforms.items(), ("公司合计", r.company)], 11):
        codes = [s for s in r.shops if PLATFORMS[s] == platform or platform == "公司合计"]
        band(
            ws,
            n,
            [platform, len(codes), totals.orders, *metrics(totals), status(r, codes)],
            MINT if n == 14 else None,
            INK,
            n == 14,
        )
    affected = [s for s in r.shops if status(r, [s]) != "已核对"]
    note = (
        "仅列可核实金额，请查异常记录。涉及店铺 " + "、".join(affected)
        if affected
        else "已核对各层金额。重复记录已排除，未成功的退款不冲减支付。"
    )
    put(ws, 16, 1, note, ALERT if affected else MINT, INK, True, 10, 8)
    ws.row_dimensions[16].height = 45
    put(
        ws,
        17,
        1,
        "净销售额含买家运费。基础商品毛利剔除买家运费及其退款，不代表公司净利润。",
        PALE,
        INK,
        False,
        10,
        8,
    )
    ws.row_dimensions[17].height = 29


def build(r):
    book = Workbook()
    book.remove(book.active)
    book.properties.subject = f"{r.data.day}    ·    模拟数据"
    dashboard(book, r)
    shops = sheet(
        book,
        TABS[1],
        "按预期名单核对    /    缺报不作零销售处理    ·    金额单位 元",
        [14, 15, 18, 14, 14, 16, 16, 16, 20, 15, 35],
        "平台 店铺编号 交件状态 文件数 付款笔数 支付金额 成功退款 净销售额 基础商品毛利 核算状态 交件依据".split(),
    )
    for i, (code, s) in enumerate(r.shops.items(), 4):
        shop = r.data.shops[code]
        state = status(r, [code])
        band(
            shops,
            i,
            [
                PLATFORMS[code],
                code,
                shop.coverage,
                shop.received,
                s.orders if s.paid is not None else None,
                *metrics(s),
                state,
                shop.receipt,
            ],
            ALERT if state != "已核对" else None,
        )
    detail = sheet(
        book,
        TABS[2],
        "商品及运费按交易方向列正数。支付与退款列可分别相加，整单支付只列一次。金额单位 元",
        [14, 14, 18, 14, 16, 14, 16, 14, 16, 16, 16, 12, 39, 18, 45, 16],
        "平台 店铺编号 订单编号 明细编号 事件编号 类型 商品金额 运费 支付金额 退款金额 规格 数量 来源文件／表／行 商品成本 成本依据 优惠分摊".split(),
    )
    for i, e in enumerate(r.entries, 4):
        band(
            detail,
            i,
            [
                PLATFORMS[e.code],
                e.code,
                e.order,
                e.line,
                e.event,
                e.kind,
                e.goods,
                e.freight,
                e.paid,
                e.refund,
                e.spec,
                e.qty,
                e.source,
                e.cost,
                e.basis,
                e.allocation,
            ],
            MINT if e.kind == "退款" else None,
        )
    errors = sheet(
        book,
        TABS[3],
        "橙色需复核，浅色为已排除的重复或未计入事项。来源定位格式为文件、工作表、行号。",
        [15, 40, 48, 28, 42, 18, 22],
        "店铺编号 异常来源 原因 处理结果 保留行来源 订单编号 明细或事件编号".split(),
    )
    for i, issue in enumerate(r.data.issues, 4):
        band(errors, i, issue, PALE if issue[3] in ("重复", "不计入") else ALERT, "923819")
        errors.row_dimensions[i].height = 42
    for ws in (shops, detail, errors):
        ws.auto_filter.ref = f"A3:{get_column_letter(ws.max_column)}{ws.max_row}"
    return book


def reconcile(r):
    # 从有效事件反向对账，阻止错报、漏行和跨层重复累计。
    from .sales import aggregate

    for code, s in r.shops.items():
        rows = [e for e in r.entries if e.code == code]
        payments = [e.paid for e in rows if e.paid is not None]
        refunds = [e.refund for e in rows if e.refund is not None]
        orders = {e.order for e in rows if e.kind == "商品"}
        if (
            len(orders) != s.orders
            or len(payments) != len(orders)
            or sum(payments) != (s.paid if s.paid is not None else 0)
            or sum(refunds) != (s.refund if s.refund is not None else 0)
        ):
            raise ValueError("店铺交易对账失败")
        if s.margin is not None:
            costs = sum(e.cost for e in rows if e.kind == "商品")
            goods = sum(e.goods if e.kind == "商品" else -e.goods for e in rows)
            if goods - costs != s.margin:
                raise ValueError("商品毛利对账失败")
    for p, summary in r.platforms.items():
        if summary != aggregate([s for c, s in r.shops.items() if PLATFORMS[c] == p]):
            raise ValueError("平台对账失败")
    if aggregate(list(r.shops.values())) != r.company:
        raise ValueError("公司对账失败")


def publish(result, root):
    reconcile(result)
    day = str(result.data.day)
    folder = Path(root) / day
    folder.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=folder, suffix=".tmp.xlsx", delete=False) as handle:
        temp = Path(handle.name)
    try:
        build(result).save(temp)
        book = load_workbook(temp)
        if (
            book.sheetnames != TABS
            or book[TABS[1]].max_row != len(result.shops) + 3
            or book[TABS[2]].max_row != len(result.entries) + 3
            or book[TABS[3]].max_row != len(result.data.issues) + 3
        ):
            raise ValueError("工作簿复读核对失败")
        for cell, expected in zip(("A5", "C5", "E5", "G5"), metrics(result.company)):
            if str(book.active[cell].value) != str(expected):
                if (
                    not isinstance(expected, Decimal)
                    or Decimal(str(book.active[cell].value)) != expected
                ):
                    raise ValueError("工作簿金额对账失败")
        for version in range(1, 1000000):
            dest = folder / f"销售日报_{day}_v{version:03d}.xlsx"
            try:
                # 文件已存在时硬链接操作会失败，永不覆盖旧版。
                os.link(temp, dest)
                return dest
            except FileExistsError:
                continue
        raise ValueError("同日版本号已用尽")
    finally:
        temp.unlink(missing_ok=True)
