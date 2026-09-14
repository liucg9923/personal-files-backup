# Bilibili Study Mode

这个文件夹里是一套本地“B站学习模式”。默认方案不用安装浏览器扩展，而是用 Playwright 启动一个专用 Chrome/Edge 学习窗口，并自动注入页面净化脚本。`extension/` 里仍保留了可手动加载的扩展版本。

## 推荐用法

最简单：点击 Dock 里的“B站学习模式”，它对应的是：

```text
/Users/liucg/Applications/B站学习模式.app
```

备用入口是双击这个文件夹里的：

```text
/Users/liucg/Downloads/个人/杂项事务/bilibili-study-mode/launch-bilibili-study-mode-detached.command
```

它会自动启动专用 Chrome 学习窗口。

如果想看终端输出，可以双击：

```text
/Users/liucg/Downloads/个人/杂项事务/bilibili-study-mode/launch-bilibili-study-mode.command
```

它会用一个独立浏览器配置启动 B 站，不影响你平时的 Chrome/Edge。第一次使用这个独立配置时，如果 B 站课程需要登录，可以在这个窗口里登录一次。

启动后会同时出现一个终端窗口。保持它打开；关闭学习浏览器后终端里的控制器会自动退出。

## 它会做什么

- 打开 B 站首页时，直接显示“学习入口”，不显示推荐页。
- 拦截热门、排行、动态、直播和主要娱乐分区。
- 搜索页默认只允许包含学习关键词的搜索。
- 视频页保留播放器、标题和分集/合集，隐藏相关推荐、广告卡片、评论区和弹幕输入区域。
- 右下角提供一个小搜索框，方便只搜课程。

## 调整关键词和入口

自动版请直接编辑：

```text
/Users/liucg/Downloads/个人/杂项事务/bilibili-study-mode/config.json
```

扩展手动加载版可以在学习模式窗口右下角点“设”。可以修改：

- 关键词白名单
- 首页学习入口
- 是否隐藏评论
- 是否隐藏弹幕
- 是否隐藏顶部频道导航

默认关键词偏向计算机网络和 408：`计算机网络`、`计网`、`王道`、`408`、`谢希仁`、`湖科大`、`TCP`、`DNS`、`网络层` 等。

## 手动安装到日常 Chrome

如果你想让普通 Chrome 也一直生效：

1. 打开 `chrome://extensions/`
2. 打开右上角“开发者模式”
3. 点击“加载已解压的扩展程序”
4. 选择：

```text
/Users/liucg/Downloads/个人/杂项事务/bilibili-study-mode/extension
```

这个手动安装方式更方便，但也更容易被自己关闭。Chrome 137 之后官方品牌版移除了 `--load-extension` 自动加载能力，所以真正要自动化学习时，优先用启动脚本。

## 失效时怎么修

B 站页面结构会变。如果未来有推荐块漏出来，通常只需要补 CSS 选择器：

```text
/Users/liucg/Downloads/个人/杂项事务/bilibili-study-mode/extension/content.css
```

改完后在 `chrome://extensions/` 点刷新扩展，或关闭学习模式窗口再重新运行启动脚本。
