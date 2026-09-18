import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {marked} from '/Users/liucg/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/marked/lib/marked.esm.js';

const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const repo=path.join(root,'原始仓库');
const meta=JSON.parse(fs.readFileSync(path.join(root,'90_来源与校验/下载与校验.json'),'utf8'));
const escape=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const url=p=>p.split('/').map(encodeURIComponent).join('/');
const dup=new Set(meta.duplicate_groups.flatMap(g=>g.slice(1)));
const docs=new Set(['.pdf','.ppt','.pptx','.doc','.docx','.md','.txt','.html']);
const courses=[
 ['2025-大三上-编译原理','先用题型清单找薄弱点；按当前进度查看对应课件。'],
 ['2025-大三上-数据库','先选题自测，定义和答案对照教材；报告已标出一个概念错误。'],
 ['2025-大三上-计算机网络','仅一份作业，适合检验理解；继续用你现有的主课件。'],
 ['2025-大三上-微机接口','8254、8259 报告与 8255 讲义，遇到对应实验时查看。'],
 ['2024-大二上-数据结构','课件、选讲较丰富；按结构或算法检索，无需整套重读。'],
 ['2025-大二下-操作系统','实验、习题课资料；先对照本学期要求。'],
 ['2025-大二下-算法设计与分析','分治、贪心、动态规划等课件和题目。'],
 ['2025-大二下-Linux','实验要求、模板与期末项目资料。'],
 ['2025-大三上-企业级数据库调优','DB2 实验资料与个人报告，按实验需求查阅。'],
 ['2025-大二下-计算机系统结构','期末问答与复习整理，答案需核对。'],
 ['2025-大二下-数据结构实践','PTA、Ataxx 项目和多版本代码，不必逐份查看。'],
 ['2025-大二下-硬件设计','Cache、Tomasulo 等实验，含 AI 对话与个人报告。'],
 ['2024-大二上-计组logisim实验','CPU、电路和实验报告。'],
 ['2025-大三上-嵌入式系统','课件与 ARM/Qt 实验；工程附件较多。'],
 ['2025-大三上-计算机图形学','课件、实验与工程；图片、图标和重复文件很多。'],
 ['2025-大二下-java','主要为实验截图，作为遇题时的参考。'],
 ['2025-大二下-微机系统','一份实验报告文档。']
];
let index='';
for (const [course,desc] of courses){
 const items=meta.files.filter(f=>f.path.startsWith(course+'/'));
 const rows=items.map(f=>{
  const ext=path.extname(f.path).toLowerCase();
  const ordinary=docs.has(ext)&&f.bytes>0&&!dup.has(f.path)&&!path.basename(f.path).startsWith('~$');
  const size=f.bytes>=1048576?(f.bytes/1048576).toFixed(1)+' MiB':Math.ceil(f.bytes/1024)+' KiB';
  return `<li data-name="${escape(f.path.toLowerCase())}" data-usual="${ordinary?'1':'0'}"><a href="${url('原始仓库/'+f.path)}">${escape(f.path.slice(course.length+1))}</a><span class="file-meta">${escape(ext.slice(1).toUpperCase()||'文件')} · ${size}${dup.has(f.path)?' · 内容重复':''}${f.bytes===0?' · 空文件':''}</span></li>`;
 }).join('');
 index+=`<details class="course"><summary>${escape(course)} <span class="file-meta">${items.length} 个原始文件</span></summary><p class="course-note">${escape(desc)}</p><ul class="file-list">${rows}</ul><p class="empty-group" hidden>当前筛选下没有常读文档，可选择“全部文件”。</p></details>`;
}

