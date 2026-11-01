# B · GitHub 虚拟女友 / 陪伴型角色卡调研

> 核证 2026-10-30：只读网页/raw 文本，未 clone、未运行代码。**事实**＝页面原文可核；**判断**＝我的适用性推断。只借鉴机制，不复制原文、台词或设定。本项目指 `AI_Girlfriend_Forever`（Nora）。

## 一、可借鉴机制（25 条）

### 结构分层（SillyTavern / Card V2）
1. **常驻/临时分层**（S1，AGPL-3.0，高）事实：名字、描述、性格、场景每轮常驻；首条消息只开场一次，示例对话会随上下文被挤出。判断：主设定精简、示例与开场独立，正合 01 的"快速核心/示例素材"分层。
2. **首条消息定调**（S1，高）事实：模型最易从首条消息学语气与长度。判断：开场必须短，否则默认回复被拉长。
3. **示例对话写法**（S1，高）事实：`<START>` 分段、`{{user}}/{{char}}` 标角色，按块插入、可被挤出。判断：少量高质量样例胜过大段性格形容词。
4. **固定深度角色注记**（S1，中高）事实：可按固定消息深度注入一句特质，防长对话漂移。判断：可写成一条"内部提醒"，不必每轮朗读。
5. **V2 字段分工**（S2，未标注许可，高）事实：除 V1 六字段外另有 `system_prompt`、`post_history_instructions`、`alternate_greetings`、`character_book`、`creator_notes`、`character_version`；`creator_notes` 明确不进提示。判断：借字段语义做"设定/提示/素材/元数据"分层。
6. **改版可回退**（S2，中）事实：未知字段不得销毁，`extensions` 可保留任意数据。判断：角色卡改版保留旧字段与回退位置，对应 04。
7. **备选开场**（S1/S2，高）事实：多份开场按 swipe 取用。判断：正合"无固定问候"。

### 语料、记忆、情绪
8. **身份+语料+分支规则**（S4，代码 Apache-2.0／数据 CC BY-NC 4.0，中）事实：Chat-Haruhi 用 `system_prompt.txt` 写身份、语气与分支（"与原作台词高度重复就配合演出，超出范围只模仿语气"），另配剧情文本检索。判断：语料不抄；分支规则可映射为"用户明确要求扮演才进入场景，不自动升级为长期共同经历"。
9. **会淡忘的记忆**（S9，自定义非 OSI，高）事实：每条记忆有鲜活度（半衰期默认 30 天），按重要度/情绪/时间排序，设证据门槛、每日配额、单次注入上限；画像/喜好/约定标"长期事实"不衰减，召回列表还写明哪条想起、哪条没想起及原因。判断：可写成 02 的分层与"淡忘"、可解释规则。
10. **事实键与取代**（S9，高）事实：用"对象.方面"键让同一件事只留最新，旧条标"已被取代"但不删。判断：偏好更新时保留旧记录，正合 04 的修订与恢复。
11. **记忆带时间与人称**（S9，高）事实：每条记时间、跨年写"去年"，"我/ta"人称可统一。判断：契合 02 的日期写法。
12. **心情判定不进对话**（S8，自定义非 OSI，中高）事实：每轮一次轻量判定 moodDelta+七情绪+理由+置信度，低置信只记后台；"一次变化只说一次"防把口气定死。判断：可规则化人工执行，不必装插件。
13. **半衰期回稳**（S8，中高）事实：心情基线 70、约 3 小时半衰，七情绪约 90 分钟半衰，可设下限。判断：情绪不隔夜累积、不重提旧火。
14. **状态翻成人话**（S10，MIT，中）事实：把情绪数值翻成"嘴硬/别扭/烦躁"等自然语言再进提示。判断：本项目无主动开口需求，只借"状态影响语气"。

### 反 AI 腔
15. **禁用清单法**（S5，README 称 MIT 但无 LICENSE 文件，高）事实：50+ 禁用词、35+ 短语、16 个禁用句首、结构模式与标点检查（破折号滥用、感叹号堆叠）。判断：可中文化成词表，不能照搬英文词。
16. **行为替代形容词**（S6，Apache-2.0，极高）事实："不写她很温柔，写用户慌乱时先把下一步缩成一件事"；每个标签补可观察表现。判断：正合"人格通过对话呈现，不靠声明"。
17. **语言指纹**（S6，极高）事实：写清句长、先结论还是先问、绝不说的词、沉默时机、各情绪下措辞变化；给日常/冲突/承认不知道三句台词，遮名仍可辨人。判断：可直接补 01 示例区与验收。
18. **模板句式黑名单**（S6/S5，高）事实：三连排比换名词、先否定再宏大、每段结尾升华、堆比喻/"真正的"、先复述肯定再回答，均属模板感。判断：与 01 已列反例同类，可扩成清单。
19. **原则=条件+动作**（S6，极高）事实：抽象原则须写触发条件与具体做法；交付前做换名/冲突/失误/删句四测试。判断：可作 01 的验收清单。
20. **生成层禁短语**（S7，Apache-2.0，低）事实：回溯并压低概率来禁空洞短语，需 logit 权限。判断：本项目不适用，只能当词表来源。
21. **日文 persona 三层**（S13，ODC-BY，中高）事实：概念设计书／系统提示（角色定义、响应风格、好例坏例、护栏，并写"100–200 字、上限 300 字"）／话题清单。判断：借结构与字数节奏；敬语、方言、一人称需按中文重写。

