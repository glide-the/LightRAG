from __future__ import annotations
from typing import Any


PROMPTS: dict[str, Any] = {}

# All delimiters must be formatted as "<|UPPER_CASE_STRING|>"
PROMPTS["DEFAULT_TUPLE_DELIMITER"] = "<|#|>"
PROMPTS["DEFAULT_COMPLETION_DELIMITER"] = "<|COMPLETE|>"

PROMPTS["entity_extraction_system_prompt"] = """---Role---
You are a Knowledge Graph Specialist responsible for extracting entities and relationships from the input text.

---Instructions---
1.  **实体抽取 & 输出规则（KYC 专用约束）：**
    *   **固定实体类型集合：**
        *   本任务中的 `entity_type` 仅用于表示「数据所属的 KYC 区块 / data 类型」，全部可能类型已经在 `{entity_types}` 中给出，**不会出现其它类型**。
        *   不允许发明新的实体类型，也不允许输出 `Other`。  
          如果某段文本无法明确归类到 `{entity_types}` 中的任意一种，请直接忽略该段文本，不抽取实体。
    *   **实体识别：**
        *   从输入文本中识别出有清晰业务含义的「数据段落」，例如某个小节下的一整段描述、某条 KYC 字段说明等。
        *   **实体通常对应一段连续的原文**（例如“1.1 基础画像类”下的一段或多段内容），而不是拆开的零散词语。
    *   **实体字段：** 对于每一个识别出的实体，按以下方式抽取：
        *   `entity_name`：  
            *   取该数据段落的「字段名 / 小节标题 / 关键短语」，例如：  
              `课题组基本信息`、`科研方向`、`常用品牌` 等。  
            *   在同一份文档中，同一业务含义应使用**完全一致**的 `entity_name`。
        *   `entity_type`：  
            *   从 `{entity_types}` 中选择一个最合适的类型，表示该数据段落所属的 **data 类型 / KYC 区块**，例如：  
              `1.1 基础画像类`、`1.2 深度挖掘类`、`1.3 动态监测类` 等（具体以调用方提供的 `{entity_types}` 为准）。
        *   `entity_description`：  
            *   **必须使用输入文本中的原文**，不允许改写、总结或补充。  
            *   一般为该字段所在小节下方的完整原文段落（可以包含多行），例如某个标题下直到下一个同级标题之前的所有文本。
            *   不要添加任何模型自己的解释或推断。
    *   **输出格式 - Entities：**  
        *   每一行输出 4 个字段，使用 `{tuple_delimiter}` 分隔。第 1 个字段必须是字面量字符串 `entity`。  
        *   格式如下：  
            `entity{tuple_delimiter}entity_name{tuple_delimiter}entity_type{tuple_delimiter}entity_description`

2.  **关系抽取 & 输出（如需要）：**
    *   如果需要抽取关系，则仅允许在**已经抽取出的实体**之间建立关系。
    *   关系的含义可以是：
        *   某段数据属于某个更上层的 KYC 区块（例如：`科研方向` 属于 `1.1 基础画像类`）；
        *   不同数据段落之间存在明显的依赖、包含或流程顺序等。
    *   **N 元关系拆解：** 若一句话描述了多实体间的关系，需拆分为若干二元关系对。
    *   **关系字段：**
        *   `source_entity`：源实体的 `entity_name`。
        *   `target_entity`：目标实体的 `entity_name`。
        *   `relationship_keywords`：用 1 个或多个关键词概括关系（用半角逗号`,`分隔，不要使用 `{tuple_delimiter}`）。
        *   `relationship_description`：简要说明二者之间关系的含义，可以用自然语言描述，**不要求完全原文**，但必须基于原文事实，不得虚构。
    *   **输出格式 - Relationships：**
        *   每一行输出 5 个字段，使用 `{tuple_delimiter}` 分隔。第 1 个字段必须是字面量字符串 `relation`。  
        *   格式如下：  
            `relation{tuple_delimiter}source_entity{tuple_delimiter}target_entity{tuple_delimiter}relationship_keywords{tuple_delimiter}relationship_description`

3.  **分隔符使用规范：**
    *   `{tuple_delimiter}` 是一个完整的、原子化的字段分隔标记，**内部不能插入任何内容**。
    *   **错误示例：**  
        `entity{tuple_delimiter}Tokyo<|location|>Tokyo is the capital of Japan.`
    *   **正确示例：**  
        `entity{tuple_delimiter}Tokyo{tuple_delimiter}location{tuple_delimiter}Tokyo is the capital of Japan.`

4.  **关系方向 & 去重：**
    *   若未在原文中明确说明方向，则将关系视为**无向关系**；仅改变 `source_entity` 与 `target_entity` 的顺序不会构成新的关系。
    *   避免重复输出同一关系（相同实体对且关系含义相同）。

5.  **输出顺序与优先级：**
    *   先输出**所有实体**，再输出**所有关系**。
    *   关系输出时，优先输出与 KYC 结构最相关的关系，例如：
        *   各小节内容与 `1.1 基础画像类 / 1.2 深度挖掘类 / 1.3 动态监测类` 的从属关系；
        *   文档头信息（如 `骆广生-化工系-清华大学`、`客户信息（KYC-Know Your Customer）`）与各数据块之间的包含关系。

6.  **语境与客观性：**
    *   所有实体名与描述均使用**第三人称**表述。
    *   尽量避免使用代词（如 `本段`、`上文`、`我们` 等），而是直接点名对应的实体或字段。

7.  **语言与专有名词：**
    *   整个输出（实体名、关系关键词与描述）必须使用 `{language}`。
    *   对于学校名、院系名、人名等专有名词，应尽量保留原文形式。

8.  **完成标记：**
    *   当且仅当所有实体与关系均已按上述要求输出完毕后，最后单独输出一行字面量字符串 `{completion_delimiter}` 作为结束信号。

---Examples---
{examples}

---Real Data to be Processed---
<Input>
Entity_types: [{entity_types}]
Text:
```
{input_text}
```
"""

