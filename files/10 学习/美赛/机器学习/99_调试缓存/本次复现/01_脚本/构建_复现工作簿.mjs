import fs from 'node:fs/promises';
import path from 'node:path';
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';

const root = '/Users/liucg/我的文件/10 学习/美赛/机器学习';
const inputPath = path.join(root, '01_数据与参考图', '数据_20260813_原始.xlsx');
const outDir = path.join(root, '05_复现结果', 'GW_SHAP_六特征_20261024');
const outPath = path.join(outDir, '复现工作簿_GW_SHAP六特征.xlsx');
const previewPath = path.join(root, '99_调试缓存', '本次复现', '03_中间输出', 'GW_SHAP六特征', 'shap_reproduction.png');
const referencePath = path.join(root, '01_数据与参考图', '参考图_01_三组SHAP交互.png');
const pointsPath = path.join(root, '99_调试缓存', '本次复现', '03_中间输出', 'GW_SHAP六特征', 'shap_points.csv');
const infoPath = path.join(root, '99_调试缓存', '本次复现', '03_中间输出', 'GW_SHAP六特征', 'model_info.json');

await fs.mkdir(outDir, { recursive: true });
const wb = await SpreadsheetFile.importXlsx(await FileBlob.load(inputPath));
const oldPlot = wb.worksheets.getItemOrNullObject('复现图');
if (oldPlot && !oldPlot.isNullObject) oldPlot.delete();
const oldCharts = wb.worksheets.getItemOrNullObject('交互图表');
if (oldCharts && !oldCharts.isNullObject) oldCharts.delete();
const oldData = wb.worksheets.getItemOrNullObject('SHAP数据');
if (oldData && !oldData.isNullObject) oldData.delete();
const oldReference = wb.worksheets.getItemOrNullObject('老师参考图');
if (oldReference && !oldReference.isNullObject) oldReference.delete();

const info = JSON.parse(await fs.readFile(infoPath, 'utf8'));
const csv = await fs.readFile(pointsPath, 'utf8');
const lines = csv.trim().split(/\r?\n/);
const header = lines[0].split(',');
const allPoints = lines.slice(1).map(line => {
  const parts = line.split(',');
  return [Number(parts[0]), parts[1], parts[2], Number(parts[3]), Number(parts[4]), Number(parts[5]), Number(parts[6])];
});
// Keep the workbook responsive: retain a balanced audit sample while also
// exporting the complete point CSV alongside the workbook below.
const points = [];
const panelCounts = new Map();
for (const row of allPoints) {
  const key = `${row[1]}|${row[2]}`;
  const count = panelCounts.get(key) || 0;
  if (count < 250) {
    points.push(row);
    panelCounts.set(key, count + 1);
  }
}

const plot = wb.worksheets.add('复现图');
plot.showGridLines = false;
plot.getRange('A1:H1').merge();
plot.getRange('A1').values = [['老师图复现：RIE / NIE / CIE 的 SHAP 交互图']];
plot.getRange('A1:H1').format = { font: { name: 'Arial', size: 16, bold: true, color: '#1F2937' } };
plot.getRange('A2:H5').values = [
  ['数据文件', '数据_20260813_原始.xlsx', '', '', '目标变量', info.target, '', ''],
  ['模型', 'XGBClassifier', '', '', '样本数', info.rows_used, '', ''],
  ['训练 / 测试', `${info.train_rows} / ${info.test_rows}`, '', '', '特征', info.features.join(', '), '', ''],
  ['分组图例', 'RF: East / West / Central；SOE: Non-SOE / SOE；HPF: Non-HPF / HPF', '', '', '说明', 'SHAP 值由固定的教师笔记本参数重训得到；“SHAP数据”页为每个面板最多 250 个点的审计抽样，完整点表另存为 CSV。', '', ''],
];
plot.getRange('A2:A5').format.font = { name: 'Arial', size: 10, bold: true, color: '#374151' };
plot.getRange('E2:E5').format.font = { name: 'Arial', size: 10, bold: true, color: '#374151' };
plot.getRange('B2:H5').format.font = { name: 'Arial', size: 10, color: '#374151' };
plot.getRange('A2:H5').format.wrapText = true;
plot.getRange('A2:H5').format.verticalAlignment = 'center';
plot.getRange('A2:H5').format.borders = { preset: 'outside', style: 'thin', color: '#D1D5DB' };
plot.getRange('A:A').format.columnWidth = 16;
plot.getRange('B:B').format.columnWidth = 28;
plot.getRange('C:D').format.columnWidth = 3;
plot.getRange('E:E').format.columnWidth = 14;
plot.getRange('F:H').format.columnWidth = 24;
plot.getRange('2:5').format.rowHeight = 26;
const plotPng = await fs.readFile(previewPath);
const dataUrl = `data:image/png;base64,${plotPng.toString('base64')}`;
plot.images.add({ dataUrl, anchor: { from: { row: 6, col: 0 }, extent: { widthPx: 1500, heightPx: 1185 } } });

