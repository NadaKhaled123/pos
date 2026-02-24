import frappe
from frappe import _

def execute(filters=None):
    filters = frappe._dict(filters or {})
    _set_defaults(filters)

    columns = get_columns()
    data = get_data(filters)
    report_summary = get_report_summary(data)
    chart = get_chart(data)

    return columns, data, None, chart, report_summary


def _set_defaults(filters):
    if not filters.get("from_date"):
        filters.from_date = frappe.utils.nowdate()
    if not filters.get("to_date"):
        filters.to_date = frappe.utils.nowdate()
    if filters.from_date > filters.to_date:
        frappe.throw(_("From Date cannot be after To Date."))


def get_columns():
    return [
        {"label": _("Shift"), "fieldname": "shift", "fieldtype": "Link", "options": "POS Closing Shift", "width": 170},
        {"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 110},
        {"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 120},
        {"label": _("POS Profile"), "fieldname": "pos_profile", "fieldtype": "Link", "options": "POS Profile", "width": 140},
        {"label": _("Cashier"), "fieldname": "cashier", "fieldtype": "Link", "options": "User", "width": 140},

        {"label": _("Shift Start"), "fieldname": "period_start_date", "fieldtype": "Datetime", "width": 160},
        {"label": _("Shift End"), "fieldname": "period_end_date", "fieldtype": "Datetime", "width": 160},

        {"label": _("Net Total"), "fieldname": "net_total", "fieldtype": "Currency", "width": 120},
        {"label": _("Grand Total"), "fieldname": "grand_total", "fieldtype": "Currency", "width": 120},
        {"label": _("Total Qty"), "fieldname": "total_quantity", "fieldtype": "Float", "width": 90},

        {"label": _("Invoices"), "fieldname": "invoices_count", "fieldtype": "Int", "width": 90},
        {"label": _("Invoices Amount"), "fieldname": "invoices_amount", "fieldtype": "Currency", "width": 140},

        {"label": _("Opening Total"), "fieldname": "opening_total", "fieldtype": "Currency", "width": 130},
        {"label": _("Expected Total"), "fieldname": "expected_total", "fieldtype": "Currency", "width": 130},
        {"label": _("Closing Total"), "fieldname": "closing_total", "fieldtype": "Currency", "width": 130},
        {"label": _("Difference Total"), "fieldname": "difference_total", "fieldtype": "Currency", "width": 140},
    ]


def get_data(filters):
    conditions = ["pcs.docstatus = 1", "pcs.posting_date BETWEEN %(from_date)s AND %(to_date)s"]
    values = {"from_date": filters.from_date, "to_date": filters.to_date}

    if filters.get("company"):
        conditions.append("pcs.company = %(company)s")
        values["company"] = filters.company

    if filters.get("pos_profile"):
        conditions.append("pcs.pos_profile = %(pos_profile)s")
        values["pos_profile"] = filters.pos_profile

    if filters.get("cashier"):
        conditions.append("pcs.user = %(cashier)s")
        values["cashier"] = filters.cashier

    where_clause = " AND ".join(conditions)

    # 1) تجميع المدفوعات من جدول POS Closing Shift Detail (parentfield = payment_reconciliation)
    pay_sub = """
        SELECT
            d.parent AS shift,
            SUM(IFNULL(d.opening_amount, 0)) AS opening_total,
            SUM(IFNULL(d.expected_amount, 0)) AS expected_total,
            SUM(IFNULL(d.closing_amount, 0)) AS closing_total,
            SUM(IFNULL(d.difference, 0)) AS difference_total
        FROM `tabPOS Closing Shift Detail` d
        WHERE d.parenttype = 'POS Closing Shift'
          AND d.parentfield = 'payment_reconciliation'
        GROUP BY d.parent
    """

    # 2) عدد الفواتير + مجموعها من Sales Invoice Reference (parentfield = pos_transactions)
    inv_sub = """
        SELECT
            r.parent AS shift,
            COUNT(*) AS invoices_count,
            SUM(IFNULL(r.grand_total, 0)) AS invoices_amount
        FROM `tabSales Invoice Reference` r
        WHERE r.parenttype = 'POS Closing Shift'
          AND r.parentfield = 'pos_transactions'
        GROUP BY r.parent
    """

    query = f"""
        SELECT
            pcs.name AS shift,
            pcs.posting_date,
            pcs.company,
            pcs.pos_profile,
            pcs.user AS cashier,
            pcs.period_start_date,
            pcs.period_end_date,
            pcs.net_total,
            pcs.grand_total,
            pcs.total_quantity,

            IFNULL(inv.invoices_count, 0) AS invoices_count,
            IFNULL(inv.invoices_amount, 0) AS invoices_amount,

            IFNULL(pay.opening_total, 0) AS opening_total,
            IFNULL(pay.expected_total, 0) AS expected_total,
            IFNULL(pay.closing_total, 0) AS closing_total,
            IFNULL(pay.difference_total, 0) AS difference_total

        FROM `tabPOS Closing Shift` pcs
        LEFT JOIN ({inv_sub}) inv ON inv.shift = pcs.name
        LEFT JOIN ({pay_sub}) pay ON pay.shift = pcs.name
        WHERE {where_clause}
        ORDER BY pcs.posting_date ASC, pcs.period_end_date ASC
    """

    return frappe.db.sql(query, values=values, as_dict=True)


def get_report_summary(data):
    shifts = len(data)
    gt = sum(float(d.get("grand_total") or 0) for d in data)
    nt = sum(float(d.get("net_total") or 0) for d in data)
    inv_cnt = sum(int(d.get("invoices_count") or 0) for d in data)
    diff = sum(float(d.get("difference_total") or 0) for d in data)

    return [
        {"label": _("Shifts"), "value": shifts, "indicator": "Blue"},
        {"label": _("Invoices"), "value": inv_cnt, "indicator": "Blue"},
        {"label": _("Net Total"), "value": nt, "indicator": "Green"},
        {"label": _("Grand Total"), "value": gt, "indicator": "Green"},
        # {"label": _("Difference Total"), "value": diff, "indicator": "Orange" if diff else "Green"},
    ]


def get_chart(data):
    labels = [d["shift"] for d in data[:20]]
    values = [float(d.get("grand_total") or 0) for d in data[:20]]
    return {
        "data": {"labels": labels, "datasets": [{"name": _("Grand Total"), "values": values}]},
        "type": "bar",
    }
