"""交接手册的数据合同草案；实际数据库验证前不宣称定稿。"""
import hashlib
import json


def c(name, kind, description, *, nullable=False, ref=None):
    return {"name": name, "type": kind, "description": description, "nullable": nullable, "references": ref}


ID = "bigint"
CODE = "varchar(64)"
TEXT = "varchar(255)"
MONEY = "decimal(18,2)"
PRICE = "decimal(18,6)"
QTY = "decimal(18,4)"
DATE = "date"
TIME = "timestamp"


def identity(description):
    return c("id", ID, description + "唯一键")


def reference(name, table, description, *, nullable=False):
    return c(name, ID, description, nullable=nullable, ref=table + ".id")


def validity():
    return [c("valid_from", DATE, "生效日（含）"), c("valid_to", DATE, "失效日（不含），开放记录为9999-12-31")]


def table(database, name, grain, columns, *, unique=(), checks=()):
    return {"database": database, "name": name, "grain": grain, "columns": columns + [
        c("source_system", CODE, "合成来源为synthetic-noema；旧来源不得冒充同一企业"),
        c("source_key", TEXT, "来源原键或稳定合成键"), c("source_version", ID, "单键递增源版本"),
        c("change_batch", CODE, "与业务变更共同提交的源批次"), c("is_deleted", "boolean", "显式逻辑删除标记")],
        "unique": [list(u) for u in unique], "checks": list(checks)}