const raw=fs.readFileSync(path.join(repo,'README.md'),'utf8');
let md=raw.replace(/<details>|<\/details>/g,'').replace(/<summary><h3>(.*?)<\/h3><\/summary>/g,(_,s)=>'\n## '+s.trim()+'\n').replace(/<h3>(.*?)<\/h3>/g,(_,s)=>'\n## '+s+'\n');
let rendered=marked.parse(md);
rendered=rendered.replace(/<h3>(\d+)\.(\d+)\s*(.*?)<\/h3>/g,(_,a,b,s)=>`<h3 id="s-${a}-${b}">${a}.${b} ${s}</h3>`);
const sections=[...raw.matchAll(/^### (\d+\.\d+)\s*(.*)$/gm)].map(m=>({num:m[1],title:m[2]}));
const skim=new Set(['2.1','2.5','3.4','4.2','4.3']);
const stub=new Set(['1.3','1.4','1.5','1.6','3.6','3.7','3.8','3.9','3.10','4.7','4.8','4.9']);
const toc=sections.map(s=>`<a href="#s-${s.num.replace('.','-')}">${escape(s.num+' '+s.title)}<span>${skim.has(s.num)?'先读':stub.has(s.num)?'待补':'3.5'===s.num?'仅日期':'按需'}</span></a>`).join('');
const report=marked.parse(fs.readFileSync(path.join(root,'01_价值分析与阅读建议.md'),'utf8')).replace(/<h1>.*?<\/h1>/,'');
const extracted=[...new Set([...raw.matchAll(/https?:\/\/[^\s<>]+/g)].map(m=>m[0].replace(/[。），,)]+$/g,'')))];
const labels={
 'https://www.bilibili.com/video/BV1Z1XQYmE1h':'路线材料 1（原文第 3 节）',
 'https://www.bilibili.com/video/BV1EQE4zMEpP':'路线材料 2（原文第 3 节）',
 'https://www.bilibili.com/video/BV1XmnJzyE5D':'路线材料 3（原文第 3 节）',
 'https://www.bilibili.com/video/BV1rrVd6fEsm':'开始行动 / 投递问题（原文 3、4.2、4.3 重复引用）',
 'https://www.bilibili.com/video/BV1EhJu6kEZG':'较晚开始的路线补充（原文第 3 节）',
 'https://my.feishu.cn/wiki/VVv1w0kCzirT04kmHwKc5PDWnBg':'作者推荐的文字版 1',
 'https://my.feishu.cn/wiki/KNh5wPCxGi1qpYkK4nGcojabnDb':'作者推荐的文字版 2',
 'https://xhslink.cn/o/7aS88LEgOUt':'作者项目 / AI 使用经历',
 'https://xhslink.cn/o/6iftKUFkSZt':'作者路线选择经历',
 'https://xiaolincoding.com/':'小林 Coding',
 'https://javaguide.cn/':'JavaGuide',
 'https://javabetter.cn/':'二哥',
 'https://www.pdai.tech/':'pdai',
 'https://leetcode.cn/studyplan/':'LeetCode 学习计划'
};
const external=extracted.map(u=>`<li><a href="${escape(u)}" target="_blank" rel="noopener noreferrer">${escape(labels[u]||u)}</a><small>${escape(u)}</small></li>`).join('');

const html=`<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>吉大计科学长经验 · 本地阅读</title>
<style>
:root{color-scheme:light;--paper:#faf9f5;--ink:#24332f;--muted:#65716c;--line:#dedfd8;--accent:#17634e;--soft:#eaf1ec;--warm:#f4ead5}
*{box-sizing:border-box}html{scroll-padding-top:85px}body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.85 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}a{color:var(--accent);text-underline-offset:4px;overflow-wrap:anywhere}a:hover{text-decoration-thickness:2px}a:focus-visible,button:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid #daa64d;outline-offset:4px}header{border-bottom:1px solid var(--line);background:rgba(250,249,245,.97);position:sticky;top:0;z-index:5}nav{max-width:1120px;margin:auto;padding:14px 24px;display:flex;align-items:center;gap:24px;flex-wrap:wrap}nav strong{margin-right:auto;font-size:15px}nav a{font-size:14px;text-decoration:none}main{max-width:940px;margin:auto;padding:54px 32px 80px}.eyebrow{font-size:13px;letter-spacing:.11em;color:var(--muted);margin:0}h1{font-size:clamp(30px,4vw,43px);font-weight:650;line-height:1.3;letter-spacing:-.035em;margin:14px 0 22px}h2{font-size:25px;margin:48px 0 16px;line-height:1.5}h3{font-size:20px;line-height:1.5;margin:32px 0 12px}p{margin:14px 0}.lead{font-size:20px;max-width:760px}.muted,small{color:var(--muted)}small{font-size:13px}section{margin:42px 0;border-top:1px solid var(--line);padding-top:6px}.callout{border-left:4px solid var(--accent);padding:12px 22px;margin:26px 0;background:var(--soft)}.callout p{margin:7px 0}.notice{background:var(--warm);border-left-color:#a3782c}.route{padding-left:27px}.route li{padding:7px 0}.jump{display:flex;gap:10px;flex-wrap:wrap}.jump a,button{font:inherit;font-size:14px;border:1px solid var(--line);border-radius:6px;background:white;padding:7px 13px;text-decoration:none;color:var(--accent);cursor:pointer}.jump a:hover,button:hover{background:var(--soft)}details{border:1px solid var(--line);border-radius:8px;background:#fff;margin:13px 0}summary{cursor:pointer;padding:14px 18px;font-weight:600}details[open]>summary{border-bottom:1px solid var(--line)}details>article,details>.inside{padding:8px 24px 24px}article{overflow-wrap:anywhere}article h2{margin-top:36px}table{width:100%;border-collapse:collapse;font-size:14px;line-height:1.75;margin:22px 0}td,th{text-align:left;vertical-align:top;padding:12px;border-bottom:1px solid var(--line)}th{background:var(--soft)}blockquote{margin:16px 0;border-left:3px solid var(--line);padding-left:18px;color:#52665d}code{font-size:.9em;overflow-wrap:anywhere}input[type=search]{font:inherit;font-size:16px;width:100%;border:1px solid #b5c4ba;border-radius:6px;background:white;padding:12px;margin:7px 0 12px}.filters{display:flex;gap:20px;align-items:center;flex-wrap:wrap;font-size:14px;margin:6px 0}.course-note{font-size:14px;color:var(--muted);padding:0 18px}.file-list{list-style:none;padding:0 18px 15px;margin:0}.file-list li{padding:10px 0;border-top:1px solid #edf0eb;font-size:14px;line-height:1.7;overflow-wrap:anywhere}.file-meta{color:var(--muted);font-weight:400;font-size:12px;display:block}.course summary .file-meta{display:inline;margin-left:8px}.empty-group{padding:0 18px;font-size:14px}.toc{display:grid;grid-template-columns:1fr 1fr;gap:8px 24px}.toc a{display:flex;justify-content:space-between;gap:12px;text-decoration:none;border-bottom:1px solid var(--line);padding:8px 0;font-size:14px}.toc span{font-size:12px;white-space:nowrap;color:var(--muted)}#external-list li{margin:15px 0}#external-list small{display:block;overflow-wrap:anywhere}footer{margin-top:60px;border-top:1px solid var(--line);padding-top:22px;font-size:13px;color:var(--muted)}[hidden]{display:none!important}.section-num{color:#83948a;margin-right:10px;font-weight:400}hr{border:0;border-top:1px solid var(--line);margin:30px 0}#readme h3:target{background:var(--warm);padding:12px;border-radius:5px}
@media(max-width:650px){main{padding:32px 18px}nav{gap:12px;padding:12px 18px}nav strong{width:100%}table{display:block;overflow-x:auto}details>article,details>.inside{padding:4px 16px 18px}.toc{grid-template-columns:1fr}.lead{font-size:18px}h2{font-size:22px}}
@media print{header,.filters,.jump,input,button,#materials,#external-list,.toc{display:none}main{padding:0;max-width:none}body{font-size:11pt;background:white}details{border:0}a{color:inherit}section{break-inside:auto}}
</style></head><body>
<header><nav aria-label="阅读导航"><strong>JLUCS / 本地阅读</strong><a href="#start">先看结论</a><a href="#analysis">分析报告</a><a href="#materials">按课找资料</a><a href="#original">经验原文</a><a href="#external">外部资源</a></nav></header>
<main><div id="start"><p class="eyebrow">吉大计算机 · 学长经验资料 / 2026.09.17</p><h1>带着一个问题来，<br>拿走一个可执行的办法。</h1><p class="lead">这份资料值得保存。先借它补充就业视角，再用课程题目检验理解；不必从头刷完。</p><p class="muted">按你此前的课程与保研目标整理。原文属于本科就业经验，其中的路线取舍不自动适用于你。</p>
<div class="callout"><p><strong>先读这 5 节，约 12 分钟。</strong></p><div class="jump"><a href="#s-2-1">2.1 目标</a><a href="#s-2-5">2.5 项目</a><a href="#s-3-4">3.4 面试</a><a href="#s-4-2">4.2 开始实践</a><a href="#s-4-3">4.3 控制范围</a></div><p class="muted">提炼三个问题：我为什么学？我能证明什么？下一步做什么？</p></div>
<ol class="route"><li><strong>5 分钟</strong>看下面报告的结论与适用边界。</li><li><strong>12 分钟</strong>读上述五节，不顺手扩展所有视频。</li><li><strong>10 分钟</strong>选当前课程的一道题独立做。</li><li><strong>3 分钟</strong>写下采用、暂不采用的建议及下一步，然后关闭资料。</li></ol>
<div class="callout notice"><p><strong>先记住两处边界。</strong>保研等章节仍待补充；课程资料答案需要核对。抽查已发现数据库候选码定义不准确、编译题型标题容易混淆概念，具体说明见报告第 5 节。</p></div></div>
<section id="analysis"><h2><span class="section-num">01</span>价值分析与阅读建议</h2><details id="report-detail"><summary>展开完整报告：价值、适用边界、课程用法与观看建议</summary><article>${report}</article></details><p><a href="${url('01_价值分析与阅读建议.md')}">查看 Markdown 报告</a></p></section>
<section id="materials"><h2><span class="section-num">02</span>按当前课程找资料</h2><p>17 个课程目录，867 个原始文件。先用常读资料；工程附件和内容重复的副本在“全部文件”中保留。搜索范围为文件名与路径。</p><label for="search"><strong>课程 / 文件名 / 关键词</strong></label><input id="search" type="search" placeholder="例如：编译原理、数据库、DFA、动态规划" autocomplete="off"><div class="filters"><label><input type="radio" name="mode" value="usual" checked> 常读资料</label><label><input type="radio" name="mode" value="all"> 全部文件</label><button id="clear" type="button">清空搜索</button></div><p id="match-count" role="status" aria-live="polite" class="muted"></p><p class="muted"><small>PDF 可直接阅读；PPT、Word 需用 WPS 等应用打开。若浏览器提示下载，也可以在“原始仓库”中按相同路径打开已有文件。</small></p><div id="course-list">${index}</div><p id="no-results" hidden>没有匹配文件。试试更短的关键词，或切换“全部文件”。</p></section>
<section id="original"><h2><span class="section-num">03</span>经验原文，按节跳读</h2><p>原作者：Xiaoc7r。以下保留原文观点，仅调整排版。分析与取舍建议见上方报告。</p><details><summary>展开全部章节目录（标明先读与待补）</summary><div class="inside toc">${toc}</div></details><details id="original-detail"><summary>展开经验原文全文</summary><article id="readme">${rendered}</article></details></section>
<section id="external"><h2><span class="section-num">04</span>外部资源，用到再打开</h2><p>5 个不同的 B 站视频、2 份飞书文字资料及其他链接，已经去重。标题是按原文引用语境写的用途标签，不是经核实的视频标题。</p><p><strong>当前先读仓库正文。</strong>准备实习时，带着一个具体问题选一份材料。先扫目录或文字版，再看对应片段，首次查看建议控制在 15—20 分钟；找到下一步就停。</p><p class="muted">外部视频与文档需要联网。本次未获得其完整正文、字幕和时长，没有下载离线视频。</p><ul id="external-list">${external}</ul></section>
<footer><p>固定版本：<a href="https://github.com/Xiaoc7r/JLUCS_Speedrun/tree/${meta.commit}">${meta.commit.slice(0,7)}</a> · 提交于北京时间 2026-09-17 00:00:30。867 个文件均已与远端固定版本核验。</p><p><a href="${url('90_来源与校验/保存说明.md')}">保存说明</a> · <a href="${url('原始仓库/LICENSE')}">原仓库许可证</a> · 原始资料的版权标记保留。阅读入口无需服务器或网络；外部链接除外。</p><p>资料文件完整保存，不等于所有内容已审校。当前页面为独立导读，没有改写原始仓库。</p></footer></main>
<script>
const search=document.querySelector('#search');
function filter(){const q=search.value.trim().toLowerCase(), all=document.querySelector('input[name=mode]:checked').value==='all';let total=0,groups=0;document.querySelectorAll('.course').forEach(group=>{let n=0;group.querySelectorAll('li').forEach(li=>{const yes=(!q||li.dataset.name.includes(q))&&(all||li.dataset.usual==='1');li.hidden=!yes;if(yes)n++});group.hidden=n===0;group.open=Boolean(q)&&n>0;total+=n;if(n)groups++;});document.querySelector('#match-count').textContent='显示 '+total+' 个文件 · '+groups+' 个课程目录';document.querySelector('#no-results').hidden=total!==0;}
search.addEventListener('input',filter);document.querySelectorAll('input[name=mode]').forEach(r=>r.addEventListener('change',filter));document.querySelector('#clear').addEventListener('click',()=>{search.value='';filter();search.focus()});
function reveal(){const id=decodeURIComponent(location.hash.slice(1));if(!id)return;const target=document.getElementById(id);if(!target)return;let cur=target.parentElement;while(cur){if(cur.tagName==='DETAILS')cur.open=true;cur=cur.parentElement;}if(id==='analysis')document.querySelector('#report-detail').open=true;requestAnimationFrame(()=>target.scrollIntoView({block:'start'}));}
window.addEventListener('hashchange',reveal);filter();reveal();
</script></body></html>`;
fs.writeFileSync(path.join(root,'00_阅读入口.html'),html);
fs.writeFileSync(path.join(root,'90_来源与校验/外部链接清单.json'),JSON.stringify(extracted.map(u=>({url:u,label:labels[u]||u,archived:false})),null,2));
console.log(JSON.stringify({html_bytes:Buffer.byteLength(html),courses:courses.length,files:meta.file_count,readme_sections:sections.length,external_links:extracted.length}));
