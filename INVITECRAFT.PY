import pandas as pd
import qrcode
import os
import time
import gspread
from gspread import utils

# ----------------- الإعدادات السحابية والملفات -----------------
# اسم ملف المفتاح الذي تم تنزيله من Google Cloud. يجب أن يكون في نفس المجلد.
CREDENTIALS_FILE = 'credentials.json' 
# عنوان جدول البيانات على Google Drive. **يجب أن يكون مطابقاً تماماً لـ 'INVITECRAFT'**
SHEET_TITLE = 'INVITECRAFT' 
# اسم مجلد حفظ صور الباركود محلياً
OUTPUT_DIR = 'barcodes_images'
# ---------------------------------------------------

def connect_to_sheet():
    """يتصل بحساب الخدمة وعنوان الجدول."""
    try:
        # المصادقة باستخدام ملف المفتاح
        gc = gspread.service_account(filename=CREDENTIALS_FILE)
        # فتح الجدول واختيار الورقة الأولى (sheet1)
        worksheet = gc.open(SHEET_TITLE).sheet1
        return worksheet
    except Exception as e:
        print(f"❌ خطأ في الاتصال بـ Google Sheets: {e}")
        print("تأكد من: 1. وجود ملف المفتاح. 2. مشاركة الجدول مع بريد حساب الخدمة. 3. صحة عنوان الجدول.")
        return None

def generate_and_update_barcodes():
    worksheet = connect_to_sheet()
    if worksheet is None:
        return

    # قراءة جميع السجلات كقائمة من القواميس
    records = worksheet.get_all_records()
    df = pd.DataFrame(records)
    
    if df.empty:
        print("⚠️ الجدول فارغ! لا يوجد مدعوين لتوليد الباركود لهم.")
        return

    # التأكد من وجود مجلد حفظ الصور
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
        print(f"✅ تم إنشاء مجلد الحفظ: {OUTPUT_DIR}")

    updates = []
    
    for index, row in df.iterrows():
        
        # استخراج رمز الحفل (D) وتحويله للأحرف الكبيرة
        event_code = row.get('رمز_الحفل', '').strip().upper()
        if not event_code:
            # إذا لم يوجد رمز حفل، نتخطى هذا الصف
            print(f"⚠️ تجاهل الصف {index+2}: لم يتم تحديد رمز الحفل. الرجاء ملء عمود 'رمز_الحفل'.")
            continue
        
        # 1. توليد المعرّف الفريد (ID)
        if row.get('الباركود_الفريد') and str(row['الباركود_الفريد']).startswith(event_code):
            # إذا كان الباركود موجوداً وصحيحاً (يبدأ برمز الحفل)، نستخدمه
            unique_id = row['الباركود_الفريد']
            file_path = row['مسار_الباركود_المحلي']
        else:
            # إذا لم يكن موجوداً، نقوم بتوليده بالصيغة: رمز_الحفل-رقم_تسلسلي-ختم_زمني
            unique_id = f"{event_code}-{index+1:04d}-{int(time.time()) % 1000}" 
            
            # 2. توليد وحفظ صورة QR Code
            qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
            qr.add_data(unique_id)
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white")
            file_name = f"{unique_id}.png"
            file_path = os.path.join(OUTPUT_DIR, file_name)
            img.save(file_path)
            
            print(f"تم توليد الباركود لـ {row.get('الاسم_الكامل', 'مدعو غير مسمى')} في حفل {event_code}: {unique_id}")

        # 3. تحديد قيم التحديث (تعيين القيم الافتراضية إذا كانت الخلية فارغة)
        updates.append({
            'الباركود_الفريد': unique_id,
            'حالة_الحضور': row.get('حالة_الحضور') or 'لم يؤكد',
            'مرات_المسح_المستخدمة': row.get('مرات_المسح_المستخدمة') or 0,
            'مسار_الباركود_المحلي': file_path,
        })
    
    # 4. تحديد الأعمدة المراد تحديثها في Google Sheets
    col_names_to_update = ['الباركود_الفريد', 'حالة_الحضور', 'مرات_المسح_المستخدمة', 'مسار_الباركود_المحلي']
    header_row = worksheet.row_values(1)
    
    # الحصول على فهرس أول عمود تحديث
    try:
        start_col_index = min(header_row.index(col) + 1 for col in col_names_to_update if col in header_row)
    except ValueError:
        print("❌ خطأ: تأكد من أن جميع رؤوس الأعمدة التالية موجودة في الصف الأول في Google Sheet وبنفس التسمية:")
        print(col_names_to_update)
        return

    data_to_write = []
    for update in updates:
        # ترتيب البيانات حسب ترتيب الأعمدة المستهدفة
        row_data = [str(update.get(col, '')) for col in col_names_to_update]
        data_to_write.append(row_data)

    if data_to_write:
        # نطاق التحديث يبدأ من الصف الثاني
        range_label = utils.rowcol_to_a1(2, start_col_index) + ':' + utils.rowcol_to_a1(len(data_to_write) + 1, start_col_index + len(col_names_to_update) - 1)
        
        # التحديث بالجملة
        worksheet.update(range_label, data_to_write, value_input_option='USER_ENTERED')
        print("\n🎉 تم تحديث Google Sheet بنجاح بالباركود الفريد وحالات البدء!")
    else:
        print("\n⚠️ لا يوجد بيانات صالحة للتحديث.")


if __name__ == "__main__":
    generate_and_update_barcodes()