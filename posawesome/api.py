
import frappe
from frappe.utils import now_datetime, getdate, today, nowtime
from datetime import datetime, timedelta
import random

@frappe.whitelist()
def is_vehicle_plate_enabled():
    meta = frappe.get_meta("Customer")
    return any(df.fieldname == "custom_vehicle_plate" for df in meta.fields)


@frappe.whitelist(allow_guest=True)
def get_user_language():
    user_language = frappe.session.user_language
    frappe.logger().info(f"User language: {user_language}") 
    print(f"User language: {user_language}") 
    return {"language": user_language or "default_language"}

@frappe.whitelist(allow_guest=True)
def check_customer_subscription(customer, item_code, pos_profile=None):
    subscription_result = None

    subscription = frappe.get_all(
        "Customer Subscription",
        filters={"customer": customer, "docstatus": 1},
        fields=["name", "subscription_status", "subscription_expiration_date"],
        order_by="creation desc",
        limit_page_length=1
    )

    subscription_expired = False
    if subscription:
        subscription_name = subscription[0].name
        expiration_date = subscription[0].subscription_expiration_date

        if expiration_date and getdate(expiration_date) < getdate(today()):
            frappe.db.set_value("Customer Subscription", subscription_name, "subscription_status", "Expired")
            subscription_expired = True

        if not subscription_expired:
            service_group_result = frappe.db.sql("""
                SELECT parent AS service_group
                FROM `tabServices`
                WHERE item = %s
                LIMIT 1
            """, (item_code,), as_dict=True)

            if service_group_result:
                service_group = service_group_result[0].service_group

                limit = frappe.get_all(
                    "Subscription Service Limit",
                    filters={
                        "parenttype": "Customer Subscription",
                        "parent": subscription_name,
                        "service_group": service_group
                    },
                    fields=["allowed_quantity", "unlimited"]
                )

                if limit:
                    limit_data = limit[0]

                    used_count = frappe.db.count("Used Services", {
                        "parent": subscription_name,
                        "parenttype": "Customer Subscription",
                        "service_group": service_group
                    }) if not limit_data.unlimited else 0

                    remaining = None if limit_data.unlimited else limit_data.allowed_quantity - used_count

                    if not limit_data.unlimited and remaining <= 0:
                        frappe.db.set_value("Customer Subscription", subscription_name, "subscription_status", "Expired")
                        subscription_expired = True

                    if not subscription_expired:
                        subscription_result = {
                            "is_allowed": True,
                            "free_item": True,
                            "remaining": remaining,
                            "discount_percentage": 100,
                            "reason": "subscription_free_item"
                        }

    if (not subscription_result or subscription_expired) and pos_profile:
        offer_periods = frappe.get_all(
            "Wash Offer Period",
            filters={
                "parenttype": "POS Profile",
                "parent": pos_profile,
                "parentfield": "custom_offer_periods"
            },
            fields=["date", "from_time", "to_time", "discount"]
        )

        now_dt = datetime.now()
        now_sec = now_dt.hour*3600 + now_dt.minute*60 + now_dt.second

        for offer in offer_periods:
            offer_date = getdate(offer.date)
            if offer_date != getdate(today()):
                continue

            if isinstance(offer.from_time, timedelta):
                from_sec = int(offer.from_time.total_seconds())
            elif isinstance(offer.from_time, str):
                h, m, s = map(int, offer.from_time.split(":"))
                from_sec = h*3600 + m*60 + s
            else:
                from_sec = 0

            if isinstance(offer.to_time, timedelta):
                to_sec = int(offer.to_time.total_seconds())
            elif isinstance(offer.to_time, str):
                h, m, s = map(int, offer.to_time.split(":"))
                to_sec = h*3600 + m*60 + s
            else:
                to_sec = 86400

            if from_sec <= now_sec <= to_sec:
                subscription_result = {
                    "is_allowed": True,
                    "discount_percentage": offer.discount,
                    "free_item": False,
                    "reason": "global_pos_discount"
                }
                break

    if not subscription_result:
        subscription_result = {"is_allowed": False, "free_item": False, "reason": "no_active_subscription"}

    return subscription_result


