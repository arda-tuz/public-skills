# Yazım kuralları (bölüme dokunan her ajan önce `kb/vision.md` dosyasını, sonra bunu okur)

Kitap: <ders, sınav>. Okuyan: <kim, sınava ne kadar kaldı, neyi biliyor, neyi bilmiyor>; yatay A4 PDF, tablette okunup üstüne yazılır. Amaç: <hedef not>.

## Ses
- Tek sesle, sırayla anlatan bir ders. Okuma sırası: <Giriş, Bölüm 1, 2, ...>. Hiçbir terim ya da simge anlatılmadan kullanılmaz; hesapta adım atlanmaz.
- Kaynak yok: "notlarda", "slaytta", "videoda", "derste", "anahtarda", sayfa atfı, kaynak karşılaştırması yazılmaz. Bilgi doğrudan söylenir. Sınavda neyin beklendiği kalır ve doğrudan söylenir ("Yorum cümlesi puanın parçasıdır").
- Her bilginin tek evi var. Bilinçli tekrar yalnız `dene` kutularında ve sondaki formül / tuzak sayfalarında.
- Bir iş için tek yol: en kolay ve sınavda en güvenli olan. İkinci yol yalnız zaman kazandırıyorsa "kısa yol" diye ana yoldan sonra.
- Sigorta cümlesi ("belki", "şu da çıkabilir") ve kitabın nasıl hazırlandığına dair cümle yok.
- Özetleme yok: örnek, çözüm adımı, şekil kısılmaz. Çıkan şey yalnız gereksiz olandır.

## Dil
- Türkçe; terimler hocanın terimleridir: <liste>. İngilizcesi ilk geçtiği yerde `\en{...}`.
- Uzun tire yok. Sade, tam cümleli, büyük resimden ayrıntıya; her cümle bilgi taşır.
- Ondalık ayracı virgül: `1{,}96`. Binlik ayracı ince boşluk: `34\,429{,}6`.
- Sınav kağıdında beklenen gösterim ve cümle kalıpları: <liste>.

## Sayılar
- Her sayı ham veriden betikle hesaplanır: `tools/verify_<bölüm>.py` her örnek ve soru için hesabı yapar, sayfada basılan değerle karşılaştırır, sonda "hepsi tutarlı" ya da hata listesi yazar ve hata varsa sıfırdan farklı kodla çıkar.
- Ara değerlerde en az 4 anlamlı basamak; sonuç <2> ondalık. Basılan ara değerlerle yapılan hesap basılan sonucu vermelidir: okur hesap makinesiyle aynı sayıyı bulur.
- Bir düzeltme turunda, brifte adıyla sayılanlar dışında hiçbir sayı değişmez.

## Dosyalar ve derleme
- `01-ornek-bolum.tex` yalnız sayfa kalıbını gösterir: ilk gerçek bölüm yazılınca silinir (`main.tex` içindeki `\input` satırı ve `00-giris.tex` içindeki içindekiler satırıyla birlikte), metni ve sayıları uyarlanmaz. Ders adı ve sınav adı `preamble.tex` dosyasının ilk bloğuna yazılır.
- Yalnız sana verilen bölüm dosyasını yaz. `preamble.tex`, `main.tex`, başka bölümler ve `kb/` kayıtları sana ait değil; yeni bir makro gerekiyorsa kendi dosyanın başında `\providecommand` ile tanımla ve raporunda söyle.
- Kendi bölümünü derle: `./build-part.sh 03-konu.tex` (kendi klasörüne yazar). `./build.sh` kitabın tamamını derler; onu koordinatör çalıştırır.
- Derlemeden sonra sayfaları görüntüye çevir ve gözle bak (`python3 tools/buddy.py pages <pdf> <geçici klasör>`; görüntüler proje klasörüne yazılmaz): taşan formül ya da tablo (overfull 0 olmalı), üst üste binen yazı, sayfa sonunda yalnız kalmış başlık, neredeyse boş sayfa (çözümü arka sayfada olan bir sorunun sayfası sayılmaz: altı bilerek boş kalır), bozuk karakter, sorudan sonraki sayfanın başında başlamayan çözüm.
- Başlıkta matematik varsa yer imi için `\texorpdfstring{$\alpha$}{alfa}`.

