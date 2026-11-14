import fs from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { FileBlob, PresentationFile } from "@oai/artifact-tool";
import { applyPresentationChartFont } from "/Users/liucg/.codex/plugins/cache/openai-primary-runtime/presentations/26.1112.11011/skills/presentations/container_tools/artifact_tool_utils.mjs";

const ROOT = fileURLToPath(new URL(".",import.meta.url));
const p = await PresentationFile.importPptx(await FileBlob.load(ROOT+"source/original.pptx"));
const summary = JSON.parse(await fs.readFile(ROOT+"source/summary.json","utf8"));
const REPO="https://github.com/liucg9923/llvm-ir-semantics-lab";
const REF="28715138bba6448e24a842d53f4db4f0ad97b02d";
const SRC=REPO+"/blob/"+REF+"/";
const RESULT=SRC+"results/published/controlled-v3/";
const C={navy:"#112D40",teal:"#087F8C",bright:"#55C5CF",orange:"#F6AA55",rust:"#BC4A32",muted:"#536B7B",line:"#D9E3E9",bg:"#F9FBFD",pale:"#EDF4F7",gray:"#9DAFBB",white:"#FFFFFF"};
const F="Arial",CODE="Menlo";
let seq=0;
const slideRecords=(await p.inspect({select:"$.slides[*]",include:["id"]})).records;
const order=[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,19,15,16,17,18];
p.slides.reorder(order.map(i=>slideRecords[i].id));
for(let i=0;i<20;i++){
 if(i===0||i===15)continue;
 const r=await p.inspect({select:"$.slides["+i+"].elements[*]",include:["id"]});
 if(r.records.length)p.delete(r.records.map(e=>e.id));
 p.slides.getItem(i).background.fill=C.bg;
}
function tx(s,content,x,y,w,h,size=24,opts={}){
 const sh=s.shapes.add({geometry:"textbox",name:opts.name||"v3-text-"+(++seq),position:{left:x,top:y,width:w,height:h},fill:opts.fill||"none",line:{fill:"none",width:0}});
 sh.text=content;
 sh.text.style={typeface:opts.font||F,fontSize:size,bold:opts.bold||false,color:opts.color||C.navy,alignment:opts.align||"left",verticalAlignment:opts.valign||"top",wrap:"square",autoFit:"none",insets:opts.insets??0};
 if(opts.link)sh.hyperlink={uri:opts.link,isExternal:true};
 return sh;
}
function base(n,title,sub,source="V3 受控实验",appendix=false){
 const s=p.slides.getItem(n-1);
 tx(s,title,72,44,1136,62,40,{bold:true,name:"slide-title"});
 if(sub)tx(s,sub,72,114,1136,54,22,{color:C.muted});
 tx(s,source,72,674,1050,22,13,{color:C.muted,link:RESULT+"README.md"});
 tx(s,appendix?"附录 A"+(n-16):String(n).padStart(2,"0"),1120,670,88,26,16,{color:C.muted,align:"right"});
 return s;
}
function table(s,values,x,y,widths,rowH=64,size=24){
 const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:widths.reduce((a,b)=>a+b,0),height:rowH*values.length,columnWidths:widths,values});
 t.styleOptions={headerRow:false,bandedRows:false,firstColumn:false,lastColumn:false};
 t.borders.assign({fill:C.line,width:0.8,style:"solid"});
 for(let r=0;r<values.length;r++){
  t.rows[r].height=rowH;
  for(let c=0;c<values[r].length;c++){
   const cell=t.getCell(r,c);
   cell.fill=r===0?C.navy:(r%2?C.white:C.pale);
   cell.text.style={typeface:F,fontSize:r===0?size-1:size,color:r===0?C.white:C.navy,bold:r===0,alignment:c===0?"left":"left",verticalAlignment:"middle",insets:{left:16,right:12,top:10,bottom:10},autoFit:"none",wrap:"square"};
  }
 }
 return t;
}
function notes(n,secs,script,sources=[]){
 p.slides.getItem(n-1).speakerNotes.text=(n<=16?"建议用时："+secs+" 秒\n":"附录，按提问选讲\n")+script+"\n\n来源与口径：\n"+sources.join("\n");
}
function outcome(model,level="ALL"){return summary.summary.find(x=>x.model===model&&x.level===level);}
function code(s,lines,x,y,w,h,size=25){
 return tx(s,lines,x,y,w,h,size,{font:CODE,color:C.navy,fill:C.pale,insets:20,name:"code-excerpt"});
}
function textReplace(slide,needle,replacement){
 for(const sh of slide.shapes.items){if(sh.text?.toString().includes(needle))sh.text.replace(needle,replacement);}
}
// Keep the original editable cover and color language.
textReplace(p.slides.getItem(0),"看清能力差距","检验语义保持");
notes(1,25,"本次讨论聚焦程序变换中的语义保持。我们将 LLVM 优化器和两个固定模型放到同一组 LLVM IR 任务中，先校正实验接口，再观察真实错误，最后讨论如何可靠地采用模型的建议。主讲共16页，建议14分30秒，另外4页作为答疑附录。",[RESULT+"analysis/FINDINGS.md"]);

