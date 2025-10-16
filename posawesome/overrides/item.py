import frappe

def add_auto_barcode(doc, method):
    if not doc.barcodes:
        barcode_value = str(int(frappe.utils.now_datetime().timestamp() * 1000))
        doc.append("barcodes", {
            "barcode": barcode_value,
            "uom": doc.stock_uom or ""
        })
