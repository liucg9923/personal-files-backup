# Chrome / ChatGPT 平滑滚动（待用户应用）

状态：配置已生成，尚未保存到扩展，尚未进行实际滚动验证。浏览器工具拒绝访问 chrome-extension:// 设置页；未改用其他通道绕过。

## 应用

已打开的 Vimium C 设置页中，“自定义快捷键”原有两行：map i focusInput、map gi enterInsertMode。用同目录 Chrome-ChatGPT平滑滚动-待应用.txt 的全部内容替换，然后按 Control+Enter 保存。若期间自行增加了其他映射，应保留新增内容，不要覆盖。

不需要改变页面滚动速度的全局 100 / 120 数值。本方案利用站点条件只改变 chatgpt.com 的 h/j/k/l：采用 scrollPx 系列命令，基础距离 12 CSS 像素，smooth=true 开启帧动画，wait=0 取消首次滚动后的等待。12 像素是命令基础距离，不是每一帧移动距离。

Vimium C 有自身的滚动速度校准和最短动画行为，不能保证与 WPS 的恒速计时器完全一致，也不能在试用前保证松手立即停止或无不适。保留 i=focusInput 和 gi=enterInsertMode；只在普通阅读模式响应字母，不设置输入模式映射。

## 待验证

返回已有 ChatGPT 标签；保持原草稿，不刷新、不发送。输入框外试 j/k，确认正文平滑移动和松手停稳；选中可横向滚动的宽公式、代码块或表格后试 h/l。普通文字没有横向溢出时左右不动属于正常边界。输入框中确认字母保持文字输入，并恢复试打文字。

## 恢复

自定义快捷键恢复为本次读取到的原两行即可，完整原文备份在本目录 backup-before-chrome-smooth-* 内。

## 依据

- https://github.com/gdh1995/vimium-c/wiki/Map-a-key-to-different-commands-on-different-websites
- https://github.com/gdh1995/vimium-c/issues/518
- 当前安装的 2.12.2 background/key_mappings.js 与 content/vimium-c.js，确认 scrollPx 命令和 wait、smooth 参数。
