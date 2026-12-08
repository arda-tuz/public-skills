# <KOD> <Ders adı> · study-buddy

study-buddy system v4 · kurulum {DATE}. Kullanıcının bu ders için çalışma klasörü; ajan çalışma partneridir. Ayrıntılı prosedürler `study-buddy` skill'inde (varsa yükle).

## Oturum başında
1. `python3 tools/buddy.py scan`: yeni, değişen veya silinen dosya varsa önce "Kaynak değişti".
2. Oku: `kb/course.md` (ders, sınavlar, hedef, kaynak politikası), `kb/preferences.md` (kurallar), `kb/progress.md` (nerede kaldık).
3. Çalışma belgesi yazmadan ya da düzeltmeden önce: `kb/vision.md` (belge ne olmalı, ne olmamalı).
4. Gerekince: `kb/index.md` (her dosya ne), `kb/exam-analysis.md` (soru haritası, hoca stili), `kb/questions.md` (soru bankası), `kb/text/` (sayfa etiketli metin, grep).

## Bu derse özel
- (bu derse özgü olan ve her oturumda bilinmesi gereken: okunamayan ya da elle düzeltilmiş kaynaklar, çıktıların derleme ve doğrulama komutları, hocanın yöntem farkları)

## Kurallar
- Kaynak dosyalar salt okunur; türetilen her şey `kb/` veya çıktı klasörlerine.
- Çalışma belgeleri (kitap, rehber, özet, formül sayfası, kart) `kb/vision.md`ye göre yazılır: tek sesle ve sırayla anlatan, takılmadan okunan bir ders; bilgi derlemesi değil. Belgenin içinde kaynak atfı, sayfa numarası ve kaynak karşılaştırması yoktur; hangi bilginin nereden geldiği `kb/audit/` altında tutulur.
- Sohbette, açıklamalı slaytlarda ve `kb/` dosyalarında yer bilgisi verilir (`<kaynak> s.N`, cümlenin sonunda parantez içinde). Kaynak dışına çıkma seviyesi `kb/course.md`de; dışarıdan gelen her şey etiketli.
- Türkçe, terimin İngilizcesi parantezde; büyük resimden detaya; sade, tam cümleli, detaylı ama şişirmeden; görsel öncelikli (kıyas = tablo, süreç = numaralı adım ya da şekil). Uzun tire yok.
- Kendi kendine yeterli (self-contained) yaz: okumak yeterli olmalı, hiçbir cümle anlamını başka bir kaynağa bırakmaz. Dinamik bir artifact üretilirse tablet için dikey ve yatay PDF'i de üretilir; telefon kontrolü yapılmaz (artifact masaüstünde, PDF tablette açılır).
- Güncel dönem ağır basar; çıkmış ve çıkabilecek yerlere odaklan; kullanıcının bildiğini tekrar etme.
- Soru sorulunca yalnız soru cevaplanır; kullanıcı istemeden denetim, düzeltme ya da yeni sürüm başlatılmaz. Bulunan eksik söylenir, karar kullanıcınındır.
- Çıktılar sürüm numarasıyla yayımlanır (v1, v2, ...); eski sürümler kalır. İş bitince geçici dosya, ara çıktı ve kopya bırakılmaz; yardımcı betikler `tools/` altında durur.

## Kullanıcı bir şey söyleyince: uygula, buraya yaz, tek satırla bildir
| Ne | Nereye |
|---|---|
| Çalışma belgesinin ne olması, ne olmaması gerektiği | kb/vision.md |
| Anlatım, format, iletişim tercihi | kb/preferences.md |
| Sınav tarihi, formatı, kapsamı; hedef not; kaynak ağırlığı; dışına çıkma seviyesi; sınavın öngörülebilirliği | kb/course.md |
| Bir dosyanın ne olduğu, rolü | kb/index.md |
| Hocanın soru stili, odaklan / kaçın | kb/exam-analysis.md |
| Yeni çıkmış soru, örnek soru, cevap anahtarı | kb/questions.md + kb/exam-analysis.md |
| Çalışılan / bilinen konu, zayıf nokta | kb/progress.md |
| Yapı veya yöntem değişikliği | kb/decisions.md |
| "Bütün derslerimde" geçerli tercih | burada uygula + skill varsayılanı yapmayı öner |
Çelişen eski kuralı güncelle (en yeni geçerli). Tahmini kural olarak yazma, önce sor. Uzun bir tarif gelirse cümle cümle değil, arkasındaki niyetle oku.

## Kaynak değişti
`kb/index.md`ye işle (rolü belirsizse sor); yazılmış pdf/pptx/docx ise `python3 tools/buddy.py extract <dosya>`, el yazısı ya da taranmış ise sayfaları görüntüye çevirip gözle oku ve `kb/text/` altına yaz; soru içeriyorsa `kb/questions.md` + `kb/exam-analysis.md`; etkilenen çıktıları index'teki "Türetilen" sütunundan bul, yeniden üretmeyi öner.

## Oturum sonunda
Bir şey üretildiyse ya da öğrenildiyse: `kb/progress.md` güncelle, yeni dosyaları `kb/index.md`ye ekle, `python3 tools/buddy.py scan --update`. Yalnız bir sorunun cevaplandığı oturumda klasör olduğu gibi kalır.
