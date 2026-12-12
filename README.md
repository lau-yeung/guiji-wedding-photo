# 双人婚纱照 · 10 个系列，60 套构图

一张日常合照，或两张清晰的单人照。挑一个系列，换六种姿势，也可以让同一对新人分别试穿白纱、金线旗袍和粉色礼服。

[直接看 60 条中文提示词](PROMPTS.md)　·　[下载选片册与 Skill](https://github.com/10291124jcjc-dotcom/guiji-wedding-photo/releases/latest/download/guiji-wedding-photo.zip)　·　[安装方法](#install)

<p align="center">
  <img src="assets/reference.png" alt="ImageGen 虚构的成年情侣生活合照，十张样片都使用这一张人物参考" width="48%">
</p>
<p align="center">同一张虚构情侣合照，十种婚纱照风格</p>

<details>
<summary>查看生成这张虚构生活照的提示词</summary>

请生成一张独立、自然的手机生活合照，作为展示婚纱照生成流程前的原始人物参考。两位完全虚构、具有个人辨识度的中国成年情侣，二十七到三十岁，左边的女生脸呈柔和的短鹅蛋形，清亮内双杏眼，鼻尖小巧，右侧眼下有一粒极小的浅褐泪痣，深棕长发自然披下，一侧别在耳后，穿燕麦色针织圆领衫，露齿浅笑。右边男生稍高，黑色短发自然偏分，眉毛偏浓且平直，眼型细长，脸型略方，下巴干净，没戴眼镜，穿褪色的藏蓝色休闲衬衣内搭白T恤，闭嘴微笑。两人亲近地并排坐在白天的咖啡馆窗边，几乎正脸看向镜头，肩膀靠着，头顶留白，五官清楚，脸互不遮挡，两张脸大小相近，胸口以上肖像构图，横向3:2，眼平拍摄。散射窗光，真实的毛孔与细小表情纹，背景里有暖木色、白墙和绿植。朋友帮忙用手机随手抓拍的生活感，未经磨皮，绝非影楼婚纱照。只有这两个人，没有文字、边框、日期、水印或拼图。

</details>

| 01 韩系极简 | 02 中式喜嫁 |
| --- | --- |
| [![黑沙发主纱](assets/01.png)](PROMPTS.md#look-01) | [![金线双人坐像](assets/02.png)](PROMPTS.md#look-02) |
| **03 法式复古** | **04 海边日落** |
| [![琴房双人像](assets/03.png)](PROMPTS.md#look-03) | [![潮线合影](assets/04.png)](PROMPTS.md#look-04) |
| **05 森系草坪** | **06 高级黑白** |
| [![花径肖像](assets/05.png)](PROMPTS.md#look-05) | [![双人封面](assets/06.png)](PROMPTS.md#look-06) |
| **07 复古油画** | **08 城市夜景** |
| [![替你戴上花冠](assets/07.png)](PROMPTS.md#look-07) | [![灯下散场](assets/08.png)](PROMPTS.md#look-08) |
| **09 雪山旅拍** | **10 电影纪实** |
| [![雪山之间](assets/09.png)](PROMPTS.md#look-09) | [![出发以前](assets/10.png)](PROMPTS.md#look-10) |

每张样片都用内置 ImageGen 单独生成。点图能找到这一系列的提示词。每个系列只为第一套构图做了样片，另外五套提供文字方案。样片用于挑风格，实际生成时请核对两个人的长相、动作、手指和衣服细节。

实测中，09 雪山旅拍取景偏近，画面下缘约到髋部。10 电影纪实则比预设的膝上构图更宽，带到了鞋和皮箱。对裁切有要求时，生成前写清下缘落点和必须入镜的物品。两张单人照模式已检查提示词中的身份顺序，以上样片均使用合照。

## 只想做照片

1. 下载并完整解压上面的 ZIP，在文件夹里打开 `index.html`。用手机也可以直接浏览 [提示词合集](PROMPTS.md)。
2. 点喜欢的样片，选构图、照片类型和画幅。默认 A 穿婚纱或旗袍，B 穿西装。合照按看图人的左、右分配，单人照按上传顺序分配。如果放反了，勾选互换。
3. 复制一条完整提示词，连同自己有权使用的人物照片一起发给 ImageGen。换姿势时继续附上最初的人物照。整组下载得到六条文本，逐条生成，一条对应一张。

选片册在本地运行，无须上传照片或填写密钥。实际出图由所选生图工具完成，使用额度由该工具决定。

<a id="install"></a>

## 在 Codex 里用

将解压得到的 `guiji-wedding-photo` 文件夹放入 `~/.codex/skills/`，Windows 默认在 `%USERPROFILE%\.codex\skills\` 下。确认该文件夹里直接能看到 `SKILL.md`，再开新对话。也可把下面一句发给 Codex。

> 请安装 https://github.com/10291124jcjc-dotcom/guiji-wedding-photo 仓库根目录的 Skill。

上传照片后，试试这样说。

> 用 $guiji-wedding-photo 把这张合照做成 02-1 中式喜嫁，左边穿金色旗袍，右边穿黑色礼服。先出一张。

> 用 $guiji-wedding-photo 做 01-1、04-2 和 07-1。第 1 张是穿西装的人，第 2 张穿婚纱。每套单独出图，保留两人的眼镜。

> 用 $guiji-wedding-photo 把整个 03 法式复古系列写成 3:4 构图，只导出六条提示词。

## 扩展模板

命令行只需 Python 3.9+ 标准库。脚本不读取照片，也不会调用生图服务。以下命令从仓库根目录运行。

```sh
python scripts/wedding.py --list
python scripts/wedding.py 02-1 --input pair
python scripts/wedding.py 01-1 04-2 07-1 --input singles --swap --ratio 3:4
python scripts/wedding.py 03 --out french.txt
python scripts/wedding.py all --json --out prompts.json
```

用 `--a` 或 `--b` 能替换一方的整套造型。换装后检查对应姿势里的裙摆、发饰和道具是否仍然适合。改动 [系列数据](references/) 或 [公共指令](scripts/wedding.py) 后，运行 `python scripts/build.py` 更新图册与合集，再用 `python scripts/build.py --check` 核对。

代码与原创提示词模板使用 [MIT 许可](LICENSE)。仓库中的人物参考及样片为 AI 生成的演示素材，不含真人客户原图。请将个人照片和交付文件保存在公开仓库以外。
