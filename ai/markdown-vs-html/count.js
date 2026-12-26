// 같은 계획서를 네 가지 형식으로 만들어 토큰 수를 셉니다.
// node count.js         결과를 화면에 출력
// node count.js --save  results.json에도 저장
import fs from "node:fs";
import { encode, decode } from "gpt-tokenizer/encoding/o200k_base";
import { marked } from "marked";

const read = (f) => fs.readFileSync(new URL(f, import.meta.url), "utf8");
const tokens = (s) => encode(s).length;

const md = read("plan.md");
fs.writeFileSync(new URL("plan-plain.html", import.meta.url), marked.parse(md));

const files = ["plan.md", "plan-plain.html", "plan-styled.html", "plan-interactive.html"];
const base = tokens(md);
const formats = files.map((f) => {
  const s = read(f);
  const cut = (re) => tokens((s.match(re) || []).join(""));
  return {
    file: f,
    lines: s.trimEnd().split("\n").length,
    tokens: tokens(s),
    times: +(tokens(s) / base).toFixed(2),
    style: cut(/<style>[\s\S]*?<\/style>/g),
    script: cut(/<script>[\s\S]*?<\/script>/g),
  };
});
console.table(formats);

// 제목 한 줄을 토큰 단위로 나눠 봅니다
const heads = ["## 해결 방법", "<h2>해결 방법</h2>", '<h2 class="section-title" id="options">해결 방법</h2>'].map((s) => ({
  text: s,
  tokens: tokens(s),
  pieces: encode(s).map((t) => decode([t])),
}));
console.table(heads.map(({ text, tokens }) => ({ text, tokens })));

if (process.argv.includes("--save"))
  fs.writeFileSync(new URL("results.json", import.meta.url), JSON.stringify({ tokenizer: "o200k_base", formats, heads }, null, 1) + "\n");