def contract():
    pg, my = "postgres", "mysql"
    tables = []

    def add(database, name, grain, columns, **kwargs):
        tables.append(table(database, name, grain, columns, **kwargs))

    add(pg, "core.enterprise", "一个合成企业", [identity("企业"), c("code", CODE, "跨库企业代码"), c("name", TEXT, "企业名称")], unique=[("code",)])
    add(pg, "core.organization", "一个稳定组织标识", [identity("组织"), reference("enterprise_id", "core.enterprise", "所属企业"), c("code", CODE, "跨库组织代码"), c("kind", CODE, "总部/部门/中心仓/门店/电商")], unique=[("code",)])
    add(pg, "core.organization_history", "一个组织的一个有效期间", [identity("组织历史"), reference("organization_id", "core.organization", "稳定组织"), reference("parent_id", "core.organization", "父组织", nullable=True), c("name", TEXT, "历史名称"), *validity()], unique=[("organization_id", "valid_from")], checks=["valid_from < valid_to"])
    add(pg, "core.location", "一个可存放实物的地点", [identity("地点"), reference("organization_id", "core.organization", "所属组织"), c("code", CODE, "地点代码"), c("kind", CODE, "warehouse/store/quarantine"), c("opened_on", DATE, "营业起日"), c("closed_on", DATE, "停业日（不含）")], unique=[("code",)], checks=["opened_on < closed_on"])
    add(pg, "core.channel", "一个门店或电商交易渠道", [identity("渠道"), reference("organization_id", "core.organization", "渠道归属"), c("code", CODE, "渠道代码"), c("kind", CODE, "store/owned/platform"), c("name", TEXT, "渠道名")], unique=[("code",)])
    for name, description in [("category", "品类"), ("brand", "品牌"), ("supplier", "供应商"), ("unit", "单位")]:
        add(pg, "core." + name, "一个" + description, [identity(description), c("code", CODE, description + "代码"), c("name", TEXT, description + "名称")], unique=[("code",)])
    add(pg, "core.product", "一个稳定SKU", [identity("商品"), c("code", CODE, "SKU代码"), reference("category_id", "core.category", "品类"), reference("brand_id", "core.brand", "品牌"), reference("supplier_id", "core.supplier", "供应商"), reference("unit_id", "core.unit", "库存基本单位"), c("kind", CODE, "food/household"), c("shelf_life_days", "integer", "保质天数，日化无期限时为空", nullable=True)], unique=[("code",)])
    add(pg, "core.product_history", "一个SKU的一个有效期间", [identity("商品历史"), reference("product_id", "core.product", "SKU"), c("name", TEXT, "名称"), c("pack_spec", TEXT, "包装规格"), c("sale_price", PRICE, "含税单价（人民币元）"), c("tax_rate", "decimal(8,6)", "合成税率"), *validity()], unique=[("product_id", "valid_from")], checks=["valid_from < valid_to", "sale_price >= 0"])
    add(pg, "core.customer", "一个有依据的企业会员", [identity("会员"), c("member_code", CODE, "企业会员编号"), c("joined_on", DATE, "加入日")], unique=[("member_code",)])
    add(pg, "core.platform_account", "一个渠道内的平台身份", [identity("平台身份"), reference("channel_id", "core.channel", "平台渠道"), c("account_key", CODE, "渠道内账号键")], unique=[("channel_id", "account_key")])
    add(pg, "core.customer_binding", "一段经合成规则建立的账号绑定", [identity("客户绑定"), reference("platform_account_id", "core.platform_account", "平台账号"), reference("customer_id", "core.customer", "企业会员"), c("evidence", TEXT, "绑定依据"), *validity()], unique=[("platform_account_id", "valid_from")], checks=["valid_from < valid_to"])

    add(pg, "inventory.purchase_order", "一张采购订单", [identity("采购单"), reference("supplier_id", "core.supplier", "供应商"), c("ordered_at", TIME, "下单UTC时间"), c("status", CODE, "open/received/cancelled")])
    add(pg, "inventory.purchase_line", "一个采购单商品行", [identity("采购明细"), reference("purchase_order_id", "inventory.purchase_order", "采购单"), reference("product_id", "core.product", "SKU"), c("quantity", QTY, "采购基本单位数量"), c("unit_cost_gross", PRICE, "含税采购单价"), c("unit_cost_net", PRICE, "不含税采购单价"), c("tax_rate", "decimal(8,6)", "合成税率")], checks=["quantity > 0", "unit_cost_gross >= 0", "unit_cost_net >= 0"])
    add(pg, "inventory.batch", "一个可追溯采购批次", [identity("批次"), reference("purchase_line_id", "inventory.purchase_line", "采购行，期初批次允许为空", nullable=True), reference("product_id", "core.product", "SKU"), c("batch_code", CODE, "批次号"), c("produced_on", DATE, "生产日"), c("expires_on", DATE, "到期日（不含），无期限为空", nullable=True), c("received_at", TIME, "首收货UTC时间"), c("unit_cost_gross", PRICE, "含税成本"), c("unit_cost_net", PRICE, "不含税成本")], unique=[("batch_code",)])
    add(pg, "inventory.receipt", "一个采购行批次的一次收货", [identity("收货"), reference("purchase_line_id", "inventory.purchase_line", "采购行"), reference("batch_id", "inventory.batch", "批次"), reference("location_id", "core.location", "中心仓"), c("quantity", QTY, "收货量"), c("received_at", TIME, "收货UTC时间"), c("business_date", DATE, "收货当地业务日")], checks=["quantity > 0"])
    add(pg, "inventory.opening", "一个地点批次的期初实物", [identity("期初"), reference("location_id", "core.location", "地点"), reference("batch_id", "inventory.batch", "批次"), c("as_of", DATE, "期初时点，主体期间前"), c("quantity", QTY, "期初量")], unique=[("location_id", "batch_id", "as_of")], checks=["quantity >= 0"])
    add(pg, "inventory.transfer", "一张地点间调拨单", [identity("调拨单"), reference("from_location_id", "core.location", "发出地点"), reference("to_location_id", "core.location", "接收地点"), c("sent_at", TIME, "发出UTC时间"), c("status", CODE, "in_transit/received/partial")], checks=["from_location_id <> to_location_id"])
    add(pg, "inventory.transfer_line", "一张调拨单的一条批次行", [identity("调拨行"), reference("transfer_id", "inventory.transfer", "调拨单"), reference("batch_id", "inventory.batch", "采购批次"), c("sent_quantity", QTY, "发出量"), c("received_quantity", QTY, "已收量"), c("difference_quantity", QTY, "已记录差异量"), c("received_at", TIME, "接收UTC时间，在途为空", nullable=True)], checks=["sent_quantity > 0", "received_quantity >= 0", "difference_quantity >= 0", "sent_quantity >= received_quantity + difference_quantity"])

    add(pg, "sales.orders", "一张门店或电商订单", [identity("订单"), reference("channel_id", "core.channel", "渠道"), reference("location_id", "core.location", "销售/履约地点"), reference("customer_id", "core.customer", "有依据的会员，未知为空", nullable=True), reference("platform_account_id", "core.platform_account", "平台身份，可空", nullable=True), c("created_at", TIME, "订单UTC时间"), c("business_date", DATE, "订单当地日"), c("status", CODE, "pending/paid/cancelled/shipped/signed"), c("currency", "varchar(3)", "固定CNY"), c("original_amount", MONEY, "原价合计"), c("merchant_discount", MONEY, "商家优惠合计"), c("platform_subsidy", MONEY, "平台补贴合计"), c("goods_amount", MONEY, "商品实付合计"), c("freight_amount", MONEY, "客户运费"), c("payable_amount", MONEY, "应付=商品实付+运费")], checks=["currency = 'CNY'", "goods_amount >= 0", "freight_amount >= 0", "payable_amount = goods_amount + freight_amount"])
    add(pg, "sales.order_line", "一张订单的一条SKU行", [identity("订单行"), reference("order_id", "sales.orders", "订单"), c("line_no", "integer", "单内行号"), reference("product_id", "core.product", "SKU"), c("quantity", QTY, "购买基本单位量"), c("unit_price", PRICE, "原含税单价"), c("original_amount", MONEY, "原价金额"), c("merchant_discount", MONEY, "商家优惠分摊"), c("platform_subsidy", MONEY, "平台补贴分摊"), c("paid_goods_amount", MONEY, "商品客户实付"), c("net_revenue", MONEY, "收入不含税，含平台应补款"), c("tax_amount", MONEY, "对应收入税额"), c("tax_rate", "decimal(8,6)", "合成税率")], unique=[("order_id", "line_no")], checks=["quantity > 0", "paid_goods_amount = original_amount - merchant_discount - platform_subsidy", "net_revenue + tax_amount = paid_goods_amount + platform_subsidy"])
    add(pg, "sales.order_status_event", "一次订单状态转换", [identity("状态事件"), reference("order_id", "sales.orders", "订单"), c("from_status", CODE, "原状态，首次为空", nullable=True), c("to_status", CODE, "新状态"), c("occurred_at", TIME, "事件UTC时间"), c("business_date", DATE, "事件当地日")])
    add(pg, "sales.payment", "一次支付事件", [identity("支付"), reference("order_id", "sales.orders", "订单"), c("paid_at", TIME, "支付UTC时间"), c("business_date", DATE, "支付当地日"), c("amount", MONEY, "到账人民币元"), c("status", CODE, "success/failed")], checks=["amount >= 0"])
    add(pg, "sales.shipment", "一次履约发出", [identity("履约"), reference("order_id", "sales.orders", "订单"), c("shipped_at", TIME, "出库UTC时间"), c("signed_at", TIME, "签收UTC时间，未签收为空", nullable=True), c("business_date", DATE, "出库当地日")])
    add(pg, "sales.batch_allocation", "一个订单行的一次批次出库分配", [identity("出库分配"), reference("order_line_id", "sales.order_line", "订单行"), reference("shipment_id", "sales.shipment", "履约发出"), reference("location_id", "core.location", "出库地点"), reference("batch_id", "inventory.batch", "原批次"), c("quantity", QTY, "出库量"), c("cost_gross", MONEY, "含税出库成本"), c("cost_net", MONEY, "不含税出库成本"), c("business_date", DATE, "出库当地日")], checks=["quantity > 0", "cost_net >= 0"])
    add(pg, "inventory.reservation_event", "一次批次库存占用或释放事件", [identity("占用事件"), reference("order_line_id", "sales.order_line", "订单行"), reference("location_id", "core.location", "地点"), reference("batch_id", "inventory.batch", "批次"), c("kind", CODE, "reserve/release/consume"), c("quantity_delta", QTY, "占用增加为正，释放及消耗为负"), c("occurred_at", TIME, "UTC时间"), c("business_date", DATE, "当地日")])
    add(pg, "sales.refund", "一次退款尝试", [identity("退款"), reference("payment_id", "sales.payment", "原支付"), c("requested_at", TIME, "申请UTC时间"), c("refunded_at", TIME, "到账UTC时间，未到账为空", nullable=True), c("business_date", DATE, "成功退款的当地日，未成功为申请日"), c("status", CODE, "success/pending/rejected"), c("amount", MONEY, "本次退款总额")], checks=["amount >= 0"])
    add(pg, "sales.refund_allocation", "一次退款的商品或运费分配", [identity("退款分配"), reference("refund_id", "sales.refund", "退款"), reference("order_line_id", "sales.order_line", "商品行，运费为空", nullable=True), c("kind", CODE, "goods/freight"), c("amount", MONEY, "分配退款额"), c("quantity", QTY, "对应数量，纯金额退款允许零")], checks=["amount >= 0", "quantity >= 0"])
    add(pg, "sales.return_inspection", "一个原出库分配的一次退货检验", [identity("退货检验"), reference("batch_allocation_id", "sales.batch_allocation", "原出库批次分配"), reference("refund_allocation_id", "sales.refund_allocation", "相关退款分配，退款独立可空", nullable=True), reference("location_id", "core.location", "接收地点"), c("quantity", QTY, "接收退货量"), c("received_at", TIME, "接收UTC时间"), c("inspected_at", TIME, "检验UTC时间"), c("result", CODE, "restock/scrap/quarantine"), c("business_date", DATE, "检验当地日")], checks=["quantity > 0"])
    add(pg, "inventory.stocktake", "一次地点批次盘点", [identity("盘点"), reference("location_id", "core.location", "地点"), reference("batch_id", "inventory.batch", "批次"), c("counted_at", TIME, "盘点UTC时间"), c("book_quantity", QTY, "盘点前账面量"), c("counted_quantity", QTY, "实盘量"), c("business_date", DATE, "盘点当地日")], checks=["counted_quantity >= 0"])
    add(pg, "inventory.movement", "一次地点批次实物数量变更，不含占用", [identity("实物流水"), reference("location_id", "core.location", "地点"), reference("batch_id", "inventory.batch", "批次"), c("kind", CODE, "receipt/transfer_out/transfer_in/sale/return_in/scrap/adjustment"), c("quantity_delta", QTY, "实物增加为正、减少为负"), c("occurred_at", TIME, "UTC时间"), c("business_date", DATE, "当地日"), reference("receipt_id", "inventory.receipt", "收货依据", nullable=True), reference("transfer_line_id", "inventory.transfer_line", "调拨依据", nullable=True), reference("batch_allocation_id", "sales.batch_allocation", "销售出库依据", nullable=True), reference("return_inspection_id", "sales.return_inspection", "退货依据", nullable=True), reference("stocktake_id", "inventory.stocktake", "盘点依据", nullable=True)])
    add(pg, "inventory.loss", "一次损耗确认，成本与实物流水不重复累计", [identity("损耗"), reference("movement_id", "inventory.movement", "实物损耗流水，退货隔离报损可空", nullable=True), reference("return_inspection_id", "sales.return_inspection", "退货报损依据，可空", nullable=True), reference("batch_id", "inventory.batch", "成本批次"), reference("location_id", "core.location", "损耗地点"), c("quantity", QTY, "损耗量"), c("cost_net", MONEY, "不含税损耗成本"), c("business_date", DATE, "确认当地日"), c("reason", TEXT, "损耗原因")], checks=["quantity > 0", "cost_net >= 0"])
    add(pg, "cost.expense", "一个费用事实；薪酬引用不生成第二笔企业费用", [identity("费用"), reference("organization_id", "core.organization", "归属组织"), reference("channel_id", "core.channel", "直接归属渠道，总部公共费用为空", nullable=True), c("expense_month", DATE, "费用归属月首日"), c("paid_on", DATE, "实际支付日，观察截止未支付为空", nullable=True), c("kind", CODE, "rent/utilities/logistics/headquarters/payroll_reference"), c("amount_net", MONEY, "不含税费用额"), c("hr_cost_key", CODE, "薪酬成本事实键，仅引用时使用", nullable=True), c("is_reference_only", "boolean", "薪酬引用为真，企业总费用不再累计")], unique=[("hr_cost_key",)])

    add(my, "organization", "一个跨库共享组织", [identity("组织"), c("enterprise_code", CODE, "与销售库一致的企业代码"), c("code", CODE, "与销售库一致的组织代码")], unique=[("code",)])
    add(my, "organization_history", "一个组织的一个有效期间", [identity("组织历史"), reference("organization_id", "organization", "稳定组织"), reference("parent_id", "organization", "父组织", nullable=True), c("name", TEXT, "历史名称"), *validity()], unique=[("organization_id", "valid_from")], checks=["valid_from < valid_to"])
    add(my, "position", "一个岗位", [identity("岗位"), c("code", CODE, "岗位代码"), c("name", TEXT, "岗位名称"), c("grade", CODE, "职级")], unique=[("code",)])
    add(my, "employee", "一个人员身份", [identity("员工"), c("employee_code", CODE, "稳定员工代码"), c("name", TEXT, "合成员工名称"), c("hired_on", DATE, "入职日（含）"), c("left_on", DATE, "离职日（不含），在册为9999-12-31")], unique=[("employee_code",)], checks=["hired_on < left_on"])
    add(my, "assignment", "一段员工任职，区间不得重叠", [identity("任职"), reference("employee_id", "employee", "员工"), reference("organization_id", "organization", "组织"), reference("position_id", "position", "岗位"), c("base_monthly_salary", MONEY, "合成固定月薪"), *validity()], unique=[("employee_id", "valid_from")], checks=["valid_from < valid_to"])
    add(my, "employment_event", "一次入离职、调动、升降级或调薪", [identity("人员异动"), reference("employee_id", "employee", "员工"), reference("assignment_id", "assignment", "对应任职"), c("kind", CODE, "hire/leave/transfer/promotion/demotion/salary"), c("effective_on", DATE, "业务生效日"), c("recorded_at", TIME, "记录UTC时间")])
    add(my, "performance_period", "一个绩效考核周期及规则版本", [identity("绩效周期"), c("start_on", DATE, "周期起日（含）"), c("end_on", DATE, "周期止日（不含）"), c("rule_version", CODE, "合成规则版本")], checks=["start_on < end_on"])
    add(my, "performance_result", "一个员工一个周期的考核结果", [identity("绩效结果"), reference("employee_id", "employee", "员工"), reference("period_id", "performance_period", "考核周期"), c("score", "decimal(5,2)", "0至100分"), c("grade", CODE, "按合成规则分级")], unique=[("employee_id", "period_id")], checks=["score >= 0", "score <= 100"])
    add(my, "payroll_cost", "一个员工归属月的一个成本分项", [identity("薪酬成本"), c("cost_key", CODE, "跨库去重用稳定费用事实键"), reference("employee_id", "employee", "员工"), reference("assignment_id", "assignment", "费用依据任职"), reference("organization_id", "organization", "归属组织"), c("expense_month", DATE, "费用归属月首日"), c("paid_on", DATE, "实际支付日，观察截止未支付为空", nullable=True), c("component", CODE, "fixed/bonus/employer"), c("amount", MONEY, "人民币元费用额"), reference("performance_result_id", "performance_result", "奖金考核依据，非奖金可空", nullable=True), c("rule_version", CODE, "成本计算规则")], unique=[("cost_key",)], checks=["amount >= 0"])
    add(my, "requisition", "一个招聘需求", [identity("招聘需求"), reference("organization_id", "organization", "需求组织"), reference("position_id", "position", "岗位"), c("opened_on", DATE, "开放日"), c("headcount", "integer", "计划人数"), c("status", CODE, "open/filled/cancelled")], checks=["headcount > 0"])
    add(my, "candidate", "一个合成候选人", [identity("候选人"), c("candidate_code", CODE, "候选人代码")], unique=[("candidate_code",)])
    add(my, "recruitment_event", "一个候选人在需求中的一次阶段事件", [identity("招聘阶段"), reference("requisition_id", "requisition", "需求"), reference("candidate_id", "candidate", "候选人"), c("stage", CODE, "applied/interview/offer/accepted/joined/rejected"), c("occurred_at", TIME, "阶段UTC时间")])
    add(my, "offer", "一次录用及到岗记录", [identity("录用"), reference("requisition_id", "requisition", "需求"), reference("candidate_id", "candidate", "候选人"), reference("employee_id", "employee", "实际入职员工，未到岗为空", nullable=True), c("offered_on", DATE, "录用日"), c("expected_on", DATE, "预计到岗日"), c("joined_on", DATE, "实际到岗日，未到岗为空", nullable=True), c("status", CODE, "accepted/joined/declined/no_show")])
    add(my, "shift", "一个员工一个业务日的一次计划班次", [identity("排班"), reference("employee_id", "employee", "员工"), reference("assignment_id", "assignment", "班次业务日的任职"), c("business_date", DATE, "班次开始当地日"), c("starts_at", TIME, "开始UTC时间"), c("ends_at", TIME, "结束UTC时间，可跨当地日"), c("planned_hours", "decimal(6,2)", "计划工时")], checks=["starts_at < ends_at"])
    add(my, "attendance", "一个班次的出勤事实", [identity("出勤"), reference("shift_id", "shift", "班次"), c("clock_in", TIME, "签到UTC时间", nullable=True), c("clock_out", TIME, "签退UTC时间", nullable=True), c("worked_hours", "decimal(6,2)", "实际工时"), c("status", CODE, "present/leave/absent")], unique=[("shift_id",)], checks=["worked_hours >= 0"])
    add(my, "leave_request", "一次员工请假", [identity("请假"), reference("employee_id", "employee", "员工"), reference("shift_id", "shift", "关联班次"), c("starts_at", TIME, "开始UTC时间"), c("ends_at", TIME, "结束UTC时间"), c("hours", "decimal(6,2)", "请假小时"), c("kind", CODE, "paid/unpaid/sick"), c("status", CODE, "approved/rejected")], checks=["starts_at < ends_at", "hours > 0"])
    add(my, "overtime", "一次加班事实及费用关联", [identity("加班"), reference("employee_id", "employee", "员工"), reference("shift_id", "shift", "关联班次"), c("starts_at", TIME, "开始UTC时间"), c("ends_at", TIME, "结束UTC时间"), c("hours", "decimal(6,2)", "加班小时"), reference("payroll_cost_id", "payroll_cost", "计入的费用事实"), c("status", CODE, "approved/rejected")], checks=["starts_at < ends_at", "hours > 0"])
    return tables


