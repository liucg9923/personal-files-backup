import fs from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { PresentationFile } from '@oai/artifact-tool';

const SKILL_DIR = '/Users/liucg/.codex/plugins/cache/openai-primary-runtime/presentations/26.1017.22136/skills/presentations';
const workspaceDir = '/Users/liucg/我的文件/10 学习/课程/编译原理';
const candidatePath = '/Users/liucg/我的文件/10 学习/课程/编译原理/.codex-build/ai-compiler-ppt-v1/draft.pptx';
const FINAL_PPTX = '/Users/liucg/我的文件/10 学习/课程/编译原理/AI与编译器小组汇报/输出/AI与编译器_课堂展示版_2026-10.pptx';
const stagingDir = '/Users/liucg/我的文件/10 学习/课程/编译原理/.codex-build/ai-compiler-ppt-v1/finalizer';
await fs.mkdir(stagingDir, { recursive: true });
await fs.mkdir(path.dirname(FINAL_PPTX), { recursive: true });
const { finalizePresentation } = await import(pathToFileURL(path.join(SKILL_DIR, 'container_tools/artifact_tool_utils.mjs')).href);
const result = await finalizePresentation({
  workspaceDir,
  candidatePath,
  finalPath: FINAL_PPTX,
  pythonExecutable: '/Users/liucg/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3',
  integrityValidatorPath: path.join(SKILL_DIR, 'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath: path.join(SKILL_DIR, 'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs: ['--expected-slide-size-emu', '12192000,6858000', '--validate-bullet-geometry', '--validate-heading-fit'],
  requiredNativeTableOwnerSlides: [],
  requirements: { explicitTotalSlideCount: 14, requiredNativeTableOwnerSlides: [], requiredNativeChartOwnerSlides: [] },
  fontPolicy: { basis: 'design', families: ['Aptos'], scriptFonts: { ea: 'Aptos' } },
  verifyArtifactToolImport: true,
  receiptPath: path.join(stagingDir, 'AI与编译器_课堂展示版_2026-10.validation.json'),
});
console.log(JSON.stringify(result, null, 2));
