// 마크다운에 미리 만든 디자인을 입혀 HTML로 바꿉니다. AI는 마크다운만 쓰면 됩니다.
// node render.js plan.md plan-rendered.html
// 주의: 마크다운 안의 HTML 태그도 그대로 통과하므로, 믿을 수 있는 문서에만 쓰세요.
import fs from "node:fs";
import { marked } from "marked";

const [input, output] = process.argv.slice(2);
const md = fs.readFileSync(input, "utf8");
const template = fs.readFileSync(new URL("template.html", import.meta.url), "utf8");

// 큰 제목마다 번호를 붙여 목차에서 누를 수 있게 합니다
const links = [];
const body = marked.parse(md).replace(/<h2>(.*?)<\/h2>/g, (_, title) => {
  links.push(`<a href="#s${links.length + 1}">${title}</a>`);
  return `<h2 id="s${links.length}">${title}</h2>`;
});
const page = body.replace("</blockquote>", () => `</blockquote>\n<nav>${links.join("\n")}</nav>`);
const title = md.match(/^# (.+)$/m)?.[1] ?? input;

fs.writeFileSync(output, template.replace("{{title}}", () => title).replace("{{body}}", () => page));