PROFILES = {
    "version": "20261121-v1", "seed": 20261121, "timezone": "Asia/Shanghai", "event_storage_timezone": "UTC",
    "currency": "CNY", "money_scale": 2, "price_scale": 6, "quantity_scale": 4,
    "rounding": "ROUND_HALF_UP", "discount_allocation": "按商品原价比例分摊至分；不足一分的尾差按行号升序补齐",
    "food_allocation": "同地点SKU内依有效到期日、收货UTC时间、批次号升序；到期日不含",
    "household_allocation": "有有效期时同食品；无有效期按收货UTC时间、批次号升序",
    "returns": "关联原出库批次；合格且未过期才回原接收地点可用库存；不合格进入隔离后报损；退款独立",
    "tax_rates": {"food": "0.09", "household": "0.13", "status": "仅为合成参数，不代表实际税务处理"},
    "pack_conversion": "均以基本销售单位造数，不生成拆包转换",
    "revenue": "不含税收入含平台应补款；客户实付和平台补贴独立记录；运费单列",
    "headcount": "hired_on <= 当地日 < left_on；月均为逐日在册人数之和除自然月天数",
    "hr_cost": "固定薪资、绩效奖金及企业承担费用独立分项；按expense_month归属；引用按cost_key去重",
    "daily": {"time": "02:00", "timezone": "Asia/Shanghai", "date": "前一当地业务日", "scan": "并扫描已提交未同步的源变更批次"},
    "smoke": {"start": "2026-05-30", "end_exclusive": "2026-06-04", "stores": 2, "warehouses": 1, "ecommerce_channels": 2, "skus": 10, "employees": 12, "store_orders_per_day": 10, "ecommerce_orders_per_day": 10, "opening_before_start": True},
    "full": {"start": "2024-11-01", "end_exclusive": "2026-11-01", "stores": 30, "warehouses": 1, "ecommerce_channels": 3, "skus": 4000, "employees": 600, "store_orders_per_day_mean": 200, "ecommerce_orders_per_day_mean": 500, "business_days": 730, "expected_orders": 4745000, "opening_before_start": True,
             "hr_comparison": {"2026-05": {"headcount": 600, "cost": "6000000.00"}, "2026-06": {"headcount": 600, "cost": "6600000.00"}, "bonus_growth": "600000.00", "major_department_bonus_growth": "450000.00"}},
    "implemented_rules": {
        "status": "合成生成约定，已落实；不代表真实企业制度或税务规则",
        "season_weights": {"Jan_Feb_Nov_Dec": 1.18, "May": 1.08, "June": 0.8, "other": 1.0, "weekend": 1.12, "random_range": [0.9, 1.1], "normalization": "逐门店和全电商分别归一化，保证全期订单总数"},
        "orders": {"cancel_probability": 0.04, "last_day_pending_probability": 0.02, "last_two_days_ecommerce_paid_unshipped_probability": 0.08, "extra_line_probability": 0.55, "ordinary_quantity_choices": [1, 1, 1, 2], "forced_first_two_quantity": 3, "store_cash_customer_unknown_modulus": 5},
        "discount": {"ordinary": "0.08", "Friday": "0.15", "ecom100_June2026": "0.25", "platform_subsidy": "0.02", "ecommerce_freight": "5.00"},
        "inventory": {"purchase_quantity": 200, "store_transfer_quantity": 20, "food_shelf_life_days": 90, "opening_early_remaining_days": 30, "ordinary_production_age_days": 3, "gross_cost_factor": "0.55", "opening_early_cost_addition": "0.02", "ordinary_cost_addition": "0.05", "cost_rounding": "单价六位；分配和退回成本逐行保留两位，舍入差额与未舍入估值分开解释"},
        "refund": {"probability_first_shipped_line": 0.025, "delay_days": 3, "installments": 2, "returned_physical_quantity": 1, "financial_quantity_each": "0.5", "bad_inspection_order_modulus": 3, "first_two_orders_forced": True},
        "hr": {"baseline_hire_date": "2020-01-01", "replacements_per_month": 2, "replacement_day": 15, "no_replacement_months": ["2026-05", "2026-06"], "major_department_fraction": "0.25", "fixed_salary": "8000.00", "employer_cost": "1000.00", "ordinary_bonus": "1000.00", "performance_score_range": [75, 100], "grade_A_minimum": 90, "grade_B_minimum": 75, "leave": "合成带薪假，不扣固定薪资", "overtime": "已含月奖金，不二次累计企业成本", "cost_allocation": "任职与月份重叠自然日占比；更正保留分项事实键与跨库引用", "unpaid_at_cutoff": "实际发放日晚于观察截止时，paid_on为空"},
    },
}


