import calendar
import datetime as dt
from generate import D, money, utc


class HR:
    def __init__(self, writer, parameters):
        self.g, self.p, self.s = writer, parameters, writer.state
        self.end = dt.date.fromisoformat(parameters["end_exclusive"])

    def initial(self, start):
        for org, code, kind, parent in self.s["organizations"]:
            self.g.add("organization", id=org, enterprise_code="NOEMA-SYNTH", code=code)
            self.g.add("organization_history", organization_id=org, parent_id=parent, name="合成组织" + code, valid_from="2019-01-01", valid_to="9999-12-31")
        for i in range(1, 5):
            self.g.add("position", id=i, code=f"POS-{i}", name=["店员", "仓储", "运营", "专员"][i - 1], grade="G" + str(i))
        count = self.p["employees"]
        major = count // 4
        people = [{"id": i, "hire": "2020-01-01", "leave": "9999-12-31", "org": 2 if i <= major else 100 + (i - major - 1) % self.p["stores"], "position": (i - 1) % 4 + 1} for i in range(1, count + 1)]
        # 总部/门店/中心仓/电商均有人员；奖金重点部门的前四分之一保持稳定。
        for i, person in enumerate(people[major:]):
            if i % 10 == 0:
                person["org"] = 10
            elif i % 10 == 1:
                person["org"] = 200 + i % self.p["ecommerce_channels"]
            elif i % 10 == 2:
                person["org"] = 3
        if count == 12:
            dates = [dt.date(2026, 6, 2)]
        else:
            dates = []
            current = start.replace(day=15)
            while current < self.end:
                if current.strftime("%Y-%m") not in ("2026-05", "2026-06"):
                    dates += [current, current]
                current = (current.replace(day=28) + dt.timedelta(days=4)).replace(day=15)
        for day in dates:
            previous = next(p for p in people if p["id"] > major and p["leave"] == "9999-12-31")
            previous["leave"] = day.isoformat()
            people.append({"id": len(people) + 1, "hire": day.isoformat(), "leave": "9999-12-31", "org": previous["org"], "position": previous["position"]})
        for person in people:
            self.g.add("employee", id=person["id"], employee_code=f"EMP-{person['id']:05}", name=f"合成员工{person['id']:05}", hired_on=person["hire"], left_on=person["leave"])
            intervals = [(person["hire"], person["leave"], person["org"])]
            if person["id"] == count and person["hire"] < "2026-06-01" < person["leave"] and self.end > dt.date(2026, 6, 1):
                intervals = [(person["hire"], "2026-06-01", person["org"]), ("2026-06-01", person["leave"], 101 if self.p["stores"] > 1 else 3)]
            career = person["id"] == 599 and count == 600
            if career:
                intervals = [(person["hire"], "2025-01-01", person["org"]), ("2025-01-01", "2025-02-01", person["org"]), ("2025-02-01", "2025-03-01", person["org"]), ("2025-03-01", person["leave"], person["org"])]
            assignments = []
            for begin, stop, org in intervals:
                base = 8100 if career and begin == "2025-01-01" else 7900 if career and begin == "2025-02-01" else 8000
                position = 4 if career and begin == "2025-01-01" else 2 if career and begin >= "2025-02-01" else person["position"]
                id = self.g.add("assignment", employee_id=person["id"], organization_id=org, position_id=position, base_monthly_salary=base, valid_from=begin, valid_to=stop)
                assignments.append({"id": id, "from": begin, "to": stop, "org": org, "base": base})
                kind = "hire" if begin == person["hire"] else {"2025-01-01": "promotion", "2025-02-01": "demotion", "2025-03-01": "salary"}.get(begin, "transfer") if career else "transfer"
                self.g.add("employment_event", employee_id=person["id"], assignment_id=id, kind=kind, effective_on=begin, recorded_at=utc(dt.date.fromisoformat(begin), 8))
            if person["leave"] != "9999-12-31":
                self.g.add("employment_event", employee_id=person["id"], assignment_id=assignments[-1]["id"], kind="leave", effective_on=person["leave"], recorded_at=utc(dt.date.fromisoformat(person["leave"]), 8))
            person["assignments"] = assignments
            if person["id"] > count or person["id"] == 1:
                hired = dt.date.fromisoformat(person["hire"])
                req = self.g.add("requisition", organization_id=person["org"], position_id=person["position"], opened_on=hired - dt.timedelta(days=30), headcount=1, status="filled")
                candidate = self.g.add("candidate", candidate_code=f"CAND-{person['id']:05}")
                for stage, days in [("applied", 25), ("interview", 15), ("offer", 7), ("accepted", 5), ("joined", 0)]:
                    self.g.add("recruitment_event", requisition_id=req, candidate_id=candidate, stage=stage, occurred_at=utc(hired - dt.timedelta(days=days), 9))
                self.g.add("offer", requisition_id=req, candidate_id=candidate, employee_id=person["id"], offered_on=hired - dt.timedelta(days=7), expected_on=hired, joined_on=hired, status="joined")
        self.s["people"], self.s["overtime"] = people, []

    def day(self, day):
        for person in self.s["people"]:
            if not person["hire"] <= day.isoformat() < person["leave"]:
                continue
            assignment = next(a for a in person["assignments"] if a["from"] <= day.isoformat() < a["to"])
            night = person["id"] % 17 == 0 or person["id"] == 1
            start = dt.datetime.fromisoformat(utc(day, 22 if night else 9))
            stop = start + dt.timedelta(hours=8)
            shift = self.g.add("shift", employee_id=person["id"], assignment_id=assignment["id"], business_date=day, starts_at=start, ends_at=stop, planned_hours=8)
            leave = (person["id"] + day.day) % 47 == 0 or (person["id"] == 3 and day.day == 1)
            cutoff = dt.datetime.fromisoformat(utc(self.end, 0))
            ended = stop <= cutoff
            worked = 0 if leave else 8 if ended else int((cutoff - start).total_seconds() / 3600)
            self.g.add("attendance", shift_id=shift, clock_in=None if leave else start, clock_out=None if leave or not ended else stop, worked_hours=worked, status="leave" if leave else "present")
            if leave:
                self.g.add("leave_request", employee_id=person["id"], shift_id=shift, starts_at=start, ends_at=stop, hours=8, kind="paid", status="approved")
            elif (person["id"] % 71 == 0 or person["id"] == 2) and day.day % 3 == 0 and stop + dt.timedelta(hours=2) <= cutoff:
                self.s["overtime"].append({"employee": person["id"], "shift": shift, "starts": stop.isoformat(), "ends": (stop + dt.timedelta(hours=2)).isoformat(), "month": day.strftime("%Y-%m")})

    def month(self, begin, stop):
        first = begin.replace(day=1)
        following = (first.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        period = self.g.add("performance_period", start_on=first, end_on=min(following, self.end), rule_version="score-v1-A90-B75-C60")
        bonus_keys = {}
        other_people = [p for p in self.s["people"] if p["hire"] < following.isoformat() and p["leave"] > first.isoformat() and p["org"] != 2]
        for person in self.s["people"]:
            if not person["hire"] < following.isoformat() or not person["leave"] > first.isoformat():
                continue
            score = 75 + person["id"] % 26
            performance = self.g.add("performance_result", employee_id=person["id"], period_id=period, score=score, grade="A" if score >= 90 else "B")
            for a in person["assignments"]:
                left = max(first, dt.date.fromisoformat(a["from"]))
                right = min(following, dt.date.fromisoformat(a["to"]))
                if left >= right:
                    continue
                fraction = D((right - left).days) / D(calendar.monthrange(first.year, first.month)[1])
                bonus = D(1000)
                if first.strftime("%Y-%m") == "2026-06" and self.p["employees"] == 600:
                    if a["org"] == 2:
                        bonus += D(3000)
                    else:
                        delta = money(D(150000) / len(other_people))
                        bonus += D(150000) - delta * (len(other_people) - 1) if person["id"] == other_people[-1]["id"] else delta
                paid = following + dt.timedelta(days=1)
                paid_on = paid if paid < self.end else None
                for component, value in [("fixed", D(a["base"])), ("bonus", bonus), ("employer", D(1000))]:
                    predicted = self.s["counters"].get("mysql:payroll_cost", 0) + 1
                    key = f"HR-COST-{predicted:09}"
                    id = self.g.add("payroll_cost", cost_key=key, employee_id=person["id"], assignment_id=a["id"], organization_id=a["org"], expense_month=first, paid_on=paid_on, component=component, amount=money(value * fraction), performance_result_id=performance if component == "bonus" else None, rule_version="synthetic-fixed8000-employer1000-bonus1000-v1")
                    self.g.add("cost.expense", organization_id=a["org"], expense_month=first, paid_on=paid_on, kind="payroll_reference", amount_net=money(value * fraction), hr_cost_key=key, is_reference_only=True)
                    if component == "bonus":
                        bonus_keys[person["id"]] = id
        pending = []
        for item in self.s["overtime"]:
            if item["month"] == first.strftime("%Y-%m"):
                self.g.add("overtime", employee_id=item["employee"], shift_id=item["shift"], starts_at=item["starts"], ends_at=item["ends"], hours=2, payroll_cost_id=bonus_keys[item["employee"]], status="approved")
            else:
                pending.append(item)
        self.s["overtime"] = pending
