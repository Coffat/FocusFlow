// Đọc mảng đồ thị ELK từ stdin, trả tọa độ. Cần elkjs: npm i elkjs, rồi đặt ELKJS=<thư mục chứa node_modules>.
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
const ELK = createRequire((process.env.ELKJS || process.cwd()) + "/x.js")("elkjs");
const ds = JSON.parse(readFileSync(0, "utf8"));
const out = [];
for (const g of ds) out.push(await new ELK().layout(g).catch((e) => ({ loi: String(e.message ?? e).slice(0, 300) })));
process.stdout.write(JSON.stringify(out));
