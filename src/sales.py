"""按独立事件归属日核算。明细、订单和退款使用不同的业务标识。"""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from .intake import PLATFORMS, ZERO, money, read_batch, timestamp


@dataclass
class Entry:
    code: str
    order: str
    event: str
    kind: str
    line: str
    source: str
    goods: Decimal | None
    freight: Decimal | None
    paid: Decimal | None = None
    refund: Decimal | None = None
    spec: str = ""
    qty: int | None = None
    cost: Decimal | None = None
    basis: str = ""
    allocation: Decimal | None = None


@dataclass
class Summary:
    orders: int
    paid: Decimal | None
    refund: Decimal | None
    margin: Decimal | None

    @property
    def net(self):
        if self.paid is not None and self.refund is not None:
            return self.paid - self.refund
        return None


def known_sum(values):
    amounts = [v for v in values if v is not None]
    return sum(amounts, ZERO) if amounts else None


def aggregate(rows):
    return Summary(
        sum(r.orders for r in rows),
        known_sum(r.paid for r in rows),
        known_sum(r.refund for r in rows),
        None if any(r.margin is None for r in rows) else sum(r.margin for r in rows),
    )


class Result:
    def __init__(self, data):
        self.data = data
        self.entries = []
        self.payment_gaps = {
            s for s, shop in data.shops.items() if shop.coverage in ("缺报", "读取失败", "声明冲突")
        }
        self.refund_gaps = set()
        self.originals = set()
        self.pending = set()

    def summarize(self):
        self.shops = {}
        for code in self.data.shops:
            rows = [e for e in self.entries if e.code == code]
            payments = [e.paid for e in rows if e.paid is not None]
            refunds = [e.refund for e in rows if e.refund is not None]
            paid = known_sum(payments) if code in self.payment_gaps else sum(payments, ZERO)
            refund = known_sum(refunds) if code in self.refund_gaps else sum(refunds, ZERO)
            margin = None
            if code not in self.pending | self.refund_gaps | self.payment_gaps:
                margin = sum((e.goods - e.cost if e.kind == "商品" else -e.goods for e in rows), ZERO)
            self.shops[code] = Summary(len(payments), paid, refund, margin)
        self.platforms = {
            p: aggregate([r for s, r in self.shops.items() if PLATFORMS[s] == p])
            for p in dict.fromkeys(PLATFORMS.values())
        }
        self.company = aggregate(list(self.platforms.values()))


def identifier(value):
    return isinstance(value, str) and bool(value.strip()) and not value.startswith("=")


UNPAID = ("未付款", "未付款取消")


def order_problem(rows):
    for row in rows:
        if row["owner"] != row["shop"]:
            return "店铺与来源不符"
        if not all(identifier(row[k]) for k in ("order", "line")):
            return "业务编号缺失或格式错误"
        if row["state"] in UNPAID:
            if row["at"]:
                return "未付状态与付款时间冲突"
            continue
        if row["state"] not in ("已付款", "已发货", "已完成", "已取消", "退款中", "已退款"):
            return "未知订单状态"
        if not row["at"] or not row["updated"]:
            return "业务时间缺失或格式错误"
        if not identifier(row["payment"]):
            return "支付编号缺失"
        for key in ("item", "total", "freight"):
            if row[key] is None:
                return "金额缺失或格式错误"
            if row[key] < 0:
                return "负数金额"
    if len({r["payment"] for r in rows}) > 1:
        return "超出 MVP 范围：多次支付"
    for field in ("total", "freight", "discount", "at"):
        values = {r[field] for r in rows}
        if len(values) > 1:
            if field != "at" and None not in values:
                return f"整单金额冲突，差额 {max(values) - min(values)}"
            return "整单字段不一致"
    return ""


