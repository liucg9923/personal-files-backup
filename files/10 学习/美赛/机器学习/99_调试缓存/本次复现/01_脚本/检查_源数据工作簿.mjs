import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';
const path = '/Users/liucg/我的文件/10 学习/美赛/机器学习/01_数据与参考图/数据_20260813_原始.xlsx';
const input = await FileBlob.load(path);
const wb = await SpreadsheetFile.importXlsx(input);
const s = await wb.inspect({kind:'workbook,sheet,table,drawing',maxChars:20000,tableMaxRows:10,tableMaxCols:15,tableMaxCellChars:120});
console.log(s.ndjson);
for (const ws of wb.worksheets.items) {
  console.log('\nSHEET', ws.name);
  const used = ws.getUsedRange();
  console.log('USED', used ? used.address : 'none');
  if (used) {
    const region = await wb.inspect({kind:'table',sheetId:ws.name,range:used.address,include:'values,formulas',tableMaxRows:12,tableMaxCols:20,tableMaxCellChars:100,maxChars:12000});
    console.log(region.ndjson);
  }
}
