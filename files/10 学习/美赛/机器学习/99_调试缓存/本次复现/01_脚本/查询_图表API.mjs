import { Workbook } from '@oai/artifact-tool';
const wb=Workbook.create();
console.log(wb.help('chart.series.add',{include:'index,examples,notes',maxChars:6000}).ndjson);
console.log(wb.help('scatter chart',{include:'index,examples,notes',maxChars:6000}).ndjson);
