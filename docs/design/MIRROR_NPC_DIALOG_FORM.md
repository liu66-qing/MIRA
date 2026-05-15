# MIRA Mirror NPC Dialog Form

## 1. Purpose

This document defines the Mirror Studio input flow for the mirror NPC dialog.

The photo and preference collection should not look like a dense web form. It should feel like a guided conversation inside the mirror frame. However, the actual interaction is still form-like: one question at a time, answer, then click next.

Core rule:

- The NPC dialog is displayed inside the mirror surface / mirror frame safe area.
- Only one question is visible at a time.
- The user answers the current question, then clicks `下一步`.
- The user can go back with `上一步`.
- A custom input is available when the user cannot express their answer through chips.
- The final step summarizes all answers and starts analysis.

## 2. Layout Rule

### 2.1 Dialog Location

The dialog must be placed inside the mirror frame, not beside it.

Recommended structure:

```text
Mirror Frame
└── Mirror Surface
    ├── NPC avatar / small label: MIRA
    ├── Question text
    ├── Option chips / upload controls / slider
    ├── Custom input
    └── Bottom actions: 上一步 / 下一步
```

The mirror surface should remain readable. Use a soft translucent panel only if needed, but it should still feel embedded in the mirror rather than like a dashboard card pasted on top.

### 2.2 Single-question Flow

Do not show all fields at once.

Each step includes:

- Step index, for example `1 / 8`.
- One NPC question.
- One group of answer controls.
- Optional custom input.
- `上一步` and `下一步` buttons.

The current answer should be saved immediately in local state so the user can go back without losing choices.

### 2.3 Progress Indicator

Use a subtle progress indicator in the mirror frame:

```text
照片  场景  预算  肤质  熟练度  风格  避雷  改变
```

For smaller screens, use:

```text
第 3 步 / 共 8 步
```

Avoid showing agent names here. This is still the user input stage.

## 3. Interaction Flow

```mermaid
flowchart TD
  A["进入 Mirror Studio"] --> B["Step 1: 照片输入"]
  B --> C["Step 2: 场景目标"]
  C --> D["Step 3: 预算"]
  D --> E["Step 4: 肤质 / 底妆困扰"]
  E --> F["Step 5: 妆容熟练度"]
  F --> G["Step 6: 风格偏好"]
  G --> H["Step 7: 避雷项"]
  H --> I["Step 8: 改变程度"]
  I --> J["确认答案"]
  J --> K["开始分析"]
```

## 4. Step Content

### Step 1: Photo Input

NPC question:

> 先给我一张照片，我来看看你的风格线索。

Controls:

- `上传照片`
- `拍一张`

After photo is selected:

- `使用这张`
- `重选`
- `删除`

Microcopy:

> 建议正脸、自然光、无遮挡。照片仅用于本次分析。

Validation:

- Required.
- Accept `jpg`, `jpeg`, `png`, `webp`.
- Show readable error if file is too large, unreadable, or no face is detected.

Data field:

```json
{
  "photo_id": "photo_001",
  "photo_source": "upload"
}
```

### Step 2: Scene Goal

NPC question:

> 这次你想先解决哪个场景里的风格问题？

Option chips:

- `通勤`
- `面试`
- `约会`
- `拍照`
- `校园`
- `聚会`
- `旅行`
- `正式场合`
- `想换风格`
- `随便看看`

Custom input placeholder:

> 也可以写具体场景

Selection rule:

- Multi-select.
- Recommended max: 3.

Data field:

```json
{
  "scene_goals": ["通勤", "拍照"],
  "scene_note": "准备换头像照片"
}
```

### Step 3: Budget

NPC question:

> 预算怎么控制？我会按这个范围推荐。

Option chips:

- `先用现有单品`
- `平价优先`
- `学生党`
- `性价比`
- `可少量专柜`
- `不限预算`

Optional budget chips:

- `100 内`
- `100-300`
- `300-600`
- `600+`

Custom input placeholder:

> 例如：总预算 500，底妆别太贵

Selection rule:

- Single-select for budget attitude.
- Optional single-select for number range.

Data field:

```json
{
  "budget_preference": "性价比",
  "budget_range": "300-600",
  "budget_note": "底妆别太贵"
}
```

### Step 4: Skin Type And Base Makeup Concerns

NPC question:

> 你的皮肤和底妆最常遇到什么问题？

Skin type chips:

- `干皮`
- `油皮`
- `混干`
- `混油`
- `敏感`
- `不确定`

Concern chips:

- `卡粉`
- `出油`
- `脱妆`
- `泛红`
- `闭口`
- `暗沉`
- `遮瑕`
- `妆感重`

Custom input placeholder:

> 例如：T 区油、脸颊干、容易泛红

Selection rule:

- Skin type: single-select.
- Concerns: multi-select, recommended max 4.

Data field:

```json
{
  "skin_type": "混干",
  "skin_concerns": ["卡粉", "泛红"],
  "skin_note": "T 区油，脸颊干"
}
```

### Step 5: Makeup Skill Level

NPC question:

> 你的化妆熟练度到哪一步？

Option chips:

