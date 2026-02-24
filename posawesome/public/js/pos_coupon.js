frappe.ui.form.on('POS Coupon', {
    after_save: function (frm) {
        frappe.confirm(
            `<div style="font-size: 14px; line-height: 1.8;">
                <strong style="color: #007BFF;">Do you want to send this offer via WhatsApp?</strong><br>
                <span style="color: #6C757D;">The offer description will be sent to the customer.</span><br><br>
                <strong style="color: #007BFF;">هل ترغب في إرسال هذا العرض عبر الواتساب؟</strong><br>
                <span style="color: #6C757D;">سيتم إرسال وصف العرض إلى العميل.</span>
            </div>`,
            function () {
                send_pos_offer_on_whatsapp(frm);
            },
            function () {
                frappe.msgprint(__('WhatsApp message was not sent. لم يتم إرسال رسالة الواتساب.'));
            },
            {
                primary: '📲 Send Now | إرسال الآن',
                primary_color: '#25D366',
                secondary: 'Not Now | ليس الآن',
                secondary_color: '#6C757D'
            }
        );
    },

    refresh: function (frm) {
        frm.add_custom_button(__('📲 Send Offer on WhatsApp | إرسال العرض على واتساب'), function () {
            send_pos_offer_on_whatsapp(frm);
        }).css({
            'background-color': '#25D366',
            'color': 'white',
            'font-weight': 'bold',
            'border-radius': '6px',
            'padding': '6px 12px',
            'font-size': '13px'
        });
    }
});

function send_pos_offer_on_whatsapp(frm) {
    // أولاً نجيب رقم واتساب العميل
    frappe.call({
        method: 'frappe.client.get_value',
        args: {
            doctype: 'Customer',
            filters: { name: frm.doc.customer },
            fieldname: 'custom_whatsapp_no'
        },
        callback: function (response) {
            const number = response.message ? response.message.custom_whatsapp_no : null;

            if (!number) {
                frappe.msgprint(__('Customer WhatsApp number is not available. رقم واتساب العميل غير متوفر.'));
                return;
            }

            const valid_number = number.replace(/\D/g, '');
            if (!valid_number || valid_number.length < 10) {
                frappe.msgprint(__('Invalid WhatsApp number. Please include the country code. رقم الواتساب غير صالح. يرجى التأكد من تضمين رمز الدولة.'));
                return;
            }

            // نجيب وصف العرض من Doctype: POS Offer
            frappe.call({
                method: 'frappe.client.get_value',
                args: {
                    doctype: 'POS Offer',
                    filters: { name: frm.doc.pos_offer },
                    fieldname: 'description'
                },
                callback: function (res) {
                    const description = res.message ? res.message.description : null;

                    if (!description) {
                        frappe.msgprint(__('No description found in POS Offer. لا يوجد وصف للعرض.'));
                        return;
                    }

                    const message = `🎁 *POS Offer | عرض نقاط البيع*\n━━━━━━━━━━━━━━━\n${description}\n\n✅ Use this offer at checkout!\n🎉 استخدم العرض عند الدفع!`;

                    const whatsapp_url = `https://web.whatsapp.com/send?phone=${valid_number}&text=${encodeURIComponent(message)}`;
                    window.open(whatsapp_url, '_blank');
                }
            });
        }
    });
}
