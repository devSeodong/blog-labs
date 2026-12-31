-- 결제 기록. 한 주문에 두 줄이 생기면 두 번 결제된 것입니다.
CREATE TABLE payments (
  id       BIGINT AUTO_INCREMENT PRIMARY KEY,
  order_id VARCHAR(40) NOT NULL,
  amount   INT NOT NULL,
  INDEX (order_id)
);

-- 멱등 키. PRIMARY KEY라서 같은 키는 한 줄만 저장됩니다.
CREATE TABLE idem (
  k      VARCHAR(60) PRIMARY KEY,
  body   VARCHAR(80) NOT NULL,              -- 처음 요청의 내용
  owner  VARCHAR(40) NOT NULL DEFAULT '',   -- 지금 처리하고 있는 요청
  state  VARCHAR(10) NOT NULL,              -- processing 또는 done
  answer VARCHAR(200),                      -- 처음에 보낸 답
  at     DATETIME(6) NOT NULL DEFAULT NOW(6)
);

-- 비교용: 같은 키가 두 줄 들어가는 것을 막지 않는 표
CREATE TABLE idem_naive (k VARCHAR(60) NOT NULL, answer VARCHAR(200), INDEX (k));