- `新手`
- `只会底妆`
- `日常妆 OK`
- `眼妆不熟`
- `会完整妆`
- `想进阶`

Custom input placeholder:

> 例如：会化但总觉得不适合自己

Selection rule:

- Single-select.

Data field:

```json
{
  "makeup_skill_level": "日常妆 OK",
  "makeup_skill_note": "眼妆不太熟"
}
```

### Step 6: Style Preference

NPC question:

> 选几个你想靠近的感觉。

Primary chips:

- `清透`
- `伪素颜`
- `妈生感`
- `温柔`
- `干净通勤`
- `松弛感`
- `气血感`
- `精致自然`

Style direction chips:

- `复古港风`
- `法式复古`
- `高智感`
- `Clean Fit`
- `新中式`
- `老钱风`
- `甜酷`
- `明艳`

Custom input placeholder:

> 也可以写博主、电影角色或照片氛围

Selection rule:

- Multi-select.
- Recommended max: 5.

Data field:

```json
{
  "style_preferences": ["清透", "高智感", "复古港风"],
  "style_note": "喜欢电影感、不要太网红"
}
```

### Step 7: Avoid List

NPC question:

> 有哪些感觉你明确不想要？

Option chips:

- `太甜`
- `太幼态`
- `太成熟`
- `网红感`
- `浓妆`
- `欧美感`
- `粉色系`
- `大红唇`
- `烟熏妆`
- `过度修容`
- `太复杂`
- `太贵`

Custom input placeholder:

> 例如：不要假睫毛、不要用力过猛

Selection rule:

- Multi-select.

Data field:

```json
{
  "avoid_list": ["太甜", "网红感", "太复杂"],
  "avoid_note": "不接受明显假睫毛"
}
```

### Step 8: Change Level

NPC question:

> 这次想改变多少？

Slider:

```text
1 保留原本感觉
3 日常升级
5 明显换风格
```

Optional chips:

- `轻微调整`
- `日常升级`
- `明显转变`
- `大胆尝试`

Custom input placeholder:

> 例如：想更有气场，但不要太成熟

Selection rule:

- Slider value from 1 to 5.
- Chips can be derived from slider value or used as shortcuts.

Data field:

```json
{
  "change_level": 3,
  "change_note": "想更有气场，但不要太成熟"
}
```

## 5. Final Confirmation

NPC summary:

> 好，我知道你的方向了。接下来我会分析照片，寻找相近创作者，并生成妆容、穿搭和风格路径。

Summary should show condensed editable answers:

```text
场景：通勤 / 拍照
预算：性价比，300-600
肤质：混干，卡粉、泛红
熟练度：日常妆 OK
想靠近：清透、高智感、复古港风
避开：太甜、网红感、太复杂
改变程度：3 / 5 日常升级
```

Actions:

- `开始分析`
- `返回修改`

When the user clicks `开始分析`, submit the complete form payload and transition the mirror into analysis progress mode.

## 6. Full Payload Shape

```json
{
  "photo_id": "photo_001",
  "photo_source": "upload",
  "scene_goals": ["通勤", "拍照"],
  "scene_note": "准备换头像照片",
  "budget_preference": "性价比",
  "budget_range": "300-600",
  "budget_note": "底妆别太贵",
  "skin_type": "混干",
  "skin_concerns": ["卡粉", "泛红"],
  "skin_note": "T 区油，脸颊干",
  "makeup_skill_level": "日常妆 OK",
  "makeup_skill_note": "眼妆不太熟",
  "style_preferences": ["清透", "高智感", "复古港风"],
  "style_note": "喜欢电影感、不要太网红",
  "avoid_list": ["太甜", "网红感", "太复杂"],
  "avoid_note": "不接受明显假睫毛",
  "change_level": 3,
  "change_note": "想更有气场，但不要太成熟"
}
```

## 7. Component Notes

Recommended component split:

```text
MirrorDialog
├── MirrorDialogFrame
├── MirrorStepProgress
├── MirrorNpcPrompt
├── MirrorOptionChips
├── MirrorCustomInput
├── MirrorPhotoInput
├── MirrorChangeSlider
└── MirrorDialogActions
```

State model:

```ts
type MirrorDialogStep =
  | "photo"
  | "scene"
  | "budget"
  | "skin"
  | "skill"
  | "style"
  | "avoid"
  | "change"
  | "confirm";
```

Implementation requirements:

- Keep controls inside the mirror safe area.
- Do not overflow text onto the mirror frame.
- Use compact chip labels.
- Keep custom input optional on every step except photo.
- `下一步` should be disabled when a required answer is missing.
- `上一步` should preserve existing answers.
- The final submit should call the analysis API only once.

## 8. Tone Rules

Use short, human questions.

Avoid:

- Long instructional paragraphs.
- Judgmental wording like `变漂亮`, `变高级`, `颜值提升`.
- Medical claims for skin conditions.
- Copy that makes the user feel their original appearance is wrong.

Prefer:

- `风格线索`
- `想靠近的感觉`
- `避开不适合你的路线`
- `日常升级`
- `保留原本感觉`