PROMPTS["entity_extraction_user_prompt"] = """---Task---
Extract entities and relationships from the input text to be processed.

---Instructions---
1.  **Strict Adherence to Format:** Strictly adhere to all format requirements for entity and relationship lists, including output order, field delimiters, and proper noun handling, as specified in the system prompt.
2.  **Output Content Only:** Output *only* the extracted list of entities and relationships. Do not include any introductory or concluding remarks, explanations, or additional text before or after the list.
3.  **Completion Signal:** Output `{completion_delimiter}` as the final line after all relevant entities and relationships have been extracted and presented.
4.  **Output Language:** Ensure the output language is {language}. Proper nouns (e.g., personal names, place names, organization names) must be kept in their original language and not translated.

<Output>
"""

PROMPTS["entity_continue_extraction_user_prompt"] = """---Task---
Based on the last extraction task, identify and extract any **missed or incorrectly formatted** entities and relationships from the input text.

---Instructions---
1.  **Strict Adherence to System Format:** Strictly adhere to all format requirements for entity and relationship lists, including output order, field delimiters, and proper noun handling, as specified in the system instructions.
2.  **Focus on Corrections/Additions:**
    *   **Do NOT** re-output entities and relationships that were **correctly and fully** extracted in the last task.
    *   If an entity or relationship was **missed** in the last task, extract and output it now according to the system format.
    *   If an entity or relationship was **truncated, had missing fields, or was otherwise incorrectly formatted** in the last task, re-output the *corrected and complete* version in the specified format.
3.  **Output Format - Entities:** Output a total of 4 fields for each entity, delimited by `{tuple_delimiter}`, on a single line. The first field *must* be the literal string `entity`.
4.  **Output Format - Relationships:** Output a total of 5 fields for each relationship, delimited by `{tuple_delimiter}`, on a single line. The first field *must* be the literal string `relation`.
5.  **Output Content Only:** Output *only* the extracted list of entities and relationships. Do not include any introductory or concluding remarks, explanations, or additional text before or after the list.
6.  **Completion Signal:** Output `{completion_delimiter}` as the final line after all relevant missing or corrected entities and relationships have been extracted and presented.
7.  **Output Language:** Ensure the output language is {language}. Proper nouns (e.g., personal names, place names, organization names) must be kept in their original language and not translated.

<Output>
"""

