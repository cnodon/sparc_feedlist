# SPARC Feed List

SPARC Home 的订阅来源目录，供手机与桌面 Feed 使用。目录保存来源元数据和公开链接。

- [来源清单](home-feed-catalog.json) 由 RSS、官网和微信公众号组成。保留各来源的稳定 `id`，以兼容已保存的订阅选择。
- [来源维护](skills/sparc-feedlist-maintainer/SKILL.md) 说明如何查找、核对并更新来源。
- [文章读取](skills/article-reader-pkr/SKILL.md) 提供 RSS、栏目和文章的读取方法。

## 主题分类

清单按 `topic` 分组，包括国际新闻、科技与创业、AI 与应用、消费科技与数字生活、硬件与工程。`kind` 表示订阅形式。

| 来源 | 分类 | 主要内容 | 订阅与参考 |
| --- | --- | --- | --- |
| 爱范儿 | 消费科技与数字生活 | AI 眼镜、随身设备、新品体验 | [RSS](https://www.ifanr.com/feed) · [官方订阅说明](https://www.ifanr.com/social-link) |
| CNX Software | 硬件与工程 | AI 迷你主机、开发板和边缘 AI 加速器，含规格、拆解和实测 | [RSS](https://www.cnx-software.com/feed/) · [KAMRUI 迷你主机评测](https://www.cnx-software.com/2026/12/17/kamrui-g2-pro-amd-ryzen-9-270-ai-mini-pc-review-part-1-specs-unboxing-teardown-and-first-boot/) |
| Tom’s Hardware | 硬件与工程 | GPU、显存、工作站及本地推理硬件，也覆盖一般 PC 新闻 | [RSS](https://www.tomshardware.com/feeds.xml) · [新闻栏目](https://www.tomshardware.com/news) |

## 更新

编辑 `home-feed-catalog.json` 后运行 `python3 scripts/check_catalog.py`。GitHub 会在推送和 PR 时运行同一项格式检查。来源变更时仍需实际核对对应订阅或公开索引，格式检查无需联网。

应用接入时，从此仓库选定提交，将清单同步至 SPARC 应用仓库中的 `harness/plugins/sparc/src/home-feed-catalog.json`，再按应用的流程验证和交付。手机和桌面当前都使用应用源码内的副本。发布不受远端列表临时变更影响。
