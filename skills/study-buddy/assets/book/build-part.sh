#!/bin/bash
# Tek bir bölümü kendi klasöründe derler; birkaç bölüm aynı anda derlenebilir.
#   ./build-part.sh 03-konu.tex   ->  build-03-konu/part.pdf
# Başka bölümlere verilen bağlantılar burada çözülmez ("??" görünür); bu beklenen bir durumdur.
cd "$(dirname "$0")"; f="$1"; d="build-${f%.tex}"; mkdir -p "$d"
printf '%s\n' '\input{preamble.tex}' '\begin{document}' "\\input{$f}" '\end{document}' > "$d/part.tex"
for i in 1 2; do
  xelatex -interaction=nonstopmode -halt-on-error -output-directory="$d" "$d/part.tex" > "$d/xelatex.txt" 2>&1 ||
    { echo "DERLEME HATASI"; grep -n -A8 "^!" "$d/xelatex.txt" | head -40; exit 1; }
done
echo "overfull kutu: $(grep -c Overfull "$d/part.log")"; grep -n Overfull "$d/part.log" | head -20
grep -E "Missing character|multiply defined" "$d/part.log" | sort | uniq -c | head -20
