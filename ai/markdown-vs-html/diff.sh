#!/bin/sh
# 두 가지 수정을 마크다운과 HTML에 똑같이 하고 바뀐 줄을 셉니다.
cd "$(dirname "$0")" || exit 1
t=$(mktemp -d)

# 1) 시범 운영 시작을 하루 앞당깁니다
sed 's/한 매장 시범 운영 | 1월 14일/한 매장 시범 운영 | 1월 13일/' plan.md > "$t/1.md"
sed 's#grid-column:12/14;background:\#1e7a42#grid-column:11/14;background:\#1e7a42#' plan-styled.html > "$t/1.html"
# 2) 주황색을 보라색으로 바꿉니다 (마크다운에는 색이 없어 바꿀 것이 없음)
sed 's/#e8890c/#7c3aed/g' plan-styled.html > "$t/2.html"

for pair in "plan.md 1.md" "plan-styled.html 1.html" "plan-styled.html 2.html"; do
  set -- $pair
  echo "== $1 -> $2"
  diff -U0 "$1" "$t/$2" | grep '^[-+][^-+]'
done
rm -r "$t"