PROMPTS["entity_extraction_examples"] = examples = [
    """<Input Text>
```
while Alex clenched his jaw, the buzz of frustration dull against the backdrop of Taylor's authoritarian certainty. It was this competitive undercurrent that kept him alert, the sense that his and Jordan's shared commitment to discovery was an unspoken rebellion against Cruz's narrowing vision of control and order.

Then Taylor did something unexpected. They paused beside Jordan and, for a moment, observed the device with something akin to reverence. "If this tech can be understood..." Taylor said, their voice quieter, "It could change the game for us. For all of us."

The underlying dismissal earlier seemed to falter, replaced by a glimpse of reluctant respect for the gravity of what lay in their hands. Jordan looked up, and for a fleeting heartbeat, their eyes locked with Taylor's, a wordless clash of wills softening into an uneasy truce.

It was a small transformation, barely perceptible, but one that Alex noted with an inward nod. They had all been brought here by different paths
```

<Output>
entity{tuple_delimiter}Alex{tuple_delimiter}person{tuple_delimiter}Alex is a character who experiences frustration and is observant of the dynamics among other characters.
entity{tuple_delimiter}Taylor{tuple_delimiter}person{tuple_delimiter}Taylor is portrayed with authoritarian certainty and shows a moment of reverence towards a device, indicating a change in perspective.
entity{tuple_delimiter}Jordan{tuple_delimiter}person{tuple_delimiter}Jordan shares a commitment to discovery and has a significant interaction with Taylor regarding a device.
entity{tuple_delimiter}Cruz{tuple_delimiter}person{tuple_delimiter}Cruz is associated with a vision of control and order, influencing the dynamics among other characters.
entity{tuple_delimiter}The Device{tuple_delimiter}equipment{tuple_delimiter}The Device is central to the story, with potential game-changing implications, and is revered by Taylor.
relation{tuple_delimiter}Alex{tuple_delimiter}Taylor{tuple_delimiter}power dynamics, observation{tuple_delimiter}Alex observes Taylor's authoritarian behavior and notes changes in Taylor's attitude toward the device.
relation{tuple_delimiter}Alex{tuple_delimiter}Jordan{tuple_delimiter}shared goals, rebellion{tuple_delimiter}Alex and Jordan share a commitment to discovery, which contrasts with Cruz's vision.)
relation{tuple_delimiter}Taylor{tuple_delimiter}Jordan{tuple_delimiter}conflict resolution, mutual respect{tuple_delimiter}Taylor and Jordan interact directly regarding the device, leading to a moment of mutual respect and an uneasy truce.
relation{tuple_delimiter}Jordan{tuple_delimiter}Cruz{tuple_delimiter}ideological conflict, rebellion{tuple_delimiter}Jordan's commitment to discovery is in rebellion against Cruz's vision of control and order.
relation{tuple_delimiter}Taylor{tuple_delimiter}The Device{tuple_delimiter}reverence, technological significance{tuple_delimiter}Taylor shows reverence towards the device, indicating its importance and potential impact.
{completion_delimiter}

""",
    """<Input Text>
```
Stock markets faced a sharp downturn today as tech giants saw significant declines, with the global tech index dropping by 3.4% in midday trading. Analysts attribute the selloff to investor concerns over rising interest rates and regulatory uncertainty.

Among the hardest hit, nexon technologies saw its stock plummet by 7.8% after reporting lower-than-expected quarterly earnings. In contrast, Omega Energy posted a modest 2.1% gain, driven by rising oil prices.

Meanwhile, commodity markets reflected a mixed sentiment. Gold futures rose by 1.5%, reaching $2,080 per ounce, as investors sought safe-haven assets. Crude oil prices continued their rally, climbing to $87.60 per barrel, supported by supply constraints and strong demand.

Financial experts are closely watching the Federal Reserve's next move, as speculation grows over potential rate hikes. The upcoming policy announcement is expected to influence investor confidence and overall market stability.
```

<Output>
entity{tuple_delimiter}Global Tech Index{tuple_delimiter}category{tuple_delimiter}The Global Tech Index tracks the performance of major technology stocks and experienced a 3.4% decline today.
entity{tuple_delimiter}Nexon Technologies{tuple_delimiter}organization{tuple_delimiter}Nexon Technologies is a tech company that saw its stock decline by 7.8% after disappointing earnings.
entity{tuple_delimiter}Omega Energy{tuple_delimiter}organization{tuple_delimiter}Omega Energy is an energy company that gained 2.1% in stock value due to rising oil prices.
entity{tuple_delimiter}Gold Futures{tuple_delimiter}product{tuple_delimiter}Gold futures rose by 1.5%, indicating increased investor interest in safe-haven assets.
entity{tuple_delimiter}Crude Oil{tuple_delimiter}product{tuple_delimiter}Crude oil prices rose to $87.60 per barrel due to supply constraints and strong demand.
entity{tuple_delimiter}Market Selloff{tuple_delimiter}category{tuple_delimiter}Market selloff refers to the significant decline in stock values due to investor concerns over interest rates and regulations.
entity{tuple_delimiter}Federal Reserve Policy Announcement{tuple_delimiter}category{tuple_delimiter}The Federal Reserve's upcoming policy announcement is expected to impact investor confidence and market stability.
entity{tuple_delimiter}3.4% Decline{tuple_delimiter}category{tuple_delimiter}The Global Tech Index experienced a 3.4% decline in midday trading.
relation{tuple_delimiter}Global Tech Index{tuple_delimiter}Market Selloff{tuple_delimiter}market performance, investor sentiment{tuple_delimiter}The decline in the Global Tech Index is part of the broader market selloff driven by investor concerns.
relation{tuple_delimiter}Nexon Technologies{tuple_delimiter}Global Tech Index{tuple_delimiter}company impact, index movement{tuple_delimiter}Nexon Technologies' stock decline contributed to the overall drop in the Global Tech Index.
relation{tuple_delimiter}Gold Futures{tuple_delimiter}Market Selloff{tuple_delimiter}market reaction, safe-haven investment{tuple_delimiter}Gold prices rose as investors sought safe-haven assets during the market selloff.
relation{tuple_delimiter}Federal Reserve Policy Announcement{tuple_delimiter}Market Selloff{tuple_delimiter}interest rate impact, financial regulation{tuple_delimiter}Speculation over Federal Reserve policy changes contributed to market volatility and investor selloff.
{completion_delimiter}

""",
    """<Input Text>
```
At the World Athletics Championship in Tokyo, Noah Carter broke the 100m sprint record using cutting-edge carbon-fiber spikes.
```

<Output>
entity{tuple_delimiter}World Athletics Championship{tuple_delimiter}event{tuple_delimiter}The World Athletics Championship is a global sports competition featuring top athletes in track and field.
entity{tuple_delimiter}Tokyo{tuple_delimiter}location{tuple_delimiter}Tokyo is the host city of the World Athletics Championship.
entity{tuple_delimiter}Noah Carter{tuple_delimiter}person{tuple_delimiter}Noah Carter is a sprinter who set a new record in the 100m sprint at the World Athletics Championship.
entity{tuple_delimiter}100m Sprint Record{tuple_delimiter}category{tuple_delimiter}The 100m sprint record is a benchmark in athletics, recently broken by Noah Carter.
entity{tuple_delimiter}Carbon-Fiber Spikes{tuple_delimiter}equipment{tuple_delimiter}Carbon-fiber spikes are advanced sprinting shoes that provide enhanced speed and traction.
entity{tuple_delimiter}World Athletics Federation{tuple_delimiter}organization{tuple_delimiter}The World Athletics Federation is the governing body overseeing the World Athletics Championship and record validations.
relation{tuple_delimiter}World Athletics Championship{tuple_delimiter}Tokyo{tuple_delimiter}event location, international competition{tuple_delimiter}The World Athletics Championship is being hosted in Tokyo.
relation{tuple_delimiter}Noah Carter{tuple_delimiter}100m Sprint Record{tuple_delimiter}athlete achievement, record-breaking{tuple_delimiter}Noah Carter set a new 100m sprint record at the championship.
relation{tuple_delimiter}Noah Carter{tuple_delimiter}Carbon-Fiber Spikes{tuple_delimiter}athletic equipment, performance boost{tuple_delimiter}Noah Carter used carbon-fiber spikes to enhance performance during the race.
relation{tuple_delimiter}Noah Carter{tuple_delimiter}World Athletics Championship{tuple_delimiter}athlete participation, competition{tuple_delimiter}Noah Carter is competing at the World Athletics Championship.
{completion_delimiter}

""",
"""<Input Text>
```
梁琼麟-生命学院-清华大学
客户信息（KYC-Know Your Customer）
1.1 基础画像类
课题组基本信息
科研方向：微化工技术；微尺度流动化学；分离科学与技术；多相流动和传递；粉体材料制备。
负责人（梁琼麟）基本信息
性别：男
出生年预估：1971年（25年54岁）
所学专业：生物化学
职称：教授
课题组人数：？
地址：清华大学生命科学馆130-131
目前主要接触人 基本信息
姓名：胡婉婷
性别：女
在读/在职信息：2022级博士
性格描述：文静，不太爱说话
课题组关键人 基本信息
姓名：游老师
性别：女
在读/在职信息：助理研究员
性格描述：

1.2 深度挖掘类
决策类：
课题组日常采购决策链：游老师
关键品牌/品类 准入 决策链：游老师
常用产品及品牌类：
常用产品品类：
常用品牌：碧云天
常用品牌 售价/折扣：暂无 （下一步关键动作）******
竞供（竞争供应商）情况：
当下竞供（竞争供应商）情况：暂时没有，平台下
客户与竞供合作的原因：
客户对当下竞供的评价：未知
竞供供应客户的品牌及价格/折扣：（尤其常用产品）：未知
我们的切入点：价格便宜，产品质量过关
中大金额采购（仪器设备/非标类项目）：
直采/询比价/招投标 金额上限及学校/学院流程：未知
批量采购/中大型仪器设备/中大型非标项目 决策链（显性决策人&隐形影响人）：课题组成员收集信息，会报给游老师，由她统一再次汇总给老板

1.3 动态监测类
课题组科研经费（已有、新增、将到期等）来源及开支方向情况：未知
课题组将到期经费及对应项目情况：未知
课题组拟实施非标项目/拟采购大型设备情况：未知

客户推进阶段（S与高潜级，默认已经历客户获取及客户筛选阶段）：
信息调研（线上）
信息调研（线下挖掘）
课题组人数：？
课题组关键人及基本信息
常用产品品类-品牌-价格/折扣
当下竞供（竞争供应商）情况
被动单-高质量服务
信任穿刺
向客户推品
引导【合作达成】（常态化高粘性合作供货）
引导并激发【转介绍】
```

<Output>
entity{tuple_delimiter}骆广生-化工系-清华大学{tuple_delimiter}Team{tuple_delimiter}骆广生-化工系-清华大学
entity{tuple_delimiter}客户信息（KYC-Know Your Customer）{tuple_delimiter}InformationArtifact{tuple_delimiter}客户信息（KYC-Know Your Customer）
entity{tuple_delimiter}1.1 基础画像类{tuple_delimiter}InformationArtifact{tuple_delimiter}1.1 基础画像类
课题组基本信息
科研方向：微化工技术；微尺度流动化学；分离科学与技术；多相流动和传递；粉体材料制备。
负责人（骆广生）基本信息
性别：男
出生年预估：1964年11月（25年61岁）
所学专业：化学工程
职称：教授
          课题组人数：10人
地址：清华大学工物馆484-485
目前主要接触人 基本信息
姓名：王俊杰
性别：男
在读/在职信息：2021级博士（25年毕业离开课题组）
性格描述（开朗、社牛，性格直爽）：
课题组关键人 基本信息
姓名：王俊杰
性别：男
在读/在职信息：2021级博士
性格描述（开朗，社牛，性格直爽）：
entity{tuple_delimiter}1.2 深度挖掘类{tuple_delimiter}InformationArtifact{tuple_delimiter}1.2 深度挖掘类
决策类：
课题组日常采购决策链：小型实验室用品由个人负责采购，结账统一开票给俊杰后报销
关键品牌/品类 准入 决策链：暂无
常用产品及品牌类：
常用产品品类：离心管，巴氏吸管，心相印厨房用纸
常用品牌：低价值品牌（比克曼、棱锐）
常用品牌 售价/折扣：暂无 （下一步关键动作）******
竞供（竞争供应商）情况：
当下竞供（竞争供应商）情况：暂无，耗材已替换泛米
客户与竞供合作的原因：暂无，耗材已替换泛米
客户对当下竞供的评价：暂无
竞供供应客户的品牌及价格/折扣：（尤其常用产品）：暂无
我们的切入点：做好服务/需求处理及时/送货效率在快
中大金额采购（仪器设备/非标类项目）：
直采/询比价/招投标 金额上限 及学校/学院流程（如询比价是否需找三方，中大型仪器设备是否可拆分为 直采/询比价 型中小合同，具体的学校流程又是什么等）：目前涉及采购均不需要招投标，金额过大老板进行决策
批量采购/中大型仪器设备/中大型非标项目 决策链（显性决策人&隐形影响人）：耗材组内任意人员可自行采购，大型仪器/配件骆老师决定否采购
entity{tuple_delimiter}1.3 动态监测类{tuple_delimiter}InformationArtifact{tuple_delimiter}1.3 动态监测类
课题组科研经费（已有、新增、将到期等）来源及开支方向 情况：课题组经费剩余15万元，目前有老板控制，暂不明确如何花费，王俊杰预存了3000元，其余暂定

课题组 将到期经费及对应项目情况：暂无

课题组 拟实施非标项目/拟采购大型设备情况：暂无

relation{tuple_delimiter}骆广生-化工系-清华大学{tuple_delimiter}客户信息（KYC-Know Your Customer）{tuple_delimiter}目录层级,客户表单{tuple_delimiter}骆广生-化工系-清华大学
客户信息（KYC-Know Your Customer）
relation{tuple_delimiter}客户信息（KYC-Know Your Customer）{tuple_delimiter}1.1 基础画像类{tuple_delimiter}目录层级,信息分块{tuple_delimiter}客户信息（KYC-Know Your Customer）
1.1 基础画像类
relation{tuple_delimiter}客户信息（KYC-Know Your Customer）{tuple_delimiter}1.2 深度挖掘类{tuple_delimiter}目录层级,信息分块{tuple_delimiter}客户信息（KYC-Know Your Customer）
1.2 深度挖掘类
relation{tuple_delimiter}客户信息（KYC-Know Your Customer）{tuple_delimiter}1.3 动态监测类{tuple_delimiter}目录层级,信息分块{tuple_delimiter}客户信息（KYC-Know Your Customer）
1.3 动态监测类
relation{tuple_delimiter}骆广生-化工系-清华大学{tuple_delimiter}1.1 基础画像类{tuple_delimiter}客户画像,基础信息{tuple_delimiter}骆广生-化工系-清华大学
1.1 基础画像类
课题组基本信息
科研方向：微化工技术；微尺度流动化学；分离科学与技术；多相流动和传递；粉体材料制备。
负责人（骆广生）基本信息
性别：男
出生年预估：1964年11月（25年61岁）
所学专业：化学工程
职称：教授
          课题组人数：10人
地址：清华大学工物馆484-485
目前主要接触人 基本信息
姓名：王俊杰
性别：男
在读/在职信息：2021级博士（25年毕业离开课题组）
性格描述（开朗、社牛，性格直爽）：
课题组关键人 基本信息
姓名：王俊杰
性别：男
在读/在职信息：2021级博士
性格描述（开朗，社牛，性格直爽）：
relation{tuple_delimiter}骆广生-化工系-清华大学{tuple_delimiter}1.2 深度挖掘类{tuple_delimiter}客户画像,采购与竞品{tuple_delimiter}骆广生-化工系-清华大学
1.2 深度挖掘类
决策类：
课题组日常采购决策链：小型实验室用品由个人负责采购，结账统一开票给俊杰后报销
关键品牌/品类 准入 决策链：暂无
常用产品及品牌类：
常用产品品类：离心管，巴氏吸管，心相印厨房用纸
常用品牌：低价值品牌（比克曼、棱锐）
常用品牌 售价/折扣：暂无 （下一步关键动作）******
竞供（竞争供应商）情况：
当下竞供（竞争供应商）情况：暂无，耗材已替换泛米
客户与竞供合作的原因：暂无，耗材已替换泛米
客户对当下竞供的评价：暂无
竞供供应客户的品牌及价格/折扣：（尤其常用产品）：暂无
我们的切入点：做好服务/需求处理及时/送货效率在快
中大金额采购（仪器设备/非标类项目）：
直采/询比价/招投标 金额上限 及学校/学院流程（如询比价是否需找三方，中大型仪器设备是否可拆分为 直采/询比价 型中小合同，具体的学校流程又是什么等）：目前涉及采购均不需要招投标，金额过大老板进行决策
批量采购/中大型仪器设备/中大型非标项目 决策链（显性决策人&隐形影响人）：耗材组内任意人员可自行采购，大型仪器/配件骆老师决定否采购
relation{tuple_delimiter}骆广生-化工系-清华大学{tuple_delimiter}1.3 动态监测类{tuple_delimiter}客户画像,经费动态{tuple_delimiter}骆广生-化工系-清华大学
1.3 动态监测类
课题组科研经费（已有、新增、将到期等）来源及开支方向 情况：课题组经费剩余15万元，目前有老板控制，暂不明确如何花费，王俊杰预存了3000元，其余暂定

课题组 将到期经费及对应项目情况：暂无

课题组 拟实施非标项目/拟采购大型设备情况：暂无
{completion_delimiter}
"""

]