def warehouse_name(t):
    return ("sales_" if t["database"] == "postgres" else "hr_") + t["name"].replace(".", "_")


DIMENSIONS = {"core.organization_history", "core.product_history", "core.customer", "core.customer_binding", "organization_history", "assignment"}


def sql_type(kind, database):
    if kind == TIME:
        return {"postgres": "timestamp with time zone", "mysql": "datetime(6)", "hive": "timestamp"}[database]
    return kind


def quote(name, database):
    q = '"' if database == "postgres" else "`"
    return ".".join(q + p + q for p in name.split("."))


def source_ddl(tables, database):
    selected = [t for t in tables if t["database"] == database]
    lines = ["-- 离线模型草案；须在空库执行并核对实际结构后才可定稿。"]
    if database == "postgres":
        lines += ["CREATE SCHEMA IF NOT EXISTS " + s + ";" for s in ("core", "inventory", "sales", "cost", "prep")]
    else:
        lines += ["SET time_zone = '+00:00';", "SET NAMES utf8mb4;"]
    for t in selected:
        fields = []
        for col in t["columns"]:
            fields.append("  " + quote(col["name"], database) + " " + sql_type(col["type"], database) + ("" if col["nullable"] else " NOT NULL"))
        fields.append("  PRIMARY KEY (id)")
        fields += ["  UNIQUE (" + ", ".join(quote(c, database) for c in u) + ")" for u in t["unique"]]
        fields += ["  CHECK (" + check + ")" for check in t["checks"]]
        tail = " ENGINE=InnoDB DEFAULT CHARSET=utf8mb4" if database == "mysql" else ""
        lines += ["-- " + t["grain"], "CREATE TABLE " + quote(t["name"], database) + " (\n" + ",\n".join(fields) + "\n)" + tail + ";"]
    # 全部表建好后再添加外键，覆盖销售与库存间的有向关联。
    for t in selected:
        for col in t["columns"]:
            if col["references"]:
                parent, key = col["references"].rsplit(".", 1)
                lines.append("ALTER TABLE " + quote(t["name"], database) + " ADD FOREIGN KEY (" + quote(col["name"], database) + ") REFERENCES " + quote(parent, database) + " (" + quote(key, database) + ");")
    schema = "prep." if database == "postgres" else "prep_"
    lines += [f"CREATE TABLE {schema}change_batch (batch_id varchar(64) PRIMARY KEY, committed_at {sql_type(TIME, database)} NOT NULL, sealed_sha256 varchar(64) NOT NULL);",
              f"CREATE TABLE {schema}change_event (id bigint PRIMARY KEY, batch_id varchar(64) NOT NULL, table_name varchar(128) NOT NULL, business_key varchar(255) NOT NULL, source_version bigint NOT NULL, operation varchar(8) NOT NULL, before_dates text, after_dates text, before_payload text, after_payload text, UNIQUE(table_name,business_key,source_version), FOREIGN KEY(batch_id) REFERENCES {schema}change_batch(batch_id));",
              f"CREATE TABLE {schema}load_chunk (chunk_key varchar(255) PRIMARY KEY, sha256 varchar(64) NOT NULL, row_count bigint NOT NULL, committed_at {sql_type(TIME, database)} NOT NULL);"]
    return "\n\n".join(lines) + "\n"


