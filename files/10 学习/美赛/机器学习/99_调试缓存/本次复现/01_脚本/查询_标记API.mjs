import { Workbook } from '@oai/artifact-tool';
const wb=Workbook.create();
for (const q of ['marker','scatter marker','series.marker']) console.log('\nQ',q,'\n',wb.help(q,{include:'index,examples,notes',maxChars:6000}).ndjson);
