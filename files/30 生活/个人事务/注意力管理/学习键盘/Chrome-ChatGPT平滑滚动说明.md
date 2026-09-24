# Chrome / ChatGPT 平滑滚动

> 后续需求：用户改为希望所有网站使用同样的四方向平滑滚动。最新待应用方案请看 [全网站配置说明](Vimium-C全网站平滑滚动说明.md)；本页保留 ChatGPT 单站点方案和测试记录。

状态：用户应用首版后出现 `"<v" has not been mapped`。已确认原虚拟键名 `<v-chatgpt-j>` / `<v-original-j>` 的额外连字符不符合当前 2.12.2 的 runKey 解析规则；首个解析片段为 `<v`。已将配置文件四个方向统一改为官方示例形式 `<v-j1>` / `<v-j0>` 等，用户已确认重新保存；已在当前 ChatGPT 对话完成四方向短按与输入框聚焦验证，报错消失。浏览器工具拒绝访问扩展设置页，未通过其他通道绕过。

修复范围：仅替换八个内部虚拟键名称（每个名称的引用与定义一并修改），保持原平滑滚动参数和 i / gi 行为。

## 应用

在已打开的 Vimium C 设置页中，用同目录 Chrome-ChatGPT平滑滚动-待应用.txt 的全部内容替换上一版自定义快捷键配置，然后按 Control+Enter 保存。文件已保留 map i focusInput、map gi enterInsertMode；若自行增加过其他映射，应保留新增内容。

用户已确认保存 ChatGPT 单站点 14 像素版本，并反馈“速度和流畅度合适”。目前最新待应用的是全网站 14 像素方案，尚未确认保存。

不需要改变页面滚动速度的全局 100 / 120 数值。本方案利用站点条件只改变 chatgpt.com 的 h/j/k/l：采用 scrollPx 系列命令，基础距离 12 CSS 像素，smooth=true 开启帧动画，wait=0 取消首次滚动后的等待。12 像素是命令基础距离，不是每一帧移动距离。

Vimium C 有自身的滚动速度校准和最短动画行为，不能保证与 WPS 的恒速计时器完全一致，也不能在试用前保证松手立即停止或无不适。保留 i=focusInput 和 gi=enterInsertMode；只在普通阅读模式响应字母，不设置输入模式映射。

## 实测结果（2026-09-20）

- 对照当前安装的 Vimium C 2.12.2 runKey 解析表达式：旧名称确实先解析为 `<v`；新版八个虚拟键引用均可完整解析且有对应定义。
- 当前 ChatGPT 对话：k 将纵向滚动位置从 40473 改为 40461，j 恢复 40473，均未出现映射错误。
- 当前答案的宽公式：l 将横向滚动位置从 0 改为 12，h 恢复 0，均未出现映射错误。
- i 聚焦 prompt-textarea，Esc 返回网页阅读状态；原有未发送草稿前后完全一致，没有发送消息。
- 以上属于短按功能验证。实体键盘试用后，用户反馈“稍微有点慢，稍微快一点更好，但是要保证不会跳跃，不会那种波动很大”。已准备将四方向基础距离由 12 调为 14 CSS 像素，保持 smooth=true、wait=0；用户随后确认已保存 14 版本，且速度和流畅度合适。不能把参数增幅等同于实测长按速度增幅。

普通文字没有横向溢出时，h/l 不移动属于正常边界。宽公式、代码块或表格可先点击其内容，再用 h/l 横向阅读。

## 恢复

自定义快捷键恢复为本次读取到的原两行即可，完整原文备份在本目录 backup-before-chrome-smooth-* 内。

## 依据

- https://github.com/gdh1995/vimium-c/wiki/Map-a-key-to-different-commands-on-different-websites
- https://github.com/gdh1995/vimium-c/issues/518
- 当前安装的 2.12.2 background/key_mappings.js 与 content/vimium-c.js，确认 scrollPx 命令和 wait、smooth 参数。