def hive_ddl(tables):
    lines = ["-- 离线草案；ODS JSONL 原始载荷、分区和转换须在 Hive 4.2.1 实测。"]
    lines += [f"CREATE DATABASE IF NOT EXISTS {db};" for db in ("ods", "dim", "dwd", "dws", "ads")]
    for t in tables:
        name = warehouse_name(t)
        lines.append(f"CREATE EXTERNAL TABLE ods.{name} (business_key string, source_version bigint, operation string, business_date date, raw_payload string) PARTITIONED BY (source_system string, batch_id string) ROW FORMAT SERDE 'org.apache.hive.hcatalog.data.JsonSerDe' STORED AS TEXTFILE;")
        fields = ["  " + quote(c["name"], "hive") + " " + sql_type(c["type"], "hive") for c in t["columns"]]
        fields += ["  warehouse_batch string", "  warehouse_version string"]
        if t["name"] in DIMENSIONS:
            lines.append(f"CREATE TABLE dim.{name} (\n" + ",\n".join(["  warehouse_key string", *fields]) + "\n) STORED AS ORC;")
        else:
            lines.append(f"CREATE TABLE dwd.{name} (\n" + ",\n".join(fields + ["  organization_history_key string", "  product_history_key string"]) + "\n) PARTITIONED BY (dt string) STORED AS ORC;")
    summaries = {
        "sales_day": "channel_id bigint, location_id bigint, order_count bigint, original_amount decimal(18,2), merchant_discount decimal(18,2), platform_subsidy decimal(18,2), paid_goods_amount decimal(18,2), net_revenue decimal(18,2), tax_amount decimal(18,2)",
        "payment_day": "channel_id bigint, paid_order_count bigint, payment_amount decimal(18,2)",
        "refund_day": "channel_id bigint, refund_amount decimal(18,2), original_order_month string",
        "inventory_day": "location_id bigint, batch_id bigint, opening_quantity decimal(18,4), movement_quantity decimal(18,4), closing_quantity decimal(18,4), reserved_quantity decimal(18,4), in_transit_quantity decimal(18,4)",
        "hr_month": "organization_code string, month_end_headcount bigint, average_headcount decimal(18,6), fixed_cost decimal(18,2), bonus_cost decimal(18,2), employer_cost decimal(18,2), total_cost decimal(18,2)",
    }
    for name, fields in summaries.items():
        lines.append(f"CREATE TABLE dws.{name} ({fields}, warehouse_batch string, warehouse_version string) PARTITIONED BY (dt string) STORED AS ORC;")
    for name, fields in {"retail_day": "channel_id bigint, payment_amount decimal(18,2), refund_amount decimal(18,2), cash_net_amount decimal(18,2), net_revenue decimal(18,2), sales_cost_net decimal(18,2), direct_expense_net decimal(18,2)", "hr_month": summaries["hr_month"]}.items():
        lines.append(f"CREATE TABLE ads.{name} ({fields}, warehouse_batch string, warehouse_version string) PARTITIONED BY (dt string) STORED AS ORC;")
    return "\n\n".join(lines) + "\n"


