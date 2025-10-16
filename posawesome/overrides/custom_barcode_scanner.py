import frappe
# from erpenext.public.js.utils import
from erpnext.stock.get_item_details import get_item_price


@frappe.whitelist()
def get_barcode_uom_price(item_code, uom, price_list, transaction_date=None):
    args = {
        "uom": uom,
        "price_list": price_list,
       
        "transaction_date": transaction_date,
    }

    result = get_item_price(args, item_code)
    if result:
        return result[0][1]
    return None
