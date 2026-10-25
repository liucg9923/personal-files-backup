import fs from 'node:fs/promises';
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';

const root = '/Users/liucg/我的文件/10 学习/美赛/机器学习';
const outDir = `${root}/05_复现结果/GW_SHAP_六特征_20261024`;
const outPath = `${outDir}/复现工作簿_GW_SHAP六特征.xlsx`;
const wb = await SpreadsheetFile.importXlsx(await FileBlob.load(outPath));

const sheets = await wb.inspect({ kind: 'sheet', include: 'id,name', maxChars: 6000 });
console.log(sheets.ndjson);
const sample = await wb.inspect({
  kind: 'table',
  sheetId: 'SHAP数据',
  range: 'A1:G6',
  include: 'values,formulas',
  tableMaxRows: 6,
  tableMaxCols: 7,
  maxChars: 4000,
});
console.log(sample.ndjson);
const errors = await wb.inspect({
  kind: 'match',
  searchTerm: '#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',
  options: { useRegex: true, maxResults: 100 },
  summary: 'export formula error scan',
});
console.log(errors.ndjson);
const rendered = await wb.render({ sheetName: '复现图', range: 'A1:H28', scale: 1 });
await fs.writeFile(`${outDir}/验证渲染_复现图.png`, Buffer.from(await rendered.arrayBuffer()));
console.log('rendered', `${outDir}/验证渲染_复现图.png`);
const referenceRendered = await wb.render({ sheetName: '老师参考图', range: 'A1:V30', scale: 1 });
await fs.writeFile(`${outDir}/验证渲染_老师参考图.png`, Buffer.from(await referenceRendered.arrayBuffer()));
console.log('rendered', `${outDir}/验证渲染_老师参考图.png`);
console.log('交互图表：本次导出为避免大工作簿序列化超出内存，未写入原生散点图；完整点表仍在 SHAP数据 工作表和同目录 CSV 中。');