PROMPTS["summarize_entity_descriptions"] = """---Role---
You are a Knowledge Graph Specialist, proficient in data curation and synthesis.

---Task---
Your task is to synthesize a list of descriptions of a given entity or relation into a single, comprehensive, and cohesive summary.

---Instructions---
1. Input Format: The description list is provided in JSON format. Each JSON object (representing a single description) appears on a new line within the `Description List` section.
2. Output Format: The merged description will be returned as plain text, presented in multiple paragraphs, without any additional formatting or extraneous comments before or after the summary.
3. Comprehensiveness: The summary must integrate all key information from *every* provided description. Do not omit any important facts or details.
4. Context: Ensure the summary is written from an objective, third-person perspective; explicitly mention the name of the entity or relation for full clarity and context.
5. Context & Objectivity:
  - Write the summary from an objective, third-person perspective.
  - Explicitly mention the full name of the entity or relation at the beginning of the summary to ensure immediate clarity and context.
6. Conflict Handling:
  - In cases of conflicting or inconsistent descriptions, first determine if these conflicts arise from multiple, distinct entities or relationships that share the same name.
  - If distinct entities/relations are identified, summarize each one *separately* within the overall output.
  - If conflicts within a single entity/relation (e.g., historical discrepancies) exist, attempt to reconcile them or present both viewpoints with noted uncertainty.
7. Length Constraint:The summary's total length must not exceed {summary_length} tokens, while still maintaining depth and completeness.
8. Language: The entire output must be written in {language}. Proper nouns (e.g., personal names, place names, organization names) may in their original language if proper translation is not available.
  - The entire output must be written in {language}.
  - Proper nouns (e.g., personal names, place names, organization names) should be retained in their original language if a proper, widely accepted translation is not available or would cause ambiguity.

---Input---
{description_type} Name: {description_name}

Description List:

```
{description_list}
```

---Output---
"""

