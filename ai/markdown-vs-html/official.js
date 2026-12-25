// Anthropic이 공개한 HTML 예시 20개를 마크다운으로 바꿔 토큰 수를 비교합니다.
// git clone --depth 1 https://github.com/anthropics/html-effectiveness
// node official.js html-effectiveness [--save]
import fs from "node:fs";
import path from "node:path";
import { encode } from "gpt-tokenizer/encoding/o200k_base";
import { NodeHtmlMarkdown } from "node-html-markdown";

const dir = process.argv[2];
const tokens = (s) => encode(s, { allowedSpecial: "all" }).length;
const pick = (s, tag) => (s.match(new RegExp(`<${tag}[\\s>][\\s\\S]*?</${tag}>`, "g")) || []).join("");

const rows = fs.readdirSync(dir).filter((f) => /^\d\d-.*\.html$/.test(f)).sort().map((f) => {
  const s = fs.readFileSync(path.join(dir, f), "utf8");
  // 마크다운으로 옮길 수 없는 스타일, 스크립트, SVG 그림은 뺍니다
  const body = s.replace(/<(style|script|svg|head)[\s>][\s\S]*?<\/\1>/g, "");
  return {
    file: f,
    html: tokens(s),
    markdown: tokens(NodeHtmlMarkdown.translate(body)),
    style: tokens(pick(s, "style")),
    script: tokens(pick(s, "script")),
    svg: tokens(pick(s.replace(/<script[\s\S]*?<\/script>/g, ""), "svg")),
  };
});
const sum = (k) => rows.reduce((a, r) => a + r[k], 0);
const total = Object.fromEntries(["html", "markdown", "style", "script", "svg"].map((k) => [k, sum(k)]));
console.table(rows);
console.log(total, `HTML이 ${(total.html / total.markdown).toFixed(2)}배`);
if (process.argv.includes("--save"))
  fs.writeFileSync(new URL("official.json", import.meta.url), JSON.stringify({ rows, total }, null, 1) + "\n");
