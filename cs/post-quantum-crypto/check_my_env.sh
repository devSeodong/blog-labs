#!/bin/sh
# 내 컴퓨터의 OpenSSL·OpenSSH가 ML-KEM을 지원하는지 확인합니다.
openssl version                          # 3.5 이상이어야 ML-KEM 사용 가능
openssl list -kem-algorithms | grep -i mlkem
ssh -V                                   # OpenSSH 10.0 이상이면 기본이 mlkem768x25519-sha256
ssh -Q kex | grep -i mlkem

# 어떤 서버가 하이브리드 키 교환(X25519MLKEM768)을 지원하는지 확인 (example.com 자리에 주소를 넣으세요)
openssl s_client -connect example.com:443 -tls1_3 \
  -groups X25519MLKEM768 < /dev/null 2>/dev/null | grep -i "group"
# 출력에 X25519MLKEM768이 보이면 서버가 하이브리드 키 교환을 지원합니다.
