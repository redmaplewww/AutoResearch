{
  "meta_note": "每段只设一个主导job；Results段可选采用问—答节奏但不作为统一模板套用于所有段落；各段的证据边界独立声明。",
  "paragraphs": [
    {
      "id": "P0",
      "section": "正文前摘要段（referenced summary paragraph）",
      "dominant_job": "广义读者桥接并给出全文承诺",
      "scope": "命名韧性损伤问题、指明判据可迁移性问题、一句话说明本研究做了什么类型的检验；引用背景文献。",
      "evidence_dependencies": [
        "paper_db094415e2524dd4（待全文核验）",
        "paper_3f665e1e8e404106（待全文核验）"
      ],
      "boundaries": "结论句阻塞；不堆砌数字；不写结果方向。",
      "status": "可起草骨架，结论句阻塞"
    },
    {
      "id": "P1",
      "section": "引言段1",
      "dominant_job": "命名科学对象与宽问题",
      "scope": "韧性金属经空穴形核、长大与连通而断裂；工程与动态断裂两个情境。",
      "evidence_dependencies": [
        "背景文献（待核验）"
      ],
      "boundaries": "不做文献综述式铺陈；不引入未核验数值。",
      "status": "可起草骨架，引用句待核验"
    },
    {
      "id": "P2",
      "section": "引言段2",
      "dominant_job": "界定精确空白",
      "scope": "铜中有聚结判据报道、BCC缺聚结数据、取向依赖未测；单空穴与双空穴研究之间的断层。",
      "evidence_dependencies": [
        "paper_db094415e2524dd4",
        "paper_3f665e1e8e404106（均待全文核验）"
      ],
      "boundaries": "『文献中无BCC聚结数据』须限定为『在经核验的文献范围内』；卡片方法栏不可识别，不得转述其方法细节。",
      "status": "可起草骨架，引用句待核验"
    },
    {
      "id": "P3",
      "section": "引言段3",
      "dominant_job": "承诺本文提供的答案类型",
      "scope": "研究设计：BCC多金属、匹配条件的单/双空穴MD、三个可证伪假设及其判定路线。",
      "evidence_dependencies": [
        "H1",
        "H2",
        "H3"
      ],
      "boundaries": "只承诺将检验什么与如何判定，不承诺任何结果方向；方法细节归Methods。",
      "status": "可起草框架"
    },
    {
      "id": "P4",
      "section": "单空穴长大与核验",
      "dominant_job": "陈述观测",
      "scope": "BCC单空穴长大行为与形貌演化的直接描述。",
      "evidence_dependencies": [
        "F1",
        "F2（真实MD）"
      ],
      "boundaries": "只描述观测；不夹带机制解释。",
      "status": "blocked_pending_results"
    },
    {
      "id": "P5",
      "section": "单空穴长大与核验",
      "dominant_job": "与先前工作对比",
      "scope": "本研究单空穴结果与已发表BCC工作的一致性或差异及可能来源。",
      "evidence_dependencies": [
        "F2",
        "paper_db094415e2524dd4（全文核验后）"
      ],
      "boundaries": "一致与不一致均须报告；差异归因须限定为假设。",
      "status": "blocked_pending_results_and_verification"
    },
    {
      "id": "P6",
      "section": "单空穴长大与核验",
      "dominant_job": "过渡到下一证据需求",
      "scope": "从独立空穴转向相互作用问题：为何单空穴规律不足以回答聚结。",
      "evidence_dependencies": [
        "P4",
        "P5"
      ],
      "boundaries": "过渡逻辑可写，但不预支双空穴结果。",
      "status": "可部分起草"
    },
    {
      "id": "P7",
      "section": "聚结判据是否跨晶格成立",
      "dominant_job": "测量的操作定义（搭起问题）",
      "scope": "临界韧带距离如何定义、在哪个事件时点测量、涨落界如何确定。",
      "evidence_dependencies": [
        "Methods 定义（待定案）"
      ],
      "boundaries": "定义先于结果；不得为迁就结果后改定义（须在设计阶段锁定）。",
      "status": "blocked_pending_method_definition"
    },
    {
      "id": "P8",
      "section": "聚结判据是否跨晶格成立",
      "dominant_job": "陈述观测",
      "scope": "各BCC金属的临界韧带距离实测结果。",
      "evidence_dependencies": [
        "F3（真实MD）"
      ],
      "boundaries": "只报数值与区间；比较句留待下段。",
      "status": "blocked_pending_results"
    },
    {
      "id": "P9",
      "section": "聚结判据是否跨晶格成立",
      "dominant_job": "解释结果并作出限定性判定",
      "scope": "相对铜判据的一致或偏差及H1判定；判据适用范围。",
      "evidence_dependencies": [
        "F3",
        "H1",
        "paper_3f665e1e8e404106（核验后）"
      ],
      "boundaries": "判定限于被测金属与条件；不写普适常数或普适失效。",
      "status": "blocked_pending_results"
    },
    {
      "id": "P10",
      "section": "叠加预测的成立范围",
      "dominant_job": "构造预测（搭起问题并概述构造）",
      "scope": "由单空穴结果与初始韧带几何构造叠加预测的规则。",
      "evidence_dependencies": [
        "F2",
        "F4"
      ],
      "boundaries": "构造框架可先写，输入数字阻塞；构造须先于看双空穴数据锁定以防事后拟合。",
      "status": "可写框架，数值阻塞"
    },
    {
      "id": "P11",
      "section": "叠加预测的成立范围",
      "dominant_job": "陈述观测（对照结果）",
      "scope": "实测韧带减薄速率与叠加预测的偏差及相对涨落界的判定。",
      "evidence_dependencies": [
        "F4（真实MD）"
      ],
      "boundaries": "只报偏差幅度与统计判定；归因留待下段。",
      "status": "blocked_pending_results"
    },
    {
      "id": "P12",
      "section": "叠加预测的成立范围",
      "dominant_job": "排除替代解释",
      "scope": "偏差是否源于真实相互作用而非测量伪影；所需对照模拟的交代。",
      "evidence_dependencies": [
        "F4",
        "对照模拟（待设计注册）"
      ],
      "boundaries": "无对照模拟时不得作机制归因；须明说未排除的解释。",
      "status": "blocked_pending_results"
    },
    {
      "id": "P13",
      "section": "加载取向与韧带失效形貌",
      "dominant_job": "陈述观测（分类观测）",
      "scope": "三取向下的判据量、长大方向性与断口形貌分类结果。",
      "evidence_dependencies": [
        "F5（真实MD）"
      ],
      "boundaries": "分类依据须为预定义判据；不做未测取向外推。",
      "status": "blocked_pending_results"
    },
    {
      "id": "P14",
      "section": "加载取向与韧带失效形貌",
      "dominant_job": "机制解释（与观测分离）",
      "scope": "小面化与滑移几何同形貌分类的联系，作为对观测的解释性假说表述。",
      "evidence_dependencies": [
        "F5",
        "P13"
      ],
      "boundaries": "解释句须可与观测句区分；不把解释写成已证机制。",
      "status": "blocked_pending_results"
    },
    {
      "id": "P15",
      "section": "范围、局限与含义",
      "dominant_job": "总结已确立内容（条件式）",
      "scope": "以注册结果为准的『已确立』清单；对应图件逐一挂钩。",
      "evidence_dependencies": [
        "F3",
        "F4",
        "F5"
      ],
      "boundaries": "逐条与图对应；不含未支撑条目。",
      "status": "blocked_pending_results"
    },
    {
      "id": "P16",
      "section": "范围、局限与含义",
      "dominant_job": "限定范围与不确定项",
      "scope": "应变率情境、势函数可迁移性、单晶设定、体系尺寸（定量表述待与真实设置核对）。",
      "evidence_dependencies": [
        "Methods",
        "ED1-ED3"
      ],
      "boundaries": "局限框架可先列，但每条限定须与实际运行设置一致，不得抄写模板化局限。",
      "status": "可部分起草，具体核对后定稿"
    },
    {
      "id": "P17",
      "section": "范围、局限与含义",
      "dominant_job": "给出单一最清晰含义并收束",
      "scope": "一个不膨胀的含义句：判据可迁移性对失效模型构建的影响。",
      "evidence_dependencies": [
        "P15",
        "P16"
      ],
      "boundaries": "只给一个含义，不做影响扩张；不做未做的承诺。",
      "status": "blocked_pending_results"
    },
    {
      "id": "M1",
      "section": "Methods（正文与图例之后）",
      "dominant_job": "操作细节（解释的治理层）",
      "scope": "势函数、体系构建、加载协议、判据测量算子、统计与涨落界、软件与版本、运行谱系。",
      "evidence_dependencies": [
        "真实运行谱系（未提供）"
      ],
      "boundaries": "全部参数为占位；软件版本与谱系不得虚构；统计描述须具体而非套话。",
      "status": "仅可建立模板，内容blocked_pending_provenance"
    }
  ]
}
