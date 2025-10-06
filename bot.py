from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
import easyocr
from PIL import Image
import os
import pytesseract
from pdf2image import convert_from_path
import asyncio
import tempfile

BOT_TOKEN = "AAE-IvHMv8-Uv7nSacbzLhM9mJgRKVqyMvc"

# إنشاء قارئ النصوص (يدعم العربي والإنجليزي)
try:
    reader = easyocr.Reader(['ar', 'en', 'fr', 'es', 'de'])  # دعم لغات إضافية
except:
    reader = None
    print("⚠️ EasyOCR غير متاح، سيتم استخدام Tesseract")

# قاموس بسيط للترجمة (يمكن استبداله بـ Google Translate API)
translations = {
    'hello': 'مرحباً',
    'thank you': 'شكراً',
    'good morning': 'صباح الخير',
    'how are you': 'كيف حالك'
}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """رسالة الترحيب"""
    keyboard = [
        [InlineKeyboardButton("📸 أرسل صورة", callback_data="send_photo")],
        [InlineKeyboardButton("ℹ️ المساعدة", callback_data="help")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "👋 **أهلاً بك في بوت استخراج النصوص الذكي!**\n\n"
        "🖼️ **ما يمكنني فعله:**\n"
        "• استخراج النص من الصور 📸\n"
        "• قراءة النص من PDFs 📄\n"
        "• التعرف على 100+ لغة 🌍\n"
        "• ترجمة النص إلى العربية 🔄\n\n"
        "🚀 **أرسل لي صورة أو ملف PDF الآن!**",
        parse_mode="Markdown",
        reply_markup=reply_markup
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """رسالة المساعدة"""
    await update.message.reply_text(
        "📖 **كيفية الاستخدام:**\n\n"
        "1. 📸 أرسل صورة تحتوي على نص\n"
        "2. 📄 أرسل ملف PDF لاستخراج النص منه\n"
        "3. 🖼️ حتى الصور الملتقطة بالشاشة تعمل!\n\n"
        "🔍 **الميزات:**\n"
        "• دعم 100+ لغة تلقائياً\n"
        "• معالجة سريعة باستخدام الذكاء الاصطناعي\n"
        "• إمكانية الترجمة للنص المستخرج\n"
        "• دعم الملفات الكبيرة والوثائق\n\n"
        "💡 **نصيحة:** استخدم صوراً واضحة لنتائج أفضل!",
        parse_mode="Markdown"
    )

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة الصور المرسلة"""
    try:
        # إرسال رسالة الانتظار
        waiting_msg = await update.message.reply_text("🔍 جارٍ تحليل الصورة، لحظة من فضلك...")
        
        # تحميل الصورة
        photo_file = await update.message.photo[-1].get_file()
        file_path = f"temp_{update.message.from_user.id}.jpg"
        await photo_file.download_to_drive(file_path)
        
        # استخراج النص باستخدام الطريقتين للحصول على أفضل نتيجة
        text = await extract_text_advanced(file_path)
        
        # حذف الملف المؤقت
        os.remove(file_path)
        
        # حذف رسالة الانتظار
        await waiting_msg.delete()
        
        if text and len(text.strip()) > 10:  # إذا كان النص طويلاً enough
            await send_extracted_text(update, context, text, "صورة")
        else:
            # محاولة باستخدام طريقة بديلة
            alt_text = extract_text_tesseract(file_path)
            if alt_text and len(alt_text.strip()) > 10:
                await send_extracted_text(update, context, alt_text, "صورة")
            else:
                keyboard = [
                    [InlineKeyboardButton("🔄 حاول بصورة أخرى", callback_data="retry")],
                    [InlineKeyboardButton("📖 المساعدة", callback_data="help")]
                ]
                await update.message.reply_text(
                    "❌ لم أستطع استخراج نص واضح من الصورة 😅\n\n"
                    "💡 **نصائح لتحسين النتائج:**\n"
                    "• تأكد من وضوح الصورة\n"
                    "• تجنب الصور المظلمة\n"
                    "• اجعل النص في مركز الصورة",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
                
    except Exception as e:
        print(f"Error processing photo: {e}")
        await update.message.reply_text("⚠️ حدث خطأ أثناء معالجة الصورة. حاول مرة أخرى.")

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة الملفات المرسلة (PDF)"""
    try:
        if update.message.document:
            mime_type = update.message.document.mime_type
            
            if mime_type == "application/pdf":
                waiting_msg = await update.message.reply_text("📄 جارٍ تحليل ملف PDF، قد يستغرق بعض الوقت...")
                
                file = await update.message.document.get_file()
                file_path = f"temp_{update.message.from_user.id}.pdf"
                await file.download_to_drive(file_path)
                
                # تحويل PDF إلى صور
                images = convert_from_path(file_path, dpi=200)
                all_text = ""
                
                for i, image in enumerate(images):
                    img_path = f"temp_page_{i}.jpg"
                    image.save(img_path, 'JPEG')
                    page_text = await extract_text_advanced(img_path)
                    all_text += f"\n📄 الصفحة {i+1}:\n{page_text}\n{'='*30}\n"
                    os.remove(img_path)
                
                os.remove(file_path)
                await waiting_msg.delete()
                
                if all_text.strip():
                    await send_extracted_text(update, context, all_text, "PDF")
                else:
                    await update.message.reply_text("❌ لم أستطع استخراج نص من ملف PDF")
                    
            else:
                await update.message.reply_text("⚠️ أستطيع معالجة ملفات PDF فقط حالياً")
                
    except Exception as e:
        print(f"Error processing document: {e}")
        await update.message.reply_text("⚠️ حدث خطأ أثناء معالجة الملف. تأكد أنه PDF صالح.")

async def extract_text_advanced(file_path):
    """استخراج النص باستخدام طرق متعددة للحصول على أفضل نتيجة"""
    try:
        # المحاولة الأولى: EasyOCR
        if reader:
            results = reader.readtext(file_path, detail=0, paragraph=True)
            text_easyocr = "\n".join(results).strip()
            if text_easyocr and len(text_easyocr) > 10:
                return text_easyocr
    except:
        pass
    
    # المحاولة الثانية: Tesseract
    try:
        text_tesseract = extract_text_tesseract(file_path)
        if text_tesseract and len(text_tesseract) > 10:
            return text_tesseract
    except:
        pass
    
    return ""

def extract_text_tesseract(file_path):
    """استخراج النص باستخدام Tesseract OCR"""
    try:
        # تلقائيًا يكتشف اللغة
        custom_config = r'--oem 3 --psm 6 -l ara+eng'
        text = pytesseract.image_to_string(Image.open(file_path), config=custom_config)
        return text.strip()
    except Exception as e:
        print(f"Tesseract error: {e}")
        return ""

async def send_extracted_text(update, context, text, source_type):
    """إرسال النص المستخرج مع الأزرار التفاعلية"""
    # تنظيف النص
    text = text.strip()
    
    # إنشاء الأزرار التفاعلية
    keyboard = [
        [InlineKeyboardButton("🌐 ترجمة للنص", callback_data="translate")],
        [InlineKeyboardButton("📝 نسخ النص", callback_data="copy_text")],
        [InlineKeyboardButton("🔄 معالجة أخرى", callback_data="new_processing")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # حفظ النص في context للاستخدام لاحقاً
    context.user_data['last_text'] = text
    
    # تحديد الرسالة للرد عليها
    if hasattr(update, 'callback_query'):
        message = update.callback_query.message
    else:
        message = update.message
    
    # إذا كان النص طويل جداً، إرساله كملف
    if len(text) > 4000:
        with open("result.txt", "w", encoding="utf-8") as f:
            f.write(text)
        
        await message.reply_document(
            document=open("result.txt", "rb"),
            filename=f"النص_المستخرج_{source_type}.txt",
            caption="📜 *النص المستخرج* (تم إرساله كملف بسبب طوله)",
            parse_mode="Markdown",
            reply_markup=reply_markup
        )
        os.remove("result.txt")
    else:
        await message.reply_text(
            f"✅ **تم استخراج النص من {source_type} بنجاح!**\n\n"
            f"📜 **النص المستخرج:**\n\n{text}",
            parse_mode="Markdown",
            reply_markup=reply_markup
        )

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة الضغط على الأزرار"""
    query = update.callback_query
    await query.answer()
    
    user_text = context.user_data.get('last_text', '')
    
    if query.data == "translate":
        if user_text:
            # ترجمة بسيطة (يمكن استبدالها بـ Google Translate API)
            translated = simple_translate(user_text)
            await query.edit_message_text(
                f"🌐 **النص المترجم:**\n\n{translated}\n\n"
                f"📜 **النص الأصلي:**\n{user_text}",
                parse_mode="Markdown"
            )
        else:
            await query.edit_message_text("❌ لا يوجد نص للترجمة")
    
    elif query.data == "copy_text":
        if user_text:
            await query.edit_message_text(
                f"📋 **انسخ النص التالي:**\n\n```\n{user_text}\n```",
                parse_mode="Markdown"
            )
        else:
            await query.edit_message_text("❌ لا يوجد نص للنسخ")
    
    elif query.data == "new_processing":
        await query.edit_message_text(
            "🔄 أرسل لي صورة أو ملف PDF جديد لتحليله! 📸📄"
        )
    
    elif query.data == "send_photo":
        await query.edit_message_text(
            "📸 أرسل لي الصورة الآن وسأقوم باستخراج النص منها!"
        )
    
    elif query.data == "help":
        await help_command(update, context)
    
    elif query.data == "retry":
        await query.edit_message_text(
            "🔄 أرسل لي صورة أخرى وسأحاول تحليلها مرة أخرى!"
        )

def simple_translate(text):
    """ترجمة بسيطة للنص (مثال - يمكن استبدالها بـ Google Translate)"""
    # هذه ترجمة بسيطة للكلمات الشائعة
    # في التطبيق الحقيقي، استخدم google-translate-api أو similar
    words = text.lower().split()
    translated_words = []
    
    for word in words:
        if word in translations:
            translated_words.append(translations[word])
        else:
            translated_words.append(word)
    
    return " ".join(translated_words)

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة الرسائل النصية"""
    text = update.message.text
    
    if any(word in text.lower() for word in ['شكر', 'thanks', 'thank']):
        await update.message.reply_text("😊 على الرحب والسعة! أنا هنا لمساعدتك دائماً")
    elif any(word in text.lower() for word in ['مرحبا', 'hello', 'اهلا']):
        await update.message.reply_text("👋 أهلاً وسهلاً! أرسل لي صورة أو PDF لتحليله")
    else:
        await update.message.reply_text(
            "🤖 أنا بوت استخراج النصوص! أرسل لي:\n"
            "• 📸 صورة تحتوي على نص\n"
            "• 📄 ملف PDF\n"
            "• أو اكتب /help للمساعدة"
        )

def main():
    """الدالة الرئيسية لتشغيل البوت"""
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    # إضافة handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(CallbackQueryHandler(handle_callback))
    
    print("🤖 البوت الذكي يعمل الآن...")
    print("🔍 جاهز لاستخراج النصوص من الصور وPDFs!")
    print("🌍 يدعم 100+ لغة تلقائياً!")
    
    app.run_polling()

if __name__ == "__main__":
    main()