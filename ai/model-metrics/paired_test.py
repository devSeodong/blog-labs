from scipy.stats import binomtest

def compare(only_a, only_b):
    """같은 문항을 푼 두 모델: 한쪽만 맞힌 문항 수로 비교 (맥니마 정확 검정)"""
    return binomtest(only_a, only_a + only_b).pvalue

def interval(correct, total):
    ci = binomtest(correct, total).proportion_ci(method="wilson")
    return f"{ci.low:.1%} ~ {ci.high:.1%}"

print("KURE-v1  8/8 :", interval(8, 8))
print("bge-m3   7/8 :", interval(7, 8))
print(f"KURE-v1 vs bge-m3 (8문항, 1:0)  p = {compare(1, 0):.3f}")
print(f"bge-m3 vs BM25   (16문항, 9:0)  p = {compare(9, 0):.3f}")
