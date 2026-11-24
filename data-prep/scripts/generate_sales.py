import datetime as dt
from decimal import ROUND_DOWN
from generate import D, CENT, money, utc


class Sales:
    def __init__(self, writer, parameters):
        self.g, self.p, self.s = writer, parameters, writer.state
        self.end = dt.date.fromisoformat(parameters["end_exclusive"])

    def batch(self, sku, day, *, opening=False, earlier=False):
        price = D(8 + sku % 83)
        rate = D("0.09") if sku % 2 else D("0.13")
        gross = (price * D("0.55") + (D("0.02") if earlier else D("0.05"))).quantize(D("0.000001"))
        net = (gross / (1 + rate)).quantize(D("0.000001"))
        purchase = None
        if not opening:
            po = self.g.add("inventory.purchase_order", supplier_id=(sku - 1) % 4 + 1, ordered_at=utc(day, 6), status="received")
            purchase = self.g.add("inventory.purchase_line", purchase_order_id=po, product_id=sku, quantity=200, unit_cost_gross=gross, unit_cost_net=net, tax_rate=rate)
        predicted = self.s["counters"].get("postgres:inventory.batch", 0) + 1
        expiry = (day + dt.timedelta(days=(30 if earlier else 87))).isoformat() if sku % 2 else None
        production_age = 60 if earlier and sku % 2 else 3
        id = self.g.add("inventory.batch", purchase_line_id=purchase, product_id=sku, batch_code=f"B-{predicted:09}", produced_on=day - dt.timedelta(days=production_age), expires_on=expiry, received_at=utc(day, 7), unit_cost_gross=gross, unit_cost_net=net)
        self.s["batches"][str(id)] = {"sku": sku, "expires": expiry, "received_at": utc(day, 7), "code": f"B-{predicted:09}", "gross": str(gross), "net": str(net)}
        self.s.setdefault("sku_batches", {}).setdefault(str(sku), []).append(str(id))
        if not opening:
            receipt = self.g.add("inventory.receipt", purchase_line_id=purchase, batch_id=id, location_id=1, quantity=200, received_at=utc(day, 7), business_date=day)
            self.change(1, id, 200, day, "receipt", hour=7, receipt_id=receipt)
        return id

    def change(self, location, batch, quantity, day, kind, hour=11, **references):
        key = str(location) + ":" + str(batch)
        self.s["stock"][key] = str(D(self.s["stock"].get(key, "0")) + D(quantity))
        if D(self.s["stock"][key]) < 0:
            raise ValueError("生成实物库存为负：" + key)
        return self.g.add("inventory.movement", location_id=location, batch_id=batch, kind=kind, quantity_delta=quantity, occurred_at=utc(day, hour), business_date=day, **references)

    def opening(self, start):
        day = start - dt.timedelta(days=1)
        for sku in range(1, self.p["skus"] + 1):
            for earlier in (True, False):
                batch = self.batch(sku, day, opening=True, earlier=earlier)
                for location in range(1, self.p["stores"] + 2):
                    quantity = (20 if earlier else 80) if location == 1 else (1 if earlier else 4)
                    self.g.add("inventory.opening", location_id=location, batch_id=batch, as_of=day, quantity=quantity)
                    self.s["stock"][f"{location}:{batch}"] = str(quantity)
        # 期初在途：期初仓库已有量转出，期末关系由发送=接收+在途核对。
        transfer = self.g.add("inventory.transfer", from_location_id=1, to_location_id=2, sent_at=utc(day, 8), status="received")
        line = self.g.add("inventory.transfer_line", transfer_id=transfer, batch_id=1, sent_quantity=1, received_quantity=1, difference_quantity=0, received_at=utc(start, 9))
        self.change(1, 1, -1, day, "transfer_out", hour=8, transfer_line_id=line)
        self.s["opening_transfer_line"] = line

    def receive_opening_transfer(self, day):
        self.change(2, 1, 1, day, "transfer_in", hour=9, transfer_line_id=self.s["opening_transfer_line"])

    def expire(self, location, sku, day):
        for batch in self.s["sku_batches"].get(str(sku), []):
            info = self.s["batches"][batch]
            if not info["expires"] or info["expires"] > day.isoformat():
                continue
            key = f"{location}:{batch}"
            qty = D(self.s["stock"].get(key, "0"))
            if qty:
                if D(self.s["reserved"].get(key, "0")):
                    raise ValueError("过期批次仍有占用，需明确释放事件")
                movement = self.change(location, int(batch), -qty, day, "scrap", hour=8)
                self.g.add("inventory.loss", movement_id=movement, batch_id=int(batch), location_id=location, quantity=qty, cost_net=money(qty * D(info["net"])), business_date=day, reason="合成食品到期报损")

    def available(self, location, sku, day):
        self.expire(location, sku, day)
        result = []
        for batch in self.s["sku_batches"].get(str(sku), []):
            key = f"{location}:{batch}"
            quantity = D(self.s["stock"].get(key, "0")) - D(self.s["reserved"].get(key, "0"))
            if quantity > 0:
                result.append((int(batch), quantity))
        return sorted(result, key=lambda x: (self.s["batches"][str(x[0])]["expires"] or "9999-12-31", self.s["batches"][str(x[0])]["received_at"], self.s["batches"][str(x[0])]["code"]))

    def ensure(self, location, sku, quantity, day):
        rows = self.available(location, sku, day)
        if sum((q for _, q in rows), D(0)) >= quantity:
            return rows
        if location == 1:
            self.batch(sku, day)
        else:
            central = self.ensure(1, sku, D(20), day)
            transfer = self.g.add("inventory.transfer", from_location_id=1, to_location_id=location, sent_at=utc(day, 9), status="received")
            remaining = D(20)
            for batch, available in central:
                take = min(remaining, available)
                if take <= 0:
                    continue
                line = self.g.add("inventory.transfer_line", transfer_id=transfer, batch_id=batch, sent_quantity=take, received_quantity=take, difference_quantity=0, received_at=utc(day, 10))
                self.change(1, batch, -take, day, "transfer_out", hour=9, transfer_line_id=line)
                self.change(location, batch, take, day, "transfer_in", hour=10, transfer_line_id=line)
                remaining -= take
                if not remaining:
                    break
        return self.available(location, sku, day)

    def reserve(self, line, location, sku, quantity, day):
        remaining, results = D(quantity), []
        for batch, available in self.ensure(location, sku, D(quantity), day):
            take = min(available, remaining)
            key = f"{location}:{batch}"
            self.s["reserved"][key] = str(D(self.s["reserved"].get(key, "0")) + take)
            self.g.add("inventory.reservation_event", order_line_id=line, location_id=location, batch_id=batch, kind="reserve", quantity_delta=take, occurred_at=utc(day, 10), business_date=day)
            results.append((batch, take))
            remaining -= take
            if not remaining:
                break
        if remaining:
            raise ValueError("可用库存不足时没有停止订单")
        return results

    def release(self, line, location, batch, quantity, day, kind):
        key = f"{location}:{batch}"
        self.s["reserved"][key] = str(D(self.s["reserved"][key]) - quantity)
        self.g.add("inventory.reservation_event", order_line_id=line, location_id=location, batch_id=batch, kind=kind, quantity_delta=-quantity, occurred_at=utc(day, 11), business_date=day)

    def split_discount(self, total, originals):
        values = [(total * amount / sum(originals)).quantize(CENT, rounding=ROUND_DOWN) for amount in originals]
        tail = int((total - sum(values)) / CENT)
        for i in range(tail):
            values[i % len(values)] += CENT
        return values

    def order(self, day, channel, location, rng, opening=False):
        next_id = self.s["counters"].get("postgres:sales.orders", 0) + 1
        forced = next_id in (2, 3)
        cancelled = not opening and not forced and rng.random() < 0.04
        pending = opening or (not forced and day == self.end - dt.timedelta(days=1) and rng.random() < 0.02)
        paid_unshipped = channel >= 100 and day >= self.end - dt.timedelta(days=2) and not cancelled and not pending and rng.random() < 0.08
        sku = 1 if forced else rng.randint(1, self.p["skus"])
        lines = [(sku, 3 if forced else rng.choice([1, 1, 1, 2]))]
        if rng.random() < 0.55 or forced:
            lines.append((sku % self.p["skus"] + 1, 1))
        originals = [money(D(8 + s % 83) * q) for s, q in lines]
        merchant = money(sum(originals) * (D("0.25") if channel == 100 and day.strftime("%Y-%m") == "2026-06" else D("0.15") if day.weekday() == 4 else D("0.08")))
        platform = money(sum(originals) * D("0.02")) if channel >= 100 else D(0)
        merchant_lines, platform_lines = self.split_discount(merchant, originals), self.split_discount(platform, originals)
        goods = sum(originals) - merchant - platform
        freight = D(5) if channel >= 100 else D(0)
        customer = None if next_id % 5 == 0 else (next_id % self.s["customers"]) + 1
        platform_account = None
        if channel >= 100:
            member = next_id % min(self.s["customers"], 100) + 1
            platform_account = (channel - 100) * min(self.s["customers"], 100) + member
            customer = member if member % 3 else None
        status = "pending" if pending else "cancelled" if cancelled else "paid" if paid_unshipped else "shipped"
        signed_at = utc(day + dt.timedelta(days=2), 15) if day + dt.timedelta(days=2) < self.end else None
        if status == "shipped" and signed_at:
            status = "signed"
        order = self.g.add("sales.orders", channel_id=channel, location_id=location, customer_id=customer, platform_account_id=platform_account, created_at=utc(day, 10), business_date=day, status=status, currency="CNY", original_amount=sum(originals), merchant_discount=merchant, platform_subsidy=platform, goods_amount=goods, freight_amount=freight, payable_amount=goods + freight)
        self.g.add("sales.order_status_event", order_id=order, to_status="pending", occurred_at=utc(day, 10), business_date=day)
        payment = None
        shipment = None
        if not pending and not cancelled:
            payment = self.g.add("sales.payment", order_id=order, paid_at=utc(day, 10, 5), business_date=day, amount=goods + freight, status="success")
            self.g.add("sales.order_status_event", order_id=order, from_status="pending", to_status="paid", occurred_at=utc(day, 10, 5), business_date=day)
            if not paid_unshipped:
                shipment = self.g.add("sales.shipment", order_id=order, shipped_at=utc(day, 11), signed_at=signed_at, business_date=day)
                self.g.add("sales.order_status_event", order_id=order, from_status="paid", to_status="shipped", occurred_at=utc(day, 11), business_date=day)
                if signed_at:
                    self.g.add("sales.order_status_event", order_id=order, from_status="shipped", to_status="signed", occurred_at=signed_at, business_date=day + dt.timedelta(days=2))
        for index, ((sku, quantity), original, discount, subsidy) in enumerate(zip(lines, originals, merchant_lines, platform_lines)):
            paid_goods = original - discount - subsidy
            rate = D("0.09") if sku % 2 else D("0.13")
            net = money((original - discount) / (1 + rate))
            line = self.g.add("sales.order_line", order_id=order, line_no=index + 1, product_id=sku, quantity=quantity, unit_price=D(8 + sku % 83), original_amount=original, merchant_discount=discount, platform_subsidy=subsidy, paid_goods_amount=paid_goods, net_revenue=net, tax_amount=original - discount - net, tax_rate=rate)
            if pending:
                continue
            allocated = self.reserve(line, location, sku, quantity, day)
            returned_allocation = None
            for batch, take in allocated:
                if cancelled:
                    self.release(line, location, batch, take, day, "release")
                elif shipment:
                    info = self.s["batches"][str(batch)]
                    allocation = self.g.add("sales.batch_allocation", order_line_id=line, shipment_id=shipment, location_id=location, batch_id=batch, quantity=take, cost_gross=money(take * D(info["gross"])), cost_net=money(take * D(info["net"])), business_date=day)
                    self.release(line, location, batch, take, day, "consume")
                    self.change(location, batch, -take, day, "sale", batch_allocation_id=allocation)
                    if returned_allocation is None:
                        returned_allocation = (allocation, batch)
            if index == 0 and payment and shipment and (forced or rng.random() < 0.025):
                self.s["returns"].append({"day": (day + dt.timedelta(days=3)).isoformat(), "payment": payment, "line": line, "amount": str(money(paid_goods / quantity)), "allocation": returned_allocation[0], "batch": returned_allocation[1], "location": location, "bad": order % 3 == 0, "freight": str(freight if order % 7 == 0 else 0)})
        if cancelled:
            self.g.add("sales.order_status_event", order_id=order, from_status="pending", to_status="cancelled", occurred_at=utc(day, 11), business_date=day)

    def process_returns(self, day):
        remaining = []
        for item in self.s["returns"]:
            if item["day"] != day.isoformat():
                remaining.append(item)
                continue
            amount = D(item["amount"])
            first = money(amount / 2)
            allocation = None
            for part, hour in [(first, 12), (amount - first, 14)]:
                freight = D(item["freight"]) if hour == 14 else D(0)
                refund = self.g.add("sales.refund", payment_id=item["payment"], requested_at=utc(day, 11), refunded_at=utc(day, hour), business_date=day, status="success", amount=part + freight)
                allocation = self.g.add("sales.refund_allocation", refund_id=refund, order_line_id=item["line"], kind="goods", amount=part, quantity="0.5")
                if freight:
                    self.g.add("sales.refund_allocation", refund_id=refund, kind="freight", amount=freight, quantity=0)
            info = self.s["batches"][str(item["batch"])]
            bad = item["bad"] or (info["expires"] is not None and info["expires"] <= day.isoformat())
            inspection = self.g.add("sales.return_inspection", batch_allocation_id=item["allocation"], refund_allocation_id=allocation, location_id=item["location"], quantity=1, received_at=utc(day, 8), inspected_at=utc(day, 9), result="scrap" if bad else "restock", business_date=day)
            self.change(item["location"], item["batch"], 1, day, "return_in", hour=9, return_inspection_id=inspection)
            if bad:
                movement = self.change(item["location"], item["batch"], -1, day, "scrap", hour=9, return_inspection_id=inspection)
                self.g.add("inventory.loss", movement_id=movement, return_inspection_id=inspection, batch_id=item["batch"], location_id=item["location"], quantity=1, cost_net=money(info["net"]), business_date=day, reason="合成退货检验不合格或过期")
        self.s["returns"] = remaining

    def expenses(self, begin):
        month = begin.replace(day=1)
        for i in range(self.p["stores"]):
            self.g.add("cost.expense", organization_id=100 + i, channel_id=1 + i, expense_month=month, paid_on=month + dt.timedelta(days=5), kind="rent", amount_net=1000 + 50 * i, is_reference_only=False)
        for i in range(self.p["ecommerce_channels"]):
            self.g.add("cost.expense", organization_id=200 + i, channel_id=100 + i, expense_month=month, paid_on=month + dt.timedelta(days=8), kind="logistics", amount_net=2000 + 200 * i, is_reference_only=False)
        self.g.add("cost.expense", organization_id=1, expense_month=month, paid_on=month + dt.timedelta(days=10), kind="headquarters", amount_net=5000, is_reference_only=False)

    def expire_all(self, day):
        for sku in range(1, self.p["skus"] + 1):
            for location in range(1, self.p["stores"] + 2):
                self.expire(location, sku, day)
        batch, quantity = self.ensure(1, 3, D(1), day)[0]
        transfer = self.g.add("inventory.transfer", from_location_id=1, to_location_id=2, sent_at=utc(day, 17), status="in_transit")
        line = self.g.add("inventory.transfer_line", transfer_id=transfer, batch_id=batch, sent_quantity=1, received_quantity=0, difference_quantity=0)
        self.change(1, batch, -1, day, "transfer_out", hour=17, transfer_line_id=line)
        rows = self.available(1, 2, day)
        if rows:
            batch, quantity = rows[0]
            stocktake = self.g.add("inventory.stocktake", location_id=1, batch_id=batch, counted_at=utc(day, 18), book_quantity=quantity, counted_quantity=quantity - 1, business_date=day)
            movement = self.change(1, batch, -1, day, "adjustment", hour=18, stocktake_id=stocktake)
            self.g.add("inventory.loss", movement_id=movement, batch_id=batch, location_id=1, quantity=1, cost_net=money(self.s["batches"][str(batch)]["net"]), business_date=day, reason="合成盘点差异")
