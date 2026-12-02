"""Default texts for the contact pop-up and the privacy policy (EN/UZ/RU).
Everything is editable in the panel."""

from django.db import migrations

POLICY_EN = """Triple Power Team ("we") provides ELD, dispatch and related services to trucking companies and owner-operators. This policy explains what information this website collects and how we use it.

What we collect:

When you send a form: your name, phone number, email address and message.
When you browse the site: the pages you open, how long they stay on screen, where you came from (for example Google), your device type, browser, screen size, time zone, IP address and the country it belongs to.
Two small cookies (tpt_vid and tpt_sid) that tell repeat visits apart. They contain a random code, not your name.

Why we use it:

To answer your request and provide our services.
To understand which pages are useful and improve the website.
To protect the website from spam and abuse.

How long we keep it:

Visit statistics are deleted automatically after 180 days. Form messages are kept while we work with you and deleted on request.

Who we share it with:

We do not sell your information. It is stored with our hosting providers (Render for the website, Cloudinary for images), who process it only on our behalf.

Your choices:

You can ask us to show, correct or delete the information we hold about you, and you can block cookies in your browser settings. Write to us at the email address shown on the Contact page.

Changes:

We may update this policy. The current version is always on this page."""

POLICY_UZ = """Triple Power Team ("biz") trucking kompaniyalar va owner-operatorlarga ELD, dispatch va boshqa xizmatlarni ko'rsatadi. Ushbu siyosat sayt qanday ma'lumotlarni to'plashi va ulardan qanday foydalanishimizni tushuntiradi.

Qanday ma'lumot to'playmiz:

Forma yuborganingizda: ismingiz, telefon raqamingiz, email manzilingiz va xabaringiz.
Saytni ko'rganingizda: ochgan sahifalaringiz, ular ekranda qancha turgani, qayerdan kelganingiz (masalan Google), qurilma turi, brauzer, ekran o'lchami, vaqt zonasi, IP manzil va u tegishli mamlakat.
Takroriy tashriflarni ajratish uchun ikkita kichik cookie (tpt_vid va tpt_sid). Ularda ismingiz emas, tasodifiy kod saqlanadi.

Nima uchun foydalanamiz:

So'rovingizga javob berish va xizmat ko'rsatish uchun.
Qaysi sahifalar foydali ekanini tushunib, saytni yaxshilash uchun.
Saytni spam va suiiste'moldan himoya qilish uchun.

Qancha saqlaymiz:

Tashrif statistikasi 180 kundan keyin avtomatik o'chiriladi. Formadagi xabarlar siz bilan ishlash davomida saqlanadi va so'rovingiz bo'yicha o'chiriladi.

Kim bilan bo'lishamiz:

Ma'lumotlaringizni sotmaymiz. Ular hosting xizmatlarimizda saqlanadi (sayt uchun Render, rasmlar uchun Cloudinary), ular faqat bizning nomimizdan ishlaydi.

Sizning huquqlaringiz:

Biz saqlayotgan ma'lumotlarni ko'rsatish, tuzatish yoki o'chirishni so'rashingiz mumkin. Cookie'larni brauzer sozlamalarida bloklashingiz mumkin. Aloqa sahifasidagi email manziliga yozing.

O'zgarishlar:

Bu siyosat yangilanishi mumkin. Amaldagi versiyasi doim shu sahifada."""

