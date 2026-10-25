import { Workbook } from '@oai/artifact-tool';
const wb=Workbook.create();
for (const q of ['scatter','chart.series.values','series categories','charts.add config']) console.log('\nQ',q,'\n',wb.help(q,{include:'index,examples,notes',maxChars:8000}).ndjson);
