"""SQL/PGQ 맛보기: 표 두 개를 그대로 두고 그래프로 보며 질의한다.
PostgreSQL 19 베타 3에서 실행했다. 이 기능은 2026년 9월 7일에 빠졌고, 11월에 나온 19 정식판에는 없다."""
from data import COMPANIES, SUPPLIES

print("DROP TABLE IF EXISTS supplies, companies CASCADE;")
print("CREATE TABLE companies(name text PRIMARY KEY, industry text, revenue int);")
print("CREATE TABLE supplies(id int PRIMARY KEY, seller text REFERENCES companies, buyer text REFERENCES companies, item text);")
for n, c in COMPANIES.items():
    print(f"INSERT INTO companies VALUES('{n}','{c[0]}',{c[3]});")
for i, (a, b, x) in enumerate(SUPPLIES, 1):
    print(f"INSERT INTO supplies VALUES({i},'{a}','{b}','{x}');")
print("""
CREATE PROPERTY GRAPH market
  VERTEX TABLES (companies KEY (name) LABEL company)
  EDGE TABLES (supplies KEY (id) SOURCE KEY (seller) REFERENCES companies (name)
                                 DESTINATION KEY (buyer) REFERENCES companies (name) LABEL supplies);

-- 가람칩에 웨이퍼를 공급하는 회사에 연마액을 납품하는 회사
SELECT * FROM GRAPH_TABLE (market
  MATCH (a IS company)-[s1 IS supplies WHERE s1.item = '연마액']->(b IS company)
        -[s2 IS supplies WHERE s2.item LIKE '%웨이퍼']->(c IS company WHERE c.name = '가람칩')
  COLUMNS (a.name AS seller, b.name AS middle, c.name AS buyer));

-- 같은 질문을 보통 SQL로
SELECT s1.seller, s1.buyer AS middle, s2.buyer FROM supplies s1 JOIN supplies s2 ON s1.buyer = s2.seller
WHERE s1.item = '연마액' AND s2.item LIKE '%웨이퍼' AND s2.buyer = '가람칩';
""")
