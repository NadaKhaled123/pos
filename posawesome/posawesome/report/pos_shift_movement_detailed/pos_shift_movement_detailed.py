# Copyright (c) 2025, Youssef Restom and contributors
# For license information, please see license.txt
import frappe
from frappe import _

def execute(filters=None):
    filters = frappe._dict(filters or {})
    _set_defaults(filters)

    columns = get_columns()
    data = get_data(filters)
    report_summary = get_report_summary(data)

    return columns, data, None, None, report_summary


def _set_defaults(filters):
    if not filters.get("from_date"):
        filters.from_date = frappe.utils.add_days(frappe.utils.nowdate(), -7)
    if not filters.get("to_date"):
        filters.to_date = frappe.utils.nowdate()

    if filters.from_date > filters.to_date:
        frappe.throw(_("From Date cannot be after To Date."))


def _get_existing_column(doctype, candidates):
    cols = set(frappe.db.get_table_columns(doctype))
    for c in candidates:
        if c in cols:
            return c
    return None


def get_columns():
    return [
        {"label": _("Shift"), "fieldname": "shift", "fieldtype": "Link", "options": "POS Closing Shift", "width": 180},
        {"label": _("Shift Start"), "fieldname": "shift_start", "fieldtype": "Datetime", "width": 160},
        {"label": _("Shift End"), "fieldname": "shift_end", "fieldtype": "Datetime", "width": 160},
        {"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 110},

        {"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 120},
        {"label": _("POS Profile"), "fieldname": "pos_profile", "fieldtype": "Link", "options": "POS Profile", "width": 140},
        {"label": _("Cashier"), "fieldname": "cashier", "fieldtype": "Link", "options": "User", "width": 140},

        {"label": _("Sales Invoice"), "fieldname": "sales_invoice", "fieldtype": "Link", "options": "Sales Invoice", "width": 160},
        {"label": _("Invoice Date"), "fieldname": "invoice_date", "fieldtype": "Date", "width": 110},
        {"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 180},

        {"label": _("Grand Total"), "fieldname": "grand_total", "fieldtype": "Currency", "width": 120},
        {"label": _("Net Total"), "fieldname": "net_total", "fieldtype": "Currency", "width": 120},
        {"label": _("Is Return"), "fieldname": "is_return", "fieldtype": "Check", "width": 80},

        {"label": _("Payment Summary"), "fieldname": "payment_summary", "fieldtype": "Data", "width": 260},
    ]


def get_data(filters):
    # معرفة اسم حقل رابط الفاتورة داخل Sales Invoice Reference
    inv_link_field = _get_existing_column(
        "Sales Invoice Reference",
        ["sales_invoice", "pos_invoice", "invoice", "reference_name", "voucher_no"]
    ) or "sales_invoice"

    # بعض نسخ Sales Invoice Reference قد تحتوي grand_total بدل amount
    sir_amount_field = _get_existing_column("Sales Invoice Reference", ["grand_total", "amount"])

    conditions = [
        "pcs.docstatus = 1",
        "pcs.posting_date BETWEEN %(from_date)s AND %(to_date)s",
    ]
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

    if filters.get("shift"):
        conditions.append("pcs.name = %(shift)s")
        values["shift"] = filters.shift

    where_clause = " AND ".join(conditions)

    # ملخص طرق الدفع من جدول Sales Invoice Payment
    # يعرض: Cash:100 | Card:50 ...
    payment_sub = """
        SELECT
            sip.parent AS sales_invoice,
            GROUP_CONCAT(CONCAT(sip.mode_of_payment, ':', FORMAT(IFNULL(sip.amount, 0), 2)) SEPARATOR ' | ') AS payment_summary
        FROM `tabSales Invoice Payment` sip
        GROUP BY sip.parent
    """

    # مصدر المبلغ: نفضّل Sales Invoice (الأصح). لو ما لقي الفاتورة لأي سبب، نرجع لقيمة الجدول إن وجدت.
    fallback_amount = f"IFNULL(r.{sir_amount_field}, 0)" if sir_amount_field else "0"

    query = f"""
        SELECT
            pcs.name AS shift,
            pcs.period_start_date AS shift_start,
            pcs.period_end_date AS shift_end,
            pcs.posting_date AS posting_date,
            pcs.company AS company,
            pcs.pos_profile AS pos_profile,
            pcs.user AS cashier,

            si.name AS sales_invoice,
            si.posting_date AS invoice_date,
            si.customer AS customer,

            IFNULL(si.grand_total, {fallback_amount}) AS grand_total,
            IFNULL(si.net_total, 0) AS net_total,
            IFNULL(si.is_return, 0) AS is_return,

            IFNULL(pay.payment_summary, '') AS payment_summary

        FROM `tabPOS Closing Shift` pcs
        JOIN `tabSales Invoice Reference` r
            ON r.parent = pcs.name
           AND r.parenttype = 'POS Closing Shift'
           AND r.parentfield = 'pos_transactions'
        LEFT JOIN `tabSales Invoice` si
            ON si.name = r.`{inv_link_field}`
        LEFT JOIN ({payment_sub}) pay
            ON pay.sales_invoice = si.name

        WHERE {where_clause}
        ORDER BY pcs.period_end_date ASC, si.posting_date ASC, si.name ASC
    """

    return frappe.db.sql(query, values=values, as_dict=True)


def get_report_summary(data):
    inv = len(data)
    gt = sum(float(d.get("grand_total") or 0) for d in data)
    rt = sum(1 for d in data if int(d.get("is_return") or 0) == 1)

    return [
        {"label": _("Invoices"), "value": inv, "indicator": "Blue"},
        {"label": _("Returns"), "value": rt, "indicator": "Orange" if rt else "Green"},
        {"label": _("Grand Total"), "value": gt, "indicator": "Green"},
    ]
