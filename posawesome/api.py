import frappe

@frappe.whitelist(allow_guest=True)
def get_user_language():
    user_language = frappe.session.user_language
    frappe.logger().info(f"User language: {user_language}") 
    print(f"User language: {user_language}") 

    return {"language": user_language or "default_language"}

# @frappe.whitelist()
# def check_customer_subscription(customer, item_code):
#     subscription = frappe.get_all("Customer Subscription",
#         filters={"customer": customer, "docstatus": 1},
#         fields=["name"],
#         order_by="creation desc",
#         limit_page_length=1
#     )
#     if not subscription:
#         return {"is_allowed": False}

#     subscription_name = subscription[0].name

#     # 🔍 ابحث عن الـ Service Group الذي يحتوي على هذا الـitem
#     service_group_result = frappe.db.sql("""
#         SELECT parent FROM `tabServices`
#         WHERE item = %s
#         LIMIT 1
#     """, (item_code,), as_dict=True)

#     if not service_group_result:
#         return {"is_allowed": False, "free_item": True}

#     service_group = service_group_result[0].parent

#     limit = frappe.get_all("Subscription Service Limit",
#         filters={
#             "parenttype": "Customer Subscription",
#             "parent": subscription_name,
#             "service_group": service_group
#         },
#         fields=["allowed_quantity", "unlimited"]
#     )

#     if not limit:
#         return {"is_allowed": False, "free_item": True}

#     limit_data = limit[0]

#     if limit_data.unlimited:
#         return {"is_allowed": True}

#     # 🔢 نحسب كم تم استخدام الخدمة فعليًا
#     used_count = frappe.db.count("Used Services", {
#         "parent": subscription_name,
#         "parenttype": "Customer Subscription",
#         "service_group": service_group
#     })

#     remaining = limit_data.allowed_quantity - used_count

#     if remaining > 0:
#         return {"is_allowed": True, "remaining": remaining}
#     else:
#         return {"is_allowed": False, "free_item": True, "remaining": 0}
@frappe.whitelist()
def check_customer_subscription(customer, item_code):
    subscription = frappe.get_all("Customer Subscription",
        filters={"customer": customer, "docstatus": 1},
        fields=["name"],
        order_by="creation desc",
        limit_page_length=1
    )
    if not subscription:
        frappe.throw("No active subscription found")
        return {"is_allowed": False}

    subscription_name = subscription[0].name

    # ✅ تأكد من اسم الجدول الصحيح هنا
    service_group_result = frappe.db.sql("""
        SELECT parent FROM `tabServices`
        WHERE item = %s
        LIMIT 1
    """, (item_code,), as_dict=True)

    if not service_group_result:
        return {"is_allowed": False, "free_item": True}

    service_group = service_group_result[0].parent

    limit = frappe.get_all("Subscription Service Limit",
        filters={
            "parenttype": "Customer Subscription",
            "parent": subscription_name,
            "service_group": service_group
        },
        fields=["allowed_quantity", "unlimited"]
    )

    if not limit:
        return {"is_allowed": False, "free_item": True}

    limit_data = limit[0]

    if limit_data.unlimited:
        return {"is_allowed": True}

    used_count = frappe.db.count("Used Services", {
        "parent": subscription_name,
        "parenttype": "Customer Subscription",
        "service_group": service_group
    })

    remaining = limit_data.allowed_quantity - used_count
    if remaining > 0:
        return {"is_allowed": True, "remaining": remaining}
    else:
        return {"is_allowed": False, "free_item": True, "remaining": 0}
