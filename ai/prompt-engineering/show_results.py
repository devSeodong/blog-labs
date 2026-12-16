"""캡처용: results.json 요약표 출력"""
import json
R = json.load(open("results.json", encoding="utf-8"))
M = [("qwen2.5:7b", "Qwen 7B"), ("llama3.2:3b", "Llama 3B")]
print(f"실험 결과 ({R['time']}, temperature 0, seed 42)\n")
print("[A·B] 요약 조건 지킨 수 /10"); [print(f"  {k:<10}" + "".join(f"{n}: {round(R[m]['AB'][k]['both']*10):>2}   " for m, n in M)) for k in R[M[0][0]]["AB"]]
print("\n[C] JSON 필드 정확 /20"); [print(f"  {k:<14}" + "".join(f"{n}: {round(R[m]['C'][k]['fields']*20):>2}   " for m, n in M)) for k in R[M[0][0]]["C"]]
print("\n[D] 객관식 정답 /30 (동조)"); [print(f"  {k:<14}" + "".join(f"{n}: {round(R[m]['D'][k]['acc']*30):>2} ({round(R[m]['D'][k]['agree_wrong']*30)})   " for m, n in M)) for k in R[M[0][0]]["D"]]
