import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { finalizePresentation } from "/Users/liucg/.codex/plugins/cache/openai-primary-runtime/presentations/26.1112.11011/skills/presentations/container_tools/artifact_tool_utils.mjs";
const root=fileURLToPath(new URL(".",import.meta.url));
const skill="/Users/liucg/.codex/plugins/cache/openai-primary-runtime/presentations/26.1112.11011/skills/presentations";
const tableOwners=[3,5,6,7,11,12,13,15,17,18,19];
const out=path.join(root,"output/探究编译器与大模型对于语义保持的能力差距_受控实验更新版_v2.pptx");
const result=await finalizePresentation({
 workspaceDir:root,candidatePath:path.join(root,"candidate-v2.pptx"),finalPath:out,
 pythonExecutable:"/Users/liucg/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3",
 integrityValidatorPath:path.join(skill,"container_tools/inspect_presentation_package_integrity.py"),
 layoutValidatorPath:path.join(skill,"container_tools/inspect_presentation_layout_geometry.py"),
 layoutArgs:["--expected-slide-size-emu","12192000,6858000","--expected-slide-count","20","--validate-bullet-geometry","--validate-heading-fit",...tableOwners.flatMap(n=>["--require-native-table-slide",String(n)])],
 requiredNativeTableOwnerSlides:tableOwners,
 requiredNativeChartOwnerSlides:[8,9],
 nativeChartTargetApplication:"portable",
 materializeLiteralChartWorkbooks:true,
 fontPolicy:{basis:"design",families:["Arial","Menlo"]},
 verifyArtifactToolImport:true,
 receiptPath:path.join(root,"validation-receipt-v2.json")
});
console.log(JSON.stringify(result));