@frappe.whitelist()
def consume_subscription_usage(customer, item_code, reference_doc=None, qty=1,
                               posting_date=None, posting_time=None):

    sub = frappe.get_all(
        "Customer Subscription",
        filters={"customer": customer, "docstatus": 1},
        fields=["name", "subscription_status", "subscription_expiration_date"],
        order_by="creation desc",
        limit_page_length=1
    )
    if not sub:
        return {"ok": False, "reason": "no_active_subscription"}

    subscription_name = sub[0].name

    expiration_date = sub[0].subscription_expiration_date
    if expiration_date and getdate(expiration_date) < getdate(today()):
        frappe.db.set_value("Customer Subscription", subscription_name, "subscription_status", "Expired")
        return {"ok": False, "reason": "subscription_expired_by_date"}

    group_res = frappe.db.sql("""
        SELECT parent FROM `tabServices`
        WHERE item = %s
        LIMIT 1
    """, (item_code,), as_dict=True)

    if not group_res:
        return {"ok": False, "reason": "no_service_group"}

    service_group = group_res[0].parent

    limit = frappe.get_all(
        "Subscription Service Limit",
        filters={
            "parenttype": "Customer Subscription",
            "parent": subscription_name,
            "service_group": service_group
        },
        fields=["allowed_quantity", "unlimited"]
    )

    if not limit:
        return {"ok": False, "reason": "no_limit_defined"}

    limit_data = limit[0]

    if limit_data.unlimited:
        remaining = None
    else:
        used_count = frappe.db.count("Used Services", {
            "parent": subscription_name,
            "parenttype": "Customer Subscription",
            "service_group": service_group
        })
        remaining = limit_data.allowed_quantity - used_count

        if remaining <= 0:
            frappe.db.set_value("Customer Subscription", subscription_name, "subscription_status", "Expired")
            return {"ok": False, "reason": "limit_reached"}

    item_name = frappe.get_value("Item", item_code, "item_name", as_dict=False) or item_code
    used_doc = frappe.get_doc({
        "doctype": "Used Services",
        "parent": subscription_name,
        "parenttype": "Customer Subscription",
        "parentfield": "used_services",
        "service_group": service_group,
        "service": item_code,
        "item_name": item_name,
        "used_quantity": qty,
        "invoice": reference_doc or "",
        "reference_doctype": "Sales Invoice" if reference_doc else "",
        "reference": reference_doc or "",
        "used_on": f"{posting_date} {posting_time}" if posting_date else now_datetime()
    })
    used_doc.insert(ignore_permissions=True)
    frappe.db.commit()

    return {"ok": True, "remaining": remaining - qty if remaining != None else None}


def on_sales_invoice_submit(doc, method):
    for it in doc.items:
        try:
            result = check_customer_subscription(
                customer=doc.customer,
                item_code=it.item_code,
                pos_profile=(doc.pos_profile or None)
            )

            if result.get("free_item"):
                consume_subscription_usage(
                    customer=doc.customer,
                    item_code=it.item_code,
                    reference_doc=doc.name,
                    qty=it.qty or 1,
                    posting_date=doc.posting_date,
                    posting_time=doc.posting_time
                )
        except Exception as e:
            frappe.log_error(
                f"consume_subscription_usage failed for {it.item_code} in {doc.name}: {e}"
            )



def generate_unique_barcode():
    for _ in range(10):
        barcode = str(random.randint(100000000000, 999999999999))  # 12 digits
        if not frappe.db.exists("Item Barcode", {"barcode": barcode}):
            return barcode
    return None

def before_save_item(doc, method):
    if not doc.barcodes:
        new_barcode = generate_unique_barcode()
        if new_barcode:
            doc.append("barcodes", {
                "barcode": new_barcode,
                "uom": "Nos"
            })