def build(work):
    tables = contract()
    all_names = {(t["database"], t["name"]): t for t in tables}
    if len(all_names) != len(tables):
        raise ValueError("模型表名重复")
    for t in tables:
        cols = {c["name"] for c in t["columns"]}
        if len(cols) != len(t["columns"]):
            raise ValueError("模型列名重复：" + t["name"])
        for col in t["columns"]:
            if col["references"]:
                parent, key = col["references"].rsplit(".", 1)
                target = all_names.get((t["database"], parent))
                if not target or key not in {c["name"] for c in target["columns"]}:
                    raise ValueError("未解析的模型引用：" + col["references"])
        for unique in t["unique"]:
            if not set(unique) <= cols:
                raise ValueError("未解析的唯一键")
    model = {"status": "DRAFT_NOT_DATABASE_VALIDATED", "tables": tables, "parameters": PROFILES}
    version = hashlib.sha256(json.dumps(model, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    model["sha256"] = version
    outputs = {"config/model.json": json.dumps(model, ensure_ascii=False, indent=2),
               "config/profiles.json": json.dumps(PROFILES, ensure_ascii=False, indent=2),
               "sql/postgres/schema.sql": source_ddl(tables, "postgres"),
               "sql/mysql/schema.sql": source_ddl(tables, "mysql"),
               "sql/hive/schema.hql": hive_ddl(tables)}
    docs = ["# 数据字典（离线草案）", "", "状态：DRAFT_NOT_DATABASE_VALIDATED。以下结构尚未在实际数据库执行，不作为应用开发输入。", "", "模型 SHA-256：`" + version + "`", "", "金额为人民币元；单价六位、结算金额两位、基本单位数量四位。事件时间统一 UTC，业务日按 Asia/Shanghai。", "", "所有表的 id 为稳定主键；带 source_system、source_key、source_version、change_batch、is_deleted，可回查合成及源批次。", "", "业务表外键在本库强制，跨库组织按相同代码检查；SCD 区间左闭右开，不允许重叠，除区间长度外还需运行核验。"]
    for t in tables:
        docs += ["", "## " + t["database"] + "." + t["name"], "", "粒度：" + t["grain"], "", "|字段|类型|可空|含义及引用|", "|---|---|---|---|"]
        for col in t["columns"]:
            docs.append("|" + "|".join([col["name"], sql_type(col["type"], t["database"]), "是" if col["nullable"] else "否", col["description"] + ("；引用 " + col["references"] if col["references"] else "")]) + "|")
        docs += ["", "唯一约束：" + repr([["id"], *t["unique"]]), "检查约束：" + repr(t["checks"])]
    outputs["docs/数据字典.md"] = "\n".join(docs) + "\n"
    mapping = ["# 来源到数仓映射（离线草案）", "", "尚未执行转换或跨层对账。来源参考清单见 reports/inventory.json 与 config/source-map.json。", "", "旧零售、旧电商及两个员工来源各自保留身份，不作为新企业事实重复累计；新事实均带 synthetic-noema 来源。", "", "ODS 每行保留 business_key、source_version、operation、业务日及 raw_payload，按源和批次分区；原始载荷须包括完整字段及变更前后值。", "", "DIM 从历史源保留自然键与有效区间；warehouse_key 由源系统、业务键、有效起日构造。DWD 字段类型对应源粒度，依事件发生日匹配有效历史；不适用的维度键可空。", "", "显式删除需保留 ODS 事件并清除当前 DWD；回补从变更前后业务日、费用月及历史有效区间传播，空分区仍须覆盖。", "", "|业务源|ODS|DIM/DWD|", "|---|---|---|"]
    for t in tables:
        name = warehouse_name(t)
        mapping.append(f"|{t['database']}.{t['name']}|ods.{name}|{'dim' if t['name'] in DIMENSIONS else 'dwd'}.{name}|")
    mapping += ["", "DWS：sales_day 按订单日与明细粒度汇总；payment_day 按支付发生日独立汇总；refund_day 按成功退款发生日汇总并保留原订单月；inventory_day 按地点和批次复算期初及实物变动、占用、在途；hr_month 按有效任职逐日匹配组织计算月均/月末人数，费用按归属月及成本事实键独立汇总。", "", "ADS：retail_day 先独立聚合支付、退款、销售成本及费用，再按同一渠道和日关联；现金净额与不含税收入分别提供。hr_month 由人资明细独立复算并与 DWS 对账。总部费用单列；薪酬引用不二次计入企业成本。", "", "以上描述是转换合同草案，不能代替实际 HQL、源 SQL 及运行证据。"]
    outputs["docs/来源到数仓映射.md"] = "\n".join(mapping) + "\n"
    files = []
    for name, value in outputs.items():
        p = work / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(value + ("" if value.endswith("\n") else "\n"))
        files.append({"path": name, "size_bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    result = {"status": "DRAFT_NOT_DATABASE_VALIDATED", "model_sha256": version, "source_tables": len(tables), "postgres_tables": sum(t["database"] == "postgres" for t in tables), "mysql_tables": sum(t["database"] == "mysql" for t in tables), "files": files}
    target = work / "reports/model.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result
