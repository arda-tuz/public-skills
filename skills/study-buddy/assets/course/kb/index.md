# Dosya haritası
Klasördeki her dosya: ne olduğu, ne işe yaradığı, nereden türediği. Dosya eklenince, değişince veya silinince güncellenir.
Son kontrol: {DATE} (`python3 tools/buddy.py scan`)

## Kullanıcının kaynakları (salt okunur)
| Dosya | Tür | Dönem | Rol / ağırlık | İçerik | Türetilen |
|---|---|---|---|---|---|

## Sistem dosyaları
| Dosya | Ne işe yarar |
|---|---|
| AGENTS.md | giriş noktası: okuma sırası, kurallar, güncelleme yönlendirmesi |
| CLAUDE.md | AGENTS.md'yi yükler |
| kb/course.md | ders, sınavlar, hedef, kaynak politikası |
| kb/vision.md | çalışma belgesi ne olmalı, ne olmamalı (her belgeden önce okunur) |
| kb/preferences.md | kullanıcının kuralları (en yeni geçerli) |
| kb/progress.md | çalışma durumu, zayıf noktalar, sonraki adım |
| kb/decisions.md | yapı ve yöntem kararları |
| kb/exam-analysis.md | soru haritası, hoca stili, öncelikler |
| kb/questions.md | soru bankası (tek biçim) |
| kb/text/ | kaynakların sayfa etiketli metni |
| kb/audit/ | belgelerin izlenebilirliği: hangi bilgi nereden, hangi soru nerede, neyin neden dışarıda kaldığı |
| tools/buddy.py | tarama, metin çıkarma, soru bankası, sayı ve PDF denetimleri (derse özel ayar: kb/buddy.json) |
| tools/render.py | deneme sınavı ve açıklamalı slayt PDF'leri |
| kb/.snapshot.tsv | tarama durumu (elle düzenlenmez) |

## Üretilen çıktılar
| Dosya | Ne | Kaynağı | Yeniden üret |
|---|---|---|---|