## Kutular ve sayfa kalıbı (`preamble.tex`)
- Bölüm başı `\bolum{etiket}{Bölüm 3}{Başlık}{öncelik 1-3}{sınavdaki payı}{tek cümle öz}`; sınav konusu olmayan bölüm (deneme sınavı, son bakış) `\bolumsade{etiket}{üst satır}{Başlık}{tek cümle öz}`; alt başlık `\konu{etiket}{3.1 Başlık}`, `\altbaslik`, `\minibaslik`.
- Kutular: `buyukresim`, `tanim{ad}`, `formulk{ad}`, `recete{ad}`, `sinav` (sınavda nasıl gelir), `beklenen` (kağıtta ne beklenir, puan neye verilir), `kagit` (kağıda böyle yazılır), `tuzak`, `ezberk`, `sezgi`, `dene` (okurun kendi çözeceği soru) ve hemen ardından `denecevap` (yalnız sonuç), `mini{başlık}`. Yan yana eşit boylu kutular: `yanyana`, `yanyanauc` (kutular arasında boş satır olmaz).
- İki sütunlu sayfa: `\ikisutun{sol sütun}{sağ sütun}`. Neyin hangi sütunda duracağını sen belirlersin ve öyle kalır; bir sütun en çok bir sayfa boyudur. `multicols` yalnız akan düz metin ve `ornekc` kutusunun içindeki adımlar içindir (kutu bölünmediği için orada güvenlidir); sayfa düzeyinde kutuları kendi dengesine göre taşır ve `\columnbreak` ile düzeltmeye çalışmak her derlemede başka bir yeri bozar.
- **Çözüm arka sayfada.** Çözümü olan her iş (örnek, `dene`, çıkmış soru) önce yalnız soruyu gösterir; çözümü arka sayfanın başında başlar. Okur önce kendisi dener, gözü cevaba kaymaz. Bunun için artan sayfa sayısı sorun değildir. Yerinde kalan tek şey, okura iş vermeyen ve bir kuralın nasıl okunduğunu birkaç satırda gösteren küçük gösterimdir (`ornekg` ya da `mini`).
- Örnek iki kutudur. `ornekq{başlık}` soruyu ve çözmek için gereken bütün veriyi taşır; sonuna arka sayfaya giden bağlantıyı ve sayfa sonunu kendisi koyar. Hemen ardından gelen `ornekc{aynı başlık}` çözümü iki sütunda `\oadim{1}{...}` adımlarıyla verir. Soru kutusu tek başına çözülebilmelidir: çözümün ham veriden kurduğu tablo, ham haliyle soruya da konur. Soru metni bir tablodan ya da `minipage`ten önce `\par` ile biter, yoksa tablo cümlenin son satırına yapışır. `ornekq` ve `dene` sayfayı kapattığı için `\ikisutun`, `yanyana` ya da dış `multicols` içine konmaz.
- Çıkmış soru: `\soru{id}{kısa başlık}{hangi sınav}{puan}{metin}`, ardından `\calismaalani`; çözüm yeni sayfada `cozum{id}{kısa başlık}`, içinde `\adim`, `\sik`, `\dikkat`, `\puanla`. `\calismaalani` yalnız çıkmış soru sayfalarında kullanılır. Kitap soruları kendisi numaralar ("SORU 7"); sınavdaki numara "hangi sınav" alanına `2025 Vize · S1` diye yazılır, "Soru 1" diye değil, yoksa iki numara karışır.
- Etiketler: `\kagitta`, `\ezber`, `\turet`, `\cikti{5 sınavın 4'ü}`; vurgu `\terim`, `\vurgu`; sonuç `\sonuc{matematik}`, `\sonucT{kısa metin}`, satıra sığmayan sonuç cümlesi `\sonucP{cümle}`.
- Her konu aynı sırayı izler: büyük resim (bir şekille), tek reçete, tam çözümlü örnek (`ornekq`, arka sayfada `ornekc`), `dene` (arka sayfada `denecevap`), sonra çıkmış sorular. Karşılaştırma tablo, süreç numaralı adım, ilişki şekil olarak verilir.
