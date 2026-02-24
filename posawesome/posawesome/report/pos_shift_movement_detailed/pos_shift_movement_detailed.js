// Copyright (c) 2025, Youssef Restom and contributors
// For license information, please see license.txt
frappe.query_reports["POS Shift Movement Detailed"] = {
  filters: [
    {
      fieldname: "from_date",
      label: __("From Date"),
      fieldtype: "Date",
      default: frappe.datetime.add_days(frappe.datetime.get_today(), -7),
      reqd: 1
    },
    {
      fieldname: "to_date",
      label: __("To Date"),
      fieldtype: "Date",
      default: frappe.datetime.get_today(),
      reqd: 1
    },
    { fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
    { fieldname: "pos_profile", label: __("POS Profile"), fieldtype: "Link", options: "POS Profile" },
    { fieldname: "cashier", label: __("Cashier"), fieldtype: "Link", options: "User" },
    { fieldname: "shift", label: __("Shift"), fieldtype: "Link", options: "POS Closing Shift" }
  ]
};
