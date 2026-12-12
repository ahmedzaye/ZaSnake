# ZaSnake — اختبار شراء واحد بحساب Play Games موثّق (Staging فقط)

**الحالة:** كود Allowlist فقط؛ غير منشور، وغير مفعّل. لا تنشر Production ولا تغيّر مفاتيح الشراء الأربعة.

## الهوية والعزل

- **Google Play License Tester email لا يُستخدم كهوية Backend.** يجب الحصول على `playerId` الفعلي من جلسة Play Games الموثقة بواسطة Backend `POST /session` (مصدر موثوق؛ ليس مُدخل مستخدم). استخدم `SHA256(UTF-8 playerId)` في `TESTER_PGS_PLAYER_SHA256`. لا تطبع `playerId` أو Session Token أو Purchase Token في Logs أو محادثات.
- ربط حساب Play Store (الظاهر في License Testing) بـ Play Games Player ID **غير مثبت تلقائيًا**. تحقق من الحسابين على الهاتف قبل أي شراء؛ أي عملية دفع لا بد أن تعرض `Test instrument, always approves`، وإلا ألغها.
- السماح مؤقتًا لمعرف PGS واحد فقط، عبر المسارات `GET /checkout-ready`, `GET /grants`, `POST /claim`, `GET /paid-wallet`, `POST /paid-wallet/items`. الجلسات تُوثّق خادميًا، و`/checkout-ready` يشترط `legacy_registered` لهذا اللاعب. لا تمنح عملات بمُدخلات من الهاتف؛ `/claim` يراجع Google Play ويتحقق من `obfuscatedExternalAccountId` ثم يستهلك الشراء ويُثبت الرصيد ذريًا.
- استثناء المختبر يعمل **فقط إذا ظلت** `CHECKOUT_VERIFIED_ENABLED`, `ATOMIC_BILLING_ENABLED`, `PAID_SPENDING_ENABLED`, `LEGACY_OWNERSHIP_RECONCILED` **جميعها false**. لا تعلن اكتمال Legacy Migration أو تفتح الميزات عالميًا.

## الإعدادات المطلوبة مستقبلًا (لا تُنفّذ دون موافقة نشر مستقلة)

- `TESTER_CHECKOUT_ENABLED=true` (افتراضيًا false؛ Kill Switch سريع).
- `TESTER_PGS_PLAYER_SHA256=<64 lowercase hex>` (ليس بريد Gmail، ولا قيمة عشوائية).
- `TESTER_CHECKOUT_START_UTC=<10-digit Unix seconds>`.
- `TESTER_CHECKOUT_END_UTC=<10-digit Unix seconds>`.
- `END-START` حدّه الأقصى 4 ساعات؛ خارج النافذة أو مع نقص أي إعداد، يُغلق الاستثناء.
- قبل أي Deployment: تحقق من صلاحيات Play Developer API وApp Check وIAM وLegacy per-player state، اختبارات Backend، مصدر Image والحركة المرورية وخطة Rollback؛ ثم خُذ موافقة منفصلة.

## تنفيذ E2E بعد موافقة النشر والفحص

1. تثبيت v5 من Google Play Internal Testing فقط، ومراجعة Local Test Instrument (لا بطاقة حقيقية). سجل UTC وقت الشراء.
2. اشتر `zasnake_coins_1000` **مرة واحدة**. تحقق أن `/claim` وثّق وConsume تم عند Google، وأن رصيد `paid_wallets_v1` زاد 1000 (لا تكتفِ برصيد العملات المحلية)، وسجّل UTC والقيمة قبل/بعد.
3. Full Refund **AND Revoke** من Play Console. لا تكرر عملية الدفع أو Refund بلا حاجة، وسجّل UTC.
4. بعد تشغيل `zasnake-refunds-staging` المجدول (أو تنفيذ مراجعة مصرح بها منفصلًا) افحص من `jsonPayload` حقولًا إجمالية فقط: `mode`, `windowHours`, `verified_full_refunds`, `matched_purchases`, `applied`, `dry_run`. تحقق من تحوّل رصيد Paid Wallet وحالة `purchases` عبر إجراءات قراءة محددة وآمنة، لا تطبع Purchase Tokens أو Player IDs.
5. افحص RTDN منفصلًا لاحقًا؛ اشتراكات Pub/Sub الحالية ليست Push، والكود الجاري مراجعته يرد 503 على أحداث حقيقية. غياب RTDN لا يساوي فشل وظيفة Voided Purchases API الدورية.
6. أوقف الاستثناء قبل نهاية التجربة (وهو يُغلق تلقائيًا عند نهاية نافذة الأربع ساعات)، ثم تحقق أن المستخدمين الآخرين لم يحصلوا على Checkout. لا تنشر Production.

**حدود:** تطبيق v5 يستقبل Boolean `checkoutReady` ولا يدعم تحديد منتج واحد من السيرفر. المختبر هيشوف الثلاث باقات في واجهة Google Play Billing، واختبارنا الإجرائي مقتصر على 1000 Coins. الـ Backend يظل يسمح بعمل Claim لأي منتج رسمي اشتراه نفس المختبر كي لا يترك عملية شراء مدفوعة بلا رصيد. تغيير قائمة الأزرار يحتاج إصدار Android جديد.
