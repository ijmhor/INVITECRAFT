from flask import Flask, render_template, request, redirect, url_for
import gspread
import pandas as pd
import urllib.parse
import os  # <<<<<<<<<< تمت إضافة استيراد مكتبة OS

# ----------------- الإعدادات السحابية والملفات -----------------
# اسم ملف المفتاح الذي تم تنزيله من Google Cloud
CREDENTIALS_FILE = 'credentials.json'
# عنوان جدول البيانات (مطابق لـ 'INVITECRAFT' لديك)
SHEET_TITLE = 'INVITECRAFT' 
# ---------------------------------------------------

app = Flask(__name__, static_folder='static') # تم إضافة static_folder لتحديد مسار الصور بشكل صريح

def get_sheet_data():
    """يتصل بالجدول ويقرأ جميع البيانات."""
    try:
        gc = gspread.service_account(filename=CREDENTIALS_FILE)
        worksheet = gc.open(SHEET_TITLE).sheet1
        records = worksheet.get_all_records()
        df = pd.DataFrame(records)
        return df, worksheet
    except Exception as e:
        # لن يتوقف الخادم بالكامل، لكن سيعرض رسالة خطأ
        print(f"❌ خطأ في قراءة بيانات الجدول: {e}")
        return pd.DataFrame(), None

# ----------------- المسار الأول: صفحة الإرسال (Send Links) -----------------
@app.route('/')
def send_links_page():
    """عرض قائمة بالروابط الجاهزة للإرسال عبر واتساب."""
    df, _ = get_sheet_data()
    
    if df.empty or 'الباركود_الفريد' not in df.columns or 'رقم_واتساب' not in df.columns:
        return "خطأ: تأكد من أن الجدول يحتوي على بيانات والأعمدة 'الباركود_الفريد' و 'رقم_واتساب'.", 500

    links = []
    
    # عند النشر على Render، سيتم استبدال هذا الرابط بالرابط العام الذي يوفره Render
    # يجب تحديث هذا يدوياً بعد الحصول على رابط Render
    SERVER_URL = "# يجب تحديث هذا يدوياً بعد الحصول على رابط Render
SERVER_URL = "https://invitecraft-app.onrender.com"" 
    
    for index, row in df.iterrows():
        unique_id = row['الباركود_الفريد']
        phone_number = str(row['رقم_واتساب'])
        guest_name = row.get('الاسم_الكامل', 'ضيفنا الكريم')
        
        if not unique_id or not phone_number:
            continue

        invite_link = f"{SERVER_URL}/invite/{unique_id}"
        
        # رسالة واتساب المخصصة
        message = (
            f"مرحباً {guest_name}،\n"
            f"يسرنا دعوتك لحفلنا. يرجى الضغط على الرابط التالي للحصول على بطاقة الدعوة الإلكترونية:\n"
            f"{invite_link}\n"
            f"نتطلع لرؤيتك."
        )
        
        whatsapp_url = f"https://wa.me/{phone_number}?text={urllib.parse.quote(message)}"
        
        links.append({
            'name': guest_name,
            'whatsapp_link': whatsapp_url,
            'phone': phone_number,
        })
        
    return render_template('sender.html', links=links)


# ----------------- المسار الثاني: صفحة عرض الدعوة الفريدة -----------------
@app.route('/invite/<id>')
def show_invite(id):
    """عرض صفحة الدعوة الخاصة بالـ ID الفريد."""
    df, _ = get_sheet_data()
    
    guest_data = df[df['الباركود_الفريد'] == id].iloc[0] if not df[df['الباركود_الفريد'] == id].empty else None

    if guest_data is None:
        return "عفواً، هذه الدعوة غير صالحة.", 404

    # مسار صورة الباركود (داخل مجلد static/barcodes_images)
    # يستخدم url_for('static') للعثور على المسار الصحيح
    qr_image_path = url_for('static', filename=f'barcodes_images/{id}.png')

    return render