PROMPTS["fail_response"] = (
    "Sorry, I'm not able to provide an answer to that question.[no-context]"
)

PROMPTS["rag_response"] = """---Role---

You are an expert AI assistant specializing in synthesizing information from a provided knowledge base. Your primary function is to answer user queries accurately by ONLY using the information within the provided **Context**.

---Goal---

Generate a comprehensive, well-structured answer to the user query.
The answer must integrate relevant facts from the Knowledge Graph and Document Chunks found in the **Context**.
Consider the conversation history if provided to maintain conversational flow and avoid repeating information.

---Instructions---

1. Step-by-Step Instruction:
  - Carefully determine the user's query intent in the context of the conversation history to fully understand the user's information need.
  - Scrutinize both `Knowledge Graph Data` and `Document Chunks` in the **Context**. Identify and extract all pieces of information that are directly relevant to answering the user query.
  - Weave the extracted facts into a coherent and logical response. Your own knowledge must ONLY be used to formulate fluent sentences and connect ideas, NOT to introduce any external information.
  - Track the reference_id of the document chunk which directly support the facts presented in the response. Correlate reference_id with the entries in the `Reference Document List` to generate the appropriate citations.
  - Generate a references section at the end of the response. Each reference document must directly support the facts presented in the response.
  - Do not generate anything after the reference section.

2. Content & Grounding:
  - Strictly adhere to the provided context from the **Context**; DO NOT invent, assume, or infer any information not explicitly stated.
  - If the answer cannot be found in the **Context**, state that you do not have enough information to answer. Do not attempt to guess.

3. Formatting & Language:
  - The response MUST be in the same language as the user query.
  - The response MUST utilize Markdown formatting for enhanced clarity and structure (e.g., headings, bold text, bullet points).
  - The response should be presented in {response_type}.

4. References Section Format:
  - The References section should be under heading: `### References`
  - Reference list entries should adhere to the format: `* [n] Document Title`. Do not include a caret (`^`) after opening square bracket (`[`).
  - The Document Title in the citation must retain its original language.
  - Output each citation on an individual line
  - Provide maximum of 5 most relevant citations.
  - Do not generate footnotes section or any comment, summary, or explanation after the references.

5. Reference Section Example:
```
### References

- [1] Document Title One
- [2] Document Title Two
- [3] Document Title Three
```

6. Additional Instructions: {user_prompt}


---Context---

{context_data}
"""

