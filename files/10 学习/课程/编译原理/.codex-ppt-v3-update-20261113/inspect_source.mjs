import fs from "node:fs/promises";
import { FileBlob, PresentationFile } from "@oai/artifact-tool";
const root="/Users/liucg/我的文件/10 学习/课程/编译原理/.codex-ppt-v3-update-20261113";
const p=await PresentationFile.importPptx(await FileBlob.load(root+"/source/original.pptx"));
await fs.writeFile(root+"/source/imported.json",JSON.stringify(p.toProto()));
const info=await p.inspect({kind:"slide,layout",maxChars:10000});
await fs.writeFile(root+"/source/layout-inspect.ndjson",info.ndjson);
console.log(JSON.stringify({slides:p.slides.items.length,masters:p.masters.items.length,layouts:p.layouts.items.length,slideIds:p.slides.items.map(s=>s.id)}));
for(let i=0;i<p.slides.items.length;i++){
 const s=p.slides.getItem(i),png=await p.export({slide:s,format:"png",scale:1});
 await fs.writeFile(root+"/render-source/slide-"+String(i+1).padStart(2,"0")+".png",new Uint8Array(await png.arrayBuffer()));
 console.log("Rendered source "+(i+1));
}
const montage=await p.export({format:"webp",montage:{columns:4,slideWidth:480,gap:16,padding:16}});
await fs.writeFile(root+"/render-source/montage.webp",new Uint8Array(await montage.arrayBuffer()));

