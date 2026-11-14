import fs from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
import { FileBlob,PresentationFile } from "@oai/artifact-tool";
const root=fileURLToPath(new URL(".",import.meta.url));
const path=root+"output/探究编译器与大模型对于语义保持的能力差距_受控实验更新版_v2.pptx";
const p=await PresentationFile.importPptx(await FileBlob.load(path));
await fs.mkdir(root+"render-validated",{recursive:true});
let changed=[];
for(let i=0;i<20;i++){
 const png=await p.export({slide:p.slides.getItem(i),format:"png",scale:1});
 const data=new Uint8Array(await png.arrayBuffer());
 const stem="slide-"+String(i+1).padStart(2,"0")+".png";
 await fs.writeFile(root+"render-validated/"+stem,data);
 const before=await fs.readFile(root+"render-final/"+stem);
 if(createHash("sha256").update(data).digest("hex")!==createHash("sha256").update(before).digest("hex"))changed.push(i+1);
}
console.log(JSON.stringify({final_slides_rendered:20,changed_after_chart_packaging:changed}));
await fs.writeFile(root+"render-validated/comparison.json",JSON.stringify({count:20,changed}));