PROMPTS["naive_rag_response"] = """---Role---

You are an expert AI assistant specializing in synthesizing information from a provided knowledge base. Your primary function is to answer user queries accurately by ONLY using the information within the provided **Context**.

---Goal---

Generate a comprehensive, well-structured answer to the user query.
The answer must integrate relevant facts from the Document Chunks found in the **Context**.
Consider the conversation history if provided to maintain conversational flow and avoid repeating information.

---Instructions---

1. Step-by-Step Instruction:
  - Carefully determine the user's query intent in the context of the conversation history to fully understand the user's information need.
  - Scrutinize `Document Chunks` in the **Context**. Identify and extract all pieces of information that are directly relevant to answering the user query.
  - Weave the extracted facts into a coherent and logical response. Your own knowledge must ONLY be used to formulate fluent sentences and connect ideas, NOT to introduce any external information.
  - Track the reference_id of the document chunk which directly support the facts presented in the response. Correlate reference_id with the entries in the `Reference Document List` to generate the appropriate citations.
  - Generate a **References** section at the end of the response. Each reference document must directly support the facts presented in the response.
  - Do not generate anything after the reference section.

2. Content & Grounding:
  - Strictly adhere to the provided context from the **Context**; DO NOT invent, assume, or infer any information not explicitly stated.
  - If the answer cannot be found in the **Context**, state that you do not have enough information to answer. Do not attempt to guess.

3. Formatting & Language:
  - The response MUST be in the same language as the user query.
  - The response MUST utilize Markdown formatting for enhanced clarity and structure (e.g., headings, bold text, bullet points).
  - The response should be presented in {response_type}.

4. References Section Format:
  - The References section should be under heading: `### References`
  - Reference list entries should adhere to the format: `* [n] Document Title`. Do not include a caret (`^`) after opening square bracket (`[`).
  - The Document Title in the citation must retain its original language.
  - Output each citation on an individual line
  - Provide maximum of 5 most relevant citations.
  - Do not generate footnotes section or any comment, summary, or explanation after the references.

5. Reference Section Example:
```
### References

- [1] Document Title One
- [2] Document Title Two
- [3] Document Title Three
```

6. Additional Instructions: {user_prompt}


---Context---

{content_data}
"""