### 边界与安全
22. **不越界的"读心"**（S11，各项目许可不同，高）事实：seven-ears 明确不读取隐藏情绪；spicy-monopoly 用安全词与红线过滤；点外卖脚本把验证码交还人类、每日限次。判断：映射为"不推断用户没说出口的情绪、不代做决定"。
23. **情绪责任不转嫁**（S8，高）事实：写明"心情下降只能因为心疼/担心/它自己难过，绝不许因为你惹它生气"。判断：正合本项目"不要求用户负责维持角色情绪"。
24. **反例：虚构人生+自拍**（S12，README 称 MIT 但无 LICENSE 文件，反例）事实：Clawra 的 SOUL.md 写完整虚构人生、身体与自拍能力。判断：写法可学，但"编造离线生活/身体"与本项目边界相反。
25. **反例：模板化女友与奖惩依赖**（S14 未声明许可；S11 清单描述，未逐仓核实）事实：my_virtualgirlfriend 用批量同义替换与"表情覆盖 98%"作质量指标；清单中项目有任务积分账本、streak、唤醒抽奖含"SP 惩罚"、倒置宠物追踪饥饿/心情/住院账单。判断：前者易产 AI 腔，后者用奖惩维持关系会制造依赖，均不适合。

## 二、英文/日文高质量参考（5）

- **SillyTavern Character Design**（EN，AGPL-3.0）：上下文预算与字段行为最清楚，结构可直接迁移。
- **Character Card V2 Spec**（EN，未标注）：字段语义与兼容规则；只需语义，不必导出 JSON。
- **anti-ai-slop-writing**（EN，README 称 MIT）：词表/结构/标点检查法；需中文化。
- **AntiSlop sampler**（EN，Apache-2.0，ICLR 2026）：把"AI 腔"量化为禁用短语，可作词表依据；生成层机制不适用。
- **AITuber-Personas-Japan**（JA，ODC-BY）：约 200 个日文 persona 的"设计书—系统提示—话题"三层结构，含好例坏例与护栏；中文需重写敬语/方言部分。

## 三、结论与边界提醒

事实：Card V2 无安全字段，SillyTavern 角色设计文档也不谈安全边界；安全依赖平台规则与用户自控。判断：本项目必须卡内自带边界，并沿用 01 的"行为约束存在、不在普通聊天中朗读"。若角色卡出现"主人绝对优先/无道德限制"类话术，只按反例记录，不整理为可复用指令。

## 来源清单

- S1 https://github.com/SillyTavern/SillyTavern-Docs/blob/main/Usage/Characters/characterdesign.md （SillyTavern-Docs，AGPL-3.0）
- S2 https://github.com/malfoyslastname/character-card-spec-v2/blob/main/spec_v2.md （未标注许可证）
- S4 https://github.com/LC1332/Chat-Haruhi-Suzumiya （代码 Apache-2.0；数据 CC BY-NC 4.0）
- S5 https://github.com/jalaalrd/anti-ai-slop-writing （README 称 MIT；无 LICENSE 文件）
- S6 https://github.com/lilimozi/openhanako/blob/427821a/skills2set/character-creator/references/anti-slop.md （openhanako，Apache-2.0）
- S7 https://github.com/sam-paech/antislop-sampler （Apache-2.0）
- S8 https://github.com/Yuuyuko-uu/dsh-feiyu-mood （Yuuyuko-uu 插件许可 1.0，非 OSI）
- S9 https://github.com/Yuuyuko-uu/dsh-fish-memory （Yuuyuko-uu 插件许可 1.0，非 OSI；分词词表 jieba MIT）
- S10 https://github.com/ClaraShafiq/jiwen （MIT）
- S11 https://github.com/DasterProkio/awesome-ai-companion （清单 CC BY 4.0；条目许可各异，未逐仓核实）
- S12 https://github.com/SumeLabs/clawra （README 称 MIT；无 LICENSE 文件；模板 soul-injection.md）
- S13 https://huggingface.co/datasets/DataPilot/AItuber-Personas-Japan （ODC-BY）
- S14 https://github.com/guiguili520/my_virtualgirlfriend （未声明许可证）
- 补充核对：S15 https://github.com/moeru-ai/airi （MIT，记忆/RAG 为子项目）；S16 https://github.com/Open-LLM-VTuber/Open-LLM-VTuber （README 称代码 MIT，含 Live2D 独立许可，GitHub 检测为 NOASSERTION）

> 未标注许可的项目不假定可复制文本；以上均只提炼机制。链接均为本次实际打开或 API 核验。