def payments(result):
    data = result.data
    groups = defaultdict(list)
    payment_orders = defaultdict(set)
    for row in data.lines:
        groups[row["platform"], row["owner"], row["order"]].append(row)
        if identifier(row["payment"]):
            payment_orders[row["owner"], row["payment"]].add(row["order"])
    for (_, code, order), rows in groups.items():
        variants = defaultdict(list)
        for row in rows:
            variants[row["line"]].append(row)
        reason = order_problem(rows)
        if any(len(payment_orders[code, r["payment"]]) > 1 for r in rows):
            reason = "同店支付编号关联不同订单"
        if data.shops[code].coverage == "声明冲突":
            totals = {r["total"] for r in rows}
            disputed = next(iter(totals)) if len(totals) == 1 and None not in totals else "待核实"
            reason = f"零订单声明冲突，整单争议 {disputed}（勿按行相加）"
        for copies in variants.values():
            if reason:
                break
            if any(
                {k: v for k, v in r.items() if k != "source"}
                != {k: v for k, v in copies[0].items() if k != "source"}
                for r in copies[1:]
            ):
                reason = "超出 MVP 范围：同明细版本冲突"
                for field in ("item", "total", "freight"):
                    amounts = [r[field] for r in copies if r[field] is not None]
                    if len(set(amounts)) > 1:
                        reason = f"金额冲突，差额 {max(amounts) - min(amounts)}"
                        break
                break
        if reason:
            result.payment_gaps.add(code)
            for row in rows:
                data.issue(code, row["source"], reason, "隔离", "", order, row["line"])
            continue
        lines = []
        for key, copies in sorted(variants.items()):
            lines.append(copies[0])
            for row in copies[1:]:
                data.issue(code, row["source"], "完全重复", "重复", copies[0]["source"], order, key)
        first = lines[0]
        if first["state"] in UNPAID or first["at"].date() != data.day:
            for row in lines:
                data.issue(code, row["source"], "未付款或非当日支付", "不计入", "", order, row["line"])
            continue
        reason = ""
        if sum(r["item"] for r in lines) + first["freight"] != first["total"]:
            reason = "商品实付与整单金额不符"
        shares = [r["allocation"] for r in lines]
        if (
            first["discount"] is not None
            and None not in shares
            and (min(shares) < 0 or sum(shares) != first["discount"])
        ):
            reason = "优惠分摊不符"
        if reason:
            result.payment_gaps.add(code)
            for row in lines:
                data.issue(code, row["source"], reason, "隔离", "", order, row["line"])
            continue
        if None in shares or first["discount"] is None:
            result.pending.add(code)
            for row in lines:
                if row["allocation"] is None or row["discount"] is None:
                    data.issue(
                        code,
                        row["source"],
                        "超出 MVP 范围：缺少优惠分摊依据",
                        "利润待核算",
                        "",
                        order,
                        row["line"],
                    )
        if any(row["state"] == "已取消" for row in lines):
            # 付款仍保留，但取消后的成本冲回不在简化毛利范围内。
            result.pending.add(code)
            data.issue(
                code, first["source"], "超出 MVP 范围：付款后取消，需复核成本", "利润待核算", "", order
            )
        result.originals.add((code, order))
        for i, row in enumerate(lines):
            # 整单金额与买家运费仅落在稳定排序后的首行。
            result.entries.append(
                Entry(
                    code,
                    order,
                    row["payment"],
                    "商品",
                    row["line"],
                    row["source"],
                    row["item"],
                    row["freight"] if not i else None,
                    paid=row["total"] if not i else None,
                    spec=row["spec"],
                    qty=row["qty"],
                    allocation=row["allocation"],
                )
            )