POLICY_RU = """Triple Power Team («мы») оказывает траковым компаниям и owner-operators услуги ELD, диспетчеризации и другие. Эта политика объясняет, какие данные собирает сайт и как мы их используем.

Какие данные мы собираем:

Когда вы отправляете форму: имя, номер телефона, email и сообщение.
Когда вы просматриваете сайт: открытые страницы, сколько времени они были на экране, откуда вы пришли (например, из Google), тип устройства, браузер, размер экрана, часовой пояс, IP-адрес и страну, к которой он относится.
Два небольших cookie (tpt_vid и tpt_sid), чтобы различать повторные визиты. В них хранится случайный код, а не ваше имя.

Зачем мы их используем:

Чтобы ответить на ваш запрос и оказать услуги.
Чтобы понять, какие страницы полезны, и улучшать сайт.
Чтобы защищать сайт от спама и злоупотреблений.

Как долго храним:

Статистика посещений автоматически удаляется через 180 дней. Сообщения из форм хранятся, пока мы работаем с вами, и удаляются по запросу.

С кем делимся:

Мы не продаём ваши данные. Они хранятся у наших хостинг-провайдеров (Render — сайт, Cloudinary — изображения), которые обрабатывают их только от нашего имени.

Ваши права:

Вы можете попросить показать, исправить или удалить ваши данные, а также заблокировать cookie в настройках браузера. Напишите нам на email со страницы контактов.

Изменения:

Мы можем обновлять эту политику. Актуальная версия всегда на этой странице."""

TEXTS = [
    ("popup.name", "Pop-up: name field", "Full name", "Ism-familiya", "Имя и фамилия"),
    ("popup.name_placeholder", "Pop-up: name example", "e.g. John Smith", "masalan, Aziz Karimov", "например, Иван Петров"),
    ("popup.phone", "Pop-up: phone field", "Phone number", "Telefon raqam", "Номер телефона"),
    ("popup.email", "Pop-up: email field", "Email", "Email", "Email"),
    ("popup.consent", "Pop-up: consent sentence; {link} is where the privacy link goes", "I have read and accept the {link}", "Men {link} bilan tanishdim va roziman", "Я прочитал(а) и принимаю {link}"),
    ("popup.consent_link", "Pop-up: privacy link text", "Privacy Policy", "Maxfiylik siyosati", "политику конфиденциальности"),
    ("popup.close", "Pop-up: close button (screen readers)", "Close", "Yopish", "Закрыть"),
    ("popup.error", "Pop-up: something went wrong", "Please check the highlighted fields.", "Belgilangan maydonlarni tekshiring.", "Проверьте отмеченные поля."),
    ("popup.network_error", "Pop-up: could not send", "Could not send. Please try again.", "Yuborib bo'lmadi. Qayta urinib ko'ring.", "Не удалось отправить. Попробуйте ещё раз."),
    ("form.phone_invalid", "Form: wrong phone number", "Enter a valid phone number.", "To'g'ri telefon raqam kiriting.", "Введите правильный номер телефона."),
    ("form.consent_required", "Form: privacy box not ticked", "Please accept the Privacy Policy.", "Maxfiylik siyosatiga rozilik bering.", "Примите политику конфиденциальности."),
    ("footer.privacy", "Footer link to the privacy policy", "Privacy Policy", "Maxfiylik siyosati", "Конфиденциальность"),
]


def seed(apps, schema_editor):
    ContactPopup = apps.get_model("core", "ContactPopup")
    PrivacyPolicy = apps.get_model("core", "PrivacyPolicy")
    SiteText = apps.get_model("common", "SiteText")
    if not ContactPopup.objects.exists():
        ContactPopup.objects.create(
            lead_en="Tell us a bit about your trucks and we'll get back to you within one business day.",
            lead_uz="Truckingiz haqida qisqacha yozing — bir ish kuni ichida siz bilan bog'lanamiz.",
            lead_ru="Расскажите немного о своих траках — мы свяжемся с вами в течение рабочего дня.",
            success_en="Thank you! We received your request and will contact you soon.",
            success_uz="Rahmat! So'rovingiz qabul qilindi, tez orada siz bilan bog'lanamiz.",
            success_ru="Спасибо! Мы получили ваш запрос и скоро свяжемся с вами.",
        )
    if not PrivacyPolicy.objects.exists():
        PrivacyPolicy.objects.create(body_en=POLICY_EN, body_uz=POLICY_UZ, body_ru=POLICY_RU)
    for key, description, en, uz, ru in TEXTS:
        SiteText.objects.get_or_create(
            key=key, defaults={"description": description, "value_en": en, "value_uz": uz, "value_ru": ru}
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0008_contact_popup_privacy"),
        ("common", "0008_sitetext_key_allow_dots"),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