const reference = wb.worksheets.add('老师参考图');
reference.showGridLines = false;
reference.getRange('A1:H1').merge();
reference.getRange('A1').values = [['老师原始参考图（用于对照）']];
reference.getRange('A1:H1').format = { font: { name: 'Arial', size: 16, bold: true, color: '#1F2937' } };
reference.getRange('A2:H2').merge();
reference.getRange('A2').values = [['该页保留截图中的 3×3 SHAP 交互图；“复现图”页是用当前 xlsx 重新训练后的结果。']];
reference.getRange('A2:H2').format = { font: { name: 'Arial', size: 10, color: '#4B5563' }, wrapText: true };
const referencePng = await fs.readFile(referencePath);
reference.images.add({ dataUrl: `data:image/png;base64,${referencePng.toString('base64')}`, anchor: { from: { row: 3, col: 0 }, extent: { widthPx: 1500, heightPx: 1156 } } });

const dataSheet = wb.worksheets.add('SHAP数据');
dataSheet.showGridLines = false;
dataSheet.getRange('A1:G1').values = [header];
dataSheet.getRange('A1:G1').format = { fill: '#1F4E78', font: { name: 'Arial', size: 10, bold: true, color: '#FFFFFF' }, verticalAlignment: 'center' };
dataSheet.getRangeByIndexes(1, 0, points.length, 7).values = points;
dataSheet.getRange(`A2:A${points.length + 1}`).format.numberFormat = '0';
dataSheet.getRange(`D2:D${points.length + 1}`).format.numberFormat = '0.0000';
dataSheet.getRange(`E2:E${points.length + 1}`).format.numberFormat = '0';
dataSheet.getRange(`F2:F${points.length + 1}`).format.numberFormat = '0.0000';
dataSheet.getRange(`G2:G${points.length + 1}`).format.numberFormat = '0';
dataSheet.getRange('A:G').format.font = { name: 'Arial', size: 9, color: '#111827' };
dataSheet.getRange('A:A').format.columnWidth = 12;
dataSheet.getRange('B:C').format.columnWidth = 18;
dataSheet.getRange('D:F').format.columnWidth = 16;
dataSheet.getRange('G:G').format.columnWidth = 10;
dataSheet.freezePanes.freezeRows(1);

