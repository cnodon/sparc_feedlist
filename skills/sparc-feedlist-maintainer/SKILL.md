---
name: sparc-feedlist-maintainer
description: 维护 SPARC Home 的 RSS、网站和微信公众号订阅来源。用于添加、修复、核对或下线来源，以及将已确认的目录版本同步到 SPARC 应用。
---

# SPARC Feed 来源维护

1. 在目录仓库根目录读取 `home-feed-catalog.json`，确认现有条目、分类和默认选择。同一站点可以同时有 RSS、官网和公众号条目。保留已有 ID，以兼容已保存的订阅选择。
2. 核对发布者、来源入口和近期条目。可用[文章读取技能](../article-reader-pkr/SKILL.md)检查 RSS 或栏目实际返回的链接。公众号核对公开索引、微信原文和对应账号的 `__biz`。只有账号已确认但缺少可用索引时，保留公众号条目并省略三个索引字段，应用会将它显示为待接入。
3. 按已有条目格式修改目录。RSS 填 `rss`。官网用 `site` 和匹配文章路径的 `articlePath`。公众号用 `wechatBiz`、`wechatRss` 和 `wechatRssMirror`。仅在需要改变默认订阅时编辑 `default`。
4. 从仓库根运行 `python3 scripts/check_catalog.py`，并检查变更。记录实际验证过的来源和暂未验证的来源。清单仅存储公开来源元数据及链接。
5. 需要同步到应用时，按[仓库说明](../../README.md)选择目录提交，检查应用侧有无尚未同步的编辑，再验证手机与桌面共同使用的清单。
