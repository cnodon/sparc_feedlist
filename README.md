# SPARC Feed List

SPARC Home 的订阅来源目录。首版来自手机与桌面 Feed 共用的来源清单，含 17 项，可用于新增、核对和下线订阅源。目录保存来源元数据和公开链接。

- [来源清单](home-feed-catalog.json) 由 RSS、官网和微信公众号组成。保留各来源的稳定 `id`，以兼容已保存的订阅选择。
- [来源维护](skills/sparc-feedlist-maintainer/SKILL.md) 说明如何查找、核对并更新来源。
- [文章读取](skills/article-reader-pkr/SKILL.md) 提供 RSS、栏目和文章的读取方法。

## 更新

编辑 `home-feed-catalog.json` 后运行 `python3 scripts/check_catalog.py`。GitHub 会在推送和 PR 时运行同一项格式检查。来源变更时仍需实际核对对应订阅或公开索引，格式检查无需联网。

应用接入时，从此仓库选定提交，将清单同步至 SPARC 应用仓库中的 `harness/plugins/sparc/src/home-feed-catalog.json`，再按应用的流程验证和交付。手机和桌面当前都使用应用源码内的副本。发布不受远端列表临时变更影响。