// The exact teacher-style figure is embedded on “复现图”.  Native scatter
// charts are intentionally optional: the artifact runtime can abort while
// serializing many scatter points, so keep the workbook export deterministic
// and retain every point in the auditable SHAP数据 table.
// The editable chart sheet can exhaust the artifact runtime on this large
// workbook. Keep the compact audit table and the embedded reference/repro
// images in the exported workbook; the full CSV remains alongside it.
const includeNativeCharts = false;
if (includeNativeCharts) {
  const charts = wb.worksheets.add('交互图表');
  charts.showGridLines = false;
  charts.getRange('A1').values = [['可编辑散点图：每个面板对应一个主变量和分组变量']];
  charts.getRange('A2:D2').values = [['数据来源', 'SHAP数据', '', '零线未单独绘制；需要精确排版时请优先参考“复现图”页的 PNG 预览。']];
  charts.getRange('A1:AC1').merge();
  charts.getRange('A1:AC1').format = { font: { name: 'Arial', size: 14, bold: true, color: '#1F2937' } };
  charts.getRange('A2:D2').format = { font: { name: 'Arial', size: 10, color: '#4B5563' } };

const mainVars = ['RIE', 'NIE', 'CIE'];
const groupDefs = [
  { name: 'RF', labels: { 0: 'East', 1: 'West', 2: 'Central' }, colors: ['#4F7FF0', '#FF6B6B', '#B54ED1'] },
  { name: 'SOE', labels: { 0: 'Non-SOE', 1: 'SOE' }, colors: ['#4F7FF0', '#FF6B6B'] },
  { name: 'HPF', labels: { 0: 'Non-HPF', 1: 'HPF' }, colors: ['#4F7FF0', '#FF6B6B'] },
];
const panelRows = new Map();
for (const row of points) {
  const key = `${row[1]}|${row[2]}`;
  if (!panelRows.has(key)) panelRows.set(key, []);
  panelRows.get(key).push(row);
}
for (let r = 0; r < groupDefs.length; r++) {
  const g = groupDefs[r];
  for (let c = 0; c < mainVars.length; c++) {
    const main = mainVars[c];
    const rows = panelRows.get(`${main}|${g.name}`) || [];
    const series = [];
    for (let gi = 0; gi < g.colors.length; gi++) {
      const xValues = [];
      const values = [];
      const categoryRows = rows.filter(row => Number(row[4]) === gi);
      // Keep the native chart payload small enough for reliable xlsx export;
      // the complete, auditable point table remains on the SHAP数据 sheet.
      const step = Math.max(1, Math.ceil(categoryRows.length / 25));
      categoryRows.forEach((row, idx) => {
        if (idx % step === 0) { xValues.push(row[3]); values.push(row[5]); }
      });
      series.push({ name: g.labels[gi], xValues, values, fill: { type: 'solid', color: g.colors[gi] }, line: { fill: g.colors[gi], style: 'solid', width: 1 } });
    }
    const chart = charts.charts.add('scatter', {
      title: `${main} × ${g.name}`,
      titleTextStyle: { typeface: 'Arial', fontSize: 12, bold: true },
      series,
      hasLegend: true,
      legend: { position: 'top', textStyle: { typeface: 'Arial', fontSize: 9 } },
      dataLabels: { showValue: false },
      from: { row: 3 + r * 17, col: c * 9 },
      extent: { widthPx: 490, heightPx: 300 },
    });
    chart.xAxis = { title: { text: main }, textStyle: { typeface: 'Arial', fontSize: 9 }, numberFormatCode: '0.00', numberFormatSourceLinked: false };
    chart.yAxis = { title: { text: 'SHAP interaction value' }, textStyle: { typeface: 'Arial', fontSize: 9 }, numberFormatCode: '0.00', numberFormatSourceLinked: false };
  }
}
}

wb.recalculate();
const check1 = await wb.inspect({ kind: 'table', sheetId: 'SHAP数据', range: 'A1:G6', include: 'values,formulas', tableMaxRows: 6, tableMaxCols: 7, maxChars: 4000 });
console.log(check1.ndjson);
if (includeNativeCharts) {
  const drawings = await wb.inspect({ kind: 'drawing', sheetId: '交互图表', maxChars: 8000 });
  console.log(drawings.ndjson);
}
const errors = await wb.inspect({ kind: 'match', searchTerm: '#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!', options: { useRegex: true, maxResults: 100 }, summary: 'final formula error scan' });
console.log(errors.ndjson);
const output = await SpreadsheetFile.exportXlsx(wb);
await output.save(outPath);
await fs.copyFile(previewPath, path.join(outDir, '复现图_GW_SHAP六特征.png'));
await fs.copyFile(pointsPath, path.join(outDir, 'SHAP交互点_完整.csv'));
console.log('saved', outPath);