def refunds(result):
    data = result.data
    if data.tables["退款"] is None:
        result.refund_gaps.update(data.shops)
        return
    groups = defaultdict(list)
    for source, values in data.tables["退款"]:
        platform, code, event, order, state, at, *amounts = values
        if code not in data.shops or PLATFORMS[code] != platform or not identifier(event):
            result.refund_gaps.update([code] if code in data.shops else data.shops)
            data.issue(code, source, "退款身份或编号缺失")
            continue
        groups[code, event].append((source, order, state, timestamp(at), *map(money, amounts)))

    for (code, event), rows in groups.items():
        source, order, state, at, goods, freight, total = rows[0]
        if len(set(r[1:] for r in rows)) > 1:
            result.refund_gaps.add(code)
            for item in rows:
                data.issue(code, item[0], "退款事件冲突", "隔离", "", item[1], event)
            continue
        for item in rows[1:]:
            data.issue(code, item[0], "退款重复", "重复", source, order, event)
        if state in ("申请中", "失败") or (at and at.date() != data.day):
            data.issue(code, source, "未成功或非当日退款", "不计入", "", order, event)
            continue
        if (
            state != "成功"
            or not at
            or total is None
            or total < 0
            or any(v is not None and v < 0 for v in (goods, freight))
            or (None not in (goods, freight) and goods + freight != total)
        ):
            result.refund_gaps.add(code)
            data.issue(code, source, "退款状态、日期或金额异常", "隔离", "", order, event)
            continue
        # R1 退款凭据和原单关联分别判断，不能因原单不在本批而漏扣。
        if (code, order) not in result.originals or None in (goods, freight):
            result.pending.add(code)
            reason = "原单关联待复核" if (code, order) not in result.originals else "退款拆分缺失"
            data.issue(code, source, reason, "退款已计，利润待核算", "", order, event)
        result.entries.append(
            Entry(code, order, event, "退款", "", source, goods, freight, refund=total)
        )


def check_evidence(result):
    data = result.data
    proofs = defaultdict(list)
    for source, (platform, code, day, subsidy, restore, complete) in data.tables["凭据"] or []:
        if PLATFORMS.get(code) == platform and day == data.day.isoformat():
            proofs[code].append((source, money(subsidy), restore, complete))
    for code in data.shops:
        if len(proofs[code]) != 1:
            result.refund_gaps.add(code)
            result.pending.add(code)
            data.issue(code, "凭据.xlsx", "当日凭据缺失或不唯一", "待核实")
            continue
        source, subsidy, restore, complete = proofs[code][0]
        if complete != "是":
            result.refund_gaps.add(code)
            data.issue(code, source, "退款资料不完整", "待核实")
        if subsidy != ZERO or restore != "否":
            result.pending.add(code)
            msg = (
                "超出 MVP 范围：补贴或成本恢复"
                if subsidy not in (None, ZERO) or restore == "是"
                else "补贴或成本恢复依据不足"
            )
            data.issue(code, source, msg, "利润待核算")


def costs(result):
    data = result.data
    costs_by_spec = defaultdict(list)
    for source, (platform, code, spec, sku, day, value) in data.tables["成本"] or []:
        if PLATFORMS.get(code) == platform and day == data.day.isoformat():
            costs_by_spec[code, spec].append((source, sku, money(value, precision=4)))
    for e in result.entries:
        if e.kind != "商品":
            continue
        candidates = costs_by_spec[e.code, e.spec]
        problem = ""
        if not isinstance(e.qty, int) or isinstance(e.qty, bool) or e.qty <= 0:
            problem = "数量缺失或异常"
        elif not identifier(e.spec) or len(candidates) != 1:
            problem = "规格映射或当日成本无法唯一确定"
        else:
            source, sku, unit = candidates[0]
            if not identifier(sku) or unit is None or unit < 0:
                problem = "SKU 或成本缺失或异常"
            else:
                # 先按明细舍入，不能对汇总的未舍入金额取分。
                e.cost = (unit * e.qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                e.basis = f"{sku} · {source}"
        if problem:
            result.pending.add(e.code)
            e.basis = problem
            data.issue(e.code, e.source, problem, "利润待核算", "", e.order, e.line)


def calculate(folder, day):
    result = Result(read_batch(folder, day))
    payments(result)
    refunds(result)
    check_evidence(result)
    costs(result)
    result.summarize()
    return result
