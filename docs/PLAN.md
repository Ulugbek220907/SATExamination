# SAT sayti: reja

**Hozirgi bosqich: 2.** To'liq testning birinchi 49 ta savoli yozildi, sayt milliy naqshli dizaynga o'tdi va Supabase'ga ulandi (26.12.2026). Egasi ko'rib chiqadi. Har bosqich tugaganda shu qator va belgilar yangilanadi.

**Maqsad:** O'zbekistondagi o'quvchi haqiqiy imtihondagidek SAT testini ishlaydi, taxminiy ballini ko'radi va qaysi mavzuda ball yo'qotayotganini biladi. Asosiy mo'ljal 1200+ ball: shu balldan davlat granti uchun imkoniyat ochiladi (rasmiy matn topildi: [578-son qaror, 1-ilova, 42-band](https://lex.uz/uz/docs/-7726569). 1200 ball tanlovda qatnashish huquqini beradi, joyni kafolatlamaydi).

**Birinchi versiya:** bitta to'liq bepul test. To'lov, reklama va ko'p testlar keyin.

## 0. Kelishib olamiz
Tekshirildi (24.12.2026): grantning rasmiy matni, College Board'ning nom qoidalari, imtihon talablari, 2027 bahor sanalari. Repository'ni yopish egasida qoldi.

- [ ] Repository'ni yopiq (private) qilish: hozir ochiq, savollar va to'g'ri javoblarni hamma ko'ra oladi. GitHub'da Settings → General → Change visibility
- [x] Vaqtinchalik nom: **SATuration**. Yakuniy nom va domen sayt ochilishidan oldin hal qilinadi
- [x] Dizayni TestDay'ga o'xshash, nomi alohida
- [x] Sayt tili: hammasi inglizcha, izohlar ham
- [x] Claude o'z PR'larini testlardan keyin o'zi qo'shadi

## 1. Namuna: 10 ta savol
- [x] College Board'ning ochiq talablarini o'qib, mavzular va ulushlar ro'yxatini tuzish: [SPEC.md](SPEC.md)
- [x] Savol formati va uni tekshiradigan skript
- [x] 5 ta Reading and Writing, 5 ta Math savoli: o'zimiz yozgan, javobi isbotlangan, izohi bor
- [x] Shu 10 savol ishlaydigan imtihon ekrani, telefon va kompyuterda

**Egasi tekshiradi:** savollar haqiqiy SAT'ga o'xshaydimi? Yoqmasa, shu yerda tuzatamiz, 98 ta savol yozib bo'lgandan keyin emas.

## 2. To'liq test
- [x] Birinchi modullar: 49 savol (27 Reading and Writing, 22 Math), javoblari ikki marta tekshirilgan. Egasi ko'rib chiqadi
- [x] Test 2 ning birinchi modullari: yana 49 yangi savol (1.01.2027), fayl egasiga berildi, admin sahifadan yuklaydi
- [ ] Ikkinchi modullar: osonrog'i va qiyinrog'i, 98 savol
- [ ] Har bo'limga 3 ta modul: birinchisi, osonroq ikkinchisi, qiyinroq ikkinchisi. Jami 147 savol (81 Reading and Writing, 66 Math); o'quvchi ulardan 98 tasini ishlaydi
- [ ] Ikkinchi modulni server tanlaydi
- [ ] Taymer, savollar xaritasi, belgilash, variantni o'chirish, kalkulyator, formulalar varag'i
- [ ] Har bir javobni ikkinchi marta mustaqil tekshirish

## 3. Natija
- [ ] Taxminiy ball oralig'i va "bu taxmin" degan yozuv
- [ ] Mavzular bo'yicha tahlil, har savolga izoh
- [ ] 1200 gacha nima yetishmayotgani

## 4. Saytga chiqarish
- [x] Sahifalar: bosh sahifa, Tests, natijalar (About va Progress 30.12.2026 da egasining xohishi bilan olib tashlandi); TestDay tuzilishidagi bosh sahifa, naqshlar, pastda karvon va katta nom
- [x] Server Supabase bilan ishlaydi: savollar ham, natijalar ham o'sha yerda. Mahalliy Postgres'da sinalgan
- [x] Egasi Supabase'da tayyor SQL faylni ishga tushirdi, Render'ga kalitlarni kiritdi (26.12.2026, jonli saytda tekshirildi)
- [x] Bosh sahifaning chap tomonida egasi Google Flow'da tayyorlagan anor shoxi
- [x] Shoxning yengil harakatlanadigan videosi (egasi Google Flow'da tayyorlagan)
- [ ] Alohida hosting va baza (narxi oldindan aytiladi)
- [x] Google (Gmail) bilan kirish: kod tayyor va sinalgan. Yoqilgach har bir test uchun kirish kerak, natijalar hisobda saqlanadi
- [x] Kirish yoqildi (1.01.2027): `GOOGLE_CLIENT_ID` Render'da. Haqiqiy hisob bilan birinchi kirishni egasi sinaydi
- [x] Kirmaganlar uchun alohida bosh sahifa (1.01.2027): sarlavha, bitta asosiy tugma, ikki bo'lim va hisobsiz sinab ko'riladigan bitta savol
- [x] Testni admin panelning o'zida yozish (1.01.2027): forma, jonli ko'rinish, qoralama. Grafik va chizmalar rasm emas, kod: formula, diagramma, shakl yoki SVG
- [ ] `saturation.uz` domenini ulash (egasi 1.01.2027 da sotib oldi, keyinroq ulanadi). Undan oldin: nomda "SAT" borligi uchun College Board ruxsati yoki boshqa nom
- [x] Admin sahifa: egasi testni JSON fayl qilib yuklaydi, sayt tekshirib Supabase'ga saqlaydi (31.12.2026). Yoqish uchun Render'ga `ADMIN_EMAILS` qo'yiladi
- [ ] Keyinroq, kerak bo'lsa: email kodi bilan kirish (xat yuborish xizmati kerak)
- [ ] Privacy, Terms va College Board bilan bog'liq emasligimiz haqida yozuv
- [ ] Qancha odam boshladi va oxirigacha ishladi: shuni o'lchash

## 5. Odamlar ishlashini ko'ramiz
- [ ] TestDay kanallarida e'lon (egasi tasdiqlagandan keyin)
- [ ] Testni boshlaganlarning qanchasi tugatdi, nima deb yozishdi

**Qaror:** odamlar ishlasa va yana test so'rasa, davom etamiz. Aks holda sababini topmasdan yangi test yozmaymiz.

## 6. Keyin
- [ ] Yangi testlar va mavzu bo'yicha mashqlar
- [ ] To'lov (TestDay'dagi Click va karta tizimi asosida)
- [ ] Reels va Telegram

## Imtihon sanalari (2027 bahor)
6-mart, 1-may, 5-iyun. Ro'yxatdan o'tish muddatlari: 19-fevral, 16-aprel, 21-may. 24.12.2026 da tekshirildi, to'g'ri. E'lon qilishdan oldin [College Board sahifasida](https://satsuite.collegeboard.org/sat/dates-deadlines) qayta tekshiriladi.
