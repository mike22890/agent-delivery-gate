#!/usr/bin/env python3
"""critique.py —— 视觉/UI 交付的「防自嗨」批评闸门。

出处（2026-11-26 上网查，外部判据不是我自创）：
  - Anti-AI UI Rubric (Shin1122/Human-UI-Design-Skill): 9 维 0/1/2 打分 + Hard Gate 一票否决
  - arXiv 2607.25152 "progress mirage": agent 自评把「看着像改了」当进展，实际停滞。
        根因是评估器锚在什么上面——锚在自己的叙述上必自嗨。
  - arXiv 2610.01471 cross-model review: 同一模型在同一上下文自审，共享盲区，等于没审。
  - OpenAI design-qa rubric: fidelity (layout/spacing/typography/color) 逐项可查。

治的病（本机真实翻车）：
  - 自己看自己做的图觉得「惊天大作」，用户看是垃圾
  - 拿「符合字面要求」当「好」——凑合
  - 裁判和选手同一人

硬设计（防自嗨的核心，不是打分本身）：
  1. Hard Gate 任一命中 → 直接 FAIL，不许用 9 维平均分洗白。
  2. 自评分一律标 [SELF-UNTRUSTED]：同一上下文的自评不可信，必须外接证据。
  3. 强制列出最低的 3 维，先修它们才准说完成；不许平均用力也不许只看总分。
  4. 每一步要求「证据把手」——截图路径 / 日志文件 / 行号，拿不出就是没验证。

用法（我主动调用，非 hook 热路径）：
  python scripts/critique.py gate          # 打印 Hard Gate 检查清单（动手前/交付前必过）
  python scripts/critique.py score --dims "2,1,0,2,1,2,2,1,0" --target <截图路径> --reviewer self|external
      # dims 顺序见 DIMENSIONS，9 个 0/1/2；reviewer=self 会强制标注不可信并要 external 复核
  python scripts/critique.py rubric         # 打印完整 9 维 rubric（交付前读一遍）

零网络、零模型、纯本地。分数只是探针，不是发令枪——用户是最终裁判。
"""
import os
import sys
import json
import argparse

DIMENSIONS = [
    "product_specificity",   # 0 像任意SaaS 2 一眼属于这个产品域
    "compositional_intent",  # 0 居中卡片堆 2 主次焦点+安静支撑区
    "material_honesty",      # 0 抽象渐变/blob撑场 2 素材揭示产品/对象/状态
    "typography_voice",      # 0 巨型通用标题 2 字号/标签/微文案有产品性格
    "color_discipline",      # 0 单一紫蓝米色 2 颜色服务品牌/状态/选择/焦点
    "interaction_believability",  # 0 静态假控件 2 经得起反复用+脏数据
    "iconography",           # 0 emoji当图标 2 有目的/统一/无emoji
    "responsive_craft",      # 0 桌面直接堆叠 2 移动端保住核心动作
    "controlled_irregularity",    # 0 全居中等距等圆角 2 小不规则支撑层级
]

HARD_GATE = [
    "UI chrome 含 emoji",
    "首屏可被误认成通用 AI SaaS 模板",
    "装饰比内容/层级/交互更抢戏",
    "卡片/渐变/阴影/图标无产品理由地重复",
    "真实状态/密集信息/边界情况被占位文案藏起来",
    "设计个性让 UI 更难读、更难操作、更难自适应",
]

# 每维 0 分的「廉价塑料」典型症状——自评时逐条对照，不许凭感觉
SYMPTOMS = {
    "product_specificity": "导航/表头/空态全是'设置''数据''管理'这类通用词；没有真实文件名/状态/时间戳/单位",
    "compositional_intent": "居中 hero + 等大卡片网格；没有主焦点，处处一样重要",
    "material_honesty": "抽象渐变、光斑、假玻璃、装饰圆形在撑场面；看不到真实产品/媒体/状态",
    "typography_voice": "超大标题+含糊副标题；除了 Inter/Roboto/系统字体没做字体决策",
    "color_discipline": "整页泡在一个紫蓝/米色渐变里；饱和色没分给 active/warning/success/focus",
    "interaction_believability": "静态页、假控件、无 hover/selected/disabled/empty/error 状态",
    "iconography": "emoji 当图标/项目符号/状态；图标风格混搭；图标和 emoji 混用",
    "responsive_craft": "桌面布局直接堆成移动长页；核心动作在窄屏消失",
    "controlled_irregularity": "全居中、等距、等圆角；要么死板，要么乱加随机旋转/blob 装手写感",
}