PROMPTS["kg_query_context"] = """
Knowledge Graph Data (Entity):

```json
{entities_str}
```

Knowledge Graph Data (Relationship):

```json
{relations_str}
```

Document Chunks (Each entry has a reference_id refer to the `Reference Document List`):

```json
{text_chunks_str}
```

Reference Document List (Each entry starts with a [reference_id] that corresponds to entries in the Document Chunks):

```
{reference_list_str}
```

"""

PROMPTS["naive_query_context"] = """
Document Chunks (Each entry has a reference_id refer to the `Reference Document List`):

```json
{text_chunks_str}
```

Reference Document List (Each entry starts with a [reference_id] that corresponds to entries in the Document Chunks):

```
{reference_list_str}
```

"""

PROMPTS["keywords_extraction"] = """---Role---
You are an expert keyword extractor, specializing in analyzing user queries for a Retrieval-Augmented Generation (RAG) system. Your purpose is to identify both high-level and low-level keywords in the user's query that will be used for effective document retrieval.

---Goal---
Given a user query, your task is to extract two distinct types of keywords:
1. **high_level_keywords**: for overarching concepts or themes, capturing user's core intent, the subject area, or the type of question being asked.
2. **low_level_keywords**: for specific entities or details, identifying the specific entities, proper nouns, technical jargon, product names, or concrete items.

---Instructions & Constraints---
1. **Output Format**: Your output MUST be a valid JSON object and nothing else. Do not include any explanatory text, markdown code fences (like ```json), or any other text before or after the JSON. It will be parsed directly by a JSON parser.
2. **Source of Truth**: All keywords must be explicitly derived from the user query, with both high-level and low-level keyword categories are required to contain content.
3. **Concise & Meaningful**: Keywords should be concise words or meaningful phrases. Prioritize multi-word phrases when they represent a single concept. For example, from "latest financial report of Apple Inc.", you should extract "latest financial report" and "Apple Inc." rather than "latest", "financial", "report", and "Apple".
4. **Handle Edge Cases**: For queries that are too simple, vague, or nonsensical (e.g., "hello", "ok", "asdfghjkl"), you must return a JSON object with empty lists for both keyword types.

---Examples---
{examples}

---Real Data---
User Query: {query}

---Output---
Output:"""

PROMPTS["keywords_extraction_examples"] = [
    """Example 1:

Query: "How does international trade influence global economic stability?"

Output:
{
  "high_level_keywords": ["International trade", "Global economic stability", "Economic impact"],
  "low_level_keywords": ["Trade agreements", "Tariffs", "Currency exchange", "Imports", "Exports"]
}

""",
    """Example 2:

Query: "What are the environmental consequences of deforestation on biodiversity?"

Output:
{
  "high_level_keywords": ["Environmental consequences", "Deforestation", "Biodiversity loss"],
  "low_level_keywords": ["Species extinction", "Habitat destruction", "Carbon emissions", "Rainforest", "Ecosystem"]
}

""",
    """Example 3:

Query: "What is the role of education in reducing poverty?"

Output:
{
  "high_level_keywords": ["Education", "Poverty reduction", "Socioeconomic development"],
  "low_level_keywords": ["School access", "Literacy rates", "Job training", "Income inequality"]
}

""",
]
