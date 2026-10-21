import fs from 'node:fs/promises';
import path from 'node:path';
import { Presentation, PresentationFile } from '@oai/artifact-tool';

const ROOT = '/Users/liucg/Downloads/编译原理';
const BUILD = path.join(ROOT, '.codex-build/ai-compiler-ppt-v1');
const RENDER = path.join(BUILD, 'rendered');
const DRAFT = path.join(BUILD, 'draft.pptx');
const FONT = 'PingFang SC';
const MONO = 'Menlo';
const C = {
  bg: '#0B1220', panel: '#131D30', panel2: '#17263D', ink: '#F5F7FA',
  muted: '#A9B7C9', cyan: '#55D6BE', orange: '#FFB454', purple: '#A78BFA',
  red: '#FF7A90', blue: '#6EA8FE', green: '#7EE787', line: '#2B3C57',
  white: '#FFFFFF', black: '#08111F'
};
const W = 1280, H = 720;

async function writeBlob(file, blob) {
  await fs.writeFile(file, new Uint8Array(await blob.arrayBuffer()));
}

function text(slide, value, x, y, w, h, opts = {}) {
  const s = slide.shapes.add({
    geometry: 'textbox',
    position: { left: x, top: y, width: w, height: h },
    fill: 'none',
    line: { style: 'solid', fill: 'none', width: 0 },
  });
  s.text = value;
  s.text.style = {
    fontFamily: opts.fontFamily || FONT,
    fontSize: opts.fontSize || 20,
    color: opts.color || C.ink,
    bold: Boolean(opts.bold),
    alignment: opts.alignment || 'left',
  };
  s.text.verticalAlignment = opts.verticalAlignment || 'top';
  return s;
}

function box(slide, x, y, w, h, fill = C.panel, line = C.line, radius = 'rounded-lg') {
  const cfg = {
    geometry: radius === 'square' ? 'rect' : 'roundRect',
    position: { left: x, top: y, width: w, height: h },
    fill: { type: 'solid', color: fill },
    line: { style: 'solid', fill: line, width: 1 },
  };
  if (radius !== 'square') cfg.borderRadius = radius;
  return slide.shapes.add(cfg);
}

function rule(slide, x, y, w, color = C.cyan, h = 3) {
  return slide.shapes.add({
    geometry: 'rect',
    position: { left: x, top: y, width: w, height: h },
    fill: { type: 'solid', color },
    line: { style: 'solid', fill: color, width: 0 },
  });
}

function dot(slide, x, y, size, color) {
  return slide.shapes.add({
    geometry: 'ellipse',
    position: { left: x, top: y, width: size, height: size },
    fill: { type: 'solid', color },
    line: { style: 'solid', fill: color, width: 0 },
  });
}

function line(slide, x, y, w, h, color = C.line) {
  return slide.shapes.add({
    geometry: 'rect',
    position: { left: x, top: y, width: w, height: h },
    fill: { type: 'solid', color },
    line: { style: 'solid', fill: color, width: 0 },
  });
}

function header(slide, title, kicker, page) {
  text(slide, kicker.toUpperCase(), 72, 32, 420, 22, { fontSize: 12, bold: true, color: C.cyan });
  text(slide, title, 72, 58, 1130, 52, { fontSize: 30, bold: true, color: C.ink });
  rule(slide, 72, 120, 1136, C.line, 1);
  text(slide, String(page).padStart(2, '0'), 1162, 674, 44, 20, { fontSize: 12, color: C.muted, alignment: 'right' });
}

function note(slide, body) {
  slide.speakerNotes.text = body;
}

function pill(slide, label, x, y, w, color, fs = 14) {
  box(slide, x, y, w, 32, color, color, 'rounded-full');
  text(slide, label, x, y + 7, w, 18, { fontSize: fs, bold: true, color: C.black, alignment: 'center' });
}

function cardTitle(slide, label, x, y, w, color) {
  text(slide, label, x, y, w, 24, { fontSize: 17, bold: true, color });
}