def gate():
    print("=== HARD GATE（任一命中即 FAIL，不许用平均分洗白）===")
    for i, g in enumerate(HARD_GATE, 1):
        print(f"  [{i}] {g}")
    print("\n判据：逐条问『我的交付里有这个吗』。有一个 yes = 回去改，改完再打分。")
    print("出处：Anti-AI UI Rubric (Shin1122/Human-UI-Design-Skill)")
    return 0


def rubric():
    print("=== 9 维 rubric（0=廉价塑料 1=凑合 2=大师级）===")
    for i, d in enumerate(DIMENSIONS):
        print(f"  {i+1}. {d:28s} 0分症状：{SYMPTOMS[d]}")
    print("\n打分后：强制列最低 3 维先修；平均分不许当交付依据。")
    print("查证顺序：先过 gate → 再打分 → 最低3维给证据 → 修 → 重打 → 外接复核")
    return 0


def score(dims_str, target, reviewer):
    try:
        vals = [int(x) for x in dims_str.split(",")]
    except Exception:
        print(json.dumps({"error": "dims 必须是 9 个逗号分隔的 0/1/2"}, ensure_ascii=False))
        return 1
    if len(vals) != 9 or any(v not in (0, 1, 2) for v in vals):
        print(json.dumps({"error": "dims 必须正好 9 个，每个是 0/1/2"}, ensure_ascii=False))
        return 1

    pairs = list(zip(DIMENSIONS, vals))
    lowest = sorted(pairs, key=lambda p: p[1])[:3]
    n_zero = sum(1 for v in vals if v == 0)
    total = sum(vals)

    # 防自嗨核心：自评不可信，必须外接证据
    trust = "SELF-UNTRUSTED — 同一上下文自评共享盲区(arXiv 2610.01471)，必须外接复核"
    evidence_ok = bool(target and os.path.exists(target))
    gaps = []
    if reviewer == "self":
        gaps.append("REVIEWER: 自评不可信，需 external 视角（换模型/独立评委/用户）复核")
    if not evidence_ok:
        gaps.append("EVIDENCE: 没有可打开的证据把手（截图/日志路径），拿不出=没验证")
    if n_zero >= 2:
        gaps.append(f"HARD: {n_zero} 维是 0 分——廉价塑料症状，先修最低3维再交付")

    verdict = "BLOCK" if gaps else "PASS-PROVISIONAL"
    print(json.dumps({
        "verdict": verdict,
        "trust": trust,
        "total": total, "max": 18, "zeros": n_zero,
        "scores": [{"dim": d, "score": v, "symptom_if_zero": SYMPTOMS[d] if v == 0 else ""}
                   for d, v in pairs],
        "fix_first": [{"dim": d, "score": v, "symptom": SYMPTOMS[d]} for d, v in lowest],
        "evidence_target": target,
        "gaps": gaps,
        "note": "PASS-PROVISIONAL 只说明自评结构完整；自评分数永远不是'大师级'的证明，用户是最终裁判"
    }, ensure_ascii=False, indent=2))
    return 2 if gaps else 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gate")
    sub.add_parser("rubric")
    s = sub.add_parser("score")
    s.add_argument("--dims", required=True, help="9 个 0/1/2 逗号分隔")
    s.add_argument("--target", default="", help="证据把手：截图/日志路径")
    s.add_argument("--reviewer", default="self", choices=["self", "external"])
    a = ap.parse_args()
    if a.cmd == "gate":
        return gate()
    if a.cmd == "rubric":
        return rubric()
    return score(a.dims, a.target, a.reviewer)


if __name__ == "__main__":
    sys.exit(main())
