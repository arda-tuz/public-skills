#!/bin/bash
# Kitabın tamamını derler ve denetler: build/main.pdf. Bir şey bulursa sıfırdan farklı kodla çıkar.
#   ./build.sh          üç geçiş (bağlantılar ve sayfa numaraları otursun)
#   ./build.sh hizli    tek geçiş, yalnız yerleşime bakmak için (bağlantı ve yer tutucu denetimi yapılmaz)
cd "$(dirname "$0")" && mkdir -p build
N=3; [ "$1" = "hizli" ] && N=1; bad=0
for i in $(seq $N); do
  # çıktı main.out'a yazılmaz: o dosya PDF yer imlerinindir
  xelatex -interaction=nonstopmode -halt-on-error -output-directory=build main.tex > build/xelatex.txt 2>&1 ||
    { echo "DERLEME HATASI"; grep -n -A8 "^!" build/xelatex.txt | head -40; exit 1; }
done
o=$(grep -c Overfull build/main.log); echo "overfull kutu: $o"
[ "$o" != 0 ] && { grep -A1 Overfull build/main.log | head -30; bad=1; }
grep -E "Missing character|multiply defined" build/main.log | sort | uniq -c | head -20
REF='(Reference|Citation|Hyper reference) .*undefined'  # "Font shape ... undefined" zararsızdır, sayılmaz
if [ $N = 3 ] && grep -qE "$REF" build/main.log; then
  echo "ÇÖZÜLMEYEN BAĞLANTI (etiket yok ya da yanlış yazılmış):"; grep -E "$REF" build/main.log | sort -u | head -20; bad=1
fi
if [ $N = 3 ] && grep -nE '<[A-ZÇĞİÖŞÜ][^<>]*>' preamble.tex 00-giris.tex; then echo "DOLDURULMAMIŞ YER TUTUCU (yukarıdaki satırlar)"; bad=1; fi
d=$PWD; while [ ! -f "$d/tools/buddy.py" ] && [ "$d" != / ]; do d=$(dirname "$d"); done
# 39.7 pt = alt kenar boşluğu (14 mm). geometry ayarı değişirse bunu da değiştir.
python3 "$d/tools/buddy.py" pdfcheck build/main.pdf --bottom 39.7 || bad=1
exit $bad