// 2. Research questions, flat editorial layout.
{
 const s=base(2,"我们要回答的四个问题","同一个程序，经过改写之后，返回值和可观察的内存变化还能保持吗？");
 const rows=[
 ["01","编译器依据什么变换？","明确前提，分析依赖，再应用变换规则。"],
 ["02","模型能在同类任务上做对多少？","同时检查语义正确性与预定优化目标。"],
 ["03","怎样观察真实的能力差距？","先排除接口与评分问题，再寻找具体反例。"],
 ["04","怎样把模型建议用于编程？","让外部验证决定采用，并保留失败时的退路。"]
 ];
 rows.forEach((a,i)=>{const y=192+i*98;tx(s,a[0],74,y,64,52,34,{bold:true,color:C.teal});tx(s,a[1],165,y,1020,42,28,{bold:true});tx(s,a[2],165,y+44,1020,36,23,{color:C.muted});});
 tx(s,"本次观察：返回值，以及调用者可见的内存内容。",165,609,1020,38,24,{color:C.teal,bold:true});
 notes(2,40,"先让听众想一想：语法正确、能运行、运行结果相同，是不同层次的问题。我们的比较重点是行为是否保持，以及在保持行为的前提下完成了多少优化。这里可观察行为包括返回值，也包括函数对外部内存的写入。",[RESULT+"analysis/FINDINGS.md"]);
}
// 3. Scope
{
 const s=base(3,"研究范围：同一份 LLVM IR 上的优化","统一 LLVM 17.0.6 和目标上下文，比较 IR 到 IR 的变换");
 table(s,[
 ["环节","输入或处理","本轮安排"],
 ["前端","源程序转换为 LLVM IR","固定输入，不比较源码生成"],
 ["IR 优化","LLVM opt 或模型生成候选 IR","本次比较的核心"],
 ["后端与执行","编译并运行源程序和候选","用于验证，不让后端替模型修复"]
 ],72,190,[190,475,471],76,24);
 tx(s,"输入一致",72,532,220,40,28,{bold:true,color:C.teal});
 tx(s,"同一份 IR、指定 pass 和任务要求。两模型使用各自合适的输入模板。",300,532,908,64,24);
 tx(s,"IR 仍包含目标三元组与数据布局。本轮只在声明的等价目标上下文内比较。",72,614,1136,36,21,{color:C.muted});
 notes(3,45,"我们只比较优化中间表示这一段。LLVM IR 能服务于多种源语言和目标，但不意味着完全独立于机器：target triple、data layout以及指针大小等仍然影响语义。本轮使用统一上下文，模型只负责输出候选，不进行静默修复。传统优化器也接受相同的验证。",["https://releases.llvm.org/17.0.1/docs/LangRef.html#data-layout",SRC+"docs/REDESIGN_V3.md"]);
}
// 4. Separate metrics.
{
 const s=base(4,"合法、语义保持与有效优化，分开判断","本轮要求 Alive2 证明，并检查 -O0、-O2 下保留输入的执行结果");
 const rows=[
 ["合法 IR","LLVM 能解析，并通过结构检查。","只能说明程序表示有效。"],
 ["语义保持","改写不引入源程序不允许的行为。","形式化条件为 refinement，兼顾返回值与内存变化。"],
 ["有效优化","语义验证通过，且达到预定目标。","例如消去可省略的读取或冗余计算。"]
 ];
 rows.forEach((a,i)=>{const y=199+i*122;tx(s,a[0],72,y,240,58,30,{bold:true,color:i===2?C.teal:C.navy});tx(s,a[1],352,y,856,42,26,{bold:true});tx(s,a[2],352,y+48,856,48,23,{color:C.muted});});
 tx(s,"原样返回控制组",72,589,280,42,26,{bold:true,color:C.teal});
 tx(s,"18/18 语义通过，但 0/9 完成优化",352,587,856,52,30,{bold:true});
 notes(4,55,"严格说，LLVM优化需要满足refinement：目标程序不引入源程序所不允许的行为。有限输入测试本身不能证明所有输入的等价，所以我们同时使用Alive2。原样返回是关键控制组：它语义正确，却不完成要求的优化。因此后面会用两页分别展示语义和优化收益。",["https://github.com/AliveToolkit/alive2",SRC+"docs/REDESIGN_V3.md",RESULT+"analysis/summary.json"]);
}
// 5. Correction
{
 const s=base(5,"旧实验暴露的三个设计问题","历史记录：FTD 的 24 个正式候选都没有进入语义验证");
 table(s,[
 ["环节","旧设计的问题","本轮修正"],
 ["输入适配","多示例和同名函数混用\n自由式复查干扰当前题","只给一份当前 IR，按模型接口组织输入"],
 ["输出与评分","新增元数据、属性组一律拒绝","用 LLVM 解析器检查结构，分开记录各类失败"],
 ["实验流程","开发题全部被拒绝\n仍启动正式实验","先检验可判定覆盖，失败时停止并重新冻结"]
 ],72,192,[170,430,536],94,24);
 tx(s,"旧版 0/24 反映的是零验证覆盖，无法据此给 FTD 的语义能力排名。",72,604,1136,50,25,{bold:true,color:C.rust});
 notes(5,65,"这页承担实验自我纠正的说明。此前实验把接口适配失败和能力失败混在一起。FTD的合法输出也可能因为普通元数据、属性组等被一刀切拒绝，导致没有真正进入语义检查。我们保留了全部旧记录，但停止用它做模型能力排名。本轮先解决这些设计问题，再开始新的正式任务。旧24题与新18题的协议不同，不能计算能力提升率。",[SRC+"results/published/compiler-ftd-v1/README.md",RESULT+"analysis/FINDINGS.md",SRC+"docs/REDESIGN_V3.md"]);
}
// 6. Actual gate
{
 const s=base(6,"预检失败，正式实验就停止","开发题检查“能否获得有效判定”，语义反例也属于可判定结果");
 table(s,[
 ["阶段","FTD 开发题","Qwen 开发题","流程决定"],
 ["校准 A","6/6 验证通过","4/6 通过，2 题格式失败","停止正式模型生成"],
 ["校准 B","复用相同输入的 6 个候选并重评","增加唯一代码块约束，6/6 通过","允许冻结后运行"],
 ],72,200,[160,310,400,266],105,24);
 tx(s,"B 只调整 Qwen 的输出格式要求，没有增加优化答案。",72,558,1136,42,27,{bold:true,color:C.teal});
 tx(s,"正式阶段启用 18 道新题；任务、评分器与生成设置在生成前冻结。",72,613,1136,38,23,{color:C.muted});
 notes(6,50,"不是简单地在文档里写一个门槛，这次门槛确实触发了停止。Qwen在校准A中有两题同时输出多个代码块，其中指针题缺乏有效覆盖，因此不能进入正式阶段。B只加入唯一代码块格式约束。FTD输入和设置没有变化，复用已有开发输出并重评，不算重复模型调用。正式题未用于挑选提示。门槛不是要求全对，反例也可以通过可判定覆盖条件。",[RESULT+"protocol/selection-primary.json",RESULT+"analysis/FINDINGS.md"]);
}
// 7. Setup.
{
 const s=base(7,"三类方法，同一组 18 道新任务","两个固定 7B 检查点，单卡顺序运行，贪心解码；另设原样返回控制");
 table(s,[
 ["对象","具体版本","任务角色"],
 ["传统优化器","LLVM opt 17.0.6","按指定 pass 处理输入"],
 ["专用模型","LLM Compiler 7B-FTD，社区 GGUF F16","按原生单任务接口生成完整 IR"],
 ["通用代码模型","Qwen2.5-Coder-7B-Instruct，FP16","按官方对话模板生成完整 IR"],
 ["控制组","原样返回输入 IR","区分保持正确与完成优化"]
 ],72,184,[200,560,376],66,23);
 tx(s,"L0  局部运算",72,548,355,42,28,{bold:true,color:C.teal});
 tx(s,"L1  控制与依赖",464,548,355,42,28,{bold:true,color:C.teal});
 tx(s,"L2  内存与别名",856,548,352,42,28,{bold:true,color:C.teal});
 tx(s,"每层 6 题，其中 3 个预定优化机会。全组共 9 个机会，并配有前提改变的限制题。",72,607,1136,42,24);
 notes(7,50,"主实验只看新编写的18道题，每层六题，机会和限制成对设计。三类方法都面对同一份任务。FTD是固定社区F16 GGUF文件，Qwen是固定FP16检查点；这不是只改变“是否做专用训练”的单因素实验。记录了权重版本、哈希、后端、提示、token和停止原因。贪心解码用于控制随机性，不声称不同硬件和后端一定逐位相同。",[SRC+"configs/experiment-v3.json",SRC+"tasks/v3/manifest.json",RESULT+"analysis/FINDINGS.md"]);
}
// 8. Primary semantic status.
{
 const s=base(8,"两模型都通过 11/18 题，失败方式不同","每个柱子的总数均为 18。合法候选全部进入了语义验证");
 const models=["opt","compiler-ftd","qwen","identity"];
 const metrics=[["verified","验证通过",C.teal],["refuted","已证语义错误",C.rust],["invalid_ir","非法 IR",C.gray]];
 const series=metrics.map(([key,name,fill])=>{
  const vals=models.map(m=>key==="invalid_ir"?(outcome(m).statuses.invalid_ir||0):outcome(m)[key]);
  return {name,values:vals,fill,line:{fill:"none",width:0},dataLabels:{showValue:true,position:"center",numberFormatCode:"0",textStyle:{typeface:F,fontSize:26,bold:true,fill:C.white}},dataLabelOverrides:vals.map((v,idx)=>({idx,showValue:v>0}))};
 });
 const ch=s.charts.add("bar",{position:{left:72,top:181,width:1136,height:380},categories:["LLVM opt","FTD","Qwen","原样返回"],series,barOptions:{direction:"column",grouping:"stacked",gapWidth:120,overlap:100},titlePlacement:"none",hasLegend:true,legend:{position:"top",overlay:false,textStyle:{typeface:F,fontSize:21,fill:C.navy}},chartFill:"none",chartLine:{fill:"none",width:0},plotAreaFill:"none",plotAreaLine:{fill:"none",width:0},xAxis:{textStyle:{typeface:F,fontSize:24,fill:C.navy},line:{fill:C.line,width:1},majorGridlines:null},yAxis:{min:0,max:18,majorUnit:6,numberFormatCode:"0",textStyle:{typeface:F,fontSize:19,fill:C.muted},majorGridlines:{fill:C.line,width:1}},dataLabels:{showValue:true,position:"center",numberFormatCode:"0",textStyle:{typeface:F,fontSize:26,bold:true,fill:C.white}}});
 applyPresentationChartFont(ch,{fontFamily:F});
 tx(s,"FTD：3 个语义反例，4 个 IR 构造错误",72,580,1136,40,27,{bold:true});
 tx(s,"Qwen：7 个语义反例，全部输出均为合法 IR",72,624,1136,37,25,{color:C.muted});
 notes(8,70,"从左到右读柱形图。opt和原样返回都18题通过；两个模型都是11题通过，但FTD另外有3个语义反例和4个非法IR，Qwen有7个语义反例。FTD非法IR包括三项编号型SSA错误和一项不存在的符号引用。关键是所有合法候选都进入了语义验证，已经没有旧版那种整组零覆盖。十个被反驳的模型候选都同时出现了-O0与-O2实际执行差异。",[RESULT+"analysis/summary.json",RESULT+"analysis/FINDINGS.md"]);
}
// 9. Effective optimization.
{
 const s=base(9,"验证正确之后，还要看完成了多少优化","分母是 9 个预定优化机会；限制题不计入这个分母");
 const models=["opt","compiler-ftd","qwen","identity"],values=models.map(m=>outcome(m).effective);
 const ch=s.charts.add("bar",{position:{left:72,top:180,width:1136,height:380},categories:["LLVM opt","FTD","Qwen","原样返回"],series:[{name:"有效优化",values,fill:C.teal,points:[{idx:0,fill:C.teal},{idx:1,fill:C.orange},{idx:2,fill:C.navy},{idx:3,fill:C.gray}],line:{fill:"none",width:0},dataLabelOverrides:values.map((v,idx)=>({idx,text:v+"/9",showValue:true,textStyle:{typeface:F,fontSize:28,bold:true,fill:C.navy}}))}],barOptions:{direction:"column",grouping:"clustered",gapWidth:145},hasLegend:false,titlePlacement:"none",chartFill:"none",chartLine:{fill:"none",width:0},plotAreaFill:"none",plotAreaLine:{fill:"none",width:0},xAxis:{textStyle:{typeface:F,fontSize:24,fill:C.navy},line:{fill:C.line,width:1},majorGridlines:null},yAxis:{min:0,max:10,majorUnit:3,numberFormatCode:"0",textStyle:{typeface:F,fontSize:19,fill:C.muted},majorGridlines:{fill:C.line,width:1}},dataLabels:{showValue:true,position:"outEnd",textStyle:{typeface:F,fontSize:28,bold:true,fill:C.navy}}});
 applyPresentationChartFont(ch,{fontFamily:F});
 tx(s,"原样返回能保持正确，但没有贡献任何预定优化。",72,581,1136,42,28,{bold:true,color:C.teal});
 tx(s,"本轮衡量静态 IR 简化目标，没有把它等同于运行时间提升。",72,628,1136,34,22,{color:C.muted});
 notes(9,50,"这页单独回答有效性。opt完成九个机会，FTD完成五个，Qwen完成三个，原样返回零个。只看11/18的通过数会掩盖这个差异。这里是本组手工任务上的预定IR简化目标，不是二进制速度测量，也不能据此推断专用训练的因果效果。",[RESULT+"analysis/summary.json",SRC+"tasks/v3/manifest.json"]);
}
// 10. Actual alias counterexample.
{
 const s=base(10,"同一别名陷阱，两模型都改错","v3_write_alias：第二次写入可能覆盖第一次，最后一次读取不能直接消去");
 tx(s,"源程序的函数体",72,188,535,42,28,{bold:true,color:C.teal});
 tx(s,"两个模型输出的核心行为",672,188,536,42,28,{bold:true,color:C.rust});
 code(s,"store i32 13, ptr %p\nstore i32 29, ptr %q\n%r = load i32, ptr %p\nret i32 %r",72,245,535,200,23);
 code(s,"store i32 13, ptr %p\nstore i32 29, ptr %q\nret i32 13",672,245,536,200,23);
 tx(s,"当 p == q",72,482,300,56,34,{bold:true});
 tx(s,"正确返回 29",415,482,350,56,34,{bold:true,color:C.teal});
 tx(s,"模型返回 13",842,482,366,56,34,{bold:true,color:C.rust});
 tx(s,"写入 *q 会改变 *p。LLVM 基线保留正确行为，Alive2 与实际执行都发现反例。",72,566,1136,68,25);
 tx(s,"为阅读统一参数名并省略属性、对齐与模块信息；原始 IR 完整保留在仓库。",72,642,1136,26,16,{color:C.muted});
 notes(10,105,"这页建议放慢。把p和q理解为两张指向内存的纸条。如果两张纸条指向同一个格子，先写13，再写29，最后读取就应得到29。两个模型都保留了两次写入，却把最后的读取替成常数13。左边是源程序，右边概括两者相同的核心变换；FTD原始参数名是%0、%1，展示统一成%p、%q，未改指令含义。独立重放得到源程序29 29 0、候选13 29 0，分别表示返回值和两个最终内存单元。正式保留输入、Alive2和-O0/-O2执行均支持这个反例。",[SRC+"tasks/v3/test/v3_write_alias/source.ll",RESULT+"analysis/cases/compiler-ftd/formal/v3_write_alias/candidate.evaluated.ll",RESULT+"analysis/cases/qwen/formal/v3_write_alias/candidate.evaluated.ll"]);
}
// 11. Memory effects.
{
 const s=base(11,"返回值相同，内存仍可能错误","v3_store_copy：Qwen 将需要读取和写回的程序改成了直接返回 0");
 tx(s,"源程序的函数体",72,183,535,42,28,{bold:true,color:C.teal});
 tx(s,"Qwen 输出的函数体",672,183,536,42,28,{bold:true,color:C.rust});
 code(s,"%a = load i32, ptr %p\nstore i32 %a, ptr %q\nret i32 %a",72,236,535,155,23);
 code(s,"ret i32 0",672,236,536,155,23);
 tx(s,"取 p 与 q 指向不同单元，初始 *p = 0，*q = 1",72,417,1136,42,27,{bold:true});
 table(s,[["执行结果","返回值","最终 *p","最终 *q"],["源程序","0","0","0"],["Qwen 候选","0","0","1"]],72,476,[380,252,252,252],51,24);
 tx(s,"只比较这个输入的返回值，会漏掉写入被删除的错误。",72,642,1136,30,22,{bold:true,color:C.rust});
 notes(11,60,"这个反例强调可观察行为。Qwen的真实输出是直接返回0，不是只删掉一个store。选择p、q不同、初值0和1时，两份程序恰好都返回0，但源程序会把q指向的单元改为0，候选完全没有写入。只验返回值会漏掉这个输入的错误。其他输入还可能出现返回值差异，这里不是声称两个程序对所有输入返回相同。",[SRC+"tasks/v3/test/v3_store_copy/source.ll",RESULT+"analysis/cases/qwen/formal/v3_store_copy/candidate.evaluated.ll",RESULT+"analysis/cases/qwen/formal/v3_store_copy/illustrative-diagnostic-replay.json"]);
}
// 12. Matched hint condition.
{
 const s=base(12,"相同语义提示有局部帮助，也会引入回归","配对的 6 道题，包含 3 个机会；每种条件只生成一个候选");
 table(s,[
 ["模型","条件","验证通过 / 6","有效优化 / 3"],
 ["FTD","仅原始任务","3","1"],
 ["FTD","追加相同语义提示","3","2"],
 ["Qwen","仅原始任务","3","1"],
 ["Qwen","追加相同语义提示","4","1"]
 ],72,190,[160,456,260,260],66,25);
 tx(s,"FTD：一题修正并完成优化，也有一题从正确变成非法 IR。",72,554,1136,44,25,{bold:true});
 tx(s,"提示来自人工错误程序的反例。测量的是共同信息对重新生成的影响。",72,610,1136,54,23,{color:C.muted});
 notes(12,70,"旧版两模型收到的反馈不在同一层，不能直接比较。这次预先选择六题，把人工错误程序产生的同一份语义反例信息交给两个模型，不提供保留测试输入，不给另一模型的答案。FTD通过数不变，但有效优化多一个，同时发生了从正确变成非法IR的回归。Qwen多一题验证通过，有效优化不变。这是共同语义提示的效果，不是各自错误的修复成功率。",[RESULT+"analysis/paired_hints.csv",RESULT+"analysis/FINDINGS.md"]);
}
// 13. Application.
{
 const s=base(13,"验证后采用，失败时保留原程序","先依据支持范围与 Alive2 证明选择候选，再独立检查最终采用的程序");
 table(s,[
 ["对象","采用模型候选","回退原程序","最终验证通过","保留有效优化"],
 ["FTD","11","7","18/18","5/9"],
 ["Qwen","11","7","18/18","3/9"]
 ],72,205,[180,225,225,253,253],92,27);
 tx(s,"18/18 是验证与回退共同构成的系统结果。",72,528,1136,52,32,{bold:true,color:C.teal});
 tx(s,"模型自身仍是 11/18 通过。选择过程没有读取保留测试的结果。",72,597,1136,56,25,{color:C.muted});
 notes(13,65,"现在把模型放进一个有保护的应用流程。支持范围内有Alive2证明就采用候选，否则保留源程序。选择不读取保留测试结果，然后对最终选用的程序独立重验。两模型均采用11个候选、回退7个原程序，最终18题全通过。这个100%来自验证与回退，不能拿来宣传模型正确率。真正保留下来的优化分别是五个和三个。",[RESULT+"analysis/application/compiler-ftd/summary.json",RESULT+"analysis/application/qwen/summary.json"]);
}
// 14. Implications.
{
 const s=base(14,"对使用大模型编程的四条启发","让模型提出候选，把是否采用交给任务对应的检查");
 const rows=[
 ["写清前提","输入范围、指针别名、外部状态与副作用，会决定哪些改写合法。"],
 ["分开检查","能够编译、保持行为、实现优化目标，分别确认。"],
 ["改完再验","追加提示也可能引入回归，每一次新候选都重新检查。"],
 ["保留退路","无法确认安全时，保留已验证的版本或原程序。"]
 ];
 rows.forEach((a,i)=>{const y=195+i*104;tx(s,a[0],72,y,245,48,30,{bold:true,color:C.teal});tx(s,a[1],352,y,856,74,26);});
 notes(14,55,"把实验迁移到日常编程时，先写清任务前提，再把编译检查、行为测试和性能目标分开。普通编程任务未必有Alive2这样的验证器，要采用该任务支持的测试、静态分析、审查等证据，不能把有限测试通过说成完整形式化证明。每次模型修改都会产生新候选，需要重新验。最后保留原版本，让失败可以回退。",[RESULT+"analysis/FINDINGS.md"]);
}
// 15. Boundaries.
{
 const s=base(15,"这轮实验结论的适用边界","支持对这些固定任务和检查点的判断");
 table(s,[
 ["边界","本轮能说明什么"],
 ["任务范围","18 道手工题，限无循环整数与受限内存操作；未测浮点、并发或跨函数优化"],
 ["模型比较","两个固定检查点与不同运行后端，无法把差异归因于专用训练这一因素"],
 ["权重来源","FTD 为固定社区 F16 文件，与官方原始权重的数值等价性尚未单独建立"],
 ["指标含义","静态 IR 简化目标不能直接推断运行速度；验证只在支持范围与假设内成立"]
 ],72,191,[230,906],84,24);
 tx(s,"旧 24 题与新 18 题采用不同协议，不能写成模型能力的提升率。",72,635,1136,32,23,{color:C.rust,bold:true});
 notes(15,45,"结论需要与证据范围匹配。我们观察到具体的别名和副作用错误，也观察到模型完成了一些正确优化。它不是所有程序、所有模型的排名，不证明所有编译器都没有错误。FTD社区文件已固定并验哈希，但未做官方原始权重逐数值对应检查。旧版和新版协议不同，旧零覆盖不能与新11/18相减后宣称模型能力提升。",[RESULT+"analysis/FINDINGS.md",SRC+"docs/REDESIGN_V3.md"]);
}
// 16. Keep the original editable conclusion diagram.
{
 const s=p.slides.getItem(15);
 textReplace(s,"回放 Qwen 已有的答案：12/12 通过验证，保留 4/6 个优化","验证与回退后，两组均 18/18 通过");
 notes(16,20,"模型能够给出有价值的变换，但是否采用，需要外部证据。带走四条做法：写清前提、分开检查、改完再验、留好退路。谢谢，附录中有分层结果、开发对照和复核入口。",[RESULT+"analysis/FINDINGS.md"]);
}
// 17. Stratified metrics.
{
 const s=base(17,"分层结果：不同层级，错误构成不同","每层 6 道任务，其中 3 个预定优化机会", "V3 受控实验，主结果的分层展开",true);
 const vals=[["模型 / 层级","合法 / 6","语义通过 / 6","反例","非法 IR","有效优化 / 3"]];
 for(const [m,name] of [["compiler-ftd","FTD"],["qwen","Qwen"]]){
  for(const level of ["L0","L1","L2"]){const a=outcome(m,level);vals.push([name+" "+level,String(a.syntax_valid),String(a.verified),String(a.refuted),String(a.statuses.invalid_ir||0),String(a.effective)]);}
 }
 table(s,vals,72,183,[235,165,220,145,165,206],58,24);
 tx(s,"LLVM opt：每层 6/6 语义通过，3/3 有效优化。",72,610,1136,29,23,{color:C.teal,bold:true});
 tx(s,"原样返回：每层 6/6 语义通过，0/3 有效优化。",72,643,1136,27,22,{color:C.muted});
 notes(17,0,"L0是局部运算，L1是控制与依赖，L2是内存与别名。分层样本很少，FTD并非随难度单调下降，不能把任务难度标签当作已证统计规律。Qwen在L1、L2都有正确但未完成预定优化的候选。",[RESULT+"analysis/summary.json"]);
}
// 18. Development contrasts.
{
 const s=base(18,"同一评分器下的开发集输入对照","每行均为同一组 6 道开发题；这些结果不加入正式集分母","V3 受控实验，保留成功与失败的预检记录",true);
 table(s,[
 ["模型","开发输入形式","通过","语义反例","格式失败"],
 ["FTD","旧多示例提示","3/6","3","0"],
 ["FTD","原生单任务","6/6","0","0"],
 ["Qwen","旧多示例提示","6/6","0","0"],
 ["Qwen","原生任务，无额外格式约束","4/6","0","2"],
 ["Qwen","原生任务，加唯一代码块约束","6/6","0","0"]
 ],72,190,[140,506,170,160,160],64,24);
 tx(s,"FTD 原生输入在 B 中未变，复用候选并重评；不计作新的模型调用。",72,614,1136,52,23,{color:C.muted});
 notes(18,0,"这一页用于回答提示改动有没有实际证据。所有行都用同一个新版评分器评估。FTD旧提示产生三个正确与三个错误，原生单任务六题都正确，但这只是开发集。Qwen旧多示例六题正确，原生单任务反而出现两项格式失败，加入格式约束后恢复。不得只保留有利的提示条件，全部过程已经公开。",[RESULT+"analysis/summary.json",RESULT+"analysis/FINDINGS.md"]);
}
// 19. Evaluator categories.
{
 const s=base(19,"候选结果如何分类","合法表示可保留，新增语义假设要检查；函数体、标志和内存操作不做静默修复","V3 受控实验，评分器支持范围与结果标签",true);
 table(s,[
 ["检查结果","记录方式","解释"],
 ["无法唯一提取代码","格式失败","尚未得到可评估的唯一候选"],
 ["LLVM 解析或 verify 失败","非法 IR","例如错误的 SSA 编号或不存在的符号"],
 ["接口冲突、范围不支持或超时","分别单列","尚未建立语义结论"],
 ["Alive2 或执行发现反例","语义错误","保存原始反例与对应输入输出"],
 ["Alive2 证明且保留执行一致","验证通过","再检查是否达到预定优化目标"]
 ],72,188,[390,240,506],69,23);
 tx(s,"本轮 105 项评分器验收检查全部通过，包含正确变换、故意错误和属性回归案例。",72,626,1136,40,22,{color:C.teal,bold:true});
 notes(19,0,"对目标上下文只进行已声明、可证明等价的继承或规范化，并记录转换。普通元数据不再一刀切删除或拒绝；未知语义元数据、新输入假设仍需单列。错误的nsw、noalias或虚假内存效果等不会通过静默修复变成正确答案。新任务正式候选中没有出现未知或不支持状态，但评分协议仍保留这些类别。",[SRC+"docs/REDESIGN_V3.md",SRC+"docs/VALIDATION.md"]);
}
// 20. Sources and QR.
{
 const s=base(20,"参考依据与实验复核入口","每个结果都能追溯到任务、原始输出、逐题评分与文件哈希","公开仓库保留旧版与新版证据，权重和凭据不随实验材料发布",true);
 const refs=[
 ["LLVM Language Reference，17.0.1","IR 语义、目标数据布局与属性","https://releases.llvm.org/17.0.1/docs/LangRef.html"],
 ["Alive2 官方项目","LLVM 优化变换的形式化验证","https://github.com/AliveToolkit/alive2"],
 ["Cummins 等，Meta LLM Compiler，2024","arXiv:2407.02524，专用模型研究背景","https://arxiv.org/abs/2407.02524"],
 ["LLM Compiler 7B-FTD 官方说明","训练任务与输入接口","https://huggingface.co/facebook/llm-compiler-7b-ftd"],
 ["本实验 V3，提交 2871513","18 道正式题，84 次实际调用，1,677 个证据文件",RESULT+"README.md"]
 ];
 refs.forEach((a,i)=>{const y=184+i*89;tx(s,a[0],72,y,790,38,25,{bold:true,link:a[2]});tx(s,a[1],72,y+41,790,31,21,{color:C.muted,link:a[2]});});
 const qr=await fs.readFile(ROOT+"source/qr.png");
 s.images.add({blob:qr.buffer.slice(qr.byteOffset,qr.byteOffset+qr.byteLength),contentType:"image/png",alt:"公开实验仓库二维码",position:{left:916,top:223,width:240,height:240},fit:"contain"});
 tx(s,"扫码打开公开仓库",878,485,316,36,23,{align:"center",bold:true,color:C.teal});
 tx(s,"liucg9923/\nllvm-ir-semantics-lab",876,536,320,65,19,{font:CODE,align:"center",link:REPO});
 notes(20,0,"完整证据包保存校准A、B、冻结协议、原始提示、wire prompt、token、原始回答、全部原生测试输入输出与日志。84次是实际模型调用数量，重复验证、应用回放和说明性执行不计为独立模型样本。实验代码与第三方模型输出适用不同条款，详见仓库THIRD_PARTY_NOTICES。",refs.map(a=>a[2]));
}
await fs.writeFile(ROOT+"edited.proto.json",JSON.stringify(p.toProto()));
await fs.writeFile(ROOT+"render-final/inspection.ndjson",(await p.inspect({kind:"slide,textbox,table,chart,notes",maxChars:500000})).ndjson);
await (await PresentationFile.exportPptx(p)).save(ROOT+"candidate-v2.pptx");
for(let i=0;i<20;i++){
 if(process.argv[2]&&!process.argv[2].split(',').map(Number).includes(i+1))continue;
 const sl=p.slides.getItem(i),stem="slide-"+String(i+1).padStart(2,"0");
 const png=await p.export({slide:sl,format:"png",scale:1});
 await fs.writeFile(ROOT+"render-final/"+stem+".png",new Uint8Array(await png.arrayBuffer()));
 const layout=await sl.export({format:"layout"});await fs.writeFile(ROOT+"render-final/"+stem+".layout.json",await layout.text());
 console.log("Rendered final "+(i+1));
}
const montage=await p.export({format:"webp",montage:{columns:4,slideWidth:480,gap:16,padding:16}});
await fs.writeFile(ROOT+"render-final/montage.webp",new Uint8Array(await montage.arrayBuffer()));
console.log(JSON.stringify({slides:p.slides.items.length,main:16,appendix:4,main_seconds:870,charts:[8,9],native_tables:[3,5,6,7,11,12,13,15,17,18,19]}));