async function main() {
  await fs.mkdir(RENDER, { recursive: true });
  const p = Presentation.create({ slideSize: { width: W, height: H } });

  // 1 Cover
  {
    const s = p.slides.add(); s.background.fill = C.bg;
    rule(s, 72, 74, 104, C.cyan, 5);
    text(s, '编译原理 × 深度学习', 72, 102, 520, 28, { fontSize: 17, bold: true, color: C.cyan });
    text(s, '让大模型写优化器，\n编译器怎么把关？', 72, 160, 720, 164, { fontSize: 50, bold: true, color: C.ink });
    text(s, '以四元式公共子表达式消除为例的方向综述与可验证小实验', 76, 352, 760, 44, { fontSize: 22, color: C.muted });
    pill(s, '本科课堂展示建议', 76, 438, 178, C.orange, 14);
    pill(s, '可复现 · 小而新', 266, 438, 150, C.purple, 14);
    text(s, '2026.10  ·  18 分钟主讲 + 2 分钟问答', 76, 510, 500, 25, { fontSize: 15, color: C.muted });
    // abstract right-side pipeline motif
    box(s, 850, 148, 280, 390, C.panel, C.line, 'rounded-2xl');
    text(s, '候选', 884, 184, 100, 24, { fontSize: 15, bold: true, color: C.orange });
    box(s, 884, 222, 212, 56, C.panel2, C.line, 'rounded-lg'); text(s, 'LLM 生成优化', 900, 240, 180, 22, { fontSize: 17, bold: true, color: C.ink });
    line(s, 987, 278, 4, 56, C.cyan); dot(s, 981, 330, 16, C.cyan);
    text(s, '检查', 884, 365, 100, 24, { fontSize: 15, bold: true, color: C.cyan });
    box(s, 884, 404, 212, 56, C.panel2, C.line, 'rounded-lg'); text(s, '执行 + 差分验证', 900, 422, 190, 22, { fontSize: 17, bold: true, color: C.ink });
    text(s, '能优化，先要等价', 884, 492, 220, 22, { fontSize: 15, color: C.muted });
    note(s, '开场：本次展示把“AI 与编译器”收缩为一个可检查的工程问题。模型只负责提出候选优化，编译器执行器和验证器负责判断语义是否保持。来源背景：LLVM MLGO、Meta LLM Compiler、WhiteFox、Alive2。');
  }

  // 2 Big picture
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '先分清三种交互关系', '01 / 研究地图', 2);
    const cols = [72, 444, 816];
    const data = [
      ['AI 帮编译器工作', '生成优化模块、选择 pass、生成测试', C.orange],
      ['编译器帮 AI 运行', '算子融合、张量调度、GPU kernel', C.cyan],
      ['编译器约束 AI 输出', '语法、类型、等价性、执行反馈', C.purple],
    ];
    data.forEach((d, i) => {
      box(s, cols[i], 166, 320, 164, C.panel, d[2], 'rounded-2xl');
      text(s, d[0], cols[i] + 24, 190, 270, 30, { fontSize: 22, bold: true, color: d[2] });
      text(s, d[1], cols[i] + 24, 242, 270, 60, { fontSize: 17, color: C.ink });
    });
    text(s, '研究方向可以放进同一条闭环', 72, 386, 420, 28, { fontSize: 20, bold: true, color: C.ink });
    const tags = [
      ['张量编译 / 自动调优', C.cyan], ['MLIR / 多级 IR', C.blue], ['MLGO / 学习型启发式', C.orange],
      ['LLM 代码优化', C.purple], ['模糊测试 / 验证', C.red], ['RL 算法发现', C.green]
    ];
    tags.forEach((t, i) => {
      const x = 72 + (i % 3) * 372, y = 438 + Math.floor(i / 3) * 66;
      box(s, x, y, 330, 44, C.panel2, C.line, 'rounded-lg'); dot(s, x + 18, y + 15, 14, t[1]); text(s, t[0], x + 46, y + 11, 260, 22, { fontSize: 17, color: C.ink });
    });
    text(s, '共同结构：候选生成 → 编译/执行 → 正确性检查 → 性能度量 → 再搜索', 72, 592, 1050, 26, { fontSize: 18, bold: true, color: C.muted });
    note(s, '讲述顺序：先区分对象，再讲主线。TVM/Ansor 属于“编译器帮助 AI 运行”；MLGO 和 Meta LLM Compiler 属于“AI 帮编译器工作”；WhiteFox、Alive2 和 Generative Compilation强调“反馈与验证”。');
  }

  // 3 directions table
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '六条主线，六个不同的研究问题', '02 / 方向与结论', 3);
    const x0 = 72, y0 = 154, widths = [245, 380, 495];
    const heads = ['方向', '核心机制', '重要结论 / 代表进展'];
    let x = x0; heads.forEach((h, i) => { box(s, x, y0, widths[i], 42, C.panel2, C.line, 'square'); text(s, h, x + 16, y0 + 11, widths[i] - 24, 22, { fontSize: 15, bold: true, color: C.cyan }); x += widths[i]; });
    const rows = [
      ['张量编译 / 自动调优', '学习代价模型 + 搜索调度', 'Ansor：Intel 3.8×、ARM 2.6×、NVIDIA 1.7×（论文设置）'],
      ['多级 IR / MLIR', 'dialect 连接张量、循环与后端', '降低构建异构、领域编译器的工程成本'],
      ['MLGO / 学习型启发式', '模型替代内联、寄存器等决策', '模型做性能选择，合法性仍由编译器守住'],
      ['LLM 代码优化', '生成 IR、汇编、pass 或 kernel', '潜力已出现，精确等价与泛化仍是瓶颈'],
      ['测试 / 验证闭环', '白盒触发、执行反馈、形式等价', 'WhiteFox：101 bugs，92 个此前未知'],
      ['RL 算法发现', '在指令空间搜索正确且更快的程序', 'AlphaDev 进入 LLVM libc++，小问题上出现新算法'],
    ];
    rows.forEach((r, ri) => {
      let xx = x0; const yy = y0 + 42 + ri * 67;
      r.forEach((v, ci) => { box(s, xx, yy, widths[ci], 67, ri % 2 ? C.panel : C.panel2, C.line, 'square'); text(s, v, xx + 14, yy + 12, widths[ci] - 24, 44, { fontSize: ci === 0 ? 15 : 14, bold: ci === 0, color: ci === 0 ? C.orange : C.ink }); xx += widths[ci]; });
    });
    text(s, '结论必须绑定论文的模型、硬件、数据集和评测指标', 72, 636, 760, 24, { fontSize: 16, bold: true, color: C.muted });
    note(s, '数据来源：TVM OSDI 2018、Ansor OSDI 2020、MLIR 2020、LLVM MLGO 文档、Meta LLM Compiler 2024、WhiteFox 2023、AlphaDev Nature 2023。强调“论文设置下”与“工业普遍规律”的区别。');
  }

  // 4 conclusions
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '从已有工作可以抽出四个稳定结论', '03 / 研究判断', 4);
    const cards = [
      ['01', '搜索有效，但搜索空间要受控', 'Ansor、AlphaDev 都把巨大程序空间拆成可搜索的决策，并用测量或验证筛掉坏候选。', C.cyan],
      ['02', 'ML 通常先替换“选择”', 'MLGO 让模型决定是否内联等性能决策，语义合法性仍由编译器规则控制。', C.orange],
      ['03', 'LLM 的“会写”不等于“保持语义”', 'Meta LLM Compiler 的 round-trip 与 exact match 差距，提醒必须把可编译、等价、有效率分开。', C.purple],
      ['04', '反馈本身也要做对照', 'Compiler-generated feedback 的结果说明，多采样可能比反馈更强。需要 A/B/C 对照，而不是只展示最好的一次。', C.red],
    ];
    cards.forEach((c, i) => {
      const x = 72 + (i % 2) * 566, y = 170 + Math.floor(i / 2) * 210;
      box(s, x, y, 532, 174, C.panel, c[3], 'rounded-2xl');
      text(s, c[0], x + 24, y + 20, 48, 28, { fontSize: 20, bold: true, color: c[3] });
      text(s, c[1], x + 92, y + 20, 400, 30, { fontSize: 20, bold: true, color: C.ink });
      text(s, c[2], x + 24, y + 74, 476, 76, { fontSize: 16, color: C.muted });
    });
    note(s, '这一页是从文献中提炼的判断。最重要的是第三和第四条，它们直接转化成后面的实验设计：候选必须经过语义检查，反馈要和独立采样对照。');
  }

  // 5 recommendation matrix
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '本科展示怎么选：把问题压到一个可验证模块', '04 / 选题决策', 5);
    text(s, '综合课程贴合度、准备成本和现场效果，我推荐四元式 CSE。', 72, 150, 900, 30, { fontSize: 19, bold: true, color: C.ink });
    const cols = [72, 430, 710, 990];
    ['候选题', '课程贴合', '准备成本', '课堂效果'].forEach((h, i) => { box(s, cols[i], 202, i === 0 ? 330 : 250, 40, C.panel2, C.line, 'square'); text(s, h, cols[i] + 14, 212, (i === 0 ? 330 : 250) - 22, 20, { fontSize: 14, bold: true, color: C.cyan }); });
    const opts = [
      ['完整编译器生成', '高', '高', '范围太大'],
      ['四元式 CSE + 验证', '高', '低', '反例直观，首选'],
      ['torch.compile / 融合', '中高', '中', '依赖版本和设备'],
      ['GPU kernel 生成', '中', '高', '测时和浮点风险'],
    ];
    opts.forEach((r, ri) => {
      const y = 242 + ri * 64; const chosen = ri === 1; const fill = chosen ? '#193B3B' : C.panel;
      const border = chosen ? C.cyan : C.line;
      let xx = 72; [330, 250, 250, 218].forEach((w, ci) => { box(s, xx, y, w, 64, fill, border, 'square'); text(s, r[ci], xx + 14, y + 20, w - 22, 24, { fontSize: ci === 0 ? 16 : 15, bold: chosen || ci === 0, color: chosen ? (ci === 3 ? C.green : C.ink) : C.ink }); xx += w; });
    });
    box(s, 72, 534, 1136, 82, C.panel2, C.orange, 'rounded-2xl');
    text(s, '主问题', 96, 554, 100, 22, { fontSize: 14, bold: true, color: C.orange });
    text(s, '在固定 IR 规范和有限反馈预算下，模型能否生成保持语义的局部优化模块？', 210, 550, 920, 30, { fontSize: 20, bold: true, color: C.ink });
    note(s, '推荐的理由：四元式 CSE 直接对应教材中的中间代码优化、值编号和优化正确性；不需要先搭完整 LLVM 工具链，仍能展示 AI 生成、执行反馈、差分测试和研究边界。');
  }

  // 6 scope
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '研究对象：让模型只负责一个小模块', '05 / 问题与范围', 6);
    box(s, 72, 158, 720, 122, C.panel, C.cyan, 'rounded-2xl');
    text(s, '研究问题', 100, 182, 130, 24, { fontSize: 15, bold: true, color: C.cyan });
    text(s, '模型能否在固定四元式接口下，\n生成语义等价的局部 CSE 优化器？', 100, 218, 630, 58, { fontSize: 24, bold: true, color: C.ink });
    text(s, '支持的教学语言', 72, 340, 260, 24, { fontSize: 17, bold: true, color: C.orange });
    const supported = ['顺序赋值', '+  -  *  :=', '数学整数', '临时量单次定义', '普通变量可重复赋值'];
    supported.forEach((v, i) => pill(s, v, 72 + (i % 3) * 184, 384 + Math.floor(i / 3) * 48, i === 0 ? 150 : 150, i < 2 ? C.cyan : C.blue, 13));
    text(s, '明确排除', 72, 500, 160, 24, { fontSize: 17, bold: true, color: C.red });
    text(s, '指针 / 别名 / 循环 / 数组 / 浮点 / 除法 / 溢出 / 机器后端', 72, 538, 700, 24, { fontSize: 17, color: C.muted });
    box(s, 862, 158, 346, 420, C.panel, C.line, 'rounded-2xl');
    text(s, '为什么要缩小范围？', 894, 190, 270, 28, { fontSize: 21, bold: true, color: C.ink });
    const reasons = ['每个语义条件都能讲清', '执行器可以独立复核', '错误候选能构造最小反例', '5090 只需做推理，不必训练'];
    reasons.forEach((r, i) => { dot(s, 896, 254 + i * 64, 12, [C.cyan, C.orange, C.purple, C.green][i]); text(s, r, 924, 248 + i * 64, 240, 26, { fontSize: 17, color: C.ink }); });
    note(s, '这页要主动说清范围。小范围不是把问题做假，而是把语义域固定下来，才能将“优化前后结果相同”作为可执行的检查条件。');
  }

  // 7 pipeline
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '把 AI 放进一条可检查的编译流水线', '06 / 系统结构', 7);
    const labels = [
      ['源程序', 't := b*c;\ne := b*c+b*c;', C.orange],
      ['四元式', '(op, a, b, dest)', C.blue],
      ['模型候选', 'optimize(code)', C.purple],
      ['执行器', 'Execute(IR, input)', C.cyan],
      ['差分检查', 'result₀ == result₁', C.green],
    ];
    labels.forEach((d, i) => {
      const x = 72 + i * 228;
      box(s, x, 236, 188, 144, C.panel, d[2], 'rounded-2xl');
      text(s, d[0], x + 18, 258, 150, 24, { fontSize: 18, bold: true, color: d[2], alignment: 'center' });
      text(s, d[1], x + 18, 304, 150, 54, { fontSize: i === 0 ? 16 : 15, color: C.ink, fontFamily: i === 0 ? MONO : FONT, alignment: 'center' });
      if (i < labels.length - 1) { line(s, x + 188, 304, 32, 4, C.line); dot(s, x + 214, 298, 16, C.line); }
    });
    box(s, 72, 454, 1136, 108, C.panel2, C.line, 'rounded-2xl');
    text(s, '正确性目标', 96, 480, 140, 24, { fontSize: 16, bold: true, color: C.cyan });
    text(s, '对合法程序 P 和输入 I，Execute(optimize(P), I) 与 Execute(P, I) 的普通变量最终值相同。', 252, 476, 900, 32, { fontSize: 20, bold: true, color: C.ink });
    text(s, '验证器发现反例就拒绝候选或把反例反馈给模型。', 252, 520, 820, 22, { fontSize: 16, color: C.muted });
    note(s, '把“AI”放在候选生成的位置，而不是把整个编译器黑盒化。这样既保留编译原理中的前端、IR 和执行语义，也能解释模型反馈为什么有效。');
  }

  // 8 CSE example
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '一个赋值，就能区分正确优化和误优化', '07 / 课堂演示', 8);
    box(s, 72, 154, 466, 176, C.panel, C.orange, 'rounded-2xl');
    text(s, '输入程序', 98, 176, 120, 24, { fontSize: 15, bold: true, color: C.orange });
    text(s, 't := b*c;\ne := b*c + b*c;\nc := b*c + 10;\nd := b*c + d;', 98, 216, 400, 100, { fontSize: 20, fontFamily: MONO, color: C.ink });
    box(s, 586, 154, 622, 176, C.panel, C.cyan, 'rounded-2xl');
    text(s, '输入 b=2, c=3, d=4', 612, 176, 240, 24, { fontSize: 15, bold: true, color: C.cyan });
    text(s, 't=6，e=12；第三句把 c 更新为 16。\n所以最后 d 必须使用新的 b*c，结果为 36。', 612, 216, 540, 72, { fontSize: 20, color: C.ink });
    const rows = [
      ['原始四元式', '5', '36', C.muted],
      ['值编号 CSE', '2', '36', C.green],
      ['错误：只看变量名', '1', '10', C.red],
    ];
    ['版本', '乘法', '最终 d'].forEach((h, i) => { const x = [72, 430, 620][i]; text(s, h, x, 382, i === 0 ? 300 : 120, 22, { fontSize: 14, bold: true, color: C.muted, alignment: i === 0 ? 'left' : 'center' }); });
    rows.forEach((r, ri) => { const y = 418 + ri * 58; box(s, 72, y, 720, 48, ri === 1 ? '#193B3B' : C.panel2, ri === 1 ? C.cyan : C.line, 'rounded-lg'); text(s, r[0], 94, y + 13, 310, 22, { fontSize: 16, bold: ri === 1, color: r[3] }); text(s, r[1], 430, y + 13, 110, 22, { fontSize: 16, bold: true, color: C.ink, alignment: 'center' }); text(s, r[2], 620, y + 13, 110, 22, { fontSize: 16, bold: true, color: r[3], alignment: 'center' }); });
    box(s, 846, 382, 362, 230, C.panel, C.red, 'rounded-2xl');
    text(s, '最小反例', 872, 406, 120, 24, { fontSize: 16, bold: true, color: C.red });
    text(s, '旧值：b*c = 6\n更新：c := 16\n错误复用：d := 6 + d\n\n语法合法，语义错误。', 872, 448, 300, 134, { fontSize: 20, fontFamily: MONO, color: C.ink });
    note(s, '现场停顿让同学先算最后的 d。关键点是第三句修改 c，表达式的值已经改变。错误版不是某个模型的真实错误输出，而是教学用的故意对照；不要把它说成模型错误率。');
  }

  // 9 value numbering
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '值编号比“变量名相同”更可靠', '08 / 编译概念', 9);
    text(s, '编译器要追踪的是“当前值”，不是表面上的名字。', 72, 154, 800, 28, { fontSize: 20, bold: true, color: C.ink });
    const steps = [
      ['1', '读入 b*c', '键：(*, Vb₀, Vc₀)', C.cyan],
      ['2', '第二次读入 b*c', '键相同，复用 %t0', C.green],
      ['3', '执行 c := b*c+10', 'c 获得新值编号 Vc₁', C.orange],
      ['4', '再次读入 b*c', '键变为 (*, Vb₀, Vc₁)，必须重算', C.red],
    ];
    steps.forEach((d, i) => { const y = 222 + i * 82; dot(s, 88, y + 11, 26, d[3]); text(s, d[0], 88, y + 15, 26, 20, { fontSize: 13, bold: true, color: C.black, alignment: 'center' }); text(s, d[1], 140, y, 240, 28, { fontSize: 18, bold: true, color: C.ink }); text(s, d[2], 410, y, 620, 28, { fontSize: 18, fontFamily: MONO, color: d[3] }); if (i < 3) line(s, 100, y + 38, 3, 44, C.line); });
    box(s, 72, 578, 1136, 60, C.panel2, C.line, 'rounded-2xl');
    text(s, '课程连接：值编码、可用表达式、赋值更新、优化正确性。', 96, 596, 1000, 24, { fontSize: 18, bold: true, color: C.muted });
    note(s, '解释值编号时可以只讲局部基本块，不展开别名分析。要强调实验语言明确排除了指针和引用别名，所以这个规则在本实验语义域内是安全的。');
  }

  // 10 experiment design
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '实验把“反馈有效”与“多试几次”分开', '09 / 实验设计', 10);
    const conds = [
      ['A', '首次生成', '固定规范\n直接评价第一个候选', C.orange],
      ['B', '独立采样', '规范不变\n生成 5 个候选，不看失败信息', C.blue],
      ['C', '反例反馈', '同一初始候选\n最多 4 次修订，每次给最小失败样例', C.cyan],
    ];
    conds.forEach((d, i) => { const x = 72 + i * 380; box(s, x, 176, 330, 176, C.panel, d[3], 'rounded-2xl'); pill(s, d[0], x + 22, 198, 42, d[3], 15); text(s, d[1], x + 82, 204, 220, 24, { fontSize: 19, bold: true, color: C.ink }); text(s, d[2], x + 24, 258, 278, 66, { fontSize: 16, color: C.muted }); });
    text(s, '测试分层', 72, 414, 150, 24, { fontSize: 18, bold: true, color: C.orange });
    box(s, 72, 456, 500, 104, C.panel2, C.line, 'rounded-2xl'); text(s, '开发集', 96, 478, 100, 24, { fontSize: 17, bold: true, color: C.cyan }); text(s, '用于反馈与选候选，模型可以看到失败反例', 210, 478, 320, 24, { fontSize: 16, color: C.ink });
    box(s, 624, 456, 584, 104, C.panel2, C.line, 'rounded-2xl'); text(s, '留出集', 648, 478, 100, 24, { fontSize: 17, bold: true, color: C.green }); text(s, '由另一位成员冻结，最后只评一次，不回传', 762, 478, 390, 24, { fontSize: 16, color: C.ink });
    text(s, '指标：接口合法率 · 语义一致率 · 算术操作减少率 · 请求数 · 人工分钟', 72, 604, 1000, 22, { fontSize: 17, bold: true, color: C.muted });
    note(s, '实验设计来源于现有方案文档。B 和 C 的请求数量相同，但 token 成本可能不同，所以报告请求数和人工时间，不声称成本完全相等。正式实验若 API 不可用，就如实改成资料研究加验证演示。');
  }

  // 11 results
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '先看可复查的脚手架结果', '10 / 已验证小实验', 11);
    text(s, '以下数字来自本机标准库脚手架，不是某个模型的 benchmark。', 72, 150, 900, 26, { fontSize: 18, bold: true, color: C.orange });
    const stats = [
      ['8', '有效固定例', C.cyan], ['6', '非法输入例', C.blue], ['1000', '随机程序-输入对', C.purple], ['343', '教材程序小范围枚举', C.green], ['30', '故意错误版随机不一致', C.red]
    ];
    stats.forEach((d, i) => { const x = 72 + i * 224; box(s, x, 202, 200, 110, C.panel, d[2], 'rounded-2xl'); text(s, d[0], x + 16, 222, 168, 40, { fontSize: 30, bold: true, color: d[2], alignment: 'center' }); text(s, d[1], x + 16, 274, 168, 20, { fontSize: 13, color: C.muted, alignment: 'center' }); });
    text(s, '乘法次数对照', 72, 372, 200, 24, { fontSize: 18, bold: true, color: C.ink });
    const bars = [['原始', 5, C.muted], ['正确 CSE', 2, C.green], ['错误版', 1, C.red]];
    bars.forEach((b, i) => { const y = 426 + i * 58; text(s, b[0], 72, y + 4, 130, 22, { fontSize: 16, color: C.ink }); box(s, 224, y, b[1] * 120, 30, b[2], b[2], 'rounded-lg'); text(s, `${b[1]} 次`, 244 + b[1] * 120, y + 4, 80, 22, { fontSize: 16, bold: true, color: b[2] }); });
    box(s, 720, 372, 488, 200, C.panel, C.line, 'rounded-2xl'); text(s, '解释', 748, 396, 100, 24, { fontSize: 17, bold: true, color: C.cyan }); text(s, '正确实现：所有检查通过。\n错误实现：在固定随机集上出现 30 个不一致。\n\n这说明测试能抓住反例，\n不能推出对所有程序都正确。', 748, 438, 410, 114, { fontSize: 18, color: C.ink });
    note(s, '现场可以直接运行实验/demo.py，也可以展示已保存 JSON。注意结果字段：正确优化器所有检查通过，故意错误版在随机集上出现 30 个不一致。不要把 30/1000 写成模型错误率。');
  }

  // 12 5090 extension
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '5090 的作用：加一轮真实模型推理，不训练大模型', '11 / 可选加分项', 12);
    box(s, 72, 164, 522, 390, C.panel, C.purple, 'rounded-2xl');
    text(s, '推荐的 GPU 扩展', 100, 190, 260, 26, { fontSize: 21, bold: true, color: C.purple });
    const items = ['7B 级代码模型，4-bit 或 BF16', '固定同一份 IR 规范和提示词', 'A / B / C 各 3 轮', '每轮保存原始输出、候选、失败反例', '留出集只在最后评估'];
    items.forEach((v, i) => { dot(s, 104, 250 + i * 52, 11, [C.cyan, C.orange, C.blue, C.purple, C.green][i]); text(s, v, 132, 244 + i * 52, 390, 26, { fontSize: 17, color: C.ink }); });
    box(s, 648, 164, 560, 174, C.panel, C.cyan, 'rounded-2xl');
    text(s, '可以展示什么', 676, 190, 260, 26, { fontSize: 21, bold: true, color: C.cyan });
    text(s, '同一个接口下，模型输出怎样变化；\n失败反例怎样促成修订；\n正确性与算术操作数如何共同决定候选。', 676, 238, 480, 76, { fontSize: 19, color: C.ink });
    box(s, 648, 380, 560, 174, C.panel, C.orange, 'rounded-2xl');
    text(s, '不建议作为主线', 676, 406, 260, 26, { fontSize: 21, bold: true, color: C.orange });
    text(s, '直接做完整 GPU kernel benchmark。\nCUDA、浮点误差、同步和版本差异会把课堂重点\n从编译原理拉到性能工程。', 676, 454, 480, 76, { fontSize: 18, color: C.ink });
    note(s, '5090 适合做 7B 级代码模型的短推理，但不需要为了“用上 GPU”训练模型。主线实验不依赖网络和大模型服务，硬件不可用时仍能完整展示。KernelBench 和 Triton fused softmax 可以放在答辩备用页。');
  }

  // 13 boundaries
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '结论要写到证据边界里', '12 / 风险与边界', 13);
    const limits = [
      ['测试通过 ≠ 形式证明', '随机差分只能说明在样例范围内未发现错误。', C.red],
      ['操作数减少 ≠ 运行加速', '真实速度还受调度、缓存、内存和解释器开销影响。', C.orange],
      ['演示脚手架 ≠ 模型 benchmark', '故意错误版用于教学对照，不能改写成模型错误率。', C.purple],
      ['小语言 ≠ 完整 C 语义', '排除指针、别名、控制流和溢出，结论只适用于定义域。', C.blue],
    ];
    limits.forEach((d, i) => { const x = 72 + (i % 2) * 566, y = 168 + Math.floor(i / 2) * 180; box(s, x, y, 532, 140, C.panel, d[2], 'rounded-2xl'); text(s, d[0], x + 24, y + 22, 470, 28, { fontSize: 20, bold: true, color: d[2] }); text(s, d[1], x + 24, y + 72, 470, 44, { fontSize: 17, color: C.ink }); });
    box(s, 72, 560, 1136, 62, C.panel2, C.cyan, 'rounded-2xl'); text(s, '最可信的报告句式：在固定接口、测试集和预算下，我们观察到……', 100, 580, 1050, 24, { fontSize: 19, bold: true, color: C.ink });
    note(s, '这页是答辩护栏。老师问“你们是不是证明 AI 正确了”，回答：没有；我们把候选放进可执行检查闭环，并把测试能支持的结论与形式化证明区分开。');
  }

  // 14 close + refs
  {
    const s = p.slides.add(); s.background.fill = C.bg; header(s, '带走三句话', '13 / 收束与参考', 14);
    const take = [
      ['一', 'AI 让编译器优化的候选生成更快，但不能替代语义检查。', C.cyan],
      ['二', '值编号、四元式执行和最小反例，把“正确性”变成可演示的过程。', C.orange],
      ['三', '本科展示最适合做小接口、强验证、可复跑，而不是追求完整工业系统。', C.purple],
    ];
    take.forEach((d, i) => { const y = 164 + i * 82; dot(s, 76, y + 5, 32, d[2]); text(s, d[0], 76, y + 12, 32, 18, { fontSize: 14, bold: true, color: C.black, alignment: 'center' }); text(s, d[1], 132, y, 1020, 32, { fontSize: 20, bold: true, color: C.ink }); });
    rule(s, 72, 430, 1136, C.line, 1);
    text(s, '精选参考', 72, 456, 140, 24, { fontSize: 16, bold: true, color: C.cyan });
    text(s, 'TVM / Ansor / MLIR / LLVM MLGO / Meta LLM Compiler / WhiteFox / KernelBench / AlphaDev / Generative Compilation', 72, 494, 1100, 50, { fontSize: 16, color: C.muted });
    text(s, '本地脚手架：AI与编译器小组汇报/实验/demo.py', 72, 584, 720, 24, { fontSize: 15, fontFamily: MONO, color: C.muted });
    text(s, '谢谢', 1000, 576, 200, 42, { fontSize: 28, bold: true, color: C.cyan, alignment: 'right' });
    note(s, '参考链接和逐页讲稿见同目录的 04_最新方向与课堂展示方案_2026-10.md。');
  }

  for (const [i, slide] of p.slides.items.entries()) {
    const stem = `slide-${String(i + 1).padStart(2, '0')}`;
    await writeBlob(path.join(RENDER, `${stem}.png`), await p.export({ slide, format: 'png', scale: 1 }));
  }
  const montage = await p.export({ format: 'webp', montage: true });
  await writeBlob(path.join(RENDER, 'montage.webp'), montage);
  const pptx = await PresentationFile.exportPptx(p);
  await pptx.save(DRAFT);
  console.log(JSON.stringify({ draft: DRAFT, slides: p.slides.items.length, render: RENDER }));
}

main().catch((err) => { console.error(err); process.exitCode = 1; });